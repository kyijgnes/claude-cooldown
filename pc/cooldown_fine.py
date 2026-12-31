"""
바 캐릭터의 **세부 반응** 순수 로직: 손길마다 다른 그림 고르기 · 매달린 몸의 흔들림 셈. Tk 없음.

캐릭터 폴더에 `세부/움직임.json` 과 그림이 있는 팩만 쓴다. 없으면 `load` 가 None 이고 바 캐릭터는 전과 똑같이 돈다.

    <캐릭터>/세부/<이름>.webp        한 폴더에 모두 (이름은 자유)
    <캐릭터>/세부/움직임.json
        {"기준 높이": 184,
         "몸 가운데": {"a.webp": 0.6, "서기/서기.webp": 0.55},
         "자리": {"기본": [["꼬리", [왼, 위, 오른, 아래]], ...], "<동작이나 그림 이름>": [...]},
         "반응": {"<때>": [{"그림": "a.webp" 또는 [...], <조건>, "재생": "한 번", "다음": "b.webp", "다시": 3,
                            "격자": [["몸", 7], ["꼬리", 5]], "잡는 점": [0.5, 0.1]}, ...]},
         "흔들림": {"기울기": 10, "늘어남": 0.12}}

- 「때」는 동작 이름(`cooldown_pack.MOTIONS`)이나 `EVENTS`. 줄은 위에서부터 보고 조건이 다 맞는 첫 줄이 이긴다.
  맞는 줄이 없으면 그 동작의 원래 그림이 나온다.
- 조건(`CONDS`)은 글자 하나·글자 목록·수 하나·[최소, 최대]. 모르는 조건이 적힌 줄은 버린다
  (조건을 모른 채 트는 것보다 안 트는 것이 낫다).
- 좌표는 전부 **판**(그림 파일 한 장의 네모) 기준 0~1, 오른쪽을 보는 그림에서 잰다. 판의 맨 아래가 바닥이고,
  몸 가운데는 「몸 가운데」에 적은 가로 자리(안 적으면 0.5)다. 「기준 높이」 px 가 바 높이가 된다:
  모든 그림이 한 배율·한 발 자리라 바뀔 때 몸이 커지거나 튀지 않는다. 원래 동작 그림은 「몸 가운데」에
  `<동작>/<파일>` 로 적은 것만 그렇게 놓고, 안 적은 것은 전처럼 테두리를 걷어 맞춘다.
- `모델.json` 이 있는 팩은 「그림」 대신 「인형」에 자세 이름(하나나 여럿)을 적는다. 자세는 같은 파일의 「자세」에 있고
  움직임은 `cooldown_puppet` 이 셈한다. 이때 「자리」의 네모는 0~1 이 아니라 발에서 잰 무대 px 이고 몸 이름별로 적는다.
- 「격자」는 시간이 아니라 값으로 장을 고르는 그림이다(뒤 축이 먼저 돈다). 축은 `AXES`.
"""

from __future__ import annotations

import math
import os
import random

import cooldown_pack as pack
import cooldown_puppet as puppet

FOLDER = "세부"
# 동작 이름 말고 더 있는 「때」
EVENTS = ("누름", "눌림뗌", "잡음", "급멈춤", "홱", "벽튕김", "바닥튕김", "놓임", "돌아옴", "앉아서누름", "떠남",
          "맴돎", "지나감", "잠결", "사냥", "눈싸움", "한도풀림")
WORDS = ("자리", "방향", "결", "사용량")
NUMBERS = ("번", "같은 자리", "간격", "단계", "마음", "초", "멈춘 초", "빠르기", "튕김", "높이", "시각",
           "삐짐", "흔든 만큼", "들림")
CONDS = WORDS + NUMBERS
AXES = {"몸": -1.0, "꼬리": -1.0, "시선가로": -1.0, "시선세로": -1.0, "오르내림": -1.0, "눌림": 0.0}  # 축: 가장 작은 값
GRID_MAX = 15       # 축 하나의 단계 수
ROWS_MAX = 64       # 「때」 하나의 줄 수
PLACES_MAX = 12
GRAIN = ("결대로", "거꾸로", "비빔")
TILT, STRETCH = 10.0, 0.12      # 코드가 더 기울이는 도 · 늘고 줄어드는 몫
TILT_MAX, STRETCH_MAX = 25.0, 0.2
BASE_MIN, BASE_MAX = 16, 2000

