# Contributing

Thanks for helping! Bug reports, new chains/tokens, wallet path schemes and documentation fixes are all welcome.

## Ground rules

1. **Never commit or post real secrets.** Use the public test seed
   `abandon ... about`, published test vectors, or freshly generated throwaway keys.
2. **Secrets must never be printed, written or sent.** Any change touching input handling
   must keep `tests/test_privacy.py` passing.
3. **Derivation changes need test vectors.** Add an official vector (BIP, Electrum, wallet
   vendor docs) or extend the independent cross-validation in `tests/test_crossval.py`.
4. **A failed lookup must never look like an empty wallet.**
5. **Sweep changes need end-to-end tests** (`tests/test_sweep_*.py`): independent signature checks for
   Bitcoin, the in-process chain for EVM, and the leak checks in `tests/test_sweep_cli.py`. Nothing may
   be broadcast without the user's confirmation.

## Development setup

To just *use* walletcheck, follow [Installing and updating](docs/INSTALL.md) instead. For development:

```bash
git clone https://github.com/r3n3x/walletcheck.git
cd walletcheck
python3.13 -m venv .venv && source .venv/bin/activate
pip install -e ".[test]"
walletcheck selftest
pytest -q
```

The test suite runs fully offline. CI runs it on Linux and macOS for Python 3.10-3.13.

## Adding a token

Tokens live in `walletcheck_tokens/tokens.csv`, not in the code. For a token only you need, use a
personal list instead (see [Token lists](docs/TOKENS.md)). For the built-in list:

1. Add one row per chain. The `address` must be in EIP-55 checksum form.
2. Fill `coingecko_id` (the coin's API id on CoinGecko) or `source` (a link to the issuer's official
   contract list). Rows without either are rejected.
3. Set `decimals`. If the contract's `symbol()` differs from the label (e.g. `USD₮0`), set
   `onchain_symbol`.
4. Run `walletcheck tokens --verify` (must print 0 FAIL) and `pytest -q`.

A new built-in symbol can clash with a symbol users already have in their personal list for another
contract; walletcheck then stops and asks them to rename theirs. Mention every added symbol in
`CHANGELOG.md` so users can see why.

Prefer tokens issued natively on that chain, and say in `name` when a token is bridged rather than
issued by its original issuer. A pull request that changes `tokens.csv` triggers the on-chain check in
CI.

## Adding an EVM chain

Add the chain to `EVM_CHAINS` at the top of `walletcheck.py` with at least two RPC endpoints from
different providers (check them with `python tools/check_endpoints.py`, which also needs the chain id), add its chain id to `EVM_CHAIN_IDS` in `walletcheck_sweep.py`, then add its tokens
to `tokens.csv` as above.

## License of contributions

This project is public domain ([The Unlicense](LICENSE)). By submitting a contribution you
agree to dedicate it to the public domain under the same terms.

## Releasing

Between releases, describe every user-facing change under `## Unreleased` at the top of `CHANGELOG.md`.

To release (maintainer only):

1. In a pull request: bump `__version__` in `walletcheck.py`, rename `## Unreleased` to the new version
   with its date, and update the README's "Current version" line. The tests fail if the three disagree.
   Merge it.
2. Tag the merged commit with a **signed** tag, check the signature, and push the tag:

   ```bash
   git checkout main && git pull
   git tag -s v1.4.0 -m "walletcheck 1.4.0"        # use the new version number
   git tag -v v1.4.0                               # must say: Good signature
   git push origin v1.4.0
   ```

   Signing needs the release key (see [docs/VERIFY.md](docs/VERIFY.md#2-signed-release-tag)) set up as
   `git config user.signingkey`. An unsigned tag, or one signed with another key, stops the workflow
   before anything is built.

3. The tag starts the [`release` workflow](.github/workflows/release.yml). It runs the tests, checks that
   the tag matches `__version__`, is on `main` and is signed with the release key, builds the package and tries it in a clean
   environment. Then it **waits for approval**: on GitHub open Actions, the `release` run, "Review
   deployments", tick `pypi` and approve.
4. After the upload, the workflow installs the new version from PyPI (normally and from the hash-pinned
   requirements file) and runs `walletcheck selftest`. It records build provenance and prepares a
   **draft** GitHub Release with the wheel, the sdist, `SHA256SUMS` and the requirements files.
5. On GitHub open Releases, review the draft and publish it.

A version can be uploaded to PyPI only once, and it can't be replaced. To rehearse, start the `release`
workflow by hand (Actions, `release`, "Run workflow"): it publishes a throwaway `X.Y.Z.devN` version to
[TestPyPI](https://test.pypi.org/project/walletcheck/) and installs it from there.

Before a release, refresh the lockfiles so the release ships current, tested pins (needs
[uv](https://docs.astral.sh/uv/)), and commit the result:

```bash
uv pip compile pyproject.toml --universal --generate-hashes --python-version 3.10 --upgrade -o requirements-lock.txt
uv pip compile pyproject.toml --extra sweep --universal --generate-hashes --python-version 3.10 --upgrade -o requirements-sweep-lock.txt
```

Do the same when the `audit` workflow reports a vulnerable pin, or when a dependency in `pyproject.toml`
changes. CI installs both lockfiles with `--require-hashes` on every supported Python version.

Uploads use PyPI Trusted Publishing: PyPI trusts this repository's `release.yml` in the `pypi`
environment. There is no API token to store, leak or rotate.
