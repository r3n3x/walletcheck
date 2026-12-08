# Installing and updating walletcheck

[← Back to the README](../README.md)

Requires **Python 3.10-3.13**.

> **Python 3.14:** not supported yet. The `coincurve` dependency has no ready-made packages for 3.14, so `pyproject.toml` caps Python at `<3.14`. The cap will be removed once those packages exist.

## macOS (Homebrew)

Install Python 3.13 once (the `python3` that comes with macOS is 3.9, too old):

```bash
brew install python@3.13
```

Then choose one of three ways. All put walletcheck into its own virtual environment (venv) at `~/walletcheck-venv`, so nothing touches your system Python.

*Option A: from PyPI (recommended)*

```bash
python3.13 -m venv ~/walletcheck-venv
~/walletcheck-venv/bin/pip install "walletcheck[sweep]"
~/walletcheck-venv/bin/walletcheck selftest       # should end with SELFTEST PASSED
```

This installs the latest release from [pypi.org/project/walletcheck](https://pypi.org/project/walletcheck/). To install one exact version, write `"walletcheck[sweep]==1.4.0"`.

*Option B: from a local copy of the code (read it before you run it)*

```bash
git clone https://github.com/r3n3x/walletcheck.git ~/walletcheck
python3.13 -m venv ~/walletcheck-venv
~/walletcheck-venv/bin/pip install -e "$HOME/walletcheck[sweep]"
~/walletcheck-venv/bin/walletcheck selftest       # should end with SELFTEST PASSED
```

`-e` (editable) runs the code straight from `~/walletcheck`, so what you read is exactly what runs. To also pin every dependency by hash, see [Verify a release](VERIFY.md#6-install-with-every-dependency-pinned-by-hash).

*Option C: straight from GitHub (the newest code, possibly not released yet)*

```bash
python3.13 -m venv ~/walletcheck-venv
~/walletcheck-venv/bin/pip install "walletcheck[sweep] @ git+https://github.com/r3n3x/walletcheck.git"
~/walletcheck-venv/bin/walletcheck selftest       # should end with SELFTEST PASSED
```

Leave out `[sweep]` if you only want to check balances. `[sweep]` adds the two signing libraries that `walletcheck sweep` needs: embit and eth-account.

## Linux and Windows

**Linux:** the same steps with your distribution's Python 3.10-3.13.

**Windows:** should work the same way (`py -3.13 -m venv ...`), but is untested. Feedback welcome.

## Run it as plain `walletcheck`

Add an alias to `~/.zshrc` (the default shell on macOS), then open a new terminal window:

```bash
echo 'alias walletcheck="$HOME/walletcheck-venv/bin/walletcheck"' >> ~/.zshrc
```

Alternatively, `source ~/walletcheck-venv/bin/activate` makes `walletcheck` and `pip` available until you close the window (`deactivate` to leave). The commands in this guide use full paths, so they work either way.

## Update to the latest version

```bash
# Option A (installed from PyPI):
~/walletcheck-venv/bin/pip install --upgrade "walletcheck[sweep]"

# Option B (local copy):
cd ~/walletcheck && git checkout main && git pull
~/walletcheck-venv/bin/pip install -e ".[sweep]"

# Option C (installed from GitHub):
~/walletcheck-venv/bin/pip install --upgrade "walletcheck[sweep] @ git+https://github.com/r3n3x/walletcheck.git"
```

Then check: `walletcheck --version` (compare with "Current version" at the top of the [README](../README.md)) and `walletcheck selftest`.

## Troubleshooting

- **Option A says "already satisfied":** you already have the latest release.
- **Option C says "already satisfied" without updating:** add `--force-reinstall`.
- **Switching from a GitHub install (Option C) to PyPI:** run the Option A update command. To switch back from an editable install (Option B), run `~/walletcheck-venv/bin/pip uninstall walletcheck` first.
- **Option B: always re-run the `pip install -e` line after `git pull`.** New versions can add files or dependencies that an older editable install doesn't know about (1.3.0 added the token list; without the re-run, walletcheck stops with "the built-in token list ... is missing").
- **`git pull` refuses because of local changes:** you edited a file in `~/walletcheck`. `git stash` sets your edits aside (`git stash pop` brings them back), or delete the folder and clone again. Your personal token list lives in `~/.config/walletcheck/` and is not affected.
- **`pip: command not found` or "externally-managed-environment":** you ran a `pip` outside the venv. Use the full path `~/walletcheck-venv/bin/pip` as shown.
