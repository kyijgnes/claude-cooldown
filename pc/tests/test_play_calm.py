"""틱을 멈추지 않고 그림을 트는지, 풀 때 메모리를 적게 쓰는 길이 전과 같은 그림을 내는지
(`skins/buddy.py` 의 `_calmly` · `skins/reels.py` · `cooldown_pack._fit`). 창은 화면 밖에 뜬다."""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PC = os.path.dirname(HERE)
sys.path[:0] = [PC, os.path.join(PC, "windows"), HERE]

import pytest  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import cooldown_pack as pack  # noqa: E402
import test_play_data as td  # noqa: E402
from skins import buddy as bm  # noqa: E402
from skins.reels import Reel, Reels  # noqa: E402
from test_play_story import DT, Rig, tkroot  # noqa: E402,F401


@pytest.fixture
def rig(tkroot, tmp_path, monkeypatch):  # noqa: F811
    random.seed(5)
    r = Rig(tkroot, td.make(str(tmp_path / "팩")), monkeypatch)
    r.f.stroll = lambda now: False          # 옷장을 보러 가지 않는다
    r.run(0.2)
    return r


class Slow:
    """아직 안 풀린 그림 흉내: `late` 인 동안 바로 틀 수 없다. 틱 안에서 풀면 `inside` 에 남는다."""

    def __init__(self, b, monkeypatch):
        self.late, self.asked, self.inside = True, [], []
        store, get = b._reels, b._reels.get

        def ready(key, make):
            self.asked.append(key[0])
            return not self.late

        def got(key, make):
            if self.late and key not in store.reels:
                self.inside.append(key[0])
            return get(key, make)

        monkeypatch.setattr(store, "ready", ready)
        monkeypatch.setattr(store, "get", got)
        monkeypatch.setattr(store, "ask", lambda key, make, now=False: self.asked.append(key[0]))


def to_wall(b):
    """왼쪽 끝 바로 앞에서 밀러 간다."""
    b.mode, b.busy, b._shown = "", False, False
    b.x, b.target, b._push_next = b._bounds()[0] + 3, b._bounds()[0], True


# ------------------------------------------------ 틱
def test_push_waits_instead_of_unpacking_in_the_tick(rig, monkeypatch):
    b = rig.b
    b._play("걷기", 60)
    slow = Slow(b, monkeypatch)
    to_wall(b)
    rig.run(1.0)
    assert b._later is not None and b.motion == "걷기" and not slow.inside   # 지금 그림으로 서서 기다린다
    x = b.x
    slow.late = False
    rig.run(DT)
    assert b.motion == "밀기" and b._later is None and b.x == x
    rig.run(bm.PUSH_SEC - 0.2)
    assert b.motion == "밀기"               # 미는 시간은 그림이 나온 때부터 센다


def test_waiting_ends_by_itself(rig, monkeypatch):
    b = rig.b
    b._play("걷기", 60)
    Slow(b, monkeypatch)
    to_wall(b)
    rig.run(bm.LATE_MAX + 0.6)
    assert b.motion == "밀기"


def test_other_things_win_over_waiting(rig, monkeypatch):
    b = rig.b
    b._play("걷기", 60)
    slow = Slow(b, monkeypatch)
    to_wall(b)
    rig.run(0.5)
    assert b._later is not None
    rig.tap()                               # 누르면 바로 놀란다. 기다리던 밀기는 잊는다
    rig.run(DT)
    assert b._later is None and b.motion != "밀기"
    slow.late = False
    rig.run(1.0)
    assert b.motion != "밀기"


def test_does_not_slide_before_walking_picture(rig, monkeypatch):
    b = rig.b
    slow = Slow(b, monkeypatch)
    b.mode, b.busy, x = "", False, b.x
    b.target = b._bounds()[0]
    rig.run(0.6)
    assert b.x == x and b.motion == "서기"
    slow.late = False
    rig.run(0.6)
    assert b.motion == "걷기" and b.x < x


