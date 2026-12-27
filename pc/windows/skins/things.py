"""
바 위에서 노는 물건 창(`Thing`)과 오른쪽 끝에서 나오는 옷장(`Closet`), 그 둘을 돌리는 `Things`.

- 물건 하나 = 테두리 없는 투명 바탕의 작은 맨 위 창 하나. 눌러도 포커스를 안 뺏고 그림 밖은 뒤 창이 눌린다.
- 바 윗변이 바닥이다(`Field.floor`). 끌고, 던지고, 떨어뜨리고, 다른 창 제목 줄에 얹는다.
  ★ 주인공은 캐릭터다. 물건은 튕기거나 구르거나 돌지 않는다(12-27 사용자: 공의 디테일에 신경 쓰지 말 것).
  놓는 순간 떨어질 자리를 마당 안으로 정하고(`launch`) 포물선 하나로 가서 바로 선다. 그래서 캐릭터는
  던져진 순간 어디로 뛸지 안다(`Act.land_x`·`land_in`).
- 옷장은 마당 오른쪽 끝 바닥선 뒤에서 올라오고, 누르면 열리고, 한동안 안 누르면 내려간다.
  열린 장은 문이나 오른쪽 위 × 를 누르면 닫히고 곧 내려간다. 아래 서랍을 누르면 서랍이 열려 물건들이 들어 있다.
- 여기서는 무슨 장면이 나올지 모른다. 있었던 일(`Act`)을 `on_act` 로 알리고, 엔진이 답으로
  `remove`·`swap`·`put_back`·`pin`·`wardrobe` 를 부른다. 아무것도 안 부르면 물건은 그냥 떨어져 선다.
- 스스로 도는 시계가 없다. 엔진이 틱마다 `tick(지금, 캐릭터 네모)` 를 부른다.

좌표는 전부 화면 좌표(Tk 논리 픽셀, 음수 가능). 위쪽 절반은 Tk 를 모르는 셈이라 시험이 바로 부른다.
혼자 띄워 보기: `pc/windows` 에서 `python -m skins.things [light|dark]`
"""

from __future__ import annotations

import math
import sys
import tkinter as tk
from dataclasses import dataclass
from typing import Callable, NamedTuple

from PIL import Image, ImageDraw, ImageTk

from . import carry, wins
from .base import P, ShakeMeter

THINGS_MAX = 3          # 한 번에 살아 있는 물건 (옷장에서 꺼낸 옷은 안 셈)
FADE_SEC = 0.6          # 옅게 나타나고 사라지는 시간
SLOP = 4                # 이만큼 넘게 움직여야 끈 것
GRAVITY = 2600.0        # 캐릭터 던지기와 같은 숫자
THROW_SPEED = 1100.0    # 이보다 빠르게 놓으면 던진 것
RISE_OVER = 24.0        # 바닥 아래에서 놓았을 때 바닥보다 더 떠오르는 높이
# 캐릭터와의 거리
NEAR = 10               # 캐릭터 네모에서 이만큼 밖까지 준 것으로 친다
HEAD_SIDE, HEAD_UP = 26, 110  # 머리 위로 치는 옆 여유와 높이
HEAD_SEC = 0.8
# 옷장
CLOSET_GAP = 16         # 옷장 왼쪽에 비워 두는 폭
CLOSET_SLIDE = 0.5
CLOSET_WAIT = 8.0       # 닫힌 채 안 누르면
CLOSET_OPEN = 10.0      # 열린 채 마지막으로 만진 때부터
CLOSET_BYE = 0.9        # 손으로 닫으면 이만큼 뒤 내려간다
CLOSE_R = 9             # 닫기 × 동그라미의 반지름
DRAWER_POP = -520.0     # 서랍 속 물건을 그냥 눌렀을 때 튀어나오는 빠르기 (px/초)
CLOSET_KEY, CLOSET_OPEN_KEY = 44, 150
HOME_SEC = 0.22         # 꺼낸 옷이 옷장으로 돌아가는 시간
HIGH_ROOM = 64          # 바 위로 이만큼 없으면 바 아랫변이 바닥
# 주기 (틱 수)
PERCH_CHECK = 4
COVER_CHECK = 6


# ================================================================ Tk 없는 셈

class Field(NamedTuple):
    """놀이 마당. `floor` 바닥선, `left`·`right` 마당 양 끝, `box` 바가 있는 모니터 네모."""

    floor: float
    left: float
    right: float
    box: tuple[float, float, float, float]


class Act(NamedTuple):
    """있었던 일 하나. 종류: 잡음 · 줌 · 놓임 · 머리 위에 듦 · 높이 있음 · 던져짐 · 흔듦 · 물건끼리 · 벗음 · 옷장 열림 · 옷장 들어감"""

    kind: str
    item: str = ""
    place: str = ""       # 바닥 · 공중 · 높은 곳 · 오른쪽 끝
    when: float = 0.0
    x: float = 0.0        # 물건 발 가운데 (화면)
    y: float = 0.0
    vx: float = 0.0       # 던져짐: 놓는 순간 빠르기
    vy: float = 0.0
    other: str = ""       # 물건끼리: 밑에 있던 물건
    source: str = ""      # 옷장에서 꺼낸 것이면 "옷장"
    thrown: bool = False  # 놓임·줌: 던진 것이 멎었거나 캐릭터에 닿았다
    land_x: float = 0.0   # 던져짐: 떨어질 자리(발 가운데)와 거기까지 걸리는 초
    land_in: float = 0.0


class Outfit(NamedTuple):
    """옷장에 걸 차림. `spot` 은 열린 옷장 그림 안의 (가운데 x, 바닥 y, 높이). 없으면 고르게 건다."""

    name: str
    picture: object
    key: float = 32
    spot: tuple[float, float, float] | None = None


def field_of(bar, box, left: float | None = None, right: float | None = None) -> Field:
    """바 네모와 모니터 네모로 마당을 정한다. 바가 화면 맨 위에 붙어 윗변 위가 좁으면 아랫변이 바닥이다."""
    floor = bar[1] if bar[1] - box[1] >= HIGH_ROOM else bar[3]
    lo = bar[0] if left is None else left
    hi = bar[2] if right is None else right
    lo, hi = max(lo, box[0]), min(hi, box[2])
    return Field(float(floor), float(lo), float(max(lo, hi)), tuple(float(v) for v in box))


def yard(field: Field, w: float, closet_w: float = 0.0) -> tuple[float, float]:
    """폭 `w` 물건의 발 가운데가 설 수 있는 양 끝. 오른쪽 끝은 옷장 몫으로 비운다."""
    lo = field.left + w / 2
    hi = field.right - (closet_w + CLOSET_GAP if closet_w else 0) - w / 2
    return (lo, hi) if hi >= lo else ((lo + hi) / 2,) * 2


def clamp(v: float, lo: float, hi: float) -> float:
    return min(hi, max(lo, v))


def clear_x(x: float, w: float, lo: float, hi: float, others) -> float:
    """다른 물건([(x, w)])과 안 겹치는 가장 가까운 자리. 자리가 없으면 끝만 맞춘다."""
    x = clamp(x, lo, hi)
    hit = lambda v: any(abs(v - ox) < (w + ow) / 2 - 1 for ox, ow in others)  # noqa: E731
    if not hit(x):
        return x
    spots = [v for ox, ow in others for v in (ox - (w + ow) / 2 - 2, ox + (w + ow) / 2 + 2)
             if lo <= v <= hi and not hit(v)]
    return min(spots, key=lambda v: abs(v - x)) if spots else x


