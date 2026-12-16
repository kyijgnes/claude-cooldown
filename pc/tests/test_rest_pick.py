"""사용자가 고른 「대표 서기」들(캐릭터 설정.json, 파일명 배열) 시험. 임시 폴더에서만 돈다(사용자 팩은 안 건드린다)."""
import os
import random

import pytest

from test_motions import CHAR, _meta, _png, make_buddy, pack, run, tkroot  # noqa: F401
from skins import buddy as buddy_mod  # noqa: E402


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


def rests(root, char=CHAR):
    return [[os.path.basename(p) for p in c.files] for c in pack.rest_clips(char, root)]


def test_many_chosen_in_order_skipping_missing(root):
    choose(root, ["d.png", "없는.png", "b.png", 7, "d.png"])
    assert rests(root) == [["d.png"], ["b.png"]]
    choose(root, ["c.png"])
    assert rests(root) == [["c.png"]]


def test_many_chosen_in_one_group_count_once(root):
    _meta(root, "서기", {"이어 붙이기": [{"이름": "묶음", "그림": ["b.png", "c.png"], "간격": 0.3}]})
    choose(root, ["b.png", "c.png", "a.png"])
    assert rests(root) == [["b.png", "c.png"], ["a.png"]]


def test_first_picture_when_not_chosen(root):
    assert rest(root) == ["a.png"]                       # 설정 파일이 없다
    pack._write_json(os.path.join(root, CHAR, "설정.json"), {"보는 쪽": "왼쪽"})
    assert rest(root) == ["a.png"]                       # 값이 없다


@pytest.mark.parametrize("bad", ["없는.png", "", None, 3, [], ["없는.png"], [3, None, ["c.png"]],
                                 {"c.png": 1}, "../서기/c.png"])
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
    choose(root, ["c.png", "b.png"])
    pack.set_active(CHAR, root)                          # 앱이 쓰는 저장 길
    pack.set_setting("마당 폭", 120, root)
    assert pack.active(root) == CHAR
    assert pack.char_settings(CHAR, root) == {"보는 쪽": "왼쪽", "대표 서기": ["c.png", "b.png"]}
    assert rests(root) == [["c.png"], ["b.png"]]


def test_kept_through_export_and_import(root, tmp_path):
    choose(root, ["c.png", "b.png"])
    f = pack.export_pack(CHAR, str(tmp_path / f"x{pack.PACK_SUFFIX}"), root)
    other = str(tmp_path / "다른 PC")
    name = pack.import_pack(f, other)
    assert pack.char_settings(name, other)["대표 서기"] == ["c.png", "b.png"] and rests(other, name) == [["c.png"], ["b.png"]]
    again = pack.import_pack(f, root)                    # 이름이 겹쳐 「(2)」로 들어와도
    assert again != CHAR and rests(root, again) == [["c.png"], ["b.png"]]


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


def stands(b, clock, seconds):
    """[(서기 파일명, 선 시간)] 차례 (서기만)."""
    seq = []

    def each():
        name = os.path.basename(b.clip.files[0]) if b.motion == "서기" else b.motion
        if not seq or seq[-1][0] != name:
            seq.append([name, clock.t])
    run(b, clock, seconds, each)
    ends = [t for _, t in seq[1:]] + [clock.t]
    return [(n, e - t) for (n, t), e in zip(seq, ends)]


@pytest.mark.parametrize("picks", [["a.png", "c.png"], ["a.png", "b.png", "d.png"]])
def test_buddy_changes_picture_every_turn(tkroot, root, picks):  # noqa: F811
    choose(root, picks)
    random.seed(2)
    b, clock = make_buddy(tkroot, root)
    b.pointer = lambda: (9999, 9999)
    b.until = 0
    b._next_at = clock.t + 9999                          # 볼거리 없이 서 있기만
    got = stands(b, clock, 300.0)
    assert {n for n, _ in got} == set(picks)             # 고른 것만, 모두 나온다
    assert len(got) >= 9                                 # 같은 그림이 잇달으면 하나로 세므로 덜 나온다
    lo, hi = buddy_mod.STYLE["여유"][0]
    for _, sec in got[:-1]:                              # 한 차례 길이는 그대로
        assert lo <= sec <= hi + 3.0


def test_picture_stays_during_interaction(tkroot, root):  # noqa: F811
    """커서가 가까이 있는 동안·누르는 동안에는 다음 차례로 안 넘어간다."""
    choose(root, ["a.png", "b.png", "c.png"])
    b, clock = make_buddy(tkroot, root)
    b.pointer = lambda: (9999, 9999)
    b.until = 0
    run(b, clock, 1.0)
    now = b._rest_now
    b.until = clock.t                                    # 차례가 막 끝났는데 커서가 와 있다
    b._pending = None
    cx = b.c.winfo_rootx() + b.x
    cy = b.c.winfo_rooty() + b.y1 - b.height / 2
    b.react(b.x, b.y1 - 5)
    b.tap_up()
    b.pointer = lambda: (cx + 40, cy)
    assert b.motion == "놀람"
    got = set()
    run(b, clock, 0.9, lambda: got.add((b.motion, b._rest_now.key)))
    assert got == {("놀람", now.key)}


# ------------------------------------------------------------------ 딴짓도 평소 목록에
@pytest.fixture
def mixed(root):
    """서기 넷 + 딴짓 다섯."""
    for i in range(5):
        _png(os.path.join(root, CHAR, "딴짓", f"p{i}.png"), (200, 40 * i, 60, 255))
    return root


