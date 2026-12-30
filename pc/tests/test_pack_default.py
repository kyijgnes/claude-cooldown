"""캐릭터팩이 먼저 (12-28 사용자). 프로그램에 든 기본 캐릭터는 `test_builtin` 이 본다(여기서는 없는 것으로 둔다).
다섯 디자인 · 고르는 칸 · 위젯 모양 작은 그림 · 팩 넣기와 빼기. 팩 폴더는 conftest 가 준 임시 폴더."""
import os
import shutil
import time
import tkinter as tk
from types import SimpleNamespace

import pytest

from test_motions import _png, tkroot  # noqa: F401

import cooldown_app as m  # noqa: E402
import cooldown_main  # noqa: E402
import cooldown_pack as pack  # noqa: E402
import skins  # noqa: E402
from skins import thumbs  # noqa: E402
from skins.buddy import Buddy  # noqa: E402
from skins.claudi import Claudi  # noqa: E402

KEYS = [c.key for c in skins.SKINS]
WIDE = ("서기", "걷기", "헤롱", "빙글", "꽈당")  # 옆으로 눕거나 도는 효과까지


def put(name, root=pack.PACK_DIR):
    for motion in ("서기", "걷기"):
        _png(os.path.join(root, name, motion, "1.png"), (90, 120, 200, 255), size=(40, 40))


def gone(path):
    """시험이 만든 것을 지운다. 백신이나 색인이 막 만든 파일을 잠깐 붙들면(WinError 32) 조금 뒤 다시 한다."""
    for wait in (0.05, 0.2, 0.5, 1.0, 2.0, None):
        try:
            shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
            return
        except FileNotFoundError:
            if not os.path.exists(path):
                return
        except PermissionError:
            if wait is None:
                raise
        time.sleep(wait or 0)


def drop(name):
    gone(os.path.join(pack.PACK_DIR, name))


@pytest.fixture
def packs():
    root = pack.PACK_DIR
    assert "cooldown_pack_test_" in root  # 사용자 팩이 아니다

    def clear():
        for n in os.listdir(root):
            p = os.path.join(root, n)
            gone(p)

    clear()
    yield root
    clear()


def who(tkroot, key):  # noqa: F811
    """그 디자인을 지어 지금 서 있는 것의 이름."""
    top = tk.Toplevel(tkroot)
    top.withdraw()
    try:
        skin = skins.make(key)
        skin.build(top)
        ch = skin.claudi
        assert isinstance(ch, (Buddy, Claudi))
        return ch.name if isinstance(ch, Buddy) else pack.CLAUDI
    finally:
        top.destroy()


# ------------------------------------------------ 누가 서나
@pytest.mark.parametrize("key", KEYS)
def test_who_stands(tkroot, packs, key):  # noqa: F811
    assert who(tkroot, key) == pack.CLAUDI          # 팩 없음
    pack.set_active(None)
    put("나비")
    assert who(tkroot, key) == "나비"               # 클로디로 저장돼 있어도 넣자마자
    put("가지")
    gone(os.path.join(packs, "설정.json"))
    assert who(tkroot, key) == "가지"               # 고른 것 없음: 첫 캐릭터
    pack.set_active("나비")
    assert who(tkroot, key) == "나비"               # 고른 것
    drop("나비")
    assert who(tkroot, key) == "가지"               # 고른 이름이 사라짐
    drop("가지")
    assert who(tkroot, key) == pack.CLAUDI          # 마지막 팩을 뺌


def test_folder_without_pictures_is_not_a_character(packs):
    os.makedirs(os.path.join(packs, "가빈폴더", "서기"))
    assert pack.active() is None
    put("나비")
    assert pack.active() == "나비"


def test_broken_settings(packs):
    put("나비")
    for text in ("{", '{"바 캐릭터": ["나비"]}', '{"바 캐릭터": null}', "[]"):
        with open(os.path.join(packs, "설정.json"), "w", encoding="utf-8") as f:
            f.write(text)
        assert pack.active() == "나비"


