#!/usr/bin/env python3
"""Checks for the portfolio site.

Fails if any text file contains an em dash or an en dash, if JSON-LD does
not parse, if a local asset path is missing, or if a page depends on
JavaScript for its text.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {".html", ".css", ".md", ".txt", ".xml", ".svg", ".py", ".js"}
DASHES = {
    "\u2014": "em dash",
    "\u2013": "en dash",
}
ENTITIES = ("&" + "mdash;", "&" + "ndash;")
SKIP_DIRS = {".git", "__pycache__"}


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.scripts: list[tuple[str | None, str]] = []
        self._script_type: str | None = None
        self._script_buf: list[str] = []
        self.in_script = False
        self.h1 = 0
        self.assets: list[str] = []
        self.links: list[str] = []
        self.strict_links: list[str] = []
        self._anchor_href = ""
        self._anchor_strict = False
        self._in_anchor = False
        self.title = ""
        self._in_title = False
        self._title_buf: list[str] = []
        self.has_canonical = False
        self.has_person = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = {k: (v or "") for k, v in attrs}
        if tag == "script":
            self.in_script = True
            self._script_type = ad.get("type")
            self._script_buf = []
        if tag == "title":
            self._in_title = True
            self._title_buf = []
        if tag == "h1":
            self.h1 += 1
        if tag == "link" and ad.get("rel") == "canonical":
            self.has_canonical = True
        for key in ("src", "href"):
            val = ad.get(key, "")
            if val.startswith("/") and not val.startswith("//"):
                self.assets.append(val.split("#", 1)[0].split("?", 1)[0])
            if key == "href" and val.startswith(("http://", "https://")):
                self._anchor_href = val.split("#", 1)[0]
        if tag == "a":
            self._in_anchor = True
            self._anchor_strict = "button" in ad.get("class", "")
            href = ad.get("href", "")
            if href.startswith(("http://", "https://")):
                self._anchor_href = href.split("#", 1)[0]
            else:
                self._anchor_href = ""
        if tag == "img" and self._in_anchor and self._anchor_href:
            self._anchor_strict = True
        if "https://aer220.github.io/#person" in "".join(ad.values()):
            self.has_person = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._anchor_href:
            if self._anchor_strict:
                self.strict_links.append(self._anchor_href)
            else:
                self.links.append(self._anchor_href)
            self._in_anchor = False
            self._anchor_href = ""
            self._anchor_strict = False
        if tag == "script" and self.in_script:
            self.scripts.append((self._script_type, "".join(self._script_buf)))
            self.in_script = False
        if tag == "title":
            self._in_title = False
            self.title = "".join(self._title_buf).strip()

    def handle_data(self, data: str) -> None:
        if self.in_script:
            self._script_buf.append(data)
            if "https://aer220.github.io/#person" in data:
                self.has_person = True
        if self._in_title:
            self._title_buf.append(data)


def text_files() -> list[Path]:
    found: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in TEXT_SUFFIXES:
            found.append(path)
    return found


UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)


def link_status(url: str) -> tuple[str, int | str]:
    last: int | str = "error"
    for attempt in range(3):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                resp.read(128)
                return url, resp.status
        except urllib.error.HTTPError as exc:
            last = exc.code
            if exc.code not in (429, 503):
                return url, exc.code
        except Exception as exc:
            last = type(exc).__name__
            return url, last
        time.sleep(2 + attempt * 2)
    return url, last


def local_page(url: str) -> Path | None:
    prefix = "https://aer220.github.io"
    if not url.startswith(prefix):
        return None
    path = url[len(prefix):].split("?", 1)[0]
    if path in ("", "/"):
        return ROOT / "index.html"
    rel = path.lstrip("/")
    if rel.endswith("/"):
        return ROOT / rel / "index.html"
    return ROOT / rel


def main() -> int:
    errors: list[str] = []
    strict: set[str] = set()
    other: set[str] = set()

    for path in text_files():
        raw = path.read_text(encoding="utf-8")
        for char, name in DASHES.items():
            if char in raw:
                errors.append(f"{path.relative_to(ROOT)} contains an {name}")
        lower = raw.lower()
        for entity in ENTITIES:
            if entity in lower:
                errors.append(f"{path.relative_to(ROOT)} contains {entity}")

    html_pages = sorted(ROOT.rglob("*.html"))
    for page in html_pages:
        parser = PageParser()
        parser.feed(page.read_text(encoding="utf-8"))
        rel = page.relative_to(ROOT)
        if not parser.title.startswith("Edouard Ransome Agbor"):
            errors.append(f"{rel} title does not lead with the canonical name")
        if parser.h1 != 1:
            errors.append(f"{rel} has {parser.h1} h1 elements")
        if not parser.has_canonical:
            errors.append(f"{rel} has no canonical URL")
        if not parser.has_person:
            errors.append(f"{rel} does not reference the Person @id")
        for typ, body in parser.scripts:
            if typ != "application/ld+json":
                errors.append(f"{rel} has a script that is not JSON-LD, so it is not readable as plain HTML")
                continue
            try:
                json.loads(body)
            except json.JSONDecodeError as exc:
                errors.append(f"{rel} JSON-LD does not parse: {exc}")
        for asset in parser.assets:
            target = ROOT / asset.lstrip("/")
            if asset.endswith("/"):
                target = target / "index.html"
            if not target.exists():
                errors.append(f"{rel} missing local asset {asset}")
        strict.update(parser.strict_links)
        other.update(parser.links)

    def consider(url: str, require_200: bool) -> None:
        local = local_page(url)
        if local is not None and local.exists():
            return
        _url, status = link_status(url)
        if require_200 and status != 200:
            errors.append(f"link {url} returned {status}")
        elif status in (404, 410):
            errors.append(f"link {url} returned {status}")

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(consider, url, True) for url in sorted(strict)]
        futures += [pool.submit(consider, url, False) for url in sorted(other - strict)]
        for fut in as_completed(futures):
            fut.result()

    if errors:
        print("FAILED")
        for item in errors:
            print(f"- {item}")
        return 1
    print(f"OK: {len(text_files())} text files, {len(html_pages)} HTML pages")
    print("No em dash or en dash. JSON-LD parses. Local assets exist. Pages have no JavaScript.")
    print(f"Platform and source links return 200: {len(strict)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