def where(clip):
    return "/".join(os.path.normpath(clip.files[0]).split(os.sep)[-2:])


def wheres(root, **kw):
    return [where(c) for c in pack.rest_clips(CHAR, root, **kw)]


def test_mixed_choice_is_read(mixed):
    choose(mixed, ["딴짓/p1.png", "b.png", "딴짓/p3.png"])
    assert wheres(mixed) == ["딴짓/p1.png", "서기/b.png", "딴짓/p3.png"]
    assert wheres(mixed, stands=True) == ["서기/b.png"] and where(pack.rest_clip(CHAR, mixed)) == "서기/b.png"


def test_only_play_choice_keeps_first_stand_for_rest(mixed):
    choose(mixed, ["딴짓/p1.png", "딴짓/p3.png"])
    assert wheres(mixed) == ["딴짓/p1.png", "딴짓/p3.png"]
    assert wheres(mixed, stands=True) == ["서기/a.png"]


def test_wrong_names_are_skipped(mixed):
    _png(os.path.join(mixed, CHAR, "인사", "h.png"), (1, 2, 3, 255))
    bad = ["인사/h.png", "서기/b.png", "딴짓/없는.png", "딴짓/", "/p1.png", "p1.png", "딴짓/../서기/b.png",
           "../딴짓/p1.png", "딴짓\\p1.png"]
    choose(mixed, [*bad, "딴짓/p2.png"])
    assert wheres(mixed) == ["딴짓/p2.png"]
    choose(mixed, bad)
    assert wheres(mixed) == ["서기/a.png"]


def test_play_picture_follows_its_folder_meta(mixed):
    _meta(mixed, "딴짓", {"그림": {"p0.png": {"효과": "통통", "세기": 3}},
                        "이어 붙이기": [{"이름": "둘", "그림": ["p1.png", "p2.png"], "간격": 0.3}]})
    choose(mixed, ["딴짓/p0.png", "딴짓/p2.png"])
    one, two = pack.rest_clips(CHAR, mixed)
    assert (one.effect, one.power) == ("통통", 3)
    assert [os.path.basename(p) for p in two.files] == ["p1.png", "p2.png"]


def test_mixed_kept_after_save_and_packs(mixed, tmp_path):
    picks = ["딴짓/p1.png", "b.png"]
    choose(mixed, picks)
    pack.set_active(CHAR, mixed)
    assert pack.char_settings(CHAR, mixed)["대표 서기"] == picks
    f = pack.export_pack(CHAR, str(tmp_path / f"x{pack.PACK_SUFFIX}"), mixed)
    other = str(tmp_path / "다른 PC")
    name = pack.import_pack(f, other)
    assert pack.char_settings(name, other)["대표 서기"] == picks
    assert [where(c) for c in pack.rest_clips(name, other)] == ["딴짓/p1.png", "서기/b.png"]


def far_buddy(tkroot, root):
    b, clock = make_buddy(tkroot, root)
    b.pointer = lambda: (9999, 9999)
    b.until = 0
    return b, clock


def shown(b, clock, seconds):
    """튼 그림들 차례 [폴더/파일]."""
    seq = []

    def each():
        w = where(b.clip)
        if not seq or seq[-1] != w:
            seq.append(w)
    run(b, clock, seconds, each)
    return seq


def test_buddy_turns_through_mixed(tkroot, mixed):  # noqa: F811
    choose(mixed, ["a.png", "딴짓/p1.png", "딴짓/p3.png"])
    random.seed(3)
    b, clock = far_buddy(tkroot, mixed)
    b._next_at = clock.t + 9999
    seq = shown(b, clock, 400)
    assert set(seq) == {"서기/a.png", "딴짓/p1.png", "딴짓/p3.png"} and len(seq) >= 14


def test_first_stand_after_interaction_is_calm(tkroot, mixed):  # noqa: F811
    """누른 뒤 바로 서는 첫 그림은 서기, 그다음 차례부터 딴짓도 나온다."""
    choose(mixed, ["딴짓/p1.png", "딴짓/p3.png"])
    for seed in range(5):
        random.seed(seed)
        b, clock = far_buddy(tkroot, mixed)
        run(b, clock, 1.0)
        b.react(b.x, b.y1 - 5)
        b.tap_up()
        while b.motion != "서기":
            run(b, clock, 0.04)
        seq = shown(b, clock, 45)
        assert seq[0] == "서기/a.png" and seq[1].startswith("딴짓/")


def test_error_uses_stand_only(tkroot, mixed):  # noqa: F811
    choose(mixed, ["딴짓/p1.png", "b.png", "딴짓/p3.png"])
    b, clock = far_buddy(tkroot, mixed)
    b.set_mood("오류")
    run(b, clock, 0.1)
    assert set(shown(b, clock, 120)) == {"서기/b.png"}


def test_show_prefers_unlisted_play(tkroot, mixed):  # noqa: F811
    choose(mixed, ["딴짓/p0.png", "딴짓/p1.png", "딴짓/p2.png"])
    b, clock = far_buddy(tkroot, mixed)
    got = []
    for _ in range(12):
        b._show("딴짓", 3.0)
        got.append(where(b.clip))
    assert set(got) == {"딴짓/p3.png", "딴짓/p4.png"}
    assert all(x != y for x, y in zip(got, got[1:]))       # 잇달아 같은 것은 안 나온다
    choose(mixed, [f"딴짓/p{i}.png" for i in range(5)])      # 다 골랐으면 그 가운데서
    b._show("딴짓", 3.0)
    assert where(b.clip).startswith("딴짓/")
