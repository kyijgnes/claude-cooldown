"""세부 반응(`cooldown_fine` · `skins/fine.py`): 손길마다 다른 그림이 나오고, 없는 팩은 전과 같다.

그림은 임시 캐릭터(`fine_pack.py`)이고 진짜 팩은 안 읽는다. 손은 `buddy_trace.Hand` 의 가짜 손이다.
"""
import math
import os
import sys

import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import buddy_trace as bt  # noqa: E402
import fine_pack as fp  # noqa: E402
import tkinter as tk  # noqa: E402

import cooldown_fine as cf  # noqa: E402
import cooldown_pack as pack  # noqa: E402
from skins import fine as sf  # noqa: E402
from skins.base import set_palette  # noqa: E402


@pytest.fixture(scope="module")
def packs(tmp_path_factory):
    root = str(tmp_path_factory.mktemp("fine"))
    fp.build(root)
    fp.build(root, "그냥족", detail=False)
    return root


@pytest.fixture(scope="module")
def tkroot():
    r = tk.Tk()
    r.withdraw()
    set_palette("dark")
    yield r
    r.destroy()


@pytest.fixture
def hand(tkroot, packs, monkeypatch):
    return bt.Hand(tkroot, packs, fp.CHAR, monkeypatch.setattr)


def now_pic(h):
    return os.path.splitext(os.path.basename(h.b.clip.key))[0]


SPOT = {"꼬리": (-.42, .35), "머리": (.05, .9), "얼굴": (.12, .62), "배": (0, .35), "발": (.05, .05)}


def tap(h, place, wait=1.3):
    h.tap(*SPOT[place])
    h.run(.04)
    got = now_pic(h)
    h.run(wait)
    return got


# ------------------------------------------------------------------ 자리
@pytest.mark.parametrize("dir_", [1, -1])
def test_each_place_answers_differently_both_ways(hand, dir_):
    """머리·얼굴·배·발·꼬리를 누르면 저마다 다른 그림. 왼쪽을 보고 있어도 꼬리는 꼬리다."""
    h = hand
    for place in SPOT:
        h.b._annoy.reset()
        h.b._face(dir_)
        fx, up = SPOT[place]
        h.tap(fx * dir_, up)
        h.run(.04)
        assert now_pic(h) == "누름_" + place, (place, dir_)
        h.b._annoy.reset()
        h.run(4)


def test_nearest_place_when_between():
    f = cf.Fine(cf.clean({"자리": {"기본": [["왼", [0, 0, .2, 1]], ["오른", [.8, 0, 1, 1]]]}, "반응": {}}), "", set())
    assert f.place(.3, .5) == "왼" and f.place(.7, .5) == "오른"


# ------------------------------------------------------------------ 거듭 누르기
def test_third_tap_on_same_place(hand):
    h = hand
    got = []
    for _ in range(3):
        h.tap(*SPOT["꼬리"])
        h.run(.2)
        got.append(now_pic(h))
    assert got == ["누름_꼬리", "누름_꼬리", "누름_꼬리_3"]
    h.run(.6)
    assert now_pic(h) == "누름_꼬리_끝"        # 「다음」으로 이어진다


def test_other_place_starts_over(hand):
    h = hand
    for place in ("꼬리", "꼬리", "배", "꼬리"):
        h.tap(*SPOT[place])
        h.run(.2)
    assert now_pic(h) == "누름_꼬리"


def test_again_skips_the_windup(hand):
    h = hand
    h.tap(*SPOT["배"])
    h.run(.04)
    assert h.b.fi <= 1
    h.run(.1)
    h.tap(*SPOT["배"])
    assert h.b.fi == 2


def test_give_up_still_comes(hand):
    h = hand
    for _ in range(45):
        h.tap(*SPOT["배"], held=.04)
        h.run(.08)
        if h.b.mode == "포기":
            return
    raise AssertionError("포기가 안 나왔다")


# ------------------------------------------------------------------ 끌기
def swing(h, amp, hz, sec, up=-200):
    h.press(*SPOT["배"])
    x, y = h.spot(*SPOT["배"])
    n = round(sec / bt.DT)
    seen = []
    for i in range(1, n + 1):
        h.b.drag(x + amp * math.sin(i * bt.DT * hz * math.tau), y + up * min(1, i / 6))
        h.run(bt.DT)
        seen.append((h.b.fine.sway.body, h.b.fine.sway.tail, h.b.fi, h.b.motion, now_pic(h)))
    return seen


