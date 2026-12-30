"""부품 인형의 놀거리: 꾹 눌러 늘이기 · 납작 · 휠로 공 말기 · 등 돌려 삐짐 · 부르르 털기. 그림은 임시 캐릭터다."""
import json
import os
import random
import shutil
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import buddy_trace as bt  # noqa: E402
import doll_pack as dp  # noqa: E402
from test_puppet import cursor, hand, packs, pose, press, tkroot  # noqa: E402,F401

import cooldown_puppet as cp  # noqa: E402


def squeeze(h, spot="배"):
    """꾹 눌러 눌림 그림이 나온 뒤."""
    x, y = press(h, spot)
    h.run(.34)
    h.b.hold(x, y)
    h.run(.3)
    assert h.b.motion == "눌림"
    return x, y


def pull(h, x, y, dx, dy, sec=.5):
    for i in range(round(sec / .04)):
        q = min(1, (i + 1) * .08)
        h.b.drag(x + dx * q, y + dy * q)
        h.run(.04)


def let_go(h):
    h.down = False
    h.b.put_down()


def spin(h, n):
    for _ in range(n):
        h.b.wheel(h.b.x, h.b.y1 - 20, 120)
        h.run(.12)


def cell(h):
    return h.b.fine.pup.cell()["이름"]


def test_stretches_from_the_floor_and_comes_back(hand):
    b, home = hand.b, hand.b.x
    x, y = squeeze(hand)
    pull(hand, x, y, 0, -42)
    p = b.fine.pup
    assert b.mode == "늘임" and cell(hand).startswith("긴몸") and p.long.v > 1.6
    assert b._carry.at == (bt.OX + b.x, bt.OY + b.y1)      # 발은 바닥 그 자리
    top = b._img.height()
    assert top > b.height * 1.5
    let_go(hand)
    hand.run(1.6)
    assert b._carry is None and b.mode == "" and cell(hand).startswith(dp.SIT) and abs(b.x - home) < .01
    hand.run(1)
    assert abs(p.long.v - 1) < .01 and b._img.height() < b.height * 1.35


@pytest.mark.parametrize("way", (1, -1))
def test_leans_to_the_hand(hand, way):
    x, y = squeeze(hand)
    pull(hand, x, y, 30 * way, -20)
    p, sign = hand.b.fine.pup, hand.b.fine.sign()
    assert p.lean.v * sign * way > 15
    root = p.plan(1)[0][2]      # 꼬리는 몸을 따라 눕지 않는다 (바닥 밑으로 안 내려간다)
    p.lean.v, was = 0.0, root
    assert abs(p.plan(1)[0][2][1] - was[1]) < .08


def test_pressed_down_goes_flat_and_pops(hand):
    x, y = squeeze(hand, "머리")
    pull(hand, x, y, 0, 30)
    p = hand.b.fine.pup
    assert cell(hand) == "납작+1" and p.face == "질끈"
    let_go(hand)
    hand.run(.12)
    assert p.v["뜀"].v > 1 and p.face == "놀람"
    hand.run(2)
    assert hand.b.mode == "" and p.flat.v < .05


def test_belly_has_room_to_be_pressed_flat(hand):
    x, y = squeeze(hand, "배")      # 배는 바닥에서 가깝다: 바 안에서만 내려도 다 눌린다
    pull(hand, x, y, 0, bt.H - 1 - y)
    assert cell(hand) == "납작+1", hand.b.fine.pup.flat.v


def test_pulled_too_far_lets_go_of_the_floor(hand):
    x, y = squeeze(hand)
    pull(hand, x, y, 0, -160, 1.2)
    b = hand.b
    assert b.mode == "끌림" and b.fine.pup.held and cell(hand).startswith(dp.HANG)
    let_go(hand)
    hand.run(8)
    assert b._carry is None and b.mode == "" and not b.fine.pup.bent


def test_small_shake_while_pressing_is_not_a_pull(hand):
    x, y = squeeze(hand)
    hand.b.drag(x + 5, y - 5)
    hand.run(.2)
    assert hand.b.mode == "" and hand.b._carry is None
    let_go(hand)
    hand.run(1)
    assert not hand.b.held


def test_dragged_before_the_squeeze_is_a_plain_drag(hand):
    x, y = press(hand, "배")
    hand.run(.3)
    hand.b.drag(x, y - 40)
    assert hand.b.mode == "끌림"


def test_release_the_app_never_told(hand):
    x, y = squeeze(hand)
    pull(hand, x, y, 0, -40)
    hand.down = False
    hand.run(2)
    assert hand.b.mode == "" and hand.b._carry is None


