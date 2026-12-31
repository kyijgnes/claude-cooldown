"""
바 캐릭터의 **부품 인형**: 꼬리 → 몸 → 귀 → 발 → 얼굴 층을 값으로 돌려 겹친다. Tk 없음.

팩의 `<캐릭터>/세부/모델.json` 과 칸 모음 그림(몸·꼬리·얼굴, 있으면 귀·발)이 인형의 생김새이고, `세부/움직임.json` 의 「자세」가 움직임이다.
여기에는 「칸을 골라 점에 맞춰 돌려 겹친다」와 용수철 셈만 있다. 어느 캐릭터의 모양도 코드에 없다.

    "자세": {"머리눌림": {"몸": "앉음", "길이": 0.9, "되풀이": false, "툭": {"눌림": 30},
                       "줄": [[0, {"얼굴": "감음", "눌림": 1.5}], [0.35, {"얼굴": "못마땅", "눌림": 0}]]}}

- 값(`SPRINGS`)은 용수철이 따라가는 목표다. 자세가 바뀌어도 지금 값에서 이어지므로 도중에 끼어들어도 안 끊긴다.
  수 하나거나 [가운데, 폭, 한 번 오가는 초, 늦는 초]. 줄마다 그때의 값을 다 적는다: 안 적은 값은 쉬는 값으로 돌아간다.
- 「툭」은 시작할 때(줄 안에 적으면 그때) 더하는 빠르기.
- 몸 칸 무리: `이름-2 … 이름+2` 는 쏠림(「잡는 점」이 있으면 휨)으로, `이름0 … 이름11` 은 걸은 거리나 시간으로 칸을 고른다.
- 귀 칸은 몸 칸마다 둘(몸 칸 번호 × 2 + 0·1)이고 몸 칸의 「귀」가 뿌리 점이다. 발은 매달린 몸 칸의 「발」 [x, y, 기본각, 칸] 자리에 늘어진다.
  둘 다 셈으로만 흔들린다(「귀」 값은 두 귀가 같이 눕는 만큼). 「말랑」은 몸이 옆으로 퍼지는 만큼.
- 얼굴 `이름_0 … 이름_2` 가 있으면 「이름」만 적어도 0.16초마다 돌아가며 나온다 (도는 눈).
- 꾹 누른 채 끌면 늘어나거나(`긴몸+0 … 긴몸+3`) 납작해진다(`납작+0 · 납작+1`). 칸의 「길이」는 머리 높이가 앉은 몸의 몇 배인가이고,
  지금 값과의 차이만 늘이고 줄인다. 휠로 말면 `공+0` 이 「중심」을 축으로 구른다. `공꼬리+0` 은 그 뒤에 같이 구르는 꼬리다. 이 칸들이 없는 모델은 전과 같다.
- 「얼굴없음」 칸은 얼굴을 안 그리고(등을 돌린 몸), 「꼬리앞」 칸은 꼬리를 맨 앞에 그린다.
- 자세의 「다음」은 끝나면 잇는 자세, 「삐짐빼기」는 1초에 풀리는 삐짐, 「풀리면」은 그렇게 다 풀렸을 때의 자세.
- 좌표는 무대 px(서 있는 키가 「서기높이」), 원점은 발 가운데, y 는 아래가 +. 오른쪽을 보는 몸에서 잰다. 각은 도(시계 방향 +).
- 한 틱은 40ms 로 못박는다: 그림 세션의 `인형.js` 와 같은 식·같은 수다(고치면 둘 다 고친다).
"""

from __future__ import annotations

import math
import os
import random
import re
import threading

import cooldown_pack as pack

MODEL = "모델.json"
DT = 0.04
PARTS = ("몸", "꼬리", "얼굴")
MORE = ("귀", "발")         # 없어도 되는 층
SPRINGS = {"쏠림": (-4.4, 4.4), "눌림": (-2.2, 3.2), "흔들": (-58.0, 58.0), "휨": (-2.0, 2.0), "늘임": (0.8, 1.2),
           "꼬리각": (-180.0, 540.0), "굽이": (-36.0, 36.0), "끝": (-28.0, 28.0),
           "뜀": (0.0, 400.0), "옆": (-200.0, 200.0), "돌림": (-720.0, 720.0), "말랑": (-0.2, 0.24), "귀": (-38.0, 38.0)}
PRONE, PRONE_AT = "엎드림", 75.0  # 엎드린 몸 · 매달린 몸을 이만큼(도) 앞으로 눕힌 것과 같다
# 공중에서 도는 몸. 각은 몸 가운데를 축으로 머리가 앞으로 넘어가는 쪽이 +
SPIN_AT = (1500.0, 2900.0)  # 이보다 빨리(px/초) 던지면 한 바퀴 · 두 바퀴
SPIN_RATE = 720.0           # 도는 빠르기의 끝 (도/초). 닿을 때까지 이보다 빨라야 하면 덜 돈다
SPLAT = 2000.0              # 이보다 빨리 던져졌으면 엎어진다
SLIP_K = 0.8                # 자세가 바뀔 때 어긋난 자리가 틱마다 이만큼 남는다
TALL_MAX = 1.14            # 들린 몸이 늘어나는 끝
PAW_MAX = 70.0              # 매달린 발이 도는 끝
REST = {"늘임": 1.0, "꼬리각": 200.0, "굽이": -21.0, "끝": -21.0}
SWISH = {"꼬리각": (200.0, 5.0, math.tau / 1.5, 0.0), "굽이": (-21.0, 5.0, math.tau / 1.5, 1 / 1.5), "끝": (-21.0, 9.0, math.tau / 1.5, 2 / 1.5)}
LULL_SEC, LULL_K, LULL_GAP = 4.2, 0.5, 26.0     # 쉬는 동안의 꼬리: `SWISH` 를 1.5 로 나눈 이 배만큼 느리게(11.7초에 한 번) · 크기 · 살랑이고 멈추는 한 바퀴
FRET = "못마땅"              # 사용량이 급할 때 앉아 있는 얼굴
KICK_MAX = 1500.0
FAR_MAX, TURN_MAX = 4000.0, 20.0     # 모델에 적힌 자리(무대 px)와 틀의 배율이 넘지 못하는 수
LINES_MAX, POSES_MAX, CELLS_MAX, PAWS_MAX = 40, 200, 200, 6
SHEET_MAX = 24_000_000      # 칸 모음 한 장의 점 수
STEP_PX = 8.32              # 걷는 칸 하나에 나아가는 무대 px (발이 안 미끄러지게 거리로 넘긴다)
SHAKE_FULL = 4.4            # 흔든 만큼의 끝
SULK_MAX = 8.0
HEAVY = 900.0               # 이보다 빨리 닿으면 세게 떨어진 것
SULKY = 3.0                 # 삐짐이 이보다 크면 등을 돌리고 앉는다
LONG, FLAT, BALL, BALL_TAIL = "긴몸", "납작", "공", "공꼬리"
LONG_AT, FLAT_AT = (1.12, 1.46, 1.78, 2.12), (0.3, 0.66)    # 이 값부터 다음 칸
LONG_MAX, POP_AT = 2.3, 2.45     # 늘어나는 끝 · 이만큼 넘게 당기면 발이 떨어진다
FLAT_PX = 40.0              # 이만큼(무대 px) 누르면 다 납작해진다
BALL_SEC, NAP_SEC = 6.0, 15.0   # 공이 가만히 있다 풀리는 시간 · 공인 채 자는 시간
CHASE_SPIN, CHASE_SEC = 760.0, 1.4      # 제 꼬리 쫓기: 도는 빠르기(도/초) · 도는 시간
SIDE_MIN = 55.0             # 바 안에서 자리가 없어도 옆으로 이만큼(무대 px)은 비켜 선다
FINE_PX = 56                # 이보다 큰 그림은 두 배로 그려 줄이지 않는다


# ---------------------------------------------------------------- 셈
def mul(p, q):
    return (p[0] * q[0] + p[2] * q[1], p[1] * q[0] + p[3] * q[1], p[0] * q[2] + p[2] * q[3],
            p[1] * q[2] + p[3] * q[3], p[0] * q[4] + p[2] * q[5] + p[4], p[1] * q[4] + p[3] * q[5] + p[5])


def inv(p):
    d = p[0] * p[3] - p[1] * p[2]
    return (p[3] / d, -p[1] / d, -p[2] / d, p[0] / d,
            (p[2] * p[5] - p[3] * p[4]) / d, (p[1] * p[4] - p[0] * p[5]) / d)


def move(x, y):
    return 1.0, 0.0, 0.0, 1.0, x, y


