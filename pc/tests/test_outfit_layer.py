"""차림 층: 차림을 입은 동안 맨몸 그림이 한 장도 안 나오고, 빌린 그림은 첫 장을 구워 쓴다. 보는 쪽도 여기서 본다."""
import os
import random
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import cooldown_pack as pack  # noqa: E402
import cooldown_play as play  # noqa: E402
from test_play_data import CHAR, OUTFITS, bitten, data, make, png, rel, write  # noqa: E402


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return make(str(tmp_path_factory.mktemp("차림") / "팩"))


@pytest.fixture(scope="module")
def p(root):
    return play.load(CHAR, root)


def test_every_motion_and_role_stays_in_the_outfit(p, root):
    for outfit in OUTFITS:
        home = f"차림/{outfit}/"
        for m in pack.MOTIONS:
            for stable in (True, False):
                assert rel(pack.pick_clip(CHAR, m, root, stable=stable, layer=outfit), root).startswith(home)
            for c in pack.candidates(CHAR, m, root, layer=outfit):
                assert rel(c, root).startswith(home)
            assert rel(p.motion(m, outfit), root).startswith(home)
        assert rel(pack.rest_clip(CHAR, root, layer=outfit), root).startswith(home)
        for role in (*play.ROLE_MOTION, *pack.MOTIONS, "모르는 구실"):
            for item in ("", *p.items()):
                assert rel(p.clip(role, outfit, item), root).startswith(home), (outfit, role, item)


def test_empty_layer_gives_nothing_rather_than_the_body(root):
    assert pack.pick_clip(CHAR, "서기", root, layer="없는 차림") is None
    assert pack.rest_clip(CHAR, root, layer="없는 차림") is None


def test_borrowed_outfit_picture_is_baked_from_first_frame(tmp_path):
    root = str(tmp_path)
    png(root, "서기/1.webp", frames=5)
    png(root, "차림/곰/서기/1.webp", frames=5)
    body = pack.pick_clip(CHAR, "기절", root)
    worn = pack.pick_clip(CHAR, "기절", root, layer="곰")
    assert len(pack.clip_frames(body)[0]) == 5          # 맨몸은 전과 같다: 움직이는 그림을 그대로
    assert worn.still and worn.effect == "헤롱"
    assert len(pack.clip_frames(worn)[0]) == pack.fx_count("헤롱", 3)
    assert len(pack.clip_frames(pack.pick_clip(CHAR, "날아감", root, layer="곰"))[0]) == pack.fx_count("버둥")
    fall = pack.pick_clip(CHAR, "꽈당", root, layer="곰")
    pack.clip_frames(fall)
    assert pack.rise_steps(fall) == pack.DIZZY_UP
    mine = pack.pick_clip(CHAR, "서기", root, layer="곰")
    assert not mine.still and len(pack.clip_frames(mine)[0]) == 5  # 제 그림은 움직인다


def test_stage_changes_the_standing_picture(p, root):
    assert rel(p.rest("찐빵"), root) == "차림/찐빵/서기/1.png"
    assert rel(p.rest("찐빵", "먹음"), root) == "차림/찐빵/장면/빼꼼.png"
    assert rel(p.motion("끌림", "찐빵", "먹음"), root) == "차림/찐빵/장면/빼꼼.png"  # 빌린 것도 다음 서기에서
    assert p.motion("끌림", "찐빵", "먹음").effect == pack.DEFAULT_FX["끌림"][0]


def test_bitten_look_is_kept_in_every_motion(tmp_path):
    """파먹던 차림은 차림의 다른 동작 그림(파먹기 전 모습)으로 되돌아가지 않는다."""
    root = make(str(tmp_path / "팩"))
    for name in ("걷기", "놀람"):
        png(root, f"차림/찐빵/{name}/1.png")
    p = bitten(root)
    assert rel(p.motion("걷기", "찐빵"), root) == "차림/찐빵/걷기/1.png"
    for stage, look in (("1", "한 입 뒤.png"), ("2", "한 입 뒤.png"), ("먹음", "빼꼼.png")):
        for name in ("서기", "걷기", "놀람", "끌림", "먹기", "하트"):
            assert rel(p.motion(name, "찐빵", stage), root) == f"차림/찐빵/장면/{look}", (stage, name)