def test_body_lags_and_tail_lags_more(hand):
    seen = swing(hand, 60, 1.0, 3)[25:]
    body, tail = [s[0] for s in seen], [s[1] for s in seen]
    hand_x = [math.sin((26 + i) * bt.DT * math.tau) for i in range(len(seen))]

    def lag(a):     # 손과 가장 잘 맞는 늦음 (틱)
        return max(range(0, 25), key=lambda k: sum(p * q for p, q in zip(hand_x, a[k:])))
    assert max(body) > .25 and min(body) < -.25
    assert lag(body) != 0 and lag(tail) != lag(body)
    assert len({s[2] for s in seen}) >= 8        # 격자의 여러 장이 쓰인다


def test_slow_and_fast_differ(hand):
    slow = max(abs(s[0]) for s in swing(hand, 40, .3, 3)[10:])
    hand.down = False
    hand.b.put_down()
    hand.run(8)
    fast = max(abs(s[0]) for s in swing(hand, 60, 1.6, 2)[10:])
    assert slow < .35 < fast


def test_never_flips_while_dragged(hand):
    d = hand.b.dir
    swing(hand, 120, 2, 1)
    assert hand.b.dir == d


def test_vertical_pull_stretches(hand):
    h = hand
    h.press()
    x, y = h.spot()
    long = []
    for i in range(1, 30):
        h.b.drag(x, y - 30 * i)
        h.run(bt.DT)
        long.append(h.b.fine.sway.long)
    for _ in range(20):
        h.run(bt.DT)
        long.append(h.b.fine.sway.long)
    assert max(long) > .2 and min(long) < -.05      # 끌어 올리면 늘어나고, 멈추면 되튄다


def test_sudden_stop_and_turn(hand):
    h = hand
    h.press()
    x, y = h.spot()
    for i in range(1, 16):
        h.b.drag(x - 50 * i, y - 200)
        h.run(bt.DT)
    h.run(.12)
    assert now_pic(h) == "급멈춤"
    h.run(1.2)
    assert now_pic(h) == "끌림_흔들"                 # 끝나면 매달린 그림으로
    for i in range(1, 6):
        h.b.drag(x - 750 + 40 * i, y - 200); h.run(bt.DT)
    for i in range(1, 4):
        h.b.drag(x - 550 - 40 * i, y - 200); h.run(bt.DT)
    assert now_pic(h) == "홱"


def test_grab_by_tail_and_bored(hand):
    h = hand
    h.press(*SPOT["꼬리"])
    x, y = h.spot(*SPOT["꼬리"])
    h.b.drag(x, y - 100)
    h.run(.04)
    assert now_pic(h) == "잡음"
    h.run(1)
    assert now_pic(h) == "끌림_꼬리"
    # 손은 그림의 잡는 점(꼬리)에 있다
    bw, bh, _ = h.b.fine.board(h.b._k)
    ox, oy = h.b._grab_off
    assert abs(ox - .3 * bw) < 1 and abs(oy - .2 * bh) < 1
    h.down = False
    h.b.put_down()
    h.run(8)
    swing(h, 0, 1, 1)
    h.run(3.5)
    assert now_pic(h) == "끌림_심심"


def test_hand_moves_to_the_grip_without_a_jump(hand):
    h = hand
    h.press(*SPOT["배"])
    x, y = h.spot(*SPOT["배"])
    at = []
    for i in range(40):
        h.b.drag(x, y - 100)
        h.run(bt.DT)
        at.append(h.b._carry.at)
    steps = [math.dist(a, b) for a, b in zip(at[2:], at[3:])]
    assert max(steps) < 18 and math.dist(at[2], at[-1]) > 15


def test_shake_stages_still_win(hand):
    assert {"어질", "헤롱"} <= {s[3] for s in swing(hand, 130, 6, 2.2)}


# ------------------------------------------------------------------ 놓기 · 던지기 · 앉기
def test_put_down_on_bar_then_home(hand):
    h = hand
    h.drag((lambda p: (60 * p, 0), .5))
    h.run(.04)
    assert now_pic(h) == "놓임" and h.b.mode == ""
    h.run(.6)
    assert h.b.mode == "복귀"
    got = set()
    for _ in range(60):
        h.run(.04)
        got.add(now_pic(h))
        if now_pic(h) == "돌아옴":
            assert abs(h.b.x - h.b.home_x) < .01
    assert "돌아옴" in got


