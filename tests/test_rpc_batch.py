"""rpc_batch: EVM lookups survive an endpoint that is down, rate-limited or refuses large batches.
What one endpoint doesn't answer is asked from the next one, and an unanswered call stays unknown
(None): it is never turned into a zero balance. No network: a fake session plays the endpoints."""
import pytest

import walletcheck as W

CALLS = [("eth_getBalance", [f"0x{i:040x}", "latest"]) for i in range(8)]


class Response:
    def __init__(self, data, status=200):
        self.data, self.status = data, status
        self.status_code = status

    def raise_for_status(self):
        if self.status >= 400:
            import requests
            raise requests.HTTPError(f"HTTP {self.status}")

    def json(self):
        if isinstance(self.data, Exception):
            raise self.data
        return self.data


class Session:
    """behaviour: {url: function(payload) -> Response, or an exception to raise}."""
    def __init__(self, behaviour):
        self.behaviour, self.log = behaviour, []

    def post(self, url, json=None, timeout=None):
        self.log.append((url, [c["id"] for c in json]))
        out = self.behaviour[url](json)
        if isinstance(out, Exception):
            raise out
        return out


def answer(payload, only=None, value=lambda i: hex(100 + i)):
    return Response([{"jsonrpc": "2.0", "id": c["id"], "result": value(c["id"])}
                     for c in payload if only is None or c["id"] in only])


def good(payload):
    return answer(payload)


def down(payload):
    return ConnectionError("unreachable")


EXPECTED = [hex(100 + i) for i in range(8)]


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(W.time, "sleep", lambda *_: None)


def test_first_endpoint_answers_everything_in_one_request():
    s = Session({"a": good, "b": good})
    assert W.rpc_batch(s, ["a", "b"], CALLS) == EXPECTED
    assert s.log == [("a", list(range(8)))]                       # one request, the second endpoint is not asked


def test_endpoint_down_falls_back_to_the_next():
    s = Session({"a": down, "b": good})
    assert W.rpc_batch(s, ["a", "b"], CALLS) == EXPECTED
    assert [u for u, _ in s.log] == ["a", "b"]


def test_partial_answer_is_completed_by_the_next_endpoint():
    """A rate-limited endpoint answers 5 of 8 calls: only the other 3 go to the next endpoint."""
    s = Session({"a": lambda p: answer(p, only={0, 1, 2, 3, 4}), "b": good})
    assert W.rpc_batch(s, ["a", "b"], CALLS) == EXPECTED
    assert s.log == [("a", list(range(8))), ("b", [5, 6, 7])]


def test_endpoint_that_only_takes_small_batches_is_used_in_small_batches():
    def small_only(payload):                                       # like a free plan: at most 3 calls per batch
        return good(payload) if len(payload) <= 3 else Response([{"id": 0, "error": {"message": "batch too large"}}], 400)
    s = Session({"a": down, "b": small_only})
    assert W.rpc_batch(s, ["a", "b"], CALLS) == EXPECTED
    sizes = [len(ids) for u, ids in s.log if u == "b"]
    assert sizes == [8, 3, 3, 2]                                   # refused as a whole, then accepted in pieces
    assert [u for u, _ in s.log].count("a") == 1                   # an unreachable endpoint is not asked again


@pytest.mark.parametrize("bad", [
    lambda p: Response({"error": "not a list"}),
    lambda p: Response(ValueError("not json")),
    lambda p: Response("<html>rate limited</html>", 429),
    lambda p: Response([], 200),
    lambda p: Response([{"id": c["id"], "error": {"code": -32005, "message": "rate limit"}} for c in p]),
    lambda p: Response([{"id": c["id"], "result": None} for c in p]),
    lambda p: Response(["garbage", None, 7]),
])
def test_useless_answers_fall_back(bad):
    s = Session({"a": bad, "b": good})
    assert W.rpc_batch(s, ["a", "b"], CALLS) == EXPECTED


def test_answers_that_come_with_an_http_error_are_not_trusted():
    s = Session({"a": lambda p: Response(answer(p, value=lambda i: "0x0").data, 500), "b": good})
    assert W.rpc_batch(s, ["a", "b"], CALLS) == EXPECTED            # the zeros from the failing endpoint are ignored


@pytest.mark.parametrize("junk", ["", "0x", "0", "12", "0xzz", False, True, 0, 1, 0.0, [], {}, ["0x1"], None])
def test_answers_that_are_not_hex_numbers_are_not_answers(junk):
    """An endpoint that answers a balance with "", "0x", false, 0 ... has not answered. Read as a
    number, each of these would become a zero balance."""
    s = Session({"a": lambda p: answer(p, value=lambda i: junk), "b": good})
    assert W.rpc_batch(s, ["a", "b"], CALLS) == EXPECTED
    assert W.rpc_batch(Session({"a": lambda p: answer(p, value=lambda i: junk)}), ["a"], CALLS) is None


