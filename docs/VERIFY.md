# Verify a release

[← Back to the README](../README.md)

walletcheck asks you to type in seed phrases. You should not have to trust the author for that. Every release can be checked: that the package you downloaded is the one that was built in public, and that it contains exactly the code you can read in this repository.

| Check | What it proves | Available |
|---|---|---|
| [1. Package against source](#1-compare-the-package-with-the-source) | The code inside the package is the code in the git tag | from 1.3.1 |
| [2. Build provenance on PyPI](#2-build-provenance-on-pypi) | The file was built and uploaded by this repository's release workflow, not by a person | from 1.3.1 |
| [3. Checksums](#3-checksums) | Your download is the file that the workflow built | from 1.3.1 |
| [4. Build provenance on GitHub](#4-build-provenance-on-github) | Same as 2, checked with GitHub's own tool | releases after 1.3.1 |
| [5. Hash-pinned install](#5-install-with-every-dependency-pinned-by-hash) | Every dependency file is exactly the one that was pinned and tested | releases after 1.3.1 |

The commands use version `1.3.1` as the example. Replace it with the version you want to check. None of them installs walletcheck or needs your secrets.

## How a release is made

1. The maintainer pushes a version tag, for example `v1.3.1`.
2. The public workflow [`release.yml`](../.github/workflows/release.yml) runs the test suite, checks that the tag matches the version in the code and is on `main`, builds the package, installs it into a clean environment and runs it.
3. After the maintainer approves, the workflow uploads the package to PyPI with [Trusted Publishing](https://docs.pypi.org/trusted-publishers/). PyPI accepts the upload because it comes from that workflow in this repository. No upload password or token is stored anywhere.
4. PyPI and GitHub record signed build provenance: which repository, workflow and commit produced each file.
5. The workflow prepares a GitHub Release with the same files, their checksums and hash-pinned requirements files.

Every run is public: [Actions, `release`](https://github.com/r3n3x/walletcheck/actions/workflows/release.yml).

## 1. Compare the package with the source

This is the check that matters most, and it needs no special tool. It downloads the package from PyPI without installing it, fetches the tagged source, and compares the files.

```bash
V=1.3.1
python3 -m pip download "walletcheck==$V" --no-deps --only-binary :all: -d wc-check
git clone --quiet --depth 1 --branch "v$V" https://github.com/r3n3x/walletcheck.git wc-check/source
unzip -q "wc-check/walletcheck-$V-py3-none-any.whl" -d wc-check/package
for f in walletcheck.py walletcheck_sweep.py walletcheck_tokens/__init__.py walletcheck_tokens/tokens.csv; do
  cmp "wc-check/package/$f" "wc-check/source/$f" && echo "identical: $f"
done
ls wc-check/package
```

You should see four `identical:` lines. The `ls` shows everything the package contains: the two code files, the token list folder and a `dist-info` folder with metadata. Nothing else is shipped. You can now read `wc-check/source/walletcheck.py` knowing it is what `pip install walletcheck==1.3.1` runs.

The test suite makes the same comparison for every change ([`tests/test_packaging.py`](../tests/test_packaging.py)).

## 2. Build provenance on PyPI

PyPI stores a signed statement for each file saying which repository and workflow built it.

**In the browser:** open [pypi.org/project/walletcheck](https://pypi.org/project/walletcheck/#files), go to "Download files" and open the details of a file. The provenance section must name the repository `r3n3x/walletcheck` and the workflow `release.yml`.

**On the command line:**

```bash
python3 -m venv wc-verify && wc-verify/bin/pip install pypi-attestations
wc-verify/bin/pypi-attestations verify pypi --repository https://github.com/r3n3x/walletcheck \
    pypi:walletcheck-1.3.1-py3-none-any.whl
```

It must answer `OK: walletcheck-1.3.1-py3-none-any.whl`. The check fails if the file was built anywhere other than in this repository.

## 3. Checksums

```bash
shasum -a 256 wc-check/walletcheck-1.3.1-py3-none-any.whl       # Linux: sha256sum
```

Compare the result with:

- the `SHA256SUMS` file on the [GitHub Release](https://github.com/r3n3x/walletcheck/releases) of that version (releases after 1.3.1), or
- the "Package checksums" section at the bottom of that version's run under [Actions, `release`](https://github.com/r3n3x/walletcheck/actions/workflows/release.yml).

For 1.3.1 the checksums are:

```
4ee04b4925dbe06dcfd781bd91f2358367576ea1309194250b5e8470a38e591f  walletcheck-1.3.1-py3-none-any.whl
c65e95c46f12cc173af8b87ff666cab6077d7b2e377013d85940507f8c78948b  walletcheck-1.3.1.tar.gz
```

## 4. Build provenance on GitHub

For releases after 1.3.1, GitHub also stores build provenance. Check a downloaded file with a current [GitHub CLI](https://cli.github.com):

```bash
gh attestation verify walletcheck-X.Y.Z-py3-none-any.whl --repo r3n3x/walletcheck \
    --signer-workflow r3n3x/walletcheck/.github/workflows/release.yml \
    --source-ref refs/tags/vX.Y.Z
```

The command ends without an error if the file was built by this repository's release workflow from exactly that tag. For any other file, or a file that was changed afterwards, it stops with an error. `--source-ref` matters: it ties the file to the release tag, so a test build from a branch can't pass as a release.

The release workflow runs this same check on every file before it prepares the release.

## 5. Install with every dependency pinned by hash

A normal `pip install walletcheck` takes the newest allowed version of each dependency. If you want to install exactly the files that were pinned, with pip refusing anything that doesn't match its recorded hash:

```bash
python3 -m venv ~/walletcheck-venv
~/walletcheck-venv/bin/pip install --require-hashes \
    -r https://github.com/r3n3x/walletcheck/releases/download/vX.Y.Z/requirements-X.Y.Z.txt
```

Use `requirements-sweep-X.Y.Z.txt` to include the libraries for `walletcheck sweep`. Both files are attached to each GitHub Release after 1.3.1. They list walletcheck itself and every dependency, direct and indirect, each with the SHA-256 hashes of its files.

The dependency pins come from the two lockfiles in the repository, [`requirements-lock.txt`](../requirements-lock.txt) and [`requirements-sweep-lock.txt`](../requirements-sweep-lock.txt). To use them with a local copy of the code:

```bash
git clone https://github.com/r3n3x/walletcheck.git ~/walletcheck
python3 -m venv ~/walletcheck-venv
~/walletcheck-venv/bin/pip install --require-hashes -r ~/walletcheck/requirements-sweep-lock.txt
~/walletcheck-venv/bin/pip install --no-deps -e ~/walletcheck
~/walletcheck-venv/bin/walletcheck selftest
```

The lockfiles are installed and tested on every change for Python 3.10 to 3.13, and checked twice a month against the public vulnerability database.

## What these checks do not cover

- They show that the package matches the public source and was built from it. Whether the source does what it says is a separate question: read it, and run `walletcheck selftest`.
- Hash pinning protects against a dependency file being swapped. It does not make the dependencies themselves trustworthy. walletcheck has two direct runtime dependencies, `bip-utils` and `requests`; a test fails if a third is added without the documentation being updated.
- Your own computer is outside the scope: see "What it can't protect against" in the [README](../README.md#security-model).
