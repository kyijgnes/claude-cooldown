"""놀이 자료 읽기(`cooldown_play.load`)·저절로 생김·차림 기억·팩 넣기와 내보내기. 화면·tk 없음.
그림은 코드로 만든다(공개 저장소). 여기 있는 시험 팩을 규칙·차림 시험도 같이 쓴다."""
import copy
import json
import os
import random
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import cooldown_pack as pack  # noqa: E402
import cooldown_play as play  # noqa: E402
from PIL import Image  # noqa: E402

CHAR = "동글떡"
BODY = ("서기", "걷기", "뛰기", "딴짓", "쳐다보기", "갸웃", "짜증", "끌림", "허둥")


def png(root, rel, color=(200, 90, 90, 255), frames=1):
    path = os.path.join(root, CHAR, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ims = [Image.new("RGBA", (12, 24), (0, 0, 0, 0)) for _ in range(frames)]
    for i, im in enumerate(ims):  # 장면마다 키가 조금씩 다른 네모
        im.paste(color, (1, 6 - i % 6, 11, 24))
    if frames > 1:
        ims[0].save(path, save_all=True, append_images=ims[1:], duration=80, lossless=True)
    else:
        ims[0].save(path)
    return path


def thing(props, **kw):
    return {"성질": props if isinstance(props, list) else [props], **kw}


# 설계 4절의 조합이 다 들어 있는 시험 자료 (이름은 일반 낱말)
THINGS = {
    "사과": thing("먹을 것", 구실={"먹음": ["장면/사과 먹기.png"]}),
    "하드": thing("먹을 것", 구실={"먹음": ["장면/하드 먹기.png"]}),
    "봉지 과자": thing("먹을 것", 구실={"먹음": ["장면/과자 먹기.png"]}),
    "국수": thing("먹을 것", 저절로=False),
    "센베이": thing("먹을 것", 저절로=False),
    "책": thing("쥐는 것", 구실={"쥐고 놂": ["장면/책 읽기.png"]}),
    "꽃": thing("쥐는 것", 구실={"쥐고 놂": ["장면/꽃 들기.png"]}),
    "새싹": thing(["쥐는 것", "자라는 것"], 젖으면="꽃"),
    "우산": thing(["쥐는 것", "가리는 것", "뜨는 것"], 구실={"쥐고 놂": ["장면/우산 쓰기.png"]}),
    "물음표": thing("생각거리"),
    "바구니": thing("무거운 것"),
    "그루터기": thing("앉을 곳", 구실={"앉음": ["장면/그루터기 앉기.png"]}),
    "덤불": thing("숨을 곳"),
    "구름": thing("탈 것"),
    "비구름": thing("젖게 하는 것"),
    "돌": thing([]),
    "곰 옷": thing("입는 것"), "우비": thing("입는 것"), "갓": thing("입는 것"),
    "왕관": thing("입는 것"), "날개": thing("입는 것"), "찐빵 옷": thing("입는 것"),
}
OUTFITS = {
    "곰": {"물건": "곰 옷", "구실": {"입음": ["장면/입음.png"], "국수 먹기": ["장면/국수.png"],
                                "파닥": ["장면/파닥.png"], "손사래": ["장면/손사래.png"],
                                "가리킴": ["장면/가리킴.png"]}},
    "우비": {"물건": "우비", "성질": ["젖어도 좋음"], "구실": {"비 반김": ["장면/비 반김.png"]}},
    "갓": {"물건": "갓", "성질": ["가리는 것"], "구실": {"덜덜": ["장면/덜덜.png"]}},
    "왕관": {"물건": "왕관", "구실": {"센베이 먹기": ["장면/센베이.png"]}},
    "날개": {"물건": "날개", "성질": ["뜨는 것"], "구실": {"뜸": ["장면/동동.png", "장면/파닥.png"]}},
    "찐빵": {"물건": "찐빵 옷", "성질": ["제 몸을 먹음"],
           "구실": {"제 몸 먹음": ["장면/파먹기.png"], "다음 서기": ["장면/빼꼼.png"]}},
}
COMBOS = [
    {"한 일": "줌", "물건": "국수", "상태": {"차림": "곰"},
     "걸음": [{"구실": "국수 먹기", "초": 3.4}, {"구실": "파닥", "초": 1.6}], "바꿈": {"배부름": 1, "물건": "없앰"}},
    {"한 일": "줌", "물건": "그 밖", "상태": {"차림": "곰"}, "걸음": [{"구실": "손사래", "초": 1.6}]},
    {"한 일": "놓임", "상태": {"차림": "곰", "자리": "바 안"}, "걸음": [{"구실": "가리킴", "초": 2}]},
    {"한 일": "줌", "물건": "센베이", "상태": {"차림": "왕관"}, "걸음": [{"구실": "센베이 먹기"}],
     "바꿈": {"배부름": 1, "물건": "없앰"}},
    {"한 일": "때 됨", "상태": {"차림": "갓"}, "초": 9, "마다": True, "걸음": [{"구실": "덜덜", "초": 2}]},
    {"한 일": "줌", "물건": "봉지 과자", "상태": {"마당": "그루터기"},
     "걸음": [{"구실": "먹음", "초": 3.4, "숨김": "그루터기"}], "바꿈": {"배부름": 1, "물건": "없앰"}},
]


def data():
    items = {n: {"그림": f"물건/{n}.png", "키": 20, **t} for n, t in THINGS.items()}
    return copy.deepcopy({"형식": 1, "물건": items, "차림": OUTFITS, "조합": COMBOS,
                          "구실": {"올려다봄": ["장면/올려다봄.png"]},
                          "그림": {"장면/책 읽기.png": {"보는 쪽": "정면"},
                                 "차림/곰/장면/파닥.png": {"보는 쪽": "왼쪽"}},
                          "옷장": {"닫힘": "물건/장 닫힘.png", "열림": "물건/장 열림.png", "키": 44}})


def pictures(d):
    for it in d["물건"].values():
        yield "놀이/" + it["그림"]
        for got in it.get("구실", {}).values():
            yield from ("놀이/" + p for p in got)
    for got in d["구실"].values():
        yield from ("놀이/" + p for p in got)
    yield from ("놀이/" + d["옷장"][k] for k in ("닫힘", "열림"))
    for name, o in d["차림"].items():
        yield f"차림/{name}/서기/1.png"
        for got in o["구실"].values():
            yield from (f"차림/{name}/{p}" for p in got)


def write(root, d):
    path = os.path.join(root, CHAR, "놀이", "놀이.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(d if isinstance(d, str) else json.dumps(d, ensure_ascii=False))


def make(root, d=None):
    for m in BODY:
        png(root, f"{m}/1.png")
    good = data()
    for rel in pictures(good):
        png(root, rel)
    write(root, good if d is None else d)
    return root


@pytest.fixture
def root(tmp_path):
    return make(str(tmp_path / "팩"))


def rel(clip, root):
    return os.path.relpath(clip.files[0], os.path.join(root, CHAR)).replace("\\", "/")


# ------------------------------------------------ 읽기
def test_load_whole_shape(root):
    p = play.load(CHAR, root)
    assert set(p.items()) == set(THINGS) and set(p.outfits()) == set(OUTFITS)
    assert len(p.combos) == len(COMBOS)
    apple = p.items()["사과"]
    assert apple.props == {"먹을 것"} and apple.height == 20 and os.path.isfile(apple.image) and apple.auto
    assert p.items()["새싹"].wet_to == "꽃"
    assert not p.items()["국수"].auto and not p.items()["왕관"].auto  # 입는 것은 저절로 안 생긴다
    assert "젖어도 좋음" in p.outfits()["우비"].props
    assert p.wardrobe["키"] == 44 and os.path.isfile(p.wardrobe["열림"])
    assert rel(p.clip("먹음", item="사과"), root) == "놀이/장면/사과 먹기.png"
    assert rel(p.clip("올려다봄"), root) == "놀이/장면/올려다봄.png"
    assert p.clip("쥐고 놂", item="책").faces == "정면"
    assert p.clip("파닥", "곰").faces == "왼쪽"
    assert p.clip("파닥", "날개").faces == ""  # 이름이 같아도 다른 차림 그림이다


def test_role_with_many_pictures_takes_turns(root):
    p = play.load(CHAR, root)
    got = [rel(p.clip("뜸", "날개"), root)[-6:] for _ in range(4)]
    assert got == ["동동.png", "파닥.png"] * 2


def test_no_data_is_none(tmp_path):
    root = str(tmp_path)
    assert play.load("없는 캐릭터", root) is None
    png(root, "서기/1.png")
    assert play.load(CHAR, root) is None


@pytest.mark.parametrize("raw", ["", "{", "[]", "3", "null", '"글"', "{}", '{"물건": []}', '{"물건": {"a": 1}}',
                                 "[" * 20000, '{"물건": ' + '{"a":' * 20000, "\x00\x01"],
                         ids=lambda v: str(len(v)))
def test_broken_json_is_none(root, raw):
    write(root, raw)
    assert play.load(CHAR, root) is None


BAD = [None, True, 0, -1, 1e999, float("nan"), 10 ** 400, "", "글", "../x.png", [], [1], [[]], {}, {"a": []},
       {"": 1}, [None, {}], "\ud800"]


def test_any_broken_value_never_raises(root, monkeypatch):
    """자료의 칸마다 엉뚱한 값을 넣어 본다. 읽고, 읽힌 것으로 장면까지 나와야 한다."""
    good = data()

    def spots(node, path=()):
        yield path
        if isinstance(node, dict):
            for k in node:
                yield from spots(node[k], (*path, k))
        elif isinstance(node, list):
            for i in range(len(node)):
                yield from spots(node[i], (*path, i))

    seen = set()
    every = []
    for path in spots(good):  # 같은 모양의 칸은 하나씩만 (물건·차림 이름만 다른 칸)
        shape = tuple("*" if i == 1 and path[0] in ("물건", "차림") else k for i, k in enumerate(path))
        if path and shape not in seen:
            seen.add(shape)
            every.append(path)
    assert len(every) > 60
    folder = os.path.realpath(os.path.join(root, CHAR))
    raw = None
    monkeypatch.setattr(play, "_read", lambda path: raw)
    # 같은 경로를 디스크에서 되풀이해 묻지 않게만 한다 (답은 같다)
    known, find, layers = {}, play._picture, {}
    any_clip = pack.any_clip
    monkeypatch.setattr(play, "_picture", lambda *a: known[k] if (k := repr(a)) in known
                        else known.setdefault(k, find(*a)))
    monkeypatch.setattr(pack, "any_clip", lambda c, r, layer="": layers[layer] if layer in layers
                        else layers.setdefault(layer, any_clip(c, r, layer)))
    images = set()
    for path in every:
        for bad in BAD:
            raw = copy.deepcopy(good)
            node = raw
            for k in path[:-1]:
                node = node[k]
            node[path[-1]] = bad
            p = play.load(CHAR, root)
            if p is None:
                continue
            images.update(it.image for it in p.items().values())
            for c in p.combos:
                outfit = c.cond.get("차림")
                s = play.State(outfit=outfit if isinstance(outfit, str) else "", yard=("그루터기",))
                act = play.Act(c.kind, c.items[0] if c.items else "돌", sec=c.sec)
                assert play.decide(s, act, p, random.Random(1)).steps
    assert images and all(os.path.realpath(i).startswith(folder) for i in images)


def test_unknown_keys_are_dropped_line_by_line(root):
    d = data()
    d["새 칸"] = 1
    d["물건"]["사과"].update({"새 칸": 1, "성질": ["먹을 것", "모르는 성질"]})
    d["물건"]["그림 없음"] = {"그림": "물건/없음.png", "성질": ["먹을 것"]}
    d["물건"]["새싹"]["젖으면"] = "없는 물건"
    d["차림"]["유령"] = {"물건": "곰 옷"}            # 그림 폴더가 없다
    d["차림"]["곰"]["물건"] = "없는 물건"
    keep = {"한 일": "줌", "물건": "돌", "걸음": [{"구실": "갸웃", "새 칸": 3}]}
    d["조합"] = [keep,
               {**keep, "한 일": "모르는 일"},
               {**keep, "걸음": [{"구실": "갸웃", "길": "모르는 길"}]},
               {**keep, "걸음": [{"구실": "그림 없는 구실"}]},
               {**keep, "상태": {"모르는 조건": 1}},   # 조건만 빼면 아무 때나 맞아 버린다: 줄째 버린다
               {**keep, "기억": {"연달아 먹음": 3}},
               {**keep, "상태": {"차림": "유령"}}]
    write(root, d)
    p = play.load(CHAR, root)
    assert p.items()["사과"].props == {"먹을 것"}
    assert "그림 없음" not in p.items()
    assert "자라는 것" not in p.items()["새싹"].props and p.items()["새싹"].wet_to == ""
    assert "유령" not in p.outfits() and "곰" not in p.outfits()
    assert len(p.combos) == 1


def test_outside_paths_are_refused(root, tmp_path):
    outside = tmp_path / "밖.png"
    Image.new("RGBA", (4, 4)).save(outside)
    png(root, "차림/곰/장면/입음.png")
    for bad in ("../../밖.png", "../../../밖.png", str(outside), str(outside).replace("\\", "/"), "/밖.png",
                "물건\\사과.png", "물건/./사과.png", "물건//사과.png", "C:밖.png", "물건/사과.txt", "물건/사과.png\x00"):
        d = data()
        d["물건"]["돌"]["그림"] = bad
        d["물건"]["사과"]["구실"]["먹음"] = [bad]
        write(root, d)
        p = play.load(CHAR, root)
        assert "돌" not in p.items(), bad
        assert p.items()["사과"].roles == {}, bad
    d = data()
    d["구실"]["올려다봄"] = ["차림/곰/장면/입음.png", "서기/1.png"]   # 맨몸 구실에 차림 그림은 안 받는다
    d["차림"]["곰"]["구실"]["입음"] = ["놀이/장면/책 읽기.png", "서기/1.png"]  # 차림 구실은 차림 폴더 안에서만
    write(root, d)
    p = play.load(CHAR, root)
    assert [rel(c, root) for c in p.roles["올려다봄"]] == ["서기/1.png"]
    assert [rel(c, root) for c in p.outfits()["곰"].roles["입음"]] == ["차림/곰/서기/1.png"]


def test_pack_without_play_is_same_as_before(tmp_path):
    """놀이·차림 폴더가 더해져도 맨몸 쪽 고르기·캐릭터 목록은 그대로다."""
    a, b = str(tmp_path / "a"), make(str(tmp_path / "b"))
    for m in BODY:
        png(a, f"{m}/1.png")
    assert pack.characters(a) == pack.characters(b) == [CHAR]
    for m in pack.MOTIONS:
        x, y = (pack.pick_clip(CHAR, m, r, stable=True) for r in (a, b))
        assert rel(x, a) == rel(y, b) and x[2:] == y[2:] and not x.still and x.faces == ""


def test_real_name_words_are_plain():
    """규칙이 말하는 구실은 어느 팩에서나 그림이 나온다."""
    assert set(play.ROLE_MOTION.values()) <= set(pack.MOTIONS)
    assert set(play.SECS) <= set(play.ROLE_MOTION) | set(pack.MOTIONS)


# ------------------------------------------------ 저절로 생김
def test_next_spawn_gaps():
    rng = random.Random(3)
    first = play.next_spawn(None, 100, rng)
    assert first.at == 100 + 1800            # 켜고 30분
    for _ in range(50):
        assert 5400 <= play.next_spawn(first, 0, rng).at <= 9000        # 그 뒤로 1시간 반~2시간 반에 하나


def test_may_spawn():
    s, m = play.State(), play.Spawn(at=50)
    assert play.may_spawn(m, 50, state=s) and not play.may_spawn(m, 49, state=s)
    for kw in ("fullscreen", "away", "busy", "dino"):
        assert not play.may_spawn(m, 60, state=s, **{kw: True})
    for bad in (play.State(mood="오류"), play.State(spot="바닥"), play.State(yard=("사과",))):
        assert not play.may_spawn(m, 60, state=bad)


def test_spawns_go_round(root):
    """요즘 나온 것은 쉬어서 한두 가지로 안 쏠린다."""
    p = play.load(CHAR, root)
    auto = [n for n, i in p.items().items() if i.auto]
    count = {n: 0 for n in auto}
    for seed in range(40):
        rng, mem = random.Random(seed), play.Spawn()
        for i in range(40):
            n = play.pick_spawn(p, play.State(), mem, rng)
            assert n not in mem.seen[-2:]
            mem = play.replace(mem, last=n, seen=(*mem.seen, n))
            count[n] += 1
    food = [count[n] for n in auto if play.FOOD in p.props(n)]
    rest = [count[n] for n in auto if play.FOOD not in p.props(n)]
    for group in (food, rest):
        assert min(group) > max(group) * 0.75, count


def test_pick_spawn_mix(root):
    p, rng = play.load(CHAR, root), random.Random(5)
    got, last = [], ""
    for _ in range(3000):
        n = play.pick_spawn(p, play.State(), play.Spawn(last=last), rng)
        assert n != last and p.items()[n].auto
        got.append(n)
        last = n
    food = sum("먹을 것" in p.items()[n].props for n in got) / len(got)
    assert 0.55 < food < 0.65
    bear = [play.pick_spawn(p, play.State(outfit="왕관"), play.Spawn(), rng) for _ in range(1000)]
    assert 0.4 < bear.count("센베이") / 1000 < 0.6  # 차림이 따로 받는 것에서 절반


# ------------------------------------------------ 차림 기억
def test_outfit_file(tmp_path):
    f = str(tmp_path / "차림.json")
    assert play.outfit_get(CHAR, f) == ""
    play.outfit_set(CHAR, "곰", f)
    play.outfit_set("다른 떡", "왕관", f)
    assert (play.outfit_get(CHAR, f), play.outfit_get("다른 떡", f)) == ("곰", "왕관")
    play.outfit_set(CHAR, "", f)
    assert (play.outfit_get(CHAR, f), play.outfit_get("다른 떡", f)) == ("", "왕관")
    for raw in ("{", "[]", '{"차림": 3}', '{"차림": {"동글떡": []}}'):
        with open(f, "w", encoding="utf-8") as fh:
            fh.write(raw)
        assert play.outfit_get(CHAR, f) == ""
        play.outfit_set(CHAR, "곰", f)
        assert play.outfit_get(CHAR, f) == "곰"


def test_alone_time_file(tmp_path):
    f = str(tmp_path / "차림.json")
    assert play.alone_get(CHAR, f) == 0
    play.outfit_set(CHAR, "곰", f)
    play.alone_set(CHAR, 71.6, f)
    play.alone_set("다른 떡", 5, f)
    assert (play.alone_get(CHAR, f), play.alone_get("다른 떡", f), play.outfit_get(CHAR, f)) == (72, 5, "곰")
    play.outfit_set(CHAR, "왕관", f)              # 갈아입으면 처음부터 센다
    assert (play.alone_get(CHAR, f), play.alone_get("다른 떡", f)) == (0, 5)
    for raw in ('{"그대로": 3}', '{"그대로": {"동글떡": "글"}}', '{"그대로": {"동글떡": -4}}', "{"):
        with open(f, "w", encoding="utf-8") as fh:
            fh.write(raw)
        assert play.alone_get(CHAR, f) == 0


def test_rain_pictures(root):
    assert play.load(CHAR, root).rain is None    # 안 적으면 물방울이 떨어진다
    good = data()
    one, two = [row["그림"] for row in list(good["물건"].values())[:2]]
    rows = [{"어두운 바": one, "키": 9999}, {"밝은 바": one, "어두운 바": two}, {"밝은 바": "없음.png"}, 3, None]
    write(root, {**good, "비": {"빗줄기": rows, "물방울": {"밝은 바": one}, "웅덩이": [{"그림": two, "키": 14}, {}, 3]}})
    rain = play.load(CHAR, root).rain
    a, b = rain["빗줄기"]                         # 못 쓰는 줄만 빠진다
    assert a["밝은 바"] == a["어두운 바"] and a["키"] == 300 and b["밝은 바"] != b["어두운 바"] and b["키"] == 154
    assert rain["물방울"]["키"] == 9 and [p["키"] for p in rain["웅덩이"]] == [14]
    write(root, {**good, "비": {"빗줄기": rows[:1]}})
    rain = play.load(CHAR, root).rain
    assert rain["물방울"] is None and rain["웅덩이"] == ()
    for bad in (None, 3, [], {"빗줄기": 3}, {"빗줄기": rows[2:]}, {"빗줄기": [{"밝은 바": "../../설정.json"}]},
                {"물방울": {"밝은 바": one}}):
        write(root, {**good, "비": bad})
        assert play.load(CHAR, root).rain is None


def test_outfit_file_stays_out_of_pack(monkeypatch, tmp_path):
    monkeypatch.setenv("CLAUDE_COOLDOWN_PACK", str(tmp_path / "팩") + os.sep)
    assert play.play_file() == str(tmp_path / "팩") + "_play.json"
    monkeypatch.delenv("CLAUDE_COOLDOWN_PACK")
    assert play.play_file() == os.path.join(os.path.expanduser("~"), ".claude_cooldown_play.json")


# ------------------------------------------------ 팩 넣기·내보내기
def test_pack_file_carries_play_and_outfits(root, tmp_path):
    pack._write_json(os.path.join(root, CHAR, "차림", "곰", "서기", pack.META),
                     {"그림": {"1.png": {"보는 쪽": "왼쪽"}}})
    dest = pack.export_pack(CHAR, str(tmp_path / "x.zip"), root)
    other = str(tmp_path / "받는 곳")
    name = pack.import_pack(dest, other)
    a, b = play.load(CHAR, root), play.load(name, other)
    assert set(a.items()) == set(b.items()) and set(a.outfits()) == set(b.outfits())
    assert len(a.combos) == len(b.combos) and b.wardrobe
    assert b.rest("곰").faces == "왼쪽"

    def files(r):
        return sorted(os.path.relpath(os.path.join(d, f), r) for d, _s, fs in os.walk(r) for f in fs)

    assert files(root) == files(other)


@pytest.mark.parametrize("entry", ["팩/놀이/물건/더/a.png", "팩/차림/a.png/서기", "팩/차림/_곰/서기/a.png",
                                   "팩/놀이/../a.png", "팩/놀이/물건/a.exe"])
def test_import_refuses_odd_play_paths(tmp_path, entry):
    import io
    import zipfile

    buf = io.BytesIO()
    Image.new("RGBA", (4, 4), (1, 2, 3, 255)).save(buf, "PNG")
    z = str(tmp_path / "z.zip")
    with zipfile.ZipFile(z, "w") as f:
        f.writestr(pack.PACK_MANIFEST, json.dumps({"형식": 1, "캐릭터": "팩"}))
        f.writestr("팩/서기/a.png", buf.getvalue())
        f.writestr(entry, buf.getvalue())
    with pytest.raises(pack.PackError):
        pack.import_pack(z, str(tmp_path / "r"))
    assert not pack.all_characters(str(tmp_path / "r"))


@pytest.mark.parametrize("raw", ["{", "[" * 20000, '{"물건": "\\ud800"}'], ids=["괄호", "깊음", "못 적는 글자"])
def test_import_refuses_broken_play_json(root, tmp_path, raw):
    import zipfile

    z = str(tmp_path / "z.zip")
    with zipfile.ZipFile(z, "w") as f:
        f.writestr(pack.PACK_MANIFEST, json.dumps({"형식": 1, "캐릭터": "팩"}))
        f.write(os.path.join(root, CHAR, "서기", "1.png"), "팩/서기/1.png")
        f.writestr("팩/놀이/놀이.json", raw)
    with pytest.raises(pack.PackError, match="놀이"):
        pack.import_pack(z, str(tmp_path / "r"))


# ------------------------------------------------ 그림마다 크기 · 무대가 바로 쓰는 구실
def test_picture_size_is_read_and_bounded(root):
    d = data()
    d["그림"]["장면/책 읽기.png"] = {"크기": 1.3}
    d["그림"]["장면/꽃 들기.png"] = {"크기": 99}
    d["그림"]["장면/우산 쓰기.png"] = {"크기": "크게"}
    write(root, d)
    pack._write_json(os.path.join(root, CHAR, "차림", "곰", "서기", "움직임.json"), {"그림": {"1.png": {"크기": 1.4}}})
    p = play.load(CHAR, root)
    assert p.clip("쥐고 놂", item="책").size == 1.3
    assert p.clip("쥐고 놂", item="꽃").size == pack.SIZE_MAX and p.clip("쥐고 놂", item="우산").size == 1.0
    stand = p.rest("곰")
    assert stand.size == 1.4 and stand.effect == pack.DEFAULT_FX["서기"][0]  # 크기만 적으면 기본 효과 그대로
    assert p.motion("끌림", "곰").size == 1.4                              # 빌려 온 것도 같은 크기


def test_own_standing_and_undressing_pictures(root):
    d = data()
    d["구실"]["서기"] = ["장면/올려다봄.png"]
    d["차림"]["갓"]["구실"]["벗음"] = ["장면/덜덜.png"]
    write(root, d)
    p = play.load(CHAR, root)
    assert rel(p.stand(play.State()), root) == "놀이/장면/올려다봄.png"
    assert rel(p.stand(play.State(outfit="곰")), root).startswith("차림/곰/")
    for outfit, own in (("갓", True), ("곰", False)):
        s = play.State(outfit=outfit)
        sc = play.decide(s, play.Act(play.STRIP), p, random.Random(1))
        assert rel(p.step_clip(sc.steps[0]), root).startswith("차림/갓/") is own
        assert play.settle(s, play.Act(play.STRIP), sc).outfit == ""


# ------------------------------------------------ 눌러서 파먹기 · 서랍 · 왼쪽 끝 시험
BITES = [{"누르면": ["장면/한 입.png"], "그다음": ["장면/한 입 뒤.png"]}, {"누르면": ["장면/두 입.png"]},
         {"누르면": ["장면/세 입.png"]}]


def bitten(root, rows=None):
    """세 번 눌러 파먹는 차림이 든 자료."""
    d = data()
    d["차림"]["찐빵"]["파먹기"] = BITES if rows is None else rows
    for row in BITES:
        for got in row.values():
            png(root, f"차림/찐빵/{got[0]}")
    write(root, d)
    return play.load(CHAR, root)


def test_bites_go_one_by_one(root):
    p = bitten(root)
    assert len(p.bites("찐빵")) == 3 and p.bites("곰") == ()
    names = [rel(p.clip("파먹음", "찐빵", stage=s), root) for s in ("", "1", "2")]
    assert [n.split("/")[-1] for n in names] == ["한 입.png", "두 입.png", "세 입.png"]
    rests = [rel(p.rest("찐빵", s), root).split("/")[-1] for s in ("", "1", "2", "먹음")]
    assert rests == ["1.png", "한 입 뒤.png", "한 입 뒤.png", "빼꼼.png"]     # 안 적힌 단계는 앞 단계 그림
    assert [p.eaten("찐빵", s) for s in ("", "1", "2", "먹음", "9", "이상")] == [0, 1, 2, 3, 0, 0]


def test_broken_bites_are_dropped(root):
    p = bitten(root, [{"그다음": ["장면/한 입 뒤.png"]}, 3, {"누르면": ["없는 그림.png"]}, {"누르면": ["장면/두 입.png"]}])
    assert len(p.bites("찐빵")) == 1
    assert len(bitten(root, "세 번").bites("찐빵")) == 1        # 못 읽으면 「제 몸 먹음」 한 번


@pytest.mark.parametrize("bad", [None, {}, {"누르는 곳": [1, 2, 3]}, {"칸": []}, {"칸": "여섯"}, {"그림": "없음.png"},
                                 {"누르는 곳": [1, 2, 0, 4]}])
def test_drawer_reads_or_is_absent(root, bad):
    d = data()
    good = {"그림": "물건/장 열림.png", "누르는 곳": [1, 18, 10, 4], "칸": [[3, 22, 5], [8, 22, 5], ["x", 2, 3]]}
    d["옷장"]["서랍"] = bad and {**good, **bad} if bad != {} else {}
    write(root, d)
    assert play.load(CHAR, root).wardrobe["서랍"] is None
    d["옷장"]["서랍"] = good
    write(root, d)
    got = play.load(CHAR, root).wardrobe["서랍"]
    assert got["누르는 곳"] == (1, 18, 10, 4) and got["칸"] == ((3, 22, 5), (8, 22, 5))


def test_left_end_trial_is_off_unless_written(root):
    assert play.load(CHAR, root).tryout is False
    for value, want in ((True, True), (False, False), ("예", False), (1, False)):
        write(root, {**data(), "왼쪽 끝 시험": value})
        assert play.load(CHAR, root).tryout is want


def test_notes_keep_each_other(tmp_path):
    path = str(tmp_path / "play.json")
    play.outfit_set("가", "곰", path, after=321.4)
    play.note_set("가", {"단계": "2", "서랍 차례": "사과"}, path)
    play.outfit_set("나", "왕관", path)
    assert play.note_get("가", "벗는 때", 0, path) == 321 and play.note_get("가", "단계", "", path) == "2"
    assert play.note_get("가", "단계", 0, path) == 0          # 꼴이 다르면 기본값
    play.outfit_set("가", "", path)                            # 벗으면 그 차림의 것만 비고 차례는 남는다
    assert play.note_get("가", "단계", "", path) == "" and play.note_get("가", "벗는 때", 0, path) == 0
    assert play.note_get("가", "서랍 차례", "", path) == "사과" and play.outfit_get("나", path) == "왕관"


def test_still_clip_reads_only_its_first_frame(tmp_path):
    from PIL import Image
    path = str(tmp_path / "둘.gif")
    a, b = Image.new("RGBA", (9, 9), "red"), Image.new("RGBA", (9, 9), "blue")
    a.save(path, save_all=True, append_images=[b], duration=[80, 120])
    assert len(pack.read_frames(path)) == 2
    first = pack.read_frames(path, 1)
    assert len(first) == 1 and first[0][1] == 80 and first[0][0].getpixel((4, 4))[:3] == (255, 0, 0)
