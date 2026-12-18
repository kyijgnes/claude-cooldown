"""공룡 점프 단계(12-18): 점수에 따라 배경·장애물 그림만 바뀌고 규칙(판정·속도·난수)은 그대로인지.

사막 0 · 숲 250 · 설원 600 · 수정 동굴 1000 · 바닷속 1500 · 우주 2000, 2600 점마다 사막부터 다시.
이미 나온 장애물은 나올 때의 단계 그림을 끝까지 쓴다. tk 창은 띄우지 않는다(withdraw).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PC = os.path.dirname(HERE)
sys.path.insert(0, PC)
sys.path.insert(0, os.path.join(PC, "windows"))

import tkinter as tk  # noqa: E402

import pytest  # noqa: E402

import cooldown_dino as dino  # noqa: E402
from skins.base import set_palette  # noqa: E402


def test_stage_of_scores():
    want = {0: 0, 249: 0, 250: 1, 599: 1, 600: 2, 999: 2, 1000: 3, 1499: 3, 1500: 4, 1999: 4,
            2000: 5, 2599: 5, 2600: 0, 2849: 0, 2850: 1, 4600: 5, 5200: 0}
    assert {s: dino.stage_of(s) for s in want} == want
    assert [st["key"] for st in dino.STAGES] == ["desert", "forest", "snow", "cave", "sea", "space"]


def test_looks_keep_hit_frames():
    """단계 그림은 지금 선인장·새 틀과 크기가 같다 (작은 것 8×17 · 큰 것 12×25 · 나는 것 22×10 두 장)."""
    for st in dino.STAGES:
        for a, colors in st["small"]:
            assert dino.size(a) == dino.size(dino.CACTUS_S)
            assert len(colors) >= len({ch for r in a for ch in r} - {".", "o"})
        assert dino.size(st["big"][0]) == dino.size(dino.CACTUS_L)
        frames, colors = st["fly"][1], st["fly"][2]
        assert len(frames) == 2
        for f in frames:
            assert dino.size(f) == dino.size(dino.BIRD[0])


@pytest.mark.parametrize("stage", range(len(dino.STAGES)))
def test_hitbox_is_cactus_and_bird(stage):
    """판정 칸은 단계와 상관없이 선인장·새 칸 그대로 (그림만 바뀐다)."""
    for kind, art in (("cactus", dino.CACTUS_S), ("cactus_big", dino.CACTUS_L), ("bird", dino.BIRD[0])):
        for count in (1, 2, 3):
            ob = dino.Obstacle(kind, 100.0, count, 0, 0.0, 0, stage, 1)
            base = dino.Obstacle(kind, 100.0, count, 0, 0.0, 0)
            assert list(ob.hit_runs()) == list(base.hit_runs())
            rows, _ = ob.look()
            assert dino.size(rows) == dino.size(art)
            assert [(x, y, f) for _r, x, y, f in ob.look_parts()] == [(x, y, f) for _r, x, y, f in ob.parts()]


def _run(seed, frames, patch_stage=None):
    g = dino.Game(seed=seed, width=460)
    if patch_stage is not None:
        g_stage_of = dino.stage_of
        dino.stage_of = patch_stage
    try:
        g.press_jump()
        g.release_jump()
        g._collides = lambda: None   # 끝까지 달리게 (판정은 따로 본다)
        seen = []
        for _ in range(frames):
            before = len(g.obstacles) and g.obstacles[-1]
            g.step()
            last = g.obstacles[-1] if g.obstacles else None
            if last is not None and last is not before:
                seen.append((last, g.score, g.stage, g.stage_edge, last.x, last.stage))
        return g, seen
    finally:
        if patch_stage is not None:
            dino.stage_of = g_stage_of


def test_full_loop_and_old_obstacles_keep_their_look():
    """2600 점을 넘겨 한 바퀴 돌고, 장애물은 나올 때 단계로 남고 새 땅 위(오른쪽)에서 나온다."""
    g, seen = _run(4, dino.FPS * 60 * 4)
    assert g.score > 2900
    stages = [s[2] for s in seen]
    assert set(stages) == set(range(len(dino.STAGES)))
    assert 0 in stages[stages.index(5):]                 # 우주 뒤에 사막으로 돌아왔다
    for ob, score, stage, edge, x, ob_stage in seen:
        assert ob_stage == stage == dino.stage_of(score)
        assert x >= edge                                 # 새 땅 위에서 나온다 (옛 땅 위에 새 그림이 없다)
    # 나온 뒤에는 단계가 바뀌어도 제 그림
    assert all(ob.stage == st for ob, _s, st, *_ in seen)


def test_stages_do_not_touch_rules():
    """단계는 난수도 판정도 안 쓴다: 단계를 늘 사막으로 묶어도 장애물이 똑같이 나온다."""
    _g1, a = _run(2, dino.FPS * 100)
    _g2, b = _run(2, dino.FPS * 100, patch_stage=lambda s: 0)
    assert [(o.kind, o.count, o.lift, o.gap, round(x, 3)) for o, *_r, x, _st in a] == \
           [(o.kind, o.count, o.lift, o.gap, round(x, 3)) for o, *_r, x, _st in b]
    assert {st for *_r, st in a} == {0, 1, 2, 3}          # 100초면 수정 동굴까지
    assert {st for *_r, st in b} == {0}


def test_crossing_edge_and_mix():
    g = dino.Game(seed=1, width=460)
    g.press_jump()
    g.release_jump()
    g._collides = lambda: None
    g.distance = 249.9 / dino.SCORE_COEF
    g.step()
    assert g.stage == 1 and g.stage_from == 0 and g.stage_k == 0
    assert g.stage_edge == 460 and g.stage_mix == 0
    for _ in range(dino.STAGE_FADE):
        g.step()
    assert g.stage_mix == 1 and g.stage_edge == 0   # 6px 씩 90 걸음이면 판을 다 건넜다
    assert ("stage", 1) in g.events


@pytest.fixture
def tkroot():
    r = tk.Tk()
    r.withdraw()
    yield r
    r.destroy()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_board_draws_every_stage(tkroot, theme):
    """판이 단계마다 그 단계 하늘로 그려지고, 넘어가는 중·밤 드는 중에도 그린다."""
    set_palette(theme)
    import cooldown_dino_view as V

    b = V.DinoBoard(tkroot, width=460, seed=3)
    b._alive = False
    n = 0 if theme == "dark" else 1
    g = b.game
    g.press_jump()
    g.release_jump()
    g._collides = lambda: None
    for i, st in enumerate(dino.STAGES):
        g.distance = (st["at"] + 5) / dino.SCORE_COEF
        g.step()
        assert g.stage == i
        b.draw()                                         # 넘어가는 중
        for _ in range(dino.STAGE_FADE + 1):
            g.step()
        g.night = 0
        b.draw()
        assert b._sky == st["sky"][n]
        assert b._img.getpixel((459, 149)) != (0, 0, 0)
        g.night = dino.NIGHT_FRAMES - 30                 # 밤 드는 중 (섞기)
        b.draw()
    b.close()
    set_palette("dark")


def _hits(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("width", [dino.MIN_W, 720])
def test_words_do_not_touch_sun_or_moon(tkroot, theme, width):
    """첫 화면·멈춤·끝난 화면의 글자·점수·단추가 해·달·행성과도, 서로도 안 겹친다 (여섯 단계, 낮과 밤)."""
    set_palette(theme)
    import cooldown_dino_view as V

    b = V.DinoBoard(tkroot, width=width, seed=3, best=99999)
    b._alive = False
    g, u = b.game, dino.U
    orbs, marks = [], []
    disc, art = b._disc, b._art

    def see_disc(cx, cy, r, *a, **k):
        rx = 15 if r == 9 else r                         # 행성은 고리까지 (위아래로는 행성 안쪽 높이)
        orbs.append(((cx - rx) * u, (cy - r) * u, (cx + rx + 1) * u, (cy + r + 1) * u))
        disc(cx, cy, r, *a, **k)

    def see_art(rows, x, y, *a, **k):
        if rows is dino.RESTART or rows is dino.CLOSE:
            w, h = dino.size(rows)
            marks.append((round(x), round(y), round(x) + w, round(y) + h))
        art(rows, x, y, *a, **k)

    b._disc, b._art = see_disc, see_art
    for stage, st in enumerate(dino.STAGES):
        for night in (0, dino.NIGHT_FRAMES - dino.STAGE_FADE * 2):
            for state in ("ready", "run", "over"):       # run 은 멈춤 화면
                g.stage = g.stage_from = stage
                g.night, g.state = night, state
                b.paused = state == "run"
                g.over_t, b._over_k, b._freeze, b._flash = dino.OVER_WAIT + 9, 99, 0, 0
                orbs.clear()
                marks.clear()
                b.draw()
                boxes = marks + [b.c.bbox(i) for i in b.c.find_withtag("txt") if b.c.itemcget(i, "text").strip()]
                assert len(marks) == (2 if state == "over" else 1)
                assert bool(orbs) == (st["key"] not in ("cave", "sea"))
                for i, box in enumerate(boxes):
                    assert box[0] >= 0 and box[1] >= 0 and box[2] <= width
                    where = (st["key"], state, box)
                    assert not any(_hits(box, o) for o in orbs), where
                    if state != "over":                   # 끝난 화면 글자는 한 자씩이라 옆 글자 여백이 닿는다
                        assert not any(_hits(box, o) for o in boxes[i + 1:]), where
    b.close()
    set_palette("dark")