@pytest.mark.parametrize("junk", ["", "0", False, 0, [], {}, None, 12, b"0x1"])
def test_hexint_never_turns_junk_into_zero(junk):
    assert W._hexint(junk) is None


def test_hexint_reads_hex():
    assert W._hexint("0x0") == 0 and W._hexint("0x1f") == 31 and W._hexint("0x") == 0 and W._hexint("0xzz") is None


def test_empty_answer_is_fine_for_a_contract_call_but_not_for_a_balance():
    """"0x" is what eth_call and eth_getCode return for "nothing there". For a balance it is no answer."""
    calls = [("eth_call", [{"to": "0x" + "22" * 20, "data": "0x70a08231"}, "latest"]),
             ("eth_getCode", ["0x" + "22" * 20, "latest"]), ("eth_getBalance", ["0x" + "11" * 20, "latest"])]
    res = W.rpc_batch(Session({"a": lambda p: answer(p, value=lambda i: "0x")}), ["a"], calls)
    assert res == ["0x", "0x", None]


def test_error_null_is_a_normal_answer():
    def with_null_error(payload):
        return Response([{"jsonrpc": "2.0", "id": c["id"], "result": hex(100 + c["id"]), "error": None} for c in payload])
    s = Session({"a": with_null_error})
    assert W.rpc_batch(s, ["a"], CALLS) == EXPECTED and len(s.log) == 1


def test_requests_are_bounded_when_every_endpoint_refuses():
    """40 calls, three endpoints that all answer "429 Too Many Requests": each is asked once in full
    and once with one small batch, then left alone."""
    calls = [("eth_getBalance", [f"0x{i:040x}", "latest"]) for i in range(40)]
    s = Session({u: (lambda p: Response("slow down", 429)) for u in "abc"})
    assert W.rpc_batch(s, ["a", "b", "c"], calls) is None
    assert len(s.log) == 6 and sorted(len(ids) for _, ids in s.log) == [3, 3, 3, 40, 40, 40]
    s = Session({u: (lambda p: Response([{"id": c["id"], "error": {"code": -32005, "message": "limit"}} for c in p])) for u in "abc"})
    assert W.rpc_batch(s, ["a", "b", "c"], calls) is None and len(s.log) == 6


def test_empty_endpoint_list():
    assert W.rpc_batch(Session({}), [], CALLS) is None


def test_call_that_nobody_answers_stays_unknown_not_zero():
    """One call fails on every endpoint: it stays None, the rest is kept."""
    s = Session({"a": lambda p: answer(p, only={0, 1, 2, 3, 4, 5, 6}), "b": lambda p: answer(p, only=set())})
    res = W.rpc_batch(s, ["a", "b"], CALLS)
    assert res[:7] == EXPECTED[:7] and res[7] is None
    assert W._hexint(res[7]) is None                               # and the caller reports it as a failed lookup


def test_nothing_answered_at_all_is_none():
    s = Session({"a": down, "b": down})
    assert W.rpc_batch(s, ["a", "b"], CALLS) is None
    assert len(s.log) == 2                                         # each tried once, no retry storm
    s = Session({"a": lambda p: Response("busy", 503), "b": down})
    assert W.rpc_batch(s, ["a", "b"], CALLS) is None


def test_answers_with_foreign_or_odd_ids_are_ignored():
    def odd(payload):
        return Response([{"id": 99, "result": "0x1"}, {"id": "0", "result": "0x2"}, {"id": True, "result": "0x3"},
                         {"id": None, "result": "0x4"}, {"id": 0, "result": "0xabc", "error": {"message": "x"}}])
    s = Session({"a": odd, "b": good})
    assert W.rpc_batch(s, ["a", "b"], CALLS) == EXPECTED            # nothing from the odd endpoint was used


def test_ids_asked_from_one_endpoint_cannot_overwrite_other_answers():
    """The second endpoint is only asked for 5-7. If it also sends an answer for 0, that is ignored."""
    def pushy(payload):
        return Response([{"id": c["id"], "result": "0xdead"} for c in payload] + [{"id": 0, "result": "0xdead"}])
    s = Session({"a": lambda p: answer(p, only={0, 1, 2, 3, 4}), "b": pushy})
    res = W.rpc_batch(s, ["a", "b"], CALLS)
    assert res[:5] == EXPECTED[:5] and res[5:] == ["0xdead"] * 3


def test_empty_and_small_batches():
    assert W.rpc_batch(Session({}), ["a"], []) == []
    s = Session({"a": good})
    assert W.rpc_batch(s, ["a"], CALLS[:2]) == EXPECTED[:2]


