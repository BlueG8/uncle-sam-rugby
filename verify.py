#!/usr/bin/env python3
"""Zero-dependency checks for the built Uncle Sam Rugby site.

Run after `SITE_URL=https://unclesamrugby.com python3 build.py`:
  python3 verify.py
  python3 verify.py --check-external

External HTTP checks also run when CHECK_EXTERNAL=1.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import socket
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).parent
DEFAULT_DIST = ROOT / "dist"
DEFAULT_SITE_JSON = ROOT / "data" / "site.json"
DEFAULT_REPORT = ROOT / "check-report.md"

# Official ticket channels used by this site (README + tickets page + sources):
# tickets.rugbyworldcup.com, rugbyworldcup.com ticketing guides,
# experiences.rugbyworldcup.com hospitality/packages/agents,
# southernworld.com (listed official travel agent),
# media.ticketmaster.co.uk official ticketing terms PDF.
# The repo has no existing resale-domain list. These are well-known
# secondary-market / ticket-resale hosts; official channels are not listed.
RESALE_DOMAINS = (
    "stubhub.com",
    "stubhub.ca",
    "stubhub.co.uk",
    "viagogo.com",
    "viagogo.co.uk",
    "viagogo.ca",
    "seatgeek.com",
    "vividseats.com",
    "ticketswap.com",
    "tickpick.com",
    "ticketnetwork.com",
    "razorgator.com",
    "ticketsnow.com",
    "gametime.co",
    "seatwave.com",
    "getmein.com",
    "tixdaq.com",
    "ticketbis.net",
    "ticketbis.com",
)

KIT_FORM_ACTION = "https://app.kit.com/forms/10258688/subscriptions"
KIT_EMAIL_FIELD = "email_address"
TRADEMARK_PHRASE = re.compile(r"rugby\s+world\s+cup", re.I)
# Standalone abbreviation in editorial text. Official URL slugs such as
# /rwc2027/ or about-rwc-experiences are links, not this phrasing.
STANDALONE_RWC = re.compile(r"(?<![A-Za-z0-9])RWC(?![A-Za-z0-9])", re.I)
URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.I)
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
EXTERNAL_TIMEOUT = 20
EXTERNAL_RETRIES = 2
WARN_STATUSES = {403, 429}
FAIL_STATUSES = {404, 410}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.hrefs = []
        self.assets = []
        self.text_chunks = []
        self.attrs_for_copy = []
        self.title_parts = []
        self.in_title = False
        self.in_script = False
        self.in_style = False
        self.metas = []
        self.canonicals = []
        self.forms = []
        self._form = None

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "title":
            self.in_title = True
        if tag == "script":
            self.in_script = True
        if tag == "style":
            self.in_style = True
        if tag == "a" and "href" in a:
            self.hrefs.append(a["href"])
        if tag == "link":
            rel = a.get("rel", "").lower()
            href = a.get("href", "")
            if href:
                self.assets.append(href)
            if "canonical" in rel.split():
                self.canonicals.append(href)
        if tag in ("img", "script", "source", "iframe") and a.get("src"):
            self.assets.append(a["src"])
        if tag == "meta":
            self.metas.append(a)
            if a.get("property") == "og:image" and a.get("content"):
                self.assets.append(a["content"])
            if a.get("name", "").lower() in ("description", "twitter:description"):
                self.attrs_for_copy.append(a.get("content", ""))
            if a.get("property", "").lower() in ("og:title", "og:description"):
                self.attrs_for_copy.append(a.get("content", ""))
        for key in ("alt", "title", "aria-label", "placeholder"):
            if a.get(key):
                self.attrs_for_copy.append(a[key])
        if tag == "form":
            self._form = {
                "action": a.get("action", ""),
                "method": a.get("method", "").lower(),
                "inputs": [],
            }
            self.forms.append(self._form)
        if tag == "input" and self._form is not None:
            self._form["inputs"].append(a)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag == "script":
            self.in_script = False
        if tag == "style":
            self.in_style = False
        if tag == "form":
            self._form = None

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)
        if not self.in_script and not self.in_style:
            self.text_chunks.append(data)


def env_flag(name):
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


def load_site(path):
    return json.loads(path.read_text())


def site_hosts(site):
    meta = site.get("meta", {})
    hosts = {"unclesamrugby.com", "www.unclesamrugby.com"}
    domain = (meta.get("domain") or "").strip().lower()
    if domain:
        hosts.add(domain)
        hosts.add("www." + domain if not domain.startswith("www.") else domain)
    default = meta.get("site_url_default") or ""
    parsed = urllib.parse.urlparse(default)
    if parsed.hostname:
        hosts.add(parsed.hostname.lower())
    env_url = os.environ.get("SITE_URL", "").strip()
    if env_url:
        host = urllib.parse.urlparse(env_url).hostname
        if host:
            hosts.add(host.lower())
    return hosts


def walk_urls(obj, found):
    if isinstance(obj, dict):
        for v in obj.values():
            walk_urls(v, found)
    elif isinstance(obj, list):
        for v in obj:
            walk_urls(v, found)
    elif isinstance(obj, str) and obj.startswith(("http://", "https://")):
        found.add(obj)


def host_matches(hostname, domain):
    hostname = (hostname or "").lower().rstrip(".")
    domain = domain.lower()
    return hostname == domain or hostname.endswith("." + domain)


def is_resale_url(url):
    host = urllib.parse.urlparse(url).hostname
    return any(host_matches(host, d) for d in RESALE_DOMAINS)


def classify_url(url, page_name, hosts):
    raw = (url or "").strip()
    if not raw or raw.startswith(("mailto:", "tel:", "javascript:", "data:")):
        return "skip", raw
    if raw.startswith("#"):
        return "internal", raw
    parsed = urllib.parse.urlparse(raw)
    if parsed.scheme in ("http", "https"):
        host = (parsed.hostname or "").lower()
        if host in hosts:
            return "internal", raw
        return "external", raw
    if parsed.scheme:
        return "skip", raw
    return "internal", raw


def resolve_internal(url, page_name, dist, hosts):
    """Return (filesystem path or None, fragment, error)."""
    parsed = urllib.parse.urlparse(url)
    fragment = urllib.parse.unquote(parsed.fragment) if parsed.fragment else ""
    if url.startswith("#"):
        return dist / page_name, fragment, None
    path = parsed.path
    if parsed.scheme in ("http", "https"):
        host = (parsed.hostname or "").lower()
        if host not in hosts:
            return None, fragment, f"not an internal host: {url}"
        path = parsed.path or "/"
    if not path or path == "/":
        rel = "index.html"
    else:
        rel = path.lstrip("/")
        if rel.endswith("/"):
            rel = rel + "index.html"
    # Relative links are resolved from the current page directory (flat site).
    if not parsed.scheme and not url.startswith("/") and not url.startswith("#"):
        target = ((dist / page_name).parent / rel).resolve()
    else:
        target = (dist / rel).resolve()
    try:
        target.relative_to(dist.resolve())
    except ValueError:
        return None, fragment, f"path escapes dist/: {url}"
    return target, fragment, None


def parse_page(path):
    parser = PageParser()
    parser.feed(path.read_text(encoding="utf-8", errors="replace"))
    parser.close()
    return parser


def editorial_text(parser):
    parts = list(parser.text_chunks)
    parts.extend(parser.attrs_for_copy)
    parts.append("".join(parser.title_parts))
    text = " ".join(parts)
    return URL_RE.sub(" ", text)


def check_seo_and_form(page_name, parser, failures):
    title = "".join(parser.title_parts).strip()
    if not title:
        failures.append(f"{page_name}: missing or empty <title>")
    desc = ""
    for meta in parser.metas:
        if meta.get("name", "").lower() == "description":
            desc = meta.get("content", "").strip()
            break
    if not desc:
        failures.append(f"{page_name}: missing or empty meta name=description")
    canonical = next((c.strip() for c in parser.canonicals if c.strip()), "")
    if not canonical:
        failures.append(f"{page_name}: missing or empty canonical URL")
    kit_forms = [
        f
        for f in parser.forms
        if f["action"].rstrip("/") == KIT_FORM_ACTION
        and f["method"] == "post"
        and any(
            inp.get("name") == KIT_EMAIL_FIELD and inp.get("type", "").lower() == "email"
            for inp in f["inputs"]
        )
    ]
    if not kit_forms:
        failures.append(
            f"{page_name}: missing Kit newsletter form "
            f"(POST {KIT_FORM_ACTION} with email field {KIT_EMAIL_FIELD})"
        )


def check_brand(page_name, parser, raw_html, failures):
    text = editorial_text(parser)
    if TRADEMARK_PHRASE.search(text):
        failures.append(
            f"{page_name}: prohibited trademark phrasing 'Rugby World Cup' in page copy"
        )
    if STANDALONE_RWC.search(text):
        failures.append(
            f"{page_name}: prohibited standalone trademark abbreviation 'RWC' in page copy"
        )
    for match in URL_RE.findall(raw_html):
        if is_resale_url(match):
            failures.append(f"{page_name}: ticket-resale URL {match}")
    for href in parser.hrefs:
        if href.startswith(("http://", "https://")) and is_resale_url(href):
            failures.append(f"{page_name}: ticket-resale link {href}")


def check_internal(page_name, parser, dist, hosts, page_ids, failures):
    refs = list(parser.hrefs) + list(parser.assets)
    for ref in refs:
        kind, url = classify_url(ref, page_name, hosts)
        if kind != "internal":
            continue
        target, fragment, err = resolve_internal(url, page_name, dist, hosts)
        if err:
            failures.append(f"{page_name}: {err}")
            continue
        if not target.exists():
            failures.append(f"{page_name}: missing internal target {url} -> {target.name}")
            continue
        if fragment and target.suffix.lower() in (".html", ".htm"):
            ids = page_ids.get(target.name)
            if ids is None:
                failures.append(f"{page_name}: cannot check fragment #{fragment} on {url}")
            elif fragment not in ids:
                failures.append(f"{page_name}: missing fragment #{fragment} on {target.name}")


def fetch_external(url):
    req_headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    def do(method):
        request = urllib.request.Request(url, method=method, headers=req_headers)
        try:
            with urllib.request.urlopen(request, timeout=EXTERNAL_TIMEOUT) as resp:
                return resp.getcode(), None
        except urllib.error.HTTPError as exc:
            return exc.code, None
        except urllib.error.URLError as exc:
            reason = exc.reason
            if isinstance(reason, socket.gaierror):
                return None, "DNS"
            if isinstance(reason, (TimeoutError, socket.timeout)):
                return None, "timeout"
            if isinstance(reason, ssl.SSLError):
                return None, f"SSL: {reason}"
            return None, str(reason)
        except (TimeoutError, socket.timeout):
            return None, "timeout"
        except Exception as exc:  # noqa: BLE001 - report any fetch failure
            return None, str(exc)

    last = (None, "timeout")
    for _ in range(EXTERNAL_RETRIES):
        status, err = do("HEAD")
        if err:
            status, err = do("GET")
            last = (status, err)
            if err:
                continue
        elif status in (405, 501) or status is None:
            status, err = do("GET")
            last = (status, err)
            if err:
                continue
        elif status in WARN_STATUSES or (status is not None and status >= 400):
            # Some hosts reject HEAD; confirm with GET before warning or failing.
            get_status, get_err = do("GET")
            last = (get_status, get_err)
            if get_err:
                continue
            return get_status, None
        else:
            return status, None
        if not last[1]:
            return last
    return last


def check_external_links(urls, failures, warnings, details):
    unique = sorted(urls)
    details.append(f"Checked {len(unique)} unique external URLs.")
    results = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        future_map = {pool.submit(fetch_external, url): url for url in unique}
        for fut in as_completed(future_map):
            url = future_map[fut]
            results[url] = fut.result()
    for url in unique:
        status, err = results[url]
        if err == "DNS":
            failures.append(f"external DNS failure: {url}")
            details.append(f"- FAIL DNS {url}")
        elif err:
            # Timeouts and connection resets are not confirmed dead links
            # (404/410/DNS/5xx). Record them as warnings so bot walls and
            # transient network errors do not fail the nightly job.
            warnings.append(f"external fetch inconclusive ({err}): {url}")
            details.append(f"- WARN {err} {url}")
        elif status in WARN_STATUSES:
            warnings.append(f"external {status} (bot protection or rate limit): {url}")
            details.append(f"- WARN {status} {url}")
        elif status in FAIL_STATUSES or (status is not None and status >= 500):
            failures.append(f"external {status}: {url}")
            details.append(f"- FAIL {status} {url}")
        elif status is not None and status >= 400:
            failures.append(f"external {status}: {url}")
            details.append(f"- FAIL {status} {url}")
        else:
            details.append(f"- OK {status} {url}")


def write_summary(report_text):
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    with open(summary_path, "a", encoding="utf-8") as fh:
        fh.write(report_text)
        if not report_text.endswith("\n"):
            fh.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Verify the built Uncle Sam Rugby site.")
    parser.add_argument("--dist", type=pathlib.Path, default=DEFAULT_DIST)
    parser.add_argument("--site-json", type=pathlib.Path, default=DEFAULT_SITE_JSON)
    parser.add_argument("--report", type=pathlib.Path, default=DEFAULT_REPORT)
    parser.add_argument(
        "--check-external",
        action="store_true",
        help="Fetch external links from data/site.json and generated pages.",
    )
    args = parser.parse_args(argv)

    dist = args.dist
    failures = []
    warnings = []
    notes = []
    external_details = []

    if not dist.is_dir():
        failures.append(f"dist directory missing: {dist}")
        html_pages = []
        site = {}
        hosts = set()
    else:
        html_pages = sorted(dist.glob("*.html"))
        if not html_pages:
            failures.append("no HTML pages found in dist/")
        if not args.site_json.is_file():
            failures.append(f"site JSON missing: {args.site_json}")
            site = {}
        else:
            site = load_site(args.site_json)
        hosts = site_hosts(site) if site else {"unclesamrugby.com"}

    parsed_pages = {}
    page_ids = {}
    external_urls = set()
    json_urls = set()
    if site:
        walk_urls(site, json_urls)
        for url in json_urls:
            if is_resale_url(url):
                failures.append(f"data/site.json: ticket-resale URL {url}")
            kind, _ = classify_url(url, "index.html", hosts)
            if kind == "external":
                external_urls.add(url)

    for page in html_pages:
        parsed = parse_page(page)
        parsed_pages[page.name] = parsed
        page_ids[page.name] = parsed.ids

    for page in html_pages:
        parsed = parsed_pages[page.name]
        raw = page.read_text(encoding="utf-8", errors="replace")
        check_seo_and_form(page.name, parsed, failures)
        check_brand(page.name, parsed, raw, failures)
        check_internal(page.name, parsed, dist, hosts, page_ids, failures)
        for ref in list(parsed.hrefs) + list(parsed.assets):
            kind, url = classify_url(ref, page.name, hosts)
            if kind == "external":
                external_urls.add(url)

    notes.append(f"HTML pages checked: {len(html_pages)}")
    notes.append(
        "Kit form expected on every generated page: "
        f"POST {KIT_FORM_ACTION}, field {KIT_EMAIL_FIELD}."
    )
    notes.append(
        "Official ticket channels observed in site content: "
        "tickets.rugbyworldcup.com, experiences.rugbyworldcup.com, "
        "southernworld.com, and the official ticketing terms PDF."
    )

    check_external = args.check_external or env_flag("CHECK_EXTERNAL")
    if check_external:
        notes.append("External link checks: enabled.")
        check_external_links(external_urls, failures, warnings, external_details)
    else:
        notes.append(
            "External link checks: skipped "
            "(enable with --check-external or CHECK_EXTERNAL=1)."
        )
        notes.append(f"External URLs collected but not fetched: {len(external_urls)}")

    status = "FAIL" if failures else "PASS"
    lines = [
        f"# Site check report: {status}",
        "",
        "## Summary",
        f"- Result: **{status}**",
        f"- Failures: {len(failures)}",
        f"- Warnings: {len(warnings)}",
        f"- Pages: {len(html_pages)}",
        "",
        "## Notes",
    ]
    lines.extend(f"- {n}" for n in notes)
    lines += ["", "## Failures"]
    lines.extend(f"- {f}" for f in failures) if failures else lines.append("- None")
    lines += ["", "## Warnings"]
    lines.extend(f"- {w}" for w in warnings) if warnings else lines.append("- None")
    if external_details:
        lines += ["", "## External links"]
        lines.extend(external_details)
    report = "\n".join(lines) + "\n"
    args.report.write_text(report, encoding="utf-8")

    summary = [
        f"## Site checks: {status}",
        "",
        f"- Failures: {len(failures)}",
        f"- Warnings: {len(warnings)}",
        f"- Pages checked: {len(html_pages)}",
        f"- External link checks: {'enabled' if check_external else 'skipped'}",
        "",
    ]
    if failures:
        summary.append("### Failures")
        summary.extend(f"- {f}" for f in failures[:30])
        if len(failures) > 30:
            summary.append(f"- …and {len(failures) - 30} more (see artifact)")
        summary.append("")
    if warnings:
        summary.append("### Warnings")
        summary.extend(f"- {w}" for w in warnings[:20])
        summary.append("")
    write_summary("\n".join(summary) + "\n")

    print(report, end="")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
