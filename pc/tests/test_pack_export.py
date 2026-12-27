"""폰으로 보낼 캐릭터팩(`cooldown_pack_export`) 시험. 화면·tk 없이 돈다. 사용자 팩은 안 건드린다."""
import hashlib
import io
import json
import math
import os
import re
import sys
import zipfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]

import cooldown_pack as pack  # noqa: E402
import cooldown_pack_export as ex  # noqa: E402
import cooldown_play as play  # noqa: E402
import play_cases  # noqa: E402
from PIL import Image  # noqa: E402


def _png(path, color=(200, 80, 80, 255), size=(20, 24)):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.new("RGBA", size, color).save(path)


def _anim(path, durations=(120, 40, 300)):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    frames = [Image.new("RGBA", (30, 30), (40 * i, 90, 160, 255)) for i in range(len(durations))]
    frames[0].save(path, "WEBP", save_all=True, append_images=frames[1:], duration=list(durations),
                   loop=0, lossless=True)


def _read(path):
    z = zipfile.ZipFile(path)
    return z, json.loads(z.read(ex.MANIFEST).decode("utf-8"))


@pytest.fixture
def root(tmp_path):
    r = str(tmp_path / "팩")
    _png(os.path.join(r, "떡", "서기", "a.png"))
    _anim(os.path.join(r, "떡", "놀람", "b.webp"))
    pack._write_json(os.path.join(r, "떡", "설정.json"), {"보는 쪽": "왼쪽"})
    _png(os.path.join(r, "구름", "서기", "a.png"), (10, 200, 10, 255))
    pack.set_active("구름", r)
    return r


def test_exports_every_character_with_phone_motions(root, tmp_path):
    dest = ex.export(str(tmp_path / ("x" + ex.SUFFIX)), root=root)
    z, m = _read(dest)
    assert m["형식"] == ex.FORMAT and m["바 캐릭터"] == "구름"
    names = [c["이름"] for c in m["캐릭터"]]
    assert sorted(names) == ["구름", "떡"]
    ddeok = next(c for c in m["캐릭터"] if c["이름"] == "떡")
    assert ddeok["보는 쪽"] == "왼쪽"
    # 빈 동작도 빌려 와서 폰이 쓰는 동작이 다 찬다 (PC 가 모르는 이름은 안 담는다)
    assert set(ddeok["동작"]) == set(ex.motions())
    assert set(ex.motions()) <= set(pack.MOTIONS)


