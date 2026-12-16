"""평소 움직임(12-16 사용자: 상호작용 없을 때는 간소하게 / 서기·딴짓은 예전처럼 다양하게,
한 그림은 두 바퀴쯤 돌고 멈춰 쉼) 시험.

가짜 시계로 10분을 돌려 그림이 바뀐 횟수와 집에서 벗어난 시간의 몫을 잰다(여유·보통).
바꾸기 전(0.65) 벗어난 몫(같은 시험 팩): 여유 38%, 보통 52%. 시험 팩은 한 그림이 2.4초(두 바퀴) + 쉼이다.
그림은 임시 폴더에 코드로 그린다(사용자 팩은 안 읽는다). tk 창은 띄우지 않는다(withdraw).
"""
import os
import random

import pytest

from test_motions import (CHAR, FADE, FADE_MS, TICK_MS, _meta, _png, carry, make_buddy, no_perch, pack,  # noqa: F401
                          pressed, run, spot, tkroot)
from PIL import Image  # noqa: E402
from skins.buddy import HOLD_MAX, HOLD_MIN, STILL_SEC, laps_of  # noqa: E402

MINUTES = 10
# 10분에 (그림 바뀜 적어도 · 많아야, 집에서 벗어난 몫, 거닐러 나간 횟수) 이 안에
LIMIT = {"여유": (125, 180, 0.08, 6), "보통": (125, 180, 0.15, 11)}


@pytest.fixture
def busy_pack(tmp_path):
    """치이카와 팩처럼 그림이 많은 캐릭터: 서기 여덟·딴짓 열여섯(움직이는 그림), 「다음」까지 이어 둠."""
    root = str(tmp_path)
    many = {"서기": 8, "딴짓": 16, "인사": 3, "걷기": 4, "점프": 2, "밀기": 1, "잠": 1, "놀람": 1,
            "쳐다보기": 1, "축하": 1}
    for k, (m, n) in enumerate(many.items()):
        for i in range(n):
            _png(os.path.join(root, CHAR, m, f"{i:02}.png"), (20 * k, 10 * i, 200, 255), frames=6)
    _meta(root, "서기", {"다음": {f"{i:02}.png": ["서기/01.png", "서기/02.png", "딴짓/03.png"]
                                for i in range(8)}})
    return root


def ten_minutes(b, clock):
    """(집에서 벗어난 시간의 몫, 튼 [(동작, 후보 key, 초)])."""
    b.pointer = lambda: (9999, 9999)
    seq, away = [], 0
    ticks = int(MINUTES * 60000 / TICK_MS)
    for _ in range(ticks):
        clock.t += TICK_MS / 1000
        b.step()
        away += abs(b.x - b.home_x) > 2
        if not seq or seq[-1][:2] != [b.motion, b.clip.key]:
            seq.append([b.motion, b.clip.key, 0.0])
        seq[-1][2] += TICK_MS / 1000
    return away / ticks, seq


def outings(seq):
    """거닐러 나간 횟수 (밀기는 나간 김에 하는 것이라 안 센다. 갔다 오면 걷기가 두 번)."""
    return sum(s[0] == "걷기" for s in seq) / 2


@pytest.mark.parametrize("mood", ["여유", "보통"])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_ten_minutes_varied_at_home(tkroot, busy_pack, mood, seed):
    random.seed(seed)
    b, clock = make_buddy(tkroot, busy_pack)
    b.set_mood(mood)
    b.until = 0
    away, seq = ten_minutes(b, clock)
    print(mood, seed, len(seq) - 1, round(away, 3), outings(seq))
    least, most, far, walks = LIMIT[mood]
    assert least <= len(seq) - 1 <= most
    assert away <= far and outings(seq) <= walks
    home = [s for s in seq[1:-1] if s[0] in ("서기", "딴짓")]
    every = {c.key for m in ("서기", "딴짓") for c in pack.candidates(CHAR, m, busy_pack)}
    times = {k: sum(s[1] == k for s in home) for k in every}
    assert {s[1] for s in home} == every and len(every) == 24      # 후보가 모두 나온다
    mean = len(home) / len(every)
    first = pack.rest_clip(CHAR, busy_pack).key                    # 거닐고 돌아오면 늘 이 그림이라 더 나온다
    often = [v for k, v in times.items() if k != first]
    assert min(times.values()) >= mean * 0.5 and max(often) <= mean * 1.7   # 골고루
    for x, y in zip(seq, seq[1:]):
        assert x[1] != y[1]                                        # 같은 그림이 이어 나오지 않는다
        if x[0] in ("인사", "점프"):
            assert y[0] in ("서기", "딴짓")                         # 볼거리끼리 잇지 않는다
    for i, s in enumerate(home):                                   # 얼마 안 지나 또 나오지 않는다
        assert s[1] not in [t[1] for t in home[max(0, i - 5):i]] or s[1] == pack.rest_clip(CHAR, busy_pack).key