def test_push_is_unpacked_on_the_way(rig, monkeypatch):
    b = rig.b
    asked = []
    monkeypatch.setattr(b._reels, "ask", lambda key, make, now=False: asked.append(key))
    monkeypatch.setattr(bm, "PUSH_P", 1.0)
    monkeypatch.setattr(bm.random, "random", lambda: 0.2 + bm.STYLE["여유"][2] + 0.01)
    b.mode, b._mood, b._shown, b.x = "", "여유", False, b.home_x
    b._choose(rig.clock.t)
    assert b._push_next and b._reel(b._pick("밀기", stable=True), 1.0)[0] in asked


# ------------------------------------------------ 창고
def reel(n):
    got = Reel([(Image.new("RGBA", (2, 2)), 100)], 0)
    got.bytes = n
    return got


def test_playing_reel_is_never_dropped(tkroot):  # noqa: F811
    s = Reels(tkroot, packed=100, inline=True)
    a = reel(60)
    s._keep("a", a)
    s.cels(a, False, False)                 # 지금 트는 벌
    s._keep("b", reel(30))
    s._keep("c", reel(30))
    assert list(s.reels) == ["a", "c"] and s.packed == 90
    s._keep("d", reel(70))                  # 둘만 남으면 상한을 잠깐 넘어도 둔다
    assert list(s.reels) == ["a", "d"] and s.packed == 130
    s.cels(s.reels["d"], False, False)
    s._keep("e", reel(20))
    assert list(s.reels) == ["d", "e"] and s.packed == 90


# ------------------------------------------------ 풀기
def moving(path, n=9, seed=1):
    rng = random.Random(seed)
    ims = []
    for _ in range(n):
        im = Image.new("RGBA", (90, 80), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        x, y = rng.randrange(20, 45), rng.randrange(20, 35)
        d.ellipse((x, y, x + 25, y + 35), fill=(200, 90, 90, 255))
        d.point((rng.randrange(90), rng.randrange(80)), fill=(0, 0, 0, 255))
        d.point((rng.randrange(90), rng.randrange(80)), fill=(0, 0, 0, 20))
        ims.append(im)
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=[60 + i * 10 for i in range(n)], lossless=True)
    return ims


def same(a, b):
    assert [(im.size, im.tobytes(), ms) for im, ms in a] == [(im.size, im.tobytes(), ms) for im, ms in b]


@pytest.mark.parametrize("effect", ["숨쉬기", "버둥", "없음"])
def test_streaming_gives_same_pictures(tmp_path, effect):
    p = str(tmp_path / "a.webp")
    moving(p)
    clip = pack.Clip(p, [p], effect, 2)
    frames, loop = pack.clip_frames(clip)
    got, got_loop = pack.load_clip(clip, 44, 70)
    assert len(got) == 9 and got_loop == loop
    same(got, pack.fit_frames(frames, 44, 1.0, 70))


def test_box_does_not_depend_on_order(tmp_path):
    for seed in range(6):                   # 담긴 장면을 건너뛰어도 네모는 같다
        ims = moving(str(tmp_path / f"{seed}.webp"), seed=seed)
        assert pack.content_box(ims) == pack.content_box(ims[::-1]) == pack.content_box(iter(ims))


@pytest.mark.parametrize("effect", ["떨기", "헤롱", "쓰러짐", "버둥", "통통"])
def test_boards_are_only_as_big_as_the_picture(effect):
    im = Image.new("RGBA", (60, 100), (90, 90, 200, 255))
    frames, _ = pack.bake(im, effect, 2)
    big = max(f.width * f.height for f, _ in frames)
    assert len({f.size for f, _ in frames}) == 1 and big < 60 * 100 * 6
    box = pack.content_box([f for f, _ in frames])
    assert box[2] - box[0] >= 58 and box[3] - box[1] >= 90      # 그림이 판 밖으로 잘리지 않는다