def test_requests_are_bounded_when_one_call_always_fails():
    """A call that fails everywhere (e.g. a broken token contract) costs a bounded number of requests."""
    s = Session({u: (lambda p: answer(p, only={c["id"] for c in p} - {3})) for u in "abc"})
    res = W.rpc_batch(s, ["a", "b", "c"], CALLS)
    assert res[3] is None and [r for i, r in enumerate(res) if i != 3] == [e for i, e in enumerate(EXPECTED) if i != 3]
    assert len(s.log) == 6                                         # each endpoint: once in full, once for the open call


def test_scan_reports_failed_lookup_when_no_endpoint_answers(monkeypatch):
    """End to end through evm_check_chain: unanswered means error, never a zero balance."""
    monkeypatch.setitem(W.EVM_CHAINS["base"], "rpcs", ["a", "b"])
    results = {}
    W.evm_check_chain(Session({"a": down, "b": down}), "base", W.EVM_CHAINS["base"], ["0x" + "11" * 20], results)
    assert results["0x" + "11" * 20]["base"] == {"error": True}
    results = {}
    half = Session({"a": lambda p: answer(p, only={c["id"] for c in p if c["method"] != "eth_getBalance"}, value=lambda i: "0x0"),
                    "b": down})
    W.evm_check_chain(half, "base", W.EVM_CHAINS["base"], ["0x" + "11" * 20], results)
    entry = results["0x" + "11" * 20]["base"]
    assert entry["error"] is True and entry["native"] is None      # balance unknown, not 0


def test_scan_never_reports_empty_for_junk_answers(monkeypatch):
    """The whole path: every endpoint answers balance and nonce with junk. The address must come out
    as a failed lookup, not as an unused, empty address."""
    monkeypatch.setitem(W.EVM_CHAINS["base"], "rpcs", ["a", "b"])
    for junk in ("", "0x", False, 0, []):
        results = {}
        s = Session({u: (lambda p, junk=junk: answer(p, value=lambda i: junk)) for u in "ab"})
        W.evm_check_chain(s, "base", W.EVM_CHAINS["base"], ["0x" + "11" * 20], results)
        entry = results["0x" + "11" * 20]["base"]
        assert entry.get("error") is True and entry.get("native") is None and entry.get("nonce") is None, junk


def test_scan_combines_answers_from_two_endpoints(monkeypatch):
    """Endpoint a answers only balances, endpoint b only the rest: together a complete, correct result."""
    monkeypatch.setitem(W.EVM_CHAINS["base"], "rpcs", ["a", "b"])
    monkeypatch.setitem(W.EVM_CHAINS["base"], "tokens", {"TOK": "0x" + "33" * 20})

    def only(method_filter, value):
        def endpoint(payload):
            return Response([{"id": c["id"], "result": value(c)} for c in payload if method_filter(c["method"])])
        return endpoint
    values = {"eth_getBalance": hex(2 * 10 ** 18), "eth_getTransactionCount": "0x5"}

    def rest(c):
        if c["method"] == "eth_call":
            return hex(6) if c["params"][0]["data"] == "0x313ce567" else hex(7_000_000)
        return values[c["method"]]
    s = Session({"a": only(lambda m: m == "eth_getBalance", lambda c: values["eth_getBalance"]),
                 "b": only(lambda m: m != "eth_getBalance", rest)})
    results = {}
    W.evm_check_chain(s, "base", W.EVM_CHAINS["base"], ["0x" + "11" * 20], results)
    assert results["0x" + "11" * 20]["base"] == {"native": 2.0, "nonce": 5, "tokens": {"TOK": 7.0}, "error": False}


def test_token_verification_survives_a_partial_endpoint(monkeypatch):
    """`walletcheck tokens --verify`: the first endpoint answers only half, the second the rest."""
    monkeypatch.setitem(W.EVM_CHAINS["base"], "rpcs", ["a", "b"])
    entry = {"chain": "base", "symbol": "TOK", "address": "0x" + "33" * 20, "decimals": "6", "onchain_symbol": "",
             "name": "", "coingecko_id": "x", "source": "", "origin": "t", "line": 1}
    sym = "0x" + (32).to_bytes(32, "big").hex() + (3).to_bytes(32, "big").hex() + b"TOK".hex().ljust(64, "0")

    def full(c):
        return "0x6001" if c["method"] == "eth_getCode" else sym if c["params"][0]["data"] == "0x95d89b41" else hex(6)
    s = Session({"a": lambda p: Response([{"id": c["id"], "result": full(c)} for c in p if c["method"] == "eth_getCode"]),
                 "b": lambda p: Response([{"id": c["id"], "result": full(c)} for c in p])})
    assert [(st, d) for _, st, d in W.verify_tokens(s, [entry])] == [("OK", "symbol 'TOK', 6 decimals")]


