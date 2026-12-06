"""skeptic r4 derived-copies, F-D (RECON-22 not fail-closed): generic-v1 treats ANY bare URL (scheme, any host, at
most a search/index/wiki path) as generic, although RECON-22 names it a 'bare common URL'. A withheld message that is
a bare URL to a private or sensitive site is then 'generic': no copy of it outside its group is a carrier
(identity.carrier_relations drops identical/contains for a generic W), so every copy stays readable.
Shape: P's user row is 'https://www.kinderwunschzentrum-muenchen.de/' (withheld); an unrelated conversation O shows
the same link. Control: a URL with a path (not generic) is held. Copy into tests/integration/."""

from __future__ import annotations

import pytest

from app.brain import identity

from .. import brain_jarvis as bj
from .test_brain_api import client  # noqa: F401 - client is a fixture
from .test_brain_later_062 import state
from .test_brain_withhold_identity import DAY, T, conversation, message_of, run, withhold

pytestmark = pytest.mark.usefixtures("clean_db")


@pytest.mark.parametrize("w,generic", [("https://www.kinderwunschzentrum-muenchen.de/", True),
                                       ("https://anna-mueller-therapie.example.org/", True),
                                       ("https://drive.example.org/s/Xk29fQ", False)])
async def test_skr4dc_a_copy_of_a_withheld_private_link_is_held_outside_every_group(client, tmp_path, w, generic):
    assert identity.generic(w, whole=True) is generic
    fx = bj.mini(tmp_path / "fx")
    db = fx["db"]
    p = conversation(db, "up", T, [("user", w), ("assistant", "Opened it.")])
    o = conversation(db, "uo", T + DAY, [("user", "Which link did I send you yesterday?"), ("assistant", w)])
    await run(fx)
    await withhold(client, (await message_of("up", p[0]))[0].id)
    seen = {"withhold": await state("uo", o[1])}
    await run(fx)
    seen["later import"] = await state("uo", o[1])
    assert set(seen.values()) == {"held"}, seen