def test_throw_up_down_and_bounce(hand):
    h = hand
    h.drag((lambda p: (-60 - 700 * p ** 4, -200 - 200 * p ** 3), .5))
    got = set()
    for _ in range(140):
        h.run(.04)
        got.add(now_pic(h))
    assert {"날아감_위", "날아감_아래", "바닥튕김", "벽튕김"} <= got


def test_sitting_takes_two_pokes(hand):
    h = hand
    h.titles = bt.TITLE
    h.drag((lambda p: (-10 * p, -200 * p), 1.6))
    h.run(1)
    assert h.b.mode == "앉음"
    for _ in range(2):
        h.b._pad_down(*h.b._carry.at)
        h.b._pad_up(0, 0)
        h.run(.04)
        assert h.b.mode == "앉음" and now_pic(h) == "앉아서누름"
        h.run(1)
        assert now_pic(h) == "앉기"
    h.b._pad_down(*h.b._carry.at)
    h.b._pad_up(0, 0)
    assert h.b.mode == "던짐"


# ------------------------------------------------------------------ 커서 · 휠 · 꾹 · 자는 중
def near(h, dx, dy=0.0):
    b = h.b
    h.at = b.c.winfo_rootx() + b.x + dx, b.c.winfo_rooty() + b.y1 - b.height / 2 + dy


def pet(h, way, n):
    """`way`(+1 앞으로) 로 n 번 쓸어 넘긴다. 손은 몸 밖(위)으로 돌아온다."""
    for _ in range(n):
        for i in range(9):
            near(h, way * h.b.dir * (-.5 + i / 8) * h.b.w)
            h.run(.04)
        near(h, 0, -60)
        h.run(.08)


@pytest.mark.parametrize("dir_", [1, -1])
def test_petting_with_and_against_the_grain(hand, dir_):
    h = hand
    h.b._face(dir_)
    pet(h, -1, 1)
    assert h.b.mode != "봄" or h.b.motion != "간지럼"       # 한 번 지나간 것은 쓰다듬기가 아니다
    pet(h, -1, 2)
    assert now_pic(h) == "쓰담_결"
    pet(h, -1, 5)
    assert now_pic(h) == "쓰담_결_풀림" and h.b.fine.heart.v > 0
    pet(h, 1, 3)
    assert now_pic(h) == "쓰담_거꾸로"
    h.at = (0, 0)
    h.run(.08)
    assert now_pic(h) == "떠남"


def test_eyes_follow_cursor(hand):
    h = hand
    h.b._face(1)
    cells = []
    near(h, 60, -30)
    h.run(3)
    assert h.b.motion == "쳐다보기"
    for dx, dy in ((60, -40), (60, 40), (10, 0)):
        near(h, dx, dy)
        h.run(.8)
        cells.append(divmod(h.b.fi, 3))
    assert cells[0] == (4, 0) and cells[1] == (4, 2) and cells[2][1] == 1


def test_wheel_hold_heart_wake(hand):
    h, b = hand, hand.b
    b.wheel(*h.spot(), 120)
    assert now_pic(h) == "빙글_위"
    h.run(3)
    b.wheel(*h.spot(), -120)
    assert now_pic(h) == "빙글_아래"
    h.run(3)
    h.press(*SPOT["배"]); h.run(.34); b.hold(*h.spot(*SPOT["배"])); h.run(1)
    assert now_pic(h) == "눌림_배"
    h.release()
    assert now_pic(h) == "눌림뗌"
    h.run(3)
    b.middle(*h.spot(*SPOT["배"]))
    assert now_pic(h) == "하트_배"
    h.run(4)
    b.set_mood("잠")
    h.run(2)
    assert now_pic(h) == "잠"
    assert tap(h, "배", 3) == "깸_1"
    assert tap(h, "배", 3) == "깸_2"


def test_heart_fades_and_is_bounded():
    m = cf.Heart()
    for _ in range(50):
        m.add(1, 10.0)
    assert m.v == cf.HEART_MAX
    assert abs(m.at(10 + cf.HEART_HALF) - cf.HEART_MAX / 2) < 1e-6


# ------------------------------------------------------------------ 모습
def test_one_scale_for_every_picture(hand):
    """낮은 자세도 같은 배율: 몸이 커지지 않는다."""
    b = hand.b
    tall = b._raw_for(b._rest(), False)[0][0][0]
    low = b._raw_for(cf.clip_of(os.path.join(b.root, fp.CHAR, "세부", "잠.webp")), False)[0][0][0]
    assert low.height < tall.height * .7