def turn(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return c, s, -s, c, 0.0, 0.0


def grow(x, y):
    return x, 0.0, 0.0, y, 0.0, 0.0


def at(m, x, y):
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


def clamp(v, a, b):
    return a if v < a else b if v > b else v


def round_off(deg: float) -> float:
    """같은 쪽을 보는 각을 -180~180 으로."""
    return deg - 360.0 * math.floor((deg + 180.0) / 360.0)


def near(rows, v) -> int:
    return min(range(len(rows)), key=lambda i: abs(rows[i] - v))


class Spring:
    __slots__ = ("v", "s")

    def __init__(self, v=0.0):
        self.v, self.s = v, 0.0

    def to(self, t, w, z) -> float:
        self.s += (w * w * (t - self.v) - 2 * z * w * self.s) * DT
        self.v += self.s * DT
        return self.v


# ---------------------------------------------------------------- 모델
def _nums(v, n, most=1e5) -> tuple | None:
    """수 `n` 개. inf·nan·float 가 못 담는 큰 정수도 `most` 와 비교하는 데서 걸린다."""
    if not isinstance(v, (list, tuple)) or len(v) != n:
        return None
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not abs(x) <= most for x in v):
        return None
    return tuple(float(x) for x in v)


def _need(v, n, most=FAR_MAX) -> tuple:
    got = _nums(v, n, most)
    if got is None:
        raise ValueError("수")
    return got


class Sheet:
    """칸 모음 그림 한 장."""

    def __init__(self, got: dict, folder: str, names: list | None = None):
        name = got["파일"]
        if not pack._pic_name(name):
            raise ValueError(name)
        self.path = os.path.join(folder, name)
        self.w, self.h = (int(v) for v in _need(got["칸"], 2))
        self.row = int(_need([got["줄"]], 1)[0])
        self.ox, self.oy = _need(got["원점"], 2)
        self.names = names or [c if isinstance(c, str) else c["이름"] for c in got["칸들"]]
        if not (8 <= self.w <= 2000 and 8 <= self.h <= 2000 and 1 <= self.row <= 100
                and 1 <= len(self.names) <= CELLS_MAX):
            raise ValueError("칸")
        self.small: dict = {}       # 배율 → 줄인 칸들 [(그림, 왼, 위)]
        self.opened = None
        self.lock = threading.Lock()        # 일꾼과 주 스레드가 같은 칸을 물을 수 있다

    def open(self) -> None:
        from PIL import Image

        with Image.open(self.path) as im:
            if im.width * im.height > SHEET_MAX or im.width < self.w * min(self.row, len(self.names)) \
                    or im.height < self.h * math.ceil(len(self.names) / self.row):
                raise ValueError("칸 모음의 크기")
            self.opened = im.convert("RGBa")

    def cells(self, s: float) -> list:
        """배율 `s` 로 줄인 칸들. 빈 둘레는 걷는다."""
        got = self.small.get(s)
        if got is not None:
            return got
        with self.lock:
            if s in self.small:
                return self.small[s]
            from PIL import Image

            if self.opened is None:
                self.open()
            got = []
            w, h = max(1, round(self.w * s)), max(1, round(self.h * s))
            for i in range(len(self.names)):
                x, y = i % self.row * self.w, i // self.row * self.h
                im = self.opened.crop((x, y, x + self.w, y + self.h)).resize((w, h), Image.LANCZOS)
                box = im.getbbox() or (0, 0, 1, 1)
                # 둘레 한 점은 비워 둔다: 돌릴 때 가장자리가 톱니가 되지 않게
                l, t, r, b = max(0, box[0] - 1), max(0, box[1] - 1), min(w, box[2] + 1), min(h, box[3] + 1)
                got.append((im.crop((l, t, r, b)), l, t))
            while len(self.small) >= 6:     # 바 안·들었을 때·그 사이 크기
                self.small.pop(next(iter(self.small)))
            self.small[s] = got
        return got


class Model:
    def __init__(self, got: dict, folder: str):
        self.tall = _need([got["서기높이"]], 1)[0]
        if not 16 <= self.tall <= 2000:
            raise ValueError("서기높이")
        self.sheets = {k: Sheet(got[k], folder) for k in PARTS}
        self.cells = []
        for c in got["몸"]["칸들"]:
            one = {"이름": c["이름"], "엉덩이": _need(c["엉덩이"], 2), "얼굴": _need(c["얼굴"], 6), "머리": _need(c["머리"], 3),
                   "눌림": _need([c.get("눌림", 0)], 1, 5)[0], "꼬리": _need(c["꼬리"], 4) if "꼬리" in c else None,
                   "잡는 점": _need(c["잡는 점"], 2) if "잡는 점" in c else None}
            if "귀" in got:
                one["귀"] = [_need(p, 2) for p in c.get("귀", ())][:2]
            if "발" in got:
                one["발"] = [_need(p, 4) for p in c.get("발", ())]
                if len(one["발"]) > PAWS_MAX or any(not 0 <= p[3] < CELLS_MAX for p in one["발"]):
                    raise ValueError("발")
            _need(one["얼굴"][:4], 4, TURN_MAX)
            if not one["이름"] or one["머리"][1] >= 0 or one["머리"][2] < 0:
                raise ValueError("몸 칸")
            one["길이"] = _need([c.get("길이", 1)], 1, 5)[0]
            one["중심"] = _need(c["중심"], 2) if "중심" in c else None
            one["얼굴없음"], one["꼬리앞"] = c.get("얼굴없음") is True, c.get("꼬리앞") is True
            if one["길이"] < 0.2:
                raise ValueError("길이")
            self.cells.append(one)
        if "귀" in got:
            self.sheets["귀"] = Sheet(got["귀"], folder, [f"귀{i}" for i in range(2 * len(self.cells))])
        if "발" in got:
            self.sheets["발"] = Sheet(got["발"], folder,
                                     [f"발{i}" for i in range(1 + max((int(p[3]) for c in self.cells for p in c["발"]), default=0))])
        self.chin = ()          # 엎드려 턱을 괸 앞발. 든 앞발(매달린 몸의 마지막 발) 칸을 턱 밑에 놓는다
        hung = next((c["발"] for c in self.cells if c["잡는 점"] and c.get("발")), None)
        flat = next((c for c in self.cells if re.fullmatch(PRONE + r"[+-]?\d+", c["이름"])), None)
        if hung and flat and not flat.get("발"):
            x, r = flat["얼굴"][4], flat["머리"][2]
            self.chin = (x - r * 0.36, -r * 0.33, 10.0, hung[-1][3]), (x + r * 0.24, -r * 0.33, -10.0, hung[-1][3])
        self.tail_seg = _need(got["꼬리"].get("마디", ()), len(got["꼬리"].get("마디", ())))     # 비었으면 바닥을 안 피한다
        if len(self.tail_seg) > 12:
            raise ValueError("마디")
        self.bodies: dict[str, dict] = {}       # 무리 → {"값": {수: 칸}} 또는 {"차례": [칸]}
        for i, c in enumerate(self.cells):
            m = re.fullmatch(r"(.+?)([+-]?\d{1,4})", c["이름"])
            name, n = (m[1], m[2]) if m else (c["이름"], "0")
            body = self.bodies.setdefault(name, {"값": {}, "차례": []})
            if n[0] in "+-":
                body["값"][int(n)] = i
            else:
                body["차례"].append(i)
        self.sit = next(iter(self.bodies))      # 가만히 앉은 몸
        self.pulls = all(set(range(n)) <= set(self.bodies.get(k, {"값": ()})["값"]) for k, n in ((LONG, len(LONG_AT)), (FLAT, len(FLAT_AT))))
        ball = self.bodies.get(BALL, {"값": {}})["값"].get(0)
        self.ball = ball if ball is not None and self.cells[ball]["중심"] else None
        self.ball_tail = self.bodies.get(BALL_TAIL, {"값": {}})["값"].get(0)
        self.bends, self.tips = got["꼬리"]["굽이"], got["꼬리"]["끝"]
        if _nums(self.bends, len(self.bends)) is None or _nums(self.tips, len(self.tips)) is None \
                or len(self.bends) * len(self.tips) > len(self.sheets["꼬리"].names):
            raise ValueError("꼬리")
        self.tail_base = _need([got["꼬리"].get("기준각", 180)], 1)[0]
        self.face_inv = inv(_need(got["얼굴"]["기준"], 6))
        _need(self.face_inv[:4], 4, TURN_MAX)
        _need(self.face_inv, 6)
        self.faces = {n: i for i, n in enumerate(self.sheets["얼굴"].names)}
        self.gaze = {n.rsplit("_", 2)[0] for n in self.faces if n.count("_") == 2}     # 시선이 두 축인 얼굴
        self.ready = False

    def warm(self, *scales: float) -> None:
        """칸 모음을 풀어 쓸 크기로 줄여 둔다 (0.2초쯤, 다른 스레드에서). 푼 원본은 크니 바로 놓는다."""
        for s in self.sheets.values():
            for z in scales:
                s.cells(z)
            s.opened = None
        self.ready = True

    def reach(self, poses, s: float) -> tuple[float, float, float]:
        """`poses` 를 어느 쪽으로 돌리고 늘여도 다 들어가는 자리 (발에서 옆 · 위 · 아래로, 무대 px).
        매달린 자세는 「잡는 점」을 축으로 돈다. `s` 는 미리 줄여 둔 칸의 배율."""
        def far(part, i, x, y):     # 칸의 원점을 축에서 (x, y) 에 두었을 때 가장 먼 모서리
            sh = self.sheets[part]
            im, l, t = sh.cells(s)[i]
            return max(math.hypot(x + (l + a) / s - sh.ox, y + (t + b) / s - sh.oy) for a in (0, im.width) for b in (0, im.height))
        tail = max(far("꼬리", i, 0, 0) for i in range(len(self.bends) * len(self.tips)))
        half = up = down = 0.0
        for body, g in {(p["몸"], p.get("잡는 점") or self.grip(p["몸"])) for p in poses}:
            got = self.bodies.get(body)
            if g is None or got is None:
                continue
            r = 0.0
            for i in (*got["값"].values(), *got["차례"]):
                c = self.cells[i]
                r = max(r, far("몸", i, -g[0], -g[1]), math.hypot(c["엉덩이"][0] - g[0], c["엉덩이"][1] - g[1]) + tail,
                        *(math.hypot(x - g[0], y - g[1]) + far("귀", i * 2 + k, 0, 0) for k, (x, y) in enumerate(c.get("귀", ()))),
                        *(math.hypot(p[0] - g[0], p[1] - g[1]) + far("발", int(p[3]), 0, 0) for p in c.get("발", ())))
            r *= TALL_MAX * 1.08
            half, up, down = max(half, r + abs(g[0])), max(up, r - g[1]), max(down, r + g[1])
        return half, up, down

    def grip(self, body: str):
        got = self.bodies.get(body)
        i = next(iter(got["값"].values()), None) if got else None
        return self.cells[i]["잡는 점"] if i is not None else None