def test_motion_of_its_own_after_eating_up(tmp_path):
    root = make(str(tmp_path / "팩"))
    d = data()
    d["차림"]["찐빵"]["구실"]["다음 하트"] = ["장면/활짝.png"]
    png(root, "차림/찐빵/장면/활짝.png")
    write(root, d)
    p = play.load(CHAR, root)
    assert rel(p.motion("하트", "찐빵", "먹음"), root) == "차림/찐빵/장면/활짝.png"
    assert rel(p.motion("하트", "찐빵"), root) == "차림/찐빵/서기/1.png"
    assert rel(p.motion("걷기", "찐빵", "먹음"), root) == "차림/찐빵/장면/빼꼼.png"


def test_stand_shows_held_thing(p, root):
    assert rel(p.stand(play.State()), root) == "서기/1.png"
    assert rel(p.stand(play.State(held="책")), root) == "놀이/장면/책 읽기.png"
    assert rel(p.stand(play.State(held="책", outfit="곰")), root) == "차림/곰/서기/1.png"


def test_next_clips_stay_in_layer(tmp_path):
    root = str(tmp_path)
    for home in ("", "차림/곰/"):
        png(root, f"{home}서기/a.png")
        png(root, f"{home}딴짓/b.png")
        folder = os.path.join(root, CHAR, *f"{home}서기".split("/"))
        pack._write_json(os.path.join(folder, pack.META), {"다음": {"a.png": ["딴짓/b.png"]}})
    one = pack.rest_clip(CHAR, root, layer="곰")
    assert [rel(c, root) for _m, c in pack.next_clips(CHAR, one, root, layer="곰")] == ["차림/곰/딴짓/b.png"]
    assert [rel(c, root) for _m, c in pack.next_clips(CHAR, pack.rest_clip(CHAR, root), root)] == ["딴짓/b.png"]


# ------------------------------------------------ 보는 쪽
def test_faces_per_picture(tmp_path):
    root = str(tmp_path)
    for n in "abcd":
        png(root, f"걷기/{n}.png")
    pack._write_json(os.path.join(root, CHAR, "걷기", pack.META), {
        "그림": {"a.png": {"보는 쪽": "왼쪽"}, "b.png": {"효과": "떨기", "세기": 3, "보는 쪽": "정면"},
               "c.png": {"보는 쪽": "뒤"}}})
    got = {rel(c, root)[-5:]: c for c in pack.candidates(CHAR, "걷기", root)}
    a, b, c, d = (got[f"{n}.png"] for n in "abcd")
    assert (a.faces, b.faces, c.faces, d.faces) == ("왼쪽", "정면", "", "")
    assert (a.effect, a.power) == pack.DEFAULT_FX["걷기"]    # 보는 쪽만 적으면 기본 효과 그대로
    assert (b.effect, b.power) == ("떨기", 3)
    assert not pack.flips(a, False, True) and pack.flips(a, True, True)
    assert not pack.flips(b, False, True) and not pack.flips(b, True, True)
    for right in (True, False):                              # 안 적은 그림은 캐릭터 설정대로 (전과 같다)
        assert pack.flips(d, True, right) != right and pack.flips(d, False, right) == right
    assert pack.borrowed(a, "허둥").faces == "왼쪽"


def test_grouped_picture_with_face_is_not_a_single(tmp_path):
    root = str(tmp_path)
    png(root, "서기/a.png")
    png(root, "서기/b.png")
    pack._write_json(os.path.join(root, CHAR, "서기", pack.META), {
        "그림": {"a.png": {"보는 쪽": "왼쪽"}}, "이어 붙이기": [{"그림": ["a.png", "b.png"]}]})
    (one,) = pack.candidates(CHAR, "서기", root)
    assert len(one.files) == 2 and one.faces == "왼쪽"


def test_random_choice_in_layer_is_never_naked(root):
    random.seed(4)
    for _ in range(200):
        c = pack.pick_clip(CHAR, random.choice(pack.MOTIONS), root, layer=random.choice(list(OUTFITS)))
        assert "/차림/" in "/" + rel(c, root)
