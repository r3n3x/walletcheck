"""The version must be the same in the code, the README and the newest released CHANGELOG entry.
Changes that are merged but not released yet are collected under "## Unreleased" at the top."""
import os
import re

import walletcheck as W

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def test_readme_shows_current_version():
    assert f"Current version: **{W.__version__}**" in read("README.md")


def test_changelog_newest_entry_is_current_version():
    entries = re.findall(r"^## (\S+)", read("CHANGELOG.md"), re.M)
    assert entries.count("Unreleased") <= 1 and "Unreleased" not in entries[1:]   # only at the top
    released = [e for e in entries if e != "Unreleased"]
    assert released[0] == W.__version__


def test_changelog_versions_are_newest_first():
    released = [e for e in re.findall(r"^## (\S+)", read("CHANGELOG.md"), re.M) if e != "Unreleased"]
    as_numbers = [tuple(int(x) for x in e.split(".")) for e in released]
    assert as_numbers == sorted(as_numbers, reverse=True) and len(set(as_numbers)) == len(as_numbers)