def load_model(folder: str) -> Model | None:
    path = os.path.join(folder, MODEL)
    if not os.path.isfile(path):
        return None
    try:
        return Model(pack._read_json(path), folder)
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError, AttributeError):
        return None


# ---------------------------------------------------------------- 자세
def _value(v):
    one = _nums([v], 1)
    if one:
        return one[0]
    got = _nums(v, 4)
    return got if got and got[2] >= 0.06 else None


def _kicks(got) -> dict | None:
    if not isinstance(got, dict) or any(k not in SPRINGS or _nums([v], 1) is None for k, v in got.items()):
        return None
    return {k: clamp(float(v), -KICK_MAX, KICK_MAX) for k, v in got.items()}


def clean_pose(got) -> dict | None:
    """자세 하나를 약속대로. 모르는 칸이나 틀린 값이 있으면 None."""
    if not isinstance(got, dict) or not isinstance(got.get("몸"), str) or set(got) - {
            "몸", "길이", "되풀이", "툭", "줄", "칸 ms", "잡는 점", "삐짐더함", "다음", "삐짐빼기", "풀리면", "메모"}:
        return None
    long, ms, kick = _nums([got.get("길이", 1.0)], 1), _nums([got.get("칸 ms", 80)], 1), _kicks(got.get("툭", {}))
    rows, grip = got.get("줄", []), _nums(got["잡는 점"], 2, FAR_MAX) if "잡는 점" in got else ()
    sulk = _nums([got.get("삐짐더함", 0)], 1)
    ease = _nums([got.get("삐짐빼기", 0)], 1)
    if any(not isinstance(got.get(k, ""), str) for k in ("다음", "풀리면")) or not ease:
        return None
    if not sulk or not long or not 0.04 <= long[0] <= 120 or not ms or not 20 <= ms[0] <= 5000 or kick is None or grip is None \
            or not isinstance(rows, list) or len(rows) > LINES_MAX:
        return None
    out = []
    for r in rows:
        if not isinstance(r, (list, tuple)) or len(r) != 2 or not _nums([r[0]], 1) or not isinstance(r[1], dict):
            return None
        vals: dict = {}
        for k, v in r[1].items():
            if k in SPRINGS:
                v = _value(v)
            elif k == "얼굴":
                v = v if isinstance(v, str) else None
            elif k == "시선":
                v = v if v in ("커서", "딴 데") else _nums(v, 2)
            elif k == "뒤집기":
                v = bool(v)
            elif k == "툭":
                v = _kicks(v)
            else:
                v = None
            if v is None:
                return None
            vals[k] = v
        out.append((float(r[0]), vals))
    out.sort(key=lambda r: r[0])
    return {"몸": got["몸"], "길이": long[0], "되풀이": got.get("되풀이") is True, "툭": kick, "줄": out, "칸 ms": ms[0],
            **({"삐짐더함": clamp(sulk[0], 0.0, SULK_MAX)} if sulk[0] > 0 else {}),
            **({"삐짐빼기": clamp(ease[0], 0.0, SULK_MAX)} if ease[0] > 0 else {}),
            **{k: got[k] for k in ("다음", "풀리면") if got.get(k)},
            **({"잡는 점": grip} if grip else {})}


def clean_poses(got) -> dict:
    out = {}
    for name, p in (got.items() if isinstance(got, dict) else ()):
        p = clean_pose(p)
        if p and isinstance(name, str) and name and len(out) < POSES_MAX:
            out[name] = p
    return out


# 팩에 없어도 엎드린 몸만 있으면 쓰는 자세
OWN = {
    "엎어짐": {"몸": PRONE, "길이": 9, "줄": [[0, {"얼굴": "질끈", "눌림": 1.6, "귀": 14, "꼬리각": 160, "굽이": -8, "끝": 0}],
                                         [0.5, {"얼굴": "어질", "눌림": [1.0, 0.4, 0.9, 0], "귀": 10, "꼬리각": 175, "굽이": -10, "끝": [0, 10, 0.9, 0]}]]},
    # 창 위: 턱을 괴고 엎드렸다가 하품하고 잔다. 꼬리는 창 가장자리로 늘어뜨린다
    "창엎드림": {"몸": PRONE, "길이": 16, "되풀이": True, "줄": [
        [t, {"얼굴": face, "시선": look, "눌림": [0.5, 0.2, 3.2, 0], "귀": ear, "꼬리각": 262, "굽이": 0, "끝": [-14, 15, 3.2, 0]}]
        for t, face, look, ear in ((0, "보통", [0, 1], 0), (3.8, "보통", [1, 0], -6), (7.4, "반감음", [0, 1], 6), (10.4, "보통", [-1, 0], 0),
                                   (12.8, "보통", [0, 1], 0))]},
    "창졸음": {"몸": PRONE, "길이": 6.4, "줄": [
        [t, {"얼굴": face, "눌림": down, "말랑": soft, "귀": ear, "꼬리각": 264, "굽이": 0, "끝": -20}]
        for t, face, down, soft, ear in ((0, "반감음", 0.6, 0, 4), (1.2, "감음", 0.9, 0, 8), (1.9, "반감음", 0.5, 0, 0), (2.8, "헉", -1.0, -0.06, 18),
                                         (4.2, "감음", 0.9, 0.03, 8), (5.0, "반감음", 0.8, 0, 6), (5.5, "감음", 1.0, 0, 8))]},
    "창잠": {"몸": PRONE, "길이": 4.0, "되풀이": True, "줄": [[0, {"얼굴": "감음", "눌림": [0.7, 0.6, 4.0, 0], "말랑": [0.02, 0.02, 4.0, 0], "귀": 8,
                                                           "꼬리각": 264, "굽이": 0, "끝": -20}]]},
    "창깸": {"몸": PRONE, "길이": 1.7, "줄": [
        [t, {"얼굴": face, "눌림": down, "귀": ear, "꼬리각": 262, "굽이": 0, "끝": -10}]
        for t, face, down, ear in ((0, "반감음", 0.2, [0, 16, 0.16, 0]), (0.6, "감음", 0.8, 4), (1.0, "반감음", 0.4, 0), (1.4, "보통", 0.3, 0))]},
    "창기지개": {"몸": PRONE, "길이": 2.0, "줄": [
        [t, {"얼굴": face, "눌림": down, "말랑": soft, "귀": ear, "꼬리각": tail, "굽이": 0, "끝": 0}]
        for t, face, down, soft, ear, tail in ((0, "반감음", 0.4, 0, 0, 262), (0.4, "감음", 1.6, 0.1, 14, 170), (1.2, "감음", -1.4, -0.1, -10, 130), (1.7, "보통", 0, 0, 0, 160))]},
    "일어남": {"몸": "앉음", "길이": 0.6, "줄": [[0, {"얼굴": "반감음", "눌림": 1.2, "귀": 8}], [0.3, {"얼굴": "더못마땅", "눌림": 0.2}]]},
}


