#!/usr/bin/env python3
"""Health check of every EVM RPC endpoint that walletcheck uses (run twice a month by CI).

For each endpoint: it must answer, it must serve the expected chain, its newest block must be
recent (a node that has stopped syncing would report old balances), and it must accept a batch of
RPC_SMALL_BATCH calls, the smallest batch size walletcheck falls back to. A scan keeps working
when one endpoint of a chain is down, so a dead endpoint would otherwise go unnoticed.

    python tools/check_endpoints.py        # exit code 1 if an endpoint fails

An endpoint that answers "429 Too Many Requests" even after two retries is alive but is limiting
the computer that runs this check (CI runners share their addresses with many others). That is
reported as a warning, not as a failure.

Sends no wallet data: only eth_chainId, eth_getBlockByNumber and eth_blockNumber."""
import sys
import time

import requests

import walletcheck as W

CHAIN_IDS = {"ethereum": 1, "arbitrum": 42161, "polygon": 137, "base": 8453, "optimism": 10, "bsc": 56,
             "avalanche": 43114}


RATE_LIMITED = "429 Too Many Requests"
MAX_BLOCK_AGE = 15 * 60          # seconds; every supported chain makes blocks far more often


def check_patiently(url, expected, pauses=(5, 20)):
    """check(), repeated after a pause while the endpoint has a problem."""
    problem = check(url, expected)
    for pause in pauses:
        if not problem:
            break
        time.sleep(pause)
        problem = check(url, expected)
    return problem


def check(url, expected):
    """'' if the endpoint is fine, otherwise what is wrong with it."""
    batch = [{"jsonrpc": "2.0", "id": 0, "method": "eth_chainId", "params": []},
             {"jsonrpc": "2.0", "id": 1, "method": "eth_getBlockByNumber", "params": ["latest", False]}]
    batch += [{"jsonrpc": "2.0", "id": i, "method": "eth_blockNumber", "params": []} for i in range(2, W.RPC_SMALL_BATCH)]
    headers = {"User-Agent": f"walletcheck/{W.__version__}"}          # the same as in a scan
    try:
        r = requests.post(url, json=batch, timeout=20, headers=headers)
        if r.status_code == 429:
            return RATE_LIMITED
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
    if chain_id != expected:
        return f"serves chain id {chain_id}, expected {expected}"
    try:
        age = time.time() - int(by_id[1]["timestamp"], 16)
    except (TypeError, KeyError, ValueError):
        return f"bad newest block: {str(by_id[1])[:60]}"
    return "" if age < MAX_BLOCK_AGE else f"newest block is {age / 60:.0f} minutes old: the node is not in sync"


def main():
    if set(CHAIN_IDS) != set(W.EVM_CHAINS):
        sys.exit("CHAIN_IDS in tools/check_endpoints.py does not match walletcheck.EVM_CHAINS")
    failed = limited = 0
    for chain, cfg in W.EVM_CHAINS.items():
        for url in cfg["rpcs"]:
            problem = check_patiently(url, CHAIN_IDS[chain])
            verdict = "OK  " if not problem else "WARN" if problem == RATE_LIMITED else "FAIL"
            failed += verdict == "FAIL"
            limited += verdict == "WARN"
            print(f"{verdict}  {chain:10} {url}  {problem}", flush=True)
            time.sleep(1)                                  # don't hammer providers that serve several chains
    if limited:
        print(f"\n{limited} endpoint(s) are alive but rate-limit this computer (not counted as a failure).")
    print(f"\n{failed} endpoint(s) failed." if failed else "\nNo endpoint failed.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