HEART_MAX = 2.0         # 마음의 끝
HEART_HALF = 180.0      # 마음이 반으로 옅어지는 초


# ---------------------------------------------------------------- 설정 읽기
NUM_MAX = 1e12


def _num(v) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not abs(v) <= NUM_MAX:     # inf·nan·float 가 못 담는 큰 정수도 여기서 걸린다
        return None
    return float(v)


def _pair(v, lo=-1e9, hi=1e9):
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        return None
    a, b = _num(v[0]), _num(v[1])
    return None if a is None or b is None or not (lo <= a <= hi and lo <= b <= hi) else (a, b)


def _names(v) -> list:
    v = [v] if isinstance(v, str) else v
    return [n for n in v if pack._pic_name(n)] if isinstance(v, list) else []


def _clean_row(got) -> dict | None:
    """줄 하나. 그림이 없거나 모르는 칸·틀린 조건이 있으면 None."""
    if not isinstance(got, dict):
        return None
    dolls = got.get("인형", [])
    dolls = [dolls] if isinstance(dolls, str) else dolls
    pics = _names(got.get("그림"))
    if dolls:
        if not isinstance(dolls, list) or pics or not all(isinstance(d, str) and d for d in dolls):
            return None
        row: dict = {"인형": dolls}
    elif pics:
        row = {"그림": pics if len(pics) > 1 else pics[0]}
    else:
        return None
    for k, v in got.items():
        if k in ("그림", "인형"):
            continue
        if k in WORDS:
            words = [v] if isinstance(v, str) else v
            if not isinstance(words, list) or not words or not all(isinstance(w, str) for w in words):
                return None
            row[k] = words if len(words) > 1 else words[0]
        elif k in NUMBERS:
            one = _num(v)
            two = _pair(v)
            if one is None and two is None:
                return None
            row[k] = one if two is None else list(two)
        elif k == "재생":
            if v in ("한 번", "되풀이"):
                row[k] = v
        elif k == "다음":
            if isinstance(v, str) if dolls else pack._pic_name(v):
                row[k] = v
        elif k == "다시":
            if isinstance(v, int) and not isinstance(v, bool) and 0 < v < 1000:
                row[k] = v
        elif k == "잡는 점":
            if _pair(v, 0, 1):
                row[k] = list(_pair(v, 0, 1))
        elif k == "격자":
            grid = [[a[0], a[1]] for a in v if isinstance(a, (list, tuple)) and len(a) == 2 and a[0] in AXES
                    and isinstance(a[1], int) and not isinstance(a[1], bool) and 1 <= a[1] <= GRID_MAX] \
                if isinstance(v, list) and all(isinstance(a, (list, tuple)) and a and isinstance(a[0], str)
                                               for a in v) else []
            if not grid or len(grid) != len(v):
                return None
            row[k] = grid
        elif k != "메모":
            return None
    return row