@dataclass
class Body:
    """물건의 몸. (x, y) 는 발 가운데, `land` 는 떨어질 x."""

    x: float
    y: float
    w: float
    h: float
    vx: float = 0.0
    vy: float = 0.0
    land: float = 0.0

    @property
    def box(self) -> tuple[float, float, float, float]:
        return self.x - self.w / 2, self.y - self.h, self.x + self.w / 2, self.y

    def stand(self, x: float, y: float) -> None:
        self.x, self.y, self.vx, self.vy, self.land = x, y, 0.0, 0.0, x


def launch(b: Body, field: Field, spot: Callable[[float], float], vx: float = 0.0, vy: float = 0.0) -> float:
    """손에서 놓였다. 그대로 두면 떨어질 x 를 `spot` 으로 마당 안 빈자리에 맞추고 거기로 가는 포물선을 정한다.
    화면 위로는 안 나가고, 바닥 아래에서 놓으면 바닥 위로 떠오른다. 걸리는 초를 낸다."""
    room = max(0.0, b.y - b.h - field.box[1])
    vy = max(vy, -math.sqrt(2 * GRAVITY * room))
    if b.y > field.floor:
        over = clamp(field.floor - b.h - field.box[1], 0.0, RISE_OVER)
        vy = min(vy, -math.sqrt(2 * GRAVITY * (b.y - field.floor + over)))
    sec = (-vy + math.sqrt(max(0.0, vy * vy + 2 * GRAVITY * (field.floor - b.y)))) / GRAVITY
    b.land = spot(b.x + vx * sec)
    b.vx, b.vy = (b.land - b.x) / max(sec, 0.04), vy
    return sec


def step_body(b: Body, dt: float, floor: float) -> bool:
    """몸을 dt 초 움직인다. 바닥에 닿아 섰으면 참."""
    b.x += b.vx * dt
    b.y += b.vy * dt + GRAVITY * dt * dt / 2
    b.vy += GRAVITY * dt
    if b.vy > 0 and b.y >= floor:
        b.stand(b.land, floor)
        return True
    return False


def hand_speed(trail, now: float) -> tuple[float, float]:
    """놓기 직전 0.12초 동안 손이 움직인 빠르기. `trail` = [(때, x, y)]."""
    pts = [p for p in trail if now - p[0] <= 0.12]
    if len(pts) < 2 or pts[-1][0] - pts[0][0] < 0.015:
        return 0.0, 0.0
    dt = pts[-1][0] - pts[0][0]
    return (pts[-1][1] - pts[0][1]) / dt, (pts[-1][2] - pts[0][2]) / dt


def touch(a, b, pad: float = 0.0) -> bool:
    """두 네모가 겹치나 (`pad` 만큼 넉넉히)."""
    return a[0] < b[2] + pad and a[2] > b[0] - pad and a[1] < b[3] + pad and a[3] > b[1] - pad


def over_head(item, who) -> bool:
    """물건 네모가 캐릭터 네모의 머리 위에 떠 있나."""
    cx = (item[0] + item[2]) / 2
    return who[0] - HEAD_SIDE <= cx <= who[2] + HEAD_SIDE and who[1] - HEAD_UP <= item[3] <= who[1] + 4


# ---------------------------------------------------------------- 옷장 셈

def closet_box(field: Field, w: float, h: float):
    """닫힌 옷장이 다 올라왔을 때의 네모: 마당 오른쪽 끝에 붙어 바닥선 위에 선다."""
    right = max(field.right, field.left + w)
    return right - w, field.floor - h, right, field.floor


def open_box(shut, w: float, h: float, screen, who=None):
    """열린 옷장의 네모. 닫힌 자리에서 오른쪽으로 펴고, 화면을 넘으면 안으로 당긴다.
    그래서 캐릭터를 가리게 되면 캐릭터 머리 위로 올린다."""
    x = clamp(shut[0], screen[0], max(screen[0], screen[2] - w))
    y = clamp(shut[3], min(screen[3], screen[1] + h), screen[3])
    box = x, y - h, x + w, y
    if who is not None and touch(box, who) and who[1] - 2 - h >= screen[1]:
        y = who[1] - 2
        box = x, y - h, x + w, y
    return box


def rack(sizes, w: float, h: float, spots=None) -> list[tuple[float, float, float, float]]:
    """열린 옷장(w×h) 안에 옷을 거는 칸. `sizes` = [(폭 ÷ 높이, 원하는 높이)], `spots` = [(x, 바닥 y, 높이) | None].
    자리가 적힌 것은 그대로, 나머지는 네 벌씩 줄을 지어 고르게."""
    n = len(sizes)
    rows = max(1, math.ceil(n / 4))
    per = math.ceil(n / rows) if n else 1
    pad, out = 10.0, []
    cell_h = (h - pad * 2) / rows
    for i, (ratio, key) in enumerate(sizes):
        spot = spots[i] if spots else None
        if spot:
            cx, bottom, tall = spot
            wide = tall * ratio
        else:
            row, col = divmod(i, per)
            count = min(per, n - row * per)
            cell_w = (w - pad * 2) / count
            tall = min(key, cell_h - 8)
            wide = tall * ratio
            if wide > cell_w - 6:
                tall, wide = tall * (cell_w - 6) / wide, cell_w - 6
            cx, bottom = pad + cell_w * (col + 0.5), pad + cell_h * (row + 1) - 4
        out.append((cx - wide / 2, bottom - tall, cx + wide / 2, bottom))
    return out


def pick_slot(slots, x: float, y: float, pad: float = 4.0) -> int | None:
    """누른 자리의 칸. 여럿에 걸치면 가운데가 가까운 것."""
    near = [i for i, s in enumerate(slots)
            if s[0] - pad <= x <= s[2] + pad and s[1] - pad <= y <= s[3] + pad]
    return min(near, key=lambda i: math.hypot((slots[i][0] + slots[i][2]) / 2 - x,
                                              (slots[i][1] + slots[i][3]) / 2 - y)) if near else None


class ClosetState:
    """옷장이 나오고 들어가는 때. `p` 는 올라온 몫 0~1."""

    def __init__(self) -> None:
        self.p = 0.0
        self.on = False
        self.open = False
        self.used: float | None = None  # 마지막으로 만진 때. None 이면 다음 틱부터 센다

    def show(self) -> None:
        if not self.on:
            self.on, self.used = True, None

    def hide(self) -> None:
        self.on = self.open = False

    def press(self, now: float) -> None:
        """장을 눌렀다: 닫혀 있으면 열고 열려 있으면 닫는다(곧 내려간다). 덜 올라왔으면 무시."""
        if self.on and self.p >= 0.6:
            self.open = not self.open
            self.used = now if self.open else now - CLOSET_WAIT + CLOSET_BYE

    def step(self, now: float, dt: float, busy: bool = False) -> bool:
        """시간이 흐른다. 오래 안 눌러 스스로 들어가기 시작한 틱에만 참. `busy` 면 기다린다."""
        left = False
        if self.on:
            if busy or self.used is None:
                self.used = now
            elif now - self.used > (CLOSET_OPEN if self.open else CLOSET_WAIT):
                self.hide()
                left = True
        self.p = clamp(self.p + (dt if self.on else -dt) / CLOSET_SLIDE, 0.0, 1.0)
        return left


# ================================================================ 그림

def load(picture, key: float) -> Image.Image | None:
    """그림(경로 또는 PIL 그림)을 높이 `key` 로. 못 읽으면 None."""
    try:
        if isinstance(picture, Image.Image):
            im = picture.convert("RGBA")
        else:
            with Image.open(picture) as f:
                im = f.convert("RGBA")
        h = max(1, round(key))
        return im.resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)
    except Exception:  # noqa: BLE001 (없거나 깨진 그림은 안 뜰 뿐이다)
        return None


