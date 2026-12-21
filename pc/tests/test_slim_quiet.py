"""넓은 바: 바 캐릭터가 서 있으면 모델별 글자(`Fable 10%`)는 1분에 한 번 잠깐만 뜬다 (12-16).

번갈아 칸이 거는 `after` 를 가짜 시계로 받아 돌린다. 팩은 임시 폴더(사용자 팩은 안 읽는다), 창은 안 띄운다.
"""
import os
import sys
import tkinter as tk
from datetime import datetime, timedelta, timezone

import pytest

from test_motions import CHAR, _png, tkroot  # noqa: F401

import skins  # noqa: E402
from cooldown_core import Limit, Usage  # noqa: E402
from skins import slim  # noqa: E402

assert sys.modules["skins.slim"] is slim


class Bar:
    """스킨 하나 + 번갈아 칸의 가짜 시계."""

    def __init__(self, tkroot, key):
        self.t = 0.0
        self.jobs = []
        self.skin = skins.make(key)
        frame = tk.Frame(tkroot)
        self.skin.build(frame)
        self.skin.claudi._gen = -1          # 캐릭터 틱은 이 시험과 상관없다
        self.skin.slot.after = lambda ms, fn: self.jobs.append((self.t + ms, len(self.jobs), fn))
        self.skin.slot.after_idle = lambda fn: self.jobs.append((self.t, len(self.jobs), fn)) or "idle"
        self.skin.slot.after_cancel = lambda _id: None

    def feed(self, *scoped, notice=""):
        """앱이 하는 대로: show() 바로 뒤에 notice()."""
        now = datetime.now(timezone.utc)
        self.skin.show(Usage(five=Limit("5시간", 17.0, now + timedelta(hours=4)),
                             week=Limit("주간", 56.0, now + timedelta(days=2)),
                             scoped=[Limit(n, p, None) for n, p in scoped], fetched_at=now), "03:07")
        self.skin.notice(notice)
        self.run(0)

    @property
    def text(self):
        return self.skin.slot.itemcget(self.skin.model, "text")

    def run(self, seconds):
        """이 시간 동안 떠 있던 글자마다 초를 잰다."""
        end = self.t + seconds * 1000
        seen = {}
        while True:
            due = [j for j in self.jobs if j[0] <= end]
            if not due:
                break
            job = min(due)
            self.jobs.remove(job)
            seen[self.text] = seen.get(self.text, 0) + (job[0] - self.t) / 1000
            self.t = job[0]
            job[2]()
        seen[self.text] = seen.get(self.text, 0) + (end - self.t) / 1000
        self.t = end
        return {k: v for k, v in seen.items() if v > 0}


@pytest.fixture
def packdir(tmp_path, monkeypatch):
    root = str(tmp_path)
    _png(os.path.join(root, CHAR, "서기", "1.png"), (90, 120, 200, 255))
    chosen = {"name": CHAR}
    monkeypatch.setattr(slim.cooldown_pack, "active", lambda *a: chosen["name"])
    real = slim.Buddy
    monkeypatch.setattr(slim, "Buddy", lambda c, box, name: real(c, box, name, root=root))
    monkeypatch.setattr(slim.Buddy, "room_for", real.room_for, raising=False)
    return chosen


def test_shows_briefly_once_a_minute(tkroot, packdir):  # noqa: F811
    bar = Bar(tkroot, "slim")
    bar.feed(("Fable", 10.0))
    assert bar.text == "Fable 10%"                        # 처음 값은 한 번 보인다
    first = bar.run(60)
    assert 4 <= first["Fable 10%"] <= 6 and first[""] >= 53
    got = bar.run(600)
    assert 40 <= got["Fable 10%"] <= 60                   # 10분에 열 번, 5초쯤씩


def test_refresh_with_same_value_does_not_restart(tkroot, packdir):  # noqa: F811
    """1분마다 다시 그리기·300초마다 새 조회가 와도 값이 같으면 다시 뜨지 않는다."""
    bar = Bar(tkroot, "slim")
    bar.feed(("Fable", 10.0))
    bar.run(20)
    total = 0.0
    for i in range(60):                                    # 10초마다 새로 그려도
        bar.feed(("Fable", 10.0 + (i % 5) * 0.05))          # 화면에 적는 값은 같다
        total += bar.run(10).get("Fable 10%", 0)
    assert 40 <= total <= 60


def test_new_value_shows_once(tkroot, packdir):  # noqa: F811
    bar = Bar(tkroot, "slim")
    bar.feed(("Claude Opus", 20.0), ("Fable", 10.0))
    bar.run(20)
    assert bar.text == ""
    bar.feed(("Claude Opus", 20.0), ("Fable", 12.0))
    assert bar.text == "Fable 12%"                         # 달라진 것부터 바로
    got = bar.run(30)
    assert 4 <= got["Fable 12%"] <= 6 and "Claude Opus 20%" not in got


def test_hot_model_always_shown(tkroot, packdir):  # noqa: F811
    bar = Bar(tkroot, "slim")
    bar.feed(("Fable", 79.0))
    bar.run(20)
    assert bar.text == ""
    bar.feed(("Fable", 80.0))
    assert set(bar.run(300)) == {"Fable 80%"}


