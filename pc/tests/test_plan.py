"""요금제를 올린 계정: 알아채기(`cooldown_plan`)·기록 환산(`cooldown_stats.rescale`)·화면.
자료는 전부 지어낸 값이다. 진짜 App 은 띄우지 않는다."""
import json
import os
import tkinter as tk
from datetime import date, datetime, timedelta

import pytest

from test_motions import tkroot  # noqa: F401

import cooldown_app as m  # noqa: E402
import cooldown_main  # noqa: E402
import cooldown_plan as cp  # noqa: E402
import cooldown_stats as st  # noqa: E402
import skins  # noqa: E402
from cooldown_core import Limit, Usage  # noqa: E402

T0 = datetime(2026, 3, 2, 9, 0)
UP = T0 + timedelta(days=3)
RESET = int((T0 + timedelta(days=7)).timestamp())
MAX, ULTRA = "default_claude_max_5x", "default_claude_max_20x"
PLAN = cp.Plan("울트라", "맥스", 2.0, int(UP.timestamp()))


def acct(name=None, tier=MAX, kind="claude_max", uid="u1"):
    return {"oauthAccount": {"planDisplayName": name, "organizationType": kind,
                             "organizationRateLimitTier": tier, "accountUuid": uid,
                             "emailAddress": "someone@example.com"}}