def close_mark(lit: bool) -> Image.Image:
    """열린 옷장의 닫기 단추 (동그라미 안의 ×)."""
    n, d = 4, CLOSE_R * 2 + 1
    im = Image.new("RGBA", (d * n, d * n), (0, 0, 0, 0))
    g = ImageDraw.Draw(im)
    g.ellipse((n / 2, n / 2, (d - 0.5) * n, (d - 0.5) * n), fill=P.red if lit else P.bg, outline=P.label, width=n)
    a, b = d * n * 0.32, d * n * 0.68
    for line in ((a, a, b, b), (a, b, b, a)):
        g.line(line, fill=P.bg if lit else P.title, width=round(n * 1.8))
    return im.resize((d, d), Image.LANCZOS)


def on_key(im: Image.Image) -> Image.Image:
    """투명색 바탕 위에 얹은 그림. 가장자리는 반으로 잘라 투명색이 안 비친다."""
    out = Image.new("RGB", im.size, carry.KEY)
    im = carry.solid(im)
    out.paste(im, (0, 0), im)
    return out


def plain_closet(clothes: int | None = None) -> Image.Image:
    """팩이 옷장 그림을 안 줬을 때 쓰는 바 색의 수수한 장. `clothes` 를 주면 그 수에 맞춘 열린 장."""
    is_open = clothes is not None
    rows = max(1, math.ceil((clothes or 1) / 4))
    per = max(1, math.ceil((clothes or 1) / rows))
    w, h, k = (20 + per * 46, 20 + rows * 46, 4) if is_open else (38, 44, 8)
    im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = lambda *v: tuple(n * k for n in v)  # noqa: E731
    d.rounded_rectangle(s(0, 0, w - 0.5, h - 0.5), radius=5 * k, fill=P.track, outline=P.label, width=2 * k)
    if is_open:
        d.rounded_rectangle(s(7, 7, w - 7.5, h - 7.5), radius=3 * k, fill=P.bg)
        for i in range(1, rows):
            d.line(s(8, 10 + 46 * i, w - 8, 10 + 46 * i), fill=P.label, width=2 * k)
    else:
        d.line(s(w / 2, 5, w / 2, h - 6), fill=P.label, width=2 * k)
        for x in (w / 2 - 5, w / 2 + 5):
            d.ellipse(s(x - 1.7, h / 2 - 1.7, x + 1.7, h / 2 + 1.7), fill=P.label)
    return im.resize((w, h), Image.LANCZOS)


# ================================================================ 창

_u32 = None


def _user32():
    """GIL 을 쥔 채 부르는 user32 (창을 만지는 호출이 그 자리에서 Tk 콜백을 돌릴 수 있다)."""
    global _u32
    if _u32 is None and sys.platform == "win32":
        import ctypes
        from ctypes import wintypes as wt

        u = ctypes.PyDLL("user32")
        u.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
        u.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, wt.LONG]
        u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [wt.POINT], wt.HWND
        u.GetAncestor.argtypes, u.GetAncestor.restype = [wt.HWND, wt.UINT], wt.HWND
        u.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
        u.GetAsyncKeyState.argtypes = [ctypes.c_int]
        u.GetAsyncKeyState.restype = ctypes.c_short
        _u32 = u
    return _u32


def frame_of(top: tk.Misc) -> int:
    return int(top.wm_frame(), 16)


def _quiet(top: tk.Toplevel) -> None:
    """작업표시줄에 안 뜨고 눌러도 포커스를 안 뺏게."""
    u = _user32()
    if u is None:
        return
    top.update_idletasks()
    hwnd = frame_of(top)
    style = u.GetWindowLongW(hwnd, -20)
    want = (style | 0x80 | 0x08000000) & ~0x40000  # TOOLWINDOW | NOACTIVATE, APPWINDOW 뺌
    if want != style:
        u.SetWindowLongW(hwnd, -20, want)


def mouse_down() -> bool:
    """마우스 단추(왼쪽·오른쪽)가 하나라도 눌려 있나. 뗀 것을 못 받았을 때 알아채려고 쓴다."""
    u = _user32()
    return u is None or bool((u.GetAsyncKeyState(1) | u.GetAsyncKeyState(2)) & 0x8000)


class Pane:
    """투명 바탕의 맨 위 작은 창 하나. 물건과 옷장이 같이 쓴다."""

    def __init__(self, master: tk.Misc, grip):
        self.top = tk.Toplevel(master)
        self.top.withdraw()
        self.top.overrideredirect(True)
        self.top.attributes("-topmost", True, "-transparentcolor", carry.KEY)
        self.top.configure(bg=carry.KEY)
        self.canvas = tk.Canvas(self.top, bg=carry.KEY, highlightthickness=0, bd=0, cursor="hand2")
        self.canvas.pack(fill="both", expand=True)
        self.image = self.canvas.create_image(0, 0, anchor="nw")
        self.photo = None
        self.geo = None
        self.alpha = 1.0
        self.solid_at = (0, 0)  # 그림이 있는 맨 아래 점 (가려졌는지 짚어 볼 자리)
        for event, fn in zip(("<Button-1>", "<B1-Motion>", "<ButtonRelease-1>"), grip):
            self.canvas.bind(event, lambda e, fn=fn: fn(e.x_root, e.y_root))

    def put(self, x: float, y: float, w: int, h: int) -> None:
        geo = round(x), round(y), int(w), int(h)
        # 창 순서를 바꾸는 사이에 옮기면 Tk 가 늦게 온 옛 자리로 되돌릴 때가 있다: 어긋나 있으면 다시 옮긴다
        if geo != self.geo or (self.top.winfo_x(), self.top.winfo_y()) != geo[:2]:
            self.geo = geo
            self.top.geometry(f"{geo[2]}x{geo[3]}+{geo[0]}+{geo[1]}")
        if self.top.state() == "withdrawn":
            self.top.deiconify()
            _quiet(self.top)
            self.top.lift()

    def draw(self, photo, x: int = 0, y: int = 0) -> None:
        if photo is not self.photo:
            self.photo = photo
            self.canvas.itemconfigure(self.image, image=photo)
        self.canvas.coords(self.image, x, y)

    def fade(self, alpha: float) -> None:
        alpha = round(clamp(alpha, 0.0, 1.0), 2)
        if alpha != self.alpha:
            self.alpha = alpha
            self.top.attributes("-alpha", alpha)

    def hide(self) -> None:
        if self.top.state() != "withdrawn":
            self.top.withdraw()

    def keep_above(self, bar_hwnd: int) -> None:
        """작업표시줄이나 바에 덮였을 때만 다시 올린다 (다른 맨 위 창과는 다투지 않는다)."""
        u = _user32()
        if u is None or self.geo is None or self.top.state() == "withdrawn":
            return
        import ctypes
        from ctypes import wintypes as wt

        at = wt.POINT(self.geo[0] + self.solid_at[0], self.geo[1] + self.solid_at[1])
        hwnd = u.WindowFromPoint(at)
        root = (u.GetAncestor(hwnd, 2) or hwnd) if hwnd else 0
        if not root or root == frame_of(self.top):
            return
        name = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(root, name, 64)
        if root == bar_hwnd or name.value in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            self.top.lift()

    def close(self) -> None:
        try:
            self.top.destroy()
        except tk.TclError:
            pass


