#!/usr/bin/env python3
"""Health check of every EVM RPC endpoint that walletcheck uses (run twice a month by CI).

For each endpoint: it must answer, it must serve the expected chain, and it must accept a batch
of RPC_SMALL_BATCH calls, the smallest batch size walletcheck falls back to. A scan keeps working
when one endpoint of a chain is down, so a dead endpoint would otherwise go unnoticed.

    python tools/check_endpoints.py        # exit code 1 if an endpoint fails

Sends no wallet data: only eth_chainId and eth_blockNumber."""
import sys

import requests

import walletcheck as W

CHAIN_IDS = {"ethereum": 1, "arbitrum": 42161, "polygon": 137, "base": 8453, "optimism": 10, "bsc": 56,
             "avalanche": 43114}


def check(url, expected):
    """'' if the endpoint is fine, otherwise what is wrong with it."""
    batch = [{"jsonrpc": "2.0", "id": 0, "method": "eth_chainId", "params": []}]
    batch += [{"jsonrpc": "2.0", "id": i, "method": "eth_blockNumber", "params": []} for i in range(1, W.RPC_SMALL_BATCH)]
    headers = {"User-Agent": f"walletcheck/{W.__version__}"}          # the same as in a scan
    try:
        r = requests.post(url, json=batch, timeout=20, headers=headers)
        r.raise_for_status()
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        return f"{type(e).__name__}: {str(e)[:80]}"
    if not isinstance(data, list):
        return f"unexpected answer: {str(data)[:80]}"
    by_id = {d.get("id"): d.get("result") for d in data if isinstance(d, dict)}
    if any(by_id.get(i) is None for i in range(W.RPC_SMALL_BATCH)):
        return f"did not answer a batch of {W.RPC_SMALL_BATCH} calls: {str(data)[:80]}"
    try:
        chain_id = int(by_id[0], 16)
    except (TypeError, ValueError):
        return f"bad chain id {by_id[0]!r}"
    return "" if chain_id == expected else f"serves chain id {chain_id}, expected {expected}"


def main():
    if set(CHAIN_IDS) != set(W.EVM_CHAINS):
        sys.exit("CHAIN_IDS in tools/check_endpoints.py does not match walletcheck.EVM_CHAINS")
    failed = 0
    for chain, cfg in W.EVM_CHAINS.items():
        for url in cfg["rpcs"]:
            problem = check(url, CHAIN_IDS[chain])
            failed += bool(problem)
            print(f"{'FAIL' if problem else 'OK  '}  {chain:10} {url}  {problem}")
    print(f"\n{failed} endpoint(s) failed." if failed else "\nAll endpoints answer.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
