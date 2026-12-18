"""바 캐릭터 공룡알(12-18): 기절 → 알 → 두드려 깨기 → 공룡 → 판(`on_morph`) → 닫으면 캐릭터로 돌아옴.

그리고 공룡 점프 규칙에서 보호막·날개 아이템이 빠졌는지(v0.71). tk 창은 띄우지 않는다(withdraw).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PC = os.path.dirname(HERE)
sys.path.insert(0, PC)
sys.path.insert(0, os.path.join(PC, "windows"))

import cooldown_dino as dino  # noqa: E402
from skins import buddy as bmod  # noqa: E402
from test_char_interact import make_buddy, packdir, run, tkroot  # noqa: E402,F401


def egg_center(b):
    x0, y0, x1, y1 = b._egg_box()
    return (x0 + x1) / 2, (y0 + y1) / 2


def tap(b, clock, x, y):
    b.react(x, y)
    b.tap_up()
    clock.t += 0.05
    b.step()


def laid(tkroot, packdir):
    b, clock = make_buddy(tkroot, packdir)
    opened = []
    b.on_morph = lambda: opened.append(clock.t)
    b._faint("기절")
    run(b, clock, bmod.EGG_AFTER - 0.2)
    assert b._egg is None                       # 1초 전에는 아직
    run(b, clock, 0.4)
    assert b._egg is not None
    return b, clock, opened


def test_shake_faint_lays_egg_and_hatching_opens_board(tkroot, packdir):
    b, clock, opened = laid(tkroot, packdir)
    run(b, clock, bmod.EGG_ROLL)
    x0, _y0, x1, _y1 = b._egg_box()
    assert x1 <= b.x - b.w / 2 or x0 >= b.x + b.w / 2   # 캐릭터 곁에, 겹치지 않게
    assert not b.catch(*egg_center(b))          # 알을 누른 것은 끌기가 아니다
    for i in range(len(dino.EGG_CRACKS)):
        tap(b, clock, *egg_center(b))
        assert b._egg["hits"] == i + 1 and b._egg["hatch"] is None   # 금만 번진다
    tap(b, clock, *egg_center(b))                # 한 번 더: 깨진다
    assert b._egg["hatch"] is not None
    run(b, clock, bmod.HATCH_SEC + 0.1)
    assert b._egg is None and b._dino_at is not None and not opened   # 공룡이 섰고 판은 아직
    b._draw()
    assert b.c.itemcget(b._items[b.c], "state") == "hidden"          # 캐릭터는 숨었다
    run(b, clock, bmod.MORPH_OPEN + 0.1)
    assert len(opened) == 1                      # 판은 한 번만 연다
    run(b, clock, 2.0)
    assert len(opened) == 1
    b.unmorph()                                  # 앱이 판을 닫았다
    assert b._dino_at is None and b._egg is None and b.mode == ""
    assert b.x == b.home_x
    b._draw()
    assert b.c.itemcget(b._items[b.c], "state") == "normal"
    assert not b.c.find_withtag(bmod.EGG_TAG)


def test_give_up_lays_no_egg(tkroot, packdir):
    b, clock = make_buddy(tkroot, packdir)
    b.on_morph = lambda: None
    b._give_up()
    assert b.mode == "포기" and b.motion == "포기"   # 반응은 그대로
    run(b, clock, bmod.GIVEUP_SEC - 0.5)
    assert b.mode == "포기" and b._egg is None and b._egg_due is None


def test_unhatched_egg_goes_away(tkroot, packdir):
    b, clock, opened = laid(tkroot, packdir)
    run(b, clock, bmod.EGG_LIFE + 0.2)
    assert b._egg is None and not opened


def test_no_egg_without_board(tkroot, packdir):
    b, clock = make_buddy(tkroot, packdir)
    b._faint("기절")                             # 앱이 on_morph 를 안 걸었다 (미리보기·시험)
    run(b, clock, 3.0)
    assert b._egg is None


def test_dino_rules_have_no_items():
    for name in ("SHIELD", "WING", "WING_ON", "WING_AT", "WING_BACK", "ITEM_ART", "ITEM_CHANCE",
                 "GLIDE_FRAMES", "SHIELD_GRACE"):
        assert not hasattr(dino, name), name
    g = dino.Game(seed=1)
    assert not hasattr(g, "items") and not hasattr(g, "shield") and not hasattr(g, "wing")
    g.press_jump()
    g.release_jump()
    seen = set()
    while g.state == "run" and g.run_t < dino.FPS * 90:
        dino._bot(g)
        g.step()
        seen.update(e[0] for e in g.events)
        g.events.clear()
    assert g.score > 300
    assert seen <= {"jump", "land", "crash", "score", "stage"}   # stage: 단계 그림 바뀜 (12-18)
