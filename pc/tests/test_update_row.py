"""「앱 설정」 맨 윗줄 쿨다운 업데이트(12-21): 상태가 바뀌어도 줄 높이와 자리가 그대로고 스크롤이 없다.
진짜 App 은 안 띄우고 실제 업데이트도 안 돌린다. 상태값만 넣어 메인 화면 창을 거의 투명하게 짓는다."""
import time
import tkinter as tk
from types import SimpleNamespace

import pytest

from test_motions import tkroot  # noqa: F401

import cooldown_app as m  # noqa: E402
import cooldown_main  # noqa: E402

AT = time.mktime((2026, 12, 21, 16, 27, 0, 0, 0, -1))
LONG = "연결 끊김 (ConnectionError)"
# 이름: (앱 값, 글에 있어야 할 말, 단추, 누를 수 있나)
STATES = {
    "확인 전": ({}, "확인 전", "업데이트 확인", True),
    "최신": ({"_latest": "0.77", "_latest_at": AT}, "최신 버전 · 16:27 확인", "업데이트 확인", True),
    "확인 중": ({"_newver_ask": True}, "확인 중", "업데이트 확인", False),
    "한참 뒤 확인": ({"_newver_ask": True, "_newver_ok_at": time.time() + 1800}, "에 확인", "업데이트 확인", False),
    "확인 실패": ({"_latest_fail": True, "_latest_at": AT}, "확인 못 함 · 16:27", "다시 확인", True),
    "파일 준비": ({"_latest": "0.78", "_latest_at": AT, "_latest_pending": True}, "0.78 파일 준비 중",
              "업데이트 확인", True),
    "새 버전": ({"_new_version": "0.78", "_latest": "0.78", "_latest_at": AT}, "새 버전 0.78", "지금 업데이트", True),
    "막 알아냄": ({"_latest": "0.78", "_latest_at": AT}, "새 버전 0.78", "지금 업데이트", True),
    "받는 중": ({"_new_version": "0.78", "_selfupd_state": "받는 중"}, "0.78 받는 중", "지금 업데이트", False),
    "받아 둠": ({"_new_version": "0.78", "_selfupd_state": "받아 둠"}, "새 버전 0.78 · 받아 둠", "지금 업데이트", True),
    "누른 직후": ({"_new_version": "0.78", "_selfupd_state": "받아 둠", "_selfupd_now": True},
              "0.78 업데이트 준비 중", "지금 업데이트", False),
    "누르고 한참": ({"_new_version": "0.78", "_selfupd_now": True, "_newver_ask": True,
                "_newver_ok_at": time.time() + 1800}, "에 업데이트", "지금 업데이트", False),
    "바꿔 켜는 중": ({"_new_version": "0.78", "_selfupd_state": "바꿔 켜는 중"}, "0.78 바꿔 켜는 중",
                "지금 업데이트", False),
    "받기 실패": ({"_new_version": "0.78", "_selfupd_state": "받기 실패", "_selfupd_why": LONG},
              "받기 실패 · 연결 끊김", "다시 시도", True),
    "켜기 실패": ({"_new_version": "0.78", "_selfupd_state": "바꿔 켜기 실패", "_selfupd_why": "새 것이 끝남 -1073741819"},
              "바꿔 켜기 실패 · 켜지다 꺼짐", "다시 시도", True),
}
PLAIN = {"_new_version": None, "_latest": None, "_latest_at": 0.0, "_latest_fail": False, "_latest_pending": False,
         "_newver_ask": False, "_newver_ok_at": 0.0, "_selfupd_state": "", "_selfupd_why": "", "_selfupd_now": False}


