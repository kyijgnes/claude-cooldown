"""부품 인형(`cooldown_puppet` · `skins/fine.py`): 손길마다 값이 다르게 움직이고, 도중에 끼어들어도 안 끊긴다.

그림은 임시 캐릭터(`doll_pack.py`)이고 손은 `buddy_trace.Hand` 의 가짜 손이다.
"""
import copy
import json
import math
import os
import shutil
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import buddy_trace as bt  # noqa: E402
import doll_pack as dp  # noqa: E402
import tkinter as tk  # noqa: E402

import cooldown_fine as cf  # noqa: E402
import cooldown_pack as pack  # noqa: E402
import cooldown_puppet as cp  # noqa: E402
from skins.base import set_palette  # noqa: E402


@pytest.fixture(scope="module")
def packs(tmp_path_factory):
    root = str(tmp_path_factory.mktemp("doll"))
    dp.build(root)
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
    return bt.Hand(tkroot, packs, dp.CHAR, monkeypatch.setattr)


@pytest.fixture(scope="module")
def model(packs):
    m = cp.load_model(os.path.join(packs, dp.CHAR, "세부"))
    m.warm(0.25)
    return m


SPOT = {"머리": (0, -290), "볼": (0, -190), "배": (0, -90), "발": (30, -8), "꼬리": (-190, -80)}


def pose(h):
    return os.path.basename(h.b.clip.key) if h.b.fine.doll else "(그림)"


def press(h, spot):
    b, s = h.b, h.b.fine.scale()
    x, y = SPOT[spot]
    x, y = b.x + b.fine.sign() * x * s, b.y1 + b.y + y * s
    h.down = True
    b.catch(x, y)
    b.react(x, y)
    return x, y


def tap(h, spot):
    press(h, spot)
    h.run(.08)
    h.release()
    return pose(h)


def grab(h, spot, fn, sec):
    x, y = press(h, spot)
    for i in range(round(sec / .04)):
        dx, dy = fn((i + 1) * .04)
        h.b.drag(x + dx, y + dy)
        h.run(.04)


def lift(t):
    return -300 * min(1, t / .3)


# ------------------------------------------------------------------ 누르기
@pytest.mark.parametrize("way", [1, -1])
def test_each_place_moves_differently_both_ways(hand, way):
    """누른 자리마다 다른 자세. 왼쪽을 보고 있어도 꼬리는 꼬리다."""
    h = hand
    for spot in SPOT:
        h.b._annoy.reset()
        h.b.target = None       # 걸어가던 길이면 세운다
        h.b._face(way)
        h.b._play("서기", 3.0)
        h.run(.3)
        assert tap(h, spot) == spot, (spot, way)
        h.run(3)


def test_third_tap_on_same_place(hand):
    h, got = hand, []
    for _ in range(3):
        got.append(tap(h, "배"))
        h.run(.16)
    assert got == ["배", "배", "배 거듭"]


def test_tail_is_found_where_it_is_now(model):
    """꼬리를 세우면 세운 자리에서 잡히고, 내려간 자리는 더는 꼬리가 아니다."""
    p = cp.Puppet(model, 1)
    p.begin(cp.clean_pose({"몸": dp.SIT, "길이": 9, "줄": [[0, {"꼬리각": 110, "굽이": 0, "끝": 0}]]}))
    down = p.touch(-190, -80, 1, dp.PLACES, .25)
    for _ in range(60):
        p.tick()
    assert down == "꼬리" and p.touch(-115, -220, 1, dp.PLACES, .25) == "꼬리"
    assert p.touch(60, -90, 1, dp.PLACES, .25) == "배"