def test_every_chain_has_at_least_two_endpoints_from_different_providers():
    for chain, cfg in W.EVM_CHAINS.items():
        hosts = {".".join(u.split("/")[2].split(".")[-2:]) for u in cfg["rpcs"]}
        assert len(cfg["rpcs"]) >= 2 and len(hosts) >= 2, chain
        assert all(u.startswith("https://") for u in cfg["rpcs"]), chain
        assert len(set(cfg["rpcs"])) == len(cfg["rpcs"]), chain


# ---- tools/check_endpoints.py (the scheduled health check) -------------------------------
def load_checker():
    import importlib.util
    import os
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "check_endpoints.py")
    spec = importlib.util.spec_from_file_location("check_endpoints", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_health_check_knows_every_chain_with_the_right_id():
    C = load_checker()
    assert set(C.CHAIN_IDS) == set(W.EVM_CHAINS)
    S = pytest.importorskip("walletcheck_sweep")
    assert C.CHAIN_IDS == S.EVM_CHAIN_IDS


def test_health_check_verdicts(monkeypatch):
    C = load_checker()

    def endpoint(answer):
        def post(url, json=None, timeout=None, headers=None):
            assert len(json) == W.RPC_SMALL_BATCH and json[0]["method"] == "eth_chainId"
            assert headers["User-Agent"].startswith("walletcheck/")
            return answer(json)
        monkeypatch.setattr(C.requests, "post", post)

    import time as _time

    def full(p, cid="0x1", age=30):
        block = {"number": "0x10", "timestamp": hex(int(_time.time()) - age)}
        return Response([{"id": c["id"], "result": cid if c["id"] == 0 else block if c["id"] == 1 else "0x10"} for c in p])
    endpoint(full)
    assert C.check("u", 1) == ""
    endpoint(lambda p: full(p, age=3 * 3600))
    assert "not in sync" in C.check("u", 1)                                # a node that stopped syncing
    endpoint(lambda p: Response([{"id": c["id"], "result": "0x1" if c["id"] != 1 else {"number": "0x10"}} for c in p]))
    assert "bad newest block" in C.check("u", 1)
    endpoint(lambda p: full(p, "0x89"))
    assert "serves chain id 137, expected 1" in C.check("u", 1)            # an endpoint for the wrong network
    endpoint(lambda p: Response(full(p).data[:2]))
    assert "did not answer a batch" in C.check("u", 1)
    endpoint(lambda p: Response("down", 525))
    assert C.check("u", 1) != ""
    endpoint(lambda p: Response({"error": "x"}))
    assert "unexpected answer" in C.check("u", 1)

    endpoint(lambda p: Response("slow down", 429))
    assert C.check("u", 1) == C.RATE_LIMITED                               # alive, but limiting us: a warning

    def unreachable(url, **_):
        raise C.requests.ConnectionError("no route")
    monkeypatch.setattr(C.requests, "post", unreachable)
    assert "ConnectionError" in C.check("u", 1)


def test_health_check_exit_code(monkeypatch, capsys):
    """A dead endpoint fails the check; one that only rate-limits the checking computer does not."""
    C = load_checker()
    monkeypatch.setattr(C.time, "sleep", lambda *_: None)
    tries = []

    def run(verdict_for):
        def fake_check(url, expected):
            tries.append(url)
            return verdict_for(url)
        monkeypatch.setattr(C, "check", fake_check)
        with pytest.raises(SystemExit) as e:
            C.main()
        return e.value.code, capsys.readouterr().out

    code, out = run(lambda url: "")
    assert code == 0 and "No endpoint failed" in out and out.count("OK  ") == sum(len(c["rpcs"]) for c in W.EVM_CHAINS.values())
    code, out = run(lambda url: C.RATE_LIMITED if "drpc" in url else "")
    assert code == 0 and "WARN" in out and "rate-limit this computer" in out
    tries.clear()
    code, out = run(lambda url: "HTTPError: 525" if url == W.EVM_CHAINS["ethereum"]["rpcs"][1] else "")
    assert code == 1 and "1 endpoint(s) failed" in out
    assert tries.count(W.EVM_CHAINS["ethereum"]["rpcs"][1]) == 3            # tried three times before giving up


def test_health_check_passes_once_the_endpoint_recovers(monkeypatch):
    C = load_checker()
    monkeypatch.setattr(C.time, "sleep", lambda *_: None)
    answers = iter(["HTTPError: 503", ""])
    monkeypatch.setattr(C, "check", lambda url, expected: next(answers))
    assert C.check_patiently("u", 1) == ""
