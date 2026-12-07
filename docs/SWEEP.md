# Sweeping funds (optional)

[← Back to the README](../README.md)

`walletcheck sweep` moves what the scan found into a **new wallet you control**. It is the only command that moves funds. It needs the `[sweep]` extra (see [Install](INSTALL.md)).

```bash
walletcheck sweep                  # hidden prompt for your secrets, like scan
walletcheck sweep --dry-run        # build and sign, show everything, never broadcast
```

What happens:

1. **Find:** the same adaptive scan finds funded addresses. `sweep` accepts the same scan options: `--gap`, `--chains`, `--proxy`, …
2. **Keys:** private keys are re-derived **in memory** for those addresses only. Each key must reproduce its exact address, checked with a second, independent library, or the sweep refuses to sign.
3. **Per chain:** for each chain with funds you're asked whether to sweep it, the **destination address** (typed in) and the **broadcast endpoint** (Enter = public default, or your own node).
4. **Confirm:** the signed plan is shown (inputs, amount, fee, destination, transaction id). **One `y` broadcasts it.** If the fee looks unusual, you must type `yes` instead. That means:
   - over 10% of the amount;
   - over 100 sat/vB;
   - or an EVM tip far above what a second, independent endpoint reports.
5. **Track:** EVM sweeps wait up to `--wait` seconds (default 600) for confirmations. Bitcoin shows a mempool.space link.

| | Bitcoin | EVM chains |
|---|---|---|
| **What is moved** | All confirmed outputs, all address types (legacy incl. uncompressed, nested and native segwit, taproot), in one transaction | Listed tokens (built-in and personal list) first, then the native coin minus all fees |
| **Fee target** | mempool.space "hour fee" rate (about 1 hour), replace-by-fee enabled | EIP-1559: max fee = 2 × base fee + tip, the tip taken from what recent blocks actually paid (normally minutes); Base/Optimism L1 data fee included |
| **Safety checks** | Every input is verified against its full previous transaction (hash, script, amount), so an endpoint can't misreport amounts; duplicate outputs are ignored | The endpoint's chain id must match; a failed call aborts instead of counting as zero; the tip is capped at 3× what recent blocks paid; the endpoint never receives a transaction signed by your key before you confirm |
| **Skipped and reported** | Unconfirmed outputs; outputs worth less than their own fee; results below the dust limit; anything beyond one standard-size transaction (sweep again afterwards) | Tokens without native coin for gas (shows how much is needed); tokens that can't be transferred (frozen or paused); addresses with pending transactions |

**Destination checks:**
- Checksum, mainnet and well-formedness are verified.
- None of the swept addresses is allowed as the destination.
- An EVM destination that is a smart-contract wallet (e.g. a Safe) on another chain but not on the target chain is refused, because funds sent there could be lost. If that can't be checked on every chain, you must type `yes`.

**Good to know:**
- **Leftover:** a small amount of native coin may remain on EVM addresses as unused fee headroom.
- **Privacy:** all Bitcoin inputs go into one transaction, which links the swept wallets on-chain. To keep wallets separate, sweep one secret per run.
- **Thoroughness:** use `--gap 20` to sweep everything a wallet could have used.
- **Dry run:** `--dry-run` prints fully signed transactions. Anyone who gets them can broadcast them.
- **Failed lookups** are listed by address. Sweep again later to cover them.

**Not swept:**
- Zcash and Firo: reported; use their own wallets.
- Monero.
- Watch-only inputs: xpub, public keys, addresses.
- Multisig.

> ⚠️ **Transactions can't be reversed.** Double-check the destination, and sweep a small amount first. Mature wallets also offer sweeping: for large amounts, consider Electrum or Sparrow (Bitcoin) or importing the key into Rabby or MetaMask (EVM).
