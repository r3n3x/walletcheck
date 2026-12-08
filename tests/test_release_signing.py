"""Release tags are signed. The release workflow refuses any tag that is not signed with the key in
docs/release-signing-key.asc (tools/verify_tag.sh). These tests run the real check with real GnuPG
keys in a throwaway repository, and keep the published fingerprint consistent everywhere."""
import base64
import hashlib
import os
import re
import shutil
import subprocess
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "tools", "verify_tag.sh")
KEYFILE = os.path.join(ROOT, "docs", "release-signing-key.asc")
FINGERPRINT = "435C9DFCE826C46669BF0FBF998782E5F4BFD509"


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


# ---- the published key (no GnuPG needed) -------------------------------------------------
def openpgp_v4_fingerprint(armored):
    """Fingerprint of the first (primary) key in an armored OpenPGP public key block."""
    body = armored.split("-----BEGIN PGP PUBLIC KEY BLOCK-----")[1].split("-----END")[0]
    lines = [l for l in body.strip().splitlines() if l and not l.startswith("=") and ":" not in l]
    data = base64.b64decode("".join(lines))
    tag = data[0]
    assert tag & 0x80
    if tag & 0x40:                                         # new packet format
        assert tag & 0x3F == 6 and data[1] < 192
        length, start = data[1], 2
    else:                                                  # old packet format
        assert (tag >> 2) & 0x0F == 6
        size = {0: 1, 1: 2}[tag & 0x03]
        length, start = int.from_bytes(data[1:1 + size], "big"), 1 + size
    packet = data[start:start + length]
    assert packet[0] == 4                                  # a version 4 key
    return hashlib.sha1(b"\x99" + length.to_bytes(2, "big") + packet).hexdigest().upper()


def test_key_file_is_the_public_release_key():
    text = read("docs", "release-signing-key.asc")
    assert "PRIVATE KEY" not in text and text.count("BEGIN PGP PUBLIC KEY BLOCK") == 1
    assert openpgp_v4_fingerprint(text) == FINGERPRINT


def test_fingerprint_is_the_same_everywhere():
    groups = [FINGERPRINT[i:i + 4] for i in range(0, 40, 4)]
    spaced = " ".join(groups[:5]) + "  " + " ".join(groups[5:])            # the way GnuPG prints it
    assert FINGERPRINT in read(".github", "workflows", "release.yml")
    for doc in (("docs", "VERIFY.md"), ("SECURITY.md",)):
        found = {re.sub(r"\s", "", m) for m in re.findall(r"\b(?:[0-9A-F]{4}\s+){9}[0-9A-F]{4}\b", read(*doc))}
        assert found == {FINGERPRINT}, doc
    assert spaced in read("docs", "VERIFY.md")


def test_workflow_checks_the_signature_before_building():
    build = read(".github", "workflows", "release.yml").split("\n  build:\n")[1].split("\n  testpypi:\n")[0]
    check = f'bash tools/verify_tag.sh "$TAG" docs/release-signing-key.asc {FINGERPRINT}'
    assert check in build
    assert build.index("git merge-base --is-ancestor") < build.index(check) < build.index("python -m build")
    step = build.split("A version tag must be signed with the release key")[1].split("- name:")[0]
    assert "if: github.ref_type == 'tag' || inputs.signed_tag != ''" in step      # never skipped for a tag
    assert 'git fetch --force --no-tags origin "refs/tags/$TAG:refs/tags/$TAG"' in step


# ---- the check itself, with real keys ----------------------------------------------------
needs_gpg = pytest.mark.skipif(not (shutil.which("gpg") and shutil.which("git") and shutil.which("bash")),
                               reason="needs gpg, git and bash")