def test_interrupted_motion_goes_on_from_where_it_is(hand):
    """움찔하는 도중에 다른 곳을 눌러도 몸이 한 틱에 튀지 않는다."""
    h = hand
    tap(h, "배")
    h.run(.12)
    v = h.b.fine.pup.v
    before = {k: v[k].v for k in ("쏠림", "눌림", "꼬리각")}
    press(h, "꼬리")
    h.run(.04)
    after = {k: v[k].v for k in before}
    assert abs(before["쏠림"]) > .5
    assert abs(after["쏠림"] - before["쏠림"]) < 1.6 and abs(after["꼬리각"] - before["꼬리각"]) < 25


# ------------------------------------------------------------------ 끌기
def test_body_lags_and_tail_lags_more(hand):
    """옆으로 채면 아랫몸이 뒤에 남고, 멈추면 앞으로 넘어갔다가 멎는다. 꼬리가 몸보다 늦다."""
    h, seen = hand, []
    v = h.b.fine.pup.v
    x, y = press(h, "머리")
    for i in range(70):
        h.b.drag(x - 700 * min(.3, i * .04), y + lift(i * .04))
        h.run(.04)
        seen.append((v["흔들"].v, v["꼬리각"].v - 270))
    body, tail = zip(*seen)
    assert min(body) < -6 and max(body) > 6                # 양쪽으로 넘어갔다
    assert max(map(abs, body[-5:])) < max(map(abs, body)) * .6
    assert body.index(max(body)) != tail.index(max(tail))
    assert pose(h) == "들림"


def test_up_and_down_stretches_not_swings(hand):
    h, tall, swing = hand, [], []
    x, y = press(h, "머리")
    for i in range(50):
        h.b.drag(x, y + lift(i * .04) - 90 * math.sin(i * .5))
        h.run(.04)
        tall.append(h.b.fine.pup.v["늘임"].v)
        swing.append(abs(h.b.fine.pup.v["흔들"].v))
    assert max(tall) - min(tall) > .08 and max(swing) < 1


def test_shaken_hard_gets_dizzy_then_sulks(hand):
    h = hand
    grab(h, "머리", lambda t: (110 * math.sin(t * 19), lift(t)), 2.4)
    assert pose(h) == "들림 어질" and h.b.fine.pup.shaken > 2
    h.down = False
    h.b.put_down()
    assert h.b.fine.pup.sulk > 4
    h.run(.04)
    assert pose(h) == "서서 어질"


def test_held_by_tail_hangs_upside_down(hand):
    h = hand
    grab(h, "꼬리", lambda t: (0, lift(t)), 1.6)
    assert pose(h) == "꼬리 잡힘"
    head = cp.at(h.b.fine.pup.frame(h.b.fine.sign()), 0, -250)
    hip = cp.at(h.b.fine.pup.frame(h.b.fine.sign()), -10, -40)
    assert head[1] > hip[1] + 100       # 머리가 아래


def test_hand_stays_on_the_grip(hand):
    """옮겨 간 뒤에는 흔들려도 늘어나도 손이 잡는 점 위에 있다."""
    h, b = hand, hand.b
    x, y = press(h, "배")
    for i in range(40):
        hx, hy = x + 60 * math.sin(i * .4), y + lift(i * .04)
        b.drag(hx, hy)
        h.run(.04)
        if i > 15:
            s = b.fine.scale(b._k)
            gx, gy = cp.at(b.fine.pup.frame(b.fine.sign()), *b.fine.pup.grip)
            fx, fy = b._held_at
            assert math.hypot(fx + gx * s - hx, fy + gy * s - hy) < 1.5, i


def test_set_down_is_felt_and_sulks(hand):
    h = hand
    grab(h, "머리", lambda t: (-40 * t, 0), .6)
    h.down = False
    h.b.put_down()
    seen, low = [], 0
    for _ in range(90):
        h.run(.04)
        seen.append(pose(h))
        low = max(low, h.b.fine.pup.v["눌림"].v)
    assert "내려놓음" in seen and low > .1


