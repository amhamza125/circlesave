"""CircleSave offline negative + lifecycle suite. Run: python3 test_offline.py"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as H

PASS = []
def ok(name):
    PASS.append(name); print("PASS", name)

E1 = "https://example.org/clinic-reminders.html"
E2 = "https://example.org/school-fees.html"
PURPOSE1 = "Pay for text appointment reminders for clinics to reduce missed appointments."
CONTRIB = 1000

def setup():
    c = H.fresh(900, 240)
    H.set_time(1765324800)
    H.WEB[E1] = H.page("Clinic study: clinics using text reminders reported fewer missed appointments. Response rate 62 percent.")
    H.WEB[E2] = H.page("School fees invoice: term fees due for the spring term, payable to the school office.")
    return c

def jury(verdict, reason, flag="NONE"):
    H.PROMPT_FN = lambda prompt, images=None: {"verdict": verdict, "reason_code": reason, "injection_flag": flag}

def make_circle(c, cap=3, contrib=CONTRIB):
    cid = H.call(c, H.A, c.create_circle, "Clinic savers", contrib, cap, value=contrib)
    H.call(c, H.B, c.join_circle, int(cid), value=contrib)
    out = H.call(c, H.C, c.join_circle, int(cid), value=contrib)
    if cap == 3:
        assert out.startswith("ACTIVE"), out
    return int(cid)

def contribute_all(c, cid, who=(H.A, H.B, H.C), contrib=CONTRIB):
    for w in who:
        H.call(c, w, c.contribute, cid, value=contrib)

def bal(c, who):
    return int(H.call(c, H.OUT, c.get_balance, who))

def circle(c, cid):
    return json.loads(H.call(c, H.OUT, c.get_circle, cid))

def member(c, cid, who):
    return json.loads(H.call(c, H.OUT, c.get_member, cid, who))

# 1. create/join gates, activation, exact deposit
c = setup()
H.expect_err(c, H.A, c.create_circle, "", CONTRIB, 3, code="BAD_TITLE", value=CONTRIB)
H.expect_err(c, H.A, c.create_circle, "T", 0, 3, code="BAD_CONTRIBUTION", value=0)
H.expect_err(c, H.A, c.create_circle, "T", CONTRIB, 2, code="BAD_MEMBER_CAP", value=CONTRIB)
H.expect_err(c, H.A, c.create_circle, "T", CONTRIB, 6, code="BAD_MEMBER_CAP", value=CONTRIB)
H.expect_err(c, H.A, c.create_circle, "T", CONTRIB, 3, code="BAD_AMOUNT", value=CONTRIB - 1)
cid = int(H.call(c, H.A, c.create_circle, "Clinic savers", CONTRIB, 3, value=CONTRIB))
H.expect_err(c, H.A, c.join_circle, cid, code="ALREADY_MEMBER", value=CONTRIB)
H.expect_err(c, H.B, c.join_circle, cid, code="BAD_AMOUNT", value=1)
H.expect_err(c, H.B, c.join_circle, 99, code="CIRCLE_NOT_FOUND", value=CONTRIB)
H.call(c, H.B, c.join_circle, cid, value=CONTRIB)
assert circle(c, cid)["state"] == "FORMING"
out = H.call(c, H.C, c.join_circle, cid, value=CONTRIB)
assert out.startswith("ACTIVE") and circle(c, cid)["round"] == "1"
H.expect_err(c, H.D, c.join_circle, cid, code="BAD_STATE", value=CONTRIB)
ov = json.loads(H.call(c, H.OUT, c.get_overview))
assert ov["total_in_wei"] == "3000" and ov["locked_wei"] == "3000" and ov["n_active"] == "1"
ok("create/join: exact deposit, cap 3-5, duplicate/full/state gates, activation")

# 2. cancel before start + expire unfilled: full deposit refunds, pull only
c = setup()
cid = int(H.call(c, H.A, c.create_circle, "T", CONTRIB, 3, value=CONTRIB))
H.call(c, H.B, c.join_circle, cid, value=CONTRIB)
H.expect_err(c, H.B, c.cancel_circle, cid, code="NOT_CREATOR")
H.expect_err(c, H.A, c.expire_circle, cid, code="JOIN_OPEN")
H.call(c, H.A, c.cancel_circle, cid)
assert bal(c, H.A) == CONTRIB and bal(c, H.B) == CONTRIB
H.expect_err(c, H.A, c.cancel_circle, cid, code="BAD_STATE")
H.call(c, H.A, c.withdraw)
assert H.TRANSFERS[-1] == (H.A, CONTRIB) and bal(c, H.A) == 0
H.expect_err(c, H.A, c.withdraw, code="NOTHING_TO_WITHDRAW")
cid2 = int(H.call(c, H.A, c.create_circle, "T2", CONTRIB, 4, value=CONTRIB))
H.expect_err(c, H.OUT, c.expire_circle, cid2, code="NOT_MEMBER")
H.set_time(H.now_unix() + 901)
H.expect_err(c, H.B, c.join_circle, cid2, code="JOIN_CLOSED", value=CONTRIB)
H.call(c, H.A, c.expire_circle, cid2)
assert bal(c, H.A) == CONTRIB
ok("cancel/expire before start refund deposits in full via pull credits")

# 3. contribute gates + rotation round (no bids), conservation
c = setup(); cid = make_circle(c)
H.expect_err(c, H.OUT, c.contribute, cid, code="NOT_MEMBER", value=CONTRIB)
H.expect_err(c, H.A, c.contribute, cid, code="BAD_AMOUNT", value=CONTRIB + 1)
H.call(c, H.A, c.contribute, cid, value=CONTRIB)
H.expect_err(c, H.A, c.contribute, cid, code="ALREADY_CONTRIBUTED", value=CONTRIB)
H.call(c, H.B, c.contribute, cid, value=CONTRIB)
H.call(c, H.C, c.contribute, cid, value=CONTRIB)
H.expect_err(c, H.OUT, c.settle_round, cid, code="NOT_MEMBER")
H.expect_err(c, H.A, c.settle_round, cid, code="ROUND_OPEN")
H.set_time(H.now_unix() + 241)
H.expect_err(c, H.A, c.contribute, cid, code="ROUND_CLOSED", value=CONTRIB)
out = H.call(c, H.B, c.settle_round, cid)
assert "ROTATION" in out and "pot 3000" in out, out
assert bal(c, H.A) == 3000 and bal(c, H.B) == 0 and bal(c, H.C) == 0
assert member(c, cid, H.A)["pot_round"] == "1"
assert circle(c, cid)["round"] == "2"
ok("contribution gates; rotation pot to first member; settle permission-gated")

# 4. discount auction: verified bid wins, discount split equally + remainder
c = setup(); cid = make_circle(c)
contribute_all(c, cid)
# B bids discount 301 (odd: share 150 each to A,C, remainder 1 to B)
H.expect_err(c, H.OUT, c.bid_early, cid, 100, PURPOSE1, E1, H.bound_hash(H.WEB[E1]), code="NOT_MEMBER")
H.expect_err(c, H.B, c.bid_early, cid, 0, PURPOSE1, E1, H.bound_hash(H.WEB[E1]), code="BAD_DISCOUNT")
H.expect_err(c, H.B, c.bid_early, cid, 3000, PURPOSE1, E1, H.bound_hash(H.WEB[E1]), code="BAD_DISCOUNT")
H.expect_err(c, H.B, c.bid_early, cid, 100, "", E1, H.bound_hash(H.WEB[E1]), code="BAD_PURPOSE")
H.expect_err(c, H.B, c.bid_early, cid, 100, PURPOSE1, "http://example.org/x", H.bound_hash(H.WEB[E1]), code="BAD_URL")
H.expect_err(c, H.B, c.bid_early, cid, 100, PURPOSE1, E1, "zz", code="BAD_HASH")
H.expect_err(c, H.B, c.bid_early, cid, 100, PURPOSE1, E1, "0" * 64, code="EVIDENCE_MISMATCH")
H.expect_err(c, H.B, c.bid_early, cid, 100, PURPOSE1, "https://example.org/missing.html", H.bound_hash(H.WEB[E1]), code="FETCH_FAILED")
H.call(c, H.B, c.bid_early, cid, 301, PURPOSE1, E1, H.bound_hash(H.WEB[E1]))
H.expect_err(c, H.B, c.bid_early, cid, 100, PURPOSE1, E2, H.bound_hash(H.WEB[E2]), code="DUPLICATE_BID")
H.expect_err(c, H.C, c.bid_early, cid, 500, PURPOSE1, E1, H.bound_hash(H.WEB[E1]), code="REPLAYED_EVIDENCE")
# C bids higher discount but jury rejects purpose -> ineligible
H.call(c, H.C, c.bid_early, cid, 900, "Pay school fees.", E2, H.bound_hash(H.WEB[E2]))
jury("PURPOSE_REJECTED", "PURPOSE_UNSUPPORTED")
out = H.call(c, H.A, c.verify_bid, cid, H.C)
assert out.startswith("PURPOSE_REJECTED"), out
H.expect_err(c, H.A, c.verify_bid, cid, H.C, code="BAD_STATE")
H.expect_err(c, H.OUT, c.verify_bid, cid, H.B, code="NOT_MEMBER")
jury(" purpose_verified ", "evidence_supports_purpose")  # normalization inside jury fn
out = H.call(c, H.C, c.verify_bid, cid, H.B)
assert out.startswith("PURPOSE_VERIFIED"), out
bid = json.loads(H.call(c, H.OUT, c.get_bid, cid, 1, H.B))
assert bid["evidence_refs"] == sorted([H.bound_hash(H.WEB[E1]), H.sha_text(PURPOSE1)])
H.set_time(H.now_unix() + 241)
out = H.call(c, H.A, c.settle_round, cid)
assert "DISCOUNT_AUCTION" in out, out
assert bal(c, H.B) == 3000 - 301 + 1 and bal(c, H.A) == 150 and bal(c, H.C) == 150
ok("verified discount auction wins over higher rejected bid; split+remainder exact")

# 5. jury malformed / injection / swapped evidence fail closed, bid stays SUBMITTED
c = setup(); cid = make_circle(c); contribute_all(c, cid)
H.call(c, H.B, c.bid_early, cid, 100, PURPOSE1, E1, H.bound_hash(H.WEB[E1]))
jury("PURPOSE_VERIFIED", "EVIDENCE_UNRELATED")  # inconsistent pair
H.expect_err(c, H.A, c.verify_bid, cid, H.B, code="JURY_MALFORMED")
jury("PURPOSE_VERIFIED", "EVIDENCE_SUPPORTS_PURPOSE", flag="DETECTED")
out = H.call(c, H.A, c.verify_bid, cid, H.B)
assert "INJECTION_DETECTED" in out, out
c = setup(); cid = make_circle(c); contribute_all(c, cid)
H.call(c, H.B, c.bid_early, cid, 100, PURPOSE1, E1, H.bound_hash(H.WEB[E1]))
H.WEB[E1] = H.page("Silently replaced evidence text.")
jury("PURPOSE_VERIFIED", "EVIDENCE_SUPPORTS_PURPOSE")
calls = H.PROMPT_CALLS["n"]
H.expect_err(c, H.A, c.verify_bid, cid, H.B, code="EVIDENCE_MISMATCH")
assert H.PROMPT_CALLS["n"] == calls  # jury never called on changed content
assert json.loads(H.call(c, H.OUT, c.get_bid, cid, 1, H.B))["status"] == "SUBMITTED"
# unverified bid is ineligible: rotation wins instead
H.set_time(H.now_unix() + 241)
out = H.call(c, H.A, c.settle_round, cid)
assert "ROTATION" in out and bal(c, H.A) == 3000
ok("malformed jury, injection forcing, evidence swap fail-closed, unverified ineligible")

# 6. default: deposit covers shortfall, eligibility lost, full lifecycle to completion
c = setup(); cid = make_circle(c)
contribute_all(c, cid)
H.set_time(H.now_unix() + 241)
H.call(c, H.A, c.settle_round, cid)  # A rotation pot 3000
# round 2: C misses; A,B contribute. Pot = 2000 + C deposit cover 1000 = 3000.
H.call(c, H.A, c.contribute, cid, value=CONTRIB)
H.call(c, H.B, c.contribute, cid, value=CONTRIB)
H.expect_err(c, H.C, c.bid_early, cid, 100, PURPOSE1, E1, H.bound_hash(H.WEB[E1]), code="NOT_CONTRIBUTED")
H.set_time(H.now_unix() + 241)
out = H.call(c, H.A, c.settle_round, cid)
assert "pot 3000" in out, out  # deposit covered C's shortfall in full
assert bal(c, H.B) == 3000  # rotation skips A (paid), B next eligible
mc = member(c, cid, H.C)
assert mc["defaulted"] == "1" and mc["deposit_remaining"] == "0" and mc["pot_round"] == ""
# round 3: C defaulted - cannot bid even after contributing; A,B,C contribute.
contribute_all(c, cid)
H.expect_err(c, H.C, c.bid_early, cid, 100, PURPOSE1, E1, H.bound_hash(H.WEB[E1]), code="DEFAULTED")
H.expect_err(c, H.A, c.bid_early, cid, 100, PURPOSE1, E1, H.bound_hash(H.WEB[E1]), code="ALREADY_RECEIVED")
H.set_time(H.now_unix() + 241)
out = H.call(c, H.B, c.settle_round, cid)
# A,B already received, C defaulted -> no eligible -> split 3000 among contributors
assert "SPLIT_NO_ELIGIBLE" in out, out
assert circle(c, cid)["state"] == "COMPLETED"
# deposits refunded at completion: A,B +1000 each, C 0 (consumed by cover)
assert bal(c, H.A) == 3000 + 1000 + 1000
assert bal(c, H.B) == 3000 + 1000 + 1000
assert bal(c, H.C) == 1000
ov = json.loads(H.call(c, H.OUT, c.get_overview))
assert ov["locked_wei"] == "0" and ov["n_completed"] == "1" and ov["n_defaults"] == "1"
# everyone withdraws; contract ends empty, conservation exact
for w in (H.A, H.B, H.C):
    H.call(c, w, c.withdraw)
assert c.balance == 0
ov = json.loads(H.call(c, H.OUT, c.get_overview))
assert ov["total_in_wei"] == ov["total_withdrawn_wei"] == "11000"  # 3000 deposits + 3000+2000+3000
ok("default cover + eligibility loss + no-eligible split + completion refunds, ends empty")

# 7. repeat default with empty deposit: pot short, still settles and completes
c = setup(); cid = make_circle(c)
# round 1: only A contributes; B,C default, deposits cover -> pot 3000 to A
H.call(c, H.A, c.contribute, cid, value=CONTRIB)
H.set_time(H.now_unix() + 241)
out = H.call(c, H.A, c.settle_round, cid)
assert "pot 3000" in out and bal(c, H.A) == 3000
# round 2: nobody contributes; deposits empty for B,C, A deposit covers 1000
H.set_time(H.now_unix() + 241)
out = H.call(c, H.A, c.settle_round, cid)
assert "pot 1000" in out, out
# no eligible (A paid, B/C defaulted), no contributors -> split among all: 334/333/333
assert bal(c, H.A) == 3000 + 334 and bal(c, H.B) == 333 and bal(c, H.C) == 333
# round 3: nobody contributes, all deposits empty -> pot 0, completes
H.set_time(H.now_unix() + 241)
out = H.call(c, H.A, c.settle_round, cid)
assert "pot 0" in out and circle(c, cid)["state"] == "COMPLETED"
ov = json.loads(H.call(c, H.OUT, c.get_overview))
assert ov["locked_wei"] == "0" and ov["n_defaults"] == "3"
ok("repeat defaults: uncovered shortfall shrinks pot, zero-pot round still completes")

# 8. no admin surface; creator has no special fund access after start
c = setup(); cid = make_circle(c)
for name in ("admin_withdraw", "set_creator", "pause", "upgrade", "sweep"):
    assert not hasattr(c, name), name
H.expect_err(c, H.A, c.cancel_circle, cid, code="BAD_STATE")
H.expect_err(c, H.A, c.expire_circle, cid, code="BAD_STATE")
H.expect_err(c, H.A, c.withdraw, code="NOTHING_TO_WITHDRAW")
ok("no admin methods; creator cannot cancel/expire/withdraw after activation")

print(f"\nALL {len(PASS)} GROUPS PASS")
