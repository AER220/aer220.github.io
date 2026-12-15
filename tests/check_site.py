#!/usr/bin/env python3
"""Static checks for the portfolio. Standard library only.

When a new external URL is added on purpose, add it to ALLOWED_EXACT.
A LinkedIn URL is not allowed until Ed publishes one and adds it here.
"""

from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TEXT_SUFFIXES = {".html", ".css", ".md", ".txt", ".xml", ".svg", ".py"}

# Unicode dashes. The source uses escapes so this file does not contain them.
FORBIDDEN_DASHES = {
    "\u2012": "figure dash",
    "\u2013": "en dash",
    "\u2014": "em dash",
    "\u2015": "horizontal bar",
}

ALLOWED_EXACT = {
    "https://aer220.github.io/",
    "https://aer220.github.io/llms.txt",
    "https://aer220.github.io/llms-full.txt",
    "https://aer220.github.io/robots.txt",
    "https://aer220.github.io/sitemap.xml",
    "https://aer220.github.io/assets/edouard-ransome-agbor.jpg",
    "https://github.com/AER220",
    "https://huggingface.co/Edouardagbor",
    "https://gritgateway.com",
    "https://nepem.org",
    "https://github.com/AER220/roboveil",
    "https://aer220.github.io/roboveil/",
    "https://github.com/AER220/kenyang_language",
    "https://github.com/AER220/staycovered",
    "https://github.com/AER220/ist691-ai-dog-detector",
    "https://github.com/AER220/data360-memory-lab",
    "https://youtu.be/nrfvj-5SXRQ",
    "https://huggingface.co/spaces/Edouardagbor/ist691-ai-dog-detector",
    "https://huggingface.co/datasets/Edouardagbor/ist691-ai-dog-detector-dataset",
}

STRUCTURAL_ORIGINS = (
    "https://schema.org",
    "http://schema.org",
    "http://www.w3.org",
    "https://www.w3.org",
    "http://www.sitemaps.org",
    "https://www.sitemaps.org",
)

URL_RE = re.compile(r"https?://[^\s\"'<>)\]]+")

FORBIDDEN_PHRASES = (
    "cutting-edge",
    "revolutionary",
    "passionate",
    "leveraging",
    "compliant",
    "compliance",
    "m.eng",
    "eb-2",
    "niw",
    "f-1",
    "immigration",
    "cheikh fall",
    "kyle smith",
    "marcus johnson",
    "presley zhang",
    "michael c. mulligan",
    "lulu rashid",
    "isaiah patterson",
    "matthew brown",
)

REQUIRED_VISIBLE = (
    "Edouard Ransome Agbor",
    "Also known as",
    "Agbor Edouard Ransome",
    "Edouard Agbor",
    "Ed Agbor",
    "Agbor Edouard",
    "Applied AI engineer and founder. I build human-centered AI, privacy tools, and robots.",
    "GritGateway",
    "RoboVeil",
    "Nepem",
    "StayCovered",
    "Data360",
    "helps meet privacy and IRB requirements",
    "Group project",
    "Mandela Washington Fellow, 2023",
    "$10,000 in prize money across five pitch competitions",
    "May 2027",
    "Bachou Ntai",
    "25-question safety test suite",
    "refused 100% of unsafe prompts",
)


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0
        self.script_types: list[str] = []
        self.refs: list[str] = []
        self.ids: set[str] = set()
        self.h1: list[str] = []
        self._in_h1 = False
        self._h1_buf: list[str] = []
        self.has_main = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = {k: (v or "") for k, v in attrs}
        if tag == "main":
            self.has_main = True
        if tag == "script":
            self.script_types.append(ad.get("type", ""))
            if ad.get("type") != "application/ld+json":
                self.skip_depth += 1
        if ad.get("id"):
            self.ids.add(ad["id"])
        for key in ("href", "src"):
            if key in ad and ad[key]:
                self.refs.append(ad[key])
        if tag == "h1":
            self._in_h1 = True
            self._h1_buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self.skip_depth:
            self.skip_depth -= 1
        if tag == "h1" and self._in_h1:
            self.h1.append("".join(self._h1_buf).strip())
            self._in_h1 = False

    def handle_data(self, data: str) -> None:
        if self._in_h1:
            self._h1_buf.append(data)
        if self.skip_depth:
            return
        self.parts.append(data)


