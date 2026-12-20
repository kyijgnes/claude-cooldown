"""메인 화면 정리(12-20): 쓴 곳이 늘어도 창이 안 커진다 · 안쪽 탭까지 재기 · [⋯] 에 모은 팩 일.
진짜 App 은 안 띄운다. 그리기 메서드만 빈 껍데기로 부른다. 자료는 전부 지어낸 값."""
import tkinter as tk
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from test_motions import tkroot  # noqa: F401

import cooldown_api  # noqa: E402
import cooldown_app as m  # noqa: E402
import cooldown_main  # noqa: E402

NOW = datetime.now()


def _rows(n):
    return [{"_at": NOW, "who": f"시험 프로그램 {i}" + " 긴 이름" * (12 if i == 1 else 0), "usd": 1 + i / 100}
            for i in range(n)]


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "STATE_PATH", str(tmp_path / "state.json"))
    a = m.App.__new__(m.App)
    a.last_usage = None
    a.state = m.load_state()
    a._stats_period, a._api_view = m.STATS_TABS[0], m.API_TABS[0]
    return a


def _texts(w):
    out = [w.cget("text")] if isinstance(w, (tk.Label, tk.Button)) else []
    for c in w.winfo_children():
        out += _texts(c)
    return out


def _api(app, root, monkeypatch, n, view):
    monkeypatch.setattr(m.cooldown_api, "read_rows", lambda: _rows(n))
    app._api_view = view
    wrap = tk.Frame(root)
    wrap.pack()
    app._api_body(wrap, cooldown_main.INNER, lambda: None)
    root.update_idletasks()
    return wrap


def test_who_list_stops_growing(app, tkroot, monkeypatch):  # noqa: F811
    high = {n: _api(app, tkroot, monkeypatch, n, "쓴 곳").winfo_reqheight() for n in (3, m.API_ROWS, 30, 200)}
    assert high[3] < high[m.API_ROWS] >= high[30] - 12
    assert high[30] == high[200]


def test_who_list_keeps_everyone_in_order(app, tkroot, monkeypatch):  # noqa: F811
    got = [t for t in _texts(_api(app, tkroot, monkeypatch, 30, "쓴 곳")) if t.startswith("시험 프로그램")]
    assert len(got) == 30 and got[0].startswith("시험 프로그램 29 ")
    assert sum("…" in t for t in got) == 1  # 긴 이름만 줄고 건수는 남는다
    assert all(t.endswith("· 1건") for t in got)


def test_money_view_has_no_who(app, tkroot, monkeypatch):  # noqa: F811
    got = _texts(_api(app, tkroot, monkeypatch, 5, "요금"))
    assert "쓴 돈" in got and not any(t.startswith("시험 프로그램") for t in got)


def test_no_record_this_month(app, tkroot, monkeypatch):  # noqa: F811
    old = [{"_at": NOW - timedelta(days=40), "who": "가", "usd": 1}]
    monkeypatch.setattr(m.cooldown_api, "read_rows", lambda: old)
    for view in m.API_TABS:
        app._api_view = view
        app._api_body(tk.Frame(tkroot), cooldown_main.INNER, lambda: None)


def test_measure_covers_every_inner_tab(app, monkeypatch):
    seen = []
    scr = cooldown_main.MainScreen(app, m)
    monkeypatch.setattr(cooldown_api, "available", lambda: True)
    scr.top = SimpleNamespace(update_idletasks=lambda: None)
    tall = {("api", "쓴 곳"): 500}

    def draw(banners):
        now = {"stats": app._stats_period, "api": app._api_view}.get(scr.tab)
        seen.append((scr.tab, now))
        return SimpleNamespace(winfo_reqheight=lambda: tall.get((scr.tab, now), 100))

    scr._draw_body = draw
    app._stats_period, app._api_view = "달별", "쓴 곳"
    assert scr._measure() == 500 + cooldown_main.TOP_PAD + cooldown_main.BOT_PAD
    assert {("stats", n) for n in m.STATS_TABS} | {("api", n) for n in m.API_TABS} <= set(seen)
    assert (app._stats_period, app._api_view) == ("달별", "쓴 곳")  # 재고 나면 보던 탭 그대로