def clean(got) -> dict:
    """`세부/움직임.json` 을 약속대로 걸러 낸다. 틀린 것은 없는 것처럼 버린다."""
    out: dict = {"몸 가운데": {}, "자리": {}, "반응": {}}
    if not isinstance(got, dict):
        return out
    base = _num(got.get("기준 높이"))
    if base is not None and BASE_MIN <= base <= BASE_MAX:
        out["기준 높이"] = base
    mids = got.get("몸 가운데")
    for name, v in (mids.items() if isinstance(mids, dict) else ()):
        v, parts = _num(v), str(name).split("/")
        if v is not None and 0 < v < 1 and pack._pic_name(parts[-1]) \
                and (len(parts) == 1 or len(parts) == 2 and parts[0] in pack.MOTIONS):
            out["몸 가운데"][name] = v
    places = got.get("자리")
    for pose, rows in (places.items() if isinstance(places, dict) else ()):
        keep = []
        for r in rows if isinstance(rows, list) else ():
            if not isinstance(r, (list, tuple)) or len(r) != 2 or not isinstance(r[0], str) or not r[0] \
                    or not isinstance(r[1], (list, tuple)) or len(r[1]) != 4:
                continue
            box = [_num(v) for v in r[1]]
            if None not in box and box[0] < box[2] and box[1] < box[3]:
                keep.append([r[0], box])
        if keep and isinstance(pose, str):
            out["자리"][pose] = keep[:PLACES_MAX]
    acts = got.get("반응")
    for when, rows in (acts.items() if isinstance(acts, dict) else ()):
        if when not in EVENTS and when not in pack.MOTIONS:
            continue
        keep = [r for r in map(_clean_row, rows if isinstance(rows, list) else ()) if r]
        if keep:
            out["반응"][when] = keep[:ROWS_MAX]
    poses = puppet.clean_poses(got.get("자세"))
    if poses:
        out["자세"] = poses
    sway = got.get("흔들림")
    if isinstance(sway, dict):
        keep = {}
        for k, most in (("기울기", TILT_MAX), ("늘어남", STRETCH_MAX)):
            v = _num(sway.get(k))
            if v is not None and 0 <= v <= most:
                keep[k] = v
        if keep:
            out["흔들림"] = keep
    return out


# ---------------------------------------------------------------- 그림 한 줄 · 고르기
DOLL = "인형"
STILL = "*가만"
# 줄을 안 거치고 이름으로 찾는 자세 (없으면 그 일도 없다): 삐져 등 돌림 · 풀려 돌아봄 · 공이 풀림 · 늘어났다 제 몸을 봄
TURNED, PEEK, UNROLL, SEE_SELF = "등돌림", "힐끔", "공 풀림", "제 몸 봄"


class Shot:
    """줄 하나: 조건과 트는 법."""

    def __init__(self, when: str, row: dict, folder: str, have: set):
        self.when = when
        self.doll = "인형" in row
        if self.doll:       # 자세 이름은 그림 파일이 아니라 따로 둔 자리의 이름이다
            folder = os.path.join(folder, DOLL)
        self.pics = [n for n in row["인형"] if n in have] if self.doll else [n for n in _names(row["그림"]) if n in have]
        self.keys = [os.path.join(folder, n) for n in self.pics]
        self.conds = {k: row[k] for k in CONDS if k in row}
        self.play = row.get("재생", "")
        self.next = os.path.join(folder, row["다음"]) if row.get("다음") in have else ""
        self.again = row.get("다시", 0)
        self.grid = [(a, n) for a, n in row.get("격자", ())]
        self.grip = tuple(row["잡는 점"]) if "잡는 점" in row else None

    def fits(self, facts) -> bool:
        return all(_match(want, facts.get(k)) for k, want in self.conds.items())


def _match(want, have) -> bool:
    if have is None:
        return False
    if isinstance(want, str):
        return have == want
    if isinstance(want, list):
        if isinstance(want[0], str):
            return have in want
        lo, hi = want
        return lo <= have <= hi if lo <= hi else have >= lo or have <= hi    # 거꾸로 적으면 밤을 넘는 시각
    return abs(have - want) < 1e-6