def _watch_pictures(b, clock, sec):
    """평소 그림마다 {이름, 튼 시간, 끝에 멈춰 있던 시간, 되감은 횟수, 앞 겹침 장면 수} (처음·끝 그림은 뺀다)."""
    got, last = [], None
    for _ in range(int(sec * 1000 / TICK_MS)):
        clock.t += TICK_MS / 1000
        b.step()
        dt = TICK_MS / 1000
        if not got or got[-1]["key"] != b.clip.key:
            got.append({"key": b.clip.key, "name": os.path.basename(b.clip.files[0]), "sec": 0.0, "still": 0.0,
                        "back": 0, "fade": b._fade_n, "cyc": b._cycle(), "fi": b.fi})
            last = b.fi
        g = got[-1]
        g["sec"] += dt
        g["back"] += b.fi < last
        g["still"] = g["still"] + dt if b.fi == last else 0.0
        g["fi"] = b.fi - b._fade_n
        last = b.fi
    return got[1:-1]


def _idle_only(tkroot, root):
    b, clock = make_buddy(tkroot, root)
    b.until = 0
    b._mood = "여유"
    b.pointer = lambda: (9999, 9999)
    b._next_at = clock.t + 9999
    return b, clock


def test_each_picture_plays_whole_laps_then_rests(tkroot, tmp_path):
    """두 바퀴, 2.5초 이상이면 한 바퀴, 1초보다 짧으면 세 바퀴. 다 돌면 그 그림 그대로 1~2초 멈춘다."""
    root = str(tmp_path)
    laps = {"a.png": 3, "b.png": 8, "c.png": 15, "d.png": 22, "e.png": 45}      # 0.6 · 1.6 · 3 · 4.4 · 9초
    for n, f in laps.items():
        _png(os.path.join(root, CHAR, "서기" if n < "c" else "딴짓", n), (90, 120, 200, 255), size=(20, 60), frames=f)
    random.seed(1)
    b, clock = _idle_only(tkroot, root)
    got = _watch_pictures(b, clock, 300)
    assert {g["name"] for g in got} == set(laps)
    want = {"a.png": 3, "b.png": 2, "c.png": 1, "d.png": 1, "e.png": 1}
    holds = []
    for g in got:
        n = want[g["name"]]
        extra = g["sec"] - g["fade"] * FADE_MS / 1000 - n * g["cyc"]
        assert HOLD_MIN - 0.05 <= extra <= HOLD_MAX + 0.05
        assert extra - 0.1 <= g["still"] <= extra + 0.35            # 멈춘 동안 장면이 안 바뀐다 (한 장면은 0.2초)
        assert g["back"] <= n <= 3 and g["fi"] in (0, laps[g["name"]] - 1)
        holds.append(extra)
    assert max(holds) - min(holds) > 0.4                            # 쉬는 길이는 그때그때 다르다
    assert [laps_of(c) for c in (0.3, 0.99, 1.0, 2.49, 2.5, 9)] == [3, 3, 2, 2, 1, 1]


def test_moods_differ_a_little(tkroot, busy_pack):
    """보통은 여유보다 조금 더 자주 거닌다."""
    walks = {}
    for mood in ("여유", "보통"):
        random.seed(11)
        walks[mood] = 0
        for _ in range(3):
            b, clock = make_buddy(tkroot, busy_pack)
            b.set_mood(mood)
            walks[mood] += outings(ten_minutes(b, clock)[1])
    assert walks["보통"] > walks["여유"]


def test_walk_goes_out_once_and_comes_home(tkroot, busy_pack):
    random.seed(4)
    b, clock = make_buddy(tkroot, busy_pack)
    b.pointer = lambda: (9999, 9999)
    lo, hi = b._bounds()
    b._mood = "보통"
    while b.target is None or b._push_next or abs(b.target - b.home_x) < 20:
        b.target = None
        b._show_off(lo, hi)
    b.until, b.busy = 0, False
    seq = []
    for _ in range(int(40000 / TICK_MS)):
        clock.t += TICK_MS / 1000
        b.step()
        if not seq or seq[-1] != (b.motion, b.clip.key):
            seq.append((b.motion, b.clip.key))
    assert [m for m, _ in seq][:3] == ["걷기", "서기", "걷기"]
    assert {m for m, _ in seq[3:]} == {"서기", "딴짓"}
    assert seq[0] == seq[2]                                  # 갈 때와 올 때 같은 걷기 그림
    assert b.x == pytest.approx(b.home_x)