def test_five_hour_tab_only_with_records(app, tkroot, monkeypatch):  # noqa: F811
    import cooldown_stats

    def names(five):
        rows = [cooldown_stats.Sample(NOW - timedelta(minutes=30 * i), five, 50 - i,
                                      int(NOW.timestamp()) + 3600 if five else None,
                                      int(NOW.timestamp()) + 86400) for i in range(5, 0, -1)]
        monkeypatch.setattr(m.cooldown_stats, "read_samples", lambda: rows)
        wrap = tk.Frame(tkroot)
        app._stats_body(wrap, cooldown_main.INNER, lambda: None)
        return [t for t in _texts(wrap) if t in m.STATS_TABS]

    assert names(20.0) == list(m.STATS_TABS)
    assert names(None) == [n for n in m.STATS_TABS if n != "5시간"]


def _menu(menu):
    return [menu.entrycget(i, "label") for i in range(menu.index("end") + 1) if menu.type(i) != "separator"]


def test_pack_jobs_live_in_more_menu(app, tkroot):  # noqa: F811
    scr = cooldown_main.MainScreen(app, m)
    scr.top = tkroot
    jobs = ["캐릭터팩 넣기", "캐릭터팩 내보내기", "폰으로 보낼 팩 만들기"]
    assert _menu(scr._pack_menu(["가"])) == jobs
    menu = scr._pack_menu(["가", "나"])
    assert _menu(menu) == jobs
    sub = [menu.nametowidget(menu.entrycget(i, "menu")) for i in (1, 2)]
    assert _menu(sub[0]) == ["가", "나"] and _menu(sub[1]) == ["전부 (2명)", "가", "나"]
    scr._phone_busy = True
    assert scr._pack_menu(["가"]).entrycget(2, "state") == "disabled"


@pytest.mark.parametrize("chars, shown, hidden", [
    ([], "캐릭터팩 넣기", "⋯"), (["가", "나"], "⋯", "캐릭터팩 넣기"),
    ([f"이름이 긴 캐릭터 {i}" for i in range(6)], "클로디 ▼", "이름이 긴 캐릭터 3")])
def test_buddy_row(app, tkroot, chars, shown, hidden):  # noqa: F811
    scr = cooldown_main.MainScreen(app, m)
    box = tk.Frame(tkroot)
    scr._buddy_row(box, chars, None)
    got = _texts(box)
    assert shown in got and hidden not in got
    tkroot.update_idletasks()
    assert box.winfo_reqwidth() <= cooldown_main.INNER - 60


def test_button_shows_hover_unless_disabled(app, tkroot):  # noqa: F811
    top = tk.Toplevel(tkroot)  # 숨긴 창에는 이벤트가 안 간다. 거의 투명하게 띄운다
    top.overrideredirect(True)
    top.attributes("-alpha", 0.01)
    b = app._themed_button(top, "저장", lambda: None)
    b.pack()
    top.update()
    plain = b.cget("bg")
    b.event_generate("<Enter>")
    assert b.cget("bg") != plain
    b.event_generate("<Leave>")
    assert b.cget("bg") == plain
    b.config(state="disabled")
    b.event_generate("<Enter>")
    assert b.cget("bg") == plain
    top.destroy()


def test_values_start_on_one_line(app, tkroot):  # noqa: F811
    scr = cooldown_main.MainScreen(app, m)
    box = tk.Frame(tkroot, width=cooldown_main.INNER)
    box.pack()
    xs = []
    for name in ("폰 앱", "최신 버전", "클로드 로그인"):
        row = scr._value(box, name, "값")
        tkroot.update_idletasks()
        xs.append(row.winfo_children()[1].winfo_x())
    assert max(xs) - min(xs) <= 4  # 시험 창의 Label 은 숨은 여백이 남아 있어 조금 어긋날 수 있다
