"""tools/release_assets.py: checksums, hash-pinned requirements and release notes for a release.
Also checks the two committed lockfiles themselves."""
import hashlib
import importlib.util
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("release_assets", os.path.join(ROOT, "tools", "release_assets.py"))
RA = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RA)


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def pins(text):
    """{name: [versions]} of a requirements file ('name==version' lines, with or without markers)."""
    out = {}
    for name, version in re.findall(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s;\\]+)", text, re.M):
        out.setdefault(name.lower().replace("_", "-"), []).append(version)
    return out


# ---- the committed lockfiles -------------------------------------------------------------
@pytest.mark.parametrize("lock", list(RA.LOCKS))
def test_lockfile_pins_everything_by_hash(lock):
    text = read(lock)
    blocks = re.split(r"\n(?=[A-Za-z0-9])", "\n" + text)
    reqs = [b for b in blocks if re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*==", b)]
    assert len(reqs) >= 20
    for block in reqs:
        assert re.search(r"--hash=sha256:[0-9a-f]{64}", block), block.splitlines()[0]
    lines = [l for l in text.splitlines() if l.strip() and not l.lstrip().startswith(("#", "--hash"))]
    assert all(re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*==\S+", l) for l in lines), "only exact pins are allowed"
    assert not re.search(r"https?://|git\+|^-e |--index-url|--extra-index-url|--find-links", text, re.M)
    assert "walletcheck==" not in text


def test_lockfiles_cover_the_declared_dependencies():
    from packaging.requirements import Requirement
    try:
        import tomllib
    except ImportError:                                   # Python 3.10
        pytest.skip("needs tomllib (Python 3.11+)")
    project = tomllib.loads(read("pyproject.toml"))["project"]
    base, sweep = pins(read("requirements-lock.txt")), pins(read("requirements-sweep-lock.txt"))
    for locked, declared in ((base, project["dependencies"]),
                             (sweep, project["dependencies"] + project["optional-dependencies"]["sweep"])):
        for dep in map(Requirement, declared):
            versions = locked.get(dep.name.lower())
            assert versions, f"{dep.name} is not in the lockfile"
            assert all(dep.specifier.contains(v) for v in versions), f"{dep.name} {versions} violates {dep.specifier}"
    assert set(base) < set(sweep)                          # the sweep lock is the base plus the signing libraries
    assert {"embit", "eth-account"} <= set(sweep) - set(base)


# ---- release assets ----------------------------------------------------------------------
@pytest.fixture
def built(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "walletcheck-9.8.7-py3-none-any.whl").write_bytes(b"wheel bytes")
    (dist / "walletcheck-9.8.7.tar.gz").write_bytes(b"sdist bytes")
    monkeypatch.chdir(tmp_path)
    return dist


def test_assets_for_a_release(built, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(RA, "changelog_section", lambda text, version: "- Something new.")
    RA.main("9.8.7")
    out = tmp_path / "release-assets"
    assert sorted(os.listdir(out)) == ["RELEASE_NOTES.md", "SHA256SUMS", "requirements-9.8.7.txt",
                                       "requirements-sweep-9.8.7.txt", "walletcheck-9.8.7-py3-none-any.whl",
                                       "walletcheck-9.8.7.tar.gz"]
    wheel, sdist = hashlib.sha256(b"wheel bytes").hexdigest(), hashlib.sha256(b"sdist bytes").hexdigest()
    assert (out / "SHA256SUMS").read_text() == (f"{wheel}  walletcheck-9.8.7-py3-none-any.whl\n"
                                                f"{sdist}  walletcheck-9.8.7.tar.gz\n")
    for name, lock in (("requirements-9.8.7.txt", "requirements-lock.txt"),
                       ("requirements-sweep-9.8.7.txt", "requirements-sweep-lock.txt")):
        text = (out / name).read_text()
        block = text.split("walletcheck==9.8.7 \\\n", 1)[1]
        assert f"--hash=sha256:{wheel}" in block.split("\n\n")[0] and f"--hash=sha256:{sdist}" in block
        assert pins(text) == {**pins(read(lock)), "walletcheck": ["9.8.7"]}       # the lock plus walletcheck
        assert read(lock).rstrip("\n") in text                                    # the lock is kept verbatim
    notes = (out / "RELEASE_NOTES.md").read_text()
    assert notes.startswith("- Something new.") and wheel in notes and "blob/v9.8.7/docs/VERIFY.md" in notes
    assert "releases/download/v9.8.7/requirements-9.8.7.txt" in notes


def test_anything_unexpected_in_dist_stops_the_release(built):
    (built / "walletcheck-9.8.6-py3-none-any.whl").write_bytes(b"old")
    with pytest.raises(SystemExit, match="expected exactly"):
        RA.main("9.8.7")


def test_wrong_version_in_dist_stops_the_release(built):
    with pytest.raises(SystemExit, match="expected exactly"):
        RA.main("9.8.8")


CHANGELOG = "# Changelog\n\n## Unreleased\n\n- Next thing.\n\n## 1.3.1 - 2026-12-08\n\n- One.\n- Two.\n\n## 1.3.0 - 2026-10-29\n\n- Old.\n"


def test_changelog_section():
    assert RA.changelog_section(CHANGELOG, "1.3.1") == "- One.\n- Two."
    assert RA.changelog_section(CHANGELOG, "1.3.0") == "- Old."
    assert RA.changelog_section(CHANGELOG, "1.3.1.dev42") == "- One.\n- Two."     # rehearsal of a released version
    assert RA.changelog_section(CHANGELOG, "1.4.0.dev7") == "- Next thing."       # rehearsal before the bump
    with pytest.raises(SystemExit):
        RA.changelog_section(CHANGELOG, "1.4.0")          # a real release needs its own section
    with pytest.raises(SystemExit):
        RA.changelog_section(CHANGELOG, "1.3")            # no prefix matches


def test_every_released_version_has_release_notes():
    changelog = read("CHANGELOG.md")
    for version in re.findall(r"^## (\d+\.\d+\.\d+)", changelog, re.M):
        assert RA.changelog_section(changelog, version)


def test_strict_requirements_refuses_a_lock_without_hashes():
    with pytest.raises(SystemExit):
        RA.strict_requirements("requests==2.0\nidna==3.0 \\\n    --hash=sha256:" + "a" * 64 + "\n", "1.0.0", ["b" * 64], "r.txt")
    with pytest.raises(SystemExit):
        RA.strict_requirements("walletcheck==1.0.0 \\\n    --hash=sha256:" + "a" * 64 + "\n", "1.0.0", ["b" * 64], "r.txt")
