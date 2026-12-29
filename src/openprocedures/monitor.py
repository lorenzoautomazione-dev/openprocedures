"""Detect changes in the official pages that entries cite.

Only hashes of text lines are stored, never the text, so the repository does not
republish the pages. robots.txt is respected, and a page that cannot be read is
reported as unreachable, never as unchanged.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.error
import urllib.request
import urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

USER_AGENT = "OpenProceduresMonitor/0.1"
TIMEOUT = 30
MAX_BYTES = 20_000_000
SKIP_TAGS = {"script", "style", "noscript", "template", "svg", "nav", "header", "footer"}
BLOCK_TAGS = {"p", "div", "li", "br", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "td", "th", "dt", "dd", "section", "article", "button", "summary", "main", "ul", "ol", "table"}

# A session token that some sites print in the page and change on every visit.
TOKEN = re.compile(r"(?=.*\d)(?=.*[a-z])(?=.*[A-Z])[\w-]{16,}")


class Unreachable(Exception):
    pass


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skipping: list[str] = []
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self.skipping.append(tag)
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.skipping:
            while self.skipping.pop() != tag:
                pass
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skipping:
            self.parts.append(data)


def text_lines(html: str) -> list[str]:
    parser = _Text()
    parser.feed(html)
    parser.close()
    lines = (re.sub(r"\s+", " ", line).strip() for line in "".join(parser.parts).split("\n"))
    return list(dict.fromkeys(line for line in lines if len(line) > 2 and not TOKEN.fullmatch(line)))


def _hash(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()[:16]


def _get(url: str) -> tuple[bytes, str, str]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise Unreachable("page is too large")
        return body, response.headers.get_content_type(), response.headers.get_content_charset() or "utf-8"


def _allowed(url: str, cache: dict[str, urllib.robotparser.RobotFileParser]) -> bool:
    parts = urlsplit(url)
    origin = f"{parts.scheme}://{parts.netloc}"
    if origin not in cache:
        robots = urllib.robotparser.RobotFileParser()
        try:
            body, _, charset = _get(f"{origin}/robots.txt")
            robots.parse(body.decode(charset, "replace").splitlines())
        except urllib.error.HTTPError as exc:
            if exc.code in (404, 410):
                robots.parse([])
            else:
                raise Unreachable(f"robots.txt answered {exc.code}") from exc
        cache[origin] = robots
    return cache[origin].can_fetch(USER_AGENT, url)


def fetch(url: str, robots: dict[str, urllib.robotparser.RobotFileParser]) -> dict[str, Any]:
    """Return {'lines': [...]} for text pages or {'digest': '...'} for other files."""
    try:
        if not _allowed(url, robots):
            raise Unreachable("not allowed by robots.txt")
        body, content_type, charset = _get(url)
    except urllib.error.HTTPError as exc:
        raise Unreachable(f"HTTP {exc.code}") from exc
    except (OSError, ValueError, LookupError) as exc:
        raise Unreachable(str(getattr(exc, "reason", exc)) or type(exc).__name__) from exc
    if content_type in ("text/html", "application/xhtml+xml", "text/plain"):
        try:
            html = body.decode(charset, "replace")
        except LookupError:
            html = body.decode("utf-8", "replace")
        lines = text_lines(html)
        if not lines:
            raise Unreachable("no readable text, the page may need JavaScript")
        return {"lines": lines}
    return {"digest": _hash(body)}


@dataclass
class Result:
    url: str
    entries: list[str]
    status: str  # new, unchanged, changed or unreachable
    added: list[str] = field(default_factory=list)
    removed: int = 0
    detail: str = ""


def sources_by_url(entries: list[dict[str, Any]]) -> dict[str, list[str]]:
    urls: dict[str, list[str]] = {}
    for entry in entries:
        for source in entry["sources"]:
            if source.get("monitor", True):
                urls.setdefault(source["url"], []).append(entry["id"])
    return urls


def _read_host(urls: list[str], fetcher: Callable[[str], dict[str, Any]]) -> dict[str, dict[str, Any] | Unreachable]:
    """Read the pages of one host in turn, and stop at the first timeout."""
    pages: dict[str, dict[str, Any] | Unreachable] = {}
    timed_out: Unreachable | None = None
    for url in urls:
        if timed_out:
            pages[url] = timed_out
            continue
        try:
            pages[url] = fetcher(url)
        except Unreachable as exc:
            pages[url] = exc
            if "timed out" in str(exc):
                timed_out = exc
    return pages


def read_all(urls: list[str], fetcher: Callable[[str], dict[str, Any]]) -> dict[str, dict[str, Any] | Unreachable]:
    """Read different hosts at the same time, but only one page at a time from each."""
    hosts: dict[str, list[str]] = {}
    for url in urls:
        hosts.setdefault(urlsplit(url).netloc, []).append(url)
    pages: dict[str, dict[str, Any] | Unreachable] = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for result in pool.map(lambda group: _read_host(group, fetcher), hosts.values()):
            pages.update(result)
    return pages


def check(entries: list[dict[str, Any]], state: dict[str, Any], today: date, fetcher: Callable[[str], dict[str, Any]] | None = None) -> tuple[list[Result], dict[str, Any]]:
    robots: dict[str, urllib.robotparser.RobotFileParser] = {}
    fetcher = fetcher or (lambda url: fetch(url, robots))
    results: list[Result] = []
    new_state: dict[str, Any] = {}
    cited = sources_by_url(entries)
    pages = read_all(sorted(cited), fetcher)
    for url, ids in sorted(cited.items()):
        old = state.get(url)
        page = pages[url]
        if isinstance(page, Unreachable):
            results.append(Result(url, ids, "unreachable", detail=str(page)))
            if old:
                new_state[url] = old
            continue
        if "lines" in page:
            hashes = {_hash(line.encode()): line for line in page["lines"]}
            current: dict[str, Any] = {"lines": sorted(hashes)}
        else:
            hashes = {}
            current = {"digest": page["digest"]}
        if old is None:
            results.append(Result(url, ids, "new"))
        elif all(old.get(key) == value for key, value in current.items()):
            new_state[url] = old
            results.append(Result(url, ids, "unchanged"))
            continue
        else:
            before = set(old.get("lines", []))
            results.append(Result(
                url, ids, "changed",
                added=[line for key, line in hashes.items() if key not in before],
                removed=len(before - hashes.keys()),
                detail="" if hashes else "the file is different",
            ))
        new_state[url] = {"seen": today.isoformat(), **current}
    return results, new_state


def markdown_report(results: list[Result], max_lines: int = 15, max_length: int = 300) -> str:
    changed = [r for r in results if r.status == "changed"]
    unreachable = [r for r in results if r.status == "unreachable"]
    out = ["A person needs to compare these pages with the entries that cite them. A change may be cosmetic.", ""]
    for result in changed:
        out += [f"### {result.url}", "", f"Cited by: {', '.join(result.entries)}", ""]
        out.append(f"{len(result.added)} new or edited lines, {result.removed} removed." if not result.detail else f"Changed: {result.detail}.")
        if result.added:
            # Page text is untrusted, so it stays inside a code block it cannot close.
            shown = [line[:max_length].replace("`", "'") for line in result.added[:max_lines]]
            out += ["", "```text", *shown, "```"]
            if len(result.added) > max_lines:
                out.append(f"{len(result.added) - max_lines} more lines not shown.")
        out.append("")
    if unreachable:
        out += ["### Could not be read", "", "These pages were not checked:", ""]
        out += [f"- {r.url} ({r.detail})" for r in unreachable]
    return "\n".join(out).rstrip() + "\n"


def load_state(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n", encoding="utf-8")