def test_thrown_body_flies_and_lands(hand):
    h, low = hand, 0
    h.drag((lambda q: (-60 - 500 * q ** 4, -200 - 200 * q ** 3), .5))
    h.run(.2)
    assert pose(h) == "공중" and h.b.fine.pup.flying
    for _ in range(200):
        h.run(.04)
        low = max(low, h.b.fine.pup.flat.v, h.b.fine.pup.v["눌림"].v)
    assert not h.b.fine.pup.flying and low > .5


# ------------------------------------------------------------------ 커서
def test_eyes_follow_cursor_and_look_away_when_sulking(hand):
    h, b = hand, hand.b
    cx, cy = b.c.winfo_rootx() + b.x, b.c.winfo_rooty() + b.y1 - b.height / 2
    b._watch_armed = False
    h.at = cx + 70, cy
    for dx, want in ((70, "보통_2_0"), (-70, "보통_-2_0")):
        got = set()
        for _ in range(12):
            h.at = h.at[0] + max(-40, min(40, cx + dx - h.at[0])), cy       # 휙 스치면 놀라니 천천히
            h.run(.04)
            got.add(b.fine.pup.face)
        assert want in got
    b.fine.pup.sulk = 5
    h.run(.6)
    assert pose(h) == "삐짐" and b.fine.pup.face == "못마땅_2"      # 커서는 뒤(-)에 있다


def test_stroking_melts(hand):
    h, b, seen = hand, hand.b, []
    b._face(1)
    cx, cy = b.c.winfo_rootx() + b.x, b.c.winfo_rooty() + b.y1 - b.height / 2
    for i in range(160):
        q = i % 14
        h.at = (cx + 30 - 60 * q / 9, cy) if q < 10 else (cx - 30 + 60 * (q - 9) / 5, cy - 50)
        h.run(.04)
        if pose(h) not in seen[-1:]:
            seen.append(pose(h))
    assert "참음" in seen and seen.index("풀림") > seen.index("참음")


# ------------------------------------------------------------------ 바 안
def test_never_taller_than_the_bar(hand):
    """눌렸다 튕겨 펴지거나 폴짝 뛰어도 머리가 바 높이를 크게 넘지 않는다."""
    h, b = hand, hand.b
    for spot in ("머리", "발", "배"):
        tap(h, spot)
        for _ in range(25):
            h.run(.04)
            if b.fine.doll:
                c, m = b.fine.pup.cell(), b.fine.pup.frame(1)
                top = -cp.at(m, 0, c["머리"][1] - c["머리"][2])[1] * b.fine.scale()
                assert top <= b.height + 2


def test_stretched_tail_stays_out_of_the_gauge(hand):
    """왼쪽 끝에 서서 꼬리를 뻗어도 그림이 제 자리 왼쪽(막대)으로 안 나간다."""
    h, b = hand, hand.b
    b.x = b.x0 + 12
    b.fine.pup.v["굽이"].v, b.fine.pup.v["꼬리각"].v = 0, 180
    b.fine.plan = b.fine.pup.plan(1)
    b._face(1)
    _, dx, _ = b.fine.image(1.0, 1.0)
    assert dx > 0 and b.x + dx - b.fine.wide[0] >= b.x0 - 1


def test_still_body_is_not_redrawn_every_tick(hand):
    h = hand
    h.run(3)
    drawn = set()
    n = 50
    for _ in range(n):
        h.run(.04)
        drawn.add(id(h.b._img))
    assert len(drawn) <= n / 2


def test_walk_goes_by_distance(model):
    """걷는 칸은 나아간 만큼 넘어간다: 빨라도 느려도 발이 안 미끄러진다."""
    for went in (2.0, 6.0):
        p = cp.Puppet(model, 1)
        p.begin(cp.clean_pose({"몸": dp.WALK}))
        for _ in range(50):
            p.tick(None, 1, None, went)
        assert p.walked == pytest.approx(50 * went / cp.STEP_PX)