def test_watch_reloads_when_folder_changes(packs):
    """밖에서(탐색기) 넣고 빼도 앱이 알아채고 다시 짓는다."""
    app = m.App.__new__(m.App)
    app.alive, app._dino_board, seen = True, None, []
    app.root = SimpleNamespace(after=lambda *a: None)

    def reload():
        app._pack_sig = pack.signature()
        seen.append(pack.active())

    app.reload_pack = reload
    app._pack_watch()
    put("나비")
    app._pack_watch()
    app._pack_watch()
    drop("나비")
    app._pack_watch()
    assert seen == ["나비", None]


# ------------------------------------------------ 카드·아크·표에 선 캐릭터
@pytest.mark.parametrize("no_five", [False, True])
@pytest.mark.parametrize("key", ["card", "arc", "table"])
def test_stays_in_its_box(tkroot, packs, key, no_five):  # noqa: F811
    """눕거나 도는 동작을 틀어도 제 상자를 안 넘고(글자·링을 안 덮음), 누르면 놀고, 바 위 놀이는 안 켠다."""
    for motion in WIDE:
        _png(os.path.join(packs, "나비", motion, "1.png"), (90, 120, 200, 255), size=(160, 40))
    top = tk.Toplevel(tkroot)
    top.withdraw()
    skin = skins.make(key)
    skin.no_five = no_five
    skin.build(top)
    b = skin.claudi
    assert b.fun is None
    for motion in WIDE:
        b._play(motion, 1.0, restart=True)
        b.x = b.x1
        b._fence()
        half = b.frames[0][0].width() / 2
        assert b.x0 - 1 <= b.x - half and b.x + half <= b.x1 + 1, motion
    b.react(b.x, b.y1 - 5)
    assert skin.absorbed()
    top.destroy()


# ------------------------------------------------ 고르는 칸·작은 그림·넣기
@pytest.fixture
def screen(tkroot, packs):  # noqa: F811
    app = m.App.__new__(m.App)
    app.reload_pack = lambda: None
    scr = cooldown_main.MainScreen(app, m)
    scr.top = tkroot
    scr._render = lambda: None
    return scr


def _labels(w):
    out = [w.cget("text")] if isinstance(w, (tk.Label, tk.Button)) else []
    for c in w.winfo_children():
        out += _labels(c)
    return out


def test_picker(tkroot, screen):  # noqa: F811
    def shown():
        box = tk.Frame(tkroot)
        screen._buddy_row(box, pack.characters(), pack.active())
        return _labels(box)

    assert shown() == ["캐릭터팩 넣기", "클로디"]
    put("나비")
    assert shown() == ["⋯", "나비", "클로디"]
    put("가지")
    assert shown() == ["⋯", "가지", "나비", "클로디"]
    screen._set_buddy("나비")
    assert pack.active() == "나비"


def test_thumbs_follow(tkroot, packs):  # noqa: F811
    def kinds(key):
        c = tk.Canvas(tkroot)
        thumbs.draw(c, key, 80, 46)
        colors = [c.itemcget(i, "fill") for i in c.find_all() if c.type(i) == "rectangle"]
        return "image" in map(c.type, c.find_all()), thumbs.P.mascot in colors

    for key in KEYS:
        assert kinds(key) == (False, True)
    put("나비")
    for key in KEYS:
        assert kinds(key) == (True, False)


def test_import_from_screen(tkroot, screen, tmp_path, monkeypatch):  # noqa: F811
    from tkinter import filedialog

    other = str(tmp_path / "남")
    for name in ("나비", "다람"):
        put(name, other)
    for name, active, note in (("나비", "나비", "「나비」 넣음"),
                               ("다람", "나비", "「다람」 넣음 · 바 캐릭터에서 고르기")):
        f = pack.export_pack(name, str(tmp_path / (name + pack.PACK_SUFFIX)), other)
        monkeypatch.setattr(filedialog, "askopenfilename", lambda f=f, **k: f)
        screen._pack_in()
        assert pack.active() == active and screen._pack_note == (note, False)