def test_sheet_matches_info_and_keeps_frame_lengths(root, tmp_path):
    dest = ex.export(str(tmp_path / "x.zip"), ["떡"], root=root)
    z, m = _read(dest)
    surprise = m["캐릭터"][0]["동작"]["놀람"][0]
    assert surprise["ms"] == [120, 40, 300]  # 움직이는 그림은 장면 길이 그대로
    with Image.open(io.BytesIO(z.read(surprise["그림"]))) as im:
        rows = -(-len(surprise["ms"]) // surprise["열"])
        assert im.size == (surprise["폭"] * surprise["열"], surprise["높이"] * rows)
    assert surprise["높이"] == ex.HEIGHT


def test_still_picture_gets_pc_effect(root, tmp_path):
    """고정 그림은 PC 와 같은 효과로 구워진다 (기절은 서기를 빌려 헤롱)."""
    dest = ex.export(str(tmp_path / "x.zip"), ["떡"], root=root)
    _z, m = _read(dest)
    table = m["캐릭터"][0]["동작"]
    assert len(table["서기"][0]["ms"]) == pack.fx_count("숨쉬기")
    assert len(table["기절"][0]["ms"]) == pack.fx_count("헤롱")


def test_same_picture_stored_once(root, tmp_path):
    dest = ex.export(str(tmp_path / "x.zip"), ["떡"], root=root)
    z, m = _read(dest)
    used = {e["그림"] for c in m["캐릭터"] for v in c["동작"].values() for e in v}
    pics = [n for n in z.namelist() if n != ex.MANIFEST]
    assert sorted(used) == sorted(pics)
    assert len(pics) < sum(len(v) for v in m["캐릭터"][0]["동작"].values())  # 빌린 것은 겹친다
    assert all(n.startswith("c0/") and n.isascii() for n in pics)


def test_only_chosen_and_errors(root, tmp_path):
    dest = ex.export(str(tmp_path / "x.zip"), ["구름", "없는애"], root=root)
    _z, m = _read(dest)
    assert [c["이름"] for c in m["캐릭터"]] == ["구름"]
    with pytest.raises(ex.ExportError):
        ex.export(str(tmp_path / "y.zip"), ["없는애"], root=root)
    with pytest.raises(ex.ExportError):
        ex.export(str(tmp_path / "z.zip"), root=str(tmp_path / "빈 팩"))
    assert not os.path.exists(str(tmp_path / "y.zip"))


def test_default_name(root):
    assert ex.default_name(["떡"], root) == "떡" + ex.SUFFIX
    assert ex.default_name(None, root) == "캐릭터 전부" + ex.SUFFIX


def test_user_pack_untouched(root, tmp_path):
    before = {p: os.path.getmtime(os.path.join(dp, p)) for dp, _d, fs in os.walk(root) for p in fs}
    ex.export(str(tmp_path / "x.zip"), root=root)
    after = {p: os.path.getmtime(os.path.join(dp, p)) for dp, _d, fs in os.walk(root) for p in fs}
    assert before == after


NEW_MOTIONS = ("어질", "헤롱", "끌림", "날아감", "헉헉", "꽈당", "허우적", "간지럼", "먹기")


def test_phone_motions_are_27_and_all_known():
    assert len(ex.PHONE_MOTIONS) == 27 and len(set(ex.PHONE_MOTIONS)) == 27
    assert set(NEW_MOTIONS) <= set(ex.PHONE_MOTIONS)
    assert ex.motions() == list(ex.PHONE_MOTIONS)  # PC 가 아는 이름이라 하나도 안 빠진다
    assert ex.FORMAT == 1


def test_new_motions_baked_with_borrowed_pictures(root, tmp_path):
    """그림은 서기·놀람뿐이어도 새 동작 아홉이 빌린 그림·씹는 장면으로 들어간다."""
    _z, m = _read(ex.export(str(tmp_path / "x.zip"), ["떡"], root=root))
    assert m["형식"] == 1
    table = m["캐릭터"][0]["동작"]
    for mo in NEW_MOTIONS:
        assert table.get(mo), mo
        assert table[mo][0]["ms"], mo
    assert len(table["먹기"][0]["ms"]) > 1  # 서기 그림을 씹는 장면으로 구움


# ================================================================ 놀이가 없는 캐릭터: 바이트까지 전과 같다
def _old_build(chars, root):
    """놀이가 생기기 전(0.85)의 굽기를 그대로 옮겨 둔 것. ★ 새 코드에 맞춰 고치지 않는다."""
    files, out = {}, []
    for i, char in enumerate(chars):
        table = {}
        for m in ex.PHONE_MOTIONS:
            clips = pack.candidates(char, m, root)[:6] or [pack.pick_clip(char, m, root, stable=True)]
            for clip in clips:
                frames, loop_from = pack.load_clip(clip, 180)
                frames = frames[:96]
                w, h = max(f.width for f, _ in frames), max(f.height for f, _ in frames)
                cols = max(1, min(len(frames), 4096 // w))
                if math.ceil(len(frames) / cols) * h > 4096:
                    frames = frames[:cols * (4096 // h)]
                board = Image.new("RGBA", (cols * w, math.ceil(len(frames) / cols) * h), (0, 0, 0, 0))
                for k, (f, _ms) in enumerate(frames):
                    board.paste(f, ((k % cols) * w + (w - f.width) // 2, (k // cols) * h + h - f.height))
                buf = io.BytesIO()
                board.save(buf, "WEBP", quality=88, method=4)
                name = f"c{i}/{hashlib.sha1(buf.getvalue()).hexdigest()[:16]}.webp"
                files.setdefault(name, buf.getvalue())
                table.setdefault(m, []).append(
                    {"폭": w, "높이": h, "열": cols, "ms": [int(ms) for _f, ms in frames],
                     "되감기": loop_from if 0 <= loop_from < len(frames) else 0, "그림": name})
        out.append({"이름": char, "폴더": f"c{i}", "보는 쪽": "오른쪽" if pack.faces_right(char, root) else "왼쪽",
                    "동작": table})
    return {"형식": 1, "바 캐릭터": pack.active(root), "캐릭터": out}, files


def test_without_play_the_bytes_are_as_before(root, tmp_path):
    _anim(os.path.join(root, "떡", "딴짓", "긴 것.webp"), (30,) * 110)  # 장면 한도에 걸리는 것까지
    pack._write_json(os.path.join(root, "떡", "서기", pack.META), {"그림": {"a.png": {"보는 쪽": "정면", "크기": 1.5}}})
    want, pics = _old_build(["구름", "떡"], root)
    with zipfile.ZipFile(ex.export(str(tmp_path / "x.zip"), root=root)) as z:
        assert z.namelist() == [ex.MANIFEST, *sorted(pics)]
        assert z.read(ex.MANIFEST) == json.dumps(want, ensure_ascii=False, indent=1).encode("utf-8")
        assert all(z.read(n) == data for n, data in pics.items())


# ================================================================ 놀이
SMALL = 40      # 시험에서는 작게 굽는다 (모양만 본다)


@pytest.fixture(scope="module")
def played(tmp_path_factory):
    """놀이가 다 든 시험 팩을 구운 것: (zip, 폰팩.json, PC 가 읽은 놀이, 진행 기록)."""
    home = tmp_path_factory.mktemp("놀이 굽기")
    root = play_cases.make(str(home / "팩"))
    _png(os.path.join(root, "가", "서기", "a.png"))  # 놀이가 없는 캐릭터도 같이 담는다
    seen = []
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(ex, "HEIGHT", SMALL)
        z, m = _read(ex.export(str(home / "x.zip"), root=root, progress=lambda a, b: seen.append((a, b))))
    yield z, m, play.load(play_cases.CHAR, root), seen
    z.close()


def _char(m, name=play_cases.CHAR):
    return next(c for c in m["캐릭터"] if c["이름"] == name)


def _pictures(node):
    """표 안의 그림들: 장면과 한 장."""
    if isinstance(node, dict):
        if isinstance(node.get("그림"), str):
            yield node
        for v in node.values():
            yield from _pictures(v)
    elif isinstance(node, list):
        for v in node:
            yield from _pictures(v)


def _sizes(z):
    return {n: Image.open(io.BytesIO(z.read(n))).size for n in z.namelist() if n != ex.MANIFEST}


def test_old_phone_app_takes_the_play_pack(played):
    """0.84 앱의 가져오기(`BuddyPack.kt`): 아는 이름만, 한도 안, 그림은 적힌 칸 수와 맞게."""
    z, m, _p, _ = played
    names = [n for n in z.namelist() if n != ex.MANIFEST]
    assert m["형식"] == 1 and all(re.fullmatch(r"c\d{1,2}/[0-9a-f]{16}\.webp", n) for n in names)
    assert len(names) < 3000 and sum(i.file_size for i in z.infolist()) < 150 * 2 ** 20
    assert max(i.file_size for i in z.infolist()) < 24 * 2 ** 20
    sizes = _sizes(z)
    for c in m["캐릭터"]:
        for e in (e for got in c["동작"].values() for e in got):
            assert e["그림"].startswith(c["폴더"] + "/") and 1 <= len(e["ms"]) <= 96
            assert all(1 <= ms <= 60_000 for ms in e["ms"]) and 0 <= e["되감기"] < len(e["ms"])


def test_table_and_pictures_match(played):
    z, m, _p, _ = played
    sizes, used = _sizes(z), set()
    for e in _pictures(m):
        used.add(e["그림"])
        n, cols = len(e.get("ms", [0])), e.get("열", 1)
        assert sizes[e["그림"]] == (e["폭"] * cols, e["높이"] * -(-n // cols))
    assert used == set(sizes)
    assert all(w * h * 4 <= ex.MAX_OPEN and max(w, h) <= ex.MAX_SHEET for w, h in sizes.values())


def test_play_table_is_what_pc_reads(played):
    _z, m, p, _ = played
    t = _char(m)["놀이"]
    assert list(t["물건"]) == list(p.items()) and list(t["차림"]) == list(p.outfits())  # 적힌 차례까지
    apple = t["물건"]["사과"]
    assert apple["키"] == 20 and apple["성질"] == ["먹을 것"] and apple["저절로"] and list(apple["구실"]) == ["먹음"]
    assert t["물건"]["새싹"]["젖으면"] == "꽃" and not t["물건"]["국수"]["저절로"]
    assert t["물건"]["책"]["구실"]["쥐고 놂"][0]["보는 쪽"] == "정면"
    assert t["차림"]["곰"]["구실"]["파닥"][0]["보는 쪽"] == "왼쪽"
    assert t["차림"]["우비"]["성질"] == ["입는 것", "젖어도 좋음"]
    assert len(t["조합"]) == len(p.combos) and [c["무게"] for c in t["조합"]] == [c.weight for c in p.combos]
    assert t["왼쪽 끝 시험"] is True and t["형식"] == 1
    assert "놀이" not in _char(m, "가") and set(_char(m, "가")["동작"]) == set(ex.PHONE_MOTIONS)


def test_closet_drawer_and_rain(played):
    _z, m, p, _ = played
    t = _char(m)["놀이"]
    shut, wide, drawer = t["옷장"]["닫힘"], t["옷장"]["열림"], t["옷장"]["서랍"]
    assert set(shut) == {"그림", "폭", "높이"} and (wide["폭"], wide["높이"]) == (12, 24)  # 테두리째 원래 크기
    assert t["옷장"]["자리"] == {n: list(v) for n, v in p.wardrobe["자리"].items()}
    assert drawer["칸"] == [list(v) for v in p.wardrobe["서랍"]["칸"]] and drawer["누르는 곳"] == [1, 18, 10, 5]
    line = t["비"]["빗줄기"][0]
    assert len(line["밝은 바"]["ms"]) == 3 and line["키"] == 154  # 움직이는 비는 장면째
    assert (line["밝은 바"]["폭"], line["밝은 바"]["높이"]) == (12, 24)
    assert t["비"]["물방울"]["키"] == 9 and t["비"]["웅덩이"][0]["그림"]["ms"]


def test_every_layer_has_every_motion(played):
    _z, m, p, _ = played
    c = _char(m)
    want = set(ex.motions(p))
    assert set(ex.PLAY_MOTIONS) < want and "하트" in want  # 조합이 이름으로 부르는 동작까지
    assert {r if r in pack.MOTIONS else play.ROLE_MOTION[r] for r in (*play.SECS, *play.ROLE_MOTION)} <= want
    assert set(c["동작"]) == want
    for name, o in c["놀이"]["차림"].items():
        assert set(o["동작"]) == want
        assert list(o["단계"]) == {"찐빵": ["먹음"], "겹빵": ["1", "2", "먹음"]}.get(name, [])
        assert all(set(s["동작"]) == want for s in o["단계"].values())


def test_no_naked_picture_in_an_outfit(played):
    """차림 칸의 그림은 맨몸 칸에 하나도 안 나온다 (시험 그림은 층마다 색이 다르다)."""
    _z, m, _p, _ = played
    c = _char(m)
    naked = {e["그림"] for e in _pictures([c["동작"], c["놀이"]["구실"], c["놀이"]["물건"]])}
    for name, o in c["놀이"]["차림"].items():
        assert not naked & {e["그림"] for e in _pictures(o)}, name


def test_eaten_look_is_kept_in_every_motion(played):
    _z, m, _p, _ = played
    o = _char(m)["놀이"]["차림"]["겹빵"]
    assert [bool(x["그다음"]) for x in o["파먹기"]] == [True, True, False] and not o["제 먹기"]
    stands = [o["단계"][s]["동작"]["서기"][0]["그림"] for s in ("1", "2", "먹음")]
    assert stands == [o["파먹기"][0]["그다음"][0]["그림"], o["파먹기"][1]["그다음"][0]["그림"],
                      o["구실"]["다음 서기"][0]["그림"]]
    assert o["단계"]["먹음"]["동작"]["축하"][0]["그림"] == o["구실"]["다음 축하"][0]["그림"]
    fresh = {e["그림"] for e in _pictures(o["동작"])}
    for s in o["단계"].values():
        assert not fresh & {e["그림"] for e in _pictures(s)}
    assert len(o["동작"]["먹기"][0]["ms"]) == pack.fx_count("쭈그러짐")  # 먹는 그림이 없는 층의 냠냠


def test_big_picture_is_baked_big(played):
    _z, m, _p, _ = played
    e = _char(m)["놀이"]["차림"]["왕관"]["구실"]["입음"][0]
    assert e["크기"] == 2.4 and e["높이"] == round(SMALL * 2.4)


def test_progress_ends_full(played):
    seen = played[3]
    assert [a for a, _ in seen] == list(range(1, len(seen) + 1)) and seen[-1][0] == seen[-1][1]


def _shots(n, size, ms=50):
    return [(Image.new("RGBA", size, (i % 256, 0, 0, 255)), ms) for i in range(n)]


def test_slim_keeps_length_and_loop():
    frames = _shots(79, (400, 150))
    got, loop = ex.slim(frames, 11)
    _data, info = ex.sheet(got)
    assert len(got) == 40 and loop == 6 and got[6][0] is frames[11][0]
    assert sum(info["ms"]) == 79 * 50 and len(info["ms"]) == 40
    assert info["폭"] * info["열"] * info["높이"] * -(-40 // info["열"]) * 4 <= ex.MAX_OPEN
    small = _shots(20, (50, 50))
    assert ex.slim(small, 3) == (small, 3)
    assert len(ex.slim(_shots(150, (50, 50)))[0]) == 75  # 장면이 많으면 뒤를 자르지 않고 솎는다


def test_slim_shrinks_what_cannot_be_thinned():
    (got, _), = ex.slim(_shots(1, (5000, 900)))[0]
    assert got.width <= ex.MAX_SHEET and got.width * got.height * 4 <= ex.MAX_OPEN
    assert abs(got.width / got.height - 5000 / 900) < 0.05


def test_big_closet_shrinks_with_its_spots(tmp_path):
    root = play_cases.make(str(tmp_path / "팩"))
    for f in ("장 닫힘", "장 열림", "장 서랍"):
        Image.new("RGBA", (3000, 2000), (9, 9, 9, 255)).save(os.path.join(root, play_cases.CHAR, "놀이", "물건", f + ".png"))
    p, files = play.load(play_cases.CHAR, root), {}
    got = ex._wardrobe(p.wardrobe, ex.Baker("c0", files))
    k = got["열림"]["폭"] / 3000
    assert 0.5 < k < 1 and got["열림"] == got["닫힘"] == got["서랍"]["그림"]
    assert got["열림"]["폭"] * got["열림"]["높이"] * 4 <= ex.MAX_OPEN
    x, y, h = p.wardrobe["자리"]["왕관"]
    assert got["자리"]["왕관"] == pytest.approx([x * k, y * k, h * k], abs=0.1)


def test_broken_picture_does_not_stop_the_play(tmp_path, monkeypatch):
    monkeypatch.setattr(ex, "HEIGHT", 16)
    root = play_cases.make(str(tmp_path / "팩"))
    home = os.path.join(root, play_cases.CHAR)
    for rel in ("놀이/장면/사과 먹기.png", "놀이/물건/돌.png", "차림/곰/장면/파닥.png"):
        with open(os.path.join(home, rel), "wb") as f:
            f.write(b"broken")
    b = ex.Baker("c0", {})
    t = ex.play_table(play.load(play_cases.CHAR, root), b)
    assert "돌" not in t["물건"] and t["물건"]["사과"]["구실"] == {} and "파닥" not in t["차림"]["곰"]["구실"]