def site_text_files() -> list[Path]:
    files: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if ".git" in path.parts or "tests" in path.parts:
            continue
        if path.suffix.lower() in TEXT_SUFFIXES or path.name in {"robots.txt", "llms.txt", "llms-full.txt"}:
            files.append(path)
    return files


def all_text_files() -> list[Path]:
    files = site_text_files()
    files.append(ROOT / "tests" / "check_site.py")
    return files


def strip_url(url: str) -> str:
    url = url.rstrip(".,;")
    return url.split("#", 1)[0]


def allowed_url(url: str) -> bool:
    base = strip_url(url)
    exact = {item.rstrip("/") for item in ALLOWED_EXACT}
    if base.rstrip("/") in exact:
        return True
    for origin in STRUCTURAL_ORIGINS:
        if base == origin or base.startswith(origin + "/"):
            return True
    return False


def local_target(ref: str) -> Path | None:
    if ref.startswith(("mailto:", "data:", "javascript:")):
        return None
    if ref.startswith("#"):
        return None
    path = ref.split("#", 1)[0].split("?", 1)[0]
    if not path:
        return None
    if path.startswith(("http://", "https://")):
        base = strip_url(path)
        origin = "https://aer220.github.io"
        if not base.startswith(origin):
            return None
        if base.rstrip("/") == origin:
            return ROOT / "index.html"
        rel = base[len(origin):].lstrip("/")
        if rel.startswith("roboveil"):
            return None
        return ROOT / rel
    return ROOT / path


