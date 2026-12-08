# walletcheck

[![tests](https://github.com/r3n3x/walletcheck/actions/workflows/tests.yml/badge.svg)](https://github.com/r3n3x/walletcheck/actions/workflows/tests.yml)
[![PyPI](https://img.shields.io/pypi/v/walletcheck.svg)](https://pypi.org/project/walletcheck/)
[![License: Unlicense](https://img.shields.io/badge/license-Unlicense-blue.svg)](https://github.com/r3n3x/walletcheck/blob/main/LICENSE)

**Find out whether old seed phrases, private keys or xpubs still hold funds, without your secrets ever leaving your computer. Optionally, move what you find to a new wallet.**

You are tidying up old notes and find a seed phrase, a WIF key or an xpub. Does it still hold anything? Pasting it into a website or an AI chat would expose it. `walletcheck` derives the public addresses **locally** and only sends those public addresses to public block explorers.

```
 your secrets ──► walletcheck (local, in memory) ──► public addresses ──► block explorers / RPC nodes
   never leave                                         the only thing      mempool.space, Blockchair,
   this computer                                       that goes online    public EVM RPCs, ...
```

![Demo: walletcheck scans the public test seed. The seed goes into a hidden prompt, the addresses are checked chain by chain, and the results list one balance that was found.](https://raw.githubusercontent.com/r3n3x/walletcheck/main/docs/demo.gif)

*A real scan of the public test seed, limited to one EVM chain, with waiting time shortened. It can be recorded again with [`docs/demo_record.py`](https://github.com/r3n3x/walletcheck/blob/main/docs/demo_record.py).*

## Quick start

```bash
python3 -m venv ~/walletcheck-venv         # needs Python 3.10-3.13
source ~/walletcheck-venv/bin/activate
pip install walletcheck
walletcheck selftest                       # must end with SELFTEST PASSED
walletcheck scan                           # paste seeds/keys into a hidden prompt
```

- **Try it safely first** with the public test seed `abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about`. It is publicly known and heavily used by testers, so results appear in sections [1] and [2].
- **Offline first:** `walletcheck derive` turns your secrets into public addresses **without any network access**. Look at `addresses.csv`, then let `walletcheck check` look up only those addresses, on another computer if you like. See [derive and check](https://github.com/r3n3x/walletcheck/blob/main/docs/USAGE.md#derive-and-check-fixed-count-mode).
- **Don't trust, verify:** the code is two readable files, `walletcheck.py` and `walletcheck_sweep.py`. Read them before you run them ([install from a local copy](https://github.com/r3n3x/walletcheck/blob/main/docs/INSTALL.md)). [Verify a release](https://github.com/r3n3x/walletcheck/blob/main/docs/VERIFY.md) shows how to check that the package on PyPI contains exactly that code and was built in public from this repository. Then run `walletcheck selftest`, and see the [Security model](#security-model).
- **macOS:** the built-in `python3` is too old. Run `brew install python@3.13` and use `python3.13` in the first line. Details: [Install](#install).
- **Next time:** open a terminal and run the `source` line again, or set up an [alias](https://github.com/r3n3x/walletcheck/blob/main/docs/INSTALL.md#run-it-as-plain-walletcheck).

Current version: **1.4.1** ([changelog](https://github.com/r3n3x/walletcheck/blob/main/CHANGELOG.md)). Check yours with `walletcheck --version`.

**Contents:** [Quick start](#quick-start) · [Features](#features) · [What is checked](#what-is-checked) · [Install](#install) · [Commands](#commands) · [Input formats](#input-formats) · [Reading the results](#reading-the-results) · [Adaptive scan](#how-the-adaptive-scan-works) · [Token lists](#token-lists) · [Sweeping funds](#sweeping-funds-optional) · [Security model](#security-model) · [Limitations](#limitations) · [Verification](#verification)

**Guides:** [Installing and updating](https://github.com/r3n3x/walletcheck/blob/main/docs/INSTALL.md) · [Using walletcheck](https://github.com/r3n3x/walletcheck/blob/main/docs/USAGE.md) · [Token lists](https://github.com/r3n3x/walletcheck/blob/main/docs/TOKENS.md) · [Sweeping funds](https://github.com/r3n3x/walletcheck/blob/main/docs/SWEEP.md) · [Verify a release](https://github.com/r3n3x/walletcheck/blob/main/docs/VERIFY.md)

## Features

- **Many input formats:** BIP39 seeds (with passphrase, 4-letter abbreviations), Electrum v1/v2 seeds (with seed extension), Monero seeds, xpub/ypub/zpub/xprv/yprv/zprv, WIF and hex private keys, public keys, plain BTC and EVM addresses.
- **Many chains:**
  - **Bitcoin:** all common address types.
  - **EVM:** 7 chains, native coins plus a verified token list that you can extend with your own tokens.
  - **Zcash and Firo:** transparent addresses.
  - **Monero:** address derived offline.
- **Adaptive scanning:** checks the first few addresses of each wallet chain and only goes deeper where it finds activity, the way real wallets discover addresses.
- **Honest results:** rejected inputs and failed lookups are flagged loudly, never shown as "empty". Typos in seed phrases are diagnosed by word *position*, without printing your words.
- **Optional sweep:** `walletcheck sweep` moves found BTC and EVM funds to a new wallet you choose. Signing is local; only signed transactions leave your computer.
- **Verified:** published test vectors, cross-validation against independent libraries, and end-to-end sweep tests run on every change.

## What is checked

| Chain | Addresses derived from a seed | Data source | Balance check | Sweep |
|---|---|---|---|---|
| **Bitcoin** | Legacy `1…` (BIP44), nested segwit `3…` (BIP49), native segwit `bc1q…` (BIP84), taproot `bc1p…` (BIP86); Electrum paths | mempool.space, fallback blockstream.info | ✅ | ✅ |
| **Ethereum, Arbitrum, Polygon, Base, Optimism, BNB Chain, Avalanche** | MetaMask/Trezor, Ledger Live and Ledger Legacy path schemes | Public RPCs (publicnode, dRPC, MEV Blocker, the chains' own endpoints) | ✅ native coin + tokens below | ✅ |
| **Zcash** (transparent `t1…`) | BIP44 coin 133 | Blockchair | ✅ confirmed balance | – |
| **Firo** (transparent `a…`) | BIP44 coin 136 | Firo Insight explorer | ✅ confirmed balance | – |
| **Monero** | Primary address only | none (see [Limitations](#limitations)) | – derived offline only | – |

**Tokens checked** (built-in list, [`walletcheck_tokens/tokens.csv`](https://github.com/r3n3x/walletcheck/blob/main/walletcheck_tokens/tokens.csv)):

| Chain | Tokens |
|---|---|
| Ethereum | USDT, USDC, DAI, USDS, PYUSD, USDe, WETH, WBTC, MOR |
| Arbitrum | USDC, USDC.e, USDT (USDT0), DAI, ARB, MOR |
| Polygon | USDC, USDC.e, USDT (USDT0), DAI |
| Base | USDC, DAI, USDT (bridged, not issued by Tether), MOR |
| Optimism | USDC, DAI, USDT (bridged), USDT0, OP |
| BNB Chain | USDT, USDC (Binance-bridged, 18 decimals) |
| Avalanche | USDC, USDT, USDC.e, USDT.e |

Missing a token? Add it to your own [personal token list](https://github.com/r3n3x/walletcheck/blob/main/docs/TOKENS.md).

## Install

Requires **Python 3.10-3.13** (3.14 is not supported yet).

```bash
python3.13 -m venv ~/walletcheck-venv
~/walletcheck-venv/bin/pip install "walletcheck[sweep]"
~/walletcheck-venv/bin/walletcheck selftest       # should end with SELFTEST PASSED
```

Leave out `[sweep]` if you only want to check balances. `[sweep]` adds the two signing libraries that `walletcheck sweep` needs: embit and eth-account.

The package on [PyPI](https://pypi.org/project/walletcheck/) is built from the tagged source by a public [GitHub Actions workflow](https://github.com/r3n3x/walletcheck/blob/main/.github/workflows/release.yml) and uploaded by that workflow through PyPI Trusted Publishing. No upload password or token is stored anywhere, and each upload waits for the maintainer's approval. Release tags are signed with the maintainer's key, and the workflow refuses to publish from an unsigned tag. [Verify a release](https://github.com/r3n3x/walletcheck/blob/main/docs/VERIFY.md) explains how to check all of this yourself, and how to install with every dependency pinned by hash.

The full guide, [Installing and updating](https://github.com/r3n3x/walletcheck/blob/main/docs/INSTALL.md), covers:
- macOS with Homebrew, Linux and Windows;
- installing from a local copy of the code, so you can read it before you run it, or straight from GitHub;
- running it as plain `walletcheck` (alias);
- updating, and troubleshooting (`pip: command not found`, "externally-managed-environment", `git pull` conflicts).

## Commands

| Command | What it does | Network | Moves funds |
|---|---|---|---|
| `walletcheck scan` | Derives addresses and checks them, adaptively (**recommended**) | yes, public addresses only | no |
| `walletcheck derive` | Derives a fixed number of addresses into `addresses.csv` | **no** | no |
| `walletcheck check` | Checks the addresses in `addresses.csv` | yes, public addresses only | no |
| `walletcheck sweep` | Scans, then moves found BTC/EVM funds to a new wallet after your confirmation | yes | **yes** |
| `walletcheck tokens` | Lists the ERC20 tokens that are checked; `--verify` checks each contract on-chain | only with `--verify`: contract addresses only | no |
| `walletcheck selftest` | Checks the derivation code against published BIP and Electrum test vectors | no | no |

All commands accept `-v` (verbose: every address and its result) or `-q` (quiet: results only). `walletcheck <command> --help` lists everything.

Every option, with defaults and examples: [Using walletcheck](https://github.com/r3n3x/walletcheck/blob/main/docs/USAGE.md#commands).

## Input formats

One item per prompt, or one per line in a file:

- **Seed phrases:** BIP39 (12-24 words, optional passphrase, 4-letter abbreviations), Electrum v1/v2 (optional seed extension), Monero (25 words).
- **Extended keys:** xpub/ypub/zpub and xprv/yprv/zprv, master or account level.
- **Single keys:** WIF and hex private keys, hex public keys.
- **Addresses:** plain Bitcoin and EVM addresses.

Seed phrases that fail validation are rejected with a reason, and your words are never printed. The table with an example for each format and the addresses it leads to: [Input formats](https://github.com/r3n3x/walletcheck/blob/main/docs/USAGE.md#input-formats).

## Reading the results

| Section | Meaning |
|---|---|
| `[1] BALANCES FOUND` | Funds on a checked address, chain or token. Tiny amounts are marked `(dust)`. |
| `[2] USED BEFORE, NOW EMPTY` | Transactions exist but nothing is left. |
| `[3] NO HISTORY AT ALL` | Lookups succeeded and the checked addresses were never used. |
| `[4] UNKNOWN` | A lookup failed, so these lines were **not** fully checked. Re-run them. Failed lookups are never shown as empty. |
| `[5] MONERO` | Monero address derived offline, with instructions to check it on your own node. |

`scan` and `check` also save `addresses.csv` and `balances.csv`, both containing **public data only**. `sweep` writes no files. Real sample output: [Reading the results](https://github.com/r3n3x/walletcheck/blob/main/docs/USAGE.md#reading-the-results).

## How the adaptive scan works

Wallets hand out addresses in order, so once several unused addresses follow the last used one, there is nothing further to find. `scan` always checks the first 10 addresses per Bitcoin chain (5 per EVM path scheme) and only goes deeper, into change addresses and further accounts, where it finds activity. An unused seed costs 74 lookups.

**Trade-off:** the default gap of 3 is tighter than the wallet standard of 20. For a thorough check use `--gap 20`. The rules and lookup costs: [How the adaptive scan works](https://github.com/r3n3x/walletcheck/blob/main/docs/USAGE.md#how-the-adaptive-scan-works).

## Token lists

walletcheck asks each chain only for the balances of **listed token contracts**, matched by contract address. Airdropped spam tokens and look-alike fakes therefore never show up as balances.

- **Built-in list:** [`walletcheck_tokens/tokens.csv`](https://github.com/r3n3x/walletcheck/blob/main/walletcheck_tokens/tokens.csv), cross-checked against CoinGecko and re-verified on-chain on the 1st and 15th of every month.
- **Personal list:** put your own tokens into `~/.config/walletcheck/tokens.csv`. It is loaded automatically.
- `walletcheck tokens` lists what is checked; `walletcheck tokens --verify` checks every contract on-chain.

File format, rules and an example: [Token lists](https://github.com/r3n3x/walletcheck/blob/main/docs/TOKENS.md).

## Sweeping funds (optional)

`walletcheck sweep` moves what the scan found into a **new wallet you control**. It is the only command that moves funds, and it needs the `[sweep]` extra (see [Install](#install)).

- Keys are re-derived in memory and signing is local. Only signed transactions leave your computer, and only after you confirm the plan shown to you.
- `walletcheck sweep --dry-run` builds and signs everything but never broadcasts.
- Bitcoin and EVM chains (tokens first, then the native coin) are swept. Zcash, Firo, Monero, watch-only inputs and multisig are not.

> ⚠️ **Transactions can't be reversed.** Double-check the destination, and sweep a small amount first. Mature wallets also offer sweeping: for large amounts, consider Electrum or Sparrow (Bitcoin) or importing the key into Rabby or MetaMask (EVM).

The steps, fee targets, safety checks and what is skipped: [Sweeping funds](https://github.com/r3n3x/walletcheck/blob/main/docs/SWEEP.md).

## Security model

**What it guarantees**

- Secrets are only used in memory: to derive public addresses and, in `sweep`, to sign.
- Secrets are never printed, written to disk or sent anywhere. This is enforced by `tests/test_privacy.py` and `tests/test_sweep_cli.py`.
- Only public addresses are sent online:
  - Bitcoin: [mempool.space](https://mempool.space) / [blockstream.info](https://blockstream.info);
  - Zcash: [Blockchair](https://blockchair.com);
  - Firo: the Firo Insight explorer;
  - EVM: public RPC endpoints.
- `scan`, `derive` and `check` only read public data.
- `sweep` broadcasts signed transactions, never keys, and only after you confirm.

**What it can't protect against**

- **Privacy:** explorers see your IP and all addresses you query, so they can link them to each other. Use `--proxy` with Tor or a VPN if that matters.
- **Your computer:** malware or a compromised Python environment can read anything you paste. Read the code: `walletcheck.py` (scanning) and `walletcheck_sweep.py` (sweeping).
- **Past exposure:** keys that sat in plain-text notes should be treated as exposed. **If you find funds, move them to a fresh wallet.**

Details and how to report vulnerabilities: [SECURITY.md](https://github.com/r3n3x/walletcheck/blob/main/SECURITY.md).

## Limitations

**Derivation and coverage**
- Only standard derivation paths are checked; exotic custom paths are not.
- Only tokens on the [token lists](#token-lists) are checked; add missing ones to your personal list. For complete token and NFT coverage, paste the *addresses* (never keys) into a portfolio viewer such as DeBank.
- **BIP39 seeds in languages with accented words (e.g. Spanish, French) may be rejected as unrecognised.** English seeds and 4-letter English abbreviations work.
- Not supported: Electrum 2FA seeds (need TrustedCoin's co-signer), multisig wallets, and other coins such as Litecoin.

**Zcash and Firo**
- Plain Zcash or Firo addresses can't be entered as input; they are derived from seeds and keys only.
- **Shielded Zcash (`z…`, `u…`) and Firo Spark addresses are not checked.** Seeing their balances needs a viewing key and a light-client scan; a public explorer would receive the viewing key, which breaks the privacy promise.
- Zcash and Firo lookups show the confirmed balance only.

**Monero**
- **Derived but not checked.** Seeing a Monero balance requires scanning the blockchain with the private view key, and no website can do that without learning the key.
- Only the first (primary) address is derived (account 0, index 0). Subaddresses and other accounts are not covered.
- **Polyseed (16-word) and MyMonero-style 13-word seeds are not supported.** Only standard 25-word seeds (and 24 words without the checksum word) are.

**Network**
- Public RPC endpoints can be rate-limited or change. Each chain has two or three endpoints from different providers, and what one doesn't answer is asked from the next. Lookups that still fail are reported; re-run to retry.

## Verification

```bash
walletcheck selftest                 # published BIP and Electrum test vectors
pip install -e ".[test]" && pytest   # full offline test suite (from a clone of this repository)
```

The test suite covers:

- published test vectors (BIP44/49/84/86, BIP173, Electrum, Monero);
- cross-validation of every input format against independent libraries ([embit](https://github.com/diybitcoinhardware/embit) for Bitcoin, [eth-account](https://github.com/ethereum/eth-account) for Ethereum);
- the gap-limit logic and failed-lookup handling;
- secret-leak tests: no seed, passphrase or private key appears in output or files;
- sweep:
  - every Bitcoin signature re-checked with a second library ([bitcoin-utils](https://github.com/karask/python-bitcoin-utils) sighash + coincurve);
  - endpoints that lie about amounts;
  - EVM sweeps of native coins and OpenZeppelin ERC20 tokens, end to end on an in-process Ethereum chain;
  - the interactive flow;
- token lists: the built-in list's format and checksums, the personal list loader and its validation, and on-chain verification (mocked);
- packaging: the built package contains exactly the code and token list of this repository, with only the documented dependencies;
- documentation: every link and section anchor resolves;
- EVM lookups: an endpoint that is down, rate-limited or refuses large batches is covered by the next one, and an unanswered lookup is never read as a zero balance;
- releases: the hash-pinned lockfiles are installed and run on every change, and the release workflow's safety rules are tested (pinned actions, no stored credentials, upload only for a signed version tag). The signature check itself is tested with real keys: tags that are unsigned, or signed by another key, are refused.

It runs on Linux and macOS for Python 3.10-3.13 on every push. A separate job re-verifies every built-in token contract on-chain on the 1st and 15th of every month, and checks that every RPC endpoint still answers and serves the right chain.

## Contributing

Issues and pull requests are welcome; see [CONTRIBUTING.md](https://github.com/r3n3x/walletcheck/blob/main/CONTRIBUTING.md).

**Never post real seeds or keys in issues.** Report security problems privately as described in [SECURITY.md](https://github.com/r3n3x/walletcheck/blob/main/SECURITY.md).

## License

Public domain via [The Unlicense](https://github.com/r3n3x/walletcheck/blob/main/LICENSE): free for any personal or commercial use, no conditions.

**No warranty.** `scan`, `derive` and `check` only read public blockchain data. `sweep` moves funds, irreversibly, after your confirmation. You use this tool at your own risk. Not financial advice.
