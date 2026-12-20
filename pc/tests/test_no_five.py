"""5시간 한도가 없는 계정(Ultra): 판정(`cooldown_core.settle`)과 그 값을 보는 곳들.
진짜 App 은 띄우지 않는다. 필요한 속성만 얹은 빈 껍데기로 메서드를 부른다."""
import os
import sys
import tkinter as tk
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
WIN = os.path.join(os.path.dirname(HERE), "windows")
sys.path.insert(0, WIN)
sys.path.insert(0, os.path.dirname(WIN))

import cooldown_ping  # noqa: E402
import cooldown_stats  # noqa: E402
import skins  # noqa: E402
from cooldown_core import Limit, Usage, UsageError, marks, parse, settle  # noqa: E402

NOW = datetime.now(timezone.utc).replace(microsecond=0)


def _iso(**kw):
    return (NOW + timedelta(**kw)).isoformat()


def raw(five=17.0, week=56.0, session=True, limits=True, five_left=4):
    """실제 응답 모양. five=None 이면 `five_hour` 가 null."""
    out = {"five_hour": None if five is None else {"utilization": five, "resets_at": _iso(hours=five_left)},
           "seven_day": {"utilization": week, "resets_at": _iso(days=2)}, "limits": []}
    if limits:
        if session:
            out["limits"].append({"kind": "session", "percent": five, "resets_at": _iso(hours=five_left)})
        out["limits"] += [
            {"kind": "weekly_all", "percent": week, "resets_at": _iso(days=2)},
            {"kind": "weekly_scoped", "percent": 7, "scope": {"model": {"display_name": "Fable"}}}]
    return out


def none(**kw):
    return raw(five=None, session=False, **kw)


def run(seq, had_none=False, step=300):
    """응답을 차례로 먹인다 (기본 5분 간격)."""
    prev = None
    for i, r in enumerate(seq):
        u = parse(r)
        u.fetched_at = NOW + timedelta(seconds=step * i)
        if u.missing_since is not None:
            u.missing_since = u.fetched_at
        prev = settle(u, prev, had_none)
    return prev


# ---------------------------------------------------------------- 판정
def test_normal_account_unchanged():
    u = run([raw(), raw(five=20.0)])
    assert not u.no_five and u.five.pct == 20.0 and u.main is u.five


def test_first_answer_without_session_is_no_five():
    u = run([none()])
    assert u.no_five and u.five == Limit("5시간") and u.main is u.week
    assert u.week.pct == 56.0 and u.scoped[0].label == "Fable"
    assert marks(u).five is None and marks(u).week is not None


def test_once_is_not_enough_after_having_it():
    u = run([raw(), none()])
    assert not u.no_five and u.five.pct == 17.0 and u.five.resets_at is not None  # 직전 값을 잇는다
    assert run([raw(), none(), none()]).no_five
    back = run([raw(), none(), raw(five=3.0), none()])  # 사이에 다시 왔으면 처음부터 센다
    assert not back.no_five and back.five.pct == 3.0


def test_reset_time_only_null_is_not_no_five():
    r = raw(five=0.0)
    r["five_hour"]["resets_at"] = None
    u = run([r] * 30)
    assert not u.no_five and u.five.pct == 0.0


@pytest.mark.parametrize("bad", [
    raw(five=None, limits=False), {**none(), "limits": None}, {**none(), "limits": {"a": 1}},
    {**none(), "limits": 3}, {**none(), "limits": none()["limits"] + [{"kind": "daily", "percent": 1}]},
    {k: v for k, v in none().items() if k != "limits"}, raw(five=None),
])
def test_weak_evidence_waits_an_hour_but_week_stays(bad):
    soon = run([raw(), bad, bad, bad])
    assert not soon.no_five and soon.five.pct == 17.0 and soon.week.pct == 56.0
    assert run([raw()] + [bad] * 13).no_five
    fresh = run([bad])  # 막 켰는데 애매하면 모름
    assert fresh.unsure and not fresh.no_five and fresh.week.pct == 56.0


def test_kept_value_becomes_zero_when_its_window_ends():
    bad = raw(five=None, limits=False)
    u = run([raw(five=90.0, five_left=0.1), bad, bad, bad])
    assert not u.no_five and u.five.pct == 0.0 and u.five.resets_at is None


def test_comes_back_at_once():
    u = run([none(), none(), raw(five=5.0)])
    assert not u.no_five and u.five.pct == 5.0 and u.missing_since is None


def test_stays_none_on_weak_answers_and_after_restart():
    weak = raw(five=None, limits=False)
    assert run([none(), weak, weak]).no_five
    assert run([weak], had_none=True).no_five
    assert not run([raw()], had_none=True).no_five