class Fine:
    """세부 반응이 있는 팩 하나."""

    def __init__(self, conf: dict, folder: str, have: set, model: "puppet.Model | None" = None):
        self.model = model
        self.poses = {os.path.join(folder, DOLL, n): p for n, p in conf.get("자세", {}).items()
                      if model is not None and p["몸"] in model.bodies}     # 그림 이름 → 자세
        names = {os.path.basename(k) for k in self.poses}
        self.still = ""             # 늘어나거나 공인 동안의 자세 (몸은 셈이 고른다)
        if self.poses and model.sit:
            self.still = os.path.join(folder, DOLL, STILL)
            for n, p in puppet.OWN.items():     # 엎드린 몸이 있으면 쓰는 자세. 팩에 같은 이름이 있으면 그것을 쓴다
                if puppet.PRONE in model.bodies:
                    self.poses.setdefault(os.path.join(folder, DOLL, n), puppet.clean_pose(p))
            self.poses[self.still] = {"몸": model.sit, "길이": 1.0, "되풀이": True, "툭": {}, "줄": [], "칸 ms": 80.0}
        self.base = conf.get("기준 높이")
        self.folder = folder
        self.mids = conf.get("몸 가운데", {})
        self.places = conf["자리"]
        self.shots: dict[str, list[Shot]] = {}
        for when, rows in conf["반응"].items():
            got = [s for s in (Shot(when, r, folder, names if "인형" in r else have) for r in rows) if s.keys]
            if got:
                self.shots[when] = got
        sway = conf.get("흔들림", {})
        self.tilt, self.stretch = sway.get("기울기", TILT), sway.get("늘어남", STRETCH)
        self.last: dict = {}        # 순간 → 마지막으로 튼 자세
        self.shape: dict = {}       # 그림 이름 → (판 폭, 판 높이, 몸 가운데): 읽을 때 적어 둔다

    def __bool__(self) -> bool:
        return bool(self.shots)

    def mid(self, key: str) -> float | None:
        """그 그림에서 몸 가운데가 있는 가로 자리(0~1). 판째 놓지 않는 그림이면 None."""
        if not self.base:
            return None
        folder, name = os.path.split(key)
        if os.path.normcase(folder) == os.path.normcase(self.folder):
            return self.mids.get(name, 0.5)
        return self.mids.get(os.path.basename(folder) + "/" + name)

    def pick(self, when: str, facts, now_key: str = "", rng=random) -> tuple[Shot, str] | None:
        """그때 틀 (줄, 그림). 지금 트는 그림이 맞는 줄에 있으면 그대로 둔다."""
        for shot in self.shots.get(when, ()):
            if shot.doll and not self.model.ready:
                continue        # 칸을 푸는 동안은 원래 그림으로
            if shot.fits(facts):
                if shot.doll and when in EVENTS:        # 같은 반응을 잇달아 안 튼다
                    keys = [k for k in shot.keys if k != self.last.get(when)] or shot.keys
                    self.last[when] = rng.choice(keys)
                    return shot, self.last[when]
                return shot, now_key if now_key in shot.keys else rng.choice(shot.keys)
        return None

    def pose(self, name: str) -> str:
        """자세 이름 → 그림 이름. 없으면 빈 글자."""
        key = os.path.join(self.folder, DOLL, name)
        return key if name and key in self.poses else ""

    def keys(self, when=None) -> list[str]:
        """쓰이는 그림들 (미리 풀 것)."""
        out: dict = {}
        for w, shots in self.shots.items():
            if when is None or w in when:
                for s in shots:
                    out.update(dict.fromkeys(s.keys + ([s.next] if s.next else [])))
        return list(out)

    def place(self, fx: float, fy: float, *poses: str) -> str:
        """판 안 (fx, fy) 가 몸의 어디인가. 어느 네모에도 안 들면 가장 가까운 것(눌렀는데 아무 데도 아닌 일이 없게)."""
        rows = next((self.places[p] for p in (*poses, "기본") if p in self.places), ())
        best, far = "", 1e9
        for name, (l, t, r, b) in rows:
            d = math.hypot(max(l - fx, 0, fx - r), max(t - fy, 0, fy - b))
            if d == 0:
                return name
            if d < far:
                best, far = name, d
        return best


def load(char: str, root: str = pack.PACK_DIR) -> Fine | None:
    folder = os.path.join(root, char, FOLDER)
    path = os.path.join(folder, pack.META)
    if not os.path.isfile(path):
        return None
    got = Fine(clean(pack._read_json(path)), folder, {os.path.basename(p) for p in pack.clips(char, FOLDER, root)},
               puppet.load_model(folder))
    return got or None


def clip_of(key: str) -> pack.Clip:
    return pack.Clip(key, (key,))