# ------------------------------------------------------------------ 자료
def test_waits_with_old_picture_until_ready(tkroot, packs, monkeypatch):
    h = bt.Hand(tkroot, packs, dp.CHAR, monkeypatch.setattr)
    h.b.fine.f.model.ready = False
    h.b._play("서기", 3.0)
    h.run(1)
    assert pose(h) == "(그림)"
    h.b.fine.f.model.ready = True
    h.run(1)
    assert pose(h) == "서기"


def test_broken_model_falls_back(tkroot, packs, tmp_path, monkeypatch):
    for i, spoil in enumerate((lambda m: m.pop("서기높이"), lambda m: m["몸"].update(파일="../몸.webp"), lambda m: m["몸"].update(칸=[0, 0]),
                               lambda m: m["얼굴"].update(기준=[0] * 6), lambda m: m["꼬리"].update(굽이="가"), lambda m: m["몸"].update(칸들=[1]))):
        got = copy.deepcopy(dp.model())
        spoil(got)
        home = tmp_path / str(i) / dp.CHAR
        shutil.copytree(os.path.join(packs, dp.CHAR), home)
        (home / "세부" / "모델.json").write_text(json.dumps(got, ensure_ascii=False), encoding="utf-8")
        assert cp.load_model(str(home / "세부")) is None
        assert cf.load(dp.CHAR, str(tmp_path / str(i))) is None
    h = bt.Hand(tkroot, str(tmp_path / "0"), dp.CHAR, monkeypatch.setattr)
    h.run(1)
    assert h.b.fine is None


def test_sheet_smaller_than_said_is_not_used(tkroot, packs, tmp_path, monkeypatch):
    home = tmp_path / dp.CHAR
    shutil.copytree(os.path.join(packs, dp.CHAR), home)
    dp.sheet(str(home / "세부" / "몸.webp"), [dp.body()], 300, 360, 1)
    h = bt.Hand(tkroot, str(tmp_path), dp.CHAR, monkeypatch.setattr)
    h.run(1)
    assert pose(h) == "(그림)"


@pytest.mark.parametrize("bad", [
    {}, {"몸": 3}, {"몸": "앉음", "길이": 0}, {"몸": "앉음", "모름": 1}, {"몸": "앉음", "툭": {"모름": 1}},
    {"몸": "앉음", "줄": [[0, {"쏠림": "가"}]]}, {"몸": "앉음", "줄": [[0, {"쏠림": [0, 1, 0, 0]}]]}, {"몸": "앉음", "줄": [["가", {}]]},
    {"몸": "앉음", "줄": [[0, {"모름": 1}]]}, {"몸": "앉음", "줄": [[0, {"뜀": float("inf")}]]}])
def test_wrong_pose_is_dropped(bad):
    assert cp.clean_pose(bad) is None


def test_cleaning_twice_is_the_same():
    once = cf.clean({"자세": dp.poses(), "반응": dp.acts(), "자리": dp.PLACES})
    again = cf.clean(json.loads(json.dumps(once, ensure_ascii=False)))
    assert json.dumps(once, ensure_ascii=False) == json.dumps(again, ensure_ascii=False)
    assert set(once["자세"]) == set(dp.poses())


def test_pack_file_carries_the_doll(packs, tmp_path):
    out = pack.export_pack(dp.CHAR, str(tmp_path / "a.zip"), packs)
    name = pack.import_pack(out, str(tmp_path / "새"))
    a, b = cf.load(dp.CHAR, packs), cf.load(name, str(tmp_path / "새"))
    assert b.model is not None and len(b.poses) == len(a.poses)
    assert {w: len(s) for w, s in b.shots.items()} == {w: len(s) for w, s in a.shots.items()}