# ---------------------------------------------------------------- 인형
class Puppet:
    """상태와 셈. `tick` 이 40ms 하나, `plan` 이 그릴 목록이다."""

    def __init__(self, model: Model, seed=None):
        self.m = model
        self.rng = random.Random(seed)
        self.v = {k: Spring(REST.get(k, 0.0)) for k in SPRINGS}
        self.ears = [Spring(), Spring()]
        self.paws = [Spring() for _ in range(PAWS_MAX)]
        self.head = (0.0, 0.0)  # 앞 틱의 머리 빠르기 (앞쪽, 아래)
        self.under = None       # 앞 틱에 엉덩이에서 바닥까지 (무대 px)
        self.ticks = 0
        self.pose = {"몸": next(iter(model.bodies)), "길이": 1.0, "되풀이": True, "툭": {}, "줄": [], "칸 ms": 80.0}
        self.t = 0.0            # 자세가 시작한 뒤 초
        self.line = 0           # 다음에 읽을 줄
        self.vals: dict = {}
        self.clock = 0.0
        self.lull = False       # 아무 일 없이 앉아 쉰다: 꼬리를 느리고 작게, 가끔만 살랑인다
        self.fret = ""          # 쉬는 동안 「보통」 대신 지을 얼굴 (사용량이 급할 때)
        self.walked = 0.0       # 걸은 칸
        self.held = self.flying = False
        self.hand = None
        self.hv = (0.0, 0.0)
        self.front = 0.0        # 앞서 간 쪽
        self.shaken = 0.0       # 흔든 만큼 0~4.4
        self.sulk = 0.0         # 삐짐 (초)
        self.blink, self.lid = 2.5, -1
        self.look = None        # 커서 쪽 (-1~1, -1~1). 멀면 None
        self.gazed = [0, 0]
        self.air = (0.0, 0.0)
        self.face = ""
        self.low = False        # 바 안인가 (높이를 넘지 않는다)
        self.base = model.tall
        self.long, self.lean, self.flat = Spring(1.0), Spring(), Spring()   # 늘어난 배 · 기운 도 · 납작한 만큼
        self.pull = None        # 늘이는 중 {"버팀", "가로", "위"}
        self.pulls = 0          # 요즘 늘인 수
        self.popped = False     # 너무 당겨 발이 떨어졌다
        self.ball = None        # 공 {"각", "빠르기", "초", "잠", "간", "풀림"}
        self.mien = ("", 0.0)   # 잠깐 짓는 얼굴과 남은 초
        self.fall = None        # 공중에서 도는 몸 (`launch`)
        self.due = 0.6          # 바닥에 닿을 때까지 남은 초
        self.chin = False       # 엎드려 앞발에 턱을 괴었나
        self.plop = 0.0         # 털썩 주저앉아 있는 남은 초
        self.slip = (0.0, 0.0)  # 자세가 바뀌며 어긋난 자리 (앞, 아래 무대 px). 금세 사라진다
        self.smooth = False     # 바 밖인가: 자세가 바뀌어도 몸의 자리와 각을 잇는다
        self.room = None        # 바 안에서 뒤·앞으로 갈 수 있는 무대 px. 그보다 멀리 뛰지 않는다

    # ---- 자세
    def begin(self, pose: dict) -> None:
        """자세를 처음부터. 용수철 값은 그대로라 앞 자세에서 이어진다."""
        was = self.whole() if self.smooth and not self.held and self.fall is None else None
        self.pose, self.t, self.line, self.vals = pose, 0.0, 0, {}
        self.pull = self.ball = None
        if was is not None:
            self.join(*was)
        self.kick(pose["툭"])
        self.sulk = min(SULK_MAX, self.sulk + pose.get("삐짐더함", 0.0))
        self._lines()

    def kick(self, got: dict) -> None:
        for k, v in got.items():
            if k == "귀":       # 두 귀를 바깥으로
                self.ears[0].s -= v
                self.ears[1].s += v
            else:
                self.v[k].s += v

    def _lines(self) -> None:
        rows = self.pose["줄"]
        while self.line < len(rows) and rows[self.line][0] <= self.t + 1e-6:
            vals = rows[self.line][1]
            self.vals = vals
            self.kick(vals.get("툭", {}))
            self.line += 1

    def _want(self, k: str, rest):
        v = self.vals.get(k, rest)
        if isinstance(v, tuple):
            mid, wide, sec, late = v
            return mid + wide * math.sin((self.t - late) / sec * math.tau)
        return v

    @property
    def hangs(self) -> bool:
        return self.grip is not None

    @property
    def grip(self):
        """매달리는 점: 자세에 적은 것, 없으면 몸 칸의 것."""
        return self.pose.get("잡는 점") or self.m.grip(self.pose["몸"])

    # ---- 공중에서 도는 몸
    def _half(self) -> tuple[float, float]:
        """몸 가운데 (앞, 바닥에서 위로 무대 px). 머리 꼭대기와 발의 한가운데다."""
        x, y, r = self.cell()["머리"]
        return x / 2, (r - y) / 2

    def whole(self) -> tuple[float, float, float]:
        """지금 몸 가운데의 자리 (앞, 아래) 와 기운 각."""
        x, h = self._half()
        if self.fall is not None:
            return *at(self.frame(1), x, -h), self.fall["각"]
        lean = self.v["돌림"].v + (self.v["흔들"].v if self.hangs else self.lean.v)
        return *at(self.frame(1), x, -h), lean + (PRONE_AT if self.pose["몸"] == PRONE else 0.0)

    def join(self, x: float, y: float, lean: float) -> None:
        """새 자세가 앞 자세의 자리(`whole`)와 각에서 이어지게 한다."""
        v = self.v
        lean = round_off(lean - (PRONE_AT if self.pose["몸"] == PRONE else 0.0))
        v["돌림"].v, self.slip = lean, (0.0, 0.0)
        v["흔들"].v = self.lean.v = 0.0
        a, b, _ = self.whole()
        self.slip = x - a, y - b

    def launch(self, vx: float, vy: float, prone: bool = False) -> None:
        """손이나 자리를 떠나 난다. (앞쪽 vx, 아래 vy) px/초. `prone` 은 떨어져 엎어질 것."""
        x, y, lean = self.whole()
        v, fast = self.v, math.hypot(vx, vy)
        speed = v["돌림"].s + (v["흔들"].s if self.hangs else self.lean.s)
        for k in ("흔들", "돌림"):
            v[k].v = v[k].s = 0.0
        self.lean.v = self.lean.s = 0.0
        way = -1 if vx < -150 else 1
        n = 0 if prone else min(sum(fast > a for a in SPIN_AT), int(self.due * SPIN_RATE / 360 + 0.2))
        self.held, self.hand, self.flying, self.air = False, None, True, (vx, vy)
        self.fall = {"각": round_off(lean), "빠르기": clamp(speed, -500, 500), "끝": way * 360.0 * n if n else None, "버둥": 1.0 if prone else 0.35,
                     "엎": (prone or fast > SPLAT) and PRONE in self.m.bodies, "튐": 0, "초": 0.0, "떨": prone, "가로": Spring(), "세로": Spring(),
                     "길이": (Spring(), Spring())}
        self.slip = (0.0, 0.0)
        a, b, _ = self.whole()
        self.slip = x - a, y - b

    def _tumble(self) -> None:
        """날아가는 쪽과 닿을 때까지 남은 시간에 맞춰 돈다: 갑자기 멈추거나 거꾸로 닿지 않는다."""
        f, (vx, vy) = self.fall, self.air
        f["초"] += DT
        if f["끝"] is not None:
            want = (f["끝"] - f["각"]) / max(self.due, 0.12)
            f["빠르기"] += (clamp(want, -SPIN_RATE, SPIN_RATE) - f["빠르기"]) * 0.3
        else:
            lean = 58 * math.tanh(vx / 700) + (24 * (-1) ** f["튐"] * clamp(-vy / 300 + 0.4, 0, 1) if f["튐"] and abs(vx) < 250 else 0.0)         # 오를 때는 머리부터, 내려올 때는 발부터
            goal = lean * (0.3 + 0.7 * clamp(-vy / 700, -1, 1))
            goal += (16 if f["떨"] else 7) * math.sin(f["초"] * 9)
            if f["엎"] and (f["튐"] or f["떨"]):
                goal += (PRONE_AT - goal) * clamp(1.3 - self.due / 0.3, 0, 1)
            f["빠르기"] += (81 * (goal - f["각"]) - 10 * f["빠르기"]) * DT
        f["각"] += f["빠르기"] * DT
        fast = math.hypot(vx, vy)
        long, twice = clamp(fast * 0.00011, 0, 0.24), 2 * math.atan2(vy, vx)
        for s, k in zip(f["길이"], (math.cos(twice), math.sin(twice))):
            s.to(long * k, 15, 0.7)
        for k in ("가로", "세로"):
            f[k].to(0.0, 21, 0.28)
            f[k].v = clamp(f[k].v, -0.42, 0.2)

    def hit_floor(self, vy: float) -> None:
        """바닥에 닿아 튄다. `vy` 는 닿은 빠르기."""
        f = self.fall
        if f is None:
            return
        f["튐"] += 1
        f["각"], f["끝"] = round_off(f["각"]), None
        f["빠르기"] = f["빠르기"] * 0.35 + clamp(self.air[0] * 0.12, -170, 170)
        f["세로"].s -= clamp(vy * 0.0085, 2.5, 13)
        self.kick({"귀": clamp(vy * 0.2, 40, 320), "말랑": 0.4})

    def hit_wall(self, vx: float) -> None:
        """벽에 닿아 튄다. `vx` 는 튕겨 나온 빠르기 (앞쪽 +)."""
        f = self.fall
        if f is None:
            return
        way = 1 if vx > 0 else -1
        f["가로"].s -= clamp(abs(vx) * 0.011, 3, 13)
        f["빠르기"] = way * clamp(abs(f["빠르기"]) * 0.6 + abs(vx) * 0.12, 60, 420)
        if f["끝"] is not None or abs(vx) > SPIN_AT[0] / 2:
            f["각"] = round_off(f["각"])
            f["끝"] = 360.0 * way if self.due * SPIN_RATE * 0.8 > abs(360 * way - f["각"]) else 0.0

    def _pressed(self) -> tuple[float, float, float]:
        """화면 쪽으로 늘고 눌린 틀 (가로, 비낌, 세로)."""
        f = self.fall
        (a, b), x, y = (s.v for s in f["길이"]), f["가로"].v, f["세로"].v
        return 1 + a + x - 0.5 * y, b, 1 - a + y - 0.5 * x

    def _whirl(self, sign: int) -> tuple:
        """도는 몸의 틀. 어느 쪽으로 누워도 몸의 맨 아래가 발 높이다."""
        f, (x, h), v = self.fall, self._half(), self.v
        wx, skew, wy = self._pressed()
        r, a = h * 0.58, math.radians(f["각"])
        low = (h - r) * abs(skew * math.sin(a) - wy * math.cos(a)) + r * math.hypot(skew, wy)
        m = mul(grow(sign, 1), move(x + self.slip[0], self.slip[1] - low))
        m = mul(mul(m, (wx, skew, skew, wy, 0.0, 0.0)), turn(f["각"]))
        return mul(mul(m, grow(1 + v["말랑"].v, 1 - 0.45 * v["말랑"].v)), move(-x, h))

    # ---- 손과 공중
    def grab(self, x: float, y: float) -> None:
        was, whirl = self.whole() if self.smooth else None, self.fall
        self.held, self.flying, self.hand, self.hv = True, False, (x, y), None
        self.pull, self.ball, self.popped, self.fall = None, None, False, None
        if was is not None:
            self.join(*was)
            if whirl is not None:
                self.v["돌림"].s = whirl["빠르기"] * 0.5
        self.shaken = self.front = 0.0
        self.v["늘임"].s += 1.6
        self.v["말랑"].s -= 1.2

    def let_go(self) -> None:
        if self.held:
            self.held, self.hand = False, None
            self.sulk = max(self.sulk, min(SULK_MAX, 1.5 + self.shaken * 1.5))

    # ---- 늘이기
    def still(self) -> dict:
        return {"몸": self.m.sit, "길이": 1.0, "되풀이": True, "툭": {}, "줄": [], "칸 ms": 80.0}

    def pull_on(self) -> None:
        """꾹 누른 손이 끌기 시작했다. 셋째부터는 바닥을 붙들고 버틴다."""
        self.begin(self.still())
        self.pull, self.popped, self.mien = {"버팀": self.pulls >= 2, "가로": 0.0, "위": 0.0}, False, ("", 0.0)
        self.pulls += 1

    def pull_to(self, along: float, up: float) -> None:
        """누른 자리에서 손까지 (앞쪽, 위쪽) 무대 px."""
        if self.pull is not None:
            self.pull["가로"], self.pull["위"] = along, up

    def pull_off(self) -> None:
        """놓았다: 퐁 돌아와 출렁이거나 뽁 튀어오른다."""
        if self.pull is None:
            return
        self.pull = None
        if self.flat.v > 0.15:
            self.v["뜀"].s += self.flat.v * 430
            self.v["말랑"].s -= 1.6
        elif self.long.v > 1.15:
            self.v["말랑"].s += (self.long.v - 1) * 2.0
            self.v["눌림"].s += (self.long.v - 1) * 22
        self.mien = "놀람", 0.5
        self.sulk = max(self.sulk, 1.2)

    @property
    def bent(self) -> bool:
        """아직 늘어나거나 출렁이나."""
        return self.pull is not None or abs(self.long.v - 1) > 0.06 or abs(self.long.s) > 0.9 or abs(self.flat.v) > 0.05 \
            or abs(self.lean.v) > 2.5

    def _stretch(self) -> None:
        tall, lean, flat, got = 1.0, 0.0, 0.0, self.pull
        if got is not None:
            x, up = got["가로"], got["위"]
            if up < -6 and abs(x) < -up * 1.5:
                flat = clamp(-up / FLAT_PX, 0, 1)
            else:
                body = self.m.bodies[self.m.sit]
                head = -self.m.cells[body["값"].get(0, 0)]["머리"][1]
                high = head + max(up, -head * 0.3)
                tall = math.hypot(x, high) / head
                self.popped = tall > POP_AT
                if got["버팀"]:
                    tall = 1 + (tall - 1) * 0.72
                tall, lean = clamp(tall, 1, LONG_MAX), clamp(math.degrees(math.atan2(x, high)), -50, 50)
        if got is not None and not self.popped:
            self.long.to(tall, 14, 0.8)
            self.lean.to(lean, 14, 0.8)
            self.flat.to(flat, 15, 0.8)
        else:
            self.long.to(1.0, 17, 0.2)
            self.lean.to(0.0, 15, 0.25)
            if self.plop > 0:
                self.plop -= DT
                self.flat.to(0.62, 16, 0.6)
            else:
                self.flat.to(0.0, 22, 0.45)
        self.long.v, self.flat.v = clamp(self.long.v, 0.8, 2.34), clamp(self.flat.v, -0.12, 1)

    def _squeeze(self, c: dict) -> tuple[float, float]:
        """늘이고 줄일 배율 (가로, 세로): 칸에 적힌 길이와 지금 값의 차이만."""
        low, wide = 1 - self.flat.v * 0.7, 1 + max(0.0, self.flat.v) * 0.16     # 납작하면 낮고 넓게
        name = self._shape()
        if name is not None:
            tall = (self.long.v if name[0] == LONG else low) / c["길이"]
        else:
            tall = low if self.flat.v > 0.02 else clamp(self.long.v, 0.86, 1.14)
        return clamp(1 / math.sqrt(tall), 0.9, 1.12) * wide, tall

    def _shape(self) -> tuple | None:
        """늘어나거나 납작해져 다른 칸을 쓸 때 (무리, 번호)."""
        if not self.m.pulls or self.hangs or self.m.bodies[self.pose["몸"]]["차례"]:
            return None
        for name, v, steps in ((LONG, self.long.v, LONG_AT), (FLAT, self.flat.v, FLAT_AT)):
            if v > steps[0]:
                return name, sum(v >= a for a in steps[1:])
        return None

    # ---- 공
    def ball_on(self) -> None:
        """휠에 말려 공이 된다."""
        self.begin(self.still())
        self.ball = {"각": 0.0, "빠르기": 0.0, "초": 0.0, "잠": 0.0, "간": 0.0, "풀림": False, "더": 300.0}
        self.v["말랑"].s -= 1.4
        self.v["눌림"].s += 10

    def chase_on(self) -> None:
        """제 꼬리를 쫓아 제자리에서 돈다: 말려 돌다 금세 풀리는 공."""
        self.begin(self.still())
        self.ball = {"각": 0.0, "빠르기": 0.0, "초": BALL_SEC - CHASE_SEC - DT, "잠": 0.0, "간": 0.0, "풀림": False, "더": CHASE_SPIN,
                     "제자리": True}
        self.v["말랑"].s -= 1.2

    def ball_push(self, more: float, hop: bool = False) -> None:
        """휠로 더 굴리거나 눌러서 통 튀긴다."""
        g = self.ball
        g["더"] += more
        g["초"] = g["잠"] = 0.0
        if hop:
            self.v["뜀"].s += 430
            self.v["말랑"].s -= 0.9

    def ball_nap(self) -> None:
        self.ball["초"] = 0.0
        if self.ball["잠"] <= 0:
            self.ball["잠"] = NAP_SEC

    def ball_hit(self, way: int) -> None:
        """벽에 닿았다. `way` 는 튕겨 나갈 앞뒤."""
        self.ball["빠르기"] = abs(self.ball["빠르기"]) * 0.7 * way
        self.v["말랑"].s += 1

    def _roll(self) -> None:
        g = self.ball
        g["초"] += DT
        g["빠르기"] *= 0.965
        g["각"] += g["빠르기"] * DT
        g["간"] += math.radians(g["빠르기"] * DT) * abs(self.m.cells[self.m.ball]["중심"][1])
        if g["잠"] > 0:
            g["잠"] -= DT
            g["풀림"] = g["풀림"] or g["잠"] <= 0
        elif g["초"] > BALL_SEC:
            g["풀림"] = True
        g["빠르기"], g["더"] = g["빠르기"] + g["더"], 0.0     # 이 틱의 손길은 다음 틱부터 구른다

    def land(self) -> None:
        """바닥에 닿았다. 날다 닿았으면 도는 채로 내려앉는다: 각과 자리를 잇고, 철퍼덕 눌렸다 편다."""
        vy, was, f, v = self.air[1], self.whole(), self.fall, self.v
        self.fall, self.flying, self.air = None, False, (0.0, 0.0)
        v["늘임"].v, v["늘임"].s = 1.0, 0.0
        v["흔들"].v = v["흔들"].s = 0.0
        if f is None:       # 손이 바닥에 내려놓았다
            v["눌림"].s += clamp(vy * 0.016, 4, 34)
            v["말랑"].s += clamp(vy * 0.0012, 0.3, 2.4)
            v["꼬리각"].s -= vy * 0.12
            return
        self.join(*was)
        v["돌림"].s = f["빠르기"] * 0.3
        if self.pose["몸"] == PRONE:
            v["눌림"].s += clamp(vy * 0.016, 10, 30)
        else:
            self.flat.s += clamp(vy * 0.012, 6, 15)
            self.plop = 0.5
        v["꼬리각"].s -= max(0.0, v["꼬리각"].v - 205) * 14
        v["말랑"].s += clamp(vy * 0.0012, 0.3, 1.6)
        self.kick({"귀": clamp(vy * 0.2, 40, 300)})

    # ---- 한 틱
    def tick(self, hand=None, sign: int = 1, air=None, went: float = 0.0, floor=None) -> None:
        """`hand` 는 쥔 손의 화면 px(안 쥐면 None), `sign` 은 보는 쪽, `air` 는 공중의 빠르기 (앞쪽 vx, vy) px/초,
        `went` 는 이 틱에 걸은 무대 px, `floor` 는 매달린 발에서 바닥까지의 무대 px(모르면 None)."""
        v = self.v
        self.clock += DT
        self.ticks += 1
        self.t += DT
        if self.t > self.pose["길이"] and self.pose["되풀이"] and len(self.pose["줄"]) > 1:
            self.t -= self.pose["길이"]
            self.line = 0
        self._lines()
        self._stretch()
        self.mien = self.mien[0], self.mien[1] - DT
        tail, push = [REST["꼬리각"], REST["굽이"], REST["끝"]], 0.0
        ax = 0.0
        body = self.m.bodies.get(self.pose["몸"])
        hang = self.hangs
        long = 1.0
        if self.held and hand is not None:
            vx, vy = (hand[0] - self.hand[0]) / DT, (hand[1] - self.hand[1]) / DT
            was = self.hv or (vx, vy)       # 막 쥔 틱은 앞 빠르기를 모르니 안 흔든다
            ax, ay = (vx - was[0]) / DT, (vy - was[1]) / DT
            self.hand, self.hv = hand, (vx, vy)
            ax, ay = clamp(ax, -9000, 9000), clamp(ay, -9000, 9000)
            v["흔들"].s += 0.42 * ax * sign * DT
            v["늘임"].s += -0.00009 * ay
            long = 1.03
            self.shaken = clamp(self.shaken + abs(ax) * DT * 0.00015 - 0.32 * DT, 0, SHAKE_FULL)
            push = -0.05 * ax * sign
            self.front = was[0]
        elif air is not None:
            if self.fall is None:
                self.launch(*air)
            self.air = air
            fx, fy = air
            self._tumble()
            back = math.degrees(math.atan2(fy, -fx)) if math.hypot(fx, fy) > 120 else 270.0
            back = (back + self.fall["각"] + 5.0) % 360.0 - 5.0       # 가던 길 쪽으로 끌린다. 배 앞으로는 안 넘어온다
            most = 285 if self.due > 0.2 else 205 + self.fall["각"]      # 닿기 앞에는 바닥에서 거둔다
            tail = [clamp(back, 95, clamp(most, 110, 285)) + 10 * math.sin(self.clock * 13), clamp(self.fall["빠르기"] * 0.05, -24, 24), 16 * math.sin(self.clock * 13 - 1.2)]
        elif self.flying:
            self.land()
        x, y = self.slip[0] * SLIP_K, self.slip[1] * SLIP_K
        self.slip = (x, min(0.0, y) if self.low else y) if abs(x) + abs(y) > 0.3 else (0.0, 0.0)     # 바 안에서는 바닥 밑으로 안 내려간다
        if not self.held:
            self.shaken = max(0.0, self.shaken - 0.6 * DT)
            self.sulk = max(0.0, self.sulk - DT)
            ease = self.pose.get("삐짐빼기", 0.0)
            if ease:
                self.sulk = max(0.0, self.sulk - ease * DT)
            elif self.cell()["얼굴없음"]:       # 등을 돌리고 있는 동안은 천천히 풀린다
                self.sulk = min(SULK_MAX, self.sulk + 0.8 * DT)
        if body and body["차례"]:
            self.walked += min(1.0, went / STEP_PX) if went > 0.05 else DT * 1000 / self.pose["칸 ms"]
            a = self.cell()["꼬리"]
            if a:
                tail = [a[0], (a[2] - a[0]) / 2, a[3] - a[0] - 1.5 * (a[2] - a[0])]
        elif not hang and not self.held and air is None:
            slow, k = 1.0, 1.0
            if self.lull:
                slow, k = LULL_SEC / 1.5, LULL_K * clamp(2 * math.sin(self.clock / LULL_GAP * math.tau), 0, 1)
            tail = [m + w * k * math.sin((self.clock / slow - late) / sec * math.tau) for m, w, sec, late in SWISH.values()]
        if self.ball is not None:
            if self.ball["빠르기"]:         # 말린 다음 틱부터 꼬리를 등 뒤로 만다
                tail = [96.0, 36.0, 36.0]
            self._roll()
        self._springs(tail, push, long, hang, ax * sign, sign, floor is not None)
        self._look(sign)
        hip = at(self.frame(sign), *self.cell()["엉덩이"])[1]
        self.under = -hip if not self.hangs else None if floor is None else floor - hip

    def _springs(self, tail, push, long, hang, pull, sign, ground) -> None:
        v, want = self.v, self._want
        loose = hang and (self.held or self.flying)
        v["뜀"].to(want("뜀", 0.0), 14, 0.5)
        if v["뜀"].v < 0:       # 뛰었다 내려앉으며 눌린다
            v["뜀"].v = 0.0
            if v["뜀"].s < 0:
                v["눌림"].s -= v["뜀"].s * 0.03
                v["뜀"].s = 0.0
        v["옆"].to(want("옆", 0.0), 14, 0.5)
        v["돌림"].to(want("돌림", 0.0), 14, 0.5)
        if self.held:
            v["흔들"].to(want("흔들", 0.0), 7.2, 0.16)
        elif self.flying:
            v["흔들"].to(want("흔들", 0.0), 7.2, 0.35)
        else:
            v["흔들"].to(want("흔들", 0.0), 9, 0.6)
        self._hold("흔들")
        if self.held:
            tail = [270 + v["흔들"].v * 0.35, 0.0, 0.0]
            v["휨"].to(clamp(want("휨", -v["흔들"].s * 0.011), -2, 2), 16, 0.7)
        elif self.flying:
            v["휨"].to(clamp(want("휨", -self.fall["빠르기"] * 0.004 + 1.3 * self.fall["버둥"] * math.sin(self.clock * 11)), -2, 2), 12, 0.7)
        else:
            v["휨"].to(want("휨", 0.0), 12, 0.8)
        v["늘임"].to(want("늘임", long), 13, 0.3 if self.held else 0.5)
        v["늘임"].v = clamp(v["늘임"].v, 0.9, TALL_MAX)
        v["쏠림"].to(want("쏠림", 0.0), 9, 0.32)
        v["눌림"].to(want("눌림", 0.0), 17, 0.34)
        self._hold("쏠림")
        self._hold("눌림")
        v["말랑"].to(want("말랑", 0.0), 15, 0.2)
        self._hold("말랑")
        self._dangle(loose, pull, sign)
        aim, curl = want("꼬리각", tail[0]), want("굽이", tail[1])
        left = th = None
        if loose and ground and self.under is not None and self.m.tail_seg and not self.pose.get("잡는 점"):
            left, th = self.under - 14, self.fall["각"] if self.fall is not None else v["흔들"].v     # 바닥에 닿는 만큼만 끝이 기운 쪽으로 휜다
            way = -1 if v["꼬리각"].v - th <= 270 else 1
            for _ in range(12):
                if self._tail_low(aim, curl, 0.0, th) <= left:
                    break
                curl = clamp(curl + way * 3, -36, 36)
            for _ in range(22):
                if self._tail_low(aim, curl, 0.0, th) <= left:
                    break
                aim += way * 4
        v["꼬리각"].s += push
        v["꼬리각"].to(aim, 8 if loose else 11, 0.22 if loose else 0.5)
        v["굽이"].to(clamp(curl - v["꼬리각"].s * (0.05 if loose else 0.02), -36, 36), 12, 0.5)
        v["끝"].to(clamp(want("끝", tail[2]) - v["굽이"].s * 0.12, -28, 28), 10, 0.45)
        if left is not None:        # 용수철이 늦어 바닥을 뚫으면 닿은 만큼 바로 휜다
            way = -1 if v["꼬리각"].v - th <= 270 else 1
            for _ in range(40):
                if self._tail_low(v["꼬리각"].v, v["굽이"].v, v["끝"].v, th) <= left + 6:
                    break
                if way * v["굽이"].v < 36:
                    v["굽이"].v += way * 2
                else:
                    v["꼬리각"].v += way * 3
        for k in ("뜀", "옆", "돌림", "꼬리각"):
            self._hold(k)

    def _tail_low(self, root, curl, tip, lean) -> float:
        """꼬리가 뿌리보다 얼마나 아래까지 내려가나 (무대 px)."""
        low = down = 0.0
        last = len(self.m.tail_seg) - 1
        for i, n in enumerate(self.m.tail_seg):
            down -= math.sin(math.radians(root + i * curl + (tip if i == last else 0.0) - lean)) * n
            low = max(low, down)
        return low

    def _dangle(self, loose: bool, pull: float, sign: int) -> None:
        """귀와 매달린 발: 머리와 손이 빨라지는 만큼 늦게 따라온다. 「귀」 + 는 바깥으로 눕는 쪽."""
        v = self.v
        if loose:
            vx, vy = ((self.hv or (0.0, 0.0))[0] * sign, (self.hv or (0.0, 0.0))[1]) if self.held else self.air
        else:
            vx, vy = v["쏠림"].s * 6 + v["옆"].s, v["눌림"].s * 8 - v["뜀"].s
        ax, ay = (clamp((a - b) / DT, -7000, 7000) for a, b in zip((vx, vy), self.head))
        self.head = vx, vy
        out, low, high = self._want("귀", 0.0), *SPRINGS["귀"]
        for k, (e, side) in enumerate(zip(self.ears, (-1, 1))):
            e.s += (-0.9 * ax - side * 0.45 * ay) * DT
            e.to(side * out - (v["흔들"].v * 0.12 if loose else 0.0), 17 if k else 14, 0.3)
            e.v = clamp(e.v, low, high)
        for k, f in enumerate(self.paws):
            if loose and self.fall is not None:     # 가던 길 쪽으로 끌리며 버둥댄다
                fx, fy = self.air
                drag = round_off(270 - math.degrees(math.atan2(fy, -fx)) - self.fall["각"]) if math.hypot(fx, fy) > 120 else 0.0
                f.to(clamp(drag * 0.5, -42, 42) + 34 * self.fall["버둥"] * math.sin(self.clock * 19 + k * 2.1), 14, 0.4)
                f.v = clamp(f.v, -PAW_MAX, PAW_MAX)
            elif loose:
                f.s += 0.3 * pull * DT * (1 + 0.12 * k)
                f.to(-v["흔들"].v * 0.75, 8.5 + 1.4 * k, 0.18)
                f.v = clamp(f.v, -PAW_MAX, PAW_MAX)
            else:
                f.v = f.s = 0.0

    @property
    def calm(self) -> bool:
        """숨 쉬고 꼬리만 살랑이는 중인가 (틱마다 새로 그릴 것 없이)."""
        v = self.v
        return not self.held and not self.flying and abs(self.slip[0]) + abs(self.slip[1]) < 0.5 and self.ball is None and not self.bent and self.lid < 0 and abs(v["쏠림"].s) < 1.5 and abs(v["눌림"].s) < 1.5 \
            and abs(v["꼬리각"].s) < 25 and abs(v["뜀"].s) < 20 and abs(v["옆"].s) < 20 and abs(v["돌림"].s) < 10 \
            and abs(v["말랑"].s) < 0.06 and all(abs(e.s) < 25 for e in self.ears)

    def _hold(self, k: str) -> None:
        self.v[k].v = clamp(self.v[k].v, *SPRINGS[k])

    # ---- 얼굴
    def _mien(self) -> str:
        """늘어나거나 공인 동안의 얼굴. 자세의 얼굴을 쓰면 빈 글자."""
        flat, tall, g = self.flat.v, self.long.v, self.ball
        if self.pull is not None:
            return "질끈" if flat > 0.6 else "헉" if flat > 0.12 else "아찔" if tall > 2.05 else "더못마땅" if tall > 1.55 \
                else "화남" if self.pull["버팀"] else "못마땅"
        if g is not None:
            return "감음" if g["잠"] > 0 else "아찔" if abs(g["빠르기"]) > 150 else "보통"
        return self.mien[0] if self.mien[1] > 0 and not self.held else ""

    def _look(self, sign: int) -> None:
        name, m = self._mien() or self.vals.get("얼굴", "보통"), self.m
        if self.fret in m.faces and name == "보통":
            name = self.fret
        eye = self.vals.get("시선", "커서" if name in m.gaze else "딴 데")
        if isinstance(eye, tuple):
            gx, gy = eye
        else:
            gx, gy = (0.0, 0.0) if self.look is None else (self.look[0] * 2, self.look[1])
            if eye == "딴 데":
                gx, gy = -gx, 0.0
        for i, g in enumerate((gx, gy)):        # 두 칸 사이에서 떨리지 않게 지금 칸에 조금 붙어 있는다
            if abs(g - self.gazed[i]) > 0.62:
                self.gazed[i] = round(clamp(g, -2 + i, 2 - i))
        if name in m.gaze:
            self.blink -= DT
            if self.blink <= 0:
                self.lid, self.blink = 0, 2.2 + self.rng.random() * 3.5
            if self.lid >= 0:
                shut = "반감음" if self.lid in (0, 3) else "감음"
                self.lid = self.lid + 1 if self.lid < 3 else -1
                if shut in m.faces:
                    self.face = shut
                    return
            full = f"{name}_{self.gazed[0]}_{self.gazed[1]}"
            self.face = full if full in m.faces else f"{name}_0_0"
            return
        if f"{name}_1" in m.faces and f"{name}_0" in m.faces:      # 도는 눈
            now = f"{name}_{self.ticks // 4 % 3}"
            self.face = now if now in m.faces else f"{name}_0"
            return
        if name + "_2" in m.faces:      # 흘겨보는 얼굴: 매달렸으면 흔들리는 쪽, 아니면 커서 반대쪽
            s = self.v["흔들"].s
            way = (s if abs(s) > 50 else 0) if self.held else self.gazed[0]
            side = 2 if way > 0 else -2 if way < 0 else 0
            if side and f"{name}_{side}" in m.faces:
                name = f"{name}_{side}"
        self.face = name if name in m.faces else next((f for f in ("보통_0_0", "보통") if f in m.faces), next(iter(m.faces)))

    # ---- 그릴 것
    def cell_i(self) -> int:
        body = self.m.bodies.get(self.pose["몸"])
        if body is None:
            return 0
        if self.ball is not None:
            return self.m.ball
        shape = self._shape()
        if shape is not None:
            return self.m.bodies[shape[0]]["값"][shape[1]]
        if body["값"]:
            have = body["값"]
            v = self.v["휨" if self.m.grip(self.pose["몸"]) else "쏠림"].v
            return have[min(have, key=lambda n: abs(n - v))]    # 앉은 몸은 쏠림, 매달린 몸은 휨
        return body["차례"][int(self.walked) % len(body["차례"])]

    def cell(self) -> dict:
        return self.m.cells[self.cell_i()]

    @property
    def side(self) -> float:
        """옆으로 비켜 선 만큼 (앞쪽 +, 무대 px). 바 안에서는 갈 수 있는 데까지만."""
        x = self.v["옆"].v
        return x if self.room is None else clamp(x, -max(SIDE_MIN, self.room[0]), max(SIDE_MIN, self.room[1]))

    def frame(self, sign: int = 1) -> tuple:
        """몸 칸의 원점 px → 발에서 잰 무대 px."""
        c, v = self.cell(), self.v
        if self.fall is not None:
            return self._whirl(sign)
        if self.vals.get("뒤집기"):
            sign = -sign
        if self.slip != (0.0, 0.0):
            return mul(move(self.slip[0] * sign, self.slip[1]), self._frame(sign, c, v))
        return self._frame(sign, c, v)

    def _frame(self, sign: int, c: dict, v: dict) -> tuple:
        q = v["눌림"].v + c["눌림"]
        sx, sy = 1 + 0.035 * q, 1 - 0.075 * q
        sx, sy = sx * (1 + v["말랑"].v), sy * (1 - 0.45 * v["말랑"].v)
        up = v["뜀"].v
        if self.hangs:
            gx, gy = self.grip
            tall = v["늘임"].v
            m = mul(mul(move(sign * gx, gy - up), grow(sign, 1)), turn(v["흔들"].v + v["돌림"].v))
            return mul(mul(m, grow(sx / math.sqrt(tall), sy * tall)), move(-gx, -gy))
        if self.ball is not None:       # 공: 가운데를 축으로 구른다
            x, y = c["중심"]
            up = min(up, self.base + 2 * y + 12) if self.low else up
            m = mul(mul(move(0.0, -up), grow(sign, 1)), mul(move(x, y), turn(self.ball["각"])))
            return mul(mul(m, grow(1 + v["말랑"].v, 1 - 0.45 * v["말랑"].v)), move(-x, -y))
        wide, tall = self._squeeze(c)
        air = 0.012 * math.sin(self.clock * math.tau / 3.6) if not self.m.bodies[self.pose["몸"]]["차례"] else 0.0
        sx, sy = ((1 + 0.035 * q - air * 0.5) * (1 + v["말랑"].v) / math.sqrt(v["늘임"].v),
                  (1 - 0.075 * q + air) * (1 - 0.45 * v["말랑"].v) * v["늘임"].v)
        sx, sy = sx * wide, sy * tall
        if self.low:        # 바 안: 바 높이를 안 넘는다
            top = -c["머리"][1] + c["머리"][2] * 1.2
            sy = min(sy, self.base / top)
            up = min(up, self.base - top * sy + 12)
        m = mul(mul(move(self.side * sign, -up), grow(sign, 1)), turn(v["돌림"].v + self.lean.v))
        return mul(m, grow(sx, sy))

    def plan(self, sign: int = 1) -> list:
        """[(부품, 칸 번호, 행렬)] 뒤에서 앞 차례."""
        m, c, b = self.m, self.cell(), self.frame(sign)
        i, j = near(m.bends, self.v["굽이"].v), near(m.tips, self.v["끝"].v)
        left = (self.v["굽이"].v - m.bends[i]) * 1.5        # 칸 사이 값은 뿌리에서 조금 더 돌려 메운다
        spin = -(self.v["꼬리각"].v - m.tail_base + left) - (0.0 if self.hangs else self.lean.v)     # 몸이 기울어도 꼬리는 안 눕는다
        if self.ball is not None:       # 공을 감싼 꼬리는 같은 틀로 그려 같이 구른다
            tail = [("몸", m.ball_tail, b)] if m.ball_tail is not None else []
        else:
            tail = [("꼬리", j * len(m.bends) + i, mul(mul(b, move(*c["엉덩이"])), turn(spin)))]
        front, f = c["꼬리앞"], b
        paws = m.chin if self.chin and self.fall is None and self.pose["몸"] == PRONE else c.get("발", ())
        if not self.hangs and self.ball is None:    # 얼굴은 안 늘어난다: 늘인 배율을 머리 가운데에서 되돌린다
            (wide, tall), (x, y, _) = self._squeeze(c), c["머리"]
            if wide != 1 or tall != 1:
                f = mul(mul(mul(b, move(x, y)), grow(1 / wide, 1 / tall)), move(-x, -y))
        return [*(() if front else tail),
                ("몸", self.cell_i(), b),
                *(("귀", self.cell_i() * 2 + k, mul(mul(b, move(*p)), turn(self.ears[k].v))) for k, p in enumerate(c.get("귀", ()))),
                *(("발", int(p[3]), mul(mul(b, move(p[0], p[1])), turn(self.paws[k].v - p[2]))) for k, p in enumerate(paws)),
                *(tail if front else ()),
                *(() if c["얼굴없음"] else [("얼굴", m.faces.get(self.face, 0), mul(mul(f, c["얼굴"]), m.face_inv))])]

    def rest_plan(self, pose: dict) -> list:
        """그 자세의 몸이 가만히 있을 때 (자리와 폭을 재는 그림)."""
        p = Puppet(self.m, 1)
        p.pose = {**pose, "줄": [], "툭": {}}
        p.face = next((f for f in ("보통_0_0", "보통") if f in p.m.faces), next(iter(p.m.faces)))
        if p.hangs:
            p.v["꼬리각"].v, p.v["굽이"].v, p.v["끝"].v = 270.0, 0.0, 0.0
        return p.plan(1)

    # ---- 누른 자리
    def touch(self, x: float, y: float, sign: int, places: dict, s: float) -> str:
        """발에서 잰 무대 px (x, y) 가 몸의 어디인가. 꼬리는 지금 휜 모양 그대로 본다. `s` 는 그리는 배율."""
        plan = self.plan(sign)
        rows = places.get(self.pose["몸"]) or places.get("기본") or []
        row = {p[0]: p for p in plan}
        fx, fy = at(inv(row["몸"][2]), x, y)
        on_body = self._gap("몸", row["몸"], x, y, s)
        tail = self._gap("꼬리", row["꼬리"], x, y, s) if "꼬리" in row else 99.0
        if on_body > 0 and tail < on_body:
            return "꼬리"
        best, far = "", 1e9
        for name, (l, t, r, b) in rows:
            d = math.hypot(max(l - fx, 0, fx - r), max(t - fy, 0, fy - b))
            if d == 0:
                return name
            if d < far:
                best, far = name, d
        return best

    def zone(self, x: float, y: float, sign: int, places: dict) -> str:
        """발에서 잰 무대 px (x, y) 가 드는 몸 자리의 네모. 몸 밖이면 빈 글자."""
        x, y = at(inv(self.frame(sign)), x, y)
        body = re.sub(r"[+-]?\d+$", "", self.cell()["이름"])
        return next((n for n, (l, t, r, b) in places.get(body) or places.get("기본") or () if l <= x <= r and t <= y <= b), "")

    def _gap(self, part: str, row, x, y, s) -> float:
        """그 부품의 칠해진 데까지 얼마나 떨어졌나 (칸을 줄인 그림의 px, 대충)."""
        sh = self.m.sheets[part]
        im, l, t = sh.cells(s)[row[1]]
        px, py = at(inv(row[2]), x, y)
        px, py = (px + sh.ox) * s - l, (py + sh.oy) * s - t
        a = im.getchannel("a") if "a" in im.getbands() else im.getchannel("A")
        for r in (0, 1, 2, 3, 5, 8, 12, 18, 30):
            box = (int(px) - r, int(py) - r, int(px) + r + 1, int(py) + r + 1)
            if box[2] > 0 and box[3] > 0 and box[0] < im.width and box[1] < im.height \
                    and a.crop(box).getextrema()[1] > 90:
                return r
        return 99.0