def put(path, data, at=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    if at is not None:
        os.utime(path, (at, at))


def s(days, week, five=10.0, reset=RESET):
    return st.Sample(T0 + timedelta(days=days), five, week, None, reset)


def history():
    """맥스로 60% → 올리면서 0% → 울트라로 40%, 하루 뒤 5시간 한도 사라짐 → 나중에 또 0% 로 떨어짐."""
    return [s(0, 0), s(1, 30), s(2, 60), s(3, 0), s(3.5, 10), s(4, 20, None), s(5, 40, None), s(6, 0, None)]


# ---------------------------------------------------------------- 읽기
@pytest.mark.parametrize("args, want", [
    (("Ultra", "claude_max", ULTRA), "ultra"),
    (("Ultra", "claude_max", MAX), "ultra"),          # 등급이 낡아도 이름이 먼저다
    ((None, "claude_max", ULTRA), "ultra"),           # 옛 Max 20x = 울트라
    ((None, "claude_max", MAX), "max"),
    ((None, "claude_pro", "default_claude_ai"), "pro"),
    ((None, "claude_max", "모르는 등급"), None),
    ((None, "claude_team", MAX), None),
    ((None, None, None), None)])
def test_key(args, want):
    assert cp._key(*args) == want


def test_read_and_fallback(tmp_path):
    home, folder = str(tmp_path), str(tmp_path / ".claude")
    assert cp.read(home, folder) == (None, None)
    put(os.path.join(folder, ".credentials.json"),
        {"claudeAiOauth": {"subscriptionType": "max", "rateLimitTier": MAX, "accessToken": "x"}})
    assert cp.read(home, folder) == ("max", None)
    put(os.path.join(home, ".claude.json"), acct("Ultra", ULTRA))
    key, who = cp.read(home, folder)
    assert key == "ultra" and who and "u1" not in who
    with open(os.path.join(home, ".claude.json"), "w", encoding="utf-8") as f:
        f.write("{깨짐")
    assert cp.read(home, folder)[0] == "max"


# ---------------------------------------------------------------- 판정
def test_upgrade_seen_from_old_copies(tmp_path):
    home, folder = str(tmp_path), str(tmp_path / ".claude")
    now = (T0 + timedelta(days=6.5)).timestamp()
    put(os.path.join(home, ".claude.json"), acct("Ultra", ULTRA))
    put(os.path.join(home, ".claude.json.backup"), acct("Ultra", ULTRA), now - 60)
    put(os.path.join(folder, "backups", ".claude.json.backup.1"), acct(), T0.timestamp())
    put(os.path.join(folder, "backups", ".claude.json.backup.2"), acct(kind="claude_pro", uid="남"), now - 90)
    saved = cp.update(None, *cp.read(home, folder), cp.past(home, folder), history, now)
    assert cp.plan(saved) == PLAN
    assert "example" not in json.dumps(saved)
    assert cp.plan(json.loads(json.dumps(saved))) == PLAN  # 설정 파일을 거쳐도 같다


def test_upgrade_while_watching():
    old = {"now": "max", "seen": int((T0 + timedelta(days=2)).timestamp()), "who": "a"}
    got = cp.update(old, "ultra", "a", samples=history, now=(T0 + timedelta(days=3.1)).timestamp())
    assert cp.plan(got) == PLAN
    later = cp.update(got, "ultra", "a", samples=history, now=(T0 + timedelta(days=30)).timestamp())
    assert cp.plan(later) == PLAN                       # 그 뒤로는 안 흔들린다
    assert cp.update(got, None, None) == got            # 못 읽으면 그대로


def test_changed_at_ignores_later_drop_and_needs_trace():
    lo, hi = T0.timestamp(), (T0 + timedelta(days=6.5)).timestamp()
    assert cp.changed_at(history(), lo, hi) == PLAN.since
    calm = [s(0, 5), s(1, 10), s(2, 20)]
    assert cp.changed_at(calm, lo, hi) == int(hi)
    rolled = [s(0, 50), s(1, 0, reset=RESET + 7 * 86400)]  # 제때 초기화된 것은 흔적이 아니다
    assert cp.changed_at(rolled, lo, hi) == int(hi)


@pytest.mark.parametrize("saved, key, who", [
    (None, "max", "a"), (None, "ultra", "a"), (None, None, None),
    ({"now": "ultra", "who": "a", "seen": 1}, "ultra", "a"),   # 이름만 바뀐 Max 20x
    ({"now": "ultra", "who": "a", "seen": 1}, "max", "a"),     # 내림
    ({"now": "max", "who": "a", "seen": 1}, "ultra", "b")])    # 다른 계정으로 로그인
def test_no_plan(saved, key, who):
    assert cp.plan(cp.update(saved, key, who, samples=history)) is None


@pytest.mark.parametrize("bad", [None, [], "x", {}, {"now": "max"}, {"now": "ultra", "base": "?", "since": 1},
                                 {"now": "ultra", "base": "max", "since": "어제"}])
def test_odd_state(bad):
    assert cp.plan(bad) is None


def test_downgrade_clears():
    got = cp.update({"now": "ultra", "base": "max", "since": 5, "who": "a", "seen": 1}, "max", "a")
    assert cp.plan(got) is None and "base" not in got


# ---------------------------------------------------------------- 기록 환산
def test_history_in_old_plan_units():
    today = date(2026, 3, 8)
    plain = st.analyze(history(), today=today)
    same = st.analyze(st.rescale(history(), None), today=today)
    assert same == plain and plain.total == 100       # 60 + 40
    up = st.analyze(st.rescale(history(), PLAN), today=today)
    assert up.total == 60 + 40 * 2
    assert dict(up.days)[date(2026, 3, 3)] == 30 and dict(up.days)[date(2026, 3, 7)] == 40


# ---------------------------------------------------------------- 화면
def usage(week, gone=True):
    now = datetime.now().astimezone()
    return Usage(five=Limit("5시간") if gone else Limit("5시간", 100.0, now + timedelta(hours=4, minutes=59)),
                 week=Limit("주간", week, now + timedelta(hours=23, minutes=59, seconds=50)), no_five=gone)


def build(root, key, plan, gone=True, week=100.0, h=48):
    skin = skins.make(key)
    skin.no_five, skin.plan = gone, plan
    f = tk.Frame(root)
    f.place(x=0, y=0)
    skin.build(f)
    skin.show(usage(week, gone), "03:07")
    root.update_idletasks()
    return skin, f


def words(w):
    out = [w.cget("text")] if isinstance(w, (tk.Label, tk.Button)) else []
    if isinstance(w, tk.Canvas):
        out += [w.itemcget(i, "text") for i in w.find_all() if w.type(i) == "text"]
    for c in w.winfo_children():
        out += words(c)
    return [x for x in out if x]


def colors(w):
    out = set()
    if isinstance(w, tk.Canvas):
        out = {w.itemcget(i, "fill") for i in w.find_all()
               if w.type(i) == "rectangle" and w.itemcget(i, "state") != "hidden"}
    for c in w.winfo_children():
        out |= colors(c)
    return out


KEYS = ["card", "arc", "table", "slim", "mini"]


@pytest.mark.parametrize("gone", [True, False])
@pytest.mark.parametrize("key", KEYS)
def test_skin_says_old_plan(tkroot, key, gone):  # noqa: F811
    _, f = build(tkroot, key, PLAN, gone, 60.0)
    assert ("120%" if key == "table" else "맥스 120%") in words(f)
    _, f = build(tkroot, key, None, gone, 60.0)
    assert not any("맥스" in x or "120%" in x for x in words(f))
    assert not colors(f) & {skins.base.P.plus, skins.base.P.plus_gauge}


@pytest.mark.parametrize("key", ["card", "table", "slim", "mini"])
def test_blue_only_past_old_limit(tkroot, key):  # noqa: F811
    assert skins.base.P.plus not in colors(build(tkroot, key, PLAN, week=49.0)[1])
    assert skins.base.P.plus in colors(build(tkroot, key, PLAN, week=60.0)[1])


@pytest.mark.parametrize("gone", [True, False])
@pytest.mark.parametrize("zoom", skins.base.ZOOMS)
def test_card_longest_fits(tkroot, zoom, gone):  # noqa: F811
    skins.base.set_zoom(zoom)
    try:
        skin, _ = build(tkroot, "card", PLAN, gone)
        w = skin.week
        assert w.value.winfo_reqwidth() + w.plus.winfo_reqwidth() + w.left.winfo_reqwidth() + 6 <= w.inner
    finally:
        skins.base.set_zoom(1.0)


@pytest.mark.parametrize("gone", [True, False])
@pytest.mark.parametrize("key", ["slim", "mini"])
def test_bar_longest_fits(tkroot, key, gone):  # noqa: F811
    skin, _ = build(tkroot, key, PLAN, gone)
    c, w = skin.c, skin.week
    plus = c.bbox(w.plus)
    assert c.bbox(w.value)[2] <= plus[0] + 2 and plus[2] <= w.x + w.w + 2
    if key == "slim":
        assert c.itemcget(w.left, "text") == usage(1).week.left and plus[2] < c.bbox(w.left)[0]


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "STATE_PATH", str(tmp_path / "state.json"))
    a = m.App.__new__(m.App)
    a.last_usage, a.last_error = usage(60.0), None
    a.state = m.load_state()
    a.refresh_now = lambda: None
    a._stats_period = "일별"
    a._themed_button = lambda parent, text, fn, width=0, primary=False: tk.Button(parent, text=text)
    return a


