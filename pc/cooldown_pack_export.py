"""
폰으로 보낼 캐릭터팩 만들기 — 바 캐릭터 그림을 폰 앱이 바로 틀 수 있게 구워 zip 하나로 묶는다. Tk 없음.

그림은 서버·저장소·APK 어디에도 안 올린다(저작권). 이 파일을 카톡·USB 등으로 폰에 옮기고
폰 앱 옵션 > 「캐릭터팩 가져오기」에서 고르면 폰 앱 안에만 풀린다.

★ 폰은 효과를 따로 셈하지 않는다. **PC 엔진(`cooldown_pack.load_clip`)으로 장면을 미리 구워** 넣는다.
  그래서 고정 그림의 효과(통통·흔들·헤롱 …)·빌려 온 그림의 효과·움직이는 그림의 장면 길이가 PC 바와 같다.
  동작마다 후보를 장면 묶음 그림(가로세로 칸으로 늘어놓은 webp 한 장) + 장면 길이(ms) 목록으로 담는다.

    <이름>.zip
        폰팩.json   {"형식": 1, "바 캐릭터": "<이름>"|null,
                     "캐릭터": [{"이름": "..", "폴더": "c0", "보는 쪽": "오른쪽",
                                "동작": {"<동작>": [{"그림": "c0/<해시>.webp", "폭": w, "높이": h,
                                                    "열": 칸 수, "ms": [..], "되감기": n}]}}]}
        c0/<해시>.webp ...

- 동작 이름은 PC 폴더 이름 그대로다. 폰은 아는 이름만 쓰고 모르는 이름은 건너뛴다
  (PC 에 동작이 새로 생겨도 폰 앱을 안 고치면 그냥 안 쓰일 뿐이다).
- 담는 동작은 폰이 쓰는 것(`PHONE_MOTIONS`)과 PC 가 아는 것(`cooldown_pack.MOTIONS`)이 겹치는 것만.
  빈 동작은 PC 와 같이 빌려 온다(`pick_clip`). 같은 그림이 여러 동작에 쓰이면 파일은 한 번만 담는다.

놀이 자료(`놀이/놀이.json`)가 있는 캐릭터는 그 칸에 「놀이」 가 더 붙는다. 폰은 놀이.json 을 안 읽는다:
**PC 가 `cooldown_play.load` 로 걸러 읽고 그림까지 고른 결과**를 적는다. 새 파일 이름은 없다(그림은 다 `c0/<해시>.webp`).

    "놀이": {"형식": 1,
      "물건": {"<이름>": {"그림": <한 장>, "키": 21, "성질": [..], "구실": {"<구실>": [<장면>..]},
                         "젖으면": "", "흔들면": "", "저절로": true}},
      "구실": {"<구실>": [<장면>..]},
      "차림": {"<이름>": {"물건": "..", "성질": [물건 것까지 합친 것], "구실": {..},
                         "파먹기": [{"누르면": [<장면>..], "그다음": [<장면>..]}],
                         "제 먹기": false, "동작": {"<동작>": [<장면>..]},
                         "단계": {"1": {"동작": {..}}, "먹음": {"동작": {..}}}}},
      "조합": [{"한 일", "물건": [..], "성질", "상태": {..}, "그 밖": false, "초", "마다", "무게",
               "걸음": [{"구실", "초", "길", "빠르기", "좌우", "덧그림", "물건 순서", "누르면 다음", "되풀이",
                        "글자", "끝 글자", "가는 곳", "숨김"}],
               "바꿈": {"배부름": 0, "물건": "없앰", "바뀔 물건": "", "젖음", "쥔 것", "단계"}}],
      "옷장": {"닫힘": <한 장>, "열림": <한 장>, "키", "열림 키", "자리": {"<물건>": [x, y, 높이]},
               "서랍": {"그림": <한 장>, "누르는 곳": [x, y, w, h], "칸": [[x, y, 높이]..]} | null} | null,
      "비": {"빗줄기": [{"밝은 바": <장면>, "어두운 바": <장면>, "키"}..], "물방울": 같은 꼴 | null,
            "웅덩이": [{"그림": <장면>, "키"}..]} | null,
      "왼쪽 끝 시험": false}
    <장면> = 위의 동작 항목 + "보는 쪽"(오른쪽·왼쪽·정면, 늘 적힘) + "크기"(캐릭터 키의 몇 배). 비의 장면에는 둘이 없다
    <한 장> = {"그림", "폭", "높이"}

- 조합은 고르는 차례대로 적혀 있다. 「바꿈」 의 젖음·쥔 것·단계는 바꾸는 줄에만 있다.
- 놀이가 있는 캐릭터는 몸 「동작」 에 놀이가 대신 쓰는 동작(`PLAY_MOTIONS`)이 더 들고, 장면마다 보는 쪽·크기가 붙는다.
  폰은 단계가 있으면 그 단계의 「동작」, 없으면 차림의 「동작」, 맨몸이면 몸 「동작」 표만 찾으면 된다(표마다 다 차 있다).
- 놀이가 있는 캐릭터의 그림은 펼쳐서 `MAX_OPEN` 을 안 넘는다. 넘으면 장면을 두 장에 한 장으로 솎고 길이는 합친다.
- ★ 놀이가 없는 캐릭터의 칸과 그림은 놀이가 생기기 전과 바이트까지 같다(시험이 지킨다).
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import os
import zipfile

import cooldown_pack as pack
import cooldown_play as play

FORMAT = 1
MANIFEST = "폰팩.json"
SUFFIX = ".폰캐릭터팩.zip"
HEIGHT = 180          # 구울 높이(px). 폰은 이 그림을 늘이거나 줄여 그린다
MAX_SHEET = 4096      # 장면 묶음 그림 한 변 (폰 Bitmap 한도 안쪽)
MAX_FRAMES = 96       # 후보 하나의 장면 수 (넘으면 앞에서부터)
PER_MOTION = 6        # 동작 하나에 담는 후보 수 (평소 동작은 PC 가 16까지 둔다. 폰은 이만큼)
QUALITY = 88
MAX_OPEN = 12 * 1024 * 1024  # 놀이가 있는 캐릭터의 그림 한 장을 펼친 크기 (점 하나에 4바이트)
RAIN_FRAMES = 12      # 비 그림 하나의 장면 수 (PC `skins/rain.py` 의 `FRAMES` 와 같게)
# 폰이 쓰는 동작 27개 (android `wallpaper/Buddy.kt` 의 `MOTIONS` 와 같게 둔다)
PHONE_MOTIONS = ("서기", "딴짓", "걷기", "인사", "뛰기", "점프",
                 "놀람", "눌림", "짜증", "화남", "포기", "기절", "깡충", "깸",
                 "허둥", "잠", "축하", "자리비움",
                 # 폰다운 반응(흔들기·끌기·던지기·쓸기·충전). 형식 번호는 1 그대로: 옛 폰 앱은 모르는 이름을 버린다
                 "어질", "헤롱", "끌림", "날아감", "헉헉", "꽈당", "허우적", "간지럼", "먹기")
# 놀이가 제 그림이 없을 때 대신 쓰는 동작 (`cooldown_play.ROLE_MOTION`). 놀이가 있는 캐릭터에만 담는다
PLAY_MOTIONS = ("쳐다보기", "갸웃", "앉기", "빙글")
PLAY_FORMAT = 1


class ExportError(ValueError):
    """만들지 못한 까닭 (화면에 한 줄로 그대로 보여 준다)."""


def motions(p: "play.Play | None" = None) -> list[str]:
    """폰에 담을 동작들. 놀이가 있으면 놀이가 대신 쓰는 것과 조합이 이름으로 부르는 것까지."""
    known = set(pack.MOTIONS)
    out = [m for m in PHONE_MOTIONS if m in known]
    if p is not None:
        called = [st.role for c in p.combos for st in c.steps if st.role in known]
        out += [m for m in dict.fromkeys((*PLAY_MOTIONS, *called)) if m not in out]
    return out


def clips_for(char: str, motion: str, root: str = pack.PACK_DIR, layer: str = "") -> list:
    """폰에 담을 그 동작의 후보들. 제 것이 있으면 제 것(`PER_MOTION` 까지), 없으면 빌린 것 하나.
    `layer`(차림)를 주면 그 차림 안에서만 찾는다."""
    own = pack.candidates(char, motion, root, layer)
    if own:
        return own[:PER_MOTION]
    got = pack.pick_clip(char, motion, root, stable=True, layer=layer)
    return [got] if got else []


def play_clips(p: "play.Play", motion: str, outfit: str = "", stage: str = "") -> list:
    """놀이가 있는 캐릭터의 그 동작 후보들: `Play.motion` 이 트는 것과 같은 그림."""
    fixed = (p._after(outfit, stage)                                                # 파먹던 모습을 지킨다
             or stage == play.EATEN and p._own("다음 " + motion, outfit, "")          # 다 파먹은 뒤의 제 그림
             or motion == "먹기" and not pack.own(p.char, motion, p.root, layer=outfit))  # 서기를 쭈그렸다 폈다
    if fixed:
        got = p.motion(motion, outfit, stage)
        return [got] if got else []
    return clips_for(p.char, motion, p.root, outfit)


def sheet(frames) -> tuple[bytes, dict]:
    """[(RGBA, ms)] → (webp 바이트, 정보). 장면을 왼쪽 위부터 가로로 늘어놓는다."""
    from PIL import Image

    frames = frames[:MAX_FRAMES]
    w = max(f.width for f, _ in frames)
    h = max(f.height for f, _ in frames)
    cols = max(1, min(len(frames), MAX_SHEET // w))
    rows = math.ceil(len(frames) / cols)
    if rows * h > MAX_SHEET:  # 너무 길다: 들어가는 만큼만
        frames = frames[:cols * (MAX_SHEET // h)]
        rows = math.ceil(len(frames) / cols)
    out = Image.new("RGBA", (cols * w, rows * h), (0, 0, 0, 0))
    for i, (f, _ms) in enumerate(frames):
        # 바닥 가운데에 맞춰 놓는다 (fit_frames 가 이미 같은 크기로 맞춰 오지만 혹시 몰라)
        out.paste(f, ((i % cols) * w + (w - f.width) // 2, (i // cols) * h + h - f.height))
    buf = io.BytesIO()
    out.save(buf, "WEBP", quality=QUALITY, method=4)
    info = {"폭": w, "높이": h, "열": cols, "ms": [int(ms) for _f, ms in frames]}
    return buf.getvalue(), info


def bake_clip(clip, height: int = HEIGHT) -> tuple[bytes, dict] | None:
    """후보 하나 → (webp, 정보) . 못 읽는 그림이면 None."""
    try:
        frames, loop_from = pack.load_clip(clip, height)
    except Exception:
        return None
    if not frames:
        return None
    data, info = sheet(frames)
    info["되감기"] = loop_from if 0 <= loop_from < len(info["ms"]) else 0
    return data, info


# ---------------------------------------------------------------- 놀이가 있는 캐릭터
def _fits(n: int, w: int, h: int) -> bool:
    cols = max(1, min(n, MAX_SHEET // w))
    rows = math.ceil(n / cols)
    return n <= MAX_FRAMES and max(cols * w, rows * h) <= MAX_SHEET and cols * w * rows * h * 4 <= MAX_OPEN


def slim(frames: list, loop_from: int = 0) -> tuple[list, int]:
    """펼친 한 장이 한도에 들 때까지 두 장에 한 장으로 솎는다(길이는 합침). 되감는 자리에서는 안 섞는다.
    한 장씩만 남았는데도 크면 줄인다."""
    def half(part):
        return [(part[i][0], sum(ms for _, ms in part[i:i + 2])) for i in range(0, len(part), 2)]

    w, h = max(f.width for f, _ in frames), max(f.height for f, _ in frames)
    while not _fits(len(frames), w, h):
        head, tail = half(frames[:loop_from]), half(frames[loop_from:])
        if len(head) + len(tail) == len(frames):
            n = len(frames)
            k = min(1.0, MAX_SHEET / w, MAX_SHEET / h, math.sqrt(MAX_OPEN / (w * h * 4 * n))) * 0.98
            return [(f.resize((max(1, int(f.width * k)), max(1, int(f.height * k)))), ms) for f, ms in frames], loop_from
        frames, loop_from = head + tail, len(head)
    return frames, loop_from


class Baker:
    """놀이가 있는 캐릭터 하나의 그림을 구워 `files` 에 모은다. 같은 그림은 한 번만 굽는다."""

    def __init__(self, folder: str, files: dict, right: bool = True):
        self.folder, self.files, self.right = folder, files, right
        self.done: dict = {}

    def _put(self, data: bytes) -> str:
        name = f"{self.folder}/{hashlib.sha1(data).hexdigest()[:16]}.webp"
        self.files.setdefault(name, data)
        return name

    def _sheet(self, frames, loop_from: int = 0) -> dict:
        frames, loop_from = slim(frames, loop_from)
        data, info = sheet(frames)
        return dict(info, 되감기=loop_from if 0 <= loop_from < len(info["ms"]) else 0, 그림=self._put(data))

    def scene(self, clip) -> dict | None:
        """후보 하나 → <장면>. 못 읽는 그림이면 None."""
        key = (clip.files, clip.effect, clip.power, clip.gap, clip.still, clip.size, pack.kapow(clip), "<" in clip.key)
        if key not in self.done:
            try:
                frames, loop_from = pack.load_clip(clip, round(HEIGHT * clip.size))
                self.done[key] = self._sheet(frames, loop_from) if frames else None
            except Exception:  # noqa: BLE001  깨진 그림 하나는 빼고 간다
                self.done[key] = None
        got = self.done[key]
        return got and dict(got, **{"보는 쪽": clip.faces or ("오른쪽" if self.right else "왼쪽"), "크기": clip.size})

    def scenes(self, clips) -> list:
        return [got for c in clips if (got := self.scene(c))]

    def reel(self, path: str) -> dict | None:
        """비 그림: 테두리를 안 자르고(양 끝이 이어진다) 원래 크기로 담은 장면."""
        try:
            return self._sheet(pack.read_frames(path)[:RAIN_FRAMES])
        except Exception:  # noqa: BLE001
            return None

    @staticmethod
    def room(path: str) -> float:
        """그 그림 한 장이 한도에 들려면 몇 배로 줄여야 하나 (들면 1)."""
        from PIL import Image

        try:
            with Image.open(path) as f:
                w, h = f.size
        except Exception:  # noqa: BLE001
            return 1.0
        return min(1.0, MAX_SHEET / w, MAX_SHEET / h, math.sqrt(MAX_OPEN / (w * h * 4)))

    def still(self, path: str, k: float | None = None) -> dict | None:
        """물건·옷장: 첫 장을 테두리째 원래 크기로(한도를 넘으면 줄여) 담은 <한 장>."""
        from PIL import Image

        try:
            with Image.open(path) as f:
                im = f.convert("RGBA")
        except Exception:  # noqa: BLE001
            return None
        k = self.room(path) if k is None else k
        if k < 1:
            im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
        data, info = sheet([(im, 100)])
        return {"그림": self._put(data), "폭": info["폭"], "높이": info["높이"]}


def play_steps(p: "play.Play") -> int:
    """`play_table` 이 `step` 을 부르는 횟수."""
    layers = sum(1 + len(_stages(p, name)) for name in p.outfits())
    return len(p.items()) + layers * len(motions(p))


def _stages(p: "play.Play", outfit: str) -> list[str]:
    """파먹는 단계 이름들: 1, 2 …, 먹음."""
    n = len(p.bites(outfit))
    return [*map(str, range(1, n)), play.EATEN] if n else []


def play_table(p: "play.Play", b, step=lambda: None) -> dict | None:
    """놀이 자료 → 폰팩의 「놀이」 칸. `b` 는 `Baker` (시험은 그림을 안 굽는 것을 넘긴다)."""
    def roles(got: dict) -> dict:
        return {r: made for r, clips in got.items() if (made := b.scenes(clips))}

    def layer(outfit: str, stage: str = "") -> dict:
        out = {}
        for m in motions(p):
            if made := b.scenes(play_clips(p, m, outfit, stage)):
                out[m] = made
            step()
        return out

    def props(got) -> list:
        return [x for x in play.PROPS if x in got]

    items = {}
    for name, it in p.items().items():
        if image := b.still(it.image):
            items[name] = {"그림": image, "키": it.height, "성질": props(it.props), "구실": roles(it.roles),
                           "젖으면": it.wet_to, "흔들면": it.shake_to, "저절로": it.auto}
        step()
    if not items:
        return None
    outfits = {}
    for name, o in p.outfits().items():
        bites = [{"누르면": b.scenes(tap), "그다음": b.scenes(then)} for tap, then in p.bites(name)]
        row = {"물건": o.item, "성질": props(o.props), "구실": roles(o.roles),
               "파먹기": bites, "제 먹기": pack.own(p.char, "먹기", p.root, layer=name),
               "동작": layer(name), "단계": {s: {"동작": layer(name, s)} for s in _stages(p, name)}}
        if row["동작"] and o.item in items and all(x["누르면"] for x in bites):
            outfits[name] = row
    return {"형식": PLAY_FORMAT, "물건": items, "구실": roles(p.roles), "차림": outfits,
            "조합": [_combo(c) for c in p.combos], "옷장": _wardrobe(p.wardrobe, b), "비": _rain(p.rain, b),
            "왼쪽 끝 시험": p.tryout}


def _combo(c: "play.Combo") -> dict:
    steps = [{"구실": s.role, "초": s.sec, "길": s.path, "빠르기": s.pace, "좌우": s.face, "덧그림": s.fx,
              "물건 순서": s.layer, "누르면 다음": s.tap, "되풀이": s.loop, "글자": s.text, "끝 글자": s.last,
              "가는 곳": s.target, "숨김": s.hide} for s in c.steps]
    change = {"배부름": c.full, "물건": c.op, "바뀔 물건": c.to}
    change.update({k: v for k, v in (("젖음", c.wet), ("쥔 것", c.held), ("단계", c.stage)) if v is not None})
    return {"한 일": c.kind, "물건": list(c.items), "성질": c.prop, "상태": c.cond, "그 밖": c.rest,
            "초": c.sec, "마다": c.every, "무게": c.weight, "걸음": steps, "바꿈": change}


def _wardrobe(w: dict | None, b) -> dict | None:
    """옷장. 그림을 줄이면 세 장을 같은 배수로 줄이고 그림 안의 자리도 같이 줄인다."""
    if not w:
        return None
    drawer = w["서랍"]
    paths = [w["닫힘"], w["열림"], *([drawer["그림"]] if drawer else [])]
    k = min(b.room(x) for x in paths)
    whole = [b.still(x, k) for x in paths]
    if not all(whole[:2]):
        return None

    def at(v):
        return [round(x * k, 1) for x in v]

    return {"닫힘": whole[0], "열림": whole[1], "키": w["키"], "열림 키": w["열림 키"],
            "자리": {n: at(v) for n, v in w["자리"].items()},
            "서랍": {"그림": whole[2], "누르는 곳": at(drawer["누르는 곳"]), "칸": [at(v) for v in drawer["칸"]]}
            if drawer and whole[2] else None}


def _rain(r: dict | None, b) -> dict | None:
    if not r:
        return None

    def tile(x):
        got = x and [b.reel(x[k]) for k in ("밝은 바", "어두운 바")]
        return {"밝은 바": got[0], "어두운 바": got[1], "키": x["키"]} if got and all(got) else None

    lines = [t for x in r["빗줄기"] if (t := tile(x))]
    pools = [{"그림": got, "키": x["키"]} for x in r["웅덩이"] if (got := b.reel(x["그림"]))]
    return {"빗줄기": lines, "물방울": tile(r["물방울"]), "웅덩이": pools} if lines else None


# ---------------------------------------------------------------- 묶기
def build(chars: list[str], root: str = pack.PACK_DIR, progress=None) -> tuple[dict, dict]:
    """(폰팩.json 내용, {zip 안 이름: 바이트}). `progress(한 일, 할 일)` 을 이따금 부른다."""
    plays = {c: play.load(c, root) for c in chars}
    todo = sum(len(motions(p)) + (play_steps(p) if p else 0) for p in plays.values())
    files: dict[str, bytes] = {}
    out_chars = []
    done = 0

    def step():
        nonlocal done
        done += 1
        if progress:
            progress(done, todo)

    for i, char in enumerate(chars):
        folder, p = f"c{i}", plays[char]
        right = pack.faces_right(char, root)
        baker = Baker(folder, files, right)
        table: dict[str, list] = {}
        for m in motions(p):
            entries = baker.scenes(play_clips(p, m)) if p else _plain(char, m, root, folder, files)
            if entries:
                table[m] = entries
            step()
        got = play_table(p, baker, step) if p else None
        if table:
            out_chars.append({"이름": char, "폴더": folder, "보는 쪽": "오른쪽" if right else "왼쪽",
                              "동작": table, **({"놀이": got} if got else {})})
    if not out_chars:
        raise ExportError("그림 없는 캐릭터")
    now = pack.active(root)
    manifest = {"형식": FORMAT, "바 캐릭터": now if now in [c["이름"] for c in out_chars] else None,
                "캐릭터": out_chars}
    return manifest, files


def _plain(char: str, motion: str, root: str, folder: str, files: dict) -> list:
    """놀이가 없는 캐릭터의 동작 하나. ★ 나오는 바이트를 바꾸지 않는다."""
    entries = []
    for clip in clips_for(char, motion, root):
        got = bake_clip(clip)
        if not got:
            continue
        data, info = got
        name = f"{folder}/{hashlib.sha1(data).hexdigest()[:16]}.webp"
        files.setdefault(name, data)
        entries.append(dict(info, 그림=name))
    return entries


def export(dest: str, chars: list[str] | None = None, root: str = pack.PACK_DIR, progress=None) -> str:
    """폰으로 보낼 팩을 `dest` 에 저장한다. `chars` 가 없으면 넣어 둔 캐릭터 전부."""
    have = pack.characters(root)
    chars = have if chars is None else [c for c in chars if c in have]
    if not chars:
        raise ExportError("넣어 둔 캐릭터 없음")
    manifest, files = build(chars, root, progress)
    write_zip(dest, manifest, files)
    return dest


def write_zip(dest: str, manifest: dict, files: dict) -> None:
    """구운 것을 zip 으로 묶는다. 적는 때를 안 담아 **같은 그림이면 파일이 바이트까지 같다**
    (자동 보내기 `cooldown_pack_sync` 가 이 파일의 해시로 바뀌었는지 안다)."""
    def put(z, name: str, data) -> None:
        z.writestr(zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)), data)  # webp 는 이미 눌려 있어 그냥 담는다

    tmp = dest + ".쓰는중"
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
            put(z, MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=1))
            for name, data in sorted(files.items()):
                put(z, name, data)
        os.replace(tmp, dest)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def default_name(chars: list[str] | None, root: str = pack.PACK_DIR) -> str:
    """저장 창에 미리 넣을 이름: 한 명이면 그 이름, 여럿이면 「캐릭터 전부」."""
    chars = pack.characters(root) if chars is None else chars
    return (chars[0] if len(chars) == 1 else "캐릭터 전부") + SUFFIX


if __name__ == "__main__":
    import sys
    import time

    dest = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.getcwd(), default_name(None))
    t0 = time.time()
    export(dest, progress=lambda a, b: print(f"\r{a}/{b}", end="", flush=True))
    print(f"\n{dest} · {os.path.getsize(dest) / 1024 / 1024:.1f}MB · {time.time() - t0:.1f}초")