def test_lines_do_not_carry_over_and_sulk_is_added(model):
    """줄에 안 적은 값은 쉬는 값으로 돌아가고, 「삐짐더함」은 시작할 때 쌓인다 (그림 세션의 만져보기와 같은 약속)."""
    p = cp.Puppet(model, 1)
    p.begin(cp.clean_pose({"몸": dp.SIT, "길이": 3, "삐짐더함": 2, "줄": [[0, {"얼굴": "놀람", "쏠림": 3}], [1, {"얼굴": "못마땅"}]]}))
    assert p.sulk == 2
    for _ in range(24):
        p.tick()
    assert p.v["쏠림"].v > 2
    for _ in range(45):
        p.tick()
    assert abs(p.v["쏠림"].v) < .4


def test_same_reaction_is_not_repeated(packs):
    acts = {"누름": [{"인형": ["머리", "볼"]}]}
    f = cf.Fine(cf.clean({"자세": dp.poses(), "반응": acts}), "", set(), cp.load_model(os.path.join(packs, dp.CHAR, "세부")))
    f.model.ready = True
    got = [f.pick("누름", {})[1] for _ in range(12)]
    assert all(a != b for a, b in zip(got, got[1:]))


def test_stays_where_it_stepped_aside(hand):
    h, b = hand, hand.b
    b._face(1)
    b.x = 380
    b.fine.pup.v["옆"].v = -46
    b._play("서기", 3.0, restart=True)
    assert b.x == pytest.approx(380 - 46 * b.fine.scale()) and b.fine.pup.v["옆"].v == 0


WILD = (10 ** 400, -10 ** 400, 1e308, 1e5, 0, -1, float("inf"), float("nan"), None, "가")


def places_of_numbers(got, way=()):
    """그 자료에서 수가 든 자리를 모두."""
    if isinstance(got, bool):
        return
    if isinstance(got, (int, float)):
        yield way
    for k, v in got.items() if isinstance(got, dict) else enumerate(got) if isinstance(got, list) else ():
        yield from places_of_numbers(v, (*way, k))


def spoiled(got, way, v):
    got = copy.deepcopy(got)
    at = got
    for k in way[:-1]:
        at = at[k]
    at[way[-1]] = v
    return got


def test_any_wild_number_in_the_model_is_refused_or_harmless():
    good, kept = dp.model(), 0
    for way in places_of_numbers(good):
        for v in WILD:
            got = pack._model(spoiled(good, way, v))        # 예외가 새면 여기서 걸린다
            if got is None:
                continue
            kept += 1
            m = cp.Model(got, "")
            for body in m.bodies:
                p = cp.Puppet(m, 1)
                p.begin({**cp.clean_pose({"몸": body}), "되풀이": True})
                p.tick()
                assert all(abs(x) < 1e6 for _, _, k in p.plan() for x in k), (way, v)
    assert kept


def test_any_wild_number_in_the_moves_is_dropped_or_harmless(model):
    good = {"기준 높이": 360, "몸 가운데": {"가.webp": .5}, "흔들림": {"기울기": 3, "늘어남": .05}, "자리": dp.PLACES, "반응": dp.acts(), "자세": {
        "가": {"몸": dp.SIT, "길이": 1, "칸 ms": 80, "삐짐더함": 1, "잡는 점": [0, -50], "툭": {"뜀": 10},
              "줄": [[0, {"눌림": 1, "시선": [1, 0], "툭": {"쏠림": 3}, **{k: [0, 1, .2, .1] for k in ("옆", "돌림", "뜀", "꼬리각", "굽이", "늘임")}}]]}}}
    for way in places_of_numbers(good):
        for v in WILD:
            got = cf.clean(spoiled(good, way, v))
            json.dumps(got, allow_nan=False)
            assert pack._detail(spoiled(good, way, v)) is not None
            for q in got.get("자세", {}).values():
                p = cp.Puppet(model, 1)
                p.begin(q)
                for _ in range(40):
                    p.tick()
                    assert all(abs(x) < 1e5 for _, _, k in p.plan() for x in k), (way, v)


