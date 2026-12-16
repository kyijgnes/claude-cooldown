"""사용자가 고른 「대표 서기」(캐릭터 설정.json) 시험. 임시 폴더에서만 돈다(사용자 팩은 안 건드린다)."""
import os
import random

import pytest

from test_motions import CHAR, _meta, _png, make_buddy, pack, run, tkroot  # noqa: F401


@pytest.fixture
def root(tmp_path):
    r = str(tmp_path / "팩")
    for i, n in enumerate(("a.png", "b.png", "c.png", "d.png")):
        _png(os.path.join(r, CHAR, "서기", n), (50 * i, 90, 160, 255))
    return r


def choose(root, value, **more):
    pack._write_json(os.path.join(root, CHAR, "설정.json"), {"보는 쪽": "왼쪽", "대표 서기": value, **more})


def rest(root, char=CHAR):
    return [os.path.basename(p) for p in pack.rest_clip(char, root).files]


def test_chosen_picture_is_used(root):
    choose(root, "c.png")
    assert rest(root) == ["c.png"]
    assert not pack.faces_right(CHAR, root)


def test_first_picture_when_not_chosen(root):
    assert rest(root) == ["a.png"]                       # 설정 파일이 없다
    pack._write_json(os.path.join(root, CHAR, "설정.json"), {"보는 쪽": "왼쪽"})
    assert rest(root) == ["a.png"]                       # 값이 없다


@pytest.mark.parametrize("bad", ["없는.png", "", None, 3, ["c.png"], "../서기/c.png"])
def test_first_picture_when_chosen_is_missing(root, bad):
    choose(root, bad)
    assert rest(root) == ["a.png"]


def test_falls_back_after_chosen_is_deleted(root):
    choose(root, "c.png")
    os.remove(os.path.join(root, CHAR, "서기", "c.png"))
    assert rest(root) == ["a.png"]


@pytest.mark.parametrize("also_single", [False, True])
def test_chosen_in_group_uses_the_group(root, also_single):
    _meta(root, "서기", {"그림": {"c.png": {"효과": "통통", "세기": 2}} if also_single else {},
                       "이어 붙이기": [{"이름": "묶음", "그림": ["b.png", "c.png"], "간격": 0.3}]})
    choose(root, "c.png")
    assert rest(root) == ["b.png", "c.png"]


def test_chosen_beyond_limit_is_used(root):
    for i in range(20):
        _png(os.path.join(root, CHAR, "서기", f"z{i:02}.png"), (9 * i, 20, 60, 255))
    choose(root, "z19.png")
    assert rest(root) == ["z19.png"]
    assert len(pack.candidates(CHAR, "서기", root)) == pack.limit("서기")   # 한도는 그대로


def test_kept_after_saving_other_settings(root):
    choose(root, "c.png")
    pack.set_active(CHAR, root)                          # 앱이 쓰는 저장 길
    pack.set_setting("마당 폭", 120, root)
    assert pack.active(root) == CHAR
    assert pack.char_settings(CHAR, root) == {"보는 쪽": "왼쪽", "대표 서기": "c.png"}
    assert rest(root) == ["c.png"]


def test_kept_through_export_and_import(root, tmp_path):
    choose(root, "c.png")
    f = pack.export_pack(CHAR, str(tmp_path / f"x{pack.PACK_SUFFIX}"), root)
    other = str(tmp_path / "다른 PC")
    name = pack.import_pack(f, other)
    assert pack.char_settings(name, other)["대표 서기"] == "c.png" and rest(other, name) == ["c.png"]
    again = pack.import_pack(f, root)                    # 이름이 겹쳐 「(2)」로 들어와도
    assert again != CHAR and rest(root, again) == ["c.png"]


def test_changing_choice_changes_signature(root):
    """앱이 3초마다 재는 지문이 바뀌어 바가 저절로 다시 그려진다."""
    choose(root, "b.png")
    before = pack.signature(root)
    choose(root, "longer name.png")
    assert pack.signature(root) != before


def test_buddy_stands_with_chosen(tkroot, root):  # noqa: F811
    choose(root, "c.png")
    random.seed(1)
    b, clock = make_buddy(tkroot, root)
    b.pointer = lambda: (9999, 9999)
    b.until = 0
    got = set()
    run(b, clock, 40.0, lambda: got.add(b.clip.key))
    assert got == {pack.rest_clip(CHAR, root).key} and b.clip.files[0].endswith("c.png")