def test_app_remembers(app, monkeypatch):
    monkeypatch.setattr(cp, "read", lambda: ("ultra", "a"))
    monkeypatch.setattr(cp, "past", lambda: [(T0.timestamp(), "max", "a")])
    monkeypatch.setattr(st, "read_samples", history)
    assert app.plan is None
    app._plan_check()
    assert app.plan == PLAN
    app.state = m.load_state()
    assert app.plan == PLAN

    def boom():
        raise OSError
    monkeypatch.setattr(cp, "read", boom)
    app._plan_check()                                     # 못 읽어도 조용히 그대로
    assert app.plan == PLAN


@pytest.mark.parametrize("on", [True, False])
def test_main_screen(app, tkroot, monkeypatch, on):  # noqa: F811
    now = datetime.now()
    up = now - timedelta(days=4)
    end = int((now + timedelta(days=1)).timestamp())
    rows = [st.Sample(now - timedelta(days=d), None, w, None, end) for d, w in ((6, 0), (5, 30), (4, 0), (2, 40), (1, 90))]
    monkeypatch.setattr(st, "read_samples", lambda: rows)
    if on:
        app.state["plan"] = {"now": "ultra", "base": "max", "since": int(up.timestamp()) - 1, "who": "a"}
    scr = cooldown_main.MainScreen(app, m)
    f = tk.Frame(tkroot)
    scr._tab_usage(f)
    assert ("맥스 120%" in words(f)) is on
    for name in m.STATS_TABS:
        app._stats_period = name
        g = tk.Frame(tkroot)
        app._stats_body(g, cooldown_main.INNER, lambda: None)
        got = words(g)
        assert any("부터 울트라" in x for x in got) is on
        assert (skins.base.P.plus in colors(g)) is (on and name == "주별")
        if name == "일별":
            assert ("울트라" in got) is on
        if name == "전체":
            assert ("210%" if on else "120%") in got  # 30 + 90 (×2)
