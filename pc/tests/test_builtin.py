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
    put("나비")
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
    assert pack.choices(pack.characters()) == [BASE]    # 한 번만 나온다
    drop(BASE)
    assert pack.standing() == (BASE, base)


def test_missing_data_falls_back_to_claudi(packs):  # noqa: F811
    assert pack.standing() is None
    pack.set_active(BASE)
    assert pack.standing() is None and pack.choices(pack.characters()) == []


def test_picker(tkroot, screen, packs, base):  # noqa: F811
    def shown():
        box = tk.Frame(tkroot)
        screen._buddy_row(box, pack.characters(), pack.standing_name())
        return _labels(box)

    assert shown() == ["캐릭터팩 넣기", BASE]
    put("나비")
    assert shown() == ["⋯", BASE, "나비"]
    screen.app.state = {}
    menu = screen._pack_menu(pack.characters())
    texts = [menu.entrycget(i, "label") for i in range(menu.index("end") + 1)]
    assert not any(BASE in t for t in texts)
    for name in (BASE, "나비"):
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


# ------------------------------------------------ 글자와 따로 서는 자리 (팩 설정 「글자와 따로」)
def _bar(tkroot, packs, monkeypatch, apart, no_five, scoped, every=60, key="slim"):  # noqa: F811
    """그 설정의 바를 지어 (폭, 캐릭터 상자, 글자 칸 시작)."""
    import skins
    pack._write_json(os.path.join(packs, "나비", "설정.json"), {"글자와 따로": apart} if apart is not None else {})
    skin = skins.make(key)
    skin.no_five, skin.scoped_every, skin._scoped = no_five, every, scoped
    top = tk.Toplevel(tkroot)
    top.withdraw()
    skin.build(top)
    got = skin.content_w, (skin.claudi.x0, skin.claudi.x1), skin.claudi.fenced, skin.c.bbox(skin._slot_win)[2] - skin.right_w
    top.destroy()
    return got


@pytest.mark.parametrize("no_five, every", [(True, 60), (False, 0), (False, 60)])
def test_apart_from_words(tkroot, packs, monkeypatch, no_five, every):  # noqa: F811
    put("나비")
    fable = (("Fable", 20.0),)
    plain = _bar(tkroot, packs, monkeypatch, None, no_five, fable, every)
    apart = _bar(tkroot, packs, monkeypatch, True, no_five, fable, every)
    assert _bar(tkroot, packs, monkeypatch, False, no_five, fable, every) == plain
    assert _bar(tkroot, packs, monkeypatch, "참", no_five, fable, every) == plain       # 이상한 값은 없는 것으로
    assert _bar(tkroot, packs, monkeypatch, True, no_five, (), every) == \
        _bar(tkroot, packs, monkeypatch, None, no_five, (), every)                    # 모델 글자가 없으면 폭 그대로
    if not no_five and every:       # 가끔 뜨는 글자: 전과 같다
        assert apart == plain
        assert _bar(tkroot, packs, monkeypatch, True, no_five, (("Fable", 97.0),), every)[0] > plain[0]  # 급하면 늘 뜬다
        return
    assert plain[1][1] > plain[3]                # 전에는 글자 자리까지 거닐었다
    assert apart[2] and apart[1][1] < apart[3]   # 상자가 글자 칸 앞에서 끝난다
    assert plain[0] < apart[0] <= plain[0] + 40


def test_apart_does_not_touch_narrow_bar(tkroot, packs, monkeypatch):  # noqa: F811
    put("나비")
    assert _bar(tkroot, packs, monkeypatch, True, True, (("Fable", 20.0),), key="mini")[:3] == \
        _bar(tkroot, packs, monkeypatch, None, True, (("Fable", 20.0),), key="mini")[:3]


def test_apart_survives_pack_file(packs, tmp_path):  # noqa: F811
    put("나비")
    pack._write_json(os.path.join(packs, "나비", "설정.json"), {"보는 쪽": "왼쪽", "글자와 따로": True})
    f = pack.export_pack("나비", str(tmp_path / ("나비" + pack.PACK_SUFFIX)))
    other = str(tmp_path / "남")
    pack.import_pack(f, other)
    assert pack.own_room("나비", other) and not pack.faces_right("나비", other)


def test_builder_marks_apart(tmp_path, packs):  # noqa: F811
    src, out = str(tmp_path / "작업"), str(tmp_path / "나온 것")
    put("", src)
    pack._write_json(os.path.join(src, "설정.json"), {"보는 쪽": "오른쪽"})
    builtin_pack.make(src, out, BASE, 82)
    assert pack.own_room(BASE, out)


# ------------------------------------------------ 팩이 있는 PC 에서 기본 캐릭터를 고름
def test_picked_builtin_stays_and_phone_keeps_pack(packs, base, monkeypatch, tmp_path):  # noqa: F811
    put("나비")
    pack.set_active("나비")
    before = sync.folder_sig(), phone.build(pack.characters())

    def sent():
        dest = str(tmp_path / "폰.zip")
        sync.bake_here(dest)
        with open(dest, "rb") as f:
            return f.read()

    was = sent()
    pack.set_active(BASE)
    assert pack.settings()["바 캐릭터"] == BASE and pack.standing() == (BASE, base)     # 파일에 남아 다시 켜도 그대로
    assert sent() == was                                    # 폰에 가는 것은 바이트까지 같다
    pack.set_active("나비")
    assert pack.standing() == ("나비", pack.PACK_DIR)
    assert phone.build(pack.characters()) == before[1]
