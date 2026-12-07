"""The package that would be uploaded to PyPI: build the sdist and the wheel exactly like the
release workflow does and check what is inside. Offline: uses the installed setuptools."""
import email
import os
import shutil
import subprocess
import sys
import tarfile
import zipfile

import pytest

import walletcheck as W

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = ["pyproject.toml", "README.md", "LICENSE", "walletcheck.py", "walletcheck_sweep.py", "walletcheck_tokens"]


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    pytest.importorskip("build")
    src, out = tmp_path_factory.mktemp("src"), tmp_path_factory.mktemp("dist")
    for name in SOURCES:                                # a clean copy: nothing is left in the repository
        path = os.path.join(ROOT, name)
        (shutil.copytree if os.path.isdir(path) else shutil.copy)(path, src / name)
    shutil.rmtree(src / "walletcheck_tokens" / "__pycache__", ignore_errors=True)
    r = subprocess.run([sys.executable, "-m", "build", "--no-isolation", "--outdir", str(out), str(src)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    wheel = [f for f in os.listdir(out) if f.endswith(".whl")]
    sdist = [f for f in os.listdir(out) if f.endswith(".tar.gz")]
    assert len(wheel) == 1 and len(sdist) == 1, os.listdir(out)
    return str(out / wheel[0]), str(out / sdist[0])


def repo_bytes(name):
    with open(os.path.join(ROOT, name), "rb") as f:
        return f.read()


def test_wheel_contains_the_code_and_the_token_list(dist):
    with zipfile.ZipFile(dist[0]) as z:
        names = set(z.namelist())
        for name in ("walletcheck.py", "walletcheck_sweep.py", "walletcheck_tokens/__init__.py",
                     "walletcheck_tokens/tokens.csv"):
            assert name in names, name
            assert z.read(name) == repo_bytes(name), f"{name} differs from the repository"
        assert any(n.endswith("licenses/LICENSE") for n in names)
        extra = [n for n in names if ".dist-info/" not in n and not n.startswith("walletcheck")]
        assert not extra, extra                                         # nothing unexpected is shipped
        assert not [n for n in names if n.startswith("tests/") or n.endswith(".pyc")]


def test_sdist_contains_the_code_and_the_token_list(dist):
    with tarfile.open(dist[1]) as t:
        names = {n.split("/", 1)[1]: n for n in t.getnames() if "/" in n}
        for name in ("walletcheck.py", "walletcheck_sweep.py", "walletcheck_tokens/tokens.csv", "LICENSE",
                     "README.md", "pyproject.toml"):
            assert name in names, name
            assert t.extractfile(names[name]).read() == repo_bytes(name), f"{name} differs from the repository"


def metadata(wheel):
    with zipfile.ZipFile(wheel) as z:
        name = [n for n in z.namelist() if n.endswith(".dist-info/METADATA")][0]
        return email.message_from_bytes(z.read(name))


def test_metadata_for_pypi(dist):
    m = metadata(dist[0])
    assert m["Name"] == "walletcheck" and m["Version"] == W.__version__
    assert dist[0].endswith(f"walletcheck-{W.__version__}-py3-none-any.whl")       # pure Python, any platform
    assert m["Requires-Python"] == "<3.14,>=3.10"
    assert m["License-Expression"] == "Unlicense"
    assert m["Description-Content-Type"] == "text/markdown"
    assert set(m.get_all("Provides-Extra")) == {"sweep", "test"}
    urls = dict(u.split(", ", 1) for u in m.get_all("Project-URL"))
    assert {"Homepage", "Source", "Changelog", "Issues"} <= set(urls)
    assert all(u.startswith("https://github.com/r3n3x/walletcheck") for u in urls.values())


def test_runtime_dependencies_are_only_the_documented_ones(dist):
    """A new runtime dependency is a supply-chain decision: it must be made on purpose."""
    requires = metadata(dist[0]).get_all("Requires-Dist")
    runtime = sorted(r.split(";")[0].strip() for r in requires if "extra ==" not in r)
    assert runtime == ["bip-utils<3,>=2.9", "requests[socks]>=2.28"]
    sweep = sorted(r.split(";")[0].strip() for r in requires if 'extra == "sweep"' in r)
    assert sweep == ["embit>=0.8", "eth-account>=0.10"]


def test_readme_is_the_pypi_description(dist):
    body = metadata(dist[0]).get_payload(decode=True).decode("utf-8")
    assert body.strip() == repo_bytes("README.md").decode("utf-8").strip()