def test_third_pull_braces(hand):
    p, long = hand.b.fine.pup, []
    for i in range(3):
        x, y = squeeze(hand)
        pull(hand, x, y, 0, -16, 1)
        long.append(p.long.v)
        assert p.face.startswith("화남") == (i == 2)
        let_go(hand)
        n = len(hand.lines)
        hand.run(2)
        assert ("|제 몸 봄|" in "".join(hand.lines[n:])) == (i == 1), hand.lines[n:]
        hand.run(3)
    assert long[2] < long[0] - .1


def test_four_spins_make_a_ball_that_rolls_and_opens(hand):
    b = hand.b
    spin(hand, 3)
    assert b.mode == ""
    spin(hand, 1)
    assert b.mode == "공" and cell(hand) == "공+0"
    names, plan = [c["이름"] for c in b.fine.pup.m.cells], b.fine.pup.plan(1)
    assert "꼬리" not in [r[0] for r in plan]
    assert [names[r[1]] for r in plan[:2]] == ["공꼬리+0", "공+0"] and plan[0][2] == plan[1][2]     # 감은 꼬리가 같이 구른다
    a, x = b.fine.pup.ball["각"], b.x
    hand.run(.4)
    assert b.fine.pup.ball["각"] > a + 40 and abs(b.x - x) > 1
    seen = []
    for _ in range(150):
        hand.run(.04)
        lo, hi = b._bounds()
        assert b.mode != "공" or lo - .01 <= b.x <= hi + .01
        seen.append(pose(hand))
    assert "공 풀림" in seen and b.mode != "공"
    hand.run(5)
    assert abs(b.x - b.home_x) < 3 or b.target is not None


def test_ball_hops_when_tapped_and_ten_spins_open_it(hand):
    b = hand.b
    spin(hand, 4)
    hand.run(.3)
    hand.tap()
    hand.run(.08)
    assert b.mode == "공" and b.fine.pup.v["뜀"].v > 1
    b._spins = []
    spin(hand, 10)
    assert b.mode == "" and pose(hand) == "공 풀림"


def test_stroked_ball_sleeps(hand):
    b = hand.b
    spin(hand, 4)
    for i in range(50):     # 머리에서 꼬리 쪽으로 쓴다
        q = i % 12 / 11
        cursor(hand, b.fine.sign() * (.5 - q) * b.w * .9, 0 if i % 12 else -60)
        hand.run(.04)
    assert b.fine.pup.ball["잠"] > 10
    hand.run(8)
    assert b.mode == "공" and b.fine.pup.face == "감음"
    hand.run(9)
    assert b.mode != "공"


def test_ball_can_be_picked_up(hand):
    spin(hand, 4)
    x, y = press(hand, "배")
    hand.b.drag(x, y - 60)
    hand.run(.2)
    assert hand.b.mode == "끌림" and hand.b.fine.pup.ball is None


def test_sulks_with_its_back_turned_then_peeks(hand):
    b, p = hand.b, hand.b.fine.pup
    hand.run(4)
    p.sulk = 4.0
    b.until = 0
    hand.run(.3)
    assert pose(hand) == "등돌림" and "얼굴" not in [r[0] for r in p.plan(1)] and p.plan(1)[-1][0] == "꼬리"
    x = b.x
    hand.run(3)
    assert pose(hand) == "등돌림" and b.x == x and 3 < p.sulk < 3.6      # 천천히 풀린다
    hand.run(3)
    assert "힐끔" in "".join(hand.lines[-90:]) and p.sulk < 3


def test_soothed_by_stroking(hand):
    b, p = hand.b, hand.b.fine.pup
    hand.run(4)
    p.sulk, b.until, b._watch_armed = 7.0, 0, True
    hand.run(.3)
    assert pose(hand) == "등돌림"
    seen = []
    for i in range(170):
        q = i % 12 / 11
        cursor(hand, b.fine.sign() * (.5 - q) * b.w * .9, 0 if i % 12 else -60)
        hand.run(.04)
        seen.append(pose(hand))
    order = [x for i, x in enumerate(seen) if i == 0 or seen[i - 1] != x]
    assert "달램" in order and order[order.index("달램") + 1] == "힐끔", order


def dp_clip(h, name):
    import cooldown_fine as cf
    return cf.clip_of(h.b.fine.f.pose(name))


def test_shakes_itself_after_wrong_way_strokes(hand):
    b = hand.b
    b._play_clip("간지럼", dp_clip(hand, "거꾸로"), 99, busy=True)
    b.mode, b._look, b._watch_armed = "봄", {"since": hand.t, "pick": "간지럼"}, True
    hand.at = bt.OX - 800, bt.OY - 900      # 커서가 떠났다
    seen = []
    for _ in range(34):
        hand.run(.04)
        seen.append(pose(hand))
    assert seen[1] == "부르르" and seen[-1] == "다듬기"
    assert seen.index("다듬기") in range(13, 19)


