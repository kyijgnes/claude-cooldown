"""모델별 글자 띄우는 주기: 앱 설정에 남고, 쓰이는 모양(넓은 바 + 캐릭터)에서만 고르는 줄이 보인다 (12-16)."""
import json
import tkinter as tk
from types import SimpleNamespace

import pytest

from test_motions import CHAR, tkroot  # noqa: F401
from test_slim_quiet import packdir  # noqa: F401

import cooldown_app  # noqa: E402
import cooldown_main  # noqa: E402
import skins  # noqa: E402
from cooldown_app import App, Label  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(cooldown_app, "STATE_PATH", str(tmp_path / "state.json"))
    a = App.__new__(App)                                   # 창·스레드 없이 설정만
    a.last_usage = None
    a.state = cooldown_app.load_state()
    a.replayed = 0
    a._replay = lambda: setattr(a, "replayed", a.replayed + 1)
    return a


def test_default_is_one_minute(app):
    assert app._scoped_every() == 60


def test_saved_and_applied(app, tkroot, packdir):  # noqa: F811
    app.skin = skins.make("slim")
    app.skin.build(tk.Frame(tkroot))
    app.set_scoped_every(300)
    assert app.skin.scoped_every == 300 and app.replayed == 1
    app.state = cooldown_app.load_state()                  # 다시 켠 셈
    assert app._scoped_every() == 300


@pytest.mark.parametrize("bad", [None, "60", 7, True, False, [60], {}])
def test_odd_value_falls_back(app, bad):
    with open(cooldown_app.STATE_PATH, "w", encoding="utf-8") as f:
        json.dump({"scoped_every": bad}, f)
    app.state = cooldown_app.load_state()
    assert app._scoped_every() == 60


def _labels(w):
    out = [w.cget("text")] if isinstance(w, tk.Label) else []
    for c in w.winfo_children():
        out += _labels(c)
    return out


@pytest.mark.parametrize("key, name, gone, shown", [
    ("slim", CHAR, False, True), ("slim", CHAR, True, False), ("slim", None, False, False),
    ("mini", CHAR, False, False), ("card", CHAR, False, False)])
def test_row_only_where_used(app, tkroot, packdir, monkeypatch, key, name, gone, shown):  # noqa: F811
    packdir["name"] = name
    monkeypatch.setattr(cooldown_main.cooldown_pack, "characters", lambda *a: [CHAR])
    app.skin = skins.make(key)
    assert app.skin.key == key
    app.skin.no_five = gone                                # 5시간 한도가 없으면 늘 떠서 고를 것이 없다
    app.state["scoped_every"] = 300
    app.skin.build(tk.Frame(tkroot))
    app._themed_button = lambda parent, text, fn, width=0, primary=False: tk.Button(parent, text=text)
    main = cooldown_main.MainScreen(app, SimpleNamespace(Label=Label))
    wrap = tk.Frame(tkroot)
    main._tab_look(wrap)
    got = _labels(wrap)
    assert (Label.SCOPED_EVERY in got) is shown
    assert ("안 띄움" in got) is shown
    assert app._scoped_every() == 300                      # 고르는 줄이 없어도 골라 둔 값은 남는다