def main() -> int:
    errors: list[str] = []

    for path in all_text_files():
        text = path.read_text(encoding="utf-8")
        for i, line in enumerate(text.splitlines(), 1):
            for char, name in FORBIDDEN_DASHES.items():
                if char in line:
                    errors.append(f"{name} in {path.relative_to(ROOT)}:{i}")

    for path in site_text_files():
        lowered = path.read_text(encoding="utf-8").lower()
        for phrase in FORBIDDEN_PHRASES:
            if phrase in lowered:
                errors.append(f"forbidden phrase {phrase!r} in {path.relative_to(ROOT)}")
        if re.search(r"\bvisa\b", lowered):
            errors.append(f"forbidden word visa in {path.relative_to(ROOT)}")
        for match in URL_RE.findall(path.read_text(encoding="utf-8")):
            if not allowed_url(match):
                errors.append(f"external link not allowed in {path.relative_to(ROOT)}: {match}")

    index_path = ROOT / "index.html"
    index = index_path.read_text(encoding="utf-8")
    parser = PageParser()
    parser.feed(index)
    visible = " ".join(parser.parts)

    if parser.h1 != ["Edouard Ransome Agbor"]:
        errors.append(f"h1 should be the canonical name only, found {parser.h1!r}")
    if not parser.has_main:
        errors.append("index.html has no main element")
    for phrase in REQUIRED_VISIBLE:
        if phrase not in visible:
            errors.append(f"visible text missing: {phrase}")
    if re.search(r"\bLinkedIn\b", visible):
        errors.append("LinkedIn is visible before a URL is set")

    for script_type in parser.script_types:
        if script_type != "application/ld+json":
            errors.append(f"executable script found (type={script_type!r})")
    if not parser.script_types:
        errors.append("JSON-LD script missing")
    if re.search(r"\bon[a-z]+\s*=", index, flags=re.I):
        errors.append("inline event handler found")
    if "javascript:" in index.lower():
        errors.append("javascript: URL found")

    blocks = re.findall(
        r'<script type="application/ld\+json">\s*(.*?)\s*</script>',
        index,
        flags=re.S,
    )
    if len(blocks) != 1:
        errors.append(f"expected 1 JSON-LD block, found {len(blocks)}")
    else:
        try:
            data = json.loads(blocks[0])
        except json.JSONDecodeError as exc:
            errors.append(f"JSON-LD did not parse: {exc}")
            data = None
        if isinstance(data, dict):
            graph = data.get("@graph")
            if not isinstance(graph, list):
                errors.append("JSON-LD @graph missing")
                graph = []
            types = [node.get("@type") for node in graph if isinstance(node, dict)]
            for need in ("Person", "WebSite", "SoftwareSourceCode"):
                if need not in types:
                    errors.append(f"JSON-LD missing {need}")
            person = next((n for n in graph if n.get("@type") == "Person"), None)
            if person:
                if person.get("name") != "Edouard Ransome Agbor":
                    errors.append("Person name is not the canonical name")
                if person.get("alternateName") != [
                    "Agbor Edouard Ransome",
                    "Edouard Agbor",
                    "Ed Agbor",
                    "Agbor Edouard",
                ]:
                    errors.append(f"alternateName mismatch: {person.get('alternateName')!r}")
                same = person.get("sameAs") or []
                if any("linkedin" in str(item).lower() for item in same):
                    errors.append("LinkedIn is in sameAs before a URL is set")
                schools = [item.get("name") for item in person.get("alumniOf", []) if isinstance(item, dict)]
                if "Syracuse University" not in schools or "Aston University" not in schools:
                    errors.append(f"alumniOf mismatch: {schools!r}")
            codes = [n for n in graph if n.get("@type") == "SoftwareSourceCode"]
            names = {n.get("name") for n in codes}
            for need in ("RoboVeil", "StayCovered", "IST 691 AI dog image detector"):
                if need not in names:
                    errors.append(f"SoftwareSourceCode missing {need}")
            for code in codes:
                author = code.get("author") or {}
                if author.get("@id") != "https://aer220.github.io/#person":
                    errors.append(f"author @id missing on {code.get('name')}")

    required_ids = {
        "main",
        "top",
        "projects",
        "robotics",
        "awards",
        "education",
        "contact",
        "gritgateway",
        "roboveil",
        "nepem",
        "staycovered",
        "ist691",
        "data360",
        "ed-robot",
    }
    missing_ids = required_ids - parser.ids
    if missing_ids:
        errors.append(f"missing ids: {sorted(missing_ids)}")

    html_files = [ROOT / "index.html", ROOT / "404.html"]
    for html_path in html_files:
        page = PageParser()
        page.feed(html_path.read_text(encoding="utf-8"))
        for ref in page.refs:
            if ref.startswith("#"):
                anchor = ref[1:]
                if anchor and anchor not in page.ids and html_path.name == "index.html":
                    errors.append(f"missing target for {ref} in {html_path.name}")
                continue
            target = local_target(ref)
            if target is None:
                continue
            if not target.is_file():
                errors.append(f"missing file for {ref} from {html_path.name}")

    css = (ROOT / "styles.css").read_text(encoding="utf-8")
    for raw in re.findall(r"url\(([^)]+)\)", css):
        ref = raw.strip("\"' ")
        target = local_target(ref)
        if target is not None and not target.is_file():
            errors.append(f"missing CSS asset {ref}")

    for name in (
        "index.html",
        "404.html",
        "styles.css",
        "robots.txt",
        "sitemap.xml",
        "llms.txt",
        "llms-full.txt",
        "favicon.svg",
        "README.md",
        "assets/edouard-ransome-agbor.jpg",
        "assets/roboveil-live-dashboard.png",
        "assets/roboveil-ocr-redaction.png",
    ):
        if not (ROOT / name).is_file():
            errors.append(f"required file missing: {name}")

    # The words above are in the HTML file itself, so the page does not need JS to show them.
    if len(visible) < 2000:
        errors.append("visible text is too short to be the full page")

    if errors:
        print("FAILED")
        for item in errors:
            print(f" - {item}")
        return 1

    print("OK")
    print(f"visible characters: {len(visible)}")
    print("no em or en dashes, JSON-LD parsed, local files exist, external links allowed")
    print("page text is in the HTML, with no executable script")
    return 0


if __name__ == "__main__":
    sys.exit(main())
