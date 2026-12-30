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
    app._stats_period, app._api_view = "주별", "쓴 곳"
    assert scr._measure() == 500 + cooldown_main.TOP_PAD + cooldown_main.BOT_PAD
    assert {("stats", n) for n in m.STATS_TABS} | {("api", n) for n in m.API_TABS} <= set(seen)
    assert (app._stats_period, app._api_view) == ("주별", "쓴 곳")  # 재고 나면 보던 탭 그대로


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
    jobs = ["캐릭터팩 넣기", "캐릭터팩 내보내기", "폰으로 보낼 팩 만들기", "폰으로 자동 보내기 · 꺼짐"]
    assert _menu(scr._pack_menu(["가"])) == jobs
    menu = scr._pack_menu(["가", "나"])
    assert _menu(menu) == jobs
    sub = [menu.nametowidget(menu.entrycget(i, "menu")) for i in (1, 2)]
    assert _menu(sub[0]) == ["가", "나"] and _menu(sub[1]) == ["전부 (2명)", "가", "나"]
    scr._phone_busy = True
    assert scr._pack_menu(["가"]).entrycget(2, "state") == "disabled"


@pytest.mark.parametrize("chars, shown, hidden", [
    ([], "캐릭터팩 넣기", "⋯"), (["가", "나"], "⋯", "캐릭터팩 넣기"),
    ([f"이름이 긴 캐릭터 {i}" for i in range(6)], "이름이 긴 캐릭터 0 ▼", "이름이 긴 캐릭터 3")])
def test_buddy_row(app, tkroot, chars, shown, hidden):  # noqa: F811
    scr = cooldown_main.MainScreen(app, m)
    box = tk.Frame(tkroot)
    scr._buddy_row(box, chars, chars[0] if chars else None)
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
    for name in ("세션 열 폴더", "최신 버전", "클로드 로그인"):
        row = scr._value(box, name, "값")
        tkroot.update_idletasks()
        xs.append(row.winfo_children()[1].winfo_x())
    assert max(xs) - min(xs) <= 4  # 시험 창의 Label 은 숨은 여백이 남아 있어 조금 어긋날 수 있다


def test_long_folder_keeps_its_last_name(app, tkroot):  # noqa: F811
    import tkinter.font as tkfont
    scr = cooldown_main.MainScreen(app, m)
    got = scr._short_path("C:/" + "아주 긴 폴더 이름/" * 8 + "마지막 폴더")
    assert got.startswith("…") and got.endswith("/마지막 폴더")
    assert tkfont.Font(font=(cooldown_main.KR, 10, "bold")).measure(got) <= 200
    assert scr._short_path("C:/work") == "C:/work"


# ---- 12-20 둘째 정리: 불투명도 고르기 뺌 · 달별을 전체로 · 사용 속도를 사용량으로

def _usage(week, hours, five=True):
    from datetime import timezone
    from cooldown_core import Limit, Usage
    now = datetime.now(timezone.utc)
    u = Usage(five=Limit("5시간", 10.0, now + timedelta(hours=3)) if five else Limit("5시간"),
              week=Limit("주간", week, now + timedelta(hours=hours)), scoped=[], fetched_at=now)
    return u


def _usage_texts(app, root, usage):
    app.last_usage, app.last_error = usage, None
    scr = cooldown_main.MainScreen(app, m)
    wrap = tk.Frame(root)
    scr._tab_usage(wrap)
    root.update_idletasks()
    assert wrap.winfo_reqwidth() <= cooldown_main.INNER
    return _texts(wrap)


def test_pace_lives_under_week_limit(app, tkroot):  # noqa: F811
    got = _usage_texts(app, tkroot, _usage(78.0, 84))  # 절반 지났는데 78%: 다 쓰는 때까지 나온다
    assert "많이 빠름" in got and "고르게 쓸 때보다 28%p 더 썼어요" in got
    assert got.index("주간 한도") < got.index("많이 빠름") < got.index("이대로 쓰면")
    assert "하루 이만큼까지" in got and "다 쓰는 때" in got
    assert got.count("78%") == 1 and sum("적정선" in t for t in got) == 2  # 5시간·주간에 하나씩, 또 적지 않는다
    assert sum("초기화 " in t and "때" not in t for t in got) == 2


@pytest.mark.parametrize("week, hours, shown, hidden", [
    (3.0, 164, "하루 이만큼까지", "이대로 쓰면"),   # 창이 막 열림: 앞일은 아직 못 셈
    (88.0, 9, "이대로 쓰면", "하루 이만큼까지"),   # 하루도 안 남음
    (100.0, 84, "다 씀", "이대로 쓰면"),           # 다 썼으면 판정만
    (None, 84, "주간 한도", "이대로 쓰면")])       # 값을 못 받음
def test_pace_lines_only_when_meaningful(app, tkroot, week, hours, shown, hidden):  # noqa: F811
    got = _usage_texts(app, tkroot, _usage(week, hours, five=False))
    assert shown in got and hidden not in got


def test_old_tab_names_open_where_they_went(app, monkeypatch):
    scr = cooldown_main.MainScreen(app, m)
    monkeypatch.setattr(scr, "_build", lambda spot: None)
    for old, new in (("pace", "usage"), ("daily", "stats")):
        scr.tab = "conf"
        scr.open(old)
        assert scr.tab == new
    assert "pace" not in scr._tab_keys()


def test_total_holds_months_and_gap(app, tkroot):  # noqa: F811
    import cooldown_stats
    rows = [cooldown_stats.Sample(NOW - timedelta(hours=h), None, 90 - h % 90, None,
                                  int(NOW.timestamp()) + 86400) for h in range(24 * 20, 0, -1)]
    wrap = tk.Frame(tkroot)
    app._draw_stats(wrap, cooldown_stats.analyze(rows), cooldown_main.INNER, "전체")
    got = _texts(wrap)
    for name in ("달별 사용량", "그동안 쓴 합계", "하루 평균", "못 센 시간 (컴퓨터 꺼짐)"):
        assert got.count(name) == 1
    assert "이번 달" not in got and "지난 달" not in got  # 막대 밑 숫자로 보인다
    chart = next(w for w in wrap.winfo_children() if isinstance(w, tk.Canvas))
    names = [chart.itemcget(i, "text") for i in chart.find_all() if chart.type(i) == "text"]
    assert names[-1].startswith(f"{NOW.month}월 ") and names[-1].endswith("%")


def test_saved_alpha_still_followed(app):
    """고르는 자리는 뺐어도 전에 골라 둔 값은 그대로, 껐다 켜도 남는다."""
    for v in (0.75, 0.88, 0.96, 1.0):
        app.state["alpha"] = v
        m.save_state(app.state)
        app.state = m.load_state()
        assert app._alpha() == v
