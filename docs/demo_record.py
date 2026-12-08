#!/usr/bin/env python3
"""Record the README demo: a real `walletcheck scan` with the public BIP39 test seed.

    python3 docs/demo_record.py                # writes docs/demo.cast (takes several minutes)
    agg --font-family "DejaVu Sans Mono" --font-size 14 --theme github-dark \\
        --last-frame-duration 6 docs/demo.cast docs/demo.gif

The scan is real: the addresses are looked up online while this script runs. Two things are
staged, and only these two: the shell prompt and the typing of the command are drawn by this
script, and waiting time is shortened (no pause is longer than MAX_IDLE seconds).

The seed is typed into walletcheck's hidden prompt, so it never appears in the recording. It is
the publicly known test seed anyway. The script refuses to write a recording that contains the
seed, a local path, the user name or the host name, or in which a lookup failed.

Needs: walletcheck on the PATH (or --walletcheck PATH), Linux or macOS. To turn the recording
into a GIF: agg, https://docs.asciinema.org/manual/agg/ (brew install agg). Standard library only."""
import argparse
import codecs
import fcntl
import getpass
import json
import os
import pty
import select
import shutil
import socket
import struct
import sys
import tempfile
import termios
import time

SEED = "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about"
ARGS = ["scan", "--chains", "avalanche"]
COMMENT = '# a real scan with the public test seed "abandon abandon ... about", waiting time shortened'
COLS, ROWS = 106, 36
MAX_IDLE = 0.35          # seconds: longest pause kept between two pieces of output
TYPING = 0.035           # seconds per typed character
PROMPT = "\x1b[1;32m$\x1b[0m "
# (text walletcheck prints, what is answered, pause before answering)
ANSWERS = [("Item 1: ", SEED + "\n", 1.6),                 # the seed, into the hidden prompt
           ("(Enter = none): ", "\n", 0.9),                # no passphrase
           ("Item 2: ", "\n", 0.9)]                        # empty prompt: start


def record(walletcheck):
    events, clock = [], 0.0

    def show(text, pause=0.0):
        nonlocal clock
        clock += pause
        events.append([round(clock, 3), "o", text])

    def type_line(text):
        show(PROMPT, 0.5)
        for ch in text:
            show(ch, TYPING)
        show("\r\n", 0.4)

    type_line(COMMENT)
    type_line("walletcheck " + " ".join(ARGS))

    work = tempfile.mkdtemp(prefix="demo")                 # results files and config stay out of the way
    env = dict(os.environ, HOME=work, XDG_CONFIG_HOME=os.path.join(work, "config"), TERM="xterm-256color",
               COLUMNS=str(COLS), LINES=str(ROWS))
    pid, fd = pty.fork()
    if pid == 0:                                           # the child: becomes walletcheck
        try:
            fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLS, 0, 0))    # terminal size
            os.chdir(work)
            os.execvpe(walletcheck, [walletcheck] + ARGS, env)
        finally:
            os._exit(127)                                  # only reached if walletcheck could not be started
    decode = codecs.getincrementaldecoder("utf-8")("replace").decode       # a character can span two reads
    transcript, pending, last = "", list(ANSWERS), time.monotonic()
    try:
        while True:
            ready, _, _ = select.select([fd], [], [], 900)
            if not ready:
                raise SystemExit("no output for 15 minutes, giving up")
            try:
                data = os.read(fd, 65536)
            except OSError:                                # Linux: the pty closes when the program ends
                break
            if not data:
                break
            now = time.monotonic()
            text = decode(data)
            show(text, min(now - last, MAX_IDLE))
            last, transcript = now, transcript + text
            if pending and transcript.endswith(pending[0][0]):
                _, answer, pause = pending.pop(0)
                clock += pause                             # the viewer sees a short pause, then the reply
                os.write(fd, answer.encode())
                last = time.monotonic()
    finally:
        os.close(fd)
        _, status = os.waitpid(pid, 0)
        shutil.rmtree(work, ignore_errors=True)
    show(PROMPT, 0.3)
    return events, transcript, os.waitstatus_to_exitcode(status), work


def private_strings(work):
    """Things that must not appear in a recording, with the form in which they would show up.
    The user and host name are only looked for inside a path or a user@host pair: as bare words they
    can be ordinary words of the output (a user called "test" or "line")."""
    home = os.path.expanduser("~")
    try:
        user = getpass.getuser()
    except Exception:                                      # e.g. a container without a user database
        user = ""
    host = socket.gethostname()
    private = {"the seed": [SEED], "the home folder": [home], "the working folder": [work],
               "a temp folder": [tempfile.gettempdir() + os.sep],
               "the user name": [f"/{user}/", f"\\{user}\\", f"{user}@"] if user else [],
               "the host name": [f"@{host}", f"{host}:"] if host else []}
    return {what: [v for v in values if v and len(v) > 3] for what, values in private.items()}


def problems(transcript, code, work, private=None):
    found = []
    if code != 0:
        found.append(f"walletcheck ended with exit code {code}")
    if "FAILED" in transcript or "lookup failure" in transcript:
        found.append("a lookup failed during the scan: run the recording again")
    for needle in ("[1] BALANCES FOUND", "[2] USED BEFORE, NOW EMPTY", "[3] NO HISTORY AT ALL"):
        if needle not in transcript:
            found.append(f"the results section {needle!r} is missing")
    for what, values in (private_strings(work) if private is None else private).items():
        if any(value in transcript for value in values):
            found.append(f"the recording would contain {what}")
    if any(len(line) > COLS for line in transcript.replace("\r", "").split("\n")):
        found.append(f"a line is wider than {COLS} columns and would wrap")
    return found


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--walletcheck", default="walletcheck", help="the walletcheck program to record (default: from PATH)")
    ap.add_argument("--out", default=os.path.join(here, "demo.cast"), help="where to write the recording")
    a = ap.parse_args()
    if not shutil.which(a.walletcheck):
        raise SystemExit(f"{a.walletcheck} not found: install walletcheck first")
    print("Recording a real scan. This takes several minutes ...", flush=True)
    events, transcript, code, work = record(shutil.which(a.walletcheck))
    found = problems(transcript, code, work)
    if found:
        sys.stderr.write(transcript[-1500:] + "\n")
        raise SystemExit("NOT written:\n  " + "\n  ".join(found))
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(json.dumps({"version": 2, "width": COLS, "height": ROWS}) + "\n")
        for event in events:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    print(f"Wrote {a.out}: {events[-1][0]:.1f} seconds, {len(transcript.splitlines())} lines of output.")


if __name__ == "__main__":
    main()
