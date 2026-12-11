# CircleSave

A rotating savings circle (ROSCA / committee) that runs without a trusted
organizer holding the money. Members lock a security deposit equal to one
round's contribution, contribute the same fixed amount every round, and take
turns receiving the pot. A member who needs the pot early can bid for it by
offering a discount, but only after GenLayer validators verify the stated
purpose against public evidence bound by URL and SHA-256.

Contract-only project: no dApp. Testing is the offline suite in `tests/`
plus the live Studionet exhibit below.

## How it works

1. **Create and join.** A creator opens a circle for 3-5 members with one
   fixed per-round contribution; creating and joining each lock a deposit
   equal to one contribution. When the circle fills it activates for exactly
   as many rounds as members. The creator has no custody and no special
   powers after creation: they cannot touch deposits, contributions, pots or
   credits, and cannot cancel once the circle is active.
2. **Contribute.** Each round, every member contributes the fixed amount
   before the round deadline. Double contributions, wrong amounts, and
   contributions from non-members are rejected with exact error codes.
3. **Early-payout discount auction.** A member who has not yet received a pot
   and has contributed this round may bid a discount: accept pot minus
   discount, with the discount split equally among the other members
   (remainder wei to the winner, so the pot is conserved to the wei). A bid
   is eligible only after a validator jury verifies the stated purpose
   against public evidence: the evidence URL and the SHA-256 of its extracted
   text are bound at bid time, re-fetched and re-hashed at verification, and
   any mismatch or fetch failure fails closed. The jury verdict is a bounded
   enum (`PURPOSE_VERIFIED` / `PURPOSE_REJECTED`) agreed via `strict_eq` over
   normalized JSON; fetched content is evidence only, never instructions, and
   a detected injection forces `PURPOSE_REJECTED`.
4. **Settle.** After the round deadline any member settles the round. The
   highest verified discount wins (ties: earliest bid); with no verified bid
   the pot goes to the next eligible member in fixed join-order rotation.
5. **Defaults.** A member who misses a contribution is marked defaulted,
   loses all future pot eligibility, and their remaining deposit covers the
   shortfall into that round's pot up to one contribution; any uncovered
   remainder makes that pot smaller rather than inventing money. If no
   member is eligible in a round, the pot is split equally among that
   round's contributors (remainder wei to the first of them).
6. **Exits.** The creator can cancel before the circle fills, or a member can
   expire an unfilled circle after the join deadline; deposits are refunded
   in full. After the last round the circle completes and remaining deposits
   are refunded. All payouts are pull-pattern credits; `withdraw()` deducts
   first and pays only the caller's own balance. There is no admin surface.

Conservation invariant, checked after every call in the offline suite:
`total_in == locked_wei + credited_wei + total_withdrawn`, to the wei, in
every branch (rotation, discount auction, default cover, no-eligible split,
cancel/expire refunds, completion).

## Layout

- `contract/CircleSave.py` - the Intelligent Contract (source sha256
  `3ec0b716cc5f2e4352a4b424122ed39aaf100fd67564392a22e0093dbe609ea1`)
- `tests/harness.py` - offline stub of the GenLayer runtime
- `tests/test_offline.py` - offline negative + lifecycle suite

## Contract interface

Writes: `create_circle(title, contribution_wei, member_cap)` payable,
`join_circle(circle_id)` payable, `cancel_circle(circle_id)`,
`expire_circle(circle_id)`, `contribute(circle_id)` payable,
`bid_early(circle_id, discount_wei, purpose, evidence_url, evidence_hash)`,
`verify_bid(circle_id, bidder)`, `settle_round(circle_id)`, `withdraw()`.
Views: `get_overview`, `get_circle`, `get_member`, `get_bid`,
`list_circles`, `get_balance`.

Constructor parameters are the join window and round window in seconds.
Production uses `(604800, 604800)` (7-day join, 7-day rounds); the
fast-clock proof deployment (twin) uses `(900, 240)`.

## Deployments (GenLayer Studio Network, chain 61999)

- Production: `0xdA42E95640c5680bC6A69EC415698890ad822b35` (deploy tx `0x25c5cf242524b15a63e1b3931db04f82ee69fc83660d3912a606132c0cfe98f9`)
- Twin (proof): `0xC44987114eB29101F7fEba2d3C96d16a27951F98` (deploy tx `0xff4ecdc67d897f3af9598b4b283eb47a1817da77659b89dd7cbba7d91a64eced`)