def load_board(clip: pack.Clip, base: float, height: int, width: int | None, shape: dict | None = None,
               mid: float = 0.5):
    """그림을 **판째 한 배율**로: ([(RGBA, ms)], 0). `base` px 가 `height` 가 된다.
    좌우는 몸 가운데(`mid`)에서 같은 만큼, 아래는 판 바닥까지 남기고 자른다. 바 높이나 폭을 넘는 그림만 통째로 줄인다."""
    from PIL import Image

    size, boxes = None, []
    for im, _ in pack._moving_shots(clip):
        size = size or im.size
        box = im.getchannel("A").point(lambda v: 255 if v >= pack.CROP_ALPHA else 0).getbbox()
        if box:
            boxes.append(box)
    if size is None:
        return [], 0
    w, h = size
    cx = w * mid
    if boxes:
        l, t, r, _ = pack._join(boxes)
        half, top = max(cx - l, r - cx, 1), t
    else:
        half, top = w / 2, 0
    scale = min(height / base, height / (h - top), (width or 1e9) / (2 * half))
    tw, th = max(1, round(2 * half * scale)), max(1, round((h - top) * scale))
    if shape is not None:
        shape[clip.key] = (w, h, mid)
    box = (cx - half, top, cx + half, h)
    out = []
    for im, ms in pack._moving_shots(clip):
        # 곱한 알파로 줄여야 테두리가 거뭇해지지 않는다. 판 밖(반올림 몫)은 빈 점으로
        l, r = math.floor(box[0]), math.ceil(box[2])
        cut = im.crop((l, top, r, h)).convert("RGBa")
        out.append((cut.resize((tw, th), Image.LANCZOS, (box[0] - l, 0, box[2] - l, h - top)).convert("RGBA"), ms))
    return out, 0


# ---------------------------------------------------------------- 매달린 몸
class Spring:
    """당기면 늦게 따라와 흔들리다 멎는 값."""

    __slots__ = ("w", "z", "v", "x")

    def __init__(self, hz: float, damp: float):
        self.w, self.z, self.x, self.v = math.tau * hz, damp, 0.0, 0.0

    def step(self, push: float, dt: float) -> None:
        self.v += (-self.w * self.w * self.x - 2 * self.z * self.w * self.v + push) * dt
        self.x += self.v * dt

    def still(self, x=0.004, v=0.05) -> bool:
        return abs(self.x) < x and abs(self.v) < v

    def reset(self) -> None:
        self.x = self.v = 0.0


BODY_HZ, BODY_DAMP = 1.9, 0.20      # 몸: 손을 늦게 따라온다
TAIL_HZ, TAIL_DAMP = 1.3, 0.14      # 꼬리: 몸을 또 늦게 따라온다
LONG_HZ, LONG_DAMP = 3.2, 0.28      # 위아래로 늘고 줄기
SUBSTEP = 0.005
PULL = 0.021        # 손의 가속(px/초²) 이 몸을 미는 몫
WIND = 0.060        # 손의 빠르기(px/초)가 몸을 뒤로 눕히는 몫: 빨리 옮길수록 계속 누워 따라온다
SPEED_CAP, ACC_CAP = 2600.0, 16000.0


class Sway:
    """집어 든 몸과 꼬리. `feed(x, y, dt)` 에 틱마다 손 자리를 주면 `body`·`tail`(-1~1, + 는 화면 오른쪽으로 쏠림)과
    `long`(+ 는 길어짐)이 나온다. 손을 놓은 뒤에는 `feed(None, None, dt)` 로 잦아든다."""

    def __init__(self):
        self.b, self.t, self.l = Spring(BODY_HZ, BODY_DAMP), Spring(TAIL_HZ, TAIL_DAMP), Spring(LONG_HZ, LONG_DAMP)
        self.reset()

    def reset(self) -> None:
        for s in (self.b, self.t, self.l):
            s.reset()
        self.at = None
        self.vx = self.vy = self.ax = self.ay = 0.0

    def feed(self, x, y, dt: float) -> None:
        dt = min(0.1, max(0.0, dt))
        if dt <= 0:
            return
        if x is None or self.at is None:
            vx = vy = 0.0
        else:
            vx, vy = ((max(-SPEED_CAP, min(SPEED_CAP, (p - q) / dt))) for p, q in zip((x, y), self.at))
        self.at = None if x is None else (x, y)
        self.ax, self.ay = (max(-ACC_CAP, min(ACC_CAP, (v - u) / dt)) for v, u in ((vx, self.vx), (vy, self.vy)))
        self.vx, self.vy = vx, vy
        push = -(self.ax * PULL + vx * WIND)
        n = max(1, math.ceil(dt / SUBSTEP))
        for _ in range(n):
            h = dt / n
            self.b.step(push, h)
            self.t.step(push * 0.55 + self.t.w ** 2 * self.b.x * 0.35, h)
            self.l.step(-self.ay * 0.03 - vy * 0.03, h)

    @property
    def body(self) -> float:
        return math.tanh(self.b.x)

    @property
    def tail(self) -> float:
        """꼬리가 몸보다 얼마나 처져 있나."""
        return math.tanh((self.t.x - self.b.x) * 1.4)

    @property
    def long(self) -> float:
        return math.tanh(self.l.x)

    def still(self) -> bool:
        return self.b.still() and self.t.still() and self.l.still()


