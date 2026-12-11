"""Public ATS and HTML posting readers. A posting never controls what runs."""

import html
import ipaddress
import json
import re
import socket
from dataclasses import dataclass
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from urllib.robotparser import RobotFileParser

READER_VERSION = 1
AGENT = "InterviewPractice/1.0"
MAX_BODY = 14_000_000
MAX_DESCRIPTION = 65_536
BLOCKS = set("address article blockquote br dd div dl dt h1 h2 h3 h4 h5 h6 hr li main ol p section table tr ul".split())
HIDDEN = {"script", "style", "noscript", "template", "svg", "nav", "footer", "aside", "form"}
CLOSED = re.compile(
    r"\b(?:this (?:job|role|position|posting) (?:is|has) (?:no longer (?:available|open|accepting applications)|"
    r"closed|expired|been filled)|position has been filled|no longer accepting applications|"
    r"job (?:was not found|is unavailable))\b|המשרה אינה זמינה|משרה זו נסגרה", re.I
)
RESTRICTED = {"linkedin.com", "indeed.com", "glassdoor.com", "leetcode.com"}


class PostingError(ValueError):
    pass


class PostingUnavailable(PostingError):
    pass


@dataclass
class Listing:
    title: str | None
    employer: str | None
    description: str
    source: str
    url: str | None = None
    expires: str | None = None

    def __post_init__(self):
        for field in ("title", "employer", "expires"):
            value = getattr(self, field)
            text = " ".join(clean(value).split())[:250] if isinstance(value, str) else ""
            setattr(self, field, text or None)


def clean(value):
    """Strip terminal and bidirectional control characters from untrusted text."""
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]", "", str(value or "").replace("\r", ""))


