"""The README demo: the committed recording is what the recording script would accept, and it
contains nothing private. The script's own safety checks are tested too."""
import importlib.util
import json
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("demo_record", os.path.join(ROOT, "docs", "demo_record.py"))
try:
    D = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(D)
except ImportError:                                        # no pty/termios, e.g. on Windows
    pytest.skip("the recording script needs a Unix terminal", allow_module_level=True)


def cast():
    with open(os.path.join(ROOT, "docs", "demo.cast"), encoding="utf-8") as f:
        lines = [json.loads(l) for l in f]
    return lines[0], lines[1:]


def transcript():
    return "".join(text for _, kind, text in cast()[1] if kind == "o")


def test_recording_matches_the_script():
    header, events = cast()
    assert header == {"version": 2, "width": D.COLS, "height": D.ROWS}       # no timestamp, no environment
    text = transcript()
    assert "walletcheck " + " ".join(D.ARGS) in re.sub(r"\x1b\[[0-9;]*m", "", text)
    assert D.COMMENT in text
    times = [t for t, _, _ in events]
    assert times == sorted(times) and 10 <= times[-1] <= 22                  # short enough to watch
    assert max(b - a for a, b in zip(times, times[1:])) <= 2.0               # no dead air


def test_recording_shows_the_whole_story():
    text = transcript()
    for needed in ("Input is hidden (nothing is shown)", "Item 1: ", "seed12 -> BIP39", "Step 2/3 - Checking public addresses online",
                   "[1] BALANCES FOUND", "[2] USED BEFORE, NOW EMPTY", "[3] NO HISTORY AT ALL", "Lookup failures: 0"):
        assert needed in text, needed
    found = text.split("[1] BALANCES FOUND")[1].split("[2]")[0]
    assert "->" in found and "None on the checked" not in found            # the demo finds something


def test_recording_contains_nothing_private():
    text = transcript()
    assert D.problems(text, 0, "/nonexistent-work-folder", private={"the seed": [D.SEED]}) == []
    assert D.SEED not in text and text.count("abandon") == 2                 # only the shortened mention
    for pattern in (r"/home/", r"/Users/", r"/root\b", r"/tmp/", r"/var/", r"[A-Za-z]:\\", r"\S+@\S+", r"BEGIN [A-Z ]*PRIVATE",
                    r"\b[5KL][1-9A-HJ-NP-Za-km-z]{50,51}\b", r"\b[xyz]prv[1-9A-HJ-NP-Za-km-z]{50,}"):
        assert not re.search(pattern, text), pattern
    addresses = set(re.findall(r"0x[0-9a-fA-F]{40}", text))
    assert addresses == {"0x9858EfFD232B4033E47d90003D41EC34EcaEda94"}       # the test seed's well-known first address


def test_gif_is_a_small_gif():
    path = os.path.join(ROOT, "docs", "demo.gif")
    with open(path, "rb") as f:
        assert f.read(6) == b"GIF89a"
    assert 20_000 < os.path.getsize(path) < 1_000_000


GOOD = ("...\n[1] BALANCES FOUND\n  -> 1 AVAX\n[2] USED BEFORE, NOW EMPTY\n[3] NO HISTORY AT ALL\n"
        "Full per-address results: balances.csv   Lookup failures: 0\n")


def test_script_accepts_a_clean_run():
    assert D.problems(GOOD, 0, "/nonexistent-work-folder") == []


def test_ordinary_words_are_not_mistaken_for_a_user_or_host_name(monkeypatch):
    """A user called "test" or a host called "line" must not make every recording look like a leak."""
    monkeypatch.setattr(D.getpass, "getuser", lambda: "test")
    monkeypatch.setattr(D.socket, "gethostname", lambda: "line")
    monkeypatch.setattr(D.os.path, "expanduser", lambda p: "/home/test")
    text = GOOD + "a real scan with the public test seed\n  line   1: seed12 -> BIP39\n"
    assert D.problems(text, 0, "/nonexistent-work-folder") == []
    assert any("home folder" in f for f in D.problems(text + "Saved /home/test/balances.csv\n", 0, "/w/x"))
    assert any("user name" in f for f in D.problems(text + "Saved /Users/test/balances.csv\n", 0, "/w/x"))
    assert any("user name" in f or "host name" in f for f in D.problems(text + "test@line:~$ \n", 0, "/w/x"))


def test_missing_user_database_does_not_break_the_check(monkeypatch):
    def no_user():
        raise KeyError("getpwuid(): uid not found")
    monkeypatch.setattr(D.getpass, "getuser", no_user)
    assert D.problems(GOOD, 0, "/nonexistent-work-folder") == []


@pytest.mark.parametrize("text,code,expected", [
    (GOOD, 1, "exit code 1"),
    (GOOD + "!!! 2 lookup(s) FAILED\n", 0, "a lookup failed"),
    (GOOD.replace("...", "  line 1 m/44'/133'/0'/0/*  checked 10  unused  (1 lookup failures)"), 0, "a lookup failed"),
    (GOOD.replace("[3] NO HISTORY AT ALL", ""), 0, "is missing"),
    (GOOD + D.SEED + "\n", 0, "would contain the seed"),
    (GOOD + "x" * (D.COLS + 1) + "\n", 0, "would wrap"),
])
def test_script_refuses_a_bad_run(text, code, expected):
    found = D.problems(text, code, "/nonexistent-work-folder")
    assert any(expected in f for f in found), found


def test_script_refuses_its_own_working_folder():
    assert any("working folder" in f for f in D.problems(GOOD + "/some/work/dir/balances.csv\n", 0, "/some/work/dir"))
