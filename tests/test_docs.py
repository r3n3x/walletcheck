"""Documentation stays navigable: every relative link and anchor in the Markdown files resolves,
and the README keeps the section anchors that other pages and older links point to."""
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = sorted(os.path.join(d, f) for d in (ROOT, os.path.join(ROOT, "docs"))
              for f in os.listdir(d) if f.endswith(".md"))
# Anchors that existed in the README of 1.3.0. Links from forums and issues may point to them.
README_ANCHORS = ["features", "what-is-checked", "install", "quick-start", "commands", "input-formats",
                  "reading-the-results", "how-the-adaptive-scan-works", "token-lists",
                  "sweeping-funds-optional", "security-model", "limitations", "verification",
                  "contributing", "license"]


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def prose(text):
    """Markdown without fenced code blocks (sample output is not prose)."""
    return re.sub(r"^```.*?^```", "", text, flags=re.M | re.S)


def anchors(path):
    """Heading anchors as GitHub generates them: lower case, punctuation dropped, spaces -> hyphens."""
    out = set()
    for title in re.findall(r"^#{1,6} +(.+?) *$", prose(read(path)), re.M):
        title = re.sub(r"[`*_]", "", title)
        title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title)
        out.add(re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-"))
    return out


GITHUB = "https://github.com/r3n3x/walletcheck/blob/main/"


def links(path):
    """Links to files of this repository, as paths relative to `path`. The README is also the PyPI
    project page, where relative links don't work, so it links to its own files on GitHub."""
    found = re.findall(r"\]\(([^)\s]+)\)", prose(read(path)))
    if os.path.basename(path) == "README.md":
        found = [m[len(GITHUB):] if m.startswith(GITHUB) else m for m in found]
    return [m for m in found if not re.match(r"(https?:|mailto:)", m)]


def test_docs_were_found():
    names = {os.path.relpath(p, ROOT) for p in DOCS}
    assert {"README.md", "CHANGELOG.md", "SECURITY.md", "CONTRIBUTING.md"} <= names
    assert {os.path.join("docs", n) for n in ("INSTALL.md", "USAGE.md", "TOKENS.md", "SWEEP.md")} <= names


@pytest.mark.parametrize("path", DOCS, ids=lambda p: os.path.relpath(p, ROOT))
def test_relative_links_and_anchors_resolve(path):
    broken = []
    for link in links(path):
        target, _, anchor = link.partition("#")
        dest = os.path.normpath(os.path.join(os.path.dirname(path), target)) if target else path
        if not os.path.exists(dest):
            broken.append(f"{link}: no such file")
        elif anchor and dest.endswith(".md") and anchor not in anchors(dest):
            broken.append(f"{link}: no such heading")
        elif not dest.startswith(ROOT + os.sep):
            broken.append(f"{link}: points outside the repository")
    assert not broken, broken


def test_readme_links_work_on_pypi():
    """No relative file links in the README: on the PyPI project page they would be dead."""
    found = re.findall(r"\]\(([^)\s]+)\)", prose(read(os.path.join(ROOT, "README.md"))))
    assert len([m for m in found if m.startswith(GITHUB)]) >= 15
    assert not [m for m in found if not re.match(r"(https?://|#)", m)]


RAW = "https://raw.githubusercontent.com/r3n3x/walletcheck/main/"


def test_readme_images_exist_and_are_described():
    """Images use absolute URLs (so they also show on PyPI), point to files in this repository,
    and have a text description for people who can't see them."""
    images = re.findall(r"!\[([^\]]*)\]\(([^)\s]+)\)", read(os.path.join(ROOT, "README.md")))
    own = [(alt, url) for alt, url in images if "img.shields.io" not in url and "/actions/workflows/" not in url]
    assert own, "the README demo is missing"
    for alt, url in own:
        assert url.startswith(RAW), url
        assert os.path.isfile(os.path.join(ROOT, url[len(RAW):])), url
        assert len(alt) >= 40, "describe the image in the alt text"


def test_readme_keeps_its_section_anchors():
    assert not [a for a in README_ANCHORS if a not in anchors(os.path.join(ROOT, "README.md"))]


def test_readme_starts_with_the_quick_start():
    """The first screen: what it is, then how to run it, before any reference material."""
    head = read(os.path.join(ROOT, "README.md")).split("## Features")[0]
    for needed in ("## Quick start", "walletcheck selftest", "walletcheck scan", "walletcheck derive",
                   "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about",
                   "pip install walletcheck\n"):
        assert needed in head, needed
    assert len(head.splitlines()) <= 45
    assert head.index("docs/demo.gif") < head.index("## Quick start")       # the demo comes before any instructions
