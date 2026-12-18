"""
공룡 점프 판 — `cooldown_dino.Game` 을 Tk 캔버스에 그린다
=========================================================
규칙은 `pc/cooldown_dino.py` 한 곳이고 여기서는 **그리기와 누르기만** 한다.
**창을 새로 띄우지 않는다** — 앱이 위젯 본체를 잠깐 치우고 그 자리에 `DinoBoard` 를 얹는다
(`App.open_dino`). 판이 위젯보다 크면 위젯이 판만큼 늘어났다가, 닫으면 돌아간다.

- **키는 캔버스가 받는다**(판이 포커스를 쥔다). 창(root)에 걸면 판을 닫은 뒤에도 남는다.
- 판을 누른 것은 **여기서 끝낸다**(`"break"`). 창에 걸린 끌기·새로고침·클로디 놀이까지
  올라가면 누를 때마다 위젯이 끌려 다닌다.
- 닫는 길: 왼쪽 위 ✕ · Esc · 기다림/부딪힘/멈춤으로 20초(`IDLE_EXIT`) 그대로 두기.
- **판은 PIL 그림 한 장에 매 프레임 새로 그려 붙인다**(캔버스에는 그림 하나와 글자 몇 개뿐). 칸을
  캔버스 도형으로 지웠다 그리면 Tk 가 도형마다 칠해 이펙트가 겹치면 한 프레임에 13ms 까지
  들었다(11-13 렉). 그림 한 장은 칸 수와 상관없이 1ms 안팎이다. 칸은 Tk 와 같은 픽셀을 칠한다(`_fill`).
- **한 걸음은 1/60초로 고정**하고, 흐른 시간만큼 걸음을 밟은 뒤 한 번 그린다. 윈도우의 기본
  타이머는 15.6ms 눈금이라 `after(16)` 이 16ms 와 31ms 를 오간다 — 판이 떠 있는 동안만
  `timeBeginPeriod(1)` 로 눈금을 1ms 로 당긴다(닫으면 되돌린다).
- **포커스를 잃으면 멈춘다.** 딴 창을 누른 사이 혼자 달리다 부딪혀 있으면 억울하다.
- 색은 테마(`P`)를 따르고, 밤(700점마다 12초)에는 판만 반대 테마로 뒤집는다(크롬과 같다).
- **단계(12-18)**: 점수에 따라 하늘·풍경·땅·장애물 그림이 바뀐다(`dino.STAGES`, 사막→숲→설원→수정 동굴→
  바닷속→우주, 2600점마다 다시). 판정은 선인장·새 칸 그대로다. 풍경은 달린 거리와 프레임만으로 그리고
  (`_scenery`·`_soil`, 폰 `DinoBoard` 와 같은 식), 넘어가는 1.5초와 낮↔밤 1.5초 동안만 장을 따로 그려 섞는다.
- **이펙트는 전부 여기 것이다**(규칙은 모른다). 판이 `Game.events` 에 적은 일을 걸음마다 읽어 먼지·파편·
  반짝이를 터뜨린다. 알갱이는 `MAX_PARTICLES` 를 넘지 않고(넘으면 오래된 것부터 버린다),
  캔버스는 매 프레임 통째로 지우므로 남는 도형이 없다. 색은 팔레트 칸 이름으로 들고 있다가 그릴 때 읽어
  밤으로 넘어가는 중에도 같이 바뀐다. 부딪히면 몇 프레임 **멈췄다가**(`HIT_STOP`) 흔들린다.

혼자 띄워 보기: `python pc/windows/cooldown_dino_view.py [너비]`
그림으로 남기기: `python pc/windows/cooldown_dino_view.py shot out.png [프레임] [light|dark] [over] [w=460]`
"""

from __future__ import annotations

import ctypes
import math
import os
import random
import sys
import time
import tkinter as tk
import tkinter.font as tkfont

from PIL import Image, ImageDraw, ImageTk

HERE = os.path.dirname(os.path.abspath(__file__))
if __name__ == "__main__":
    sys.path.insert(0, HERE)
    sys.path.insert(0, os.path.dirname(HERE))

import cooldown_dino as dino  # noqa: E402
from skins.base import DARK, KR, LIGHT, NUM, P  # noqa: E402

STEP = 1.0 / dino.FPS
MAX_CATCH_UP = 5      # 한 번에 밟는 걸음의 상한 — 창을 끌던 사이 몇 초가 흘러도 순간이동하지 않게
# 안내 글자 자리 (y). 해·달·행성은 판 너비 0.6 자리 y 32~74 에 있어 가운데 글자와 겹친다: 그 위아래로 비킨다 (12-18)
MSG_Y = 85              # 첫 화면 안내 · 멈춤 (해 아래, 공룡·먼 산 위)
OVER_Y = 19             # 끝난 화면 글자 (해 위)
RESTART_Y = 38          # 다시 하기 단추 위끝 (글자 바로 아래, 해 왼쪽)
HINT = "스페이스 · 클릭 점프    ↓ 숙이기"
PAUSED = "일시 정지 · 눌러서 이어 하기"