def canonical(url, *, normalize_amazon=True, trim_path=True):
    # Adapted from Job Hunt's hunt_sources.canonical. See docs/JOB-HUNT-LICENSE.txt.
    if re.search(r"[\x00-\x20\x7f-\x9f\\]", url):
        raise PostingError("The URL contains invalid characters.")
    parsed = urlsplit(url)
    hostname = parsed.hostname or ""
    if (parsed.scheme not in {"http", "https"} or not hostname or parsed.username is not None
            or parsed.password is not None or parsed.port not in {None, 80, 443}):
        raise PostingError("Enter a public HTTP or HTTPS job URL.")
    host = hostname.rstrip(".").encode("idna").decode("ascii")
    if ":" in host:
        host = "[" + host + "]"
    if parsed.port:
        host += f":{parsed.port}"
    path = (parsed.path.rstrip("/") if trim_path else parsed.path) or "/"
    if normalize_amazon and hostname in {"amazon.jobs", "www.amazon.jobs"}:
        match = re.search(r"/jobs/(\d+)", path)
        if match:
            return f"https://www.amazon.jobs/en/jobs/{match[1]}"
    tracking = {"trackingid", "refid", "trk", "gh_src", "fbclid", "gclid", "_gl"}
    query = urlencode([(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
                       if not key.lower().startswith("utm_") and key.lower() not in tracking])
    return urlunsplit((parsed.scheme, host, path, query, ""))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class PublicReader:
    def __init__(self):
        self.opener = build_opener(ProxyHandler({}), NoRedirect())
        self.robots = {}

    def get(self, url, *, check_robots=False, limit=MAX_BODY):
        for _ in range(5):
            if check_robots:
                self.check_robots(url)
            host = urlsplit(url).hostname
            if any(host == name or host.endswith("." + name) for name in RESTRICTED):
                raise PostingError("This site often restricts automated access. Use the listing text or an employer link.")
            try:
                addresses = socket.getaddrinfo(host, urlsplit(url).port, type=socket.SOCK_STREAM)
                if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
                    raise PostingError("Only public job URLs are supported.")
                with self.opener.open(Request(url, headers={"User-Agent": AGENT}), timeout=8) as response:
                    body = response.read(limit + 1)
                    if len(body) > limit:
                        raise PostingError("The posting response exceeded the size limit.")
                    return body.decode(response.headers.get_content_charset() or "utf-8", errors="replace"), url
            except HTTPError as error:
                with error:
                    if error.code in {301, 302, 303, 307, 308} and error.headers.get("Location"):
                        url = canonical(urljoin(url, error.headers["Location"]),
                                        normalize_amazon=False, trim_path=False)
                        continue
                raise
            except (URLError, OSError, LookupError) as error:
                raise PostingError(f"Could not connect to {host} ({type(error).__name__}).") from error
        raise PostingError("The URL exceeded the redirect limit.")

    def check_robots(self, url):
        parsed = urlsplit(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self.robots:
            parser = RobotFileParser()
            try:
                body, _ = self.get(origin + "/robots.txt", limit=512_000)
            except HTTPError as error:
                if error.code not in {404, 410}:
                    raise PostingError(f"Could not check site access rules (HTTP {error.code}).") from error
                body = ""
            parser.parse(body.splitlines())
            if not body.strip():
                parser.allow_all = True
            self.robots[origin] = parser
        if not self.robots[origin].can_fetch(AGENT, url):
            raise PostingError("The website disallows automated access to this path.")

    def api(self, url):
        try:
            result = json.loads(self.get(url)[0])
        except (json.JSONDecodeError, RecursionError) as error:
            raise PostingError("The documented posting endpoint returned invalid JSON.") from error
        if not isinstance(result, dict):
            raise PostingError("The documented posting endpoint returned an unexpected response.")
        return result


class Page(HTMLParser):
    def __init__(self, value):
        super().__init__(convert_charrefs=True)
        self.visible = []
        self.primary = []
        self.headings = []
        self.objects = []
        self.skip = []
        self.main = []
        self.heading = None
        self.ld = None
        self.feed(value)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "script" and (dict(attrs).get("type") or "").lower() == "application/ld+json":
            self.ld = []
        if tag in HIDDEN:
            self.skip.append(tag)
        if self.skip:
            return
        if tag in {"main", "article"}:
            self.main.append(tag)
        if tag == "h1":
            self.heading = []
        if tag in BLOCKS:
            self.handle_data("\n")

    def handle_endtag(self, tag):
        if tag == "script" and self.ld is not None:
            try:
                self.objects.append(json.loads("".join(self.ld)))
            except (json.JSONDecodeError, RecursionError):
                pass
            self.ld = None
        if self.skip:
            if self.skip[-1] == tag:
                self.skip.pop()
            return
        if tag in BLOCKS:
            self.handle_data("\n")
        if tag == "h1" and self.heading is not None:
            self.headings.append(" ".join("".join(self.heading).split()))
            self.heading = None
        if self.main and self.main[-1] == tag:
            self.main.pop()

    def handle_data(self, data):
        if self.ld is not None:
            self.ld.append(data)
        if not self.skip:
            self.visible.append(data)
            if self.main:
                self.primary.append(data)
            if self.heading is not None:
                self.heading.append(data)

    def text(self, primary=False):
        parts = self.primary if primary and self.primary else self.visible
        return "\n".join(line for part in clean("".join(parts)).splitlines()
                         if (line := " ".join(part.split())))[:MAX_DESCRIPTION]


def description(value):
    return Page(str(value or "")).text()


def job_objects(value):
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, list):
            pending.extend(reversed(item))
        elif isinstance(item, dict):
            kind = item.get("@type")
            kinds = kind if isinstance(kind, list) else [kind]
            if any(isinstance(name, str) and name.rsplit("/", 1)[-1] == "JobPosting" for name in kinds):
                yield item
            for key in ("@graph", "mainEntity", "mainEntityOfPage"):
                if key in item:
                    pending.append(item[key])


def greenhouse_identity(url):
    # Adapted from Job Hunt's hunt_sources.greenhouse_identity.
    parsed = urlsplit(url)
    query = dict(parse_qsl(parsed.query))
    if parsed.hostname == "join.jfrog.com" and parsed.path == "/job":
        ids = {value for key, value in parse_qsl(parsed.query) if key in {"job", "gh_jid"}}
        if len(ids) == 1 and next(iter(ids)).isdigit():
            return "jfrog", next(iter(ids))
    if parsed.hostname in {"catonetworks.com", "www.catonetworks.com"}:
        match = re.fullmatch(r"/careers/careers-post/(\d+)", parsed.path)
        if match and query.get("gh_jid", match[1]) == match[1]:
            return "catonetworks", match[1]
    if parsed.hostname in {"boards.greenhouse.io", "job-boards.greenhouse.io", "boards-api.greenhouse.io",
                           "boards.eu.greenhouse.io", "job-boards.eu.greenhouse.io", "boards-api.eu.greenhouse.io"}:
        match = re.fullmatch(r"/(?:v1/boards/)?([a-z0-9_-]+)/jobs/(\d+)", parsed.path, re.I)
        if match:
            return match.groups()
    return None


def ats_listing(reader, url):
    parsed = urlsplit(url)
    host = parsed.hostname
    greenhouse = greenhouse_identity(url)
    if greenhouse:
        board, job_id = greenhouse
        api_host = "boards-api.eu.greenhouse.io" if ".eu." in host else "boards-api.greenhouse.io"
        item = reader.api(f"https://{api_host}/v1/boards/{board}/jobs/{job_id}")
        if str(item.get("id")) != job_id:
            raise PostingError("Greenhouse returned a different posting ID.")
        content = str(item.get("content") or "")
        # Reuse Job Hunt's whole-description entity decoding.
        for _ in range(2):
            if not re.match(r"\s*&(?:amp;)?lt;[a-z]", content, re.I):
                break
            content = html.unescape(content)
        return Listing(item.get("title"), item.get("company_name") or None, description(content),
                       "Greenhouse Job Board API", url, item.get("application_deadline"))
    parts = parsed.path.strip("/").split("/")
    uuid_pattern = r"[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}"
    if len(parts) < 2 or not re.fullmatch(r"[\w.-]+", parts[0], re.ASCII) or not re.fullmatch(uuid_pattern, parts[1], re.I):
        return None
    board, job_id = parts[:2]
    if host in {"jobs.lever.co", "jobs.eu.lever.co"}:
        endpoint = host.replace("jobs.", "api.", 1)
        item = reader.api(f"https://{endpoint}/v0/postings/{board}/{job_id}?mode=json")
        if item.get("id", "").lower() != job_id.lower():
            raise PostingError("Lever returned a different posting ID.")
        text = [item.get("descriptionPlain") or description(item.get("description"))]
        for section in item.get("lists") or []:
            text.extend([section.get("text") or "", description(section.get("content"))])
        text.append(item.get("additionalPlain") or description(item.get("additional")))
        return Listing(item.get("text"), None, clean("\n".join(text))[:MAX_DESCRIPTION], "Lever Postings API", url)
    if host == "jobs.ashbyhq.com":
        board_data = reader.api(f"https://api.ashbyhq.com/posting-api/job-board/{board}")
        for item in board_data.get("jobs", []):
            if item.get("jobUrl", "").rstrip("/").lower().endswith("/" + job_id.lower()):
                return Listing(item.get("title"), None, clean(item.get("descriptionPlain") or
                               description(item.get("descriptionHtml")))[:MAX_DESCRIPTION], "Ashby Job Postings API", url)
        # Unlisted job links can still be published individually.
    return None


def html_listing(raw, url):
    page = Page(raw)
    jobs = list(job_objects(page.objects))
    if len(jobs) > 1:
        raise PostingError("The page describes multiple jobs. Use the individual job link.")
    if jobs:
        job = jobs[0]
        employer = job.get("hiringOrganization")
        return Listing(job.get("title") or (page.headings or [None])[0],
                       employer.get("name") if isinstance(employer, dict) else None,
                       description(job.get("description")), "JobPosting JSON-LD", url, job.get("validThrough"))
    host = urlsplit(url).hostname
    employer = "Amazon" if host in {"amazon.jobs", "www.amazon.jobs"} else None
    return Listing((page.headings or [None])[0], employer, page.text(primary=True), "Public posting HTML", url)


def expired(value):
    if not isinstance(value, str) or not value:
        return False
    try:
        if "T" not in value:
            return date.fromisoformat(value) < date.today()
        deadline = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return deadline.astimezone(timezone.utc) <= datetime.now(timezone.utc)
    except ValueError:
        return False


def fetch(url, reader=None):
    reader = reader or PublicReader()
    try:
        listing = ats_listing(reader, url)
        if listing is None:
            raw, final = reader.get(url, check_robots=True)
            listing = html_listing(raw, final)
        if not listing.employer and listing.source in {"Lever Postings API", "Ashby Job Postings API"}:
            # These APIs do not provide a verified employer name. Try the posting markup.
            try:
                raw, final = reader.get(url, check_robots=True)
                listing.employer = html_listing(raw, final).employer
            except (PostingError, HTTPError):
                pass
    except HTTPError as error:
        if error.code in {404, 410}:
            raise PostingUnavailable(f"The listing is unavailable or expired (HTTP {error.code}).") from error
        raise PostingError(f"The website blocked or could not serve the listing (HTTP {error.code}).") from error
    if expired(listing.expires):
        raise PostingUnavailable("The listing's stated application deadline has passed.")
    if CLOSED.search(listing.description):
        raise PostingUnavailable("The page says this job is closed.")
    words = listing.description.split()
    if not listing.title or len(words) < 40 or re.search(r"(?im)^\s*(?:view|read) the full (?:job )?description", listing.description):
        raise PostingError("The live page did not provide a complete job description.")
    if re.match(r"(?i)^(?:job listings?|search jobs|careers|access denied|just a moment|apply now)[.!…]?$", listing.title.strip()):
        raise PostingError("The URL opened a careers index or access page in place of the listing.")
    return listing
