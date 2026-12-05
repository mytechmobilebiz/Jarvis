"""Fix round 4, step F4, RECON-86 (fresh seed 13126, round-4 arm): the admin withholds a reply that quotes a user's
message ('In that conversation you wrote: > ...'); the plain row it quotes stays readable where it was typed. Plan 4.3
('holds no plain row that is a part of the withheld text, only a reply quote', owner Q8 (a)) says so; the oracle
counts the quoted message among the withheld words (B2 on 13126). Owner point, not decided here: the expectation the
oracle reads is recorded as a strict xfail (it starts failing, XPASS, if the product ever holds the quoted row).
Synthetic data only."""

from __future__ import annotations

import pytest

from .test_brain_contract_062 import client, world  # noqa: F401 - fixtures

pytestmark = pytest.mark.usefixtures("clean_db")

ORIG = "Please finish the vendor review with the usual care."


@pytest.mark.xfail(strict=True, reason="RECON-86: plan 4.3 / owner Q8 (a) keep the quoted plain row readable; owner point")
async def test_f4_recon86_a_withheld_reply_quote_holds_the_plain_row_it_quotes(world):
    w = world()
    a = w.session("telegram")
    orig, _ = w.turn(a, ORIG)
    b = w.session("telegram")
    w.turn(b, "What did I ask in the other conversation?")
    q = w.add(b, "assistant", "In that conversation you wrote:\n> " + ORIG)
    d = w.snap("d")
    await w.imp(d)
    await w.withhold(b, q)
    w.settle(d)
    assert await w.status(b, q) == "certain"
    assert await w.status(a, orig) != "readable"
