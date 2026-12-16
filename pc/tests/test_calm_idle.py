"""평소 움직임(12-16 사용자: 상호작용 없을 때는 간소하게 / 서기·딴짓은 예전처럼 다양하게,
한 그림은 딱 한 바퀴만) 시험.

가짜 시계로 10분을 돌려 그림이 바뀐 횟수와 집에서 벗어난 시간의 몫을 잰다(여유·보통).
바꾸기 전(0.65) 벗어난 몫(같은 시험 팩): 여유 38%, 보통 52%. 시험 팩은 한 그림이 1.2초라 많이 바뀐다.
그림은 임시 폴더에 코드로 그린다(사용자 팩은 안 읽는다). tk 창은 띄우지 않는다(withdraw).
"""
import itertools
import os
import random

import pytest

from test_motions import (CHAR, FADE, FADE_MS, TICK_MS, _meta, _png, carry, make_buddy, no_perch, pack,  # noqa: F401
                          pressed, run, spot, tkroot)

MINUTES = 10
# 10분에 (그림 바뀜 적어도 · 많아야, 집에서 벗어난 몫, 거닐러 나간 횟수) 이 안에
LIMIT = {"여유": (390, 470, 0.08, 6), "보통": (370, 470, 0.15, 11)}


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
    assert min(times.values()) >= mean * 0.6 and max(times.values()) <= mean * 1.5   # 골고루
    for x, y in zip(seq, seq[1:]):
        assert x[1] != y[1]                                        # 같은 그림이 이어 나오지 않는다
        if x[0] in ("인사", "점프"):
            assert y[0] in ("서기", "딴짓")                         # 볼거리끼리 잇지 않는다
    for i, s in enumerate(home):                                   # 얼마 안 지나 또 나오지 않는다
        assert s[1] not in [t[1] for t in home[max(0, i - 5):i]] or s[1] == pack.rest_clip(CHAR, busy_pack).key


def test_each_picture_plays_exactly_one_lap(tkroot, tmp_path):
    """움직이는 그림은 짧든 길든 파일 길이대로 딱 한 바퀴. 되풀이하지도, 끝에 멈춰 두지도 않는다."""
    root = str(tmp_path)
    laps = {"a.png": 3, "b.png": 8, "c.png": 15, "d.png": 22, "e.png": 45}      # 0.6 · 1.6 · 3 · 4.4 · 9초
    for n, f in laps.items():
        _png(os.path.join(root, CHAR, "서기" if n < "c" else "딴짓", n), (90, 120, 200, 255), size=(20, 60), frames=f)
    random.seed(1)
    b, clock = make_buddy(tkroot, root)
    b.until = 0
    b._mood = "여유"
    b.pointer = lambda: (9999, 9999)
    b._next_at = clock.t + 9999
    got = []
    back = 0                                                       # 첫 장면으로 되감은 횟수
    last = [None, 0.0]                                             # (장면 번호, 그 장면에 머문 초)
    stuck = 0.0
    for _ in range(int(300000 / TICK_MS)):
        clock.t += TICK_MS / 1000
        b.step()
        name = os.path.basename(b.clip.files[0])
        if not got or got[-1][0] != name:
            got.append([name, 0.0])
        got[-1][1] += TICK_MS / 1000
        back += bool(last[0] is not None and b.fi < last[0] and len(got) > 1 and got[-1][1] > 0.05)
        last = [b.fi, last[1] + TICK_MS / 1000] if last[0] == b.fi else [b.fi, 0.0]
        stuck = max(stuck, last[1])
    assert {n for n, _ in got} == set(laps)
    assert stuck <= 0.3                                            # 한 장면은 0.2초: 멈춰 선 적이 없다
    assert back == 0
    for name, sec in got[1:-1]:
        assert sec - len(FADE) * FADE_MS / 1000 == pytest.approx(laps[name] * 0.2, abs=TICK_MS / 1000 + 0.01)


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


@pytest.mark.parametrize("effect", ["숨쉬기", "좌우", "통통", "떨기", "흔들", "쭈그러짐", "헤롱", "없음"])
def test_baked_still_lasts_two_to_three_seconds(tkroot, tmp_path, effect):
    """효과를 구운 고정 그림은 효과 바퀴를 채워 2~3초."""
    root = str(tmp_path)
    for n in ("1.png", "2.png"):
        _png(os.path.join(root, CHAR, "서기", n), (90, 120, 200, 255))
    _meta(root, "서기", {"그림": {n: {"효과": effect, "세기": 2} for n in ("1.png", "2.png")}})
    b, clock = make_buddy(tkroot, root)
    b.pointer = lambda: (9999, 9999)
    b.until = 0
    b._next_at = clock.t + 9999
    seq = []
    for _ in range(int(40000 / TICK_MS)):
        clock.t += TICK_MS / 1000
        b.step()
        if not seq or seq[-1][0] != b.clip.key:
            laps = b._cycle()
            seq.append([b.clip.key, 0.0, laps / b._rate if laps else 0])
        seq[-1][1] += TICK_MS / 1000
    fade = len(FADE) * FADE_MS / 1000
    for _, sec, lap in seq[1:-1]:
        assert 2.0 - 0.01 <= sec - fade <= 3.0 + TICK_MS / 1000 + 0.01
        if lap:
            n = (sec - fade) / lap
            assert abs(n - round(n)) * lap <= TICK_MS / 1000 + 0.02   # 바퀴를 중간에 자르지 않는다


def test_show_off_plays_one_lap(tkroot, busy_pack):
    for m in ("인사", "점프"):
        b, clock = make_buddy(tkroot, busy_pack)
        b.pointer = lambda: (9999, 9999)
        b._show(m)
        assert b.until - clock.t == pytest.approx(1.2 + b._fade_n * FADE_MS / 1000, abs=0.01)
        run(b, clock, 1.45)
        assert b.motion in ("서기", "딴짓")


def test_near_cursor_does_not_freeze_on_last_frame(tkroot, busy_pack):
    """커서가 가까이 와 다음 그림을 미루는 동안 마지막 장면에 굳어 있지 않는다."""
    b, clock = make_buddy(tkroot, busy_pack)
    b._show("딴짓")
    cx, cy = b.c.winfo_rootx() + b.x, b.c.winfo_rooty() + b.y1 - b.height / 2
    b.pointer = lambda: (cx - 50, cy)
    seen = []
    run(b, clock, 1.8, lambda: seen.append(b.fi))
    assert b.motion == "딴짓" and max(sum(1 for _ in g) for _, g in itertools.groupby(seen)) <= 6


def test_many_changes_do_not_bake_again(tkroot, busy_pack, monkeypatch):
    """한 번 구운 그림은 다시 굽지 않는다 (자주 바뀌어도 CPU 가 늘지 않게)."""
    calls = []
    real = pack.load_clip
    monkeypatch.setattr(pack, "load_clip", lambda clip, *a: calls.append(clip.key) or real(clip, *a))
    random.seed(1)
    b, clock = make_buddy(tkroot, busy_pack)
    ten_minutes(b, clock)
    assert max(calls.count(k) for k in set(calls)) <= 2           # 보는 쪽마다 한 번