def test_values_only_in_limits_are_read():
    r = raw(five=33.0, week=44.0)
    r["five_hour"] = r["seven_day"] = None
    u = run([r])
    assert (u.five.pct, u.week.pct, u.no_five) == (33.0, 44.0, False)


def test_nothing_readable_is_still_format_change():
    for r in ({}, {"limits": []}, [], {"five_hour": None, "seven_day": None, "limits": None}):
        with pytest.raises(UsageError):
            parse(r)


def test_phone_values_are_null():
    d = run([none()]).as_dict()
    assert d["five_hour_pct"] is None and d["five_hour_reset"] is None and d["seven_day_pct"] == 56.0
    assert set(d) == {"five_hour_pct", "five_hour_reset", "seven_day_pct", "seven_day_reset", "updated_at"}
    r = none()
    r["five_hour"] = {"utilization": None, "resets_at": _iso(hours=3)}
    assert run([r]).as_dict()["five_hour_reset"] is None


# ---------------------------------------------------------------- 기록
def test_stats_count_week_without_five(tmp_path, monkeypatch):
    path = str(tmp_path / "h.jsonl")
    monkeypatch.setattr(cooldown_stats, "_last_row", None)
    start = NOW - timedelta(hours=5)
    for i, (five, week) in enumerate([(40, 10), (60, 12), (None, 15), (None, 20)]):
        u = Usage(Limit("5시간", five, None if five is None else NOW), Limit("주간", week, NOW + timedelta(days=2)),
                  fetched_at=start + timedelta(hours=i), no_five=five is None)
        cooldown_stats.record(u, path)
    samples = cooldown_stats.read_samples(path=path)
    rep = cooldown_stats.analyze(samples)
    assert len(samples) == 4 and rep.total == 10
    assert len(rep.windows) == 1 and rep.windows[0].peak == 60  # 지난 창만 남고 빈 창은 안 쌓인다


# ---------------------------------------------------------------- 화면
@pytest.fixture(scope="module")
def root():
    r = tk.Tk()
    r.withdraw()
    yield r
    r.destroy()


def _texts(w):
    out = []
    if isinstance(w, tk.Canvas):
        out += [w.itemcget(i, "text") for i in w.find_all() if w.type(i) == "text"]
    elif isinstance(w, tk.Label):
        out.append(str(w.cget("text")))
    for c in w.winfo_children():
        out += _texts(c)
    return out


@pytest.mark.parametrize("key", [c.key for c in skins.SKINS])
def test_skin_has_no_trace_and_shrinks(root, key):
    size = {}
    for gone in (False, True):
        skin = skins.make(key)
        skin.no_five = gone
        box = tk.Frame(root)
        box.pack()
        skin.build(box)
        heights = set()
        for draw in (lambda: skin.show(parse(none() if gone else raw()), "03:07"),
                     lambda: skin.show_error("연결 실패", True, "03:07"),
                     lambda: skin.show_error("눌러서 다시 연결", False, "03:07")):
            draw()
            root.update_idletasks()
            heights.add(box.winfo_reqheight())
            assert any("5시간" in t for t in _texts(box)) is not gone
            assert any("주간" in t for t in _texts(box))
        assert len(heights) == 1  # 상태마다 창 높이가 같다
        size[gone] = (skin.width, heights.pop())
        box.destroy()
    assert size[True][0] * size[True][1] < size[False][0] * size[False][1]


def test_mood_and_party_follow_week():
    from skins.base import Skin

    class Pet:
        def __init__(self):
            self.mood, self.party = "", 0

        def set_mood(self, m):
            self.mood = m

        def celebrate(self):
            self.party += 1

    s = Skin()
    s.claudi = pet = Pet()
    s.feel(parse(raw(five=95.0, week=20.0)))
    assert pet.mood == "허둥"
    s.feel(parse(none(week=20.0)))  # 95 → 20 이지만 다른 한도라 축하가 아니다
    assert pet.mood == "여유" and pet.party == 0
    s.feel(parse(none(week=85.0)))
    assert pet.mood == "허둥"
    s.feel(parse(none(week=2.0)))
    assert pet.party == 1
    s.feel(parse(raw(five=0.0)))
    assert pet.party == 1


