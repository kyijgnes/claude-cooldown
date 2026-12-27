"""
바 위 놀이 무대: 놀이 규칙(`cooldown_play`)이 정한 장면을 바 캐릭터(`buddy.Buddy`)로 튼다.

- 물건에 있었던 일(`things.Act`)과 캐릭터에게 한 일을 받아 `decide` 로 묻고, 걸음을 차례로 튼다.
  장면을 트는 동안과 바 위에 서 있는 동안 `Buddy.mode` 는 「놀이」 하나다.
- 사용자가 물건을 집으면 캐릭터가 바 위로 폴짝 올라오고, 할 일이 없으면 `PLAY_LEAVE` 뒤 내려간다.
  바 안에서 끝나는 장면(쳐다봄 · 옷장 갈아입기 · 때 됨)은 올라오지 않는다.
- ★ 그림은 걸음마다 하나다. 다음 그림이 아직 안 풀렸으면 지금 그림으로 기다린다(평소 그림이 안 낀다).
- 원래 반응(누르기 · 끌기 · 던지기)이 늘 이긴다: 장면을 접고(`stop`) 원래 길로 보낸다.
  끌었다 놓으면 늘 원래대로 뛰어 돌아온다(12-27 사용자). 우산을 쥐었거나 뜨는 차림일 때만 따로 내려온다.
- 차림은 꾹 누르거나(`strip`) 오래 손대지 않으면(`_alone`) 벗는다. 벗기 단추는 없다. 옷장에서는 입은 옷 자리를 누른다.
- 놀이 자료가 없는 캐릭터에는 이 무대가 아예 안 생긴다(`Buddy.open_play`).
좌표 `x`·`y` 는 화면 좌표의 발 가운데. 바 안에 있을 때는 `Buddy.x` 를 그대로 쓴다.
"""

from __future__ import annotations

import math
import os
import random
import tkinter as tk
from dataclasses import dataclass, field, replace

import cooldown_pack as pack
import cooldown_play as cp

from . import carry, wins
from . import rain as rn
from . import things as th

T = cp.TUNE
YARD_LEFT = 260         # 마당 왼쪽 끝: 제자리에서 이만큼

HOP_SEC, HOP_UP = 0.36, 22.0
HOP_NEAR = 80           # 이 안이면 폴짝 내려가고 멀면 뛰어 돌아간다
WAIT_SEC = 8.0          # 지금 못 받는 일은 이만큼 기다렸다 한다
WALK, RUN, HURRY, SOAR = 75.0, 185.0, 150.0, 70.0   # px/초
REACH = 8               # 물건에 이만큼 가까우면 닿은 것
CHASE_FAR, CHASE_NEAR = 40, 12
TO_MAX = 15.0
LIFT_UP, DRIFT_UP = 46.0, 70.0
CLOSET_EDGE = 24        # 오른쪽 끝에서 이만큼 안에 놓으면 옷장
LEFT_OUT = 90           # 바 왼쪽 끝에서 이만큼 바깥까지도 왼쪽 끝에 놓은 것
DRAWER_N = 6            # 서랍 한 번에 들어 있는 물건 (칸이 적으면 칸만큼)
CLOUD_SEC = 12.0        # 손에서 떠난 비구름이 비를 뿌리는 시간
CLOUD_UP = 26           # 캐릭터 머리 위로
LOST_HEAD = 0.6
SOFT = ("쳐다봄", "갸웃", "걷기", "뛰기", "올려다봄", "조름")  # 새 일이 오면 바로 넘어가는 걸음
NOW = "CLAUDE_COOLDOWN_PLAY_NOW"  # 시험할 때: 물건이 바로 생기고 옷장이 자주 나온다
FX_TAG = "play_fx"
WATER = "#6db7ee"
_keep: dict = {}        # (팩 폴더, 캐릭터) → 본체를 다시 지어도 이어지는 것


@dataclass
class Run:
    """트는 중인 장면 하나."""
    act: cp.Act
    scene: cp.Scene
    clips: list
    i: int = 0
    on: bool = False        # 지금 걸음의 그림이 나왔나
    t: float = 0.0          # 걸음을 시작한 지
    sec: float = 0.0
    wait: float = 0.0
    applied: bool = False
    later: list = field(default_factory=list)  # 걸음 끝에 없앨 물건 (손에 든 채 먹는 것)
    pinned: str = ""        # 이 걸음 동안 붙든 물건
    hidden: str = ""
    bring: str = ""         # 장면이 끝나면 발치에 놓을 것
    x0: float = 0.0
    way: int = 1

    @property
    def step(self) -> cp.Step:
        return self.scene.steps[self.i]


