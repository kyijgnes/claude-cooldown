"""
바 캐릭터의 세부 반응: 손길을 재서 `cooldown_fine` 의 줄을 고르고, 매달린 몸을 흔들고, 바뀌는 순간을 잇는다.

`Buddy.fine` 이 이것이다. 팩에 `세부/움직임.json` 이 없으면 None 이고 `buddy.py` 는 전과 똑같이 돈다.
★ 큰 일(`mode`)과 동작 이름(`motion`)은 `buddy.py` 가 그대로 정한다. 여기서는 그때 나올 **그림만** 바꾼다.
  그래서 1모션 원칙(상호작용 하나가 끝날 때까지 하나)과 우선순위가 그대로 지켜진다.

- 고르기: `Buddy._pick` 이 `clip(동작)` 을 먼저 묻는다. 맞는 줄이 없으면 원래 그림이다.
- 이어지는 상태(`LIVE`)는 틱마다 다시 본다: 오래 매달리면, 오래 쓰다듬으면 다음 그림으로 넘어간다.
  `DWELL` 안에는 안 바꾼다(문턱에서 깜빡이지 않게).
- 순간(`flash`: 잡음·급멈춤·홱·튕김·앉아서누름)은 한 번 틀고 그 상태의 그림으로 돌아간다. 흔든 단계가 오르면 진다.
- 끌기: 잡은 점을 축으로 몸이 늦게 따라온다(`cooldown_fine.Sway`). 격자 그림이면 장을 고르고, 그 위에 코드가 조금 더
  기울이고 늘인다. 끄는 동안 좌우로 안 뒤집는다(흔들 때마다 뒤집히면 몸이 못 따라온다).
- 바 안에서 누르면 누른 쪽 반대로 살짝 밀렸다 돌아오고, 그림이 바뀔 때 잠깐 눌렸다 펴진다(`POP_SEC`).
  두 그림을 겹쳐 섞지 않는다(잔상).
- 줄이 「인형」이면 그림 대신 `cooldown_puppet.Puppet` 이 틱마다 그린다(`doll`). `Buddy` 에게는 자세의 길이만큼 도는 그림
  한 벌로 보인다. 꾹 누른 채 끌면 늘어나고(`pull_*`, `Buddy.mode` 「늘임」), 휠로 말면 공이 되고(`ball_*`, 「공」), 크게 삐지면
  등을 돌린다(`sulks`). 셋 다 그 칸과 자세가 있는 모델에서만이다: `frames` 가 주는 두 장은 폭과 시간을 재는 자리일 뿐이고 화면에는 `image` 가 낸 것이 나온다.
"""

from __future__ import annotations

import math
import threading
import time
import tkinter as tk

import cooldown_fine as cf
import cooldown_pack as pack
import cooldown_puppet as cp

from . import carry, wins

LIVE = ("서기", "끌림", "어질", "헤롱", "기절", "눌림", "간지럼", "쳐다보기", "갸웃", "앉기", "날아감", "허우적",
        "잠", "자리비움", "뛰기", "허둥")
DRAGS = ("끌림", "어질", "헤롱", "기절")
DWELL = 0.3
POP_SEC, POP = 0.14, 0.09       # 바뀌는 순간 눌리는 시간 · 몫
GRIP_SEC = 0.18                 # 잡은 자리에서 그림의 「잡는 점」으로 손이 옮겨 가는 시간
SHOVE_HZ, SHOVE_DAMP = 4.5, 0.30
SHOVE_PX, SHOVE_TILT = 2.5, 5.0     # 눌렸을 때 밀리는 px · 기우는 도
GRAVITY, SLOW = {False: 2600.0, True: 1800.0}, 0.72      # 던져짐 · 앉은 창에서 내려옴 (px/초²), 던져져 나는 동안의 시간 흐름. `buddy` 와 같은 값
# 앉힌 창 위에서 (초): 엎드리기까지 · 엎드려 있다 졸기까지 · 앉힌 때부터 내려오기까지
LIE_SEC, NAP_SEC, REST_SEC = 3.0, 60.0, 600.0
SEEN_EVERY, SEEN_MISS = 1.0, 2      # 앉은 창이 가려졌는지 보는 틈 · 잇달아 이만큼 가려졌으면 내려온다
DOZE_DRAW = 0.24                    # 자는 동안 다시 그리는 틈
REST_SIDE = 24                      # 엎드린 몸이 창 끝에서 들어와 있을 px
MARGIN = 40                     # 떠 있는 창 둘레의 여유: 기울고 늘어난 몸이 안 잘리게
STOP_FAST, STOP_SLOW, STOP_SPAN = 900.0, 90.0, 0.22     # 급멈춤: 이 빠르기로 오다 이 안에 이만큼으로
TURN_FAST, TURN_ALONE = 500.0, 0.8                      # 홱: 이 빠르기로 방향을 바꿈 · 앞 바꿈과 이만큼 떨어져야
FLASH_GAP = 0.9
MOVING = 45.0                   # 이보다 느리면 멈춘 것 (px/초)
GAZE_REACH = 90.0               # 이만큼 떨어지면 시선 끝
GAZE_SEC = 0.12
EYE_REACH = 160.0               # 인형의 눈은 이 안의 커서를 본다
OVER_SEC = 0.8                  # 쓰다듬는 자리는 이 동안 가장 오래 있은 곳
DOZE_TAPS = 2                   # 자는 중에 이만큼은 눌러도 안 깬다
ASIDE_OVER = 9      # 제 자리보다 이만큼(px)까지 긴 몸은 왼쪽 틈(칸 끝에서 8px)과 오른쪽 1px 를 빌려 선다
ROUND_FULL, ROUND_NEAR = 540.0, 10.0     # 커서가 이만큼(도) 맴돌면, 가운데에서 이보다 가까우면 안 센다
PASS_SPEED, PASS_GAP = 1200.0, 4.0       # 커서가 휙 스친 빠르기(px/초)와 다시 반응할 때까지
CALM_SEC = 0.12                 # 잔잔한 인형을 새로 그리는 사이
PULL_FROM = 12.0                # 꾹 누른 뒤 이만큼(px) 끌어야 늘어난다
PRESS_FROM = 7.0                # 아래로는 바 끝까지 남은 자리가 좁아 이만큼이면 눌린다
FLAT_BY = 10.0                  # 누른 자리에서 이만큼(px) 내리누르면 다 납작해진다 (배에서 화면 끝까지 8px 쯤 남는다)
BALL_FROM = 4                   # 휠을 `SPIN_WINDOW` 안에 이만큼 굴리면 공이 된다
SET_DOWN = 300.0                # 바에 내려놓을 때 닿는 빠르기 (px/초)
# 커서로 거는 놀이 (12-31). ★ 일하는 커서에 저절로 나오면 안 된다: 사냥은 만져보기(폭 20 · 1초 · 3번)보다 조였고
# (바 곁 단추를 잇달아 누르는 흉내에서 2시간에 18번 → 0번), 눈싸움은 요즘 만진 캐릭터만 한다. 무대 px 는 46px 바에서 1/8 이다
HUNT_NEAR, HUNT_WIDE, HUNT_TURN = 420.0, (64.0, 400.0), 0.5     # 머리에서 이 안 · 한 번 오가는 폭 · 다음 되돌림까지의 초
HUNT_TURNS, HUNT_GAP, HUNT_REST = 4, 4.0, 3.0   # 잇달아 되돌린 수 · 다시 덮칠 때까지 · 덮친 뒤 「지나감」을 안 하는 초
STARE_SEC, STARE_GAP, STARE_STILL = 2.0, 180.0, 1.5     # 얼굴 위에 가만히 둔 초 · 다시 할 때까지 · 이만큼(px)은 가만히 둔 것
STARE_MET = 60.0                # 만진 지 이 안일 때만 (숫자를 보거나 읽느라 얼굴 위에 둔 커서에는 안 한다)
CHASE_WAIT, CHASE_LATE = 0.5, 4.0   # 맴돌던 커서가 멈춘 뒤 제 꼬리를 쫓기까지 · 이보다 늦으면 만다
HERE_SEC, HERE_WAIT, HERE_EVERY = 60.0, 1.5, 0.5     # 입력이 이 안에 있었으면 사람이 있다 · 잇달아 이만큼 있어야 한도 풀림을 보여 준다 · 보는 틈
IDLE = ("서기", "쳐다보기", "갸웃")
AGAIN_SEC = 60.0                # 「번」(누름 말고): 이 안에 되풀이된 수
FEEL = {"결대로": 0.25, "거꾸로": -0.3, "비빔": -0.05, "하트": 0.35, "먹기": 0.5, "어질": -0.2, "헤롱": -0.3,
        "기절": -0.5, "날아감": -0.3, "포기": -0.4, "깸": -0.15}
