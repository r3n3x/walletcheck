# Using walletcheck

[← Back to the README](../README.md)

**Contents:** [Commands](#commands) · [Input formats](#input-formats) · [Reading the results](#reading-the-results) · [How the adaptive scan works](#how-the-adaptive-scan-works)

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

### scan

```bash
walletcheck scan                          # hidden prompt
walletcheck scan --in secrets.txt         # read inputs from a file
walletcheck scan --gap 20                 # thorough: wallet-standard gap limit
walletcheck scan --chains ethereum base   # only these EVM chains
```

| Option | Default | Meaning |
|---|---|---|
| `--in FILE` | hidden prompt | Read inputs from a file, one per line |
| `--gap N` | 3 | Stop after N unused addresses follow the last used one (wallet standard: 20) |
| `--initial N` | 10 | Bitcoin, Zcash and Firo addresses always checked per chain |
| `--eth-initial N` | 5 | EVM addresses always checked per path scheme |
| `--max-index N` | 1000 | Hard cap per chain |
| `--chains CHAIN …` | all | Limit the **EVM** chains. Bitcoin, Zcash and Firo are always checked |
| `--proxy URL` | none | Route lookups through a proxy, e.g. Tor: `socks5h://127.0.0.1:9050` |
| `--tokens FILE` | `~/.config/walletcheck/tokens.csv` if it exists | Your personal token list (see [Token lists](TOKENS.md)) |
| `--no-builtin-tokens` | off | Check only the tokens in your personal list (which must exist) |
| `--delay SEC` | 0.3 | Pause between Bitcoin/Zcash/Firo lookups |
| `--addresses FILE` | `addresses.csv` | Where to save the list of checked addresses |
| `--out FILE` | `balances.csv` | Where to save the per-address results |

**The hidden prompt:**
- Paste **one item per prompt**. Nothing is shown on screen or stored in your shell history.
- After a seed phrase you are asked for an optional passphrase / seed extension.
- Press Enter on an empty prompt to start.

### derive and check (fixed-count mode)

```bash
walletcheck derive --in secrets.txt       # no network: writes addresses.csv
walletcheck check                         # looks up addresses.csv, writes balances.csv
```

Useful when you want to inspect or edit the address list before anything goes online, or derive on an offline machine and check elsewhere. `derive` uses fixed counts instead of the adaptive scan:

| Option (`derive`) | Default | Meaning |
|---|---|---|
| `--btc-receive N` | 20 | Receive addresses per Bitcoin/Zcash/Firo chain |
| `--btc-change N` | 10 | Change addresses per Bitcoin/Zcash/Firo chain |
| `--eth-count N` | 5 | Addresses per EVM path scheme |
| `--out FILE` | `addresses.csv` | Output file |

`check` takes `--in` (default `addresses.csv`), `--out` (default `balances.csv`), `--chains`, `--proxy`, `--delay`, `--tokens` and `--no-builtin-tokens` as in `scan`.

### sweep

See [Sweeping funds](SWEEP.md). `sweep` takes `--in`, `--gap`, `--initial`, `--eth-initial`, `--max-index`, `--chains`, `--proxy`, `--delay`, `--tokens` and `--no-builtin-tokens` as in `scan`, plus `--dry-run` (never broadcast) and `--wait SEC` (default 600).

### tokens

```bash
walletcheck tokens                        # list the tokens that are checked, per chain
walletcheck tokens --verify               # check every contract on-chain
walletcheck tokens --verify --chains base # only Base
```

Takes `--chains`, `--proxy`, `--tokens` and `--no-builtin-tokens`. See [Token lists](TOKENS.md).

### selftest

```bash
walletcheck selftest
```

Re-derives published test vectors (BIP44/49/84/86, Ethereum, and Electrum's own test seeds) and must end with `SELFTEST PASSED`. Run it after installing or updating.

## Input formats

One item per prompt, or one per line in a file (lines starting with `#` are ignored). The examples belong to public test vectors; never put real funds on them.

| Input | Example | Addresses checked |
|---|---|---|
| BIP39 seed, 12-24 words | `abandon abandon … about` | Bitcoin (4 types), EVM (3 path schemes), Zcash, Firo |
| …with passphrase | `abandon abandon … about \| my passphrase` | as above, for the passphrase wallet |
| …abbreviated to 4 letters (steel plates) | `aban aban … abou` | as above (expanded automatically) |
| Electrum v2 seed (standard / segwit) | `cycle rocket west magnet …` | Bitcoin, Electrum's own paths; `\| extension` for a seed extension |
| Electrum v1 (old) seed, 12 words | `powerful random nobody notice …` | Bitcoin legacy |
| Monero seed, 25 words (or 24 without checksum word) | `fawns bowling arsenic …` | Monero primary address, **offline only** |
| xprv / yprv / zprv, master key | `xprv9s21ZrQH143K…` | like a BIP39 seed |
| xpub / xprv, account level | `xpub6BosfCnifzxc…` | Bitcoin (all 4 types) + EVM |
| ypub / yprv, zpub / zprv, account level | `zpub6rFR7y4Q2Aij…` | Bitcoin nested / native segwit |
| WIF private key, compressed (`K…`/`L…`) | `KyZpNDKnfs94vbrw…` | Bitcoin (4 types), EVM, Zcash, Firo |
| WIF private key, uncompressed (`5…`) | `5KY3dHRWNnFkBJaT…` | Bitcoin legacy, EVM |
| Hex private key, 64 characters (`0x` optional) | `1ab42cc412b618bd…` | Bitcoin (all types incl. uncompressed legacy), EVM, Zcash, Firo |
| Hex public key, compressed or uncompressed | `0330d54fd0dd420a…` | Bitcoin, EVM; compressed also Zcash, Firo |
| Bitcoin address | `bc1qcr8te4kr609g…` | that address |
| EVM address | `0x9858EfFD232B40…` | that address on all EVM chains |

Seed phrases that fail validation are rejected with a reason:
- a word position that isn't a valid word;
- a checksum failure with all words valid, meaning a wrong word or wrong order;
- an Electrum 2FA seed, which can't be derived because it needs TrustedCoin's co-signer.

Your words are never printed.

## Reading the results

Real output for the public test seed plus a well-known example address, Ethereum only (shortened):

```
Step 1/3 - Reading inputs (secrets stay on this computer)
  line   1: seed12 -> BIP39
  line   2: BTC address
  2 input(s) read, 2 usable, 0 rejected.

Step 2/3 - Checking public addresses online (adaptive: first 10 BTC / 5 EVM per chain,
           continuing while a used address is within 3 of the end; change/next account only if used)
  line   1 m/44'/0'/0'/0/* p2pkh                  checked  28  USED (last used #24)
  line   1 m/84'/0'/0'/0/* p2wpkh                 checked  31  USED (last used #27)
  line   1 m/86'/0'/1'/0/* p2tr                   checked  10  unused
  line   1 metamask/trezor m/44'/60'/0'/0/*       checked 104  USED (last used #100)
  line   1 m/44'/133'/0'/0/*                      checked  10  USED (last used #0)
  line   1 m/44'/136'/0'/0/*                      checked  10  USED (last used #1)
  ...
  381 unique addresses checked with 381 online lookups in 131s.

========================================================================
RESULTS
========================================================================

[1] BALANCES FOUND (funds you can still move)
    line 1 [seed12-BIP39] ethereum m/44'/60'/0'/0/0
      0x9858EfFD232B4033E47d90003D41EC34EcaEda94
      -> 2.00e-18 (dust) ETH (nonce 1777)
    line 1 [seed12-BIP39] Zcash m/44'/133'/0'/0/0
      t1XVXWCvpMgBvUaed4XDqWtgQgJSu1Ghz7F
      -> 0.00001000 ZEC (1 txs)
    line 2 [address] bitcoin -
      bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh
      -> 3.92755668 BTC (1149 txs)

[2] USED BEFORE, NOW EMPTY (the wallet was real, funds moved out)
    line 1 [seed12-BIP39]: 182 address/chain combination(s) with history

[3] NO HISTORY AT ALL on the checked addresses
    line(s): -
```

| Section | Meaning |
|---|---|
| `[1] BALANCES FOUND` | Funds on a checked address, chain or token. Tiny amounts are marked `(dust)`. |
| `[2] USED BEFORE, NOW EMPTY` | Transactions exist but nothing is left. |
| `[3] NO HISTORY AT ALL` | Lookups succeeded and the checked addresses were never used. |
| `[4] UNKNOWN` | A lookup failed, so these lines were **not** fully checked. Re-run them. Failed lookups are never shown as empty. |
| `[5] MONERO` | Monero address derived offline, with instructions to check it on your own node. |

Section [5] looks like this (public Monero test vector):

```
[5] MONERO - primary address derived offline, NOT checked online
    (only the first address, account 0 index 0; subaddresses are not derived)
    line 1 [monero-seed] 49WpyDh52VKh1PWTR82nAqPSu33EcjtT8X5ga67WcsuoLK63wpk7ThZAX2z3KVHMZyCt2rRffcxYnZddJivn5bXTHiWcLc3
    Monero balances cannot be checked here privately: the chain must be scanned
    with the private view key, and no explorer can do that without learning it.
    Check it with monero-wallet-cli connected to your own node:
      --restore-deterministic-wallet   restores the FULL wallet from the seed ('balance')
      --generate-from-view-key         view-only: needs the address and private view key
```

`scan` and `check` also save two CSV files, both containing **public data only**:
- `addresses.csv`: every address checked;
- `balances.csv`: the result per address and chain.

`sweep` writes no files.

## How the adaptive scan works

Wallets hand out addresses in order, so once several unused addresses follow the last used one, there is nothing further to find. `scan` (and `sweep`) use this to keep lookups low:

| Level | Rule |
|---|---|
| Receive addresses | Always check the first 10 (Bitcoin, Zcash, Firo) or 5 (EVM, per path scheme). Then continue while a used address is within `--gap` (default 3) of the end. |
| Change addresses | Only if the account's receive addresses were used |
| Accounts 1, 2, … | Only if the previous account was used (up to 20) |

**Lookup cost:**
- **Unused seed:** 74 lookups (measured), versus about 200 with `derive`'s fixed counts.
- **Used wallet:** followed as deep as its activity goes. In the example above, Bitcoin to address #27, Ethereum to #100, and the second accounts.

**Trade-off:** the default gap of 3 is tighter than the wallet standard of 20. Wallets that generated many unused addresses before receiving funds (merchant or donation setups) can be missed. For a thorough check use `--gap 20`, which also raises the minimum to 20 addresses per chain.
