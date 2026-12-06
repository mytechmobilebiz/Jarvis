"""Skeptic r4 releases-oracle: RECON-92 (C1:recon64_piece_in_hand SURVIVED, "no reachable shape found").

A reachable shape: W1 is a Hermes fold (row 2 absorbed the request of row 3); W2 is withheld in another, unrelated
conversation. A later backup holds W1's row with its first request only (a piece of the withheld fold) and a new row
in W2's conversation that repeats W1's absorbed request word for word (a part of what the admin withheld). That row is
held 'new in a later backup' for W2's decision; the importer adds its relations to every other withheld text in hand
(here W1's piece: nothing relates) and D3 settles them with Processor.all_in_hand. W1's text is only a piece, so the
evidence must not be 'none' (one click) and the conversation's 'release rows with no relation' must not free it.
Copy into command-center/backend/tests/integration/ of an F-R3 copy. Synthetic data only."""

from __future__ import annotations

import pytest

from .. import brain_jarvis as bj
from .test_brain_api import as_, client  # noqa: F401 - client is a fixture
from .test_brain_later_062 import holds, state
from .test_brain_withhold_identity import DAY, T, conversation, message_of, run, secret, withhold

pytestmark = pytest.mark.usefixtures("clean_db")

FIRST = "Please look again at the hosting migration before lunch."
SECOND = "Please look again at the landing page copy with the usual care."


@pytest.fixture
def fx(tmp_path) -> dict[str, str]:
    return bj.mini(tmp_path / "fx")


async def _shape(client, fx) -> tuple[int, int]:
    db = fx["db"]
    rows = conversation(db, "ro_wf", T, [("user", "Hello there, one more thing for today."), ("user", FIRST),
                                         ("user", SECOND), ("assistant", "On it, both points are noted.")])
    bj.fold(db, "ro_wf", rows[1], [rows[2]])  # W1: the fold keeps row 2 (FIRST) and absorbs row 3 (SECOND)
    q = conversation(db, "ro_q", T + DAY, [("user", "What did the vendor say?"), ("assistant", secret("zqro92w2")),
                                           ("user", "Thanks.")])
    await run(fx)
    await withhold(client, (await message_of("ro_wf", rows[1]))[0].id)
    await withhold(client, (await message_of("ro_q", q[1]))[0].id)
    await bj.settle(fx, keep=False)
    # the later backup: W1's row holds its first request only (a piece of the fold), and W2's conversation gets a new
    # row repeating the absorbed request
    bj.change(db, "UPDATE messages SET content = ?, absorbed_message_uids = '[]' WHERE id = ?", FIRST, rows[1])
    z = bj.add_row(db, "ro_q", "user", SECOND, T + 2 * DAY)
    await run(fx)
    return (await message_of("ro_q", z))[-1].id, z


async def test_ro92_a_row_compared_only_with_a_piece_of_the_withheld_fold_is_never_none(client, fx):
    z, _ = await _shape(client, fx)
    h = (await holds(client)).get(z)
    assert h, "the new row of W2's conversation is held"
    assert "none" not in (h.get("relations") or []) and not h.get("one_click"), h


async def test_ro92_release_unrelated_never_frees_it(client, fx):
    z, zrow = await _shape(client, fx)
    await as_(client, "admin")
    sess = (await holds(client))[z]["session"]
    r = await client.post("/api/brain/sessions/%d/holds/release-unrelated" % sess)
    assert z not in (r.json().get("released") or []), r.text
    await run(fx)
    assert await state("ro_q", zrow) == "held"


async def test_ro92_sweep_a_new_child_of_w2_conversation_repeating_the_absorbed_request_is_never_none(client, fx):
    """RECON-92's second site (the central sweep is not told about pieces): as above, but the repeat is in a new
    conversation of the later backup, a markerless child of W2's conversation (O-D1: it joins W2's group)."""
    db = fx["db"]
    rows = conversation(db, "ro_wf", T, [("user", "Hello there, one more thing for today."), ("user", FIRST),
                                         ("user", SECOND), ("assistant", "On it, both points are noted.")])
    bj.fold(db, "ro_wf", rows[1], [rows[2]])
    q = conversation(db, "ro_q", T + DAY, [("user", "What did the vendor say?"), ("assistant", secret("zqro92w3")),
                                           ("user", "Thanks.")])
    await run(fx)
    await withhold(client, (await message_of("ro_wf", rows[1]))[0].id)
    await withhold(client, (await message_of("ro_q", q[1]))[0].id)
    await bj.settle(fx, keep=False)
    bj.change(db, "UPDATE messages SET content = ?, absorbed_message_uids = '[]' WHERE id = ?", FIRST, rows[1])
    c = conversation(db, "ro_c", T + 2 * DAY, [("user", SECOND), ("assistant", "Noted, I will do that.")],
                     parent="ro_q")
    await run(fx)
    h = await holds(client)
    z = (await message_of("ro_c", c[0]))[-1].id
    assert z in h, ("the child's row is held", await state("ro_c", c[0]))
    assert "none" not in (h[z].get("relations") or []) and not h[z].get("one_click"), h[z]