def _lowest(im: Image.Image) -> tuple[int, int]:
    """그림이 있는 맨 아래 줄의 가운데 점."""
    a = im.getchannel("A").point(lambda v: 255 if v >= 110 else 0)
    box = a.getbbox()
    if not box:
        return im.width // 2, im.height // 2
    row = [x for x in range(im.width) if a.getpixel((x, box[3] - 1))]
    return row[len(row) // 2], box[3] - 1


class Thing:
    """물건 하나. `mode`: 섬 · 듦 · 낢 · 얹힘 · 뜸(안 떨어지는 것) · 쥠(엔진이 붙듦) · 돌아감(옷장으로)."""

    def __init__(self, owner: "Things", name: str, im: Image.Image, x: float, y: float,
                 source: str = "", grip: bool = True):
        self.owner, self.name, self.source = owner, name, source
        self.mode = "섬"
        self.fade_to, self.fade_at = 1.0, None
        self.fresh = False      # 새로 생겨 옅게 나타나는 중 (다 나타나면 「놓임」)
        self.thrown = self.hidden = False
        self.clear = False      # 던진 뒤 캐릭터에서 한 번 떨어졌나 (그 뒤에 닿아야 받은 것)
        self.perch = None       # (창, 네모)
        self.aloft = False      # 놓아도 안 떨어지고 그 자리에 뜬다 (비구름)
        self.shift = 0          # 그림만 옆으로 비키는 px (흔들림)
        self.home = None        # 돌아감: (시작 때, 시작 점, 끝 점)
        g = (lambda x, y: owner._down(self, x, y), owner._move, owner._up)
        self.pane = Pane(owner.canvas, g if grip else (lambda *_: None,) * 3)
        self.body = Body(x, y, *im.size)
        self.dress(im)

    def dress(self, im: Image.Image) -> None:
        self.im = im
        self.photo = ImageTk.PhotoImage(on_key(im), master=self.pane.top)
        self.body.w, self.body.h = im.size
        self.pane.solid_at = _lowest(im)

    def show(self) -> None:
        """몸 자리에 그린다."""
        if self.hidden:
            self.pane.hide()
            return
        self.pane.draw(self.photo)
        self.pane.put(self.body.x - self.body.w / 2 + self.shift, self.body.y - self.body.h, *self.im.size)


class Closet:
    """옷장 창 둘(닫힌 장 · 열린 장)과 옷걸이."""

    def __init__(self, owner: "Things"):
        self.owner = owner
        self.state = ClosetState()
        self.outfits: list[Outfit] = []
        self.worn = ""
        self.out = ""            # 꺼내 든 옷
        self.hover: tuple | None = None     # 커서가 있는 곳 (`at`)
        self.drawer: dict | None = None     # 서랍 자료 {"그림", "누르는 곳", "칸"}
        self.stock: Callable[[], list] = list   # 서랍을 열 때 들어 있을 물건들
        self.pulled = False                 # 서랍이 열려 있다
        self.goods: list = []               # 서랍 속 물건 [(Outfit, 그림, 네모)]
        self.pulled_im = None
        self.shut_im = self.open_im = None
        self.shut_pane: Pane | None = None
        self.open_pane: Pane | None = None
        self.slots: list = []
        self.cloth: list = []
        self.look = None         # 지금 그려 둔 열린 장의 모양
        self.at_open = None
        self.art = (None, None, CLOSET_KEY, CLOSET_OPEN_KEY)

    def pictures(self):
        if self.shut_im is None:
            shut, opened, key, open_key = self.art
            self.shut_im = load(shut, key) if shut is not None else None
            self.open_im = load(opened, open_key) if opened is not None else None
            self.scale = 1.0
            if self.open_im is not None:
                try:
                    im = opened if isinstance(opened, Image.Image) else Image.open(opened)
                    self.scale = self.open_im.height / im.height
                except Exception:  # noqa: BLE001
                    pass
            self.shut_im = self.shut_im or plain_closet()
            self.plain = self.open_im is None
            self.open_im = self.open_im or plain_closet(0)
        return self.shut_im, self.open_im

    def board(self) -> Image.Image:
        """옷을 걸 바탕: 열린 장, 서랍이 열렸으면 서랍까지 열린 장 (왼쪽 위가 같은 자리다)."""
        if not self.pulled:
            return self.open_im
        if self.pulled_im is None:
            with Image.open(self.drawer["그림"]) as f:
                self.pulled_im = load(self.drawer["그림"], f.height * self.scale) or self.open_im
        return self.pulled_im

    def pull(self, on: bool) -> None:
        """서랍을 열거나 닫는다. 열 때마다 다음 물건들이 들어 있다."""
        self.pulled, self.goods, self.at_open = on, [], None
        if on:
            cells = [tuple(v * self.scale for v in c) for c in self.drawer["칸"]]
            for o, (x, y, tall) in zip(self.stock(), cells):
                im = load(o.picture, tall)
                gap = min((abs(x - c[0]) for c in cells if c[0] != x and abs(c[1] - y) < tall), default=1e9) - 3
                if im is not None and im.width > gap:
                    im = load(o.picture, tall * gap / im.width)
                if im is not None:
                    self.goods.append((o, im, (x - im.width / 2, y - im.height, x + im.width / 2, y)))
        self.look = None

    def room(self, field: Field) -> float:
        """마당 오른쪽 끝에서 옷장이 차지하는 폭."""
        wide = self.pictures()[0].width
        if self.at_open is not None and self.at_open[3] >= field.floor - 2:
            wide = max(wide, field.right - self.at_open[0])
        return wide

    def fill(self, outfits, worn: str) -> None:
        """걸 옷과 입은 옷을 받는다."""
        self.pictures()
        outfits = [o if isinstance(o, Outfit) else Outfit(*o) for o in outfits]
        self.worn = worn or ""
        if outfits != self.outfits:
            self.outfits, self.cloth = [], []
            for o in outfits:
                key = o.spot[2] * self.scale if o.spot else o.key
                im = load(o.picture, key)
                if im is not None:
                    self.outfits.append(o)
                    self.cloth.append(im)
            spots = [o.spot and tuple(v * self.scale for v in o.spot) for o in self.outfits]
            sizes = [(im.width / im.height, o.key) for o, im in zip(self.outfits, self.cloth)]
            if self.plain:
                self.open_im, self.at_open = plain_closet(len(sizes)), None
            self.slots = rack(sizes, *self.open_im.size, spots)
            self.cloth = [im.resize((max(1, round(s[2] - s[0])), max(1, round(s[3] - s[1]))), Image.LANCZOS)
                          for im, s in zip(self.cloth, self.slots)]
        self.look = None

    def inside(self) -> Image.Image:
        """열린 장에 옷을 건 그림. 입은 옷과 꺼낸 옷 자리는 옷 모양 그늘만 남긴다."""
        im = self.board().copy()
        for i, (o, cloth, s) in enumerate(zip(self.outfits, self.cloth, self.slots)):
            x, y = round(s[0]), round(s[1])
            lit = self.hover == ("옷", i)
            if o.name in (self.worn, self.out):
                shade = Image.new("RGBA", cloth.size, P.label)
                shade.putalpha(cloth.getchannel("A").point(lambda v: v * (150 if lit else 90) // 255))
                im.alpha_composite(shade, (max(0, x), max(0, y)))
            else:
                im.alpha_composite(cloth, (max(0, x), max(0, y - (3 if lit else 0))))
        for i, (_o, pic, s) in enumerate(self.goods):
            im.alpha_composite(pic, (max(0, round(s[0])), max(0, round(s[1]) - (3 if self.hover == ("물건", i) else 0))))
        box = self._spot("누르는 곳")
        if self.hover == ("서랍", 0) and box and not self.pulled:   # 열리는 데라고 밝게
            lamp = Image.new("RGBA", (round(box[2] - box[0]), round(box[3] - box[1])), "#ffffff")
            part = im.crop((round(box[0]), round(box[1]), round(box[0]) + lamp.width, round(box[1]) + lamp.height))
            lamp.putalpha(part.convert("L").point(lambda v: max(0, v - 110)))      # 검은 테두리는 그대로
            im.alpha_composite(lamp, (round(box[0]), round(box[1])))
        mark = close_mark(self.hover == ("닫기", 0))
        im.alpha_composite(mark, (im.width - mark.width, 0))
        return im

    def _spot(self, name: str):
        """서랍 자료의 (x, y, w, h) → 지금 크기의 네모."""
        if self.drawer is None:
            return None
        x, y, w, h = (v * self.scale for v in self.drawer[name])
        return x, y, x + w, y + h

    def _in_drawer(self, x: float, y: float) -> bool:
        """서랍 위인가. 열려 있으면 칸이 있는 데까지."""
        box = self._spot("누르는 곳")
        if box is None:
            return False
        if self.pulled:
            boxes = [box] + [s for _o, _im, s in self.goods]
            box = min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), self.board().height
        return box[0] <= x <= box[2] and box[1] <= y <= box[3]

    def slot_xy(self, name: str):
        """그 옷이 걸린 자리의 발 가운데 (화면). 옷장이 안 열렸으면 None."""
        if self.at_open is None:
            return None
        for o, s in zip(self.outfits, self.slots):
            if o.name == name:
                return self.at_open[0] + (s[0] + s[2]) / 2, self.at_open[1] + s[3]
        return None

    def tick(self, now: float, dt: float, field: Field, who) -> None:
        st = self.state
        was = st.on
        left = st.step(now, dt, busy=self.out != "")
        if st.p <= 0 and not st.on:
            for pane in (self.shut_pane, self.open_pane):
                if pane is not None:
                    pane.hide()
            self.at_open = None
        else:
            self.show(field, who)
        if was and left:
            self.owner._say("옷장 들어감", place="오른쪽 끝")

    def show(self, field: Field, who) -> None:
        st = self.state
        shut, opened = self.pictures()
        box = closet_box(field, *shut.size)
        if self.shut_pane is None:
            self.shut_pane = Pane(self.owner.canvas, (self.press_shut, lambda *_: None, lambda *_: None))
            self.shut_photo = ImageTk.PhotoImage(on_key(shut), master=self.shut_pane.top)
            self.shut_pane.solid_at = _lowest(shut)
        if st.open:
            if self.open_pane is None:
                self.open_pane = Pane(self.owner.canvas, (self.press_open, self.owner._move, self.owner._up))
                self.open_pane.canvas.bind("<Motion>", self.on_hover)
                self.open_pane.canvas.bind("<Leave>", lambda _e: self.on_hover(None))
            size = self.board().size
            if self.at_open is None:  # 여는 순간의 자리를 지킨다 (캐릭터가 움직여도 안 흔들린다)
                self.anchor = field
                self.at_open = open_box(box, *size, field.box, who)
                self.open_pane.solid_at = _lowest(self.board())
            elif field != self.anchor:
                self.anchor = field
                self.at_open = open_box(box, *size, field.box, who)
            look = self.worn, self.out, self.hover, self.pulled, len(self.goods)
            if look != self.look:
                self.look = look
                self.open_photo = ImageTk.PhotoImage(on_key(self.inside()), master=self.open_pane.top)
            self.open_pane.draw(self.open_photo)
            self.open_pane.put(self.at_open[0], self.at_open[1], *size)
            self.shut_pane.hide()
        else:
            self.pull(False)
            self.hover = None
            y = round((1 - st.p) * shut.height)  # 창은 바닥선에서 끊기니 뒤에서 솟는 것처럼 보인다
            self.shut_pane.draw(self.shut_photo, 0, y)
            self.shut_pane.put(box[0], box[1], *shut.size)
            if self.open_pane is not None:
                self.open_pane.hide()

    def press_shut(self, _x, _y) -> None:
        now = self.owner.now
        self.state.press(now)
        if self.state.open:
            self.owner._redraw_closet()
            self.owner._say("옷장 열림", place="오른쪽 끝")

    def at(self, x: float, y: float) -> tuple | None:
        """화면 (x, y) 에 있는 것: (옷, 몇째) · (물건, 몇째) · (서랍, 0) · (닫기, 0)."""
        if self.at_open is None:
            return None
        x, y = x - self.at_open[0], y - self.at_open[1]
        if x >= self.board().width - CLOSE_R * 2 - 3 and y <= CLOSE_R * 2 + 3:
            return "닫기", 0
        for kind, slots in (("물건", [s for _o, _im, s in self.goods]), ("옷", self.slots)):
            i = pick_slot(slots, x, y)
            if i is not None:
                return kind, i
        return ("서랍", 0) if self._in_drawer(x, y) else ("닫기", 0)

    def on_hover(self, e) -> None:
        got = None if e is None else self.at(e.x_root, e.y_root)
        if e is not None and self.state.open:
            self.state.used = self.owner.now    # 들여다보는 동안은 안 들어간다
        if got != self.hover and self.state.open:
            self.hover = got
            self.owner._redraw_closet()

    def press_open(self, x: float, y: float) -> None:
        self.state.used = self.owner.now
        kind, i = self.at(x, y) or ("닫기", 0)
        if kind in ("옷", "물건"):
            self.owner._grab_slot((kind, i), x, y)
            return
        if kind == "서랍":
            self.pull(not self.pulled)
        else:                       # 문이나 × 를 누르면 닫힌다
            self.state.press(self.owner.now)
        self.owner._redraw_closet()

    def close(self) -> None:
        for pane in (self.shut_pane, self.open_pane):
            if pane is not None:
                pane.close()
        self.shut_pane = self.open_pane = self.at_open = None
        self.state = ClosetState()
        self.pulled, self.goods = False, []
        self.out, self.hover, self.look = "", None, None


class Things:
    """물건 창과 옷장을 돌린다.

    `canvas` 는 바 캔버스(창들의 부모), `field()` 는 지금 마당(`Field`, 바가 안 보이면 None),
    `on_act(Act)` 는 있었던 일을 받는 문이다. `on_act` 안에서 이 객체의 어떤 함수든 불러도 된다."""

    def __init__(self, canvas: tk.Misc, field: Callable[[], Field | None], on_act: Callable[[Act], None]):
        self.canvas, self._field, self.on_act = canvas, field, on_act
        self.things: list[Thing] = []
        self.closet = Closet(self)
        self.has_closet = False
        self.now = 0.0
        self.last: float | None = None
        self.field: Field | None = None
        self.who = None
        self.hand: dict | None = None   # 누르고 있는 것
        self.ticks = 0
        self.pressed = mouse_down       # 시험이 갈아 끼운다
        self.clock: Callable[[], float] | None = None  # 손 빠르기를 잴 시계 (없으면 마지막 틱 때)

    # ------------------------------------------------ 엔진이 부르는 것
    def spawn(self, name: str, picture, key: float, x: float) -> bool:
        """바닥 x 에 물건을 옅게 나타낸다. 이미 셋이면 가장 오래된 것(든 것은 빼고)이 사라진다."""
        im = load(picture, key)
        field = self._see()
        if im is None or field is None:
            return False
        self.remove(name, fade=False)
        self._make_room()
        lo, hi = self._yard(im.width)
        t = Thing(self, name, im, clear_x(x, im.width, lo, hi, self._stood()), field.floor)
        t.fresh = True
        t.pane.fade(0.0)
        self.things.append(t)
        t.show()
        return True

    def _make_room(self) -> None:
        """하나 더 나올 자리: 많으면 가장 오래된 것부터 치운다."""
        live = [t for t in self.things if not t.source and t.fade_to > 0]
        spare = [t for t in live if t.mode not in ("듦", "쥠")]
        for t in spare[: max(0, len(live) - THINGS_MAX + 1)]:
            self.remove(t.name)

    def remove(self, name: str, fade: bool = True) -> None:
        t = self._get(name)
        if t is None:
            return
        self._let_go(t)
        t.fresh = False
        if fade and not t.hidden:
            t.fade_to = 0.0
        else:
            self._drop(t)

    def swap(self, name: str, picture, key: float | None = None, new_name: str | None = None) -> bool:
        """그 자리에서 다른 그림(다른 물건)으로 바꾼다."""
        t = self._get(name)
        im = load(picture, key if key is not None else t.im.height) if t else None
        if im is None:
            return False
        t.dress(im)
        t.name = new_name or t.name
        t.show()
        return True

    def put_back(self, name: str) -> None:
        """물건을 놓아준다: 있던 자리에서 떨어져 선다. 옷장에서 꺼낸 옷이면 옷장으로 돌아간다."""
        t = self._get(name)
        if t is None:
            return
        self._let_go(t)
        t.hidden = False
        if t.source:
            self._go_home(t)
        else:
            self._fall(t)

    def pin(self, name: str, x: float, y: float, under: tk.Toplevel | None = None) -> None:
        """엔진이 물건을 붙들어 발 가운데를 (x, y) 에 둔다(손에 쥠 · 따라다님). `under` 를 주면 그 창 뒤에 선다.
        놓을 때는 `put_back`."""
        t = self._get(name)
        if t is None:
            return
        first = t.mode != "쥠"
        self._let_go(t)
        t.mode = "쥠"
        t.body.stand(x, y)
        t.show()
        if first:
            t.pane.top.lower(under) if under is not None else t.pane.top.lift()

    def hide(self, name: str, on: bool = True) -> None:
        """그림만 잠깐 감춘다 (그 물건이 장면 그림 안에 들어 있을 때)."""
        t = self._get(name)
        if t is not None:
            t.hidden = on
            t.show()

    def float_at(self, name: str, x: float, y: float) -> None:
        """안 떨어지는 물건으로 삼아 (x, y) 에 띄운다. 손에 들려 있으면 놓은 뒤부터 뜬다.
        놓으면 「놓임」이 자리 「공중」으로 온다."""
        t = self._get(name)
        if t is None:
            return
        t.aloft = True
        if t.mode != "듦":
            t.mode, t.fresh = "뜸", False
            t.body.stand(x, y)
            t.show()

    def front(self, name: str) -> None:
        """그 물건을 캐릭터 앞에 그린다."""
        t = self._get(name)
        if t is not None:
            t.pane.top.lift()

    def nudge(self, name: str, px: int) -> None:
        """그림만 옆으로 px 비킨다 (속에 누가 있어 들썩이는 것). 0 이면 제자리."""
        t = self._get(name)
        if t is not None and t.shift != px:
            t.shift = px
            t.show()

    def flash(self, name: str) -> None:
        """옅어졌다 다시 짙어진다 (다른 것으로 바뀐 순간)."""
        t = self._get(name)
        if t is not None:
            t.pane.fade(0.15)

    def closet_art(self, shut=None, opened=None, key: float = CLOSET_KEY,
                   open_key: float = CLOSET_OPEN_KEY, drawer: dict | None = None,
                   stock: Callable[[], list] = list) -> None:
        """닫힌 옷장·열린 옷장 그림을 받는다. 안 주면 수수한 네모 장. 부르면 오른쪽 끝이 옷장 몫이 된다.
        `drawer` 는 서랍 자료, `stock()` 은 서랍을 열 때마다 들어 있을 물건들([Outfit])을 준다."""
        self.closet.close()
        self.closet = Closet(self)
        self.closet.art = (shut, opened, key, open_key)
        self.closet.drawer, self.closet.stock = drawer, stock
        self.has_closet = True

    def wardrobe(self, show: bool, outfits=(), worn: str = "") -> None:
        """옷장을 올리거나 내린다. 나와 있을 때 다시 부르면 걸린 옷과 입은 옷만 바뀐다."""
        if not show:
            self.closet.state.hide()
            return
        if not self.has_closet:
            self.closet_art()
        self.closet.fill(outfits, worn)
        self.closet.state.show()

    def close_all(self) -> None:
        """물건과 옷장을 바로 다 거둔다 (전체 화면 · 자리비움 · 본체 다시 짓기)."""
        self.hand = None
        for t in list(self.things):
            self._drop(t)
        self.closet.close()

    def names(self) -> list[str]:
        """마당에 있는 물건 이름 (사라지는 중인 것과 옷장 것은 뺀다)."""
        return [t.name for t in self.things if not t.source and t.fade_to > 0]

    def box_of(self, name: str):
        t = self._get(name)
        return t.body.box if t else None

    def held(self) -> str:
        """지금 손에 끌려 다니는 물건 이름."""
        return self.hand["t"].name if self.hand and self.hand["drag"] else ""

    def under(self, box) -> str:
        """그 네모(캐릭터를 놓은 자리)와 겹치는 물건 이름. 여럿이면 가까운 것 (「올라탐」 판정)."""
        cx = (box[0] + box[2]) / 2
        near = [t for t in self.things if not t.source and t.mode in ("섬", "얹힘") and t.fade_to > 0
                and touch(t.body.box, box)]
        return min(near, key=lambda t: abs(t.body.x - cx)).name if near else ""

    def closet_up(self) -> bool:
        return self.closet.state.on

    def tick(self, now: float, who=None) -> None:
        """엔진 틱마다. `who` 는 캐릭터 네모(화면), 물건을 못 받을 때는 None."""
        dt = 0.0 if self.last is None else max(0.0, now - self.last)
        self.now = self.last = now
        self.who = who
        self.ticks += 1
        old = self.field
        try:
            field = self._see()
            if field is None:
                return
            if old is not None and old.left != field.left:  # 바를 끌면 마당에 선 것이 같이 간다
                for t in self.things:
                    if t.mode in ("섬", "낢", "뜸"):
                        t.body.x += field.left - old.left
                        t.body.land += field.left - old.left
            self._hold_tick(now)
            for t in list(self.things):
                if t in self.things:
                    self._tick_thing(t, now, dt)
            if self.closet.state.on or self.closet.state.p > 0:
                self.closet.tick(now, dt, field, who)
            if self.ticks % COVER_CHECK == 0:
                bar = frame_of(self.canvas.winfo_toplevel())
                for pane in [t.pane for t in self.things if t.mode != "쥠"] + [
                        p for p in (self.closet.shut_pane, self.closet.open_pane) if p]:
                    pane.keep_above(bar)
        except tk.TclError:  # 본체를 다시 짓는 중이라 창이 이미 없다
            self.hand = None

    # ------------------------------------------------ 안쪽
    def _see(self) -> Field | None:
        self.field = self._field()
        return self.field

    def _get(self, name: str) -> Thing | None:
        return next((t for t in reversed(self.things) if t.name == name and t.fade_to > 0), None)

    def _say(self, kind: str, t: Thing | None = None, **more) -> None:
        if t is not None:
            more = {"item": t.name, "x": t.body.x, "y": t.body.y, "source": t.source, **more}
        self.on_act(Act(kind, when=self.now, **more))

    def _yard(self, w: float) -> tuple[float, float]:
        return yard(self.field, w, self.closet.room(self.field) if self.has_closet else 0)

    def _stood(self, but: Thing | None = None):
        return [(t.body.x, t.body.w) for t in self.things if t is not but and t.mode == "섬" and t.fade_to > 0]

    def _drop(self, t: Thing) -> None:
        if t in self.things:
            self.things.remove(t)
        self._let_go(t)
        if t.source:
            self.closet.out = ""
        t.pane.close()

    def _let_go(self, t: Thing) -> None:
        if self.hand and self.hand["t"] is t:
            self.hand = None

    def _fall(self, t: Thing, vx: float = 0.0, vy: float = 0.0, aside: bool = False) -> float:
        """`aside` 면 캐릭터가 선 자리도 비킨다."""
        lo, hi = self._yard(t.body.w)
        who = [((self.who[0] + self.who[2]) / 2, self.who[2] - self.who[0] + 6)] if aside and self.who else []
        t.mode, t.perch, t.clear, t.thrown = "낢", None, False, False
        return launch(t.body, self.field, lambda x: clear_x(x, t.body.w, lo, hi, self._stood(t) + who), vx, vy)

    def _tick_thing(self, t: Thing, now: float, dt: float) -> None:
        if t.pane.alpha != t.fade_to:
            step = dt / FADE_SEC
            t.pane.fade(min(1.0, t.pane.alpha + step) if t.fade_to > t.pane.alpha else t.pane.alpha - step)
            if t.pane.alpha <= 0 and t.fade_to <= 0:
                self._drop(t)
                return
        elif t.fresh:
            t.fresh = False
            if t.mode == "섬":
                self._say("놓임", t, place="바닥")
                if t not in self.things:
                    return
        if t.mode == "섬":
            lo, hi = self._yard(t.body.w)
            t.body.y = self.field.floor
            if not lo <= t.body.x <= hi:  # 마당이 좁아졌다 (옷장 몫이 생김 등): 겹치지 않게 안으로
                t.body.x = clear_x(t.body.x, t.body.w, lo, hi, self._stood(t))
        elif t.mode == "낢":
            self._fly(t, dt)
        elif t.mode == "얹힘" and self.ticks % PERCH_CHECK == 0:
            hwnd, rect = t.perch
            if wins.rect_of(hwnd) != rect:  # 창이 움직였거나 닫혔다
                self._fall(t)
        elif t.mode == "돌아감":
            t0, (ax, ay), (bx, by) = t.home
            p = clamp((now - t0) / HOME_SEC, 0.0, 1.0)
            e = 1 - (1 - p) ** 2
            t.body.x, t.body.y = ax + (bx - ax) * e, ay + (by - ay) * e
            if p >= 1:
                self._drop(t)
                self.closet.look = None
                return
        if t in self.things:
            t.show()

    def _fly(self, t: Thing, dt: float) -> None:
        stood = step_body(t.body, dt, self.field.floor)
        if t.thrown and self.who is not None:  # 던진 것이 캐릭터에 닿으면 받은 것
            if not touch(t.body.box, self.who):
                t.clear = True
            elif t.clear:
                if stood:
                    t.mode = "섬"
                else:
                    self._fall(t)
                self._say("줌", t, place="바닥" if stood else "공중", thrown=True)
                return
        if stood:
            t.mode = "섬"
            self._say("놓임", t, place="바닥", thrown=t.thrown)

    def _perch(self, t: Thing, hwnd, rect) -> None:
        x = clamp(t.body.x, rect[0] + wins.SIDE_IN, rect[2] - wins.SIDE_IN)
        t.body.stand(x, max(rect[1] + 1, self.field.box[1] + t.body.h))
        t.mode, t.perch = "얹힘", (hwnd, tuple(rect))
        self._say("높이 있음", t, place="높은 곳")

    def _go_home(self, t: Thing) -> None:
        """꺼낸 옷이 옷장 제자리로 돌아간다. 옷장이 닫혔으면 그 자리에서 사라진다."""
        end = self.closet.slot_xy(t.name)
        if end is None:
            self.closet.out = ""
            t.source = "옷장"
            t.fade_to = 0.0
            t.mode = "쥠"
        else:
            t.mode, t.home = "돌아감", (self.now, (t.body.x, t.body.y), end)

    def _redraw_closet(self) -> None:
        if self.field is not None:
            try:
                self.closet.show(self.field, self.who)
            except tk.TclError:
                pass

    # ------------------------------------------------ 손
    def _time(self) -> float:
        return self.clock() if self.clock else self.now

    def _down(self, t: Thing, x: float, y: float) -> None:
        if t.mode in ("쥠", "돌아감") or t.fade_to <= 0:
            return
        self.hand = {"t": t, "from": (x, y), "off": (t.body.x - x, t.body.y - y), "drag": False,
                     "trail": [], "shake": ShakeMeter(), "shook": False, "head": None, "told": False,
                     "lost": 0, "slot": None}

    def _grab_slot(self, slot: tuple, x: float, y: float) -> None:
        """열린 옷장에서 (옷, 몇째) 나 (물건, 몇째) 를 눌렀다. 끌면 꺼낸다."""
        cloth = slot[0] == "옷"
        self.hand = {"t": None, "from": (x, y), "off": (0, 0), "drag": False, "trail": [],
                     "shake": ShakeMeter(), "shook": cloth, "head": None, "told": cloth, "lost": 0, "slot": slot}

    def _move(self, x: float, y: float) -> None:
        h = self.hand
        if h is None:
            return
        first = not h["drag"]
        if first:
            if math.hypot(x - h["from"][0], y - h["from"][1]) <= SLOP:
                return
            if h["t"] is None and not self._take_out(h):
                return
            h["drag"] = True
            t = h["t"]
            t.mode, t.perch, t.fresh = "듦", None, False
            t.fade_to = 1.0
            t.pane.fade(1.0)
            t.pane.top.lift()
        t, now = h["t"], self._time()
        t.body.stand(x + h["off"][0], y + h["off"][1])
        h["trail"] = [p for p in h["trail"] if now - p[0] <= 0.3] + [(now, x, y)]
        t.show()
        if first:
            self._say("잡음", t, place="공중")
            if self.hand is not h:
                return
        if h["shake"].feed(x, y, now) >= 1 and not h["shook"]:
            h["shook"] = True
            self._say("흔듦", t, place="공중")

    def _take_out(self, h: dict) -> bool:
        """옷장에서 옷이나 서랍 속 물건을 꺼내 든다. 입고 있는 옷 자리면 꺼낼 것이 없다."""
        c = self.closet
        kind, i = h["slot"]
        if c.at_open is None or kind == "물건" and i >= len(c.goods):
            return False
        if kind == "물건":          # 꺼내면 여느 물건과 같다
            o, small, s = c.goods[i]
            im = load(o.picture, o.key) or small
            self.remove(o.name, fade=False)
            self._make_room()
            bx, by = c.at_open[0] + (s[0] + s[2]) / 2, c.at_open[1] + s[3]
            t = Thing(self, o.name, im, bx, by)
            self.things.append(t)
            h["t"], h["off"] = t, (0, im.height / 2)
            del c.goods[i]
            self._redraw_closet()
            return True
        o, s = c.outfits[i], c.slots[i]
        if o.name == c.worn:
            return False
        bx, by = c.at_open[0] + (s[0] + s[2]) / 2, c.at_open[1] + s[3]
        t = Thing(self, o.name, c.cloth[i], bx, by, source="옷장", grip=False)
        self.things.append(t)
        h["t"], h["off"] = t, (bx - h["from"][0], by - h["from"][1])
        c.out = o.name
        self._redraw_closet()
        return True

    def _up(self, x: float, y: float) -> None:
        h, self.hand = self.hand, None
        if h is None:
            return
        t = h["t"]
        if not h["drag"]:
            if h["slot"] is not None and h["slot"][0] == "물건":    # 서랍 속 물건을 눌렀다: 밖으로 튀어나온다
                if self._take_out(h):
                    t = h["t"]
                    t.pane.top.lift()
                    self._say("잡음", t, place="공중")
                    if t in self.things:
                        self._fall(t, 0.0, DRAWER_POP, aside=True)
            elif h["slot"] is not None:  # 옷장 안에서 옷을 눌렀다
                name = self.closet.outfits[h["slot"][1]].name
                self._say("벗음" if name == self.closet.worn else "줌", item=name, place="오른쪽 끝",
                          x=x, y=y, source="옷장")
            elif t in self.things:
                self._say("줌", t, place="높은 곳" if t.mode == "얹힘" else "공중" if t.mode == "낢" else "바닥")
            return
        if t not in self.things:
            return
        if t.aloft:
            t.mode = "뜸"
            low = next((o for o in self.things if o is not t and o.mode == "섬" and not o.source and o.fade_to > 0
                        and abs(o.body.x - t.body.x) <= (o.body.w + t.body.w) / 2
                        and t.body.y <= o.body.y), None)
            if low is not None:
                self._say("물건끼리", t, place="공중", other=low.name)
            elif self.who is not None and (touch(t.body.box, self.who, NEAR) or over_head(t.body.box, self.who)):
                self._say("줌", t, place="공중")
            else:
                self._say("놓임", t, place="공중")
            return
        vx, vy = hand_speed(h["trail"], self._time())
        fast = math.hypot(vx, vy) >= THROW_SPEED
        near = self.who is not None and touch(t.body.box, self.who, NEAR)
        if t.source:
            self._go_home(t)  # 캐릭터가 입으면 엔진이 `remove` 로 없앤다
            if near:
                self._say("줌", t, place="공중")
            return
        if fast:
            sec = self._fall(t, vx, vy)
            t.thrown = True
            self._say("던져짐", t, place="공중", vx=vx, vy=vy, land_x=t.body.land, land_in=sec)
            return
        self._fall(t)
        if near:
            self._say("줌", t, place="공중")
            return
        other = next((o for o in self.things if o is not t and o.mode in ("섬", "얹힘") and not o.source
                      and o.fade_to > 0 and touch(o.body.box, t.body.box, -3)), None)
        if other is not None:
            self._say("물건끼리", t, place="공중", other=other.name)
            return
        found = wins.title_bar_at(t.body.x, t.body.y)
        if found:
            self._perch(t, *found)

    def _hold_tick(self, now: float) -> None:
        h = self.hand
        if h is None:
            return
        h["lost"] = 0 if self.pressed() else h["lost"] + 1
        if h["lost"] > 5:  # 뗀 것을 못 받았다 (화면 잠금 등): 그 자리에 놓는다
            t = h["t"]
            self.hand = None
            if t is not None and h["drag"]:
                self.put_back(t.name)
            return
        t = h["t"]
        if t is None or not h["drag"]:
            return
        h["shake"].level(now)
        if self.who is None or not over_head(t.body.box, self.who):
            h["head"], h["told"] = None, bool(t.source)
        elif h["head"] is None:
            h["head"] = now
        elif now - h["head"] >= HEAD_SEC and not h["told"]:
            h["told"] = True
            self._say("머리 위에 듦", t, place="공중")


# ================================================================ 혼자 띄워 보기 (가짜 바 · 가짜 캐릭터)

def _sample(shape: str) -> Image.Image:
    """시험용 그림 (직접 그린 동그라미·네모·잎·옷)."""
    im = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ink, pen = "#4a3b35", 7
    if shape == "공":
        d.ellipse((6, 6, 89, 89), fill="#ef6f6c", outline=ink, width=pen)
        d.arc((22, 20, 60, 58), 180, 270, fill="#ffffff", width=8)
    elif shape == "상자":
        d.rounded_rectangle((8, 18, 87, 89), 8, fill="#e8b45a", outline=ink, width=pen)
        d.line((48, 18, 48, 89), fill=ink, width=pen)
    elif shape == "잎":
        d.ellipse((26, 6, 80, 66), fill="#69b86b", outline=ink, width=pen)
        d.line((52, 34, 36, 90), fill=ink, width=pen + 2)
    else:
        color = {"파랑 옷": "#6aa5e8", "노랑 옷": "#f3cf62", "분홍 옷": "#f29ab2"}.get(shape, "#b79ae0")
        d.polygon([(30, 8), (66, 8), (92, 34), (76, 50), (72, 44), (72, 90), (24, 90), (24, 44), (20, 50), (4, 34)],
                  fill=color, outline=ink, width=pen)
    return im.crop(im.getbbox())


class Toy:
    """가짜 엔진: 바와 캐릭터 네모만 있고, 준 물건은 없애고, 옷은 색으로 입는다."""

    def __init__(self, root: tk.Tk, bar=(460, 48), at=(200, 600), box=None):
        self.root, self.said, self.worn = root, [], ""
        self.size = bar
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.geometry(f"{bar[0]}x{bar[1]}+{at[0]}+{at[1]}")
        self.canvas = tk.Canvas(root, width=bar[0], height=bar[1], bg=P.bg, highlightthickness=0)
        self.canvas.pack()
        self.box = box or wins.screen_box(root)
        self.body = self.canvas.create_oval(0, 0, 1, 1, fill="#fff6e8", outline="#4a3b35", width=2)
        self.things = Things(self.canvas, self.field, self.act)
        self.clothes = [Outfit(n, _sample(n)) for n in ("파랑 옷", "노랑 옷", "분홍 옷", "보라 옷")]

    def field(self) -> Field:
        x, y = self.root.winfo_rootx(), self.root.winfo_rooty()
        return field_of((x, y, x + self.size[0], y + self.size[1]), self.box)

    def who(self):
        x, y = self.root.winfo_rootx() + self.size[0] - 90, self.root.winfo_rooty() + self.size[1] - 2
        return x - 20, y - 42, x + 20, y

    def act(self, a: Act) -> None:
        self.said.append(a)
        if a.kind == "줌" and a.source:
            self.worn = a.item
        elif a.kind == "벗음":
            self.worn = ""
        if a.source and a.kind in ("줌", "벗음"):
            self.things.remove(a.item, fade=False)
            self.things.wardrobe(True, self.clothes, self.worn)
            color = {"파랑 옷": "#6aa5e8", "노랑 옷": "#f3cf62", "분홍 옷": "#f29ab2", "보라 옷": "#b79ae0"}
            self.canvas.itemconfigure(self.body, fill=color.get(self.worn, "#fff6e8"))
        elif a.kind == "줌":
            self.things.remove(a.item)

    def tick(self, now: float) -> None:
        l, t, r, b = self.who()
        ox, oy = self.root.winfo_rootx(), self.root.winfo_rooty()
        self.canvas.coords(self.body, l - ox, t - oy, r - ox, b - oy)
        self.things.tick(now, self.who())


def main() -> None:
    import time

    from .base import set_palette

    set_palette(next((a for a in sys.argv[1:] if a in ("light", "dark")), "auto"))
    root = tk.Tk()
    toy = Toy(root)
    root.update()
    toy.things.clock = time.monotonic
    for i, n in enumerate(("공", "상자", "잎")):
        toy.things.spawn(n, _sample(n), 26, 260 + i * 60)
    toy.things.wardrobe(True, toy.clothes)
    toy.canvas.bind("<Button-1>", lambda _e: toy.things.wardrobe(True, toy.clothes, toy.worn))
    root.bind("<Button-3>", lambda _e: root.destroy())

    def loop():
        toy.tick(time.monotonic())
        root.after(40, loop)

    loop()
    root.mainloop()


if __name__ == "__main__":
    main()