def test_notice_and_error_as_before(tkroot, packdir):  # noqa: F811
    bar = Bar(tkroot, "slim")
    bar.feed(("Fable", 10.0))
    bar.run(20)
    bar.feed(("Fable", 10.0), notice="새 버전 0.66")
    assert bar.text == "새 버전 0.66"                       # 바로
    assert "" not in bar.run(120)                          # 비우지 않고 계속
    bar.feed(("Fable", 10.0))                              # 알림이 걷혔다: 값은 그대로라 다시 안 띄운다
    assert bar.text in ("", "Fable 10%")
    bar.run(10)
    assert bar.text == ""
    bar.skin.show_error("연결 실패", True, "03:07")
    assert set(bar.run(120)) == {"연결 실패"}
    bar.feed(("Fable", 10.0))
    assert bar.text == ""
    bar.skin.show_error("눌러서 로그인 잇기", False, "03:07")
    assert set(bar.run(120)) == {"눌러서 로그인 잇기"}


def test_claudi_bar_unchanged(tkroot, packdir):  # noqa: F811
    packdir["name"] = None
    bar = Bar(tkroot, "slim")
    bar.feed(("Fable", 10.0))
    assert set(bar.run(300)) == {"Fable 10%"}


@pytest.mark.parametrize("name", [CHAR, None])
def test_narrow_bar_unchanged(tkroot, packdir, name):  # noqa: F811
    packdir["name"] = name
    bar = Bar(tkroot, "mini")
    bar.feed(("Fable", 10.0))
    assert set(bar.run(120)) == {""}                       # 좁은 바는 모델별을 안 띄운다
    bar.feed(("Fable", 10.0), notice="시작 실패")
    got = bar.run(195)                                     # 4.2초 문구 · 15초 숫자
    assert 35 <= got["시작 실패"] <= 60 and got[""] > 130


def test_width_and_spot_unchanged(tkroot, packdir):  # noqa: F811
    with_char = Bar(tkroot, "slim").skin
    packdir["name"] = None
    claudi = Bar(tkroot, "slim").skin
    for s in (with_char, claudi):
        s.c.update_idletasks()
    assert with_char.width == claudi.width == 460 and with_char.right_w == claudi.right_w
    a, b = with_char.c.coords(with_char._slot_win), claudi.c.coords(claudi._slot_win)
    assert a[1] == b[1] and a[0] - b[0] == 8              # 캐릭터가 서면 글자 칸도 같이 오른쪽으로


# ---------------------------------------------------------------- 주기 고르기 (메인 화면 > 위젯 모양)
def _pick(bar, sec, *scoped, notice=""):
    """앱의 set_scoped_every 가 하는 대로: 스킨에 넣고 마지막 값을 다시 먹인다."""
    bar.skin.set_scoped_every(sec)
    bar.feed(*scoped, notice=notice)


@pytest.mark.parametrize("sec, times", [(30, 120), (60, 60), (300, 12)])
def test_chosen_period(tkroot, packdir, sec, times):  # noqa: F811
    bar = Bar(tkroot, "slim")
    _pick(bar, sec, ("Fable", 10.0))
    assert bar.text == "Fable 10%"                         # 고르면 바로 한 번 보인다
    got = bar.run(3600)
    assert times * 4 <= got["Fable 10%"] <= times * 6      # 한 시간에 times 번, 5초쯤씩


def test_always(tkroot, packdir):  # noqa: F811
    bar = Bar(tkroot, "slim")
    bar.feed(("Fable", 10.0))
    bar.run(20)
    assert bar.text == ""
    _pick(bar, 0, ("Fable", 10.0))
    assert set(bar.run(300)) == {"Fable 10%"}
    _pick(bar, 60, ("Fable", 10.0))
    assert bar.run(60)[""] >= 53


def test_never_but_urgent_still_shows(tkroot, packdir):  # noqa: F811
    bar = Bar(tkroot, "slim")
    bar.feed(("Fable", 10.0))
    assert bar.text == "Fable 10%"
    _pick(bar, -1, ("Fable", 10.0))                        # 떠 있던 글자도 바로 걷힌다
    assert bar.text == ""
    bar.feed(("Fable", 12.0))                              # 값이 달라져도 안 뜬다
    assert set(bar.run(600)) == {""}
    bar.feed(("Fable", 12.0), notice="새 버전 0.67")
    assert set(bar.run(120)) == {"새 버전 0.67"}
    bar.feed(("Fable", 85.0))
    assert set(bar.run(120)) == {"Fable 85%"}
    bar.feed(("Fable", 12.0))
    assert set(bar.run(120)) == {""}
    for text, keep in (("연결 실패", True), ("눌러서 로그인 잇기", False)):
        bar.skin.show_error(text, keep, "03:07")
        assert set(bar.run(120)) == {text}


