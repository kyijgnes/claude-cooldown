"""프로그램에 든 기본 캐릭터 (12-31 사용자: 인테그를 기본값으로).
누가 서나 · 고르는 칸 · 사용자 팩과 폰으로 보내기에 안 섞임 · 실제 자료가 다섯 디자인에서 뜸."""
import os
import tkinter as tk

import pytest

from test_motions import _png, tkroot  # noqa: F401
from test_pack_default import KEYS, drop, gone, packs, put, screen, _labels, who  # noqa: F401

import builtin_pack  # noqa: E402
import cooldown_pack as pack  # noqa: E402
import cooldown_pack_export as phone  # noqa: E402
import cooldown_pack_sync as sync  # noqa: E402

REAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "builtin")
BASE = pack.DEFAULT


@pytest.fixture
def base(tmp_path, monkeypatch, packs):  # noqa: F811
    root = str(tmp_path / "기본")
    put(BASE, root)
    monkeypatch.setattr(pack, "BUILTIN_DIR", root)
    return root


def save(packs, text):  # noqa: F811
    with open(os.path.join(packs, "설정.json"), "w", encoding="utf-8") as f:
        f.write(text)


@pytest.mark.parametrize("key", KEYS)
def test_who_stands(tkroot, packs, base, key):  # noqa: F811
    assert who(tkroot, key) == BASE                 # 처음 켬: 팩도 설정도 없음
    save(packs, '{"바 캐릭터": "클로디"}')
    assert who(tkroot, key) == BASE                 # 옛 「고른 것 없음」
    pack.set_active(pack.CLAUDI)
    assert who(tkroot, key) == pack.CLAUDI          # 고르는 칸에서 고른 클로디
    put("나비")
    assert who(tkroot, key) == pack.CLAUDI          # 고른 것은 팩을 넣어도 남는다
    save(packs, '{"바 캐릭터": "클로디"}')
    assert who(tkroot, key) == "나비"               # 전부터 팩을 쓰던 사람은 그대로
    gone(os.path.join(packs, "설정.json"))
    assert who(tkroot, key) == "나비"
    pack.set_active(BASE)
    assert who(tkroot, key) == BASE                 # 팩이 있어도 기본 캐릭터를 고를 수 있다
    pack.set_active("나비")
    assert who(tkroot, key) == "나비"
    drop("나비")
    assert who(tkroot, key) == BASE                 # 고른 캐릭터가 사라짐


def test_same_name_in_user_pack_wins(packs, base):  # noqa: F811
    put(BASE)
    assert pack.standing() == (BASE, pack.PACK_DIR)
    assert pack.choices(pack.characters()) == [BASE, pack.CLAUDI]    # 한 번만 나온다
    drop(BASE)
    assert pack.standing() == (BASE, base)


def test_missing_data_falls_back_to_claudi(packs):  # noqa: F811
    assert pack.standing() is None
    pack.set_active(BASE)
    assert pack.standing() is None and pack.choices(pack.characters()) == [pack.CLAUDI]


def test_picker(tkroot, screen, packs, base):  # noqa: F811
    def shown():
        box = tk.Frame(tkroot)
        screen._buddy_row(box, pack.characters(), pack.standing_name())
        return _labels(box)

    assert shown() == ["캐릭터팩 넣기", BASE, pack.CLAUDI]
    put("나비")
    assert shown() == ["⋯", BASE, "나비", pack.CLAUDI]
    screen.app.state = {}
    menu = screen._pack_menu(pack.characters())
    texts = [menu.entrycget(i, "label") for i in range(menu.index("end") + 1)]
    assert not any(BASE in t for t in texts)
    for name in (BASE, pack.CLAUDI, "나비"):
        screen._set_buddy(name)
        assert pack.standing_name() == name


def test_never_leaves_for_phone(packs, base, tmp_path):  # noqa: F811
    """기본 캐릭터가 서 있어도 내보내기·폰으로 보내기·폴더 지문은 사용자 팩만 본다."""
    assert pack.characters() == [] and pack.signature() == ()
    pack.set_active(BASE)
    put("나비")
    assert pack.characters() == ["나비"]
    manifest, files = phone.build(pack.characters())
    assert BASE not in repr(manifest)
    assert not any(base in row[0] for row in pack.signature())
    dest = str(tmp_path / "폰.zip")
    sync.bake_here(dest)
    with open(dest, "rb") as f:
        assert BASE.encode() not in f.read()


def test_builder_keeps_only_what_widget_reads(tmp_path, packs):  # noqa: F811
    src, out = str(tmp_path / "작업"), str(tmp_path / "나온 것")
    put("", src)
    for rel in ("평가.html", "소스/a.png", "보관/b.png", "세부/움직임.js", "세부/ㄱ.png"):
        os.makedirs(os.path.dirname(os.path.join(src, rel)), exist_ok=True)
        if rel.endswith(".png"):
            _png(os.path.join(src, rel), (1, 2, 3, 255))
        else:
            open(os.path.join(src, rel), "w").close()
    for _ in range(2):      # 다시 뽑아도 된다
        builtin_pack.make(src, out, BASE, 82)
    assert os.listdir(out) == [BASE]
    assert sorted(os.listdir(os.path.join(out, BASE))) == ["걷기", "서기", "세부"]
    assert os.listdir(os.path.join(out, BASE, "세부")) == ["ㄱ.png"]


@pytest.mark.skipif(not os.path.isdir(os.path.join(REAL, BASE)), reason="기본 캐릭터 자료가 없음")
@pytest.mark.parametrize("key", KEYS)
def test_real_data(tkroot, packs, monkeypatch, key):  # noqa: F811
    """실제로 실리는 자료: 그림이 다 있고 인형이 켜지고 다섯 디자인에서 선다."""
    monkeypatch.setattr(pack, "BUILTIN_DIR", REAL)
    assert all(pack.own(BASE, m, REAL) for m in pack.MOTIONS)
    assert who(tkroot, key) == BASE
    import skins
    top = tk.Toplevel(tkroot)
    top.withdraw()
    skin = skins.make(key)
    skin.build(top)
    assert skin.claudi.fine is not None and skin.claudi.fine.pup is not None
    top.destroy()


def test_real_data_has_nothing_extra():
    for root, _dirs, names in os.walk(REAL):
        for n in names:
            assert n in (pack.META, pack.MODEL, "설정.json") or n.lower().endswith(pack.EXTS), n
