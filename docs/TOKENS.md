# Token lists

[← Back to the README](../README.md)

The tokens on the built-in list are shown in the README under [What is checked](../README.md#what-is-checked).

**Why an allowlist:** walletcheck asks each chain only for the balances of listed token contracts, matched by **contract address**. It never asks "which tokens does this address hold?". Airdropped spam tokens and look-alike fakes (a fake "USDT" contract) therefore never show up as balances, and a scan stays fast.

**Two layers:**

| Layer | Where | Loaded |
|---|---|---|
| **Built-in list** | [`walletcheck_tokens/tokens.csv`](../walletcheck_tokens/tokens.csv), installed with walletcheck | always (unless `--no-builtin-tokens`) |
| **Personal list** | `~/.config/walletcheck/tokens.csv` (or `$XDG_CONFIG_HOME/walletcheck/tokens.csv`) | automatically, when the file exists. `--tokens FILE` uses another file |

Every built-in contract was cross-checked against CoinGecko and verified on-chain. A scheduled job re-verifies the list on the 1st and 15th of every month.

**Add your own tokens:** create `~/.config/walletcheck/tokens.csv`:

```csv
# My own tokens. Lines starting with # are comments.
chain,symbol,address,decimals,name
ethereum,LINK,0x514910771AF9Ca656af840dff83E8264EcF986CA,18,Chainlink
base,AERO,0x940181a94A35A4569E4529A3CDfB74e38FD98631,18,Aerodrome
```

Then check it: `walletcheck tokens --verify`. Each personal token is marked `(personal)`. Save it as plain CSV or Excel's "CSV UTF-8".

| Column | Required | Rule |
|---|---|---|
| `chain` | yes | `ethereum`, `arbitrum`, `polygon`, `base`, `optimism`, `bsc` or `avalanche` |
| `symbol` | yes | Your label in the results: 1-20 plain characters (`A-Z a-z 0-9 . _ $ + -`), not the chain's native coin |
| `address` | yes | The token **contract** address. Checksummed or all lower case; a mixed-case address with a wrong checksum is refused as a likely typo |
| `decimals` | no | If given, `--verify` checks it. Balances always use the on-chain value |
| `onchain_symbol` | no | What the contract's `symbol()` returns, if it differs from your label (e.g. `USD₮0`) |
| `name`, `coingecko_id`, `source` | no | Notes for you |

**Rules when the lists meet:**
- A contract that is already listed is kept once.
- A symbol already used on the same chain for a **different** contract is refused (case-insensitive), so a personal entry can't masquerade as a listed token. Symbols are plain ASCII, so look-alike letters and invisible characters are refused too. Pick another symbol.
- Any problem stops walletcheck **before anything goes online**, naming the file and line.
- `sweep` moves personal tokens too.

> ⚠️ `--verify` proves the contract exists and reports the expected symbol and decimals. It can't prove a token is the *real* one: scam tokens copy names and symbols. Take addresses from the issuer or CoinGecko, never from an airdrop or a DM.

**Privacy:** `walletcheck tokens --verify` only sends contract addresses to public RPCs, never your wallet addresses.

Commands: `walletcheck tokens` and its options are described in [Using walletcheck](USAGE.md#tokens).