@pytest.fixture
def scr(tkroot, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(m, "STATE_PATH", str(tmp_path / "state.json"))
    monkeypatch.setattr(m, "autostart_enabled", lambda: True)
    monkeypatch.setattr(cooldown_main.cooldown_newver, "current", lambda: "0.77")
    monkeypatch.setattr(cooldown_main.cooldown_selfupdate, "can_self_update", lambda: True)
    monkeypatch.setattr(tk.Toplevel, "focus_force", lambda self: None)
    monkeypatch.setattr(tk.Toplevel, "deiconify", lambda self: (self.attributes("-alpha", 0.01), self.wm_deiconify()))
    a = m.App.__new__(m.App)
    a.root, a.state, a.last_usage, a.last_error = tkroot, m.load_state(), None, None
    a.applied_theme, a._panels, a._autostart_locked = "dark", [], False
    a.state["no_five"] = True
    a.skin = SimpleNamespace(key="x")
    a.ping_cfg, a.push_cfg, a.remote_cfg, a.push_error, a.remote_error = {}, {}, {}, "", ""
    a._ping_busy, a._missed_dt, a._ping_fail, a._login_state, a._revive_busy = False, None, None, None, False
    a._update_pending, a._update_busy, a._relogin_item = None, False, False
    a._login_gone, a._login_short = lambda: False, lambda: ""
    a.did = []
    a.check_now = lambda: (a.did.append("check"), setattr(a, "_newver_ask", True))
    a.update_now = lambda: (a.did.append("update"), setattr(a, "_selfupd_now", True))
    a._bind_panel_drag = lambda *x: None
    s = cooldown_main.MainScreen(a, m)
    monkeypatch.setattr(s, "_tabs", lambda: [("usage", "사용량"), ("phone", "폰·원격"), ("conf", "앱 설정")])
    put(s, "확인 전")
    s.open("conf")
    tkroot.update()
    yield s
    s.close()


def put(s, name):
    for k, v in {**PLAIN, **(STATES[name][0] if isinstance(name, str) else name)}.items():
        setattr(s.app, k, v)


def look(s):
    """(업데이트 줄 글, 단추, 본문에 있는 모든 것의 자리)."""
    s.top.update()
    said, box, _room = s._upd
    wrap = s._inner.winfo_children()[0]
    spots = [(w.winfo_y(), w.winfo_height()) for w in wrap.winfo_children()]
    return said, box.winfo_children()[0], (s._banner_box.winfo_children(), box.winfo_geometry(), spots,
                                           s.top.winfo_height())


def no_scroll(s):
    return s._inner.winfo_reqheight() <= s._canvas.winfo_height() and not s._bar.winfo_ismapped()


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_every_state_keeps_the_place(scr, theme):
    from skins.base import set_palette
    set_palette(theme)
    try:
        first = None
        for draw in (scr._paint_update, scr._render):  # 그 줄만 고칠 때와 통째로 다시 그릴 때
            for name, (_v, text, button, on) in STATES.items():
                put(scr, name)
                draw()
                said, b, spots = look(scr)
                assert text in said.cget("text") and "…" not in said.cget("text"), name
                assert (b.cget("text"), b.cget("state") == "normal") == (button, on), name
                assert said.winfo_reqwidth() <= said.winfo_width(), name  # 안 잘린다
                assert b.winfo_reqwidth() <= b.winfo_width(), name
                first = first or spots
                assert spots == first and spots[0] == [], name
                assert no_scroll(scr), name
    finally:
        set_palette("dark")


def test_update_row_is_first_and_said_once(scr):
    put(scr, "받는 중")
    scr._render()
    said, _b, _s = look(scr)
    wrap = scr._inner.winfo_children()[0]
    assert said.master is wrap.winfo_children()[0]

    def texts(w):
        return ([w.cget("text")] if isinstance(w, (tk.Label, tk.Button)) else []) + [
            t for c in w.winfo_children() for t in texts(c)]
    got = texts(wrap)
    assert sum("0.78" in t for t in got) == 1 and "최신 버전" not in got and "쿨다운 다시 시작" in got


@pytest.mark.parametrize("why, said", [
    (LONG, "연결 끊김"), ("크기 다름 (123456789 / 987654321)", "파일 깨짐"), ("sha256 다름", "파일 깨짐"),
    ("zip 안 이름이 이상함", "파일 깨짐"), ("풀기 실패 BadZipFile", "압축 풀기 실패"), ("풀었는데 exe 없음", "압축 풀기 실패"),
    ("릴리스에 zip 없음", "파일 없음"), ("못 띄움 [WinError 2] 지정된 파일을 찾을 수 없습니다", "안 켜짐"),
    ("새 것이 안 뜸", "안 켜짐"), ("새 것이 끝남 1", "켜지다 꺼짐"), ("HTTP 404", "HTTP 404")])
def test_failure_reason_fits(scr, why, said):
    for st in ("받기 실패", "바꿔 켜기 실패"):
        put(scr, {"_new_version": "0.78", "_selfupd_state": st, "_selfupd_why": why})
        scr._paint_update()
        lbl, _b, _s = look(scr)
        assert lbl.cget("text") == f"{st} · {said}" and lbl.winfo_reqwidth() <= lbl.winfo_width()


def test_unknown_long_reason_and_long_version_fit(scr):
    put(scr, {"_new_version": "10.128", "_selfupd_state": "바꿔 켜기 실패", "_selfupd_why": "처음 보는 까닭 " * 9})
    scr._paint_update()
    lbl, _b, _s = look(scr)
    assert lbl.cget("text").endswith("…") and lbl.winfo_reqwidth() <= lbl.winfo_width()
    for st in ("받아 둠", "바꿔 켜는 중"):
        put(scr, {"_new_version": "10.128", "_selfupd_state": st})
        scr._paint_update()
        assert "…" not in look(scr)[0].cget("text")


def press(s):
    b = look(s)[1]
    b.event_generate("<Enter>")
    b.event_generate("<ButtonPress-1>", x=5, y=5)
    b.event_generate("<ButtonRelease-1>", x=5, y=5)
    s.top.update()


def test_check_turns_into_update_without_double_press(scr, monkeypatch):
    clock = SimpleNamespace(t=100.0)
    monkeypatch.setattr(cooldown_main.time, "monotonic", lambda: clock.t)
    put(scr, "최신")
    scr._paint_update()
    press(scr)
    assert scr.app.did == ["check"] and look(scr)[0].cget("text") == "확인 중"  # 누르자마자 보인다
    press(scr)
    assert scr.app.did == ["check"]
    put(scr, "새 버전")
    scr._paint_update()
    for _ in range(6):  # [업데이트 확인] 을 두드리던 손이 이어져도 안 시작한다
        clock.t += 0.3
        press(scr)
    assert scr.app.did == ["check"]
    clock.t += cooldown_main.UPD_HOLD + 0.1
    press(scr)
    assert scr.app.did == ["check", "update"] and look(scr)[1].cget("state") == "disabled"
    press(scr)
    assert scr.app.did == ["check", "update"]


def test_coming_from_another_tab_can_press_at_once(scr):
    put(scr, "새 버전")
    scr._go("usage")
    scr._go("conf")
    press(scr)
    assert scr.app.did == ["update"]


def test_other_tabs_mark_the_tab_name_only(scr):
    scr._go("phone")
    scr.top.update()
    before = [w.winfo_geometry() for w in scr._inner.winfo_children()] + [scr._canvas.winfo_height()]
    assert not scr._badge.winfo_ismapped()
    put(scr, "새 버전")
    scr._render()
    scr.top.update()
    assert scr._badge.winfo_ismapped() and scr._banner_box.winfo_children() == []
    assert [w.winfo_geometry() for w in scr._inner.winfo_children()] + [scr._canvas.winfo_height()] == before
    lbl = scr._nav["conf"][2]
    assert lbl.winfo_x() + lbl.winfo_reqwidth() <= scr._badge.winfo_x() + 13  # 이름과 안 겹친다(13 은 이름의 오른쪽 여백)
    scr._badge.event_generate("<Button-1>")
    scr.top.update()
    assert scr.tab == "conf" and not scr._badge.winfo_ismapped()


def test_watch_repaints_only_that_row(scr, monkeypatch):
    drawn = []
    real = scr._draw_body
    monkeypatch.setattr(scr, "_draw_body", lambda banners: drawn.append(1) or real(banners))
    scr._sig = scr._signature()
    put(scr, "새 버전")
    scr._watch()
    assert not drawn and look(scr)[0].cget("text") == "새 버전 0.78"


def test_source_run_opens_the_page(scr, monkeypatch):
    monkeypatch.setattr(cooldown_main.cooldown_selfupdate, "can_self_update", lambda: False)
    put(scr, "새 버전")
    scr._render()
    assert look(scr)[1].cget("text") == "받기"


def test_other_banners_stay(scr):
    """클로드 새 버전 띠는 그대로 서고, 그래도 앱 설정이 안 넘친다."""
    scr.app._update_pending = SimpleNamespace(target="1.2.3")
    scr.app.apply_update = lambda: None
    put(scr, "새 버전")
    scr._render()
    scr.top.update()
    assert len(scr._banner_box.winfo_children()) == 2  # 위 여백 + 띠 하나
    assert no_scroll(scr)