# ---------------------------------------------------------------- 이펙트
MAX_PARTICLES = 72    # 알갱이 상한 — 넘으면 오래된 것부터 버린다
HIT_STOP = 6          # 부딪힌 순간 이만큼(0.1초) 판이 멎는다
SHAKE = (22, 6)       # 부딪힘: 흔들리는 프레임 · 처음 폭(px). 폭은 0 으로 줄어든다
OVER_TEXT = "GAME OVER"
# 색 — 팔레트 칸 이름 하나, 또는 (칸, 칸, 섞는 정도). 새 색은 두지 않고 있는 칸을 섞어 쓴다.
C_DUST = ("label", "bg", 0.15)     # 먼지


def _px(v: float) -> int:
    """캔버스 좌표 → 픽셀 (Tk 와 같은 반올림: 0.5 는 0 에서 먼 쪽)."""
    return int(v + 0.5) if v > 0 else int(v - 0.5)


def _blend(a: str, b: str, t: float) -> str:
    """색 두 개(#rrggbb)를 t(0=a, 1=b) 만큼 섞는다."""
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))


class _Mixed:
    """낮↔밤 사이의 색 한 벌 — 팔레트 두 벌을 칸마다 섞는다(읽을 때 계산)."""

    def __init__(self, a, b, t: float) -> None:
        self._a, self._b, self._t = a, b, t

    def __getattr__(self, name: str) -> str:
        return _blend(getattr(self._a, name), getattr(self._b, name), self._t)