def test_off_center_picture_stands_on_its_middle(tmp_path):
    """한쪽에 꼬리가 길어도 몸 가운데가 그림의 가운데에 온다."""
    im = Image.new("RGBA", (200, 184), (0, 0, 0, 0))
    im.paste((255, 0, 0, 255), (140, 40, 180, 184))       # 몸
    im.paste((0, 0, 255, 255), (0, 150, 140, 184))        # 꼬리
    p = str(tmp_path / "a.webp")
    im2 = im.copy()
    im2.putpixel((150, 60), (0, 255, 0, 255))
    im.save(p, save_all=True, append_images=[im2], lossless=True)
    shape = {}
    got, _ = cf.load_board(cf.clip_of(p), 184, 46, None, shape, .8)
    red = [x for x in range(got[0][0].width) if got[0][0].getpixel((x, 20))[3] > 128]
    assert abs((red[0] + red[-1] + 1) / 2 - got[0][0].width / 2) <= 1 and shape[p] == (200, 184, .8)


def test_bent_picture_keeps_feet(hand):
    """기울이고 눌러도 발 자리는 그대로다."""
    im = fp.ferret().crop((60, 20, 220, 200)).resize((40, 45))
    pic, m = sf.bend(im, 0, 1.05, .9, (20, 45), 1.0)
    box = pic.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
    assert abs(box[3] - (pic.height - m)) <= 1
    turned, m = sf.bend(im, 10, 1, 1, (20, 45), 1.0)
    head = turned.getchannel("A").crop((0, 0, turned.width, turned.height // 3)).getbbox()
    assert (head[0] + head[2]) / 2 > turned.width / 2       # 시계 방향: 머리가 오른쪽으로


def test_never_taller_than_bar_inside(hand):
    h = hand
    for place in SPOT:
        h.tap(*SPOT[place])
        for _ in range(8):
            h.run(.04)
            got = h.b.fine.image(1.0, 1.0)
            if got and got[0]:
                assert got[0].height() - got[2] <= h.b.height + 8


def test_swaps_are_softened(hand):
    h = hand
    h.tap(*SPOT["배"])
    assert h.b.fine.image(1.0, 1.0) is not None


def test_carry_window_holds_the_swing(hand):
    h = hand
    swing(h, 130, 1.5, 1)
    c = h.b._carry
    got = h.b.fine.image(h.b._want_k(), h.b._k)
    if got:
        img, dx, dy = got
        im = h.b._raw_for(h.b.clip, h.b._flip(), h.b._want_k())[0][h.b.fi][0]
        assert c.ay + dy - img.height() + 2 * dy >= -dy and im.width + 40 <= c.w


# ------------------------------------------------------------------ 설정
def test_unknown_or_broken_rows_are_dropped():
    got = cf.clean({"기준 높이": "큼", "자리": {"기본": [["꼬리", [0, 0, 1]], ["배", [0, 0, 1, 1]]], "x": 3},
                    "반응": {"누름": [{"그림": "a.webp", "모르는 조건": 1}, {"그림": "../a.webp"}, {"그림": "b.webp", "번": "둘"},
                                    {"그림": "c.webp", "번": [2, 3], "격자": [["없는 축", 3]]}, {"그림": "d.webp", "번": 2}],
                             "없는 때": [{"그림": "a.webp"}], "하트": 7}})
    assert got == {"몸 가운데": {}, "자리": {"기본": [["배", [0, 0, 1, 1]]]}, "반응": {"누름": [{"그림": "d.webp", "번": 2.0}]}}
    for bad in (None, [], 3, {"반응": []}, {"자리": [], "반응": {"누름": {}}}, {"흔들림": {"기울기": float("nan")}}):
        assert cf.clean(bad)["반응"] == {}


def test_night_hours_wrap():
    assert cf._match([22, 6], 23.5) and cf._match([22, 6], 2) and not cf._match([22, 6], 12)


def test_pack_file_round_trip(packs, tmp_path):
    out = str(tmp_path / "a.zip")
    pack.export_pack(fp.CHAR, out, packs)
    root = str(tmp_path / "new")
    assert pack.import_pack(out, root) == fp.CHAR
    a, b = cf.load(fp.CHAR, packs), cf.load(fp.CHAR, root)
    assert b is not None and sorted(map(os.path.basename, a.keys())) == sorted(map(os.path.basename, b.keys()))


# ------------------------------------------------------------------ 없는 팩은 그대로
def test_plain_pack_has_no_detail(tkroot, packs, monkeypatch):
    h = bt.Hand(tkroot, packs, "그냥족", monkeypatch.setattr)
    assert h.b.fine is None and h.b._reels is None
