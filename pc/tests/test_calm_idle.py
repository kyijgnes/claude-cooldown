"""평소 움직임 간소화(12-16 사용자: 상호작용 없을 때는 더 간소하게, 상호작용 위주로) 시험.

가짜 시계로 10분을 돌려 그림이 바뀐 횟수와 움직인 시간의 몫을 잰다(여유·보통).
바꾸기 전 값(같은 시험 팩): 여유 129번 · 100%, 보통 151번 · 100%.
그림은 임시 폴더에 코드로 그린다(사용자 팩은 안 읽는다). tk 창은 띄우지 않는다(withdraw).
"""
import os
import random

import pytest

from test_motions import (CHAR, TICK_MS, _meta, _png, carry, make_buddy, no_perch, pack,  # noqa: F401
                          pressed, run, spot, tkroot)

MINUTES = 10
MOST = {"여유": (25, 0.20), "보통": (40, 0.30)}   # 10분에 (그림 바뀜, 움직인 몫) 이보다 적게
MOST_MANY = {"여유": (45, 0.20), "보통": (70, 0.30)}   # 대표 서기를 여럿 골랐을 때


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


def playing(b):
    n = len(b.frames)
    return n > 1 and not (b.fi == n - 1 == b.loop_from)


def ten_minutes(b, clock):
    """(그림이 바뀐 횟수, 움직인 시간의 몫, 튼 [(동작, 후보 key)])."""
    b.pointer = lambda: (9999, 9999)
    seq, moved, last_x = [], 0, b.x
    ticks = int(MINUTES * 60000 / TICK_MS)
    for _ in range(ticks):
        clock.t += TICK_MS / 1000
        b.step()
        moved += playing(b) or abs(b.x - last_x) > 1e-6
        last_x = b.x
        if not seq or seq[-1] != (b.motion, b.clip.key):
            seq.append((b.motion, b.clip.key))
    return len(seq) - 1, moved / ticks, seq


@pytest.mark.parametrize("mood", ["여유", "보통"])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_ten_minutes_mostly_stands_still(tkroot, busy_pack, mood, seed):
    random.seed(seed)
    b, clock = make_buddy(tkroot, busy_pack)
    b.set_mood(mood)
    b.until = 0
    changes, share, seq = ten_minutes(b, clock)
    print(mood, seed, changes, round(share, 3))
    assert 2 <= changes <= MOST[mood][0]
    assert share <= MOST[mood][1]
    rest = ("서기", pack.rest_clip(CHAR, busy_pack).key)
    stands = {s for s in seq[1:] if s[0] == "서기"}
    assert stands == {rest}                                  # 서기는 늘 대표 하나
    shows = ("딴짓", "인사", "점프")
    for a, nxt in zip(seq[1:], seq[2:]):                     # 볼거리끼리 잇지 않고 서기로 돌아온다
        if a[0] in shows:
            assert nxt == rest


@pytest.mark.parametrize("mood", ["여유", "보통"])
@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("picks", [[f"{i:02}.png" for i in range(5)],
                                   ["00.png", "01.png", "딴짓/02.png", "딴짓/03.png", "딴짓/04.png"]])
def test_ten_minutes_with_many_rest_pictures(tkroot, busy_pack, mood, seed, picks):
    """대표 서기를 다섯 골랐을 때(서기만 · 딴짓과 섞어): 차례마다 바뀌지만 움직인 몫은 하나일 때와 비슷하다."""
    pack._write_json(os.path.join(busy_pack, CHAR, "설정.json"), {"대표 서기": picks})
    random.seed(seed)
    b, clock = make_buddy(tkroot, busy_pack)
    b.set_mood(mood)
    b.until = 0
    changes, share, seq = ten_minutes(b, clock)
    print("섞음" if "딴짓/02.png" in picks else "여럿", mood, seed, changes, round(share, 3))
    assert 10 <= changes <= MOST_MANY[mood][0]
    assert share <= MOST_MANY[mood][1]
    assert {"/".join(os.path.normpath(k).split(os.sep)[-2:]) for m, k in seq[1:] if m == "서기"} \
        == {p if "/" in p else f"서기/{p}" for p in picks}


def test_moods_differ_a_little(tkroot, busy_pack):
    """보통은 여유보다 조금 더 자주 움직이고 거닐기가 많다."""
    walks = {}
    total = {}
    for mood in ("여유", "보통"):
        random.seed(11)
        walks[mood] = total[mood] = 0
        for _ in range(3):
            b, clock = make_buddy(tkroot, busy_pack)
            b.set_mood(mood)
            changes, _, seq = ten_minutes(b, clock)
            total[mood] += changes
            walks[mood] += sum(s[0] == "걷기" for s in seq)
    assert total["보통"] > total["여유"] and walks["보통"] > walks["여유"]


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
    assert [m for m, _ in seq] == ["걷기", "서기", "걷기", "서기"]
    assert seq[0] == seq[2]                                  # 갈 때와 올 때 같은 걷기 그림
    assert b.x == pytest.approx(b.home_x)


def test_calm_stand_after_interaction(tkroot, busy_pack):
    """볼거리 차례가 됐어도 상호작용이 끝나면 집에서 대표 서기로 한동안 가만히 선다."""
    b, clock = make_buddy(tkroot, busy_pack)
    b.pointer = lambda: (9999, 9999)
    b._next_at = clock.t
    b.react(*spot(b))
    b.tap_up()
    assert b.motion == "놀람"
    run(b, clock, 3.0)
    got = set()
    run(b, clock, 50.0, lambda: got.add((b.motion, b.clip.key)))
    assert got == {("서기", pack.rest_clip(CHAR, busy_pack).key)}
    assert b.x == pytest.approx(b.home_x)


def test_calm_stand_after_flying_home(tkroot, busy_pack, pressed):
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
    got = set()
    run(b, clock, 50.0, lambda: got.add((b.motion, b.clip.key)))
    assert got == {("서기", pack.rest_clip(CHAR, busy_pack).key)}


def test_error_stands_with_one_picture(tkroot, busy_pack):
    b, clock = make_buddy(tkroot, busy_pack)
    b.set_mood("오류")
    run(b, clock, 0.1)
    got = set()
    run(b, clock, 60.0, lambda: got.add((b.motion, b.clip.key)))
    assert got == {("서기", pack.rest_clip(CHAR, busy_pack).key)}


def test_only_stand_picture_still_works(tkroot, tmp_path):
    """서기 한 장뿐인 캐릭터도 멀쩡히 돈다 (거닐기는 빌린 그림으로)."""
    root = str(tmp_path)
    _png(os.path.join(root, CHAR, "서기", "1.png"), (90, 120, 200, 255))
    random.seed(2)
    b, clock = make_buddy(tkroot, root)
    _, _, seq = ten_minutes(b, clock)
    assert {m for m, _ in seq} <= {"서기", "걷기", "밀기"}