def test_first_stand_after_interaction(tkroot, busy_pack):
    """볼거리 차례가 됐어도 상호작용이 끝나면 첫 서기로 쉬고, 한동안 집에서 서기·딴짓만 돈다."""
    b, clock = make_buddy(tkroot, busy_pack)
    b.pointer = lambda: (9999, 9999)
    b._next_at = clock.t
    b.react(*spot(b))
    b.tap_up()
    assert b.motion == "놀람"
    seq = []
    run(b, clock, 50.0, lambda: seq[-1:] == [(b.motion, b.clip.key)] or seq.append((b.motion, b.clip.key)))
    assert seq[0][0] == "놀람" and seq[1] == ("서기", pack.rest_clip(CHAR, busy_pack).key)
    assert len(seq) > 5 and {m for m, _ in seq[1:]} == {"서기", "딴짓"} and len(set(seq[1:6])) == 5
    assert b.x == pytest.approx(b.home_x)


def test_first_stand_after_flying_home(tkroot, busy_pack, pressed):
    """바 밖에 놓아 뛰어 돌아온 뒤에도 마찬가지."""
    b, clock = make_buddy(tkroot, busy_pack)
    b.pointer = lambda: (9999, 9999)
    x, y = spot(b)
    assert b.catch(x, y)
    b.drag(x + 600, y - 300)
    run(b, clock, 0.5)
    b._next_at = clock.t
    b.put_down()
    assert b.mode == "날기"
    run(b, clock, carry.RUN_MAX + 0.2)
    assert b.mode == ""
    seq = []
    run(b, clock, 50.0, lambda: seq[-1:] == [(b.motion, b.clip.key)] or seq.append((b.motion, b.clip.key)))
    assert seq[0] == ("서기", pack.rest_clip(CHAR, busy_pack).key)
    assert len(seq) > 5 and {m for m, _ in seq} == {"서기", "딴짓"}


def test_error_stands_with_one_picture(tkroot, busy_pack):
    b, clock = make_buddy(tkroot, busy_pack)
    b.set_mood("오류")
    run(b, clock, 0.1)
    got = set()
    run(b, clock, 60.0, lambda: got.add((b.motion, b.clip.key)))
    assert got == {("서기", pack.rest_clip(CHAR, busy_pack).key)}


def test_old_rest_choice_is_ignored(tkroot, busy_pack, tmp_path):
    """없앤 「대표 서기」 값이 캐릭터 설정에 남아 있어도 아무 일 없다."""
    first = pack.rest_clip(CHAR, busy_pack).key
    pack._write_json(os.path.join(busy_pack, CHAR, "설정.json"), {"보는 쪽": "왼쪽", "대표 서기": ["03.png"]})
    assert pack.rest_clip(CHAR, busy_pack).key == first and not pack.faces_right(CHAR, busy_pack)
    random.seed(1)
    b, clock = make_buddy(tkroot, busy_pack)
    seq = ten_minutes(b, clock)[1]
    assert len({s[1] for s in seq if s[0] in ("서기", "딴짓")}) == 24


def test_only_stand_picture_still_works(tkroot, tmp_path):
    """서기 한 장뿐인 캐릭터도 멀쩡히 돈다 (거닐기는 빌린 그림으로)."""
    root = str(tmp_path)
    _png(os.path.join(root, CHAR, "서기", "1.png"), (90, 120, 200, 255))
    random.seed(2)
    b, clock = make_buddy(tkroot, root)
    _, seq = ten_minutes(b, clock)
    assert {s[0] for s in seq} <= {"서기", "걷기", "밀기"}


@pytest.mark.parametrize("effect", ["숨쉬기", "좌우", "통통", "떨기", "흔들", "쭈그러짐", "헤롱", "빙글", "없음"])
def test_baked_still_moves_few_laps_then_rests(tkroot, tmp_path, effect):
    """효과를 구운 고정 그림도 세 바퀴 안에서 움직이고 효과가 잦아든 자세로 멈춘다."""
    root = str(tmp_path)
    for n in ("1.png", "2.png"):
        _png(os.path.join(root, CHAR, "서기", n), (90, 120, 200, 255))
    _meta(root, "서기", {"그림": {n: {"효과": effect, "세기": 2} for n in ("1.png", "2.png")}})
    random.seed(1)
    b, clock = _idle_only(tkroot, root)
    for g in _watch_pictures(b, clock, 60):
        assert g["back"] <= 3 and g["still"] >= HOLD_MIN - 0.1
        moved = laps_of(g["cyc"]) * g["cyc"] if g["cyc"] else STILL_SEC
        extra = g["sec"] - g["fade"] * FADE_MS / 1000 - moved
        assert HOLD_MIN - 0.05 <= extra <= HOLD_MAX + 0.25
    raw = b._raw_for(b.clip, b._flip())[0]
    rest = raw[b._rest_at(b.clip)][0]
    plain = pack.load_clip(pack.Clip("x", b.clip.files, "없음", 2), b.height, b.max_w)[0][0][0]
    if effect not in ("헤롱", "빙글"):                               # 선 자세와 거의 같다 (기울거나 눌리지 않음)
        box = rest.getchannel("A").point(lambda v: 255 if v >= 128 else 0).getbbox()
        ratio = (box[2] - box[0]) / (box[3] - box[1]) / (plain.width / plain.height)
        assert 0.9 <= ratio <= 1.12