class DinoBoard:
    """판 하나 — `parent` 에 `width`×`H` 캔버스를 얹는다.

    `on_best(점수)` 는 최고 기록을 넘긴 판이 끝날 때 한 번, `on_exit()` 는 닫을 때 한 번 불린다
    (✕ · Esc · 오래 그대로 둠). 판을 실제로 치우는 것은 부른 쪽(앱)이 한다.
    """

    def __init__(self, parent: tk.Misc, width: int = dino.W, best: int = 0, on_best=None,
                 on_exit=None, seed: int | None = None) -> None:
        self.on_best = on_best
        self.on_exit = on_exit
        self.game = dino.Game(seed=seed, best=best, width=width)
        self.w = width
        self.c = tk.Canvas(parent, width=width, height=dino.H, bg=P.bg,
                           highlightthickness=0, bd=0, cursor="hand2", takefocus=1)
        # 판은 PIL 그림 한 장에 그려 캔버스에는 그림 하나만 둔다 — 칸 300개를 캔버스 도형으로 지웠다 그리면
        #   Tk 가 도형마다 칠해 프레임마다 3~13ms 가 들었다(활공·보호막·이펙트가 겹칠 때 프레임이 밀림).
        self._bg = P.bg
        self._img = Image.new("RGB", (width, dino.H), P.bg)
        self._draw = ImageDraw.Draw(self._img)
        self._photo = ImageTk.PhotoImage(self._img, master=self.c)
        self.c.create_image(0, 0, image=self._photo, anchor="nw")
        self._off = (0, 0)        # 흔들릴 때 판을 미는 만큼 (px)
        self.paused = False
        self._saved_over = False
        self._alive = True
        self._last = time.perf_counter()
        self._acc = 0.0
        self._idle = 0.0          # 기다림·부딪힘·멈춤으로 흐른 초 — `IDLE_EXIT` 넘으면 닫는다
        self._fine_timer = False
        self._close_hot = False   # ✕ 위에 마우스가 있다 (밝게 그린다)
        self._sky = P.bg          # 지금 하늘색 (눈 파내기)
        self._hi_w = tkfont.Font(font=(NUM, 11)).measure("HI 00000")  # 보호막 표시를 그 왼쪽에
        # 이펙트 — 알갱이: [종류, x, y, vx, vy, 남은, 처음, 크기, 색, 중력]
        self._rng = random.Random(seed)
        self._parts: list[list] = []
        self._fx_t = 0            # 이펙트 걸음 수 (판이 멎은 동안은 안 흐른다)
        self._freeze = 0          # 판이 멎어 있을 남은 프레임
        self._flash = 0           # 부딪힌 번쩍임 남은 프레임
        self._flash_at = (0.0, 0.0)
        self._shake = (0, 0, 0)   # 남은 · 전체 · 폭
        self._over_k = 0          # 부딪히고(멎은 뒤) 흐른 프레임 — 글자가 떨어지는 박자
        self._pop = 0             # 점수 이정표에서 숫자가 커져 있을 남은 프레임
        self._bind()
        self._timer_fine(True)
        self.c.bind("<Destroy>", lambda e: self.close() if e.widget is self.c else None)
        self.draw()
        self.c.after(int(STEP * 1000), self._loop)

    # -------------------------------------------------- 누르기
    def _bind(self) -> None:
        c = self.c
        for key in ("<KeyPress-space>", "<KeyPress-Up>"):
            c.bind(key, lambda _e: self._press_jump())
        for key in ("<KeyRelease-space>", "<KeyRelease-Up>"):
            c.bind(key, lambda _e: self._keep(self.game.release_jump))
        c.bind("<KeyPress-Down>", lambda _e: self._keep(self.game.press_duck))
        c.bind("<KeyRelease-Down>", lambda _e: self._keep(self.game.release_duck))
        c.bind("<Escape>", lambda _e: self._exit())
        # ★ 누른 것은 여기서 끝낸다 — 창에 걸린 끌기·새로고침으로 올라가면 위젯이 끌려 다닌다
        c.bind("<Button-1>", self._click)
        c.bind("<B1-Motion>", lambda _e: "break")
        c.bind("<ButtonRelease-1>", lambda _e: (self.game.release_jump(), "break")[1])
        c.bind("<Motion>", self._hover)
        c.bind("<Leave>", lambda _e: self._hover(None))
        c.bind("<FocusOut>", lambda _e: self._focus_lost())

    def focus(self) -> None:
        """판이 키를 받게 포커스를 쥔다 (띄운 직후 앱이 부른다)."""
        try:
            self.c.focus_force()
        except tk.TclError:
            pass

    def _keep(self, fn) -> str:
        self._idle = 0.0
        fn()
        return "break"

    def _on_close(self, x: float, y: float) -> bool:
        return x < dino.CLOSE_HIT and y < dino.CLOSE_HIT

    def _click(self, e) -> str:
        self.focus()
        if self._on_close(e.x, e.y):
            self._exit()
        else:
            self._press_jump()
        return "break"

    def _hover(self, e) -> None:
        hot = e is not None and self._on_close(e.x, e.y)
        if hot != self._close_hot:
            self._close_hot = hot
            self.c.configure(cursor="arrow" if hot else "hand2")

    def _press_jump(self) -> str:
        self._idle = 0.0
        if self.paused:            # 멈춘 판을 누르면 이어서 — 그 누르기로 뛰지는 않는다
            self.paused = False
            self._last = time.perf_counter()
            return "break"
        if self.game.state == "over" and self.game.over_t >= dino.OVER_WAIT:
            self._saved_over = False
        self.game.press_jump()
        return "break"

    def _focus_lost(self) -> None:
        """딴 창으로 가면 멈춘다. 포커스가 판 안에서 옮겨 다니는 것은 무시한다."""
        def check():
            if not self._alive:
                return
            try:
                foc = self.c.focus_displayof()
            except (KeyError, tk.TclError):
                foc = None
            if foc is not self.c and self.game.state == "run":
                self.paused = True
                self.game.release_jump()
                self.game.release_duck()
        try:
            self.c.after(120, check)
        except tk.TclError:
            pass

    def _exit(self) -> str:
        if self._alive and self.on_exit is not None:
            self.c.after_idle(self.on_exit)   # 이 콜백 안에서 캔버스를 치우지 않게 한 박자 뒤로
        return "break"

    # -------------------------------------------------- 돌리기
    def _timer_fine(self, on: bool) -> None:
        """윈도우 타이머 눈금을 1ms 로 (판이 떠 있는 동안만)."""
        if on == self._fine_timer:
            return
        try:
            winmm = ctypes.windll.winmm
            (winmm.timeBeginPeriod if on else winmm.timeEndPeriod)(1)
            self._fine_timer = on
        except (AttributeError, OSError):
            pass

    def close(self) -> None:
        self._alive = False
        self._timer_fine(False)

    def _loop(self) -> None:
        if not self._alive:
            return
        now = time.perf_counter()
        dt = now - self._last
        self._acc += dt
        self._last = now
        g = self.game
        if self.paused or g.state != "run":   # 아무도 안 놀고 있다 — 오래 그대로면 접는다
            self._idle += dt
            if self._idle * dino.FPS >= dino.IDLE_EXIT:
                self._exit()
                return
        if self.paused:
            self._acc = 0.0
        else:
            n = 0
            while self._acc >= STEP and n < MAX_CATCH_UP:
                self._tick()
                self._acc -= STEP
                n += 1
            if n == MAX_CATCH_UP:
                self._acc = 0.0
            if n == 0:             # 일찍 깼다 — 그릴 게 그대로니 걸음 하나가 찰 때까지 더 기다린다
                self._again()
                return
        if g.state == "over" and not self._saved_over:
            self._saved_over = True
            if g.new_best and self.on_best:
                self.on_best(g.best)
        try:
            self.draw()
        except tk.TclError:   # 판이 치워졌다
            self.close()
            return
        self._again()

    def _again(self) -> None:
        """다음 걸음이 찰 때 다시 — 내림하면 조금 일찍 깨서 걸음 없는 헛그림이 끼므로 올림."""
        try:
            self.c.after(max(1, math.ceil((STEP - self._acc) * 1000)), self._loop)
        except tk.TclError:
            self.close()

    # -------------------------------------------------- 이펙트
    def _tick(self) -> None:
        """한 걸음(1/60초) — 판을 밟고, 일어난 일로 이펙트를 터뜨리고, 알갱이를 한 박자 옮긴다."""
        g = self.game
        if self._flash > 0:
            self._flash -= 1
        if self._freeze > 0:          # 부딪힌 순간 — 판도 알갱이도 멎는다
            self._freeze -= 1
            return
        was = g.state
        g.step()
        if g.state == "run" and (was != "run" or g.run_t <= 1):   # 새 판 — 지난 판의 것을 치운다
            self._parts.clear()
            self._shake = (0, 0, 0)
            self._over_k = 0
        events, g.events[:] = list(g.events), []
        for ev in events:
            self._on_event(*ev)
        self._fx_step()

    def _spawn(self, kind, x, y, vx, vy, life, size, color, grav=0.0) -> None:
        self._parts.append([kind, x, y, vx, vy, life, life, size, color, grav])
        if len(self._parts) > MAX_PARTICLES:
            del self._parts[:len(self._parts) - MAX_PARTICLES]

    def _dust(self, n: int, power: float, back: bool = False) -> None:
        """발밑 먼지 — `back` 이면 뒤로만(박차고 뛸 때), 아니면 양옆으로(내려앉을 때)."""
        r = self._rng
        feet = dino.DINO_X + 16
        for _ in range(n):
            side = -1 if back or r.random() < 0.6 else 1
            self._spawn("sq", feet + side * r.uniform(2, 12), dino.GROUND - 4,
                        side * r.uniform(0.8, 1.6 + power * 2) - (0.6 if back else 0),
                        -r.uniform(0.2, 0.6 + power * 0.8), r.randint(14, 24), 4, C_DUST, 0.03)

    def _stars_at(self, x, y, n: int, color, speed: float = 2.2) -> None:
        r = self._rng
        for i in range(n):
            a = 2 * math.pi * (i + r.uniform(-0.2, 0.2)) / n
            v = speed * r.uniform(0.7, 1.2)
            self._spawn("star", x, y, v * math.cos(a), v * math.sin(a), r.randint(14, 22), 2, color)

    def _debris(self, ob, n: int, near=None) -> None:
        """장애물 도트가 조각나 튄다 — `near` 가 있으면 그 둘레 칸만(부딪힌 자리), 없으면 통째로."""
        r = self._rng
        cells = list(ob.hit_runs())
        if near is not None:
            cells.sort(key=lambda c: (c[0] + c[2] / 2 - near[0]) ** 2 + (c[1] - near[1]) ** 2)
            cells = cells[:n]
        elif len(cells) > n:
            cells = r.sample(cells, n)
        color = self._ink(ob.look()[1][0])
        for x, y, w, _h in cells:
            self._spawn("sq", x + w / 2, y, r.uniform(-1.0, 4.5), -r.uniform(1.0, 5.0),
                        r.randint(28, 46), r.choice((2, 4, 4)), color, 0.4)

    def _on_event(self, name, *a) -> None:
        g, r = self.game, self._rng
        if name == "jump":
            self._dust(3, 0.6, back=True)
        elif name == "land":           # 세게 떨어질수록 먼지가 많다
            power = min(1.0, a[0] / 12)
            self._dust(3 + round(power * 7), power)
        elif name == "score":
            self._pop = 12
            self._stars_at(self.w - 34, 22, 5, "sub", 1.6)
        elif name == "crash":
            ob, x, y = a
            self._debris(ob, 14, near=(x, y))
            for _ in range(6):         # 공룡 쪽으로도 코랄 조각이 튄다
                self._spawn("sq", x, y, -r.uniform(0.5, 3.5), -r.uniform(0.5, 4.0), r.randint(20, 34), 2,
                            "mascot", 0.35)
            if g.new_best:
                self._stars_at(self.w - 70 - self._hi_w / 2, 22, 8, "amber", 2.0)
            self._freeze = HIT_STOP
            self._flash = HIT_STOP + 3
            self._flash_at = (x, y)
            self._shake = (SHAKE[0], *SHAKE)

    def _fx_step(self) -> None:
        g, r = self.game, self._rng
        self._fx_t += 1
        t = self._fx_t
        if self._pop > 0:
            self._pop -= 1
        if self._shake[0] > 0:
            self._shake = (self._shake[0] - 1, *self._shake[1:])
        self._over_k = self._over_k + 1 if g.state == "over" else 0
        if g.state == "run":
            if not g.jumping and t % 7 == 0:                       # 달리는 발끝의 흙
                self._spawn("sq", dino.DINO_X + r.uniform(6, 14), dino.GROUND - 2, -r.uniform(1.0, 2.4),
                            -r.uniform(0.3, 1.1), r.randint(8, 13), 2, C_DUST, 0.06)
        keep = []
        for p in self._parts:
            p[1] += p[3]
            p[2] += p[4]
            p[4] += p[9]
            p[5] -= 1
            if p[0] == "sq" and p[9] > 0.2 and p[2] > dino.GROUND - p[7]:   # 파편은 땅에서 한 번 튄다
                p[2] = dino.GROUND - p[7]
                p[4] *= -0.35
                p[3] *= 0.6
            if p[5] > 0 and -30 < p[1] < self.w + 30:
                keep.append(p)
        self._parts = keep

    def _draw_parts(self, col) -> None:
        """알갱이: 공룡 앞에 그린다."""
        f, u = self._fill, dino.U
        for kind, x, y, _vx, _vy, life, life0, sz, color, _g in self._parts:
            fill = col(color)
            old = life * 2 < life0          # 수명 절반을 넘기면 작아진다
            if kind == "sq":
                s = u if old else sz
                bx, by = round(x / u) * u, round(y / u) * u
                f(bx, by, bx + s, by + s, fill)
            else:                           # 네 방향 반짝이: 늙으면 가운데 점만
                bx, by = round(x / u) * u, round(y / u) * u
                if old:
                    f(bx, by, bx + u, by + u, fill)
                else:
                    f(bx - u, by, bx + 2 * u, by + u, fill)
                    f(bx, by - u, bx + u, by + 2 * u, fill)

    # -------------------------------------------------- 그리기
    def _colors(self):
        """판에 쓸 색 한 벌 — 지금 테마(`P`), 밤이면 반대 테마. 바뀔 때는 두 벌을 섞어 서서히."""
        mix = self.game.night_mix
        if mix <= 0:
            return P
        other = LIGHT if P.bg == DARK.bg else DARK
        if mix >= 1:
            return other
        return _Mixed(P, other, mix)

    def _ns(self) -> tuple[int, int, float]:
        """단계 색의 자리: (지금 테마, 밤에 뒤집힌 테마, 밤이 든 정도). 0 어두운 테마 · 1 밝은 테마."""
        n0 = 0 if P.bg == DARK.bg else 1
        return n0, 1 - n0, self.game.night_mix

    def _ink(self, pair) -> str:
        """단계 색 한 쌍 (어두운, 밝은) → 지금 색 (밤으로 넘어가는 중이면 섞어서)."""
        n0, n1, mix = self._ns()
        if mix <= 0:
            return pair[n0]
        if mix >= 1:
            return pair[n1]
        return _blend(pair[n0], pair[n1], mix)

    def _backdrop(self) -> None:
        """하늘·풍경·땅: 단계가 바뀌는 중이면 두 단계를, 밤으로 넘어가는 중이면 두 테마를 섞는다."""
        g, w = self.game, self.w
        n0, n1, mix = self._ns()
        layers = [(n0, 1.0)] if mix <= 0 else [(n1, 1.0)] if mix >= 1 else [(n0, 1.0), (n1, mix)]
        cm = g.stage_mix
        stages = [(g.stage, 1.0)] if cm >= 1 else [(g.stage_from, 1.0), (g.stage, cm)]
        if len(layers) == 1 and len(stages) == 1:
            self._scenery(dino.STAGES[g.stage], layers[0][0])
        else:   # 장마다 따로 그려 섞는다 (넘어가는 1.5초 동안만)
            out = None
            for si, sw in stages:
                one = None
                for n, nw in layers:
                    img = Image.new("RGB", (w, dino.H))
                    keep, self._draw = self._draw, ImageDraw.Draw(img)
                    try:
                        self._scenery(dino.STAGES[si], n)
                    finally:
                        self._draw = keep
                    one = img if one is None else Image.blend(one, img, nw)
                out = one if out is None else Image.blend(out, one, sw)
            self._img.paste(out)
        # 땅: 새 땅은 오른쪽에서 달려 들어온다 (`stage_edge` 오른쪽이 새 단계)
        edge = round(g.stage_edge) if g.stage != g.stage_from else 0
        if edge > 0:
            self._soil(dino.STAGES[g.stage_from], -10, edge)
        self._soil(dino.STAGES[g.stage], edge if edge > 0 else -10, w + 10)

    def _cell(self, cx, cy, color, n: int = 1) -> None:
        u = dino.U
        self._fill(cx * u, cy * u, (cx + n) * u, (cy + 1) * u, color)

    def _disc(self, cx, cy, r, color, cut=None) -> None:
        """도트 원 (칸 단위). `cut=(dx, dy)` 면 그만큼 비낀 원을 빼서 초승달로."""
        for y in range(-r, r + 1):
            for x in range(-r, r + 1):
                if x * x + y * y > r * r + r * 0.6:
                    continue
                if cut and (x - cut[0]) ** 2 + (y - cut[1]) ** 2 <= r * r:
                    continue
                self._cell(cx + x, cy + y, color)

    def _scenery(self, st, n: int) -> None:
        """한 단계의 하늘 · 먼 풍경 · 구름 · 가까운 풍경 (n 0 어두운 · 1 밝은 테마). 폰 `DinoBoard.scenery` 와 같다."""
        g, w, u = self.game, self.w, dino.U
        dist, t = g.distance, g.t
        key = st["key"]
        sky, far, mid, glow = st["sky"][n], st["far"][n], st["mid"][n], st["glow"][n]
        title = (DARK, LIGHT)[n].title
        cols = w // u + 2
        tile, base = dino.TILE, dino.BASE
        self._fill(-10, 0, w + 10, dino.H, sky)
        sx = round(w * 0.60 / u)                    # 해·달·행성 자리 (안 움직인다)
        if (n == 0 and key in ("desert", "forest", "snow")) or key == "space":    # 별
            for i, (xr, y, ph) in enumerate(dino.STARS[:40 if key == "space" else 16]):
                x = xr * w // 1000 // 2 * 2
                if (t // 20 + ph) % 5:
                    self._fill(x, y, x + 2, y + 2, _blend(sky, title, 0.5 if i % 3 else 0.25))
        if key in ("desert", "forest", "snow"):
            if n:
                self._disc(sx, 24, 8, glow)
            else:
                self._disc(sx, 23, 7, _blend(sky, "#e6edf3", 0.42), cut=(4, -3))
        if key == "sea":                            # 비치는 빛줄기와 물결치는 수면
            ray = _blend(sky, glow, 0.20 if n == 0 else 0.55)
            for i in range(4):
                x0 = (30 + i * 72) % (cols + 40)
                for y in range(2, 50):
                    self._cell(x0 - y // 2, y, ray, 5 + i % 2 * 4)
            wave = _blend(sky, title, 0.22)
            for c in range(cols):
                self._cell(c, 1 + round(math.sin((c + t * 0.15) * 0.35) + 0.4), wave)
        if key == "space":                          # 고리 달린 행성과 작은 달
            ring = _blend(glow, title, 0.45)
            for dx in range(-15, 16):               # 고리 뒤쪽
                self._cell(sx + dx, 27 + round(-dx * 0.28 - 2.2 * math.sqrt(1 - (dx / 15.5) ** 2)), ring)
            self._disc(sx, 27, 9, glow)
            for y, x0, n2 in ((21, -4, 5), (24, 1, 6), (33, -5, 6)):
                self._cell(sx + x0, y, _blend(glow, sky, 0.3), n2)
            for dx in range(-15, 16):               # 고리 앞쪽
                self._cell(sx + dx, 27 + round(-dx * 0.28 + 2.2 * math.sqrt(1 - (dx / 15.5) ** 2)), ring)
            self._disc(round(w * 0.27 / u), 17, 3, mid)
        # 먼 풍경: 달리는 속도의 0.1배
        hs, off = dino.LAND[key][0], int(dist * 0.10 / u)
        if key == "sea":                            # 고래
            wx = (w * 0.42 - dist * 0.03) % (w + 120) - 60
            self._art(dino.WHALE, wx, 46, mid)
            self._art(dino.WHALE, wx, 46, sky, ch="o")
        cap = _blend(far, "#ffffff", 0.16 if n == 0 else 0.75)
        for c in range(cols):
            k = (c + off) % tile
            h = hs[k]
            if h:
                self._fill(c * u, (base - h) * u, c * u + u, dino.GROUND, far)
            if key == "snow" and h > 18:            # 산꼭대기 눈
                for y in range(max(0, min(h - 18 - k % 3, 9))):
                    self._cell(c, base - h + y, cap)
            if key == "cave":
                self._fill(c * u, 0, c * u + u, dino.ROOF[0][k] * u, far)
        # 구름: 사막 · 숲 · 설원 (자리는 판이 정한다)
        if key in ("desert", "forest", "snow"):
            cc = (DARK, LIGHT)[n].track if key == "desert" else _blend(mid, sky, 0.25)
            for x, y in g.clouds:
                self._art(dino.CLOUD, x, y, cc)
        # 가까운 풍경: 0.25배
        hs, off = dino.LAND[key][1], int(dist * 0.25 / u)
        for c in range(cols):
            k = (c + off) % tile
            h = hs[k]
            self._fill(c * u, (base - h) * u, c * u + u, dino.GROUND, mid)
            if key == "cave":
                self._fill(c * u, 0, c * u + u, dino.ROOF[1][k] * u, mid)
                if k % 47 in (4, 5, 6):             # 벽에 박힌 수정 빛 (마름모)
                    y = 36 + k // 47 * 7 % 20
                    for dy in (-1, 0, 1) if k % 47 == 5 else (0,):
                        self._cell(c, y + dy, glow)
            if key == "sea" and (k % 29 < 2 or k % 43 == 9):   # 멀리 흔들리는 해초
                for y in range(6 + k // 29 * 5 % 10):
                    self._cell(c + round(math.sin(y * 0.7 + t * 0.06)), base - h - y, mid)
        if key == "snow":                           # 내리는 눈
            flake = _blend(sky, "#ffffff", 0.45) if n == 0 else "#a9c2da"
            for xr, y, v in dino.FLAKES:
                v /= 100
                px = round((xr * w / 1000 - dist * 0.35 * v) % w)
                py = round((y + t * v) % dino.GROUND)
                self._fill(px, py, px + 2, py + 2, flake)
        if key == "sea":                            # 공기 방울
            col = _blend(sky, title, 0.30)
            for xr, y in dino.BUBBLES:
                px = round((xr * w / 1000 - dist * 0.3) % w)
                py = round((y - t * 0.5) % (dino.GROUND - 12)) + 8
                self._fill(px, py - 2, px + 2, py, col)
                self._fill(px, py + 2, px + 2, py + 4, col)
                self._fill(px - 2, py, px, py + 2, col)
                self._fill(px + 2, py, px + 4, py + 2, col)

    def _soil(self, st, x0: int, x1: int) -> None:
        """땅 줄과 땅속 무늬 (x0~x1 만). 달리는 속도 그대로 흐른다."""
        if x1 <= x0:
            return
        key, dist = st["key"], self.game.distance
        line, dot = self._ink(st["line"]), self._ink(st["dot"])
        self._fill(x0, dino.GROUND, x1, dino.H, self._ink(st["soil"]))
        self._fill(x0, dino.GROUND - 1, x1, dino.GROUND + (1 if key in ("snow", "forest") else 0), line)

        def bar(x, y, bw, color=dot, h=1):
            a, c = max(x0, x), min(x1, x + bw)
            if c > a:
                self._fill(a, dino.GROUND + y, c, dino.GROUND + y + h, color)

        span = dino.SOIL_SPAN * max(1, -(-(self.w + 60) // dino.SOIL_SPAN))
        bits = dino.SOIL_BITS[key]
        for i in range(len(bits) * span // dino.SOIL_SPAN):
            dx, y, bw = bits[i % len(bits)]
            x = round((i * dino.SOIL_SPAN / len(bits) + dx - dist) % span) - 30
            if key == "desert":
                bar(x, y, bw)
            elif key == "forest":                   # 풀포기
                if i % 2:
                    for ddx, dy in ((0, 3), (4, 5), (8, 3)):
                        bar(x + ddx, -dy, 2, line, dy)
                bar(x, y + 2, bw)
            elif key == "snow":
                bar(x, y, 8 if i % 3 else 14)
            elif key == "cave":                     # 갈라진 금
                for ddx, dy, ww in ((0, 2, 2), (2, 4, 2), (4, 6, 6 if i % 2 else 2)):
                    bar(x + ddx, dy, ww, dot, 2)
            elif key == "sea":                      # 모래 물결
                bar(x, y + 1, 10)
                bar(x + 10, y + 2, 4)
            elif i % 3 == 0:                        # 달 구덩이
                bar(x + 2, 3, 14)
                bar(x, 4, 2, dot, 2)
                bar(x + 16, 4, 2, dot, 2)
                bar(x + 2, 6, 14, line)
            else:
                bar(x, y + 2, bw)

    def _look(self, ob) -> None:
        """장애물 하나를 단계 그림으로: 칸 글자마다 제 색, `o` 는 하늘색."""
        rows, colors = ob.look()
        inks = [self._ink(c) for c in colors]
        for ch, ink in zip("#+*", inks):
            for _rows, x, y, flip in ob.look_parts():
                self._art(rows, x, y, ink, flip, ch)
        if any("o" in r for r in rows):
            for _rows, x, y, flip in ob.look_parts():
                self._art(rows, x, y, self._sky, flip, "o")

    def draw(self) -> None:
        c, g, w = self.c, self.game, self.w
        pal = self._colors()
        cache: dict = {}

        def col(spec) -> str:
            """색 — 팔레트 칸 이름, 또는 (칸, 칸, 섞는 정도). 한 프레임 안에서는 한 번만 계산한다."""
            got = cache.get(spec)
            if got is None:
                got = cache[spec] = (spec if spec[0] == "#" else getattr(pal, spec) if isinstance(spec, str)
                                     else _blend(getattr(pal, spec[0]), getattr(pal, spec[1]), spec[2]))
            return got

        flash = self._flash > 0 and g.state == "over"
        # 하늘색: 단계가 넘어가는 중이면 두 단계 하늘을 섞는다(눈 파내기·캔버스 바탕)
        sky = self._ink(dino.STAGES[g.stage]["sky"])
        if g.stage_mix < 1:
            sky = _blend(self._ink(dino.STAGES[g.stage_from]["sky"]), sky, g.stage_mix)
        self._sky = bg = _blend(sky, pal.title, 0.14) if flash else sky
        if bg != self._bg:
            self._bg = bg
            c.configure(bg=bg)
        c.delete("txt")
        # 흔들기 — 판(여기서 단추 앞까지)만 이만큼 밀어 그린다. 점수·단추는 가만히 둔다.
        left, total, amp = self._shake
        if left > 0 and self._freeze <= 0:
            a = amp * left / total
            self._off = (round(self._rng.uniform(-a, a)), round(self._rng.uniform(-a, a) * 0.6))
        # 하늘·풍경·땅 (단계 그림). 부딪힌 순간은 판 전체가 한 번 번쩍인다.
        self._backdrop()
        if flash:
            self._img.paste(Image.blend(self._img, Image.new("RGB", self._img.size, pal.title), 0.14))
        # 장애물: 단계 그림 (판정은 선인장·새 칸 그대로)
        for ob in g.obstacles:
            self._look(ob)
        # 공룡: 부딪히면 뒤로 움찔한다.
        pose = g.pose
        dx, dy = dino.DINO_X, g.dino_y
        if g.state == "over" and self._freeze <= 0:
            k = self._over_k
            dx -= round(4 * min(1.0, k / 5))
            if k < 14 and g.h <= 0:
                dy -= round(5 * math.sin(math.pi * k / 14))
        self._art(dino.POSES[pose], dx, dy, pal.title if flash and self._flash > 3 else P.mascot)
        eyes = (dino.DUCK_EYE if pose.startswith("duck") else dino.DINO_EYE)[g.eye]
        self._cells(eyes, dx, dy, bg)
        self._draw_parts(col)
        # 부딪힌 자리 — 여덟 방향으로 터지는 섬광 (판이 멎어 있는 동안)
        if flash:
            self._burst(*self._flash_at, HIT_STOP + 3 - self._flash, pal.title)
        self._off = (0, 0)   # 흔들림은 여기까지(판)만
        # 닫기 ✕ — 왼쪽 위 구석
        self._art(dino.CLOSE, *dino.CLOSE_AT, pal.title if self._close_hot else pal.faint)
        # 점수 — 오른쪽 위 (HI 최고 · 지금). 100점을 넘는 순간 숫자가 한 번 커진다.
        text = f"{g.shown_score:05d}" if g.score_visible else ""
        pop = self._pop
        c.create_text(w - 12, 14 - (2 if pop > 6 else 0), text=text, anchor="ne",
                      fill=pal.title if pop else pal.sub,
                      font=(NUM, 13 if pop > 6 else 12 if pop else 11, "bold"), tags="txt")
        if g.best > 0 or g.state == "over":
            c.create_text(w - 70, 14, text=f"HI {g.best:05d}", anchor="ne",
                          fill=pal.amber if g.new_best and g.state == "over" else pal.label,
                          font=(NUM, 11, "bold" if g.new_best and g.state == "over" else "normal"), tags="txt")
        if self.paused:
            c.create_text(w / 2, MSG_Y, text=PAUSED, fill=pal.title, font=(KR, 10, "bold"), tags="txt")
        elif g.state == "ready":
            c.create_text(w / 2, MSG_Y, text=HINT, fill=pal.label, font=(KR, 9), tags="txt")
        elif g.state == "over" and self._freeze <= 0:
            # 글자가 하나씩 떨어져 내려앉고, 다시 누를 수 있게 되면 화살표가 켜진다
            k = self._over_k
            step_x = 15
            x0 = w / 2 - step_x * (len(OVER_TEXT) - 1) / 2
            for i, ch in enumerate(OVER_TEXT):
                at = k - i * 2
                if ch == " " or at < 0:
                    continue
                drop = -16 * (1 - min(1.0, at / 6)) ** 2 + (2 if 6 <= at < 9 else 0)
                c.create_text(x0 + i * step_x, OVER_Y + round(drop), text=ch, fill=pal.title,
                              font=(NUM, 12, "bold"), tags="txt")
            rw, _ = dino.size(dino.RESTART)
            ready = g.over_t >= dino.OVER_WAIT
            lift = 2 if ready and g.over_t < dino.OVER_WAIT + 5 else 0
            self._art(dino.RESTART, w / 2 - rw / 2, RESTART_Y - lift, pal.title if ready else pal.line)
        self._photo.paste(self._img)   # 그린 한 장을 캔버스에 (글자만 그 위의 캔버스 도형)

    def _fill(self, x0, y0, x1, y1, color) -> None:
        """칸 하나 칠하기 — 판 그림(`self._img`)에. 흔들리는 중이면 `self._off` 만큼 밀어서.

        Tk 캔버스의 `create_rectangle(width=0)` 과 같은 픽셀을 칠한다: 끝점을 반올림(0.5 는 0 에서 먼 쪽)하고
        x0 ≤ x < x1 을 칠하며, 폭이 0 이하면 1 픽셀로 둔다."""
        ox, oy = self._off
        x0 += ox
        x1 += ox
        y0 += oy
        y1 += oy
        if x0.__class__ is not int or x1.__class__ is not int:   # 정수(대부분)는 반올림할 것이 없다
            x0, x1 = _px(x0), _px(x1)
        if y0.__class__ is not int or y1.__class__ is not int:
            y0, y1 = _px(y0), _px(y1)
        if x1 <= x0:
            x1 = x0 + 1
        if y1 <= y0:
            y1 = y0 + 1
        self._draw.rectangle((x0, y0, x1 - 1, y1 - 1), fill=color)

    def _art(self, rows, x, y, color, flip=False, ch="#") -> None:
        """도트 그림 한 장: 줄마다 이어진 칸을 한 덩이로. 칸이 정수 픽셀에 맞게 한 번만 반올림.
        `ch` 를 주면 그 글자 칸만(단계 그림의 `+`·`*`·`o`)."""
        bx, by = round(x), round(y)
        for rx, ry, rw, rh in dino._art_runs(rows, flip, ch):
            self._fill(bx + rx, by + ry, bx + rx + rw, by + ry + rh, color)

    def _burst(self, cx, cy, k: int, color) -> None:
        """부딪힌 자리의 섬광 — 가운데 덩이와 여덟 방향 점이 프레임마다 밖으로 번진다."""
        u = dino.U
        bx, by = round(cx / u) * u, round(cy / u) * u
        if k < 4:
            self._fill(bx - 2 * u, by - u, bx + 2 * u, by + u, color)
            self._fill(bx - u, by - 2 * u, bx + u, by + 2 * u, color)
        for i in range(8):
            a = math.pi * i / 4
            for r in (8 + k * 3, 14 + k * 4):
                x = round((cx + r * math.cos(a)) / u) * u
                y = round((cy + r * 0.8 * math.sin(a)) / u) * u
                self._fill(x, y, x + u, y + u, color)

    def _cells(self, cells, x, y, color) -> None:
        """낱칸 몇 개 (눈 파내기)."""
        bx, by = round(x), round(y)
        u = dino.U
        for col, row in cells:
            self._fill(bx + col * u, by + row * u, bx + col * u + u, by + row * u + u, color)


# ---------------------------------------------------------------- 혼자 띄워 보기
def _main() -> None:
    import cooldown_env

    cooldown_env.heal_self()
    from skins.base import set_palette

    args = sys.argv[1:]
    shot = bool(args) and args[0] == "shot"
    theme = next((a for a in args if a in ("light", "dark")), "auto")
    width = next((int(a[2:]) for a in args if a.startswith("w=")), dino.W)
    if not shot and args and args[0].isdigit():
        width = int(args[0])
    set_palette(theme)
    root = tk.Tk()
    root.title("공룡 점프")
    root.configure(bg=P.bg)
    board = DinoBoard(root, width=width, best=0, seed=3 if shot else None,
                      on_exit=root.destroy)
    board.c.pack()
    board.focus()
    if not shot:
        root.mainloop()
        return
    # 그림으로 남기기 — 알아서 뛰는 공룡으로 몇 프레임 돌린 뒤 캡처
    out = args[1]
    frames = int(args[2]) if len(args) > 2 and args[2].isdigit() else 0
    g = board.game
    board._alive = False
    if frames:
        g.press_jump()
        g.release_jump()
        for _ in range(frames):
            if g.state != "run":
                break
            dino._bot(g)
            g.step()
    if "over" in args and g.state == "run":
        g._crash()
    board.draw()
    root.attributes("-topmost", True)
    root.update()
    time.sleep(0.4)
    from PIL import ImageGrab

    x, y = board.c.winfo_rootx(), board.c.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + width, y + dino.H)).save(out)
    print(out, g.state, g.score, flush=True)
    root.destroy()
    os._exit(0)


if __name__ == "__main__":
    _main()
