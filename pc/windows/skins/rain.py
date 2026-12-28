"""
바 옆 빈 자리에 내리는 비: 팩의 빗줄기 · 튀는 물방울 · 웅덩이 그림(`놀이.json` 의 「비」)을 창 하나에 그린다.

- 비가 올 때마다 빗줄기와 웅덩이를 하나씩 고른다(지난번과 다르게). 목록에서 줄을 빼면 그 모양은 안 나온다.
- ★ 비는 바의 높이를 안 넘는다: 빗줄기 그림은 아랫부분만 보인다. 구름만 그 위로 조금 올라간다.
- 창은 빈 자리에 붙어 있고 캐릭터 뒤에 선다. 캐릭터가 움직이면 구름 아래로 퍼지는 자리(가리개 모양)만 따라가서
  빗줄기가 끌려 보이지 않는다. 웅덩이는 비가 내리는 가운데에 생겨 조금씩 커진다.
  비가 그치면 마지막 줄기가 떨어져 내린 다음 웅덩이가 옅어진다.
- ★ 누름은 통과한다: 빗줄기가 캐릭터나 뒤 창을 누르는 것을 막지 않는다.
- 비가 오지 않으면 창도 그림도 없다.
"""

from __future__ import annotations

import math
import random
import tkinter as tk

import cooldown_pack as pack

from . import carry
from . import things as th

TOP, LOW = 22, 44           # 구름 바로 아래와 바닥에서 비가 내리는 폭의 절반
LEAN = 40                   # 구름이 캐릭터 옆으로 비켜 있는 한도
TAIL = 0.35                 # 그친 뒤 마지막 줄기가 다 떨어지는 초
ALPHA = 80                  # 가는 빗줄기가 끊기지 않게 낮게 자른다
FRAMES = 12                 # 한 그림에서 쓰는 장면 수의 한도
POOL_LATE, POOL_GROW, POOL_DRY = 1.5, 6.0, 4.0     # 웅덩이: 늦게 생김 · 커짐 · 마름 (초)
POOL_SIZES = (0.35, 0.5, 0.65, 0.8, 0.9)
POOL_FLAT = 0.2             # 웅덩이의 높이는 폭의 이만큼까지: 두꺼운 그림도 바닥에 납작하게 깔린다


def _through(top: tk.Toplevel) -> None:
    """누름이 뒤 창으로 지나가게 한다 (WS_EX_TRANSPARENT)."""
    u = th._user32()
    if u is not None:
        hwnd = th.frame_of(top)
        u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x20)