def step_of(v: float, low: float, n: int, was: int | None) -> int:
    """값(-1~1 또는 0~1) → 격자의 단계. 두 단계 사이에서 떨리지 않게 지금 단계에 조금 붙어 있는다."""
    if n < 2:
        return 0
    p = (max(low, min(1.0, v)) - low) / (1.0 - low) * (n - 1)
    if was is not None and abs(p - was) < 0.62:
        return was
    return min(n - 1, max(0, int(p + 0.5)))


# ---------------------------------------------------------------- 쓰다듬기
STROKE_MIN = 0.55       # 몸 폭의 이만큼을 한 방향으로 지나야 한 번 쓸기
STROKE_LONG = 1.6       # 쓸기 하나가 이보다 오래 걸리면 쓰다듬은 것이 아니다 (초)
STROKE_GAP = 2.5        # 이 안에 같은 쪽으로 또 쓸어야 쓰다듬기 (지나가는 커서와 가른다)


class Stroke:
    """몸 위를 한 방향으로 쓸어 넘기는 손. `feed` 는 새 쓸기가 끝난 틱에 결을, 아니면 빈 값을 낸다."""

    def __init__(self):
        self.reset()

    def reset(self) -> None:
        self.start = None       # (판 앞뒤 자리, 때)
        self.far = 0.0
        self.log: list = []     # (때, +1 앞으로 · -1 뒤로)

    def feed(self, fx: float | None, now: float) -> str:
        """`fx` 는 몸 폭에서의 앞뒤 자리 0~1. 몸을 벗어났으면 None."""
        if fx is None:
            got = self._end(now)
            self.start = None
            return got
        if self.start is None:
            self.start, self.far = (fx, now), fx
            return ""
        a = self.start[0]
        if abs(fx - a) >= abs(self.far - a) and (fx - a) * (self.far - a) >= 0:
            self.far = fx
            return ""
        if abs(self.far - fx) > 0.12:       # 되돌아간다
            got = self._end(now)
            self.start, self.far = (self.far, now), fx
            return got
        return ""

    def _end(self, now: float) -> str:
        if self.start is None:
            return ""
        a, t = self.start
        if abs(self.far - a) < STROKE_MIN or now - t > STROKE_LONG:
            return ""
        way = 1 if self.far > a else -1
        self.log = [s for s in self.log if now - s[0] <= STROKE_GAP][-3:] + [(now, way)]
        if len(self.log) < 2:
            return ""
        if self.log[-2][1] != way:
            return "비빔" if len(self.log) >= 4 else ""
        return "거꾸로" if way > 0 else "결대로"


# ---------------------------------------------------------------- 마음
class Heart:
    """손길을 잠깐 기억한다. 좋은 손길에 오르고 괴롭힘에 내려가며 천천히 0 으로 간다. 꺼지면 잊는다."""

    def __init__(self):
        self.v, self.t = 0.0, None

    def at(self, now: float) -> float:
        if self.t is not None and now > self.t:
            self.v *= 0.5 ** ((now - self.t) / HEART_HALF)
        self.t = now
        return self.v

    def add(self, d: float, now: float) -> None:
        self.v = max(-HEART_MAX, min(HEART_MAX, self.at(now) + d))
