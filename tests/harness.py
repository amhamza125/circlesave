"""Offline harness: stub genlayer runtime, load CircleSave.py, drive it.

Chain model: sent value lands in contract balance first and stays even on
revert (runner behaviour); emitted transfers leave immediately. Accounted
total locked_wei + credited_wei must equal physical balance after every
successful call (conserve()). expect_err asserts exact error code,
unchanged stored state and zero transfers.
"""
import sys, os, types, json, hashlib, calendar, datetime as _dt

TRANSFERS = []
WEB = {}
PROMPT_FN = None
PROMPT_CALLS = {"n": 0}
CLOCK = {"iso": "2026-12-11T00:00:00"}

class UserError(Exception):
    pass

class _Msg:
    sender_address = "0x" + "a" * 40
    value = 0
    @property
    def datetime(self):
        return CLOCK["iso"]

class _Resp:
    def __init__(self, body, status=200, url=None):
        self.body = body
        self.status = status
        self.url = url

class _Web:
    @staticmethod
    def get(url):
        if url not in WEB:
            raise Exception("unreachable: " + str(url))
        v = WEB[url]
        if isinstance(v, tuple):
            return _Resp(v[0], 200, v[1])
        return _Resp(v, 200, url)

class _Nondet:
    web = _Web()
    @staticmethod
    def exec_prompt(prompt, response_format=None, images=None):
        assert PROMPT_FN is not None, "no jury stub set"
        PROMPT_CALLS["n"] += 1
        return PROMPT_FN(prompt, images)

class _Eq:
    @staticmethod
    def strict_eq(fn):
        return fn()

class _Public:
    def write(self, fn):
        return fn
    write.payable = staticmethod(lambda fn: fn)
    def view(self, fn):
        return fn

class _Recipient:
    def __init__(self, addr):
        self.addr = str(addr)
    def emit_transfer(self, value=None):
        TRANSFERS.append((self.addr, int(value)))

class _Contract:
    balance = 0

gl = types.ModuleType("genlayer")
gl.contract = types.SimpleNamespace(Contract=_Contract)
gl.public = _Public()
gl.vm = types.SimpleNamespace(UserError=UserError)
gl.message = _Msg()
gl.nondet = _Nondet()
gl.eq_principle = _Eq()
gl.evm = types.SimpleNamespace(contract_interface=lambda cls: _Recipient)
storage = types.ModuleType("genlayer.storage")

class GenerationError(Exception):
    pass

_ALLOCATING = {"on": False}

class TreeMap(dict):
    def __init__(self, *args, **kwargs):
        if not _ALLOCATING["on"]:
            raise GenerationError("generic storage cannot be instantiated in __init__")
        super().__init__(*args, **kwargs)

storage.TreeMap = TreeMap
storage.GenerationError = GenerationError
gtypes = types.ModuleType("genlayer.types")
gtypes.Address = lambda a: str(a)
gtypes.u256 = int
gtypes.bigint = int
sys.modules["genlayer"] = gl
sys.modules["genlayer.storage"] = storage
sys.modules["genlayer.types"] = gtypes

_HERE = os.path.dirname(os.path.abspath(__file__))
SRC_PATH = next(p for p in (os.path.join(_HERE, "..", "CircleSave.py"),
                            os.path.join(_HERE, "..", "contract", "CircleSave.py"))
                if os.path.exists(p))
SRC = open(SRC_PATH).read()
assert "TreeMap()" not in SRC, "generic storage instantiated in source"
assert len(SRC.encode()) < 39000, "source over 39,000 bytes"
ns = {}
exec(compile(SRC, "CircleSave.py", "exec"), ns)
CircleSave = ns["CircleSave"]
extract = ns["_extract_text"]

A = "0xd2af69bb67d446526661a80a280820599c601ed3"
B = "0x0bba411375d7074178980e610b5311dd6ed34d74"
C = "0x6fa23bd191266a8680c195ec6a618d2d9d584cab"
D = "0x" + "4" * 40
OUT = "0x" + "1" * 40

def set_time(unix):
    CLOCK["iso"] = _dt.datetime.utcfromtimestamp(unix).strftime("%Y-%m-%dT%H:%M:%S")

def now_unix():
    s = CLOCK["iso"]
    return calendar.timegm((int(s[0:4]), int(s[5:7]), int(s[8:10]),
                            int(s[11:13]), int(s[14:16]), int(s[17:19])))

_MAPS = ("circles", "members", "bids", "evidence_index", "balances")
_SCALARS = ("join_window", "round_window", "next_cid", "n_circles", "n_active",
            "n_completed", "n_cancelled", "n_bids", "n_verified", "n_defaults",
            "total_in", "locked_wei", "credited_wei", "total_withdrawn")

def fresh(join_window=900, round_window=240):
    TRANSFERS.clear()
    WEB.clear()
    PROMPT_CALLS["n"] = 0
    globals()["PROMPT_FN"] = None
    gl.message.sender_address = A
    c = CircleSave.__new__(CircleSave)
    _ALLOCATING["on"] = True
    try:
        for m in _MAPS:
            setattr(c, m, TreeMap())
    finally:
        _ALLOCATING["on"] = False
    CircleSave.__init__(c, join_window, round_window)
    c.balance = 0
    return c

def call(c, sender, fn, *args, value=0):
    gl.message.sender_address = sender
    gl.message.value = value
    if value:
        c.balance += value
    before = len(TRANSFERS)
    try:
        out = fn(*args)
    finally:
        for (_r, amt) in TRANSFERS[before:]:
            c.balance -= amt
    conserve(c)
    return out

def conserve(c):
    accounted = int(c.locked_wei) + int(c.credited_wei)
    assert int(c.balance) == accounted, \
        f"conservation broken: balance={c.balance} accounted={accounted}"
    assert int(c.total_in) == accounted + int(c.total_withdrawn), \
        "total_in != locked + credited + withdrawn"

def _snap(c):
    parts = [json.dumps({k: v for k, v in getattr(c, m).items()}, sort_keys=True)
             for m in _MAPS]
    parts += [str(getattr(c, s)) for s in _SCALARS]
    parts.append(str(len(TRANSFERS)))
    return tuple(parts)

def expect_err(c, sender, fn, *args, code, value=0):
    snap = _snap(c)
    bal = int(c.balance)
    try:
        call(c, sender, fn, *args, value=value)
    except UserError as e:
        assert str(e) == code, f"expected {code}, got {e}"
        assert _snap(c) == snap, f"state changed on {code}"
        # sent value stays in balance on revert (runner stray); account it away
        c.balance = bal
        return
    raise AssertionError(f"expected UserError {code}, call succeeded")

def page(text):
    return ("<html><head><title>t</title><style>x{}</style></head><body><p>"
            + text + "</p><script>evil()</script></body></html>").encode()

def bound_hash(body):
    return hashlib.sha256(extract(body).encode()).hexdigest()

def sha_text(s):
    return hashlib.sha256(s.encode()).hexdigest()