@pytest.fixture(scope="module")
def world():
    """A repository with tags signed by key A, signed by key B, annotated-unsigned and plain."""
    base = tempfile.mkdtemp(prefix="wc", dir="/tmp")       # short path: GnuPG sockets have a length limit
    home = os.path.join(base, "gnupg")
    os.mkdir(home, 0o700)
    env = dict(os.environ, GNUPGHOME=home, HOME=base, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.com")

    def run(*cmd, cwd=None):
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return r.stdout

    keys = {}
    for name in ("A", "B"):
        run("gpg", "--batch", "--pinentry-mode", "loopback", "--passphrase", "", "--quick-generate-key",
            f"Key {name} <{name}@example.com>", "ed25519", "sign", "1d")
        listing = run("gpg", "--batch", "--with-colons", "--list-keys", f"{name}@example.com")
        fpr = re.search(r"^fpr:+([0-9A-F]{40}):", listing, re.M).group(1)
        path = os.path.join(base, f"{name}.asc")
        with open(path, "w") as f:
            f.write(run("gpg", "--batch", "--armor", "--export", fpr))
        keys[name] = (path, fpr)
    repo = os.path.join(base, "repo")
    run("git", "init", "-q", repo)
    run("git", "commit", "-q", "--allow-empty", "-m", "first", cwd=repo)
    for tag, key in (("signed-a", "A"), ("signed-b", "B")):
        run("git", "-c", f"user.signingkey={keys[key][1]}", "tag", "-s", tag, "-m", tag, cwd=repo)
    run("git", "tag", "-a", "annotated", "-m", "no signature", cwd=repo)
    run("git", "tag", "plain", cwd=repo)
    both = os.path.join(base, "both.asc")
    with open(both, "w") as f:
        f.write(run("gpg", "--batch", "--armor", "--export"))

    def verify(tag, keyfile, fingerprint, own_keyring=False):
        # by default without our keyring: the script must work from the key file alone
        used = env if own_keyring else {k: v for k, v in env.items() if k != "GNUPGHOME"}
        return subprocess.run(["bash", SCRIPT, tag, keyfile, fingerprint], cwd=repo, env=used,
                              capture_output=True, text=True)

    yield {"keys": keys, "both": both, "verify": verify}
    subprocess.run(["gpgconf", "--kill", "gpg-agent"], env=env, capture_output=True)
    shutil.rmtree(base, ignore_errors=True)


@needs_gpg
def test_tag_signed_with_the_release_key_passes(world):
    path, fpr = world["keys"]["A"]
    r = world["verify"]("signed-a", path, fpr)
    assert r.returncode == 0 and f"good signature by release key {fpr}" in r.stdout
    spaced = " ".join(fpr[i:i + 4] for i in range(0, 40, 4)).lower()
    assert world["verify"]("signed-a", path, spaced).returncode == 0      # spaces and case don't matter


@needs_gpg
@pytest.mark.parametrize("tag,reason", [("signed-b", "no valid signature"),          # signed by someone else
                                        ("annotated", "no valid signature"),         # annotated, unsigned
                                        ("plain", "is not signed"),                  # e.g. `git tag v1.2.3`
                                        ("missing", "does not exist")])
def test_other_tags_are_refused(world, tag, reason):
    path, fpr = world["keys"]["A"]
    r = world["verify"](tag, path, fpr)
    assert r.returncode == 1 and reason in r.stderr, r.stderr


@needs_gpg
def test_key_file_must_be_exactly_the_expected_key(world):
    (path_a, fpr_a), (path_b, fpr_b) = world["keys"]["A"], world["keys"]["B"]
    assert world["verify"]("signed-b", path_b, fpr_a).returncode == 1     # swapped key file, pinned fingerprint
    assert world["verify"]("signed-a", path_b, fpr_a).returncode == 1
    r = world["verify"]("signed-a", world["both"], fpr_a)                 # an extra key smuggled into the file
    assert r.returncode == 1 and "exactly the key" in r.stderr
    assert world["verify"]("signed-a", path_a, "1234").returncode == 1


@needs_gpg
def test_real_key_file_imports_and_refuses_foreign_tags(world):
    r = world["verify"]("signed-a", KEYFILE, FINGERPRINT)
    assert r.returncode == 1 and "no valid signature" in r.stderr         # the key imported, the tag is not ours


@needs_gpg
def test_keys_already_on_the_machine_play_no_role(world):
    """With both keys in the machine's own keyring, the result must still depend only on the key file."""
    (path_a, fpr_a), (path_b, fpr_b) = world["keys"]["A"], world["keys"]["B"]
    assert world["verify"]("signed-a", path_a, fpr_a, own_keyring=True).returncode == 0
    assert world["verify"]("signed-b", path_a, fpr_a, own_keyring=True).returncode == 1
    assert world["verify"]("signed-b", path_b, fpr_b, own_keyring=True).returncode == 0