# ---------------------------------------------------------------- 그리기
def round_plan(plan, s: float) -> tuple:
    """눈에 안 띄는 차이는 같은 그림으로 (숨만 쉬는 동안 틱마다 다시 그리지 않게)."""
    return tuple((p, i, *(round(v * 200) for v in m[:4]), round(m[4] * s * 4), round(m[5] * s * 4)) for p, i, m in plan)


def cell_scale(s: float, size: float) -> float:
    """화면 배율 `s` 로 그릴 때 쓸 칸의 배율. `size` 는 화면에서의 키(px)."""
    return s if size > FINE_PX else s * 2


def draw(model: Model, plan, s: float, size: float, cells: float | None = None):
    """그릴 목록 → (RGBA, 발이 그림 바닥에서 몇 px 위인가). 발은 그림의 가로 가운데. `s` 는 무대 px → 화면 px,
    `cells` 는 미리 줄여 둔 칸의 배율(크기가 바뀌는 동안 칸을 다시 줄이지 않게)."""
    from PIL import Image

    n = 1 if size > FINE_PX else 2
    z = s * n
    zc = cells or z
    r = z / zc
    layers, half, top, low = [], 1.0, 1.0, 1.0
    for part, i, m in plan:
        sh = model.sheets[part]
        im, l, t = sh.cells(zc)[i]
        # 줄인 칸의 px → 화면 px: 칸은 이미 zc 배다
        k = mul((m[0] * r, m[1] * r, m[2] * r, m[3] * r, m[4] * z, m[5] * z), move(l - sh.ox * zc, t - sh.oy * zc))
        xs, ys = zip(*(at(k, x, y) for x in (0, im.width) for y in (0, im.height)))
        box = math.floor(min(xs)), math.floor(min(ys)), math.ceil(max(xs)), math.ceil(max(ys))
        half, top, low = max(half, -box[0], box[2]), max(top, -box[1]), max(low, box[3])
        layers.append((im, inv(k), box))
    half, top, low = (math.ceil(v / n) * n for v in (half, top, low))
    out = Image.new("RGBA", (2 * half, top + low))
    for im, k, (l, t, e, b) in layers:
        got = im.transform((max(1, e - l), max(1, b - t)), Image.AFFINE,
                           (k[0], k[2], k[0] * l + k[2] * t + k[4], k[1], k[3], k[1] * l + k[3] * t + k[5]), Image.BICUBIC)
        out.alpha_composite(got.convert("RGBA"), (half + l, top + t))
    if n > 1:
        out = out.convert("RGBa").reduce(n).convert("RGBA")
    return out, low // n
