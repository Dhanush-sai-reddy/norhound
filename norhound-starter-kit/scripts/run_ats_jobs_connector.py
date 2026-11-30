#!/usr/bin/env python3
"""Publish real job postings from a company's applicant-tracking system (ATS).

Discovers an ATS link on the verified company site (careers page), then queries
the ATS's public JSON/RSS feed for genuine role cards. Identity basis is
"linked_from_verified_site": the ATS link was published by the exact-identity
company site, so the postings belong to that exact entity.

Supports: Workday, Lever, Greenhouse, SmartRecruiters, Teamtailor (RSS).
No API key.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from norway_company_agent.redaction import redact_excerpt  # noqa: E402
from norway_company_agent.website import (  # noqa: E402
    SAFE_OPENER,
    USER_AGENT,
    _robots_allowed,
    assert_public_url,
)
from scripts.extract_registry_proved_site_observations import legal_name_tokens  # noqa: E402

CAREER_PATHS = ("/careers", "/karriere", "/job", "/jobb", "/jobs", "/ledige-stillinger", "/om-oss/jobb-hos-oss/", "/about/careers")
ATS_PATTERN = re.compile(
    r"https?://(?:"
    r"(?P<workday>[a-z0-9-]+)\.wd(?P<wdn>\d+)\.myworkdayjobs\.com/(?P<wdsite>[A-Za-z0-9_-]+)"
    r"|jobs\.lever\.co/(?P<lever>[A-Za-z0-9-]+)"
    r"|boards\.greenhouse\.io/(?P<greenhouse>[A-Za-z0-9-]+)"
    r"|job-boards\.greenhouse\.io/(?P<greenhouse2>[A-Za-z0-9-]+)"
    r"|(?P<smart>[A-Za-z0-9-]+)\.smartrecruiters\.com"
    r"|(?P<teamtailor>[A-Za-z0-9-]+)\.teamtailor\.com"
    r"|(?P<workable>apply\.workable\.com/(?P<workable_slug>[A-Za-z0-9_-]+))"
    r"|(?P<webcruiter>[A-Za-z0-9-]+\.webcruiter\.com)"
    r"|(?P<jobylon>www\.jobylon\.com/jobs/(?P<jobylon_id>\d+))"
    r"|(?P<reachmee>[A-Za-z0-9-]+\.reachmee\.com)"
    r"|(?P<hrmanager>[A-Za-z0-9-]+\.hr-manager\.net)"
    r"|(?P<recman>[A-Za-z0-9-]+\.recman\.no)"
    r"|(?P<recruitee>[A-Za-z0-9-]+)\.recruitee\.com"
    r"|(?P<easycruit>[A-Za-z0-9-]+\.easycruit\.com)"
    r"|(?P<jobbnorge>www\.jobbnorge\.no)"
    r")", re.I)
LINKED_ATS_PROVIDERS = ("workable", "webcruiter", "jobylon", "reachmee", "hrmanager", "recman", "jobbnorge")

# These platforms host many unrelated companies' boards under one tenant, so a
# link alone does not prove the roles belong to the company that published it.
# Their feed names its own company, and that name must corroborate the entity.
MULTI_TENANT_PLATFORMS = {"teamtailor", "recruitee", "easycruit"}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    tmp.replace(path)


def http(url: str, *, data: bytes | None = None, timeout: float = 12.0, max_bytes: int = 500_000, headers: dict | None = None) -> bytes | None:
    try:
        assert_public_url(url)
    except ValueError:
        return None
    h = {"User-Agent": USER_AGENT, "Accept": "application/json,text/html,application/rss+xml,*/*"}
    if headers:
        h.update(headers)
    try:
        req = urllib.request.Request(url, data=data, headers=h)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            return resp.read(max_bytes)
    except Exception:
        return None


def _robots_ok(url: str, timeout: float = 8.0) -> bool:
    """False when the URL cannot be fetched at all.

    `assert_public_url` raises `ValueError("Hostname did not resolve")` for a
    domain whose DNS record has gone. A dead domain is a company with no ATS
    evidence, not a reason to stop the stage: one such company used to kill
    the whole 1,000-company run.
    """
    try:
        return _robots_allowed(url, timeout)
    except ValueError:
        return False


def fetch_html(url: str) -> str | None:
    if not _robots_ok(url):
        return None
    raw = http(url, max_bytes=500_000)
    return raw.decode("utf-8", "replace") if raw else None


# The link page must be frozen evidence of the profile, so the connector reads
# it exactly the way the website crawl did: same user agent, same Accept
# header, same byte limit. The digest of the bytes read here is what the
# verifier compares with the digest stored in the profile.
LINK_PAGE_MAX_BYTES = 2_000_000


def fetch_page(url: str) -> tuple[str | None, str | None, str | None]:
    """(html, sha256 of the bytes read, final url) for one company-site page."""
    if not _robots_ok(url):
        return None, None, None
    try:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
        )
        with SAFE_OPENER.open(request, timeout=12) as response:
            raw = response.read(LINK_PAGE_MAX_BYTES + 1)
            final_url = response.geturl()
    except Exception:
        return None, None, None
    if len(raw) > LINK_PAGE_MAX_BYTES:
        return None, None, None
    return raw.decode("utf-8", "replace"), hashlib.sha256(raw).hexdigest(), final_url


def _page_key(url: str) -> str:
    """A page URL reduced to host + path, so a stored page can be found again."""
    parsed = urllib.parse.urlparse(str(url or "").strip())
    host = (parsed.hostname or "").casefold().removeprefix("www.")
    path = (parsed.path or "/").rstrip("/") or "/"
    return f"{host}{path}"


def stored_page_digests(profile: dict) -> dict[str, str]:
    """host+path -> stored body digest, for the homepage and every stored page."""
    value = ((profile.get("evidence") or {}).get("website") or {}).get("value") or {}
    digests: dict[str, str] = {}
    home_url = value.get("final_url") or value.get("requested_url") or ""
    home_digest = str(value.get("content_sha256") or "")
    if home_url and home_digest:
        digests[_page_key(home_url)] = home_digest
    for page in value.get("pages") or []:
        url = str(page.get("url") or "")
        digest = str(page.get("content_sha256") or "")
        if url and digest:
            digests[_page_key(url)] = digest
    return digests


CAREERS_LINK_RE = re.compile(
    r"/(karriere|careers|jobb?|jobs|ledige-stillinger|stillinger|job-hos-oss)(/|$|\?)", re.I)
CAREERS_LINK_LIMIT = 5


def _iter_anchor_hrefs(html: str):
    from html.parser import HTMLParser

    class _A(HTMLParser):
        def __init__(self):
            super().__init__()
            self.hrefs = []

        def handle_starttag(self, tag, attrs):
            if tag == "a":
                for k, v in attrs:
                    if k.lower() == "href" and v:
                        self.hrefs.append(v)

    p = _A()
    p.feed(html)
    return p.hrefs


def collect_careers_page_links(home_html: str, site: str) -> list[str]:
    site_netloc = urllib.parse.urlparse(site).netloc.lower()
    out = []
    seen = set()
    for href in _iter_anchor_hrefs(home_html):
        url = urllib.parse.urljoin(site, href)
        parts = urllib.parse.urlparse(url)
        if parts.netloc.lower() != site_netloc:
            continue
        if not CAREERS_LINK_RE.search(parts.path):
            continue
        if url in seen:
            continue
        seen.add(url)
        out.append(url)
        if len(out) >= CAREERS_LINK_LIMIT:
            break
    return out


ROLE_STOPWORDS = (
    "logg", "kontakt", "personvern", "cookies", "vilkår", "hjem", "meny",
    "les mer her", "les mer", "abonner", "del", "les saken", "forrige",
    "neste", "se alle", "alle ledige",
    # Skip links are anchor text on the page, not role cards. Jobbnorge served
    # "Hopp til hovedinnhold" as a job title on the 2026-11-15 corpus.
    "hopp til", "gå til", "skip to", "hovedinnhold", "main content",
)
# Links to a vacancies *index* are navigation, not role cards. On the 2026-11-15
# corpus a jobbnorge navigation link ("Ledige stillinger") was marked
# `role_card: true` — wrong even though the row was unpublished. Exact-match so
# a real role that happens to begin with one of these words still survives.
GENERIC_ROLE_LABELS = frozenset({
    "ledige stillinger", "ledig stilling", "ledige jobber", "ledige stillinger og jobber",
    "alle stillinger", "alle jobber", "alle ledige stillinger", "alle ledige jobber",
    "se alle stillinger", "se alle jobber", "se stillinger", "se jobber",
    "våre stillinger", "våre ledige stillinger", "jobb hos oss", "jobber hos oss",
    "bli en av oss", "stillinger", "jobber", "jobb", "karriere", "careers",
    "om oss", "kontakt oss", "kontakt", "stillingsannonser", "ledige stillinger hos oss",
    "open positions", "available positions", "job openings", "see all jobs",
})
ROLE_CARD_LIMIT = 20
ROLE_TEXT_MIN = 3
ROLE_TEXT_MAX = 140


def extract_role_cards(html: str, base: str) -> list[dict]:
    from html.parser import HTMLParser

    class _Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.items = []
            self._href = None
            self._parts = []

        def handle_starttag(self, tag, attrs):
            if tag == "a" and self._href is None:
                for k, v in attrs:
                    if k.lower() == "href" and v:
                        self._href = v
                        self._parts = []
                        break
                else:
                    self._href = None

        def handle_endtag(self, tag):
            if tag == "a" and self._href is not None:
                self.items.append((self._href, "".join(self._parts)))
                self._href = None
                self._parts = []

        def handle_data(self, data):
            if self._href is not None:
                self._parts.append(data)

    p = _Links()
    p.feed(html)
    base_netloc = urllib.parse.urlparse(base).netloc.lower()
    out = []
    seen = set()
    for href, raw_text in p.items:
        url = urllib.parse.urljoin(base, href)
        parts = urllib.parse.urlparse(url)
        if parts.netloc.lower() != base_netloc:
            continue
        # A same-page fragment is a skip link, never a role card.
        if parts.fragment and not parts.path.strip("/") and not parts.query:
            continue
        text = " ".join(raw_text.split())
        if not (ROLE_TEXT_MIN <= len(text) <= ROLE_TEXT_MAX):
            continue
        if len(text.split()) < 2:
            continue
        low = text.lower()
        if low in GENERIC_ROLE_LABELS:
            continue
        if any(low.startswith(w) for w in ROLE_STOPWORDS):
            continue
        if url in seen:
            continue
        seen.add(url)
        out.append({"title": text, "url": url})
        if len(out) >= ROLE_CARD_LIMIT:
            break
    return out


def find_ats(html: str) -> re.Match | None:
    return ATS_PATTERN.search(html)


def workday_jobs(tenant: str, wdn: str, site: str) -> list[dict]:
    url = f"https://{tenant}.wd{wdn}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs"
    body = json.dumps({"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""}).encode()
    raw = http(url, data=body, headers={"Content-Type": "application/json"})
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except Exception:
        return []
    out = []
    for j in data.get("jobPostings", []) or []:
        title = j.get("title")
        path = j.get("externalPath")
        if not title:
            continue
        out.append({"title": title, "url": f"https://{tenant}.wd{wdn}.myworkdayjobs.com/{site}{path}" if path else url, "posted": j.get("postedOn")})
    return out


def lever_jobs(co: str) -> list[dict]:
    raw = http(f"https://api.lever.co/v0/postings/{co}")
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except Exception:
        return []
    return [{"title": j.get("text"), "url": j.get("hostedUrl"), "posted": None} for j in data if j.get("text")]


def greenhouse_jobs(token: str) -> list[dict]:
    raw = http(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs")
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except Exception:
        return []
    return [{"title": j.get("title"), "url": j.get("absolute_url"), "posted": j.get("updated_at")} for j in data.get("jobs", []) if j.get("title")]


def smartrecruiters_jobs(co: str) -> list[dict]:
    raw = http(f"https://api.smartrecruiters.com/v1/companies/{co}/postings")
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except Exception:
        return []
    out = []
    for j in data.get("content", []) or []:
        if j.get("name"):
            out.append({"title": j["name"], "url": None, "posted": j.get("releasedDate")})
    return out


def teamtailor_jobs(slug: str) -> list[dict]:
    raw = http(f"https://{slug}.teamtailor.com/jobs.rss")
    if not raw:
        return []
    text = raw.decode("utf-8", "replace")
    out = []
    for block in re.findall(r"<item>(.*?)</item>", text, re.S):
        t = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", block, re.S)
        l = re.search(r"<link>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</link>", block, re.S)
        d = re.search(r"<pubDate>(.*?)</pubDate>", block, re.S)
        if t:
            out.append({"title": t.group(1).strip(), "url": l.group(1).strip() if l else None, "posted": d.group(1).strip() if d else None})
    return out


# --------------------------------------------------------------------------- #
# Keyless public ATS feeds. No API key, no login, no paid account.
# --------------------------------------------------------------------------- #


def _normalise_posted(value: object) -> str | None:
    """A role's publication date, normalised but never widened or invented.

    A date the source published is kept as published (offset included). A date
    in a machine format is converted to the same instant in UTC. A missing date
    stays missing: the crawl date is not a publication date.
    """
    text = str(value or "").strip()
    if not text:
        return None
    from email.utils import parsedate_to_datetime
    try:
        parsed = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        parsed = None
    if parsed is not None:
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    candidate = text.replace(" UTC", "").replace("Z", "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            moment = datetime.strptime(candidate, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        return moment.isoformat().replace("+00:00", "Z")
    return text


def parse_teamtailor_feed(raw: str) -> list[dict]:
    """Role cards from a Teamtailor JSON Feed (`https://<tenant>.teamtailor.com/jobs.json`)."""
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        return []
    if not isinstance(payload, dict):
        return []
    feed_company = str(payload.get("title") or "")
    out = []
    for item in payload.get("items") or []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        if not title:
            continue
        out.append({
            "title": title,
            "url": item.get("url"),
            "posted": _normalise_posted(item.get("date_published")),
            "description": str(item.get("content_html") or item.get("content_text") or ""),
            "feed_company": feed_company,
        })
    return out


def parse_recruitee_feed(raw: str) -> list[dict]:
    """Role cards from a Recruitee careers-site feed (`https://<tenant>.recruitee.com/api/offers/`)."""
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        return []
    if not isinstance(payload, dict):
        return []
    out = []
    for offer in payload.get("offers") or []:
        if not isinstance(offer, dict):
            continue
        title = str(offer.get("title") or "").strip()
        if not title:
            continue
        url = offer.get("careers_apply_url") or offer.get("careers_url")
        if not url and offer.get("slug"):
            url = f"https://{offer.get('tenant') or ''}/o/{offer['slug']}".replace("//o/", "//o/")
        description = str(offer.get("requirements") or offer.get("description") or "")
        out.append({
            "title": title,
            "url": url,
            "posted": _normalise_posted(offer.get("published_at")),
            "description": description,
            "feed_company": str(offer.get("company_name") or ""),
        })
    return out


def parse_easycruit_feed(raw: str) -> list[dict]:
    """Role cards from an Easycruit RSS feed (`https://<tenant>.easycruit.com/rss/jobs`)."""
    from xml.etree import ElementTree
    try:
        root = ElementTree.fromstring(raw)
    except Exception:
        return []
    channel = root.find("channel")
    if channel is None:
        return []
    feed_company = str((channel.findtext("title") or "").strip())
    out = []
    for item in channel.findall("item"):
        title = str(item.findtext("title") or "").strip()
        if not title:
            continue
        out.append({
            "title": title,
            "url": str(item.findtext("link") or "").strip() or None,
            "posted": _normalise_posted(item.findtext("pubDate")),
            "description": str(item.findtext("description") or ""),
            "feed_company": feed_company,
        })
    return out


def _feed_bytes(url: str, *, max_bytes: int = 1_500_000) -> str | None:
    """Fetch a public feed, honouring robots.txt and the public-URL rule."""
    try:
        assert_public_url(url)
    except ValueError:
        return None
    if not _robots_ok(url):
        return None
    raw = http(url, max_bytes=max_bytes)
    return raw.decode("utf-8", "replace") if raw else None


def teamtailor_json_jobs(slug: str) -> list[dict]:
    raw = _feed_bytes(f"https://{slug}.teamtailor.com/jobs.json")
    return parse_teamtailor_feed(raw) if raw else []


def recruitee_jobs(slug: str) -> list[dict]:
    raw = _feed_bytes(f"https://{slug}.recruitee.com/api/offers/")
    return parse_recruitee_feed(raw) if raw else []


def easycruit_jobs(slug: str) -> list[dict]:
    raw = _feed_bytes(f"https://{slug}.easycruit.com/rss/jobs")
    return parse_easycruit_feed(raw) if raw else []


def feed_company_matches(profile: dict, feed_company: str) -> bool:
    """True when the feed's own company name corroborates the legal entity.

    A multi-tenant board may carry roles for companies other than the one that
    linked to it. The feed names its own company, so a distinctive legal-name
    token (or the organisation number itself) must appear in it.
    """
    text = str(feed_company or "")
    org = str(profile.get("organisation_number") or "")
    if org and org in re.sub(r"\D", "", text):
        return True
    legal = set(legal_name_tokens(str(profile.get("name") or "")))
    if not legal:
        return False
    return bool(legal & set(legal_name_tokens(text)))


def process(profile: dict) -> list[dict]:
    ev = (profile.get("evidence") or {}).get("website") or {}
    if ev.get("status") != "available":
        return []
    val = ev.get("value") or {}
    ident = val.get("identity_assessment") or {}
    # The identity basis is "linked_from_verified_site": the ATS link is
    # published by the company site, so the postings belong to that entity.
    # That basis only holds for an *exact* site. A `related_or_uncertain` site
    # is a group page, an affiliate or a property manager's site, and its job
    # cards belong to someone else: measured on the shipped corpus, 41 of 48
    # ATS rows came from such sites (a Texas card on a Norwegian NUF, a
    # Lithuanian bank's roles on AVARDA BANK AB NUF).
    if str(ident.get("status") or "").lower() != "exact":
        return []
    site = ev.get("source_url") or val.get("final_url") or ""
    if not site:
        return []
    base = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(site))
    home_html, home_digest, home_final = fetch_page(site)
    pages: list[tuple[str, str | None, str | None, str | None]] = []
    if home_html:
        pages.append((site, home_html, home_digest, home_final))
        pages.extend((link, None, None, None) for link in collect_careers_page_links(home_html, site))
    pages.extend((base + p, None, None, None) for p in CAREER_PATHS)
    stored_digests = stored_page_digests(profile)
    match = None
    ats_page = None
    ats_page_digest = None
    ats_page_final = None
    for page, cached, cached_digest, cached_final in pages:
        if cached is not None:
            html, digest, final_url = cached, cached_digest, cached_final
        else:
            html, digest, final_url = fetch_page(page)
        if not html:
            continue
        m = find_ats(html)
        if m:
            match = m
            ats_page = page
            ats_page_digest = digest
            ats_page_final = final_url or page
            break
    if not match:
        return []
    # The board is only publishable when the link page is frozen evidence of
    # this profile and the bytes read here are the bytes the crawl stored: the
    # verifier re-derives the link from that stored page, and a page that
    # changed after the crawl proves nothing.
    link_key = _page_key(ats_page_final)
    stored_digest = stored_digests.get(link_key)
    if not stored_digest or not ats_page_digest or stored_digest != ats_page_digest:
        return []
    gd = match.groupdict()
    try:
        if gd.get("workday"):
            jobs = workday_jobs(gd["workday"], gd["wdn"], gd["wdsite"])
            ats = "workday"
        elif gd.get("lever"):
            jobs = lever_jobs(gd["lever"]); ats = "lever"
        elif gd.get("greenhouse") or gd.get("greenhouse2"):
            jobs = greenhouse_jobs(gd.get("greenhouse") or gd.get("greenhouse2")); ats = "greenhouse"
        elif gd.get("smart"):
            jobs = smartrecruiters_jobs(gd["smart"]); ats = "smartrecruiters"
        elif gd.get("teamtailor"):
            jobs = teamtailor_json_jobs(gd["teamtailor"]) or teamtailor_jobs(gd["teamtailor"])
            ats = "teamtailor"
        elif gd.get("recruitee"):
            jobs = recruitee_jobs(gd["recruitee"]); ats = "recruitee"
        elif gd.get("easycruit"):
            jobs = easycruit_jobs(gd["easycruit"]); ats = "easycruit"
        else:
            provider = next((k for k in LINKED_ATS_PROVIDERS if gd.get(k)), None)
            if not provider:
                return []
            ats = provider
            ats_url = match.group(0)
            host = re.sub(r"^https?://", "", ats_url, flags=re.I)
            full = re.search(r'href=["\']([^"\']*' + re.escape(host) + r'[^"\'\s#]*)["\']', html, re.I)
            if full:
                ats_url = urllib.parse.urljoin(page, full.group(1))
            elif not ats_url.lower().startswith("http"):
                ats_url = "https://" + ats_url
            ats_html = fetch_html(ats_url)
            if not ats_html:
                return []
            jobs = extract_role_cards(ats_html, ats_url)
    except Exception:
        return []
    org = str(profile["organisation_number"])
    multi_tenant = ats in MULTI_TENANT_PLATFORMS
    rows = []
    for j in jobs[:20]:
        if not j.get("title"):
            continue
        if multi_tenant and not feed_company_matches(profile, j.get("feed_company") or ""):
            # The board hosts other companies' roles too; without a name match
            # the role cannot be attributed to this legal entity.
            continue
        posted = j.get("posted")
        # Page text is never stored raw: a credential-shaped string in a role
        # description is redacted before it reaches the corpus.
        description, redactions = redact_excerpt(str(j.get("description") or ""), 2000)
        digest = hashlib.sha256(
            f"{org}|{j.get('url') or j['title']}|{posted}|{description}".encode()
        ).hexdigest()[:16]
        signal = {
            "title": j["title"],
            "job_title": j["title"],
            "application_url": j.get("url"),
            "description": description,
        }
        if posted:
            # A real publication date, or nothing: the crawl date is not one.
            signal["published"] = posted
        rows.append({
            "organisation_number": org,
            "platform": "job_board",
            "source_url": j.get("url") or ats_page,
            "retrieved_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "content_sha256": hashlib.sha256((j["title"] + str(posted) + description).encode()).hexdigest(),
            "exact_entity": True,
            "identity_proof": [{
                "type": "linked_from_verified_site",
                "ats": ats,
                "ats_link_page": ats_page_final,
                "ats_link_page_sha256": ats_page_digest,
                "company_site": site,
            }],
            "acquisition_mode": "permitted_public_page",
            "rights_status": "approved",
            "source_class": "job_board",
            "strategy": "ats_role_card",
            "id": f"ats-job-{org}-{ats}-{digest}",
            "signal_type": "job_posting",
            "signal": signal,
            "evidence_span": redact_excerpt((j["title"] + "\n" + description)[:1200])[0],
            "metrics": {"ats": ats, "posted": posted, "role_card": True,
                        "feed_company": j.get("feed_company"), "redactions": redactions},
        })
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    profiles = read_jsonl(Path(args.profiles))
    if args.limit:
        profiles = profiles[: args.limit]
    out: list[dict] = []
    stats = {"profiles": 0, "companies": 0, "jobs": 0, "ats_counts": {}}
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {pool.submit(process, p): p for p in profiles}
        for fut in as_completed(futures):
            stats["profiles"] += 1
            rows = fut.result() or []
            out.extend(rows)
            for r in rows:
                a = (r.get("metrics") or {}).get("ats")
                stats["ats_counts"][a] = stats["ats_counts"].get(a, 0) + 1
    stats["companies"] = len({r["organisation_number"] for r in out})
    stats["jobs"] = len(out)
    write_jsonl(Path(args.output), out)
    stats["output"] = args.output
    Path(args.report).write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