@pytest.mark.parametrize("way", [("서기높이",), ("몸", "줄"), ("꼬리", "기준각"), ("꼬리", "굽이", 0), ("얼굴", "기준", 4), ("몸", "칸들", 0, "눌림")])
def test_huge_whole_number_in_a_pack(packs, tmp_path, way):
    """가져올 때는 PackError, 이미 깔린 팩이면 세부 없이 돈다."""
    text = json.dumps(spoiled(dp.model(), way, 10 ** 400), ensure_ascii=False)
    out = pack.export_pack(dp.CHAR, str(tmp_path / "a.zip"), packs)
    with zipfile.ZipFile(out) as a, zipfile.ZipFile(tmp_path / "b.zip", "w") as b:
        for n in a.namelist():
            b.writestr(n, text if n.endswith("모델.json") else a.read(n))
    with pytest.raises(pack.PackError):
        pack.import_pack(str(tmp_path / "b.zip"), str(tmp_path / "새"))
    home = tmp_path / "깔림" / dp.CHAR
    shutil.copytree(os.path.join(packs, dp.CHAR), home)
    (home / "세부" / "모델.json").write_text(text, encoding="utf-8")
    assert cp.load_model(str(home / "세부")) is None and cf.load(dp.CHAR, str(tmp_path / "깔림")) is None


def shaken(model, floor=None, n=60):
    p = cp.Puppet(model, 1)
    p.begin(cp.clean_pose({"몸": dp.HANG, "길이": 9, "줄": [[0, {"얼굴": "도는눈"}]]}))
    p.grab(0, 0)
    out = []
    for i in range(n):
        p.tick((90 * math.sin(i * .4), 0), 1, floor=floor)
        out.append((p.face, [e.v for e in p.ears], [f.v for f in p.paws[:4]], p.v["꼬리각"].v))
    return p, out


def test_ears_and_paws_trail_behind_and_dizzy_eyes_turn(model):
    p, out = shaken(model)
    assert [part for part, _, _ in p.plan()] == ["꼬리", "몸", "귀", "귀", "발", "발", "발", "발", "얼굴"]
    assert max(abs(e) for _, ears, _, _ in out for e in ears) > 8
    assert max(abs(f) for _, _, paws, _ in out for f in paws) > 15
    assert any(len({round(f) for f in paws}) == 4 for _, _, paws, _ in out)     # 넷이 저마다 다르게
    assert {f for f, *_ in out} == {"도는눈_0", "도는눈_1", "도는눈_2"}


def test_tail_never_goes_under_the_floor(model):
    """바닥이 가까우면 닿는 만큼만 휘고, 멀면 곧게 늘어진다. 좌우로는 그대로 넘어간다."""
    for floor in (60, 120, 2000):
        p, lows, sides = cp.Puppet(model, 1), [], []
        p.begin(cp.clean_pose({"몸": dp.HANG, "길이": 9, "줄": [[0, {"얼굴": "놀람"}]]}))
        p.grab(0, 0)
        for i in range(90):
            left = p.under          # 이 틱의 셈이 쓰는 값 (앞 틱의 엉덩이)
            p.tick((25 * math.sin(i * .3), 0), 1, floor=floor)
            v = p.v
            if i > 5:
                lows.append(p._tail_low(v["꼬리각"].v, v["굽이"].v, v["끝"].v, v["흔들"].v) - left)
                sides.append(v["꼬리각"].v - 270)
        assert max(lows) <= -14 + 6 + .01
        assert min(sides) < -8 and max(sides) > 8, floor


def test_model_without_ears_and_paws_still_plays(tkroot, packs, tmp_path, monkeypatch):
    home = tmp_path / dp.CHAR
    shutil.copytree(os.path.join(packs, dp.CHAR), home)
    old = dp.model()
    old.pop("귀"), old.pop("발"), old["꼬리"].pop("마디")
    for c in old["몸"]["칸들"]:
        c.pop("귀"), c.pop("발", None)
    (home / "세부" / "모델.json").write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
    for n in ("귀.webp", "발.webp"):
        os.remove(home / "세부" / n)
    h = bt.Hand(tkroot, str(tmp_path), dp.CHAR, monkeypatch.setattr)
    h.run(1)
    assert pose(h) == "서기"
    assert [part for part, _, _ in h.b.fine.pup.plan()] == ["꼬리", "몸", "얼굴"]
    assert shaken(h.b.fine.f.model, 30)[1]


