"""
스킨 작은 그림 — 메인 화면 > 위젯 모양 의 고르기 카드에 들어가는 손그림
=======================================================================
진짜 스킨을 지어 줄이는 대신(창을 하나 더 띄워야 하고 느리다) 생김새만 몇 획으로 그린다.
색은 지금 한 벌 `P` 를 그대로 쓰므로 밝기·클로디 색을 바꾸면 카드도 같이 바뀐다.
새 스킨은 여기 `_DRAW` 에 한 줄 더하면 되고, 없으면 네모 하나로 그린다.
"""

from __future__ import annotations

import os
import tkinter as tk
from functools import lru_cache

import cooldown_pack

from .base import P

# 카드 밑에 쓰는 짧은 이름 (스킨 이름은 우클릭 메뉴·기록에 그대로 쓰므로 따로 둔다)
SHORT = {"card": "카드", "arc": "아크", "table": "표", "slim": "넓은 바", "mini": "좁은 바"}


def short_name(cls) -> str:
    return SHORT.get(cls.key, cls.name)


def _claudi(c: tk.Canvas, x: float, y: float, s: float = 2) -> None:
    """클로디 한 마리 (도트 몇 칸). (x, y) 는 왼쪽 위."""
    for col, row in ((1, 0), (2, 0), (3, 0), (0, 1), (1, 1), (2, 1), (3, 1), (4, 1),
                     (1, 2), (2, 2), (3, 2), (1, 3), (3, 3)):
        c.create_rectangle(x + col * s, y + row * s, x + (col + 1) * s, y + (row + 1) * s,
                           fill=P.mascot, width=0)


@lru_cache(maxsize=16)
def _face(path: str, _mtime: float, h: int):
    """캐릭터 그림 첫 장을 높이 h 로 (PIL)."""
    from PIL import Image

    with Image.open(path) as im:
        im = im.convert("RGBA")
    im = im.crop(im.getbbox())
    return im.resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)


def _who(c: tk.Canvas, x: float, y: float, s: float = 2) -> None:
    """위젯에 서는 마스코트: 고른 캐릭터나 기본 캐릭터, 클로디를 골랐으면 클로디. 자리는 클로디와 같다(발끝을 맞춘다)."""
    got = cooldown_pack.standing()
    if got is None:
        _claudi(c, x, y, s)
        return
    try:
        from PIL import ImageTk

        path = cooldown_pack.rest_clip(*got).files[0]
        img = ImageTk.PhotoImage(_face(path, os.path.getmtime(path), round(s * 5.5)), master=c)
    except Exception:  # noqa: BLE001  깨진 그림이면 그 자리만 비운다
        return
    c.face = img  # 캔버스가 있는 동안 쥔다
    c.create_image(x + 2.5 * s, y + 4 * s + 1, image=img, anchor="s")


def _bar(c: tk.Canvas, x: float, y: float, w: float, h: float, frac: float, color: str) -> None:
    c.create_rectangle(x, y, x + w, y + h, fill=P.gauge, width=0)
    c.create_rectangle(x, y, x + w * frac, y + h, fill=color, width=0)


def _box(c: tk.Canvas, w: int, h: int, bw: int, bh: int) -> tuple[float, float]:
    x, y = (w - bw) / 2, (h - bh) / 2
    c.create_rectangle(x, y, x + bw, y + bh, fill=P.bg, outline=P.line)
    return x, y


def _card(c, w, h, one):
    x, y = _box(c, w, h, 44, 24 if one else 36)
    _who(c, x + 32, y + 4)
    c.create_rectangle(x + 5, y + 6, x + 18, y + 8, fill=P.label, width=0)
    if one:
        _bar(c, x + 5, y + 15, 34, 4, 0.6, P.amber)
        return
    _bar(c, x + 5, y + 15, 34, 4, 0.2, P.green)
    c.create_rectangle(x + 5, y + 22, x + 16, y + 24, fill=P.label, width=0)
    _bar(c, x + 5, y + 27, 34, 4, 0.6, P.amber)


def _arc(c, w, h, one):
    x, y = _box(c, w, h, 40 if one else 50, 36)
    gauges = ((0.6, P.amber),) if one else ((0.2, P.green), (0.6, P.amber))
    for i, (frac, color) in enumerate(gauges):
        cx = x + 13 + i * 22
        c.create_arc(cx - 9, y + 9, cx + 9, y + 27, start=-30, extent=240, style="arc",
                     outline=P.gauge, width=3)
        c.create_arc(cx - 9, y + 9, cx + 9, y + 27, start=210, extent=-240 * frac, style="arc",
                     outline=color, width=3)
    _who(c, x + (26 if one else 21), y + (15 if one else 28), 1.5)


def _table(c, w, h, one):
    x, y = _box(c, w, h, 54, 27 if one else 36)
    _who(c, x + 42, y + 4)
    rows = ((0.6, P.amber), (0.1, P.green))
    for i, (frac, color) in enumerate(rows if one else ((0.2, P.green), *rows)):
        ry = y + 6 + i * 9
        c.create_rectangle(x + 5, ry + 1, x + 16, ry + 3, fill=P.label, width=0)
        _bar(c, x + 19, ry, 20, 4, frac, color)
    c.create_line(x + 4, y + 14, x + 40, y + 14, fill=P.line)
    if not one:
        c.create_line(x + 4, y + 23, x + 40, y + 23, fill=P.line)


def _taskbar(c, w, h, bw):
    c.create_rectangle(0, h - 16, w, h, fill=P.gauge, width=0)
    x, y = (w - bw) / 2, h - 14
    c.create_rectangle(x, y, x + bw, y + 12, fill=P.bg, outline=P.line)
    return x, y


def _slim(c, w, h, one):
    x, y = _taskbar(c, w, h, 46 if one else 62)
    _who(c, x + 4, y + 2)
    if one:
        _bar(c, x + 17, y + 4, 24, 4, 0.6, P.amber)
        return
    _bar(c, x + 17, y + 4, 18, 4, 0.2, P.green)
    _bar(c, x + 39, y + 4, 18, 4, 0.6, P.amber)


def _mini(c, w, h, one):
    x, y = _taskbar(c, w, h, 34)
    _who(c, x + 3, y + 2)
    if one:
        _bar(c, x + 15, y + 4, 15, 4, 0.6, P.amber)
        return
    _bar(c, x + 15, y + 2, 15, 3, 0.2, P.green)
    _bar(c, x + 15, y + 7, 15, 3, 0.6, P.amber)


_DRAW = {"card": _card, "arc": _arc, "table": _table, "slim": _slim, "mini": _mini}


def draw(c: tk.Canvas, key: str, w: int, h: int, one: bool = False) -> None:
    """캔버스 `c`(폭 w, 높이 h, 바탕은 부르는 쪽이 칠함)에 스킨 `key` 의 작은 그림.
    `one` 이면 한도가 주간 하나인 모양(5시간 한도 없음)."""
    fn = _DRAW.get(key)
    if fn is None:
        x, y = _box(c, w, h, 44, 32)
        _who(c, x + 4, y + 4)
        return
    fn(c, w, h, one)