# ---------------------------------------------------------------- 앱
@pytest.fixture
def app(monkeypatch):
    import cooldown_app as m

    for name in ("save_state", "applog", "export"):
        monkeypatch.setattr(m, name, lambda *a, **k: None)
    monkeypatch.setattr(m.cooldown_stats, "record", lambda u: None)
    monkeypatch.setattr(cooldown_ping, "save_cfg", lambda c: None)
    a = m.App.__new__(m.App)
    a.state, a.last_usage, a.last_error = {}, None, None
    a.warned = {"five": False, "week": False}
    said = []
    a.tray = SimpleNamespace(icon=None, title="", notify=lambda t, _n: said.append(t))
    a.said, a.built, a.pushed, a.icons = said, [], [], []
    monkeypatch.setattr(m, "draw_icon", lambda p: a.icons.append(p))
    a.skin = SimpleNamespace(no_five=False, fit=lambda u: False, show=lambda *x: None, notice=lambda t: None)
    a._dino_board, a._dragging, a._char_drag = None, False, False
    a.ping_cfg = {"enabled": True, "times": ["00:00", "12:00"], "last_anchor": None, "last_missed": None}
    a._last_ping_dt = a._last_anchor_dt = a._ping_fail = None
    a._missed_dt = datetime.now()
    a._ping_busy = False
    a._reboot_pending = a._update_pending = None
    a._login_line = a._login_short = lambda: ""
    a._long_job = lambda: None
    a.remote_error, a._selfupd_notice = "", lambda: ""
    a._clear_busy = a._sync_status = a._reassert_dock = a.show_window = a._replay = lambda: None

    def build():
        a.built.append(a.no_five)
        a.skin.no_five = a.no_five

    a._build_body = build
    a._start_push = a.pushed.append
    a.root = SimpleNamespace(after=lambda *x: None)
    a.alive = True
    return a


def test_app_switches_both_ways_without_restart(app):
    app._show(parse(raw(five=95.0, week=30.0)))
    assert app.icons[-1] == 95.0 and "5시간" in app.tray.title and "다음 시작" in app.tray.title
    assert app.warned["five"] and app.built == [] and "시작 놓침" in app._notice_text()

    app._show(parse(none(week=30.0)))
    assert app.built == []  # 한 번으로는 안 바뀐다
    app._show(parse(none(week=31.0)))
    assert app.built == [True] and app.state["no_five"] is True
    assert app.icons[-1] == 31.0
    assert "5시간" not in app.tray.title and "시작" not in app.tray.title and "주간 31%" in app.tray.title
    assert app._notice_text() == "" and not app.warned["five"]
    assert app.pushed[-1].as_dict()["five_hour_pct"] is None
    assert app.ping_cfg["enabled"] and app.ping_cfg["times"] == ["00:00", "12:00"]  # 설정은 그대로

    app._show(parse(raw(five=10.0)))
    assert app.built == [True, False] and app.icons[-1] == 10.0 and "다음 시작" in app.tray.title
    assert app._notice_text() == "" and app._last_anchor_dt is not None  # 지난 시각을 놓침으로 안 친다


def test_week_warning_still_fires(app):
    app._show(parse(none(week=96.0)))
    assert len(app.said) == 1 and app.said[0].startswith("주간 한도 96%")


def test_no_ping_and_revive_costs_no_window(app, monkeypatch):
    shots = []
    monkeypatch.setattr(cooldown_ping, "send_ping", lambda c: shots.append(1) or (True, ""))
    monkeypatch.setattr(cooldown_ping, "should_ping_now", lambda *a: True)
    app._show(parse(none()))
    app._missed_dt = None
    app._ping_tick()
    app.send_ping_now()
    assert not shots and not app._ping_busy and app._missed_dt is None
    assert app._five_open()


def test_layout_waits_for_dino_and_drag(app):
    app._dino_board = object()
    app._show(parse(none()))
    assert app.built == []
    app._dino_board = None
    app._sync_layout()
    assert app.built == [True]


def test_long_model_name_rebuilds_the_bar(app):
    app.skin.fit = lambda u: u is not None and any(len(s.label) > 8 for s in u.scoped)
    app._show(parse(raw(five=10.0)))
    assert app.built == []
    app.last_usage.scoped = [Limit("Claude Opus", 5.0, None)]
    app._dragging = True
    app._sync_layout()
    assert app.built == []                                   # 끄는 동안은 미룬다
    app._dragging = False
    app._sync_layout()
    assert app.built == [False]


def test_unsure_is_not_pushed(app):
    import cooldown_app as m

    app._push_busy = False
    app.push_cfg = None
    u = run([raw(five=None, limits=False)])
    m.App._start_push(app, u)  # 설정을 보기도 전에 돌아온다
    assert not app._push_busy


def test_main_screen_hides_starter_tab(app, monkeypatch):
    import cooldown_app as m
    import cooldown_main

    monkeypatch.setattr(cooldown_main.cooldown_api, "available", lambda: False)
    scr = cooldown_main.MainScreen(app, m)
    assert "ping" in scr._tab_keys()
    app._show(parse(none()))
    assert "ping" not in scr._tab_keys()