class Stage:
    def __init__(self, buddy, play: cp.Play, rng: random.Random | None = None):
        self.b, self.play = buddy, play
        self.rng = rng or random.Random()
        self.hurry = os.environ.get(NOW) == "1"
        self.bar = None             # 시험이 갈아 끼운다: () → (바 네모, 모니터 네모)
        self.things = th.Things(buddy.c, self.field, self.heard)
        self.things.clock = lambda: self.b.now()
        self.x = self.y = 0.0
        self.last = now = buddy.now()
        self.run: Run | None = None
        self.hop: dict | None = None
        self.reacting = False       # 누르기 반응(원래 그림)을 보이는 중
        self.wait: tuple | None = None   # (한 일, 언제까지)
        self.idle = 0.0
        self.gone = False           # 숨어서 안 보인다
        self.quiet: set = set()     # 다음 「놓임」을 흘려들을 물건
        self.touched: dict = {}
        self.closet_on = self.to_closet = self.near_closet = False
        self.behind = self.folded = self.closed = False
        self.cloud_t = self.off_head = 0.0
        self.stood = (None, None)
        self.sprites: list = []
        self.pics: dict = {}
        self.rain = rn.Rain(buddy.c, self.rng)
        self.pouring = False        # 팩의 비 그림이 내리는 중
        self.drip = 0.0
        self.said = 1
        self.ticks = 0
        self._box = (None, None)
        self.floor_at: tuple | None = None
        self.todo: list = []
        self.soon = 0               # `todo` 앞에서 이만큼은 창고가 차 있어도 푼다 (오래 안 본 것이 밀려난다)
        self.hold_strip = T.STRIP_HOLD
        self.strip_after = self._strip_time()
        self.tallest = play.tallest()
        kept = _keep.get((buddy.root, buddy.name))
        if kept:
            self.mem, state, self.wear, self.closet_at, self.alone, self.strip_after = kept
            self.state = replace(state, held="", rain=False, yard=())
        else:
            outfit = cp.outfit_get(buddy.name)
            self.state = cp.State(outfit=outfit if outfit in play.outfits() else "")
            stage = cp.note_get(buddy.name, "단계", "")
            if play.eaten(self.state.outfit, stage):
                self.state = replace(self.state, stage=stage)
            after = cp.note_get(buddy.name, "벗는 때", 0)
            if not self.hurry and T.STRIP_AFTER[0] <= after <= T.STRIP_AFTER[1]:
                self.strip_after = float(after)
            self.mem = cp.next_spawn(None, now, self.rng)
            self.wear, self.closet_at = 0.0, now
            self.alone = cp.alone_get(buddy.name) if self.state.outfit else 0.0   # 차림을 입은 채 손대지 않은 초
        self.alone_kept = self.alone
        self.had = False
        if self.hurry:
            self.mem = replace(self.mem, at=now + 1.5)
        w = play.wardrobe
        self.racks = bool(w and play.outfits())
        if self.racks:
            self.things.closet_art(w["닫힘"], w["열림"], w["키"], w.get("열림 키") or th.CLOSET_OPEN_KEY,
                                   w.get("서랍"), self._drawer)
        self._warm_all()

    # ================================================ 자리
    def field(self):
        b = self.b
        try:
            if self.bar is not None:
                bar, box = self.bar()
            else:
                if not b.c.winfo_viewable():
                    return None
                x, y = b.c.winfo_rootx(), b.c.winfo_rooty()
                bar = x, y, x + b.c.winfo_width(), y + b.c.winfo_height()
                if self._box[0] != bar or self.ticks % 50 == 0:
                    self._box = bar, wins.screen_box(b.c)
                box = self._box[1]
        except (tk.TclError, TypeError, ValueError):
            return None
        home = bar[0] + b.home_x
        right = bar[2]
        if self.racks:
            right = max(right, home + b.height / 2 + 6 + self.things.closet.pictures()[0].width)
        return th.field_of(bar, box, left=home - YARD_LEFT, right=right)

    def roof(self):
        """바 왼쪽 위 (화면)와 그 위에 자리가 있나. 바가 안 보이거나 전체 화면 뒤면 None."""
        f = None if self.behind else self.field()
        if f is None:
            return None
        x, y = self.bar()[0][:2] if self.bar is not None else (self.b.c.winfo_rootx(), self.b.c.winfo_rooty())
        return x, y, f.floor == y

    @property
    def up(self) -> bool:
        return self.b._carry is not None

    def size(self) -> tuple[float, float]:
        return self.b._out_size() if self.up else (self.b.w, self.b.height)

    def who(self):
        """물건을 받을 수 있을 때의 캐릭터 네모 (화면)."""
        b = self.b
        if b.mode not in ("", "봄", "복귀", "놀이", "냠냠") or b._dino_at is not None:
            return None
        w, h = self.size()
        if self.up:
            x, y = self.x, self.y
        else:
            f = self.things.field
            if f is None:
                return None
            x, y = self.here()
        return x - w / 2, y - h, x + w / 2, y

    def here(self) -> tuple[float, float]:
        """바 안 캐릭터의 발 (화면)."""
        b = self.b
        if self.bar is not None:
            bar = self.bar()[0]
            return bar[0] + b.x, bar[1] + b.y1 + b.y
        return carry.screen_of(b.c, b.x, b.y1 + b.y)

    def yard(self) -> tuple[float, float]:
        f, (w, _) = self.things.field, self.size()
        return th.yard(f, w, self.things.closet.room(f) if self.things.closet_up() else 0)

    def thing(self, name: str):
        return self.things._get(name) if name else None

    def now_state(self) -> cp.State:
        """물을 때마다 채우는 칸: 자리 · 기분 · 마당."""
        b, spot = self.b, cp.IN_BAR
        if self.gone:
            spot = cp.INSIDE
        elif self.up and self.things.field is not None:
            lo, hi = self.yard()
            spot = (cp.AIR if self.y < self.things.field.floor - 30 else
                    cp.RIGHT_END if self.x >= hi - 4 else cp.LEFT_END if self.x <= lo + 4 else cp.FLOOR)
        mood = b._mood if b._mood in cp.MOODS else "보통"
        yard = tuple(n for n in self.things.names() if n != self.state.held)
        return replace(self.state, spot=spot, mood=mood, yard=yard)

    # ================================================ 있었던 일
    def heard(self, a: th.Act) -> None:
        """물건 창이 알린 일."""
        now, item, kind = self.b.now(), a.item, a.kind
        self.idle = 0.0
        if item and not a.source:
            self.touched[item] = now
        if kind == "옷장 들어감":
            self.closet_on = False
            return
        if kind in ("옷장 열림", "잡음", "벗음"):
            self.touch()
        if kind == "옷장 열림":
            self.b._face(1)
            return
        if kind == "잡음":
            if a.source:
                return
            self.quiet.discard(item)
            if self.wait is not None and self.wait[0].item == item:
                self.wait = None
            self._warm(item)
            r = self.run
            if r is not None and (r.pinned == item or self._soft() and r.act.kind != cp.RAIN):
                self.stop()
            if self.state.held == item:
                self.state = replace(self.state, held="")
                self.things.hide(item, False)
            return
        if kind == "벗음":
            self.ask(cp.Act(cp.STRIP, at=now))
            return
        props = self.play.props(item)
        t = self.thing(item)
        soon = self.run is not None and self.run.scene.then is not None and self.run.scene.then.kind == cp.RAIN
        raining = cp.WETS in props and (self.state.rain or soon)  # 이미 이 구름으로 비가 온다 (곧 온다)
        if kind == "놓임":
            if item in self.quiet:
                self.quiet.discard(item)
                return
            r = self.run
            if a.thrown or raining:
                return
            if r is not None and item in (r.act.item, r.act.other) and not self._soft():
                return
            self.ask(cp.Act(cp.PUT, item, cp.AIR if a.place == "공중" else cp.FLOOR, now))
            return
        if t is not None and t.mode == "낢" and kind in ("줌", "물건끼리"):
            self.quiet.add(item)
        if kind == "줌":
            if raining:
                return
            r = self.run
            if a.thrown and r is not None and r.act.kind == cp.THROWN and r.act.item == item \
                    and r.scene.then is not None:
                self._finish()          # 쫓아가 받았다
                return
            if a.place == "높은 곳":
                self.ask(cp.Act(cp.HIGH, item, cp.ABOVE, now))
                return
            self.ask(cp.Act(cp.GIVE, item, cp.FLOOR if a.place == "바닥" else cp.AIR, now))
            return
        known = {"머리 위에 듦": cp.OVERHEAD, "높이 있음": cp.HIGH, "던져짐": cp.THROWN, "흔듦": cp.SHAKE,
                 "물건끼리": cp.MIX}
        if kind in known:
            if kind == "머리 위에 듦" and self.state.rain:
                return
            self.ask(cp.Act(known[kind], item, a.place, now, other=a.other))

    def ask(self, act: cp.Act) -> None:
        """한 일을 받는다. 지금 못 하면 `WAIT_SEC` 안에 할 수 있을 때 한다."""
        if self.can() and (self.run is None or self._soft()):
            self.start(act)
        elif self.wait is None or act.kind != cp.PUT or self.wait[0].kind == cp.PUT:
            self.wait = act, self.b.now() + WAIT_SEC

    def can(self) -> bool:
        b = self.b
        if self.things.field is None or b.held or b._pending is not None or b._dino_at is not None or b._out_press:
            return False
        if b.mode == "놀이":
            return self.hop is None and not self.reacting
        return b.mode in ("", "봄", "복귀") and not (b.mode == "" and b.busy and b.motion in pack.INTERACT)

    def _soft(self) -> bool:
        r = self.run
        if r is None or not r.on:
            return r is None or r.i == 0
        st = r.step
        return st.role in SOFT or st.loop or st.tap

    # ================================================ 장면
    def start(self, act: cp.Act) -> bool:
        """장면을 고르고 시작한다. 원래 반응이면 아무것도 안 하고 거짓."""
        t = self.thing(act.item)
        if act.kind == cp.GIVE and t is not None and not t.source and not act.chain:
            x = self.x if self.up else self.here()[0]
            act = replace(act, far=abs(t.body.x - x) > (self.size()[0] + t.body.w) / 2 + th.NEAR)
        if act.item and t is None and act.kind not in (cp.RAIN, cp.DRY) and not self.closet_on:
            return False            # 그사이 사라졌다
        if t is not None and t.mode == "듦" and act.kind in (cp.GIVE, cp.PUT, cp.HIGH, cp.THROWN):
            return False            # 그사이 다시 집었다
        scene = cp.decide(self.now_state(), act, self.play, self.rng)
        if scene.native:
            return False
        self.stop()
        b = self.b
        if b.mode != "놀이":
            b._end_look()
            b._clear_yum()
            b.mode = "놀이"
            b.target = b._ret = b._walk_clip = None
            b._push_next = b._then_home = False
        self.reacting = False
        clips = [self.play.step_clip(st) for st in scene.steps]
        self.run = Run(act, scene, clips)
        self.idle = 0.0
        inside = act.kind in (cp.PUT, cp.DUE, cp.STRIP, cp.DRY, cp.PRESS) or t is not None and t.source \
            or act.kind == cp.GIVE and t is None
        if not self.up and not (inside and all(st.path == cp.STAY for st in scene.steps)):
            self.climb()
        for c in clips:                 # 올라온 뒤에: 바 안팎에서 그리는 크기가 다를 수 있다
            b._warm(c)
        return True

    def stop(self) -> None:
        """트는 장면을 접는다. 이미 바뀐 것은 그대로 두고 붙든 것만 놓는다."""
        r, self.run = self.run, None
        if r is not None:
            self._leave(r)
            self._bring(r)

    def _leave(self, r: Run) -> None:
        """걸음 하나가 끝났다: 붙들고 감춘 것을 되돌린다."""
        for name in r.later:
            self.things.remove(name, fade=False)
        r.later = []
        if r.pinned and r.pinned not in (self.state.held, r.bring) and self.thing(r.pinned):
            self.back(r.pinned)
        if r.hidden:
            self.things.hide(r.hidden, False)
        r.pinned = r.hidden = ""
        if self.gone:
            self.things.nudge(r.step.target or r.step.item, 0)
        self.gone = False
        self.b._dirty = True

    def _bring(self, r: Run) -> None:
        if r.bring and self.thing(r.bring):
            self.back(r.bring)
        r.bring = ""

    def back(self, name: str) -> None:
        self.quiet.add(name)
        self.touched[name] = self.b.now()
        self.things.put_back(name)

    def _next(self) -> None:
        r = self.run
        if r.step.last:
            self.say(r.step.last)
        more = r.scene.steps[r.i + 1:]
        still = r.hidden if more and more[0].layer == "숨김" and more[0].item == r.hidden else ""
        if still:                       # 다음 걸음에서도 감춘다: 사이에 잠깐 비치지 않게
            r.hidden = ""
        self._leave(r)
        if more:
            r.i, r.on, r.t, r.wait, r.hidden = r.i + 1, False, 0.0, 0.0, still
        else:
            self._finish()

    def _finish(self) -> None:
        r, self.run = self.run, None
        self._leave(r)
        if not r.applied and r.scene.when >= len(r.scene.steps):
            self._apply(r)
        self._bring(r)
        self.idle = 0.0
        then = r.scene.then
        if self.up and self.racks and not self.closet_on and r.step.path == cp.TO \
                and self.x >= self.things._yard(self.size()[0])[1] - REACH - 2:
            self.open_closet()      # 간식을 따라 오른쪽 끝까지 왔다
        if self.wait is not None and self.b.now() < self.wait[1]:
            act, self.wait = self.wait[0], None
            if self.start(act):
                return
        if then is not None:
            self.start(replace(then, at=self.b.now()))

    def _apply(self, r: Run) -> None:
        """장면이 바꾸는 것을 물건 창과 상태에 옮긴다."""
        r.applied = True
        for op in r.scene.things:
            self._op(op, r)
        old = self.state
        self.state = cp.settle(self.state, r.act, r.scene)
        if self.state.outfit != old.outfit:
            self.wear = self.alone = self.alone_kept = 0.0
            self.strip_after = self._strip_time()
            cp.outfit_set(self.b.name, self.state.outfit, after=self.strip_after)
            self._warm_all()
        elif self.state.stage != old.stage:
            cp.note_set(self.b.name, {"단계": self.state.stage})
            self._warm_all()
        if self.state.outfit != old.outfit and self.closet_on:
            self._show_closet()

    def _op(self, op: cp.ThingOp, r: Run) -> None:
        name, now = op.item, self.b.now()
        t = self.thing(name)
        if op.op == "없앰":
            self.mem = self._next_spawn(gave=True)
            if t is None:
                return
            st = r.step
            if st.layer == "손" and st.item == name and not t.source:
                r.later.append(name)
            else:
                self.things.remove(name, fade=st.layer != "숨김" and not t.source)
        elif op.op == "돌려놓음" and t is not None:
            self.back(name)
        elif op.op == "바꿈" and t is not None:
            to = self.play.items().get(op.to)
            if to is not None and self.things.swap(name, to.image, to.height, to.name):
                self.touched[to.name] = now
                if op.fx == "반짝":
                    self.things.flash(to.name)
                if cp.WETS in to.props:
                    self.things.float_at(to.name, t.body.x, t.body.y)
        elif op.op == "내려놓음":
            if t is not None:
                self.things.hide(name, False)
                self.back(name)
        elif op.op == "가져옴" and t is not None:
            r.bring = name

    # ------------------------------------------------ 걸음
    def _enter(self, r: Run) -> None:
        st, b = r.step, self.b
        if r.i == r.scene.when and not r.applied:
            self._apply(r)
        self.pic("놀이·" + st.role, r.clips[r.i], restart=r.i > 0)
        if self.closet_on and not self.up:      # 옷장 앞에서 옷을 펄럭인다: 넓은 그림이 양옆 글자를 덮지 않게
            word = b.word_left()
            if b.w > max(b.height * 1.2, (b.x1 if word is None else word) - b.x0) and self.climb():
                return                          # 바 안에는 설 자리가 없다: 바 위에 올라가서 처음부터 튼다
            b.x = max(b._bounds()[0], min(b.x, self.look_x()))
        r.on, r.t = True, 0.0
        r.x0, r.way = self.x, b.dir
        cyc = b._cycle() / st.pace
        r.sec = max(1, round(st.sec / cyc)) * cyc if cyc > 0 else st.sec
        t = self.thing(st.target or st.item)
        if st.face == cp.TO and t is not None:
            self.look_at(t.body.x)
        name = st.item or st.target or r.act.item
        if self.thing(name) is not None:
            if st.layer == "숨김":
                self.things.hide(name)
                r.hidden = name
            elif st.layer in ("손", "뒤") and self.up:
                r.pinned = name
        if r.bring and self.up:
            r.pinned = r.bring
        if st.hide and self.thing(st.hide):
            self.things.hide(st.hide)
            r.hidden = st.hide
        if st.path == cp.VANISH:
            self.gone = True
            self.things.front(st.target)
        elif self.up and st.layer in ("", "숨김"):
            self._to_front()
        if st.fx == "물 튐":
            self.splash()
        if st.text:
            self.say(st.text)

    def _to_front(self) -> None:
        """바닥에 선 물건이 얼굴을 가리지 않게 캐릭터를 앞에 세운다. 사용자가 든 물건은 그보다 앞."""
        try:
            self.b._carry.top.lift()
        except tk.TclError:
            return
        for name in (self.state.held, self.things.held()):   # 손에 쥔 것도 앞
            if name:
                self.things.front(name)

    def _go(self, dt: float) -> None:
        r, b = self.run, self.b
        if not r.on:
            r.wait += dt
            if r.wait < 5.0 and not b._ready(r.clips[r.i]):
                self._ground(dt)
                return
            self._enter(r)
            if self.run is not r or not r.on:
                return
        st = r.step
        b._pace = st.pace
        r.t += dt
        if st.text and int(r.t / 0.45) != int((r.t - dt) / 0.45):
            self.say(st.text)
        if r.act.kind == cp.OVERHEAD and not r.applied and self._head_left(r.act.item, dt):
            self.stop()
            return
        if not self.up:             # 바 안: 제자리 걸음뿐이다
            if r.t >= r.sec and not st.loop:
                self._next()
            return
        done = self._move(r, st, dt)
        if done is None:
            self.stop()             # 갈 곳이 사라졌다
        elif done or st.path not in (cp.TO, cp.GLIDE) and r.t >= r.sec:
            if st.loop and not done:
                r.t = 0.0
                if st.target and self.thing(st.target) is None:
                    self._next()
            else:
                self._next()

    def _move(self, r: Run, st: cp.Step, dt: float):
        """걸음의 길대로 한 틱 움직인다. 길이 끝났으면 참, 갈 곳이 없어졌으면 None."""
        lo, hi = self.yard()
        floor = self.things.field.floor
        t = self.thing(st.target)
        if st.path == cp.TO:
            if t is None or r.t > TO_MAX:
                return None
            goal = t.body.land if t.mode == "낢" else t.body.x
            speed = {"뛰기": RUN, "허겁지겁": HURRY, "뜸": SOAR}.get(st.role, WALK) * st.pace
            near = self._toward(goal, speed, dt, REACH)
            self._float(dt, 30) if st.role == "뜸" else self._ground(dt)
            return near and t.mode != "낢"
        if st.path in (cp.PACE, cp.AWAY):
            speed = HURRY if st.role == "허겁지겁" else WALK * st.pace
            if st.path == cp.AWAY and t is not None:
                r.way = 1 if self.x >= t.body.x else -1
            self.x += r.way * speed * dt
            if st.path == cp.PACE and abs(self.x - r.x0) > 60 and (self.x - r.x0) * r.way > 0:
                r.way = -r.way
            if not lo <= self.x <= hi:
                self.x = th.clamp(self.x, lo, hi)
                r.way = -r.way if st.path == cp.PACE else r.way
            self.b._face(r.way)
            self._ground(dt)
        elif st.path == cp.LIFT:
            top = max(self.things.field.box[1] + self.size()[1], t.body.y) if t is not None \
                and t.mode == "얹힘" else floor - LIFT_UP
            self.y = max(top, self.y - (160 if t is not None else SOAR) * dt)
            self.x = th.clamp(r.x0 + 14 * math.sin(r.t * 1.2), lo, hi)
        elif st.path == cp.GLIDE:
            goal = th.clamp(r.x0, lo, hi)
            self.x += (goal - self.x) * min(1.0, dt * 2) + math.sin(r.t * 2.2) * 20 * dt
            self.y = min(floor, self.y + 90 * dt) if self.y <= floor else floor
            return self.y >= floor
        elif st.path == cp.DRIFT:
            self._float(dt, DRIFT_UP)
            self.x = th.clamp(self.x + math.sin(r.t * 1.3) * 40 * dt, lo, hi)
        elif st.path == cp.VANISH:
            if t is not None:
                self.x = t.body.x
                self.things.nudge(st.target, (0, 1, 0, -1)[int(r.t * 8) % 4] if r.t % 3.0 < 0.8 else 0)
            self._ground(dt)
        else:
            item = self.thing(r.pinned)
            if r.pinned and st.layer == "뒤" and item is not None:   # 걸터앉는다
                self.x += (item.body.x - self.x) * min(1.0, dt * 10)
                self._ground(dt, item.body.h * 0.55)
            else:
                self._ground(dt)
        return False

    def _toward(self, x: float, speed: float, dt: float, near: float) -> bool:
        lo, hi = self.yard()
        x = th.clamp(x, lo, hi)
        d = x - self.x
        if abs(d) <= near:
            return True
        self.b._face(1 if d > 0 else -1)
        self.x += math.copysign(min(abs(d), speed * dt), d)
        return abs(x - self.x) <= near

    def _ground(self, dt: float, seat: float = 0.0) -> None:
        if not self.up:
            return
        to = self.things.field.floor - seat
        self.y = min(to, self.y + 1100 * dt) if self.y < to else max(to, self.y - 700 * dt)

    def _float(self, dt: float, high: float) -> None:
        self.y += (self.things.field.floor - high - self.y) * min(1.0, dt * 1.8)

    def look_at(self, x: float) -> None:
        me = self.x if self.up else self.here()[0]
        if abs(x - me) > 4:
            self.b._face(1 if x > me else -1)

    def _head_left(self, name: str, dt: float) -> bool:
        t, who = self.thing(name), self.who()
        on = t is not None and t.mode == "듦" and who is not None and th.over_head(t.body.box, who)
        self.off_head = 0.0 if on else self.off_head + dt
        return self.off_head > LOST_HEAD

    # ================================================ 「놀이」 한 틱
    def play_tick(self, now: float, dt: float) -> bool:
        b = self.b
        if self.things.field is None:   # 바가 안 보인다
            self.fold()
            return True
        if b.held or b._pending is not None:    # 누르는 중: 뗄 때 `tapped` 가 정한다. 눌림이 보였으면 원래 반응이다
            self.reacting = self.reacting or b.held and b._hold_show is None
            return True
        if self.hop is not None:
            self._hop(dt)
            return True
        if self.reacting:
            self._ground(dt)
            if now >= b.until and b._hop_at is None:
                self.reacting = False
                self.stood = (None, None)
        elif self.run is not None:
            self._go(dt)
        else:
            self._stand(now, dt)
        self._place()
        return True

    def _place(self) -> None:
        b = self.b
        if self.up and b.mode == "놀이":
            b._carry.move(self.x, self.y + b.y)

    def _stand(self, now: float, dt: float) -> None:
        """장면이 없다: 손에 든 물건을 바라보거나 쫓고, 할 일이 없으면 내려간다."""
        b, s = self.b, self.state
        if self.wait is not None:
            act, end = self.wait
            self.wait = None
            if now < end and self.start(act):
                return
        if self.up:
            self.near_closet = False
        else:
            if self.near_closet and b.x <= self.look_x() + 1:
                self.near_closet = False
                self.open_closet()
            if not self.closet_on and not self.near_closet:
                b.mode, b.busy, b.until = "", False, 0
                self.stood = (None, None)
                if abs(b.x - b.home_x) > 2:
                    b._go_home()
                return
            spot = self.look_x()
            if b.x > spot + 1:              # 끝에 놓였다: 글자를 비켜 선다
                self.stand_pic("비킴", "걷기")
                b._face(-1)
                b.x = max(spot, b.x - WALK * dt)
                return
            b._face(1)
        self._ground(dt)
        lo, hi = self.yard()
        if self.up and self.x > hi + 1 and self.things.closet_up():     # 옷장이 설 자리를 비켜 준다
            self.stand_pic("비킴", "걷기")
            self._toward(hi, WALK, dt, 0)
            return
        if self.closet_on:
            self.idle = 0.0
        name = self.things.held()
        t = self.thing(name)
        if t is not None and not t.source and self.up:
            self.idle = 0.0
            eager = cp.FOOD in self.play.props(name) and s.full < T.FULL_MAX
            d = abs(t.body.x - self.x)
            chasing = self.stood[0] == "쫓음"
            if eager and d > (CHASE_NEAR if chasing else CHASE_FAR) and abs(
                    th.clamp(t.body.x, lo, hi) - self.x) > 2:
                self.stand_pic("쫓음", "뛰기" if d > 170 else "걷기")
                self._toward(t.body.x, RUN if d > 170 else WALK * 1.3, dt, 2)
            else:
                self.look_at(t.body.x)
                self.stand_pic(("봄", name), "쳐다봄")
            return
        if self.up and self._aside(dt):
            return
        if s.rain and self.up:
            self.start(cp.Act(cp.RAIN, at=now, chain=True))
            return
        self.idle += dt
        mood = "잠" if b._mood == "잠" and not s.held else ""
        self.stand_pic(("서", s.held, s.outfit, s.stage, mood), mood)
        if self.up and self.idle >= T.PLAY_LEAVE:
            self.descend()

    def _aside(self, dt: float) -> bool:
        """앞에 선 물건이 얼굴을 가리면 옆으로 비켜 선다 (앉았다 일어난 뒤 등)."""
        w, lo, hi = self.size()[0], *self.yard()
        stood = [(t.body.x, t.body.w) for t in self.things.things if t.mode == "섬" and t.fade_to > 0]
        moving = self.stood[0] == "비킴"
        if not any(abs(self.x - x) < (w + tw) / 2 - (0 if moving else w * 0.3) for x, tw in stood):
            return False
        spot = th.clear_x(self.x, w, lo, hi, stood)
        if abs(spot - self.x) < 1:
            return False                # 비킬 자리가 없다
        self.stand_pic("비킴", "걷기")
        self._toward(spot, WALK, dt, 0)
        return True

    def stand_pic(self, key, role: str) -> None:
        """서 있는 그림. 까닭(`key`)이 그대로면 다시 고르지 않는다."""
        if self.stood[0] != key or self.stood[1] is None:
            s = self.state
            clip = self.play.clip(role, s.outfit, stage=s.stage) if role else self.play.stand(s)
            self.stood = key, clip
        clip = self.stood[1]
        if clip is not None and (self.b.clip is None or clip.key != self.b.clip.key) and self.b._ready(clip):
            self.pic("놀이·" + (role or "서기"), clip)

    def pic(self, motion: str, clip, restart: bool = False) -> None:
        b = self.b
        if clip is not None and motion.endswith("·서기") is False:
            self.stood = (None, None) if self.run is not None else self.stood
        if clip is None:
            return
        b._play_clip(motion, clip, 3600, busy=True, restart=restart)
        if not b.frames:                    # 깨진 그림
            rest = self.play.rest(self.state.outfit, self.state.stage)
            if rest is not None:
                b._play_clip(motion, rest, 3600, busy=True)

    # ================================================ 오르내리기
    def climb(self) -> bool:
        """바 안에서 바 위로 폴짝 올라온다."""
        b = self.b
        if self.up or self.things.field is None:
            return self.up
        x, y = self.here()
        b._end_look()
        b._clear_yum()
        b._lift_out()
        if b._carry is None:
            return False
        b.mode = "놀이"
        b.target = b._ret = b._walk_clip = b._hop_at = None
        b._push_next = b._then_home = b.held = False
        self.x, self.y, self.idle = x, y, 0.0
        self.reacting = False
        lo, hi = self.yard()
        self.hop = {"t": 0.0, "from": (x, y), "to": (th.clamp(x, lo, hi), self.things.field.floor), "down": False}
        self._jump_pic()
        b._carry.move(x, y)
        return True

    def descend(self) -> None:
        """놀이가 끝났다: 쥔 것을 내려놓고 바 안 제자리로."""
        b = self.b
        self.stop()
        self.put_held()
        home = (self.bar()[0][0] + b.home_x, self.bar()[0][1] + b.y1) if self.bar is not None \
            else carry.screen_of(b.c, b.home_x, b.y1)
        self.stood = (None, None)
        if abs(self.x - home[0]) > HOP_NEAR:
            b._return_home()
            return
        self.hop = {"t": 0.0, "from": (self.x, self.y), "to": home, "down": True}
        self._jump_pic()

    def _jump_pic(self) -> None:
        clip = self.play.clip("점프", self.state.outfit, stage=self.state.stage)
        if clip is not None and self.b._ready(clip):
            self.pic("놀이·점프", clip, restart=True)

    def _hop(self, dt: float) -> None:
        h, b = self.hop, self.b
        h["t"] += dt
        p = min(1.0, h["t"] / HOP_SEC)
        (ax, ay), (bx, by) = h["from"], h["to"]
        self.x = ax + (bx - ax) * p
        self.y = ay + (by - ay) * p - HOP_UP * 4 * p * (1 - p)
        self._place()
        if p < 1:
            return
        self.hop = None
        if h["down"]:
            self._home()

    def _home(self) -> None:
        """바 안 제자리에 선다."""
        b = self.b
        self.sprites = []
        b._land()
        b.mode, b.busy, b.until = "", False, 0
        b.x, b.y, b.vy = b.home_x, 0.0, 0.0
        b.target = b._ret = None
        rest = b._rest()
        if rest is not None:
            b._play_clip("서기", rest, self.rng.uniform(1.0, 3.0))

    def put_held(self) -> None:
        name = self.state.held
        if name:
            self.state = replace(self.state, held="")
            if self.thing(name):
                self.things.hide(name, False)
                self.back(name)

    def fold(self) -> None:
        """놀이를 바로 접는다 (자리비움 · 전체 화면 · 변신 등): 물건을 거두고 바 안으로."""
        self.stop()
        self.hop = self.wait = None
        self.reacting = self.closet_on = self.to_closet = self.near_closet = False
        self.things.close_all()
        self.rain.close()
        self.quiet.clear()
        self.touched.clear()
        self.had = False
        self.stood = (None, None)
        self.state = replace(self.state, held="", rain=False)
        self.mem = self._next_spawn() if self.mem.at <= self.b.now() else self.mem
        if self.b.mode == "놀이":
            self._home()

    def close(self) -> None:
        self.closed = True
        self.rain.close()
        try:
            self.things.close_all()
        except tk.TclError:
            pass

    # ================================================ 캐릭터에게 한 일
    def touch(self) -> None:
        """손을 댔다: 스스로 벗는 때를 처음부터 다시 센다."""
        self.alone = 0.0

    def strip(self) -> None:
        """차림을 벗는다. 지금 못 하면(날아가는 중 등) 할 수 있을 때 벗는다."""
        self.reacting = False
        act = cp.Act(cp.STRIP, at=self.b.now())
        if not (self.can() and self.start(act)):
            self.ask(act)

    def _strip_time(self) -> float:
        """이번 차림을 손대지 않으면 벗는 때. 입을 때마다 다르다."""
        return T.STRIP_SOON if self.hurry else self.rng.uniform(*T.STRIP_AFTER)

    def _alone(self, dt: float) -> None:
        """차림을 입은 채 손대지 않은 시간. 앱을 껐다 켜도 이어지게 가끔 적어 둔다."""
        if not self.state.outfit:
            return
        self.alone = 0.0 if self.things.held() else self.alone + dt
        step = self.strip_after / 30
        if self.alone < self.alone_kept or self.alone - self.alone_kept >= step and self.alone_kept < self.strip_after:
            self.alone_kept = self.alone
            cp.alone_set(self.b.name, self.alone)

    def nibble(self, now: float) -> bool:
        """바 안에 서 있는 캐릭터를 눌렀다: 다 안 파먹은 차림이면 한 입 파먹는다."""
        s, b = self.state, self.b
        if b.mode not in ("", "봄", "복귀") or self.things.field is None or b._dino_at is not None \
                or self.play.eaten(s.outfit, s.stage) >= len(self.play.bites(s.outfit)):
            return False
        return self.start(cp.Act(cp.PRESS, at=now))

    def tapped(self, now: float) -> bool:
        """놀이 중에 캐릭터를 눌렀다. 장면이 받았으면 참, 원래 누르기 반응이면 거짓."""
        self.idle = 0.0
        if self.hop is not None:
            return True
        r = self.run
        if not self.reacting and r is not None and r.on and r.step.tap:
            self._next()
            return True
        if not self.reacting and self.start(cp.Act(cp.PRESS, at=now)):
            return True
        self.stop()
        self.reacting = True
        return False

    def grabbed(self) -> None:
        """캐릭터를 끌기 시작했다."""
        self.stop()
        self.hop = self.wait = None
        self.reacting = self.to_closet = self.near_closet = False
        self.stood = (None, None)
        self.state, ops = cp.grab(self.state, self.play)
        for op in ops:
            self.things.hide(op.item, False)
            self.back(op.item)

    def shaken(self) -> None:
        """끌면서 흔들었다: 젖었으면 물이 튄다. 그림은 원래 것(어질 · 헤롱)이다."""
        act = cp.Act(cp.SHAKE, at=self.b.now())
        scene = cp.decide(self.now_state(), act, self.play, self.rng)
        if not scene.native:
            self.state = cp.settle(self.state, act, scene)
            self.splash()

    def put_down(self, throw, on_bar: bool, nx: float) -> bool:
        """끌던 캐릭터를 놓았다. 놀이가 받았으면 참."""
        b = self.b
        f = self.things.field
        if f is None or not self.up:
            return False
        if throw is not None:
            return self._from_here(cp.Act(cp.FLING, at=b.now()))
        x, y = b._carry.at
        w, h = b._out_size()
        if self.play.tryout and self._left_end(x, y, nx, on_bar):
            self._turn_up(x)
            b._return_home()
            return True
        name = self.things.under((x - w / 3, y - h, x + w / 3, y))
        if name and self._from_here(cp.Act(cp.MOUNT, name, cp.FLOOR, b.now())):
            return True
        lo, hi = b._bounds()
        edge = (b.x0 + b.x1) / 2 if b.fenced else hi - CLOSET_EDGE
        if on_bar and self.racks and nx >= edge:
            b._land()
            b.x, b.y, b.mode = th.clamp(nx, lo, hi), 0.0, "놀이"
            self.stood = (None, None)
            self.near_closet = True     # 글자를 비켜 선 다음에 옷장이 나온다
            return True
        return False

    def _left_end(self, x: float, y: float, nx: float, on_bar: bool) -> bool:
        """왼쪽 끝에 놓았나: 캐릭터가 노는 자리의 왼쪽 끝, 또는 바의 왼쪽 맨 끝과 그 바로 바깥."""
        b, roof = self.b, self.roof()
        lo, _ = b._bounds()
        near = lo + CLOSET_EDGE if not b.fenced else (b.x0 + b.x1) / 2
        if on_bar and b.x0 - 2 <= nx <= near:
            return True
        if roof is None:
            return False
        left, top = roof[:2]
        return left - LEFT_OUT <= x <= left + CLOSET_EDGE and top - b.height <= y <= top + b.height * 2

    def _turn_up(self, x: float) -> None:
        """아직 안 나온 물건을 차례로 하나 낸다. 다 나오면 처음부터."""
        got = self._after_note("왼쪽 차례", cp.in_turn(self.play), 1)
        if not got:
            return
        w = self.play.items()[got[0]].height * 1.2
        lo, hi = self.things._yard(w)       # 놓은 자리는 비워 둔다: 또 놓을 때 그 물건에 올라타지 않게
        if self.put(got[0], th.clear_x(x, w, lo, hi, [*self.things._stood(), (x, self.size()[0] * 0.7 + 6)])):
            self.had = True

    def _after_note(self, note: str, names: list, n: int) -> list:
        """적어 둔 이름 다음부터 `n` 개. 마당에 이미 있는 것은 건너뛴다."""
        last = cp.note_get(self.b.name, note, "")
        at = names.index(last) + 1 if last in names else 0
        out = [x for x in names[at:] + names[:at] if self.thing(x) is None][:n]
        if out:
            cp.note_set(self.b.name, {note: out[-1]})
        return out

    def _drawer(self) -> list:
        """서랍을 열 때마다 들어 있는 다음 물건들 (입는 것은 위에 걸려 있다)."""
        items = self.play.items()
        cells = self.play.wardrobe["서랍"]["칸"]
        return [th.Outfit(n, items[n].image, items[n].height)
                for n in self._after_note("서랍 차례", cp.in_turn(self.play, wear=False), min(DRAWER_N, len(cells)))]

    def dropped(self) -> bool:
        """바에서 떨어진 높은 곳에 놓았다."""
        f = self.things.field
        if f is None or not self.up or self.b._carry.at[1] > f.floor - 60:
            return False
        return self._from_here(cp.Act(cp.DROP, at=self.b.now()))

    def _from_here(self, act: cp.Act) -> bool:
        """캐릭터가 떠 있는 지금 자리에서 장면을 시작한다."""
        b = self.b
        old = b.mode, self.x, self.y
        self.x, self.y = b._carry.at
        b.mode = "놀이"
        if self.start(act):
            return True
        b.mode, self.x, self.y = old
        return False

    # ================================================ 옷장
    def stroll(self, now: float) -> bool:
        """거닐 곳을 고를 때: 가끔 오른쪽 끝으로 가서 옷장을 꺼낸다."""
        self.to_closet = False
        if not self.racks or self.things.names() or self.closet_on or self.things.closet_up():
            return False
        if not self.hurry and now - self.closet_at < T.WARDROBE_GAP:
            return False
        if self.rng.random() >= T.WARDROBE_P:
            return False
        self.to_closet = True
        self.b.target = self.look_x()
        return True

    def look_x(self) -> float:
        """바 안에서 옷장을 보고 설 자리: 오른쪽 끝. 늘 떠 있는 글자가 있으면 그 왼쪽(얼굴·옷이 안 가리게)."""
        b = self.b
        lo, hi = b._bounds()
        word = b.word_left()
        return hi if word is None else max(lo, min(hi, word - b.w / 2))

    def arrived(self) -> None:
        """거닐던 곳에 닿았다."""
        b = self.b
        if self.to_closet and not b.mode and abs(b.x - self.look_x()) < 3 and self.things.field is not None:
            b.mode = "놀이"
            self.open_closet()
        self.to_closet = False

    def open_closet(self) -> None:
        self.closet_at = self.b.now()
        self.closet_on = True
        self.b.target = self.b._ret = None
        self.stood = (None, None)
        self._show_closet()

    def _show_closet(self) -> None:
        items, outfits = self.play.items(), self.play.outfits()
        spots = (self.play.wardrobe or {}).get("자리") or {}
        hung = [th.Outfit(o.item, items[o.item].image, max(32, items[o.item].height), spots.get(o.item))
                for o in outfits.values()]
        worn = outfits[self.state.outfit].item if self.state.outfit in outfits else ""
        self.things.wardrobe(True, hung, worn)

    # ================================================ 늘 도는 것
    def pulse(self, now: float) -> None:
        """엔진 틱마다 맨 먼저."""
        dt, self.last = min(0.5, max(0.0, now - self.last)), now
        b = self.b
        self.ticks += 1
        self._alone(dt)
        if self._rest_time():
            if not self.folded:
                self.folded = True
                self.fold()
            return
        self.folded = False
        self.state = cp.fade(self.state, dt)
        self.things.tick(now, self.who())
        f = self.things.field
        if f is None:
            self.rain.close()
            return
        if self.floor_at is not None and self.up and self.floor_at != (f.left, f.floor):  # 바를 끌었다
            self.x += f.left - self.floor_at[0]
            self.y += f.floor - self.floor_at[1]
        self.floor_at = f.left, f.floor
        name = self.things.held()
        t = self.thing(name)
        if t is not None and not t.source:
            self.touched[name] = now
            if not self.up and self.can() and self.run is None:
                self.climb()
        self._hands()
        self._rain(now, dt)
        self._due(now, dt)
        if self.wait is not None:
            if now >= self.wait[1]:
                self.wait = None
            elif b.mode == "앉음":
                b._hop_off()
            elif b.mode != "놀이" and self.can():
                act, self.wait = self.wait[0], None
                self.start(act)
        if self.ticks % 10 == 0:
            self._tidy(now)
            if self.todo and b._reels is not None and not b._reels.asked:
                clip, big = self.todo.pop(0)
                self.soon -= 1
                if self.soon >= 0 or b._reels.packed < b._reels.packed_max * 0.75:
                    b._warm(clip, big, now=False)
            _keep[(b.root, b.name)] = (self.mem, self.state, self.wear, self.closet_at, self.alone,
                                       self.strip_after)
        self._pour(dt)
        self._sprites(dt)

    def _rest_time(self) -> bool:
        b = self.b
        return (self.behind or b.mode in ("자리비움", "포기") or b._dino_at is not None or b._egg is not None
                or b.mode == "기절" and b.motion == "기절")

    def _hands(self) -> None:
        """손에 든 물건을 캐릭터 손 자리에 둔다."""
        b, r = self.b, self.run
        if not self.up:
            return
        x, y = (self.x, self.y + b.y) if b.mode == "놀이" else b._carry.at
        w, h = self.size()
        held = self.state.held
        if held and self.thing(held):
            shown = b.clip is not None and any(b.clip in self.play._own(role, self.state.outfit, held)
                                               for role in ("쥐고 놂", "가림"))
            self.things.pin(held, x + b.dir * w * 0.36, y - h * 0.22)
            self.things.hide(held, shown)
        if r is None or not r.pinned or r.pinned == held:
            return
        t = self.thing(r.pinned)
        if t is None:
            return
        if r.step.layer == "뒤":
            lift = r.step.path == cp.LIFT
            self.things.pin(r.pinned, x if lift else t.body.x,
                            y + t.body.h * 0.6 if lift else self.things.field.floor, under=b._carry.top)
        else:
            self.things.pin(r.pinned, x + b.dir * w * 0.32, y - h * 0.24)

    def _rain(self, now: float, dt: float) -> None:
        """비구름은 떨어지지 않고 떠 있고, 비가 오는 동안 캐릭터를 따라온다."""
        clouds = [n for n in self.things.names() if cp.WETS in self.play.props(n)]
        for n in clouds:
            t = self.thing(n)
            if not t.aloft:
                self.things.float_at(n, t.body.x, min(t.body.y, self.things.field.floor - self.b.height - CLOUD_UP))
                if not self.state.rain and t.mode != "듦":
                    self.ask(cp.Act(cp.PUT, n, cp.AIR, now))    # 떠서 나타났다: 쳐다본다
        if not self.state.rain:
            self.cloud_t = 0.0
            return
        t = self.thing(clouds[0]) if clouds else None
        if t is not None and t.mode == "뜸":
            self.cloud_t += dt
            x = self.x if self.up else self.here()[0]
            y = self.things.field.floor - self.size()[1] - CLOUD_UP
            k = min(1.0, dt * 4)
            self.things.float_at(t.name, t.body.x + (x - t.body.x) * k, t.body.y + (y - t.body.y) * k)
            self.touched[t.name] = now
            if self.cloud_t >= CLOUD_SEC:
                self.things.remove(t.name)
                self.mem = self._next_spawn(gave=True)
                t = None
        elif t is not None:
            self.cloud_t = 0.0
        if t is None:               # 구름이 갔다: 그친다
            act = cp.Act(cp.DRY, at=now)
            if self.can() and (self.run is None or self._soft()):
                self.start(act)
            self.state = replace(self.state, rain=False)

    def _due(self, now: float, dt: float) -> None:
        b = self.b
        calm = b.mode == "" and not b._interacting() or b.mode == "놀이" and self.run is None
        if not self.state.outfit or not calm:
            return
        if self.alone >= self.strip_after and self.wait is None and not self.closet_on and self.can():
            self.strip()
            return
        before, self.wear = self.wear, self.wear + dt
        act = cp.due(self.now_state(), self.play, before, self.wear, now)
        if act is not None:
            self.ask(act)

    def _tidy(self, now: float) -> None:
        """오래 안 건드린 물건을 거두고, 때가 되면 하나 낸다."""
        b, r = self.b, self.run
        names = self.things.names()
        for n in names:
            using = r is not None and n in (r.act.item, r.step.target, r.pinned) and not r.step.loop
            if using or n == self.things.held():
                self.touched[n] = now
            elif now - self.touched.setdefault(n, now) >= T.SPAWN_STAY:
                if n == self.state.held:
                    self.state = replace(self.state, held="")
                self.things.remove(n)
        self.touched = {n: v for n, v in self.touched.items() if self.thing(n)}
        if names:
            self.had = True
        elif self.had:              # 마당이 비었다
            self.had = False
            if self.mem.at <= now:
                self.mem = self._next_spawn()
        busy = b.mode != "" or b._interacting() or self.closet_on or self.things.closet_up()
        if cp.may_spawn(self.mem, now, state=self.now_state(), fullscreen=self.behind, busy=busy,
                        dino=b._dino_at is not None):
            self._spawn(now)

    def _next_spawn(self, gave: bool = False) -> cp.Spawn:
        now = self.b.now()
        mem = cp.next_spawn(self.mem, now, self.rng, gave)
        return replace(mem, at=now + 3.0) if self.hurry else mem

    def _spawn(self, now: float) -> None:
        name = cp.pick_spawn(self.play, self.now_state(), self.mem, self.rng)
        it = self.play.items().get(name)
        if it is None:
            self.mem = self._next_spawn()
            return
        f = self.things.field
        home = self.here()[0]
        lo, hi = f.left + it.height, max(f.left + it.height, home - self.b.height)
        for _ in range(6):
            x = self.rng.uniform(lo, hi)
            if self._clear_of_cursor(x, f.floor):
                break
        else:
            self.mem = replace(self.mem, at=now + 5.0)
            return
        if self.put(name, x):
            self.mem = replace(self._next_spawn(), last=name)
            self.had = True

    def put(self, name: str, x: float) -> bool:
        """마당에 물건 하나를 낸다."""
        it = self.play.items()[name]
        self.quiet.discard(name)
        if not self.things.spawn(name, it.image, it.height, x):
            return False
        self.touched[name] = self.b.now()
        self._warm(name)
        return True

    def _clear_of_cursor(self, x: float, y: float) -> bool:
        try:
            px, py = self.b.pointer() if self.b.pointer is not None else self.b.c.winfo_pointerxy()
        except (tk.TclError, TypeError):
            return True
        return math.hypot(px - x, py - y) >= T.SPAWN_CLEAR

    # ------------------------------------------------ 그림 미리 풀기
    def _warm(self, item: str) -> None:
        """그 물건으로 곧 틀 그림들."""
        s, p = self.state, self.play
        it = p.items().get(item)
        if it is None:
            return
        for name in ("점프", "쳐다봄", "걷기"):
            self.b._warm(p.clip(name, s.outfit, stage=s.stage))
        if not s.outfit:
            for got in it.roles.values():
                for c in got:
                    self.b._warm(c)

    def _warm_all(self) -> None:
        """평소와 누르기 그림을 천천히 하나씩 (처음 볼 때 멈칫하지 않게)."""
        b, s = self.b, self.state
        self.todo = []
        if s.outfit:                        # 하던 것이 끝나면 바로 제자리로 간다
            for m in ("뛰기", "걷기"):
                b._warm(self.play.motion(m, s.outfit, s.stage))
        n = self.play.eaten(s.outfit, s.stage)
        rows = self.play.bites(s.outfit)
        for i in range(n, len(rows)):       # 곧 파먹을 그림과, 그러고 나서 제자리로 가는 그림부터
            then = cp.EATEN if i + 1 == len(rows) else str(i + 1)
            for c in (*rows[i][0], *rows[i][1], self.play.motion("뛰기", s.outfit, then),
                      self.play.motion("걷기", s.outfit, then)):
                if c is not None and (c, 1.0) not in self.todo:
                    self.todo.append((c, 1.0))
        others = []
        for m in ("놀람", "끌림", "뛰기", "걷기", "점프", "쳐다보기", "서기", "밀기", *pack.MOTIONS):
            got = [self.play.motion(m, s.outfit, s.stage)] if s.outfit else (
                pack.candidates(b.name, m, b.root) or [self.play.motion(m)])
            if s.outfit and got[0] and not s.stage and m not in pack.INTERACT:     # 빌려 온 그림이 둘이면 둘 다
                others.append((pack.pick_clip(b.name, m, b.root, avoid=(got[0].key,), layer=s.outfit), 1.0))
            for c in got:
                big = b.drag_k() if m in ("끌림", "어질", "헤롱", "기절") else 1.0
                for k in (1.0, big) if m == "끌림" else (big,):     # 잡는 첫 순간은 제 크기로 보인다
                    if c is not None and (c, k) not in self.todo:
                        self.todo.append((c, k))
            if m == "밀기":
                self.todo += [x for x in others if x not in self.todo]
                self.soon = len(self.todo)
        self.todo += [x for x in others if x not in self.todo]

    # ================================================ 덧그림
    def say(self, text: str) -> None:
        """오르는 글자."""
        color = "#ff6f91" if text == "♥" else ""
        self.said = -self.said          # 잇달아 오르는 글자가 겹치지 않게 왼쪽·오른쪽 번갈아
        if not self.up:                 # 바 안: 윗변에서 잘리지 않게 옆구리에서 오른다
            from .base import P
            self.b._pop_text(text, color or P.title, self.b.now(), (self.said * self.b.w * 0.42, self.b.height * 0.58))
            return
        w, h = self.size()
        self._sprite(("글", text, color), self.said * self.rng.uniform(w / 5, w / 3), 4 - h, 0, -20, 0.8)

    def splash(self) -> None:
        w, h = self.size()
        for i in range(9):
            a = math.pi * (i + 0.5) / 9
            self._sprite(("물",), math.cos(a) * w * 0.35, -h * 0.55 - math.sin(a) * h * 0.2,
                         math.cos(a) * 110, -math.sin(a) * 90, 0.5, 420)

    def _sprite(self, pic, x, y, vx, vy, life, g=0.0) -> None:
        if self.up:
            self.sprites.append({"pic": pic, "x": x, "y": y, "vx": vx, "vy": vy, "t": 0.0, "life": life, "g": g,
                                 "id": None, "on": self.b._carry})

    def _sprites(self, dt: float) -> None:
        r = self.run
        if self.up and not self.gone and (r is not None and r.on and r.step.fx == "물방울"
                                          or self.state.wet > 0 and self.b.mode == "놀이"):
            self.drip += dt
            if self.drip >= 0.22:
                self.drip = 0.0
                w, h = self.size()
                top = self.state.rain
                if not (top and self.pouring):      # 빗줄기 그림이 있으면 그것이 내린다
                    self._sprite(("물",), self.rng.uniform(-w / 2, w / 2), -h - 14 if top else -h * 0.7, 0,
                                 120 if top else 20, 0.45, 260)
        if r is not None and r.on and r.step.fx == "반짝" and self.ticks % 8 == 0:
            w, h = self.size()
            self._sprite(("글", "✦", "#ffd54a"), self.rng.uniform(-w / 2, w / 2), -h * self.rng.uniform(0.3, 1), 0,
                         -8, 0.5)
        if not self.sprites:
            return
        live = []
        for s in self.sprites:
            c = s["on"]
            s["t"] += dt
            s["vy"] += s["g"] * dt
            s["x"] += s["vx"] * dt
            s["y"] += s["vy"] * dt
            if c is not self.b._carry:
                continue
            try:
                if s["t"] >= s["life"]:
                    if s["id"] is not None:
                        c.canvas.delete(s["id"])
                    continue
                if s["id"] is None:
                    s["id"] = c.canvas.create_image(0, 0, image=self._pic(s["pic"]), tags=FX_TAG)
                c.canvas.coords(s["id"], round(c.ax + s["x"]), round(c.ay + s["y"]))
            except tk.TclError:
                continue
            live.append(s)
        self.sprites = live

    def _pour(self, dt: float) -> None:
        """팩에 비 그림이 있으면 구름 아래로 비를 내린다. 물건을 쥐거나 덮고 비를 가리는 동안 그 아래는 비가 없다."""
        rows, f, r = self.play.rain, self.things.field, self.run
        if not rows or not (self.state.rain or self.rain.kind):
            self.pouring = False
            return
        from .base import P
        red, green, blue = self.b.c.winfo_rgb(P.bg)
        t = next((t for t in self.things.things if cp.WETS in self.play.props(t.name)), None)
        w, h = self.size()
        x, y = (self.x, self.y) if self.up else self.here()
        head, cloud = (t.body.y - 4, t.body.x) if t is not None else (f.floor - h - CLOUD_UP, x)
        if abs(cloud - x) > rn.LOW:         # 구름을 멀리 들고 있다: 비는 구름을 따라간다
            x = cloud
        cover = (x - w * 0.42, y - h * 0.72, x + w * 0.42) if r is not None and r.on and r.step.role == "가림" else None
        self.pouring = self.rain.tick(dt, rows, self.state.rain, f, x, head, cloud,
                                      0.3 * red + 0.59 * green + 0.11 * blue < 32768,
                                      self.b._carry.top if self.up else None, cover)

    def _pic(self, key):
        if key not in self.pics:
            from PIL import Image, ImageDraw, ImageFont, ImageTk

            from .base import P
            n = 4
            if key[0] == "물":
                im = Image.new("RGBA", (6 * n, 8 * n), (0, 0, 0, 0))
                d = ImageDraw.Draw(im)
                d.polygon([(3 * n, 0), (5.4 * n, 5 * n), (0.6 * n, 5 * n)], fill=WATER)
                d.ellipse((0.6 * n, 2.8 * n, 5.4 * n, 7.6 * n), fill=WATER)
                im = im.resize((6, 8), Image.LANCZOS)
            else:
                rgb = tuple(v // 257 for v in self.b.c.winfo_rgb(key[2] or P.title))
                edge = tuple(v // 257 for v in self.b.c.winfo_rgb(P.bg))
                try:
                    font = ImageFont.truetype("seguisym.ttf" if key[1] in "✦" else "malgunbd.ttf", 12 * n)
                except OSError:
                    font = ImageFont.load_default()
                probe = ImageDraw.Draw(Image.new("L", (1, 1)))
                box = probe.textbbox((0, 0), key[1], font=font, stroke_width=n)
                im = Image.new("RGBA", (box[2] - box[0] + 2, box[3] - box[1] + 2), (0, 0, 0, 0))
                ImageDraw.Draw(im).text((1 - box[0], 1 - box[1]), key[1], font=font, fill=rgb, stroke_width=n,
                                        stroke_fill=edge)
                im = im.resize((max(1, im.width // n), max(1, im.height // n)), Image.LANCZOS)
            self.pics[key] = ImageTk.PhotoImage(carry.solid(im), master=self.b.c)
        return self.pics[key]
