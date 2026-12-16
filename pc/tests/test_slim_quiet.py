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
    assert with_char.c.coords(with_char._slot_win) == claudi.c.coords(claudi._slot_win)