def cursor(h, dx, dy=0.0):
    b = h.b
    h.at = b.c.winfo_rootx() + b.x + dx, b.c.winfo_rooty() + b.y1 + b.y - b.height / 2 + dy


def test_cursor_going_round_makes_dizzy(hand):
    h, got = hand, []
    for i in range(70):         # 한 바퀴 0.8초
        cursor(h, 60 * math.cos(i * math.tau / 20), 60 * math.sin(i * math.tau / 20))
        h.run(.04)
        got.append(pose(h))
    assert "맴돎" not in got[:28] and "맴돎" in got
    for i in range(60):         # 왔다 갔다만 하면 안 어지럽다
        cursor(h, 130 + 20 * math.sin(i * .5), -60)
        h.run(.04)
    assert pose(h) != "맴돎"


def test_cursor_rushing_past_startles_once(hand):
    h, got = hand, []
    for _ in range(2):
        for x in range(-600, 601, 100):
            cursor(h, x)
            h.run(.04)
            got.append(pose(h))
        h.run(1)
        got.append("|")
    first, second = "".join(g + "," for g in got).split("|")[:2]
    assert "지나감" in first and "지나감" not in second


def test_slow_cursor_does_not_startle(hand):
    h = hand
    for x in range(-200, 201, 20):
        cursor(h, x)
        h.run(.04)
        assert pose(h) != "지나감"


def test_two_taps_in_sleep_then_wakes(hand):
    h, got = hand, []
    h.b.set_mood("잠")
    for _ in range(80):
        h.run(.1)
        if h.b.motion == "잠":
            break
    for _ in range(3):
        h.tap()
        got.append((h.b.motion, pose(h)))
        h.run(.5)
    assert got[:2] == [("잠", "잠결")] * 2 and got[2][0] == "깸", got


def test_stumbles_when_poked_while_walking(hand):
    h = hand
    h.b._face(1)
    h.b.target = h.b.x + 200
    for _ in range(50):
        h.run(.04)
        if h.b.motion == "걷기":
            break
    h.run(.3)
    assert h.b.motion == "걷기"
    was = h.b.fine.pup.v["쏠림"].s
    h.b.fine.tap(h.t, 0, 1)
    assert h.b.fine.pup.v["쏠림"].s > was + 15 and h.b.fine.pup.v["말랑"].s < -.5


def test_wide_strokes_stay_on_the_body(hand):
    """크게 쓸어 꼬리를 스쳐도 몸을 쓰다듬는 자리로 남는다."""
    h, b, places, raw = hand, hand.b, [], []
    b._face(1)
    for i in range(120):
        q = i % 14
        cursor(h, 22 - 44 * q / 9 if q < 10 else -22 + 44 * (q - 9) / 5, 0 if q < 10 else -14)
        h.run(.04)
        if i > 40:
            places.append(b.fine.place)
            raw += b.fine.over[-1:]
    assert "꼬리" in [p for _, p in raw]        # 스치기는 했다
    assert "꼬리" not in places, places


def test_sits_with_hanging_tail_only_on_a_window(hand):
    f = hand.b.fine
    f.f.shots["앉기"] = f.f.shots["맴돎"]
    assert f.clip("앉기") is None
    hand.b._play("앉기", 3.0, busy=True)
    hand.run(1.5)
    assert hand.b.motion == "앉기" and pose(hand) != "맴돎"
    hand.b._carry = object()
    try:
        assert f.clip("앉기") is not None
    finally:
        hand.b._carry = None