class Rain:
    def __init__(self, master: tk.Misc, rng: random.Random):
        self.master, self.rng = master, rng
        self.top = self.canvas = None
        self.geo = None
        self.kind = self.pool = None        # 지금 내리는 빗줄기 · 웅덩이 (팩의 줄)
        self.last: dict = {}                # 지난번에 고른 것
        self.pics: dict = {}
        self.ids: dict = {}
        self.pool_x: float | None = None
        self.t = 0.0
        self.at = (0.0, 0.0, 0.0)           # 마지막으로 비가 내린 자리 (x, 구름 아래, 구름 가운데)
        self.dry: float | None = None       # 그친 지
        self.room = True                    # 이번 틱에 그림을 한 장 더 옮겨도 되나

    # ------------------------------------------------ 고르기
    def _pick(self, what: str, rows):
        """지난번과 다른 것 하나. 하나뿐이면 그것."""
        if not rows:
            return None
        rest = [r for r in rows if r is not self.last.get(what)] or list(rows)
        self.last[what] = got = self.rng.choice(rest)
        return got

    def _frames(self, key, path: str, high: float, flat: float = 0):
        """[(그림, ms), …]. 아직 옮기는 중이면 None, 깨진 그림이면 빈 것.
        ★ 성긴 그림은 화면에 올릴 그림으로 옮기는 데 한 장에 8ms 쯤 든다: 한 틱에 한 장씩만 한다.
        `flat` 이면 둘레의 빈 데를 잘라 바닥에 붙이고 높이를 폭의 `flat` 배까지로 누른다."""
        from PIL import Image, ImageTk
        if key not in self.pics:
            try:
                left = pack.read_frames(path)[:FRAMES]
                if flat:
                    left = self._flat(left, high, flat)
            except Exception:  # noqa: BLE001  그림 하나가 깨져도 나머지는 그대로 돈다
                left = []
            self.pics[key] = left, []
            return None if left else []
        left, out = self.pics[key]
        if left and self.room:
            self.room = False
            im, ms = left.pop(0)
            size = im.size if flat else (max(1, round(im.width * high / im.height)), max(1, round(high)))
            if im.size != size:
                im = im.resize(size, Image.LANCZOS)
            im.putalpha(im.getchannel("A").point(lambda v: 255 if v >= ALPHA else 0))
            out.append((ImageTk.PhotoImage(im, master=self.master), max(20, ms)))
        return None if left else out

    @staticmethod
    def _flat(frames, high: float, flat: float) -> list:
        """장면마다 같은 네모로 둘레를 자르고 납작하게 줄인다."""
        from PIL import Image
        boxes = [im.getchannel("A").point(lambda v: 255 if v >= ALPHA else 0).getbbox() for im, _ in frames]
        boxes = [b for b in boxes if b] or [(0, 0, *frames[0][0].size)]
        box = *(min(b[i] for b in boxes) for i in (0, 1)), *(max(b[i] for b in boxes) for i in (2, 3))
        k = high / frames[0][0].height
        wide, tall = (box[2] - box[0]) * k, (box[3] - box[1]) * k
        size = max(1, round(wide)), max(1, round(min(tall, wide * flat)))
        return [(im.crop(box).resize(size, Image.LANCZOS), ms) for im, ms in frames]

    # ------------------------------------------------ 한 틱
    def tick(self, dt: float, rows: dict, raining: bool, field, x: float, head: float, cloud: float,
             pool: float, dark: bool, under=None, cover=None) -> bool:
        """비가 오거나 웅덩이가 마르는 동안 부른다. 빗줄기를 그렸으면 참(거짓이면 부른 쪽이 물방울로 대신한다).

        `x` 캐릭터 가운데, `head` 비가 시작되는 높이, `cloud` 구름 가운데,
        `pool` 웅덩이가 생길 데(모두 화면 좌표), `under` 는 이 창이
        뒤에 설 창, `cover` 는 비가 안 떨어지는 네모(우산 아래)."""
        if raining and (self.kind is None or self.dry is not None):
            self.kind = self._pick("빗줄기", rows["빗줄기"])
            if self.kind is None:
                return False
            self.pool = self._pick("웅덩이", rows["웅덩이"])
            self.pool_x, self.t, self.dry, self.pics = None, 0.0, None, {}
        elif not raining:
            if self.kind is None:
                return False
            self.dry = (self.dry or 0.0) + dt
            if self.dry >= (TAIL if self.pool is None or self.t < POOL_LATE else POOL_DRY):
                self.close()
                return False
        self.t += dt if raining else 0.0
        if self.pool_x is None and self.t >= POOL_LATE:
            self.pool_x = pool
        falling = raining or self.dry < TAIL
        if raining:
            self.at = x, head, cloud
        else:                           # 끊긴 줄기의 윗자락이 바닥까지 내려간다
            x, head, cloud = self.at
            head += (field.floor - head) * min(1.0, self.dry / TAIL)
        self.room = True
        look = "어두운 바" if dark else "밝은 바"
        lines = self._frames(("비", look), self.kind[look], self.kind["키"]) if falling else []
        if lines is None and raining:   # 그림을 옮기는 중: 곧 내린다
            return True
        lines = lines or []
        if raining and not lines:       # 깨진 그림: 목록에서 빼고 다음 틱에 다른 것을 고른다
            rows["빗줄기"] = tuple(r for r in rows["빗줄기"] if r is not self.kind)
            self.close()
            return False
        try:
            self._show(field, under)
            self._draw(rows, look, lines, field, x, head, cloud, cover)
            self.top.attributes("-alpha", 1.0 if falling else max(0.01, round(1 - self.dry / POOL_DRY, 2)))
        except tk.TclError:
            self.close()
            return False
        return falling

    def _show(self, field, under) -> None:
        new = self.top is None
        if new:
            self.top = tk.Toplevel(self.master)
            self.top.owned = True   # 주인을 잃으면 `things.Things.sweep` 이 치운다
            self.top.withdraw()
            self.top.overrideredirect(True)
            self.top.attributes("-topmost", True, "-transparentcolor", carry.KEY)
            self.top.configure(bg=carry.KEY)
            self.canvas = tk.Canvas(self.top, bg=carry.KEY, highlightthickness=0, bd=0)
            self.canvas.pack(fill="both", expand=True)
            self.ids = {}
        left, wide, high = round(field.yard[0]), round(field.yard[1] - field.yard[0]), round(field.high)
        geo = left, round(field.top), wide, high
        if geo != self.geo:
            self.geo = geo
            self.top.geometry(f"{wide}x{high}+{geo[0]}+{geo[1]}")
        if new:
            self.top.deiconify()
            th._quiet(self.top)
            _through(self.top)
            self.top.lift()
        if under is not None and self.ids.get("뒤") is not under:   # 캐릭터 창이 새로 떴다
            self.ids["뒤"] = under
            self.top.lower(under)

    def _draw(self, rows, look, lines, field, x, head, cloud, cover) -> None:
        c, (left, top, wide, high) = self.canvas, self.geo
        drops = rows["물방울"]
        drops = self._frames(("튐", look), drops[look], drops["키"]) if drops and lines else []
        self._tiles("비", lines, wide, high)
        self._tiles("튐", drops or [], wide, high)
        x, cloud, head = x - left, cloud - left, max(0.0, head - top)
        cloud = th.clamp(cloud, x - LEAN, x + LEAN)     # 구름은 조금 늦게 따라온다
        self._shape("가림", (0, 0, wide, 0, wide, high, x + LOW, high, cloud + TOP, head, cloud - TOP, head,
                           x - LOW, high, 0, high) if lines else None)
        self._shape("우산", (cover[0] - left, cover[1] - top, cover[2] - left, cover[1] - top,
                           cover[2] - left, high, cover[0] - left, high) if lines and cover else None)
        grown = self.t - POOL_LATE
        size = POOL_SIZES[min(len(POOL_SIZES) - 1, int(max(0.0, grown) / POOL_GROW * len(POOL_SIZES)))]
        pool = self._frames(("웅덩이", size), self.pool["그림"], self.pool["키"] * size, POOL_FLAT) \
            if self.pool and grown >= 0 else []
        if pool:
            if "웅덩이" not in self.ids:
                self.ids["웅덩이"] = c.create_image(0, 0, anchor="s")
            c.itemconfigure(self.ids["웅덩이"], image=self._now(pool))
            half = pool[0][0].width() / 2       # 빈 자리 끝에서 잘리지 않게
            c.coords(self.ids["웅덩이"], round(th.clamp(self.pool_x - left, half, max(half, wide - half))), high)
            c.tag_raise(self.ids["웅덩이"])

    def _now(self, frames):
        """지금 때의 장면 (비가 그친 뒤에도 웅덩이는 반짝인다)."""
        at = (self.t + (self.dry or 0.0)) * 1000 % sum(ms for _, ms in frames)
        for img, ms in frames:
            at -= ms
            if at < 0:
                break
        return img

    def _tiles(self, name: str, frames, wide: int, high: int) -> None:
        """옆으로 이어지는 그림을 바닥에 맞춰 창 너비만큼 늘어놓는다."""
        c = self.canvas
        if not frames:
            for i in self.ids.pop(name, ()):
                c.delete(i)
            return
        img = self._now(frames)
        have = self.ids.setdefault(name, [])
        while len(have) < math.ceil(wide / img.width()):
            have.append(c.create_image(len(have) * img.width(), high, anchor="sw"))
            for over in ("가림", "우산"):       # 늦게 늘어난 그림도 가리개 아래로
                if over in self.ids:
                    c.tag_raise(self.ids[over])
        for i, item in enumerate(have):
            c.itemconfigure(item, image=img)
            c.coords(item, i * img.width(), high)

    def _shape(self, name: str, points) -> None:
        """투명색으로 덮는 모양: 거기에는 비가 안 보인다."""
        c, item = self.canvas, self.ids.get(name)
        if points is None:
            if item is not None:
                c.delete(self.ids.pop(name))
        elif item is None:
            self.ids[name] = c.create_polygon(*points, fill=carry.KEY, outline="")
        else:
            c.coords(item, *points)

    def close(self) -> None:
        """창과 그림을 거둔다. 지난번에 고른 것만 기억한다."""
        if self.top is not None:
            try:
                self.top.destroy()
            except tk.TclError:
                pass
        self.top = self.canvas = self.geo = self.kind = self.pool = self.dry = None
        self.ids, self.pics, self.t = {}, {}, 0.0