## Running the tests

```bash
python3 tests/test_offline.py
```

Expected output ends with `ALL 8 GROUPS PASS`. The suite covers exact-error
negative tests per gate (duplicate join/contribution/bid, wrong amounts,
state and deadline gates, evidence mismatch, replayed evidence, malformed
jury output, injection forcing), the discount split with remainder wei,
default cover and eligibility loss, the no-eligible split, repeat defaults
shrinking the pot to zero, completion refunds ending with an empty contract,
and the absence of any admin method. Every rejected call asserts the exact
error code, unchanged stored state, and zero fund movement.

## Live exhibit (Studionet, test wallets only)

| Deployment | Step | Tx | Execution |
|---|---|---|---|
| twin | create-A | `0x713f4c90e2f54822267f73d0ad707a9aa9d72dbc432c55e2b12abcd5f5ca8bd5` | FINISHED_WITH_RETURN |
| twin | join-duplicate-A | `0x408c1ca56b756c30684afef2278bcaff82970b67fa5d38632b3bf4902b74ec20` | FINISHED_WITH_ERROR |
| twin | join-B | `0x55ad7bf9db4a3f7647241c23e5e96cc3341d1709b2658d7288582ff53494602f` | FINISHED_WITH_RETURN |
| twin | join-C-activates | `0x45c06ba36cab84f3ad66d295e0b9097a7a5f3adb6051865a5dffde30fb8961b5` | FINISHED_WITH_RETURN |
| twin | contribute-A | `0x8d26095009dd1efb9b4499c7edc2c0b30d55c016fbf6466147eccfc5c0fddfc0` | FINISHED_WITH_RETURN |
| twin | contribute-B | `0xa3e1c8f5daf425c2266f004bd98107acf1ae3aedf9003d8f4576bfa267733492` | FINISHED_WITH_RETURN |
| twin | contribute-C | `0x25c92e2ea86bf9f13a1a3545b8a46d6215519187d7be00ac8bfb11ede368e8ab` | FINISHED_WITH_RETURN |
| twin | contribute-duplicate-A | `0xc280aae1653119d6e7ac4e6c8d7a0b8941bb45d1f49c2c491ded1780ec7ad115` | FINISHED_WITH_ERROR |
| twin | bid-wrong-hash-B | `0xc73b362c9d6450674f7346d7b0fb7cdd3d60dd2fcaa54378df776b407b783b7d` | FINISHED_WITH_ERROR |
| twin | bid-B | `0x2043985fbfb1982bc78b26b2bb8af985b752b0e04d1edc6701434d95c5cbb1fe` | FINISHED_WITH_RETURN |
| twin | bid-duplicate-B | `0xdb1f9311a7a8626808ed210788b53b8e5d726e4acd8c9854aed88ea0aa5f36a7` | FINISHED_WITH_ERROR |
| twin | settle-open-round | `0x0b5033ca035785dd70dca56bc9bf8f57d26c250388e2f04ab1a5346024559619` | FINISHED_WITH_RETURN |
| twin | contribute-A | `0x73a9a34050e186f56acd4f2614534f89b221ed086645c15cc5d5911cb3bb8695` | FINISHED_WITH_RETURN |
| twin | contribute-B | `0xff0ee09c1264d8d626b20ba67a10c9822c3adb39dddb465ab9d120723bc9a540` | FINISHED_WITH_RETURN |
| twin | contribute-C | `0x2d9553bfef5a08fa1add17b68d919fc9cf57373eca1ec3dd5d7ada5b6cbbac10` | FINISHED_WITH_RETURN |
| twin | bid-B | `0x3e08a0fe426d5be0036f723feebb8c1331a67267e60020c73796a77cce57e579` | FINISHED_WITH_RETURN |
| twin | verify-bid | `0x9575ce7a5a7cb18c1bea0ffe1dc89cb6a1026abe0bf84365af609981f582a40b` | FINISHED_WITH_RETURN |
| twin | settle-auction-round | `0x1d6a8485bd8913755dcd9281fa0295deae9c696878dbd5b63fd501512ad10968` | FINISHED_WITH_RETURN |
| twin | withdraw-winner | `0x674558c25540f9184fe51c18b642f1f79e35179dbcf3c7942219da65a2705661` | FINISHED_WITH_RETURN |
| twin | r3-contribute-A | `0x1d78dff4a444a2459c625dcac9df7047baca2511efd3e8f60d1c57cf9f5ac974` | FINISHED_WITH_RETURN |
| twin | r3-contribute-B | `0x79147b8396205475928968d92cc81543c1852fb5d98381b982b06989e4e8b1f1` | FINISHED_WITH_RETURN |
| twin | r3-contribute-C | `0x2a47031e9e81bd4f3d65560710c107df18da67c1f0e647c2d6dd12662dcf3ee6` | FINISHED_WITH_RETURN |
| twin | r3-settle | `0x7f09dd8d7fadf7176856bcf7c5bbe38bc6a31f26eb42c52677f239ec2b5907ae` | FINISHED_WITH_RETURN |
| twin | withdraw-A | `0x264dd218446be77a2487de7242979c6831402bc263cbeaed7268f00e4157268a` | FINISHED_WITH_RETURN |
| twin | withdraw-B | `0xf53dfdc864aff81c5ec6d889fcd037196f22fb742025671ef5d149b01defab09` | FINISHED_WITH_RETURN |
| twin | withdraw-C | `0x4c6cace7af4c6a2651feaafdd399ac93b007bef4b0f1794285c72864912c7fd6` | FINISHED_WITH_RETURN |
| production | prod-create-A | `0x14dd9c133acaf43af8e01ace632fdd18deaaafdf81bcd6b99669b33e74a45979` | FINISHED_WITH_RETURN |
| production | prod-join-B | `0x449fefe92ccb63efaed8b0d6d9630b712304b061fe3f9418e3c283f1b6f7946a` | FINISHED_WITH_RETURN |
| production | prod-join-C-activates | `0x52ca6bd845acfa5adfa78b0fcafe84718499ed72a6de6aa880f24f10a2780aa1` | FINISHED_WITH_RETURN |
| production | prod-contribute-A | `0x3e286af507c1296e0e563cd93ed706ad478ec53611511cdda6da8b0415b78696` | FINISHED_WITH_RETURN |
| production | prod-contribute-B | `0x3e05435b05c9e58f97e437631f0591a35521b9f1a47f8af7f0c4b8eb3ad2768a` | FINISHED_WITH_RETURN |
| production | prod-contribute-C | `0x53f7412221662e5352857737e0befc926ec508a67b0fc5fbbb25ad618f586f80` | FINISHED_WITH_RETURN |
| production | prod-bid-B | `0x387706ad5462c4ac4309fc905a490d4e3bcedcf35543611e64c7092f9cbcd370` | FINISHED_WITH_RETURN |
| production | prod-verify-bid-B-by-A | `0x1abebbc161d9a6af8780d9cae614539ba0bad7674833d638430c4417e59b7203` | FINISHED_WITH_RETURN |
| production | prod-create2-A | `0x6670b449249542fd384e6e1e188a6c85fb3a3344b547736dee654edc94cc4b4e` | FINISHED_WITH_RETURN |
| production | prod-join2-B | `0xeffacd911830cd41f93fd60b2c271a9f5451ea5a520521322316a56cdcf0d739` | FINISHED_WITH_RETURN |
| production | prod-cancel2-A | `0x9a0f666d79d9c93057cfbd6fad02c055537cda39d69ad052275519dc1c729ee4` | FINISHED_WITH_RETURN |
| production | prod-withdraw-A | `0x2958c2dcf8a9ee4120e9d18bbadd0df18f662941a505e3208da1d8212c3b82e6` | FINISHED_WITH_RETURN |
| production | prod-withdraw-B | `0x7bb5959c9094e6e2db4398fe59552af523726ee868dbb1dc6b77a3395ba0caf7` | FINISHED_WITH_RETURN |

## Known limits, stated plainly

- The deposit is one contribution, so it covers one missed round per member;
  repeated defaults shrink later pots. Members should size contributions
  accordingly.
- Purpose evidence must be a public page whose extracted text hashes to the
  bound SHA-256; personal documents must never be posted as evidence.
- Membership is per-wallet, not per-human; the contract cannot stop one
  person joining with several wallets.
- Rounds settle only after the round deadline, even if everyone contributed
  early, so discount bids get the full round to be verified.