@pytest.mark.parametrize("key, name", [("slim", None), ("mini", CHAR), ("mini", None)])
def test_period_ignored_elsewhere(tkroot, packdir, key, name):  # noqa: F811
    packdir["name"] = name
    bar, plain = Bar(tkroot, key), Bar(tkroot, key)
    assert not bar.skin.scoped_tunable()
    _pick(bar, -1, ("Fable", 10.0), notice="시작 실패")
    plain.feed(("Fable", 10.0), notice="시작 실패")
    assert bar.run(300) == plain.run(300)


@pytest.mark.parametrize("sec", slim.SCOPED_EVERY)
def test_no_five_bar_always_shows(tkroot, packdir, monkeypatch, sec):  # noqa: F811
    """5시간 한도가 없는 넓은 바는 캐릭터와 글자 자리가 따로라, 무엇을 골라 뒀든 글자가 늘 떠 있다 (12-21)."""
    monkeypatch.setattr(slim.SlimSkin, "no_five", True, raising=False)
    bar = Bar(tkroot, "slim")
    assert not bar.skin.scoped_tunable() and bar.skin.claudi.fenced
    _pick(bar, sec, ("Fable", 10.0))
    assert set(bar.run(600)) == {"Fable 10%"}
    bar.feed(("Fable", 12.0))
    assert set(bar.run(600)) == {"Fable 12%"}
    bar.feed(("Fable", 12.0), ("Claude Opus", 20.0), notice="새 버전 0.75")
    got = bar.run(120)                                     # 여럿이면 빈 차례 없이 번갈아 뜬다
    assert set(got) == {"Fable 12%", "Claude Opus 20%", "새 버전 0.75"} and min(got.values()) > 20
    bar.skin.show_error("연결 실패", True, "03:07")
    assert set(bar.run(120)) == {"연결 실패"}
    bar.feed(("Fable", 12.0))
    assert set(bar.run(120)) == {"Fable 12%"}


# ---------------------------------------------------------------- 집 자리 (12-16: 왼쪽에 붙어 보인다)
def _spot(skin):
    """(집 자리, 글자 칸 왼끝, 글자 칸 오른끝)."""
    x = skin.c.coords(skin._slot_win)[0]
    return skin.claudi.home_x, x - skin.right_w, x


@pytest.mark.parametrize("h", [40, 48, 60, 72])
def test_home_moves_right_without_more_overlap(tkroot, packdir, monkeypatch, h):  # noqa: F811
    monkeypatch.setattr(slim, "taskbar_height", lambda: h)
    new = Bar(tkroot, "slim").skin
    monkeypatch.setattr(slim, "CHAR_SHIFT", 0)
    old = Bar(tkroot, "slim").skin
    (home, left, right), (home0, left0, right0) = _spot(new), _spot(old)
    moved = home - home0
    assert moved == min(round(h / 6), 8) and moved >= 7
    assert left - home == left0 - home0                   # 캐릭터와 글자 사이가 그대로다 (칸보다 긴 글자는 칸 안에서 훑는다)
    assert right <= new.width - slim.EDGE_R               # 글자가 바 끝에서 안 잘린다
    b = new.claudi
    assert home < (b.x0 + b.x1) / 2                       # 가운데까지는 안 간다
    if h == 48:                                           # 가장 넓은 그림도 왼쪽 막대를 안 덮고 오른쪽에 남는다
        assert home - b.max_w / 2 >= new.week.x + new.week.w and home + b.max_w / 2 <= b.x1


@pytest.mark.parametrize("sec", [60, 0])
def test_character_stays_put_when_text_shows(tkroot, packdir, sec):  # noqa: F811
    bar = Bar(tkroot, "slim")
    _pick(bar, sec, ("Claude Opus", 99.0), notice="23:59 시작 실패")
    b = bar.skin.claudi
    x, slot = b.x, bar.skin.c.coords(bar.skin._slot_win)
    for _ in range(40):
        bar.run(3)
        assert b.x == x == b.home_x and bar.skin.c.coords(bar.skin._slot_win) == slot


def test_comes_back_to_new_home(tkroot, packdir):  # noqa: F811
    b = Bar(tkroot, "slim").skin.claudi
    t = [1000.0]
    b.now = lambda: t[0]
    b._last, b.pointer = t[0], lambda: (9999, 9999)
    home, b.x = b.home_x, b.x1 - 20
    b._go_home()
    for _ in range(100):
        t[0] += 0.04
        b.step()
        if b.mode == "":                                     # 닿은 뒤로는 다시 거닐 수 있다
            break
    assert b.mode == "" and b.x == pytest.approx(home)


@pytest.mark.parametrize("key, name", [("slim", None), ("mini", CHAR), ("mini", None)])
def test_others_not_moved(tkroot, packdir, monkeypatch, key, name):  # noqa: F811
    packdir["name"] = name

    def at(skin):
        ch = skin.claudi
        return getattr(ch, "home_x", getattr(ch, "cx", None)), skin.c.coords(skin._slot_win)
    now = at(Bar(tkroot, key).skin)
    monkeypatch.setattr(slim, "CHAR_SHIFT", 0)
    assert now[0] is not None and now == at(Bar(tkroot, key).skin)
