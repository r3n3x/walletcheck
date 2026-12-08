#!/usr/bin/env python3
"""Assemble the files that are attached to a GitHub Release, from the built packages in dist/.

  SHA256SUMS                     checksums of the wheel and the sdist
  requirements-X.Y.Z.txt         walletcheck X.Y.Z and every dependency, pinned by hash
  requirements-sweep-X.Y.Z.txt   the same, including the libraries for `walletcheck sweep`
  RELEASE_NOTES.md               this version's CHANGELOG section plus the checksums (release text)

Used by .github/workflows/release.yml:  python tools/release_assets.py 1.4.0
Only the standard library is used."""
import hashlib
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "https://github.com/r3n3x/walletcheck"
LOCKS = {"requirements-lock.txt": "requirements-{v}.txt",
         "requirements-sweep-lock.txt": "requirements-sweep-{v}.txt"}


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def changelog_section(changelog, version):
    """The body of '## <version> ...' in CHANGELOG.md. A rehearsal version (1.2.3.dev4) uses the
    section of 1.2.3, or 'Unreleased' if that does not exist yet."""
    base = re.sub(r"\.dev\d+$", "", version)
    for name in (base, "Unreleased") if base != version else (version,):
        m = re.search(rf"^## {re.escape(name)}(?: [^\n]*)?\n(.*?)(?=^## |\Z)", changelog, re.M | re.S)
        if m and m.group(1).strip():
            return m.group(1).strip()
    raise SystemExit(f"CHANGELOG.md has no section for {version}")


def strict_requirements(lock_text, version, package_hashes, name):
    """A lockfile plus walletcheck itself, so one `pip install --require-hashes -r` installs a
    fully verified walletcheck."""
    pins = [l for l in lock_text.splitlines() if re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]*==", l)]
    if not pins or any(l.lower().startswith("walletcheck==") for l in pins):
        raise SystemExit("unexpected lockfile content")
    if lock_text.count("--hash=sha256:") < len(pins):
        raise SystemExit("lockfile has pins without hashes")
    head = [f"# walletcheck {version} with every dependency pinned by hash.",
            f"# Install:  pip install --require-hashes -r {name}",
            f"# How to verify a release: {REPO}/blob/main/docs/VERIFY.md",
            f"walletcheck=={version} \\"]
    hashes = [f"    --hash=sha256:{h}" for h in sorted(package_hashes)]
    return "\n".join(head) + "\n" + " \\\n".join(hashes) + "\n" + lock_text.rstrip("\n") + "\n"


def release_notes(section, version, sums):
    tag = "main" if ".dev" in version else f"v{version}"
    return (f"{section}\n\n## Verify this release\n\n"
            f"SHA-256 checksums of the files below, which are the same files as on "
            f"[PyPI](https://pypi.org/project/walletcheck/{version}/):\n\n```\n{sums}```\n\n"
            f"How to check the checksums, the build provenance and the tag signature: "
            f"[docs/VERIFY.md]({REPO}/blob/{tag}/docs/VERIFY.md).\n\n"
            f"Install with every dependency pinned by hash:\n\n```bash\n"
            f"pip install --require-hashes -r {REPO}/releases/download/v{version}/requirements-{version}.txt\n```\n")


def main(version, dist="dist", out="release-assets"):
    files = sorted(os.listdir(dist))
    wheel = [f for f in files if f == f"walletcheck-{version}-py3-none-any.whl"]
    sdist = [f for f in files if f == f"walletcheck-{version}.tar.gz"]
    if len(files) != 2 or not wheel or not sdist:
        raise SystemExit(f"expected exactly the wheel and the sdist of {version} in {dist}/, found {files}")
    os.makedirs(out, exist_ok=True)
    hashes = {}
    for f in files:
        shutil.copy(os.path.join(dist, f), os.path.join(out, f))
        hashes[f] = sha256(os.path.join(dist, f))
    sums = "".join(f"{hashes[f]}  {f}\n" for f in files)
    with open(os.path.join(out, "SHA256SUMS"), "w", encoding="utf-8") as f:
        f.write(sums)
    for lock, target in LOCKS.items():
        with open(os.path.join(ROOT, lock), encoding="utf-8") as f:
            text = strict_requirements(f.read(), version, hashes.values(), target.format(v=version))
        with open(os.path.join(out, target.format(v=version)), "w", encoding="utf-8") as f:
            f.write(text)
    with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as f:
        notes = release_notes(changelog_section(f.read(), version), version, sums)
    with open(os.path.join(out, "RELEASE_NOTES.md"), "w", encoding="utf-8") as f:
        f.write(notes)
    print(sums, end="")
    print("assets:", ", ".join(sorted(os.listdir(out))))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: release_assets.py VERSION   (run from the repository root, after `python -m build`)")
    main(sys.argv[1])