def _anim(*tones):
    return [(Image.new("RGBA", (20, 40), (v, v, v, 255)), ms) for v, ms in tones]


@pytest.mark.parametrize("tones, at", [
    ([(0, 50), (90, 50), (160, 50), (162, 50)], 3),                  # 끝이 잦아들었고 처음과는 많이 다르다: 되감지 않는다
    ([(50, 50), (52, 50), (120, 50), (90, 50)], 0),                  # 끝은 움직이는 중, 첫 장면이 잠잠하다
    ([(50, 500), (90, 50), (120, 50), (70, 50)], 0),                 # 첫 장면이 오래 보인다
])
def test_rest_frame_is_the_calm_one(tkroot, busy_pack, monkeypatch, tones, at):
    b, _ = make_buddy(tkroot, busy_pack)
    clip = pack.Clip("calm", [os.path.join(busy_pack, CHAR, "딴짓", "x.webp")])
    monkeypatch.setattr(b, "_raw_for", lambda *a, **k: (_anim(*tones), 0))
    monkeypatch.setattr(b, "_baked", lambda c: False)
    assert b._rest_at(clip) == at


def _to_rest(b, clock, motion="딴짓"):
    b.pointer = lambda: (9999, 9999)
    b._next_at = clock.t + 9999
    b._show(motion)
    while not b._resting():
        run(b, clock, 0.04)
    assert b.motion == motion


def test_show_off_rests_too(tkroot, busy_pack):
    for m in ("인사", "점프"):
        b, clock = make_buddy(tkroot, busy_pack)
        _to_rest(b, clock, m)
        run(b, clock, HOLD_MIN - 0.3)
        assert b.motion == m
        run(b, clock, HOLD_MAX)
        assert b.motion in ("서기", "딴짓")


def test_no_rest_when_hurried_or_out_walking(tkroot, busy_pack):
    b, clock = make_buddy(tkroot, busy_pack)
    for go in (lambda: b._stand(hold=False), lambda: (setattr(b, "_mood", "허둥"), b._show("딴짓"))):
        go()
        assert b.until - clock.t == pytest.approx(laps_of(b._cycle()) * b._cycle() + b._fade_n * FADE_MS / 1000, abs=0.01)


def test_press_and_cursor_break_the_rest_at_once(tkroot, busy_pack):
    """멈춰 쉬는 중에도 누르기·끌기·쳐다보기·기분 바뀜이 바로 된다."""
    b, clock = make_buddy(tkroot, busy_pack)
    _to_rest(b, clock)
    b.react(*spot(b))
    run(b, clock, 0.5)
    assert b.motion in pack.INTERACT and b._stop is None
    b, clock = make_buddy(tkroot, busy_pack)
    _to_rest(b, clock)
    b.catch(*spot(b))
    b.drag(spot(b)[0] + 30, spot(b)[1] - 60)
    assert b.mode == "끌림" and b._stop is None
    b, clock = make_buddy(tkroot, busy_pack)
    _to_rest(b, clock)
    cx, cy = b.c.winfo_rootx() + b.x, b.c.winfo_rooty() + b.y1 - b.height / 2
    b.pointer = lambda: (cx - 50, cy)
    run(b, clock, 2.2)
    assert b.motion == "쳐다보기"
    b, clock = make_buddy(tkroot, busy_pack)
    _to_rest(b, clock)
    b.set_mood("잠")
    run(b, clock, 0.1)
    assert b.motion == "잠"


def test_many_changes_do_not_bake_again(tkroot, busy_pack, monkeypatch):
    """한 번 구운 그림은 다시 굽지 않는다 (자주 바뀌어도 CPU 가 늘지 않게)."""
    calls = []
    real = pack.load_clip
    monkeypatch.setattr(pack, "load_clip", lambda clip, *a: calls.append(clip.key) or real(clip, *a))
    random.seed(1)
    b, clock = make_buddy(tkroot, busy_pack)
    ten_minutes(b, clock)
    assert max(calls.count(k) for k in set(calls)) <= 2           # 보는 쪽마다 한 번