def test_model_without_the_new_cells_does_as_before(tkroot, packs, tmp_path, monkeypatch):  # noqa: F811
    home = shutil.copytree(os.path.join(packs, dp.CHAR), tmp_path / dp.CHAR)
    path = os.path.join(home, "세부", "모델.json")
    with open(path, encoding="utf-8") as f:
        got = json.load(f)
    got["몸"]["칸들"] = got["몸"]["칸들"][:21]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(got, f, ensure_ascii=False)
    h = bt.Hand(tkroot, str(tmp_path), dp.CHAR, monkeypatch.setattr)
    x, y = squeeze(h)
    h.b.drag(x, y - 40)
    assert h.b.mode == "끌림"
    let_go(h)
    h.run(9)
    h.b.fine.pup.sulk = 6.0
    spin(h, 6)
    assert h.b.mode == "" and h.b.motion == "빙글"
    h.run(3)
    assert pose(h) != "등돌림"


def test_wrong_words_in_a_pose_are_dropped():
    good = {"몸": "앉음", "다음": "나", "풀리면": "다", "삐짐빼기": 1.5}
    got = cp.clean_pose(good)
    assert got["다음"] == "나" and got["삐짐빼기"] == 1.5 and cp.clean_pose(got) == got
    for k, v in (("다음", 3), ("풀리면", ["가"]), ("삐짐빼기", "많이")):
        assert cp.clean_pose({**good, k: v}) is None


@pytest.mark.parametrize("out", (False, True))
def test_made_up_scene_while_still_swaying(hand, out):
    """「빙글」·「먹기」 그림이 없는 팩: 지금 그림을 돌려 만든 장면은 `clip` 이 없다. 눌림이 남아 있어도 안 멈춘다."""
    b, f = hand.b, hand.b.fine
    if out:
        squeeze(hand)
        pull(hand, b.x, b.y1 - 20, 0, -160, 1.2)
        assert b._carry is not None
    b._play_frames("빙글", [b.frames[0]] * 3, 1)
    f.pop_at = b.now()
    assert b.clip is None and not f.doll and f._bend(b.now()) != (0, 1, 1)
    assert f.image(1.0, 1.0) is None
    b._draw()


# ------------------------------------------------ 평소는 차분하게 (12-31 사용자: 너무 산만해)
def watch(h, sec):
    """`sec` 동안 (자세가 바뀐 수, 움직인 몫, 뛴 때 [(시작, 길이)])."""
    b, n, walk, runs, last = h.b, 0, 0, [], -9.0
    key, x = b.clip.key, b.x
    for _ in range(round(sec / .04)):
        h.run(.04)
        n, key = n + (b.clip.key != key), b.clip.key
        went, x = abs(b.x - x) > .01, b.x
        walk += went
        if went and b.motion == "뛰기":
            if h.t - last > 2:
                runs.append([h.t, 0.0])
            last = h.t
            runs[-1][1] = h.t - runs[-1][0]
    return n, walk * .04 / sec, runs


@pytest.mark.parametrize("seed", (1, 2, 3))
@pytest.mark.parametrize("mood", ("여유", "보통", "허둥"))
def test_calm_when_left_alone(hand, mood, seed):
    random.seed(seed)
    hand.b.set_mood(mood)
    hand.run(5)
    n, walk, runs = watch(hand, 300)
    assert n <= 25 and walk <= .08 and len(runs) <= (2 if mood == "허둥" else 0), (n, walk, runs)


def test_hurry_is_short_and_rare_but_shows_on_the_face(hand):
    b = hand.b
    b.set_mood("허둥")
    hand.run(3)
    assert b.motion == "서기" and b.fine.pup.face.startswith("못마땅")
    _, _, runs = watch(hand, 1300)
    assert len(runs) >= 3 and all(long <= 5 for _, long in runs)
    assert all(170 <= later[0] - was[0] <= 320 for was, later in zip(runs, runs[1:])), runs
    b.set_mood("여유")
    hand.run(40)
    assert not b.fine.pup.face.startswith("못마땅")


def test_resting_tail_is_slow_small_and_stops(hand):
    p = hand.b.fine.pup
    p.lull, tails = False, []
    for lull in (False, True):
        p.begin(p.still())
        got = []
        for _ in range(round(26 / .04)):
            p.lull = lull
            p.tick(None, 1, None, 0.0, None)
            got.append(p.v["끝"].v)
        got = got[100:]
        tails.append((max(got) - min(got), sum(abs(a - b) for a, b in zip(got, got[1:])), sum(abs(a - b) < .02 for a, b in zip(got, got[1:])) / len(got)))
    (wide, path, _), (small, short, still) = tails
    assert small < wide * .75 and short < path * .3 and still > .3, tails