TAP_FEEL = (-0.03, -0.12, -0.2)     # 누름: 짜증 단계마다
PACKED = 24 * 1024 * 1024       # 세부 그림은 가짓수가 많다: 풀어 눌러 둔 장면의 상한


class Facts(dict):
    """조건 이름 → 지금 값. 물을 때 셈한다."""

    def __init__(self, get):
        super().__init__()
        self.get_ = get

    def get(self, k, default=None):
        if k not in self:
            self[k] = self.get_(k)
        return self[k]


class Hands:
    def __init__(self, buddy, fine: cf.Fine, inline: bool = False):
        self.b, self.f = buddy, fine
        self.pup = cp.Puppet(fine.model) if fine.poses else None
        self.cursor = (-99.0, 0.0, 0.0)     # (때, 몸 가운데에서 커서까지)
        self.sim = self.hand_was = None     # 인형이 마지막으로 셈한 때 · 그때의 손
        self.foot = None                    # 앞 틱의 발 자리
        self.plan = self.plan_key = None
        self.wide = (0.0, 0.0)
        self.drawn = (-99.0, "", ())       # 마지막으로 새로 그린 (때, 얼굴, (보는 쪽, 몸 칸))
        if self.pup is not None:
            if inline:
                self._open_model()
            else:
                threading.Thread(target=self._open_model, daemon=True).start()
        self.sway = cf.Sway()
        self.push = cf.Spring(SHOVE_HZ, SHOVE_DAMP)     # 바 안에서 눌려 밀린 몫 (+ 화면 오른쪽)
        self.stroke = cf.Stroke()
        self.heart = cf.Heart()
        self.shot: cf.Shot | None = None    # 지금 트는 그림의 줄 (원래 그림이면 None)
        self.found: dict = {}           # 그림 → 마지막으로 그것을 고른 줄
        self.whole: dict = {}           # 그림 → 판째 줄일 그림인가
        self.lasted = 0.0               # 방금 끝난 상태가 이어진 초
        self.since = self.shot_at = buddy.now()
        self.state = ""                 # 지금 상태(동작 이름). 바뀌면 `초` 가 0 부터
        self.flash_end = 0.0            # 순간 그림을 트는 중
        self.flashed: dict = {}         # 순간 → 마지막으로 튼 때
        self.place = ""
        self.grain = ""
        self.way = ""
        self.taps = self.same = 0
        self.tap_place, self.tap_at, self.gap = "", -99.0, 99.0
        self.stage = 0
        self.hand = None                # 끄는 손 자리 (캔버스 좌표)
        self.grab_at, self.grab_from, self.grip = 0.0, (0.0, 0.0), None
        self.speeds: list = []          # (때, vx, vy)
        self.turned = -99.0
        self.moved = buddy.now()
        self.speed = 0.0
        self.pop_at = -99.0
        self.gaze = [0.0, 0.0]
        self.cell: dict = {}            # 격자 축 → 지금 단계
        self.times: dict = {}           # 때 → 최근에 일어난 때들
        self.fell = 0.0
        self.last = buddy.now()
        self.over = []              # 커서가 요즘 지나온 자리 (때, 자리)
        self.round, self.round_at = 0.0, -99.0      # 커서가 맴돈 각
        self.far = None                 # 매달린 몸이 닿는 가장 먼 자리 (`room`)
        self.low_at = (-99.0, None)     # (물은 때, 화면 아래 끝)
        self.bent = (None, None)        # 마지막으로 기울여 만든 그림 (key, (그림, dx, dy))
        self.pulled = self.chain_end = -99.0
        self.pull_at = (0.0, 0.0)           # 늘이려고 누른 손 자리
        self.back = False                   # 등을 돌렸다가 아직 안 돌아봤다
        self.swing = [None, 0, 0.0, -99.0, 0]   # 커서가 오간 것: [앞 x, 쪽, 되돌린 x, 그때, 잇달아 되돌린 수]
        self.stare = None                   # 얼굴 위에 가만히 둔 커서 (언제부터, x, y)
        self.met = -999.0                   # 마지막으로 누르거나 끌거나 놀아 준 때 (쓰다듬기는 지나가는 커서로도 되어 뺀다)
        self.stared = False                 # 그 커서와 이미 눈싸움했다 (얼굴에서 비켜야 다시)
        self.chase_at = None                # 커서를 보느라 맴돈 때. 멈추면 제 꼬리를 쫓는다
        self.game, self.game_end = (), 0.0  # 지금 하는 놀이의 자세들과 끝날 때
        self.nap = None                     # 앉힌 창 위에서 쉬는 중 (`rest`)
        self.freed_till = 0.0               # 한도가 풀려 기뻐하는 것을 이때까지 미뤄 둔다
        self.freed_shown = None             # 보여 줬으면 부른다
        self.here = [0.0, None]             # 사람이 있는지 다음에 볼 때 · 언제부터 있었나
        self.hour = lambda: time.localtime().tm_hour + time.localtime().tm_min / 60

    def _open_model(self) -> None:
        try:
            self.f.model.warm(*self._cells())
        except Exception:  # noqa: BLE001 - 깨진 칸 모음: 인형 없이 원래 그림으로 돈다
            self.f.model.ready = False

    # ------------------------------------------------ 인형
    @property
    def doll(self) -> bool:
        """지금 인형이 나와 있나."""
        return self.pup is not None and self.b.clip is not None and self.b.clip.key in self.f.poses

    def scale(self, k: float = 1.0) -> float:
        """무대 px → 화면 px."""
        return self.b.height * k / (self.f.base or self.f.model.tall)

    def room(self) -> tuple[int, int, int]:
        """떠 있는 창에 있어야 할 자리: 발에서 옆 · 위 · 아래로 몇 px. 꼬리를 잡혀 거꾸로 매달리면 몸이 발 아래로 내려간다."""
        k = self.b.drag_k()
        if self.pup is None:
            return 0, 0, 0
        if not self.f.model.ready:      # 막 켜서 아직 못 잰다: 넉넉히
            return (math.ceil(self.b.height * k * 1.6),) * 3
        if self.far is None:
            self.far = self.f.model.reach(self.f.poses.values(), self._cells()[1])
        return tuple(math.ceil(v * self.scale(k)) + 2 for v in self.far)

    def _cells(self) -> tuple[float, float]:
        """미리 줄여 둘 칸의 배율: 바 안 · 들었을 때."""
        return tuple(cp.cell_scale(self.scale(k), self.b.height * k) for k in (1.0, self.b.drag_k()))

    def _doll_tick(self, now: float) -> bool:
        """인형의 셈을 40ms 씩 지금까지. 그릴 것이 달라졌으면 참."""
        b, p = self.b, self.pup
        if self.sim is None or now - self.sim > 0.5:
            self.sim, self.hand_was = now, self.hand
            self.foot = None
        s, sign = self.scale(b._k if b._carry is not None else 1.0), self.sign()
        x = b._carry.at[0] if b._carry is not None else b.x
        steps = []
        while self.sim + cp.DT <= now + 0.004:
            self.sim += cp.DT
            steps.append(self.sim)
        if not steps:
            return False
        out = b._carry is not None
        went = abs(x - self.foot[1]) / s / len(steps) if self.foot is not None and self.foot[0] == out else 0.0
        self.foot = out, x
        at, dx, dy = self.cursor
        p.look = None if now - at > 0.3 or math.hypot(dx, dy) > EYE_REACH else (
            max(-1.0, min(1.0, sign * dx / GAZE_REACH * 2)), max(-1.0, min(1.0, dy / GAZE_REACH * 2)))
        resting = b.motion == "서기" and not b.mode and not out and not b.held
        p.lull, p.fret = resting and p.look is None, cp.FRET if resting and b._mood == "허둥" else ""
        p.low, p.base = not out, self.f.base or self.f.model.tall
        p.room = None
        if not out:
            lo, hi = b._bounds()
            left, right = max(0.0, b.x - lo) / s, max(0.0, hi - b.x) / s
            p.room = (left, right) if sign > 0 else (right, left)
        t = b._toss
        air = (t["vx"] * sign, t["vy"]) if t is not None else None
        floor = self._floor(now, s) if out else None
        p.smooth = out
        if t is not None:
            p.due = self._due(t)
        for i, _ in enumerate(steps):
            hand = self.hand
            if hand is not None:        # 두 틱을 한꺼번에 셈할 때 손이 순간 이동하지 않게
                was, q = self.hand_was or hand, (i + 1) / len(steps)
                hand = was[0] + (hand[0] - was[0]) * q, was[1] + (hand[1] - was[1]) * q
            if p.pull is not None and hand is not None:
                down = hand[1] - self.pull_at[1]
                p.pull_to((hand[0] - self.pull_at[0]) / s * sign, -down * cp.FLAT_PX / FLAT_BY if down > 0 else -down / s)
            p.tick(hand, sign, air, went, floor)
            if p.popped:
                break
        self.hand_was = self.hand
        if not self.doll:
            return False
        if self.plan is not None and p.calm and p.face == self.drawn[1] and now - self.drawn[0] < (DOZE_DRAW if self.asleep else CALM_SEC) - 0.004 \
                and (sign, p.cell_i()) == self.drawn[2]:
            return False        # 잔잔한 동안은 구운 그림의 한 장 길이만큼 둔다
        self.plan, self.drawn = p.plan(sign), (now, p.face, (sign, p.cell_i()))
        key = cp.round_plan(self.plan, s)
        if key == self.plan_key:
            return False
        self.plan_key = key
        return True

    def _floor(self, now: float, s: float):
        """떠 있는 발에서 바닥(떨어질 자리나 화면 아래 끝)까지의 무대 px. 모르면 None."""
        b = self.b
        if b._toss is not None:
            low = b._toss["floor"]
        else:
            if now - self.low_at[0] > 0.5:      # 다른 화면으로 끌고 갈 수 있어 가끔 다시 묻는다
                try:
                    self.low_at = now, wins.screen_box(b.c)[3]
                except (tk.TclError, TypeError, ValueError, OSError):
                    self.low_at = now, None
            low = self.low_at[1]
        return None if low is None else (low - b._carry.at[1]) / s

    def _doll_image(self, k: float):
        """인형 한 장 (그림, dx, dy)."""
        b, out = self.b, self.b._carry is not None
        s = self.scale(k)
        if self.plan is None:
            self.plan = self.pup.plan(self.sign())
        key = (cp.round_plan(self.plan, s), round(s, 4), out)
        if self.bent[0] != key:
            from PIL import ImageTk

            im, low = cp.draw(self.f.model, self.plan, s, b.height * (b.drag_k() if out else 1.0), self._cells()[out])
            if b._halo:
                im = pack.halo(im)
            l, _, r, _ = im.getbbox() or (0, 0, im.width, 0)
            self.wide = im.width / 2 - l, r - im.width / 2      # 발에서 왼쪽·오른쪽으로 칠해진 만큼
            self.bent = (key, (ImageTk.PhotoImage(carry.solid(im) if out else im, master=b.c), 0, low))
        img, _, low = self.bent[1]
        return img, 0 if out else self._aside(), low

    def _aside(self) -> int:
        """바 안에서 뻗은 꼬리가 막대나 글자를 덮지 않게 비켜 설 px. 제 자리 밖을 지나는 중이면 0."""
        b = self.b
        lo, hi = b.x0, b.reach()
        if not lo <= b.x <= hi:
            return 0
        over = sum(self.wide) - (hi - lo)
        if over > 0:        # 꼬리를 길게 뻗었다. 조금 넘치는 만큼은 글자가 먼 왼쪽 틈으로 보낸다
            return round(hi + 1 - (b.x + self.wide[1])) if b.fenced and over <= ASIDE_OVER else 0
        return round(max(0.0, lo - (b.x - self.wide[0])) or min(0.0, hi - (b.x + self.wide[1])))

    def off(self) -> bool:
        """차림을 입었거나 몸이 달라진 동안은 세부 그림(맨몸)을 안 쓴다."""
        fun = self.b.fun
        return fun is not None and bool(fun.state.outfit or fun.state.stage)

    # ------------------------------------------------ 그림
    def warm(self) -> None:
        """쓰일 그림을 뒤에서 미리 푼다. 손에 닿는 것부터."""
        b = self.b
        for when in (("누름",), ("잡음", *DRAGS, "급멈춤", "홱"), None):
            for key in self.f.keys(when):
                clip = cf.clip_of(key)
                out = any(key in s.keys or key == s.next for w in (*DRAGS, "잡음", "급멈춤", "홱")
                          for s in self.f.shots.get(w, ()))
                b._reels.ask(*b._reel(clip, b.drag_k() if out else 1.0, 1.0))
        for m in (*pack.INTERACT, *pack.MOVES, *pack.STATES, "걷기"):     # 줄이 없는 동작의 원래 그림도 누를 때 멈칫하지 않게
            clip = pack.pick_clip(b.name, m, b.root, stable=True)
            if clip is not None and not self.off():
                k = b.drag_k() if m in DRAGS else 1.0
                b._reels.ask(*b._reel(clip, k))

    def loads(self, clip: pack.Clip) -> bool:
        """판째 한 배율로 줄일 그림인가 (움직이는 그림만. 고정 그림은 효과를 굽는 원래 길)."""
        if clip.key in self.f.poses:
            return True
        if clip.key not in self.whole:
            try:
                self.whole[clip.key] = self.f.mid(clip.key) is not None and pack._moving(clip)
            except OSError:
                self.whole[clip.key] = False
        return self.whole[clip.key]

    def frames(self, clip, height: int, width: int):
        pose = self.f.poses.get(clip.key)
        if pose is not None:        # 가만히 있는 몸 한 장으로 폭과 길이만 알린다
            s = height / (self.f.base or self.f.model.tall)
            im, low = cp.draw(self.f.model, self.pup.rest_plan(pose), s, height,
                              self._cells()[height > self.b.height])
            half = min(im.width, max(8, width)) // 2
            im = im.crop((im.width // 2 - half, max(0, im.height - low - height), im.width // 2 + half, im.height - low))
            ms = max(20, round(pose["길이"] * 500))
            return [(im, ms), (im, ms)], 0
        return cf.load_board(clip, self.f.base, height, width, self.f.shape, self.f.mid(clip.key))

    def clip(self, motion: str) -> "pack.Clip | None":
        """그 동작에 지금 맞는 세부 그림. 없으면 None."""
        if self.off() or self._on_bar(motion):
            return None
        got = self.f.pick(motion, self.facts(motion), self.b.clip.key if self.b.clip else "")
        if got is None:
            return None
        return self._found(got)

    def _on_bar(self, motion: str) -> bool:
        """걸터앉아 꼬리를 늘어뜨리는 그림은 창 위에서만 쓴다 (바에서는 꼬리가 바닥 밑으로 간다)."""
        return motion == "앉기" and self.pup is not None and self.b._carry is None

    def _found(self, got) -> pack.Clip:
        self.found[got[1]] = got[0]
        return cf.clip_of(got[1])

    def begun(self, motion: str, clip: pack.Clip, once: bool, fade: bool) -> bool:
        """`_play_clip` 이 그림을 바꾸기 직전에 부른다. 한 번만 틀 것인가를 낸다."""
        now = self.b.now()
        if motion != self.state:
            self.state, self.since = motion, now
            self.cell = {}
            if motion in FEEL:
                self.heart.add(FEEL[motion], now)
            self.count(motion, now)
        if self.shot is None or clip.key != self.shot.next:
            self.shot = self.found.get(clip.key)
        self.shot_at, self.flash_end, self.chain_end = now, 0.0, -99.0
        if self.pup is not None and self.b._carry is None and self.pup.v["옆"].v:
            self.b.x += self.pup.side * self.sign() * self.scale()     # 비켜 선 자리에 그대로 있는다
            self.pup.v["옆"].v = self.pup.v["옆"].s = 0.0
        if clip.key in self.f.poses:
            self.pup.begin(self.f.poses[clip.key])
            self.plan = None
        if not fade and motion in pack.INTERACT and (self.b.clip is None or self.b.clip.key != clip.key):
            self.pop_at = now
        play = self.shot.play if self.shot is not None else ""
        return once if not play else play == "한 번"

    def cuts(self, old: pack.Clip, new: pack.Clip) -> bool:
        """인형이 드나드는 자리는 옅어지지 않고 눌렸다 펴지며 바뀐다 (인형의 `frames` 는 화면에 나온 그림이 아니다)."""
        got = old.key in self.f.poses or new.key in self.f.poses
        if got and new.key not in self.f.poses:
            self.pop_at = self.b.now()
        return got

    def count(self, what: str, now: float) -> None:
        self.times[what] = [t for t in self.times.get(what, ()) if now - t <= AGAIN_SEC] + [now]

    def size(self, k: float) -> tuple[float, float]:
        """떠 있는 몸의 폭과 높이 (px)."""
        b = self.b
        got = b.frames[b.fi % len(b.frames)] if b.frames else None
        if got is None or not hasattr(got, "reel"):
            return b.w * k, b.height * k
        w, h = got.reel.sizes[got.i]
        return w * k, h * k

    # ------------------------------------------------ 사실
    def facts(self, when: str) -> Facts:
        b, now = self.b, self.b.now()
        tap = when == "누름"

        def get(k):
            if k == "자리":
                return self.place
            if k == "번":
                return self.taps if tap else max(1, len([t for t in self.times.get(when, ()) if now - t <= AGAIN_SEC])
                                                 + (when != self.state and when in pack.MOTIONS))
            if k == "같은 자리":
                return self.same
            if k == "간격":
                return self.gap
            if k == "단계":
                return self.stage
            if k == "마음":
                return self.heart.at(now)
            if k == "초":
                return now - self.since if when == self.state else self.lasted if when in cf.EVENTS else 0.0
            if k == "멈춘 초":
                return now - self.moved
            if k == "빠르기":
                return self.speed
            if k == "방향":
                return self.way
            if k == "결":
                return self.grain
            if k == "튕김":
                return (b._toss or {}).get("hits", 0)
            if k == "높이":
                return self.fell
            if k == "사용량":
                return b._mood
            if k == "들림":
                return 1.0 if b.mode == "끌림" else 0.0
            if k == "삐짐":
                return self.pup.sulk if self.pup is not None else 0.0
            if k == "흔든 만큼":
                return self.pup.shaken if self.pup is not None else 0.0
            if k == "시각":
                return self.hour()
            return None
        return Facts(get)

    # ------------------------------------------------ 자리
    def sign(self) -> int:
        """화면 오른쪽이 그림의 앞(+1)인가 뒤(-1)인가."""
        return 1 if self.b.dir > 0 else -1

    def board(self, k: float = 1.0) -> tuple[float, float, float]:
        """지금 그림의 판 크기 (px) 와 몸 가운데(0~1)."""
        b = self.b
        w, h, mid = self.f.shape.get(b.clip.key if b.clip else "", (0, 0, 0.5))
        img = b.frames[b.fi % len(b.frames)] if b.frames else None
        if not w or not self.f.base:
            return (float(b.w if img is not None else b.height) * k, float(b.height) * k, 0.5)
        s = b.height * k / self.f.base
        return w * s, h * s, mid

    def place_at(self, dx: float, up: float, k: float = 1.0) -> str:
        """발에서 옆으로 `dx`(화면), 위로 `up` 떨어진 곳이 몸의 어디인가."""
        if self.doll:
            s = self.scale(k)
            dx -= 0 if self.b._carry is not None else self._aside()
            return self.pup.touch(dx / s, -up / s, self.sign(), self.f.places, self._cells()[self.b._carry is not None])
        w, h, mid = self.board(k)
        key = self.b.clip.key if self.b.clip else ""
        name = pack.os.path.splitext(pack.os.path.basename(key))[0]
        return self.f.place(mid + self.sign() * dx / max(1.0, w), 1.0 - up / max(1.0, h), name, self.b.motion)

    def touch(self, x, y) -> None:
        """캔버스 (x, y) 를 눌렀다."""
        b = self.b
        if x is not None and y is not None:
            self.place = self.place_at(x - b.x, b.y1 + b.y - y)
            self.side = x - b.x

    side = 0.0

    # ------------------------------------------------ 누르기
    def tap(self, now: float, stage: int, taps: int) -> bool:
        """누름을 정한다. 맞는 줄이 있어 틀었으면 참 (없으면 원래 놀람·짜증·화남)."""
        b = self.b
        self.gap = now - self.tap_at
        self.same = self.same + 1 if taps > 1 and self.place == self.tap_place else 1
        self.taps, self.stage, self.tap_place, self.tap_at = taps, stage, self.place, now
        self.heart.add(TAP_FEEL[min(stage, 2)], now)
        self.met = now
        half = max(1.0, b.w / 2)
        self.push.v += -max(-1.0, min(1.0, self.side / half)) * SHOVE_HZ * math.tau * 0.9
        if self.pup is not None and self.doll and self.pup.m.bodies[self.pup.pose["몸"]]["차례"]:
            self.pup.kick({"쏠림": 30, "눌림": 10, "말랑": -0.8})       # 걷다가 건드리면 앞으로 휘청 멈춘다
        if self.pup is not None:        # 누른 쪽 반대로 조금 쏠린다
            self.pup.v["쏠림"].s -= max(-1.0, min(1.0, self.side / half)) * self.sign() * 9
        got = None if self.off() else self.f.pick("누름", self.facts("누름"), b.clip.key if b.clip else "")
        if got is None:
            return False
        shot, key = got
        clip = self._found(got)
        same = b.clip is not None and b.clip.key == key and b.busy
        b._play_clip(("놀람", "짜증", "화남")[min(stage, 2)], clip, busy=True, restart=True, once=True)
        if same and shot.again and shot.again < len(b.frames) and not shot.grid:
            b.fi = shot.again       # 거듭 누르면 준비 동작은 건너뛴다
            b.left_ms = b.frames[b.fi][1]
        return True

    def doze(self, now: float) -> bool:
        """자는 중에 눌렸다. 자면서 뒤척이고 말면 참, 거듭 눌러 깰 때면 거짓."""
        if len([t for t in self.times.get("잠결", ()) if now - t <= AGAIN_SEC]) >= DOZE_TAPS:
            self.times.pop("잠결")
            return False
        return self.flash("잠결", 0.0)

    # ------------------------------------------------ 커서
    def dizzy(self) -> bool:
        """맴도는 커서를 보느라 어지러운 중인가 (그동안은 몸을 안 돌린다)."""
        return self.b.now() < self.flash_end and self.shot is not None and self.shot.when == "맴돎"

    def saw(self, now: float, dx: float, dy: float) -> None:
        """커서가 몸 가운데에서 (dx, dy) 에 있다. 휙 스치거나 둘레를 맴돌면 그 그림을 튼다."""
        (was, ox, oy), self.cursor = self.cursor, (now, dx, dy)
        gap, b = now - was, self.b
        if not 0 < gap <= 0.15 or b.held or self.sulking or b.mode not in ("", "봄") or b.motion not in IDLE or self.playing:
            self.round, self.swing[0], self.swing[4], self.stare = 0.0, None, 0, None
            if not self.playing:
                self.chase_at = None
            return
        if self._games(now, dx, dy):
            return
        far, step = math.hypot(dx, dy), math.hypot(dx - ox, dy - oy)
        if ROUND_NEAR < far <= EYE_REACH and math.hypot(ox, oy) > ROUND_NEAR:
            turn = math.degrees(math.atan2(ox * dy - oy * dx, ox * dx + oy * dy))
            if step > 1:
                self.round = self.round + turn if self.round * turn >= 0 else turn
                self.round_at = now
            elif now - self.round_at > 0.6:
                self.round = 0.0
        else:
            self.round = 0.0
        if abs(self.round) >= ROUND_FULL and self.flash("맴돎"):
            self.round = math.copysign(ROUND_FULL - 180, self.round)    # 계속 돌면 이어서 튼다
            self.chase_at = now
        elif b.motion == "서기" and step / gap >= PASS_SPEED and not self.swing[4] \
                and now - self.flashed.get("사냥", -99.0) > HUNT_REST:
            q = max(0.0, min(1.0, -(ox * (dx - ox) + oy * (dy - oy)) / (step * step)))
            if math.hypot(ox + (dx - ox) * q, oy + (dy - oy) * q) <= b.height * 0.7:
                self.flash("지나감", PASS_GAP)

    # ------------------------------------------------ 커서로 거는 놀이
    @property
    def playing(self) -> bool:
        """사냥이나 눈싸움처럼 끝까지 보여 줄 놀이를 하는 중인가."""
        return self.b.now() < self.game_end and self.b.clip is not None and self.b.clip.key in self.game

    @property
    def staring(self) -> bool:
        """곧 눈싸움이 될 커서인가 (그동안은 쳐다보기로 안 넘어간다)."""
        return self.stare is not None and not self.stared

    def _games(self, now: float, dx: float, dy: float) -> bool:
        """커서가 몸 가운데에서 (dx, dy). 놀이를 시작했으면 참."""
        b, p = self.b, self.pup
        if p is None or not self.doll or b._carry is not None or not self.bare():
            self.stare, self.chase_at, self.swing[4] = None, None, 0
            return False
        if self.chase_at is not None:       # 맴돌던 커서가 멈췄거나 갔다: 어지러운 그림이 끝나면 제 꼬리를 쫓는다
            if now - self.round_at > CHASE_LATE:
                self.chase_at = None
            elif now - self.round_at > CHASE_WAIT and now >= self.flash_end:
                self.chase_at = None
                return self._chase()
        s = self.scale()
        if math.hypot(dx, dy) > HUNT_NEAR * s + b.height:
            self.stare, self.stared, self.swing[0], self.swing[4] = None, False, None, 0
            return False
        sign = self.sign()
        x, y = (dx - self._aside()) / s, (dy - b.height / 2) / s
        spot = p.zone(x, y, sign, self.f.places)
        hx, hy = cp.at(p.frame(sign), *p.cell()["머리"][:2])
        return self._stare(now, dx, dy, spot) or self._hunt(now, x, math.hypot(x - hx, y - hy) < HUNT_NEAR, bool(spot))

    def _stare(self, now: float, dx: float, dy: float, spot: str) -> bool:
        """얼굴 위에 커서를 가만히 두면 눈을 안 깜빡이고 버틴다. 한 번 하면 커서가 얼굴에서 비킬 때까지 다시 안 한다."""
        if spot != "얼굴":
            self.stare, self.stared = None, False
            return False
        if self.stared or now - self.flashed.get("눈싸움", -999.0) < STARE_GAP or self.b.motion != "서기" or self.b.mode \
                or now - self.met > STARE_MET or self.pup.sulk > 0 or "눈싸움" not in self.f.shots:
            self.stare = None
            return False
        if self.stare is None or math.hypot(dx - self.stare[1], dy - self.stare[2]) > STARE_STILL:
            self.stare = now, dx, dy
        if now - self.stare[0] < STARE_SEC:
            return False
        self.stare, self.stared = None, True
        return self.play("눈싸움")

    def _hunt(self, now: float, x: float, near: bool, on: bool) -> bool:
        """몸 곁에서 커서를 좁게 좌우로 흔들면 씰룩이다 덮친다."""
        was, way, turn, turned, n = self.swing
        if not near:
            n = 0
        elif not on and was is not None and abs(x - was) > 3:
            to = 1 if x > was else -1
            if to != way:
                n = n + 1 if HUNT_WIDE[0] <= abs(was - turn) <= HUNT_WIDE[1] and now - turned < HUNT_TURN else 0
                way, turn, turned = to, was, now
        self.swing = [x, way, turn, turned, n]
        if n < HUNT_TURNS or self.dizzy() or self.chase_at is not None or now - self.flashed.get("사냥", -99.0) <= HUNT_GAP:
            return False
        self.swing[4] = 0
        return self.play("사냥", look=True)

    def play(self, when: str, look: bool = False) -> bool:
        """놀이 하나를 끝까지 튼다. `look` 이면 커서 쪽으로 돌아선다."""
        b, now = self.b, self.b.now()
        got = self.f.pick(when, self.facts(when))
        if got is None:
            return False
        b._end_look()
        b.target = b._walk_clip = None
        b._push_next = False
        if look and abs(self.cursor[1]) > 1:
            b._face(1 if self.cursor[1] > 0 else -1)
        self.count(when, now)
        self.flashed[when] = now
        if when == "사냥":
            self.met = now
        self._found(got)
        self.once("서기", got[1])
        self.game, key = [], got[1]
        while key and key not in self.game:
            self.game.append(key)
            key = self.f.pose(self.f.poses[key].get("다음", ""))
        self.game_end = b.until
        return True

    def _chase(self) -> bool:
        """제 꼬리를 쫓아 제자리에서 돌다가 어질하게 풀린다."""
        b, p = self.b, self.pup
        if p.sulk > 0 or self.f.model.ball is None or b.motion not in IDLE:
            return False
        b._end_look()
        b._play_clip("공", cf.clip_of(self.f.still), 3600, busy=True, restart=True)
        p.chase_on()
        self.met = b.now()
        b.mode, b.target, b._ret = "공", None, None
        b.y = b.vy = 0.0
        return True

    def freed(self, left: float, shown) -> None:
        """한도가 풀렸다. `left` 초 안에 사람이 있고 틈이 날 때 한 번 기뻐한다."""
        self.freed_till, self.freed_shown = self.b.now() + left, shown

    def _here(self, now: float) -> bool:
        """사람이 바를 볼 수 있나: 요즘 진짜 입력이 있었고, 잠금 화면도 전체 화면 창 뒤도 아니다."""
        if now >= self.here[0]:
            self.here[0] = now + HERE_EVERY
            if self.b.fun is not None and self.b.fun.behind or not wins.at_desk(HERE_SEC):
                self.here[1] = None
            elif self.here[1] is None:
                self.here[1] = now
        return self.here[1] is not None and now - self.here[1] >= HERE_WAIT

    def _joy(self, now: float) -> bool:
        b = self.b
        if now >= self.freed_till:
            self.freed_till = 0.0
            return False
        here = self._here(now)
        if not here or b.mode or b._mood in ("잠", "오류") or b._carry is not None or b._interacting() or b.motion == "잠" \
                or now < self.flash_end or self.playing or self.pup is not None and not self.f.model.ready:
            return False
        if b.busy and b.motion in ("점프", "인사", "깸") and now < b.until:    # 돌아온 사람을 반기는 중: 마친 뒤에 잇는다
            return False
        self.freed_till = 0.0
        self.freed_shown()
        if "한도풀림" in self.f.shots and self.bare() and self.play("한도풀림"):
            return True
        b.celebrate()       # 그 자세가 없거나 차림이 있다
        return True

    # ------------------------------------------------ 늘이기
    def can_pull(self) -> bool:
        return self.doll and self.f.model.pulls and self.b.motion == "눌림" and self.bare()

    def bare(self) -> bool:
        """맨몸에 빈손인가: 차림이나 든 물건은 늘어나고 구르는 몸을 못 따라온다."""
        return not self.off() and not (self.b.fun is not None and self.b.fun.state.held)

    def pull_on(self, x: float, y: float) -> None:
        b, p = self.b, self.pup
        if b.now() - self.pulled > AGAIN_SEC:
            p.pulls = 0
        self.pulled = b.now()
        b._play_clip("늘임", cf.clip_of(self.f.still), 3600, busy=True, restart=True)
        p.pull_on()
        self.pull_at = b._grab_from     # 끌기 시작한 데서 재면 바 아래까지 남은 자리가 모자라 덜 눌린다
        self.hand = self.hand_was = x, y

    def pull_off(self) -> None:
        self.hand = None
        self.pup.pull_off()

    def pull_done(self) -> None:
        """다 돌아왔다. 두 번째 늘어난 뒤에는 제 몸을 본다."""
        b, key = self.b, self.f.pose(cf.SEE_SELF)
        if self.pup.pulls == 2 and key:
            self.once("서기", key)
        else:
            b._play("서기", 1.2)

    def once(self, motion: str, key: str) -> None:
        """자세 하나를 「다음」까지 다 보이게 튼다."""
        sec, k, n = 0.0, key, 0
        while k and n < 5:
            pose = self.f.poses[k]
            sec, k, n = sec + pose["길이"], self.f.pose(pose.get("다음", "")), n + 1
        self.b._play_clip(motion, cf.clip_of(key), sec, busy=True, restart=True, once=True)
        self.chain_end = self.b.until

    # ------------------------------------------------ 등 돌림
    @property
    def sulking(self) -> bool:
        """삐져서 등을 돌리고 앉아 있나."""
        b = self.b
        return self.pup is not None and b.motion == "서기" and b.clip is not None and b.clip.key == self.f.pose(cf.TURNED) != ""

    def sulks(self) -> bool:
        """평소 동작을 고를 때: 크게 삐졌으면 등을 돌리고 앉아 있고, 풀리면 돌아본다. 그랬으면 참."""
        key = self.f.pose(cf.TURNED) if self.pup is not None and self.f.model.ready and self.bare() else ""
        if not key:
            return False
        b = self.b
        if self.pup.sulk > cp.SULKY:
            if not self.sulking:
                b._play_clip("서기", cf.clip_of(key), 1.0, busy=True)
                self.back = True
            b.until = b.now() + 0.5
            return True
        if self.back:
            self.back = False
            peek = self.f.pose(cf.PEEK)
            if peek:
                self.once("서기", peek)
                return True
        return False

    # ------------------------------------------------ 공
    def ball_on(self, spins: int) -> bool:
        """휠을 `spins` 번 굴렸다. 공이 되면 참."""
        if spins < BALL_FROM or self.pup is None or not self.f.model.ready or self.f.model.ball is None or not self.bare():
            return False
        self.b._play_clip("공", cf.clip_of(self.f.still), 3600, busy=True, restart=True)
        self.pup.ball_on()
        self.met = self.b.now()
        return True

    def ball_tick(self, now: float) -> None:
        """구른 만큼 옮기고, 결대로 쓰다듬으면 재운다. 풀릴 때면 `Buddy` 를 평소로 돌린다."""
        b, g = self.b, self.pup.ball
        lo, hi = b._bounds()
        go, g["간"] = 0.0 if g.get("제자리") else g["간"] * self.scale() * self.sign(), 0.0
        if hi - lo >= 4:        # 좁으면 제자리에서 구른다
            x = b.x + go
            b.x = min(max(x, lo), hi)
            if (x - b.x) * go > 0:
                self.pup.ball_hit(self.sign() if x < lo else -self.sign())
        at = b._cursor()
        if at is not None:
            self.grain = ""
            self.rub(*at, now, False)
            if self.grain == "결대로":
                self.pup.ball_nap()
        if g["풀림"]:
            self.ball_off()

    def ball_off(self) -> None:
        b, key = self.b, self.f.pose(cf.UNROLL)
        self.pup.ball = None
        b.mode, b.busy, b.until = "", False, 0
        b._then_home = abs(b.x - b.home_x) > 2
        if key:
            self.once("빙글", key)
        self.pup.kick({"말랑": 1.4, "눌림": 8})

    # ------------------------------------------------ 순간
    def flash(self, when: str, gap: float = FLASH_GAP) -> bool:
        """순간 그림 하나를 튼다. 끝나면 `tick` 이 상태의 그림으로 돌린다."""
        b, now = self.b, self.b.now()
        self.count(when, now)
        self.lasted = now - self.since
        if now - self.flashed.get(when, -99.0) < gap or self.off():
            return False
        got = self.f.pick(when, self.facts(when))
        if got is None:
            return False
        until, busy = b.until, b.busy
        b._play_clip(b.motion, self._found(got), busy=True, restart=True, once=True)
        b.until, b.busy = until, busy
        self.flashed[when], self.flash_end = now, now + max(0.12, b._cycle())
        return True

    def after(self, when: str, motion: str = "") -> float:
        """일이 끝난 자리에서 한 번 트는 그림(눌림뗌·놓임·돌아옴·떠남). 튼 길이(초), 없으면 0."""
        b = self.b
        self.count(when, b.now())
        self.lasted = b.now() - self.since
        if self.off():
            return 0.0
        then = self.f.poses.get(b.clip.key, {}).get("다음", "") if when == "떠남" and self.doll else ""
        if self.f.pose(then):       # 문지르던 자세가 스스로 잇는 것 (거꾸로 → 부르르 털기)
            self.once(motion or "서기", self.f.pose(then))
            return b.until - b.now()
        got = self.f.pick(when, self.facts(when))
        if got is None:
            return 0.0
        b._play_clip(motion or b.motion or "서기", self._found(got), 1.0, busy=True, restart=True, once=True)
        sec = max(0.3, b._cycle())
        b.until = b.now() + sec
        return sec

    # ------------------------------------------------ 끌기
    def grabbed(self, x, y) -> None:
        """잡아끌기 시작했다. 손은 캔버스 (x, y), 발에서 잰 잡은 자리는 `_grab_off`."""
        b = self.b
        ox, oy = b._grab_off
        self.place = self.place_at(-ox, oy, b._k if b._carry is not None else 1.0)
        self.hand, self.grab_at, self.grab_from, self.grip = (x, y), b.now(), (ox, oy), None
        self.speeds, self.turned, self.moved = [], -99.0, b.now()
        self.met = b.now()
        self.grain = ""
        self.sway.at = None
        if self.pup is not None:
            self.pup.grab(x, y)
            self.hand_was = x, y

    def hold_off(self, now: float) -> tuple[float, float]:
        """손에서 발까지: 처음 잡은 자리에서 그림의 「잡는 점」으로 옮겨 간다."""
        doll = self.doll and self.pup.hangs
        g = self.pup.grip if doll else self.shot.grip if self.shot is not None else None
        if g != self.grip:      # 쥐는 자리가 다른 그림으로 바뀌었다: 거기서부터 옮겨 간다 (툭 튀지 않게)
            self.grip, self.grab_at, self.grab_from = g, now, self.b._grab_off
        if g is None:
            return self.b._grab_off
        if doll:
            s = self.scale(self.b._k)
            want = -self.sign() * g[0] * s, -g[1] * s
        else:
            w, h, mid = self.board(self.b._k)
            want = -self.sign() * (g[0] - mid) * w, (1.0 - g[1]) * h
        p = min(1.0, max(0.0, (now - self.grab_at) / GRIP_SEC))
        p = p * p * (3 - 2 * p)
        off = tuple(a + (c - a) * p for a, c in zip(self.grab_from, want))
        self.b._grab_off = off
        return off

    def dropped(self) -> bool:
        """손을 놓았다. 손이 바 위에 있었으면 참 (매달린 발이 바 아래로 내려가 있어도 바에 놓은 것이다)."""
        at, self.hand, self.sway.at, self.way = self.hand, None, None, ""
        on_bar = at is not None and carry.inside(self.b.c, *at)
        if self.pup is not None:
            self.pup.let_go()
            if on_bar:
                self.pup.air = (0.0, SET_DOWN)
                self.pup.land()
        return on_bar

    def set_down(self) -> bool:
        """바 위에 살며시 놓았다."""
        return self.after("놓임", "서기") > 0

    def bounced(self, when: str) -> None:
        t = self.b._toss
        t["hits"] = t.get("hits", 0) + 1
        if self.pup is not None:        # 벽에서는 튕겨 나온 쪽으로 휘고 바닥에서는 눌린다
            self.pup.air, self.pup.due = (t["vx"] * self.sign(), t["vy"]), self._due(t)
            if when == "바닥튕김":
                self.pup.hit_floor(abs(t["vy"]) / 0.5)
            else:
                self.pup.hit_wall(t["vx"] * self.sign())
        self.flash(when, 0.0)

    @staticmethod
    def _due(t: dict) -> float:
        """지금 빠르기로 바닥에 닿을 때까지의 초."""
        g, slow = GRAVITY[t["drop"]], 1.0 if t["flail"] or t["drop"] else SLOW
        return (-t["vy"] + math.sqrt(t["vy"] ** 2 + 2 * g * max(0.0, t["floor"] - t["y"]))) / g / slow

    def launch(self) -> None:
        """던져지거나 떨어지기 시작했다 (`_toss` 를 막 만들었다). 몸이 지금 자리와 각에서 이어져 난다."""
        b, p, t = self.b, self.pup, self.b._toss
        p.due = self._due(t)
        p.launch(t["vx"] * self.sign(), t["vy"], t["flail"])
        s = self.scale(b._k)        # 어긋난 만큼은 나는 자리를 옮겨 메운다 (바닥 밑으로 가는 것은 몸이 메운다)
        dx, dy = p.slip[0] * self.sign() * s, min(p.slip[1] * s, max(0.0, t["floor"] - t["y"]))
        t["x"], t["y"] = t["x"] + dx, t["y"] + dy
        p.slip = p.slip[0] - dx * self.sign() / s, p.slip[1] - dy / s
        b._carry.move(t["x"], t["y"])

    @property
    def tumbles(self) -> bool:
        """날 때 몸이 도는 인형인가."""
        return self.pup is not None and self.f.model.ready and self.bare() and "날아감" in self.f.shots

    def flop(self, motion: str, sec: float) -> bool:
        """엎어져 있는다. 그 자세가 있으면 참."""
        key = self.f.pose("엎어짐")
        if not key or not self.tumbles:
            return False
        self.b._play_clip(motion, cf.clip_of(key), sec, busy=True, restart=True, once=True)
        return True

    def rise(self, motion: str) -> float:
        """엎어졌다 일어난다. 걸리는 초."""
        key = self.f.pose("일어남")
        if not key:
            return 0.0
        self.once(motion, key)
        return self.f.poses[key]["길이"]

    # ------------------------------------------------ 창 위에서 쉬기
    def rest(self) -> bool:
        """창 위에 앉혔다: 걸터앉았다가 엎드리고, 졸다가 자고, 기지개를 켜고 내려온다. 그런 몸이 없으면 거짓."""
        b = self.b
        self.nap = None
        if not self.tumbles or not all(self.f.pose("창" + n) for n in ("엎드림", "졸음", "잠", "깸", "기지개")):
            return False
        now = b.now()
        self.nap = {"때": "앉음", "다음": now + LIE_SEC, "끝": now + REST_SEC, "기분": b._mood, "볼 때": now + SEEN_EVERY, "가림": 0, "갈": False}
        return True

    def _lie(self, stage: str, sec: float) -> None:
        self.nap["때"], self.nap["다음"] = stage, self.b.now() + sec
        self.pup.chin = stage != "기지개"
        self.b._play_clip("앉기", cf.clip_of(self.f.pose("창" + stage)), 3600, busy=True, restart=True)

    @property
    def asleep(self) -> bool:
        return self.nap is not None and self.nap["때"] in ("졸음", "잠")

    def _wake_out(self, leave: bool) -> None:
        """자다 깬다. `leave` 면 깬 뒤 내려온다."""
        self.nap["갈"] = leave
        self._lie("깸", self.f.poses[self.f.pose("창깸")]["길이"])

    def resting(self, now: float) -> str:
        """창 위에서 쉬는 한 틱 → "" 그대로 · "내려옴" 제 발로 · "떨어짐" 앉은 데가 안 보인다."""
        b, n = self.b, self.nap
        if now >= n["볼 때"]:
            n["볼 때"] = now + SEEN_EVERY
            n["가림"] = n["가림"] + 1 if wins.covered(b._perch["hwnd"], b._carry.at[0], b._perch["rect"][1] + 6) else 0
            if n["가림"] >= SEEN_MISS:
                return "떨어짐"
        if not n["갈"] and (b._mood == "오류" != n["기분"] or now < self.freed_till and self._here(now)):       # 알릴 것이 생겼다: 바로 가서 보인다
            if not self.asleep:
                return "내려옴"
            self._wake_out(True)
        n["기분"] = b._mood
        if now < n["다음"]:
            return ""
        stage, long = n["때"], lambda name: self.f.poses[self.f.pose("창" + name)]["길이"]
        if stage == "기지개" or stage == "깸" and n["갈"]:
            return "내려옴"
        if now >= n["끝"]:
            self._lie("기지개", long("기지개"))
        elif stage in ("앉음", "깸"):
            self._lie("엎드림", min(NAP_SEC, n["끝"] - now))
        elif stage == "엎드림":
            self._lie("졸음", long("졸음"))
        else:
            self._lie("잠", n["끝"] - now)
        return ""

    def startle(self) -> None:
        """자다가 떨어진다: 놀라 버둥댄다."""
        p = self.pup
        p.mien = "놀람", 0.6
        p.kick({"귀": -320})
        if p.fall is not None:
            p.fall["버둥"] = 1.0

    def poked_out(self) -> bool:
        """창 위에 앉은 채 눌렸다. 받아 줄 그림이 있으면 참 (없으면 내려온다)."""
        if self.asleep:
            self._wake_out(False)
            return True
        ox, oy = self.b._grab_off
        self.place = self.place_at(-ox, oy, self.b._k)
        return self.flash("앉아서누름", 0.0)

    def dragged(self, x: float, y: float) -> None:
        self.hand = x, y

    def _drag_tick(self, now: float, dt: float) -> None:
        b = self.b
        self.sway.feed(*self.hand, dt)
        vx, vy = self.sway.vx, self.sway.vy
        self.speed += (math.hypot(vx, vy) - self.speed) * min(1.0, dt / 0.12)
        if math.hypot(vx, vy) > MOVING:
            self.moved = now
        self.way = self._way(vx, vy)
        self.speeds = [s for s in self.speeds if now - s[0] <= STOP_SPAN] + [(now, vx, vy)]
        if b._stage == 0 and len(self.speeds) > 1:
            top = max(math.hypot(a, c) for _, a, c in self.speeds)
            before = max(self.speeds[:-1], key=lambda s: abs(s[1]))[1]
            if vx * before < 0 and min(abs(vx), abs(before)) >= TURN_FAST:
                alone = now - self.turned > TURN_ALONE
                self.turned = now
                if alone:
                    self.flash("홱")
            elif top >= STOP_FAST and math.hypot(vx, vy) <= STOP_SLOW and now - self.turned > TURN_ALONE:
                self.flash("급멈춤")
        # 손이 가만히 있어도 잡는 점과 크기는 옮겨 간다: 발 자리를 다시 놓는다
        ox, oy = self.hold_off(now)
        x, y = self.hand
        b._held_at = (x + ox, y + oy)
        if b._carry is not None:
            b._carry.move(*carry.screen_of(b.c, *b._held_at))
        b._dirty = True

    def _way(self, vx: float, vy: float) -> str:
        if math.hypot(vx, vy) <= MOVING:
            return "멈춤"
        if abs(vx) >= abs(vy):
            return "앞" if vx * self.sign() > 0 else "뒤"
        return "아래" if vy > 0 else "위"

    # ------------------------------------------------ 커서
    def rub(self, px, py, cx, cy, now: float, rubbed: bool) -> bool:
        """커서로 몸을 쓸었나 (결대로·거꾸로·비빔). 새로 쓰다듬기로 볼 만하면 참. `rubbed` 는 좌우로 비볐나."""
        b = self.b
        over = abs(px - cx) <= b.w / 2 + 3 and abs(py - cy) <= b.height / 2 + 3
        fx = 0.5 + self.sign() * (px - cx) / max(1.0, b.w) if over else None
        self.looks(px, py, cx, cy, max(0.0, now - self.last))
        got = self.stroke.feed(fx, now) or ("비빔" if rubbed else "")
        if over:
            at = self.place_at(px - cx, b.height / 2 - (py - cy))
            self.over = [o for o in self.over if now - o[0] <= OVER_SEC] + [(now, at)]
            seen = [p for _, p in self.over]
            if self.place not in seen or seen.count(at) > seen.count(self.place):   # 스치기만 한 자리로는 안 바뀐다
                self.place = max(seen, key=seen.count)
        if got:
            self.grain = got
            self.heart.add(FEEL[got], now)
        return rubbed or got in ("결대로", "거꾸로")

    def looks(self, px, py, cx, cy, dt: float) -> None:
        """시선: 커서 쪽 (앞뒤, 위아래) -1~1."""
        want = (self.sign() * (px - cx) / GAZE_REACH * 2, (py - cy) / GAZE_REACH * 2)
        k = min(1.0, dt / GAZE_SEC)
        for i, v in enumerate(want):
            self.gaze[i] += (max(-1.0, min(1.0, v)) - self.gaze[i]) * k

    # ------------------------------------------------ 틱
    def tick(self, now: float) -> bool:
        """`_step` 이 끝날 때마다. 그릴 게 바뀌었으면 참."""
        b, dt = self.b, max(0.0, now - self.last)
        self.last = now
        dirty = False
        if b.mode == "끌림" and self.hand is not None:
            self._drag_tick(now, dt)
            dirty = True
        elif not self.sway.still():
            self.sway.feed(None, None, dt)
            dirty = True
        if not self.push.still():
            self.push.step(0.0, min(dt, 0.02))
            self.push.step(0.0, min(max(0.0, dt - 0.02), 0.02))
            dirty = True
        elif self.push.x:
            self.push.reset()
            dirty = True
        if now - self.pop_at < POP_SEC + 0.05:
            dirty = True
        if b._toss is not None:
            self.way = "위" if b._toss["vy"] < 0 else "아래"
        if self.freed_till:
            dirty = self._joy(now) or dirty
        if self.game_end and now >= self.game_end:      # 놀이가 끝났다: 앉은 자세로
            ours = b.clip is not None and b.clip.key in self.game
            self.game, self.game_end = (), 0.0
            dirty = ours and self._back() or dirty
        dirty = self._settle(now) or dirty
        if self.pup is not None:
            dirty = self._doll_tick(now) or dirty
        return self._grid(now) or dirty

    def _settle(self, now: float) -> bool:
        """한 번짜리가 끝났으면 다음 그림으로, 이어지는 상태면 지금 맞는 그림으로."""
        b = self.b
        if self.off() or not b.frames:
            return False
        if self.nap is not None:
            if b.mode == "앉음":
                return False
            self.nap, self.pup.chin = None, False
        if self.flash_end:
            if now < self.flash_end:
                return False
            self.flash_end = 0.0
            return self._back()
        pose = self.f.poses.get(b.clip.key) if self.pup is not None and b.clip is not None else None
        if pose is not None:
            then = self.f.pose(pose.get("다음", ""))
            if then and not pose["되풀이"] and now < self.chain_end and now - self.shot_at >= pose["길이"]:
                end = self.chain_end
                self._swap(cf.clip_of(then), once=True, pop=False)
                self.chain_end = end
                return True
            then = self.f.pose(pose.get("풀리면", ""))
            if then and self.pup.sulk < cp.SULKY:       # 달래서 풀렸다: 돌아본 뒤 하던 일로
                self.back = False
                self._swap(cf.clip_of(then), once=True, pop=False)
                self.flash_end = now + self.f.poses[then]["길이"]
                return True
        if self.sulking or now < self.chain_end and b._once:
            return False
        shot = self.shot
        if shot is not None and shot.next and b.clip is not None and b.clip.key in shot.keys and b._once \
                and b.fi == len(b.frames) - 1 and b.left_ms <= 0:
            self._swap(cf.clip_of(shot.next), once=False, pop=False)
            return True
        if b.motion not in LIVE or b.motion not in self.f.shots or now - self.shot_at < DWELL or b.mode == "놀이" \
                or self._on_bar(b.motion):
            return False
        key = b.clip.key if b.clip else ""
        if shot is not None and (key == shot.next or shot.when not in (b.motion,)):
            return False        # 끝 그림에 머문다 · 누름이나 일 끝의 그림을 트는 중
        got = self.f.pick(b.motion, self.facts(b.motion), key)
        if got is None:         # 맞던 조건이 지나갔다: 원래 그림으로
            return shot is not None and self._back()
        if got[1] == key:
            return False
        if b._reels is not None and not b._reels.ready(*b._reel(cf.clip_of(got[1]), b._want_k()
                                                                 if b._carry is not None else 1.0)):
            return False        # 풀리는 동안은 지금 그림 그대로 (틱을 멈추지 않는다)
        self._swap(self._found(got), once=False)
        return True

    def _back(self) -> bool:
        """순간 그림이 끝났다: 그 상태의 그림으로."""
        b = self.b
        clip = b._pick(b.motion, stable=True)
        if clip is None:
            return False
        self._swap(clip, once=False)
        return True

    def _swap(self, clip, once: bool, pop: bool = True) -> None:
        b = self.b
        until, busy = b.until, b.busy
        b._play_clip(b.motion, clip, busy=busy, restart=True, once=once)
        b.until, b.busy = until, busy
        if not pop:
            self.pop_at = -99.0

    def on_grid(self) -> bool:
        return self.shot is not None and bool(self.shot.grid) and self.b.clip is not None \
            and self.b.clip.key in self.shot.keys

    def _grid(self, now: float) -> bool:
        """격자 그림이면 값으로 장을 고른다."""
        b = self.b
        if not self.on_grid() or not b.frames:
            return False
        s, i = self.sign(), 0
        rest = 0.0 if self.sway.b.v or self.speed > MOVING else 1.0
        idle = 0.30 * math.sin(now * 2.6) * max(rest, 1.0 - min(1.0, abs(self.sway.t.x) * 4))
        vals = {"몸": self.sway.body * s, "꼬리": self.sway.tail * s + idle,
                "시선가로": self.gaze[0], "시선세로": self.gaze[1],
                "오르내림": max(-1.0, min(1.0, b._toss["vy"] / 900)) if b._toss else 0.0,
                "눌림": min(1.0, (now - self.since) / 1.0)}
        for axis, n in self.shot.grid:
            at = self.cell[axis] = cf.step_of(vals[axis], cf.AXES[axis], n, self.cell.get(axis))
            i = i * n + at
        i = min(i, len(b.frames) - 1)
        if i == b.fi:
            return False
        b.fi = i
        return True

    # ------------------------------------------------ 그리기
    def _bend(self, now: float) -> tuple[float, float, float]:
        """(시계 방향 도, 가로 배, 세로 배). 아무 일 없으면 (0, 1, 1)."""
        b, f = self.b, self.f
        angle, long = 0.0, 0.0
        if not self.sway.still():
            angle -= self.sway.body * f.tilt
            long += self.sway.long * f.stretch
        if b._carry is None and self.push.x:
            angle += max(-1.0, min(1.0, self.push.x)) * SHOVE_TILT
        p = (now - self.pop_at) / POP_SEC
        if 0 <= p < 1:
            long -= POP * (1 - p) ** 2
        if b._carry is None:
            long = min(0.0, long)       # 바 안에서는 바 높이를 안 넘는다
        return round(angle * 2) / 2, 1 - round(long * 50) / 50 * 0.6, 1 + round(long * 50) / 50

    def image(self, big: float, k: float):
        """지금 보일 그림과 발 자리에서 옮길 만큼 (그림, dx, dy). 기울거나 눌리지 않았으면 None(원래 길)."""
        b = self.b
        if self.doll:
            return self._doll_image(k)
        angle, sx, sy = self._bend(b.now())
        dx = round(max(-1.0, min(1.0, self.push.x)) * SHOVE_PX) if b._carry is None else 0
        if b.clip is None or (angle == 0 and sx == 1 and sy == 1):     # 지금 그림을 돌려 만든 장면(빙글·냠냠)은 안 기울인다
            return None if not dx else (False, dx, 0)
        out = b._carry is not None
        grip = self.shot.grip if out and self.shot is not None else None
        key = (b.clip.key, b._flip(), big, round(k, 2), b.fi, angle, sx, sy, grip, out)
        if self.bent[0] != key:
            from PIL import ImageTk

            im = b._raw_for(b.clip, b._flip(), big)[0][b.fi][0]
            z = k / big
            if out:     # 손이 쥔 점(없으면 등 위쪽)을 축으로
                px = -b._grab_off[0] if grip else 0.0
                py = min(im.height * z, b._grab_off[1]) if grip else im.height * z * 0.85
            else:
                px = py = 0.0
            pic, m = bend(im, angle, sx * z, sy * z, (im.width / 2 + px / z, im.height - py / z), z)
            self.bent = (key, (ImageTk.PhotoImage(carry.solid(pic) if out else pic, master=b.c), 0, m))
        img, x, y = self.bent[1]
        return img, x + dx, y


def bend(im, angle: float, sx: float, sy: float, pivot, z: float = 1.0):
    """그림을 `pivot`(그림 안 좌표)을 축으로 돌리고(시계 방향 도) 늘인다. `z` 는 안 늘었을 때의 배율. 낸 그림의 **아래 가운데에서 `m` 위**가
    원래 발 자리다: (그림, m)."""
    from PIL import Image

    w, h = im.size
    zw, zh = w * sx, h * sy
    a = math.radians(angle)
    co, si = math.cos(a), math.sin(a)
    m = math.ceil(max(zw, zh) * abs(si)) + 3
    # 축이 놓일 점: 늘인 뒤에도 축은 제자리 (늘기 전 크기의 자리)
    bw, bh = math.ceil(max(zw, w * z)) + 2 * m, math.ceil(max(zh, h * z)) + 2 * m
    cx = bw / 2 + (pivot[0] - w / 2) * z
    cy = bh - m - (h - pivot[1]) * z
    if pivot[1] >= h:       # 발이 축이다: 바닥에 붙어 눌린다
        cy = bh - m
    data = (co / sx, si / sx, pivot[0] - (co * cx + si * cy) / sx,
            -si / sy, co / sy, pivot[1] - (-si * cx + co * cy) / sy)
    return im.convert("RGBa").transform((bw, bh), Image.AFFINE, data, Image.BICUBIC).convert("RGBA"), m
