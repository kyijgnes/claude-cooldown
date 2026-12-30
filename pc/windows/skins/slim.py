"""
초슬림 바 — 작업표시줄에 얹거나 화면 가장자리에 붙여 두는 낮고 긴 띠.
**창 높이를 작업표시줄 높이에 맞춘다** (기본 48px, 설정·배율에 따라 달라지는 값을 실측).
두 칸(5시간·주간)에 숫자와 눈금 게이지를 넣고, 오른쪽 끝에 번갈아 칸과 상태 점을 둔다.
왼쪽 세로 띠는 두 한도 중 더 급한 쪽 색. 오류일 때는 띠와 바탕이 빨강으로 바뀌고
번갈아 칸에 상태 문구가 대신 들어간다 (자리를 새로 만들지 않으므로 높이는 그대로).

    ┃ 5시간 17%   4시간 12분 후 │ 주간 56%   2일 07시간 후 │  Fable 7% ●
    ┃ ▪▪▪▪▫▫▫▫▫▫▫▫▫▫▫▫▫▫▫▫     │ ▪▪▪▪▪▪▪▪▪▪▪▫▫▫▫┃▫▫▫▫▫     │

주간 게이지의 ┃ 는 '지금쯤' 눈금 — 주간 창이 흐른 만큼의 자리다. 채운 색이 눈금을
앞질렀으면 그만큼 빨리 쓰는 중. 숫자·판정은 메인 화면 > 사용량 에서 본다.

오른쪽 끝 두 가지:
- **번갈아 칸** — 한 줄뿐인데 보여 줄 것이 여럿이라 하나씩 바꿔 띄운다(모델별 한도 ·
  알림 · 오류). 칸보다 긴 글자는 **좌우로 훑어(pan)** 끝까지 보여 준다. 그래서 칸 자체는
  좁아도 된다 — 창 폭을 460 까지 줄인 근거다. **글자는 게이지 아래끝에 맞춰 아래 정렬.**
  바 캐릭터가 서 있으면 모델별 한도는 고른 주기(기본 1분)에 한 번 잠깐만 뜬다(`_quiet`, 12-16 사용자: 글자가 캐릭터를 가린다).
  5시간 한도가 없는 바는 늘 띄운다(12-21 사용자).
  ★ 훑는 글자가 옆 칸을 침범하지 않게, 이 칸만 **따로 캔버스**(`self.slot`)로 만들어
    거기 담는다. tk 캔버스는 제 테두리에서 잘라 주므로 이게 유일하게 깔끔한 길이다
    (한 캔버스에 그리면 도형 단위 클리핑이 없어 마스코트·게이지 위로 글자가 흘러넘친다).
- **상태 점** — 오른쪽 위 구석. 마지막 조회가 됐으면 초록, 안 됐으면 빨강. 옛 '03:07 기준'
  자리를 대신한다(시각은 작업표시줄 시계에 있으니 지금 것인지만 알면 된다).
  ★ 점 자체는 **앱이 그린다**(`status_spot()` 으로 자리만 알려 준다) — 새로고침 스피너가
    같은 자리에서 그 둘레를 도는 링이라, 둘을 한 캔버스에 두어야 겹쳐도 조화롭다.

5시간 한도가 없는 계정(`no_five`)이면 5시간 칸과 그 틈만 걷어 내고 그만큼 폭을 줄인다. 주간 칸과 그
오른쪽(캐릭터 자리·글자 칸·상태 점)은 5시간 한도가 있을 때와 똑같다(12-21 사용자).

폭은 "100%" · "6일 23시간 후" 같은 최대 길이 문자열을 실제 글꼴로 재서 칸을 나눈다.
두 한도 칸이 제 몫을 먼저 가져가고, 번갈아 칸은 남는 만큼만 쓴다(모자라면 훑는다).
"""

from __future__ import annotations

import math
import random
import tkinter as tk
from tkinter import font as tkfont

from cooldown_core import Usage, marks

from .base import (
    DueHover,
    KR,
    MARK_W,
    NUM,
    P,
    Skin,
    inside,
    mark_x,
    seg_fills,
    taskbar_height,
    tone,
    worst,
)
from .claudi import Claudi
from .buddy import Buddy

import cooldown_pack

# ---------------------------------------------------------------- 치수
# 세로 배치는 작업표시줄 높이에서 계산한다 (build 참고). 가로만 여기서 고정.
# 왼쪽 끝엔 상태 띠(accent, 한도 색). 마스코트는 **주간 칸과 오른쪽(모델/기준) 사이
# 빈 틈(MGAP)** 에 앉는다 — 그 자리를 미리 비워 두므로 긴 모델명이 와도 안 겹친다.
# 마스코트는 상태와 무관하게 클로드 코랄색으로 고정 — 상태는 띠가 맡는다.
ACC = 4  # 왼쪽 상태 띠 (한도 색)
PAD_L = ACC + 12  # 내용 시작 (띠 뒤)
PAD_R = 10
# 주간 칸 ↔ 번갈아 칸 사이의 틈 — 여기 가운데에 마스코트가 앉는다.
# ★ **42 보다 줄이지 말 것** — 마스코트는 팔까지 11칸(22px)인데 숨쉬기·기지개로
#   부풀고 계단식 기울임으로 윗줄이 옆으로 밀려, 실제로는 30px 남짓 쓴다.
MGAP = 42
# 상태 점(과 그 둘레를 도는 새로고침 링)이 앉는 오른쪽 위 구석. 앱이 그리므로 자리만 잡는다.
DOT_INSET = 12
# 넓은 바에 바 캐릭터가 서면 집 자리를 이만큼(바 높이의 몫) 오른쪽으로 (12-16 사용자: 왼쪽에 붙어 보인다).
# 글자 칸도 똑같이 밀어 둘이 더 겹치지 않게 한다. 그래서 글자가 바 끝에서 EDGE_R 남기는 데까지만 민다.
CHAR_SHIFT = 1 / 6
SLOT_GAP = 2      # 제 자리가 있는 캐릭터와 글자 칸 사이 (넓은 바)
MIN_LEFT = 12     # 글자 칸과 자리를 나눠 쓰는 캐릭터는 주간 칸 끝에서 이만큼 떨어져 논다 (걷는 그림이 남은 시간을 안 덮게)
EDGE_R = 2
STRETCH = PAD_R - EDGE_R  # 글자가 칸을 이만큼까지 넘치면 훑지 않고 칸을 잠깐 넓힌다 (`Fable 100%`·`불러오는 중`). 바 폭은 그대로
MIN_SLOT = 52  # 번갈아 칸이 아무리 좁아도 이만큼은 준다 (그 아래는 훑어도 못 읽는다)
MAX_SLOT = 160  # 긴 모델 이름에 맞춰 글자 칸을 넓히는 한도. 이보다 길면 훑는다
GAP = 16  # 칸 사이
SEG_GAP = 2  # 눈금 사이
MARK_OUT = 2  # '지금쯤' 눈금이 게이지 위아래로 삐져나오는 길이
LV_GAP = 6  # 항목 이름 ↔ 숫자
VR_GAP = 10  # 숫자 ↔ 남은시간 최소 간격
LBL_BASE = 2  # 9pt 글자를 큰 숫자의 기준선에 맞추는 보정
SM_BASE = 3  # 8pt 글자 보정
ROW_GAP = 6  # 윗줄 ↔ 게이지

# ---------------------------------------------------------------- 번갈아 뜨는 칸
# 오른쪽 자리는 한 줄인데 보여 줄 것은 여럿이다(모델별 한도 · 주간 적정선 · 알림 · 오류).
# 그래서 하나씩 번갈아 띄운다 — 보여 주던 것이 위로 밀리며 바탕색에 스며들고,
# 다음 것이 아래에서 떠오른다. **칸보다 긴 글자는 좌우로 훑어** 끝까지 보여 준다.
SLOT_HOLD = 4200  # 한 가지를 보여 주는 시간 (ms). 훑는 것은 훑는 시간이 더해진다.
SLOT_STEP = 35  # 애니메이션 한 프레임 (ms)
SLOT_FRAMES = 6  # 나가기·들어오기 각각의 프레임 수
SLOT_RISE = 4  # 밀려 나가는 거리 (px)
PAN_WAIT = 950  # 훑기 전·후로 멈춰 서 있는 시간 (ms) — 머리와 꼬리를 읽을 틈
PAN_SPEED = 44  # 훑는 속도 (px/초). 눈으로 따라갈 만큼 느리게.
PAN_MAX = 2.8  # 칸 폭의 이 배까지만 훑는다 — 더 길면 … 로 줄인다 (하염없이 안 흐르게)
# ★ 몇 px 만 넘칠 때도 **그 시간을 다 써서 천천히** 민다. 속도대로 하면 4px 를
#   0.1초에 밀어 버려 글자가 흠칫 떠는 것처럼 보인다 (실제로 그랬다).
PAN_MIN_FRAMES = 14  # 약 0.5초
MAX_SLOTS = 4  # 한 바퀴에 넣는 최대 가짓수 (더 있으면 뒤를 자른다)

# 폭을 정할 때 쓰는 최대 길이 표본
MAX_VALUE = "100%"
# 주간은 '6일 23시간 후'보다 하루 안쪽으로 들어온 '23시간 59분 후'가 더 넓다.
MAX_LEFT = ("4시간 59분 후", "23시간 59분 후")
# 번갈아 칸이 '자르지 않고' 담아 주면 좋은 것들. 못 담아도 훑어서 보여 주므로
# 이건 최소 요구가 아니라 **바라는 폭**이다 (두 한도 칸이 먼저 제 몫을 가져간다).
MAX_SCOPED = "Claude Opus 99%"
MAX_ERROR = "눌러서 다시 연결"
MAX_NOTICE = "23:59 시작 실패"
LOADING = "불러오는 중"  # 첫 값이 오기 전 글자

# ---------------------------------------------------------------- 좁은 바 (MiniSkin)
# 같은 바에서 **남은 시간과 모델별 한도를 들어내** 폭을 반으로 줄인 것.
# 가로: [띠] 5시간칸 |MGAP_C(클로디)| 주간칸 |상태점|. 폭은 글꼴을 재서 build 에서 정한다.
# 오류·알림은 자리를 따로 두지 않고 **숫자 줄 위에 잠깐 덮어** 보여 주고 물러난다.
PAD_L_C = 10  # 좁은 바의 내용 시작 (띠 뒤)
MGAP_C = 36  # 5시간 칸 ↔ 주간 칸 틈 — 여기 가운데에 클로디가 앉는다.
# ★ 넓은 바의 MGAP(42)보다 좁지만, 여기 틈은 **숫자 줄 오른쪽 끝**부터 재므로
#   클로디가 실제로 쓰는 30px 남짓에 양쪽 3px 씩 여유가 남는다. 더 줄이지 말 것.
# 상태 점(과 새로고침 링)은 앱이 **제 캔버스**(18px 네모, `cooldown_app.STATUS_BOX`)로
# 얹는다 — 넓은 바는 남는 자리라 그냥 겹쳐 뒀지만, 좁은 바는 그 네모만큼 **비워 둔다.**
# 안 비우면 클로디가 그 자리에 뛰어들 때 네모에 가려 사라진 것처럼 보인다.
DOT_BOX = 18
DOT_GAP_C = 4  # 주간 칸 ↔ 상태 점 네모
GAP_C = 14  # 바 캐릭터가 있을 때 5시간 칸 ↔ 주간 칸 틈 (클로디 틈이 필요 없다)
CHAR_C = 1.15  # 좁은 바에서 바 캐릭터 자리 폭 = 바 높이 × 이 배
# 알림 글자 테두리 (바 캐릭터가 걸쳐 설 때만): 사방 1px
OUTLINE = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))
# 덮었던 문구가 물러나 **숫자를 다시 보여 주는 시간**(ms). 문구 차례(SLOT_HOLD)보다 훨씬 길다 —
# 좁은 바에서 정작 보고 싶은 건 숫자고, 알림은 몇 시간씩 남아 있을 수 있다.
BLANK_HOLD = 15000
# 넓은 바에 바 캐릭터가 서 있을 때 모델별 글자를 띄우는 주기(초). 0 은 늘, -1 은 안 띄움.
# 메인 화면 > 위젯 모양에서 고른다(`set_scoped_every`). SCOPED_HOT 이상이면 무엇을 골랐든 늘 보인다.
SCOPED_EVERY = (0, 30, 60, 300, -1)
SCOPED_DEFAULT = 60
SCOPED_SHOWN = 5000  # 글자 차례 하나(ms, SLOT_HOLD 에 나오고 들어가는 것까지). 주기에서 이만큼 빼고 비운다
SCOPED_HOT = 80.0




def _clip(text: str, font: tkfont.Font, maxw: int) -> str:
    """maxw 를 넘으면 뒤를 잘라 … 를 붙인다. 자리가 없으면 아예 비운다(겹침 방지)."""
    if maxw <= 0:
        return ""
    if font.measure(text) <= maxw:
        return text
    while text and font.measure(text + "…") > maxw:
        text = text[:-1]
    return text + "…"


def _fit(text: str, font: tkfont.Font, maxw: int) -> str:
    """'Claude Sonnet 4.5 12%' 처럼 길면 뒤 퍼센트는 남기고 이름만 줄인다."""
    if font.measure(text) <= maxw:
        return text
    head, _, tail = text.rpartition(" ")
    while head and font.measure(f"{head}… {tail}") > maxw:
        head = head[:-1]
    return f"{head}… {tail}" if head else _clip(text, font, maxw)


def _mix(a: str, b: str, t: float) -> str:
    """두 색 사이 (t=0 이면 a, 1 이면 b). 글자를 바탕색으로 스미게 할 때 쓴다 —
    tk 캔버스 글자에는 투명도가 없어서, 색을 바탕 쪽으로 당겨 페이드를 흉내 낸다."""
    t = max(0.0, min(1.0, t))
    try:
        x = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
        y = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    except (ValueError, IndexError):  # 이름 있는 색(#rrggbb 가 아님) — 섞지 않는다
        return b if t > 0.5 else a
    return "#%02x%02x%02x" % tuple(int(p + (q - p) * t) for p, q in zip(x, y))


# ---------------------------------------------------------------- 한 칸
class Cell:
    """한 한도 — 이름 / 숫자 / 남은시간 한 줄 + 그 아래 눈금 게이지.

    자리는 만들 때 한 번 잡고, 이후에는 글자와 색만 바꿔 끼운다.
    """

    def __init__(self, skin: SlimSkin, x: int, w: int, label: str):
        self.c = skin.c
        self.f_value = skin.f_value
        self.f_small = skin.f_small
        self.x, self.w = x, w

        self.c.create_text(
            x, skin.top_y + LBL_BASE, text=label, anchor="w",
            font=skin.f_label, fill=P.label,
        )
        self.vx = x + skin.f_label.measure(label) + LV_GAP
        self.value = self.c.create_text(
            self.vx, skin.top_y, text="--", anchor="w", font=self.f_value, fill=P.faint
        )
        self.left = self.c.create_text(
            x + w, skin.top_y + SM_BASE, text="", anchor="e",
            font=self.f_small, fill=P.sub,
        )

        count = max(8, w // 8)
        pitch = w / count
        seg_w = max(3.0, pitch - SEG_GAP)
        self.segs = [
            self.c.create_rectangle(
                x + i * pitch, skin.bar_y,
                x + i * pitch + seg_w, skin.bar_y + skin.bar_h,
                fill=P.gauge, width=0,
            )
            for i in range(count)
        ]
        # 칸 위에 얹는 채움 — 걸친 칸은 걸친 만큼만 채운다(`seg_fills`). 바탕 칸은 늘 P.gauge.
        self.pitch, self.seg_w = pitch, seg_w
        self.fills = [
            self.c.create_rectangle(0, 0, 0, 0, fill=P.gauge, width=0, state="hidden")
            for _ in range(count)
        ]

        # '지금쯤' 눈금 — 칸 사이 틈에 떨어져도 보이게 눈금들 **뒤에** 만들어(맨 위)
        # 위아래로 MARK_OUT 만큼 삐져나오게 긋는다. 안 쓸 땐 숨긴다.
        self.mark_y0 = skin.bar_y - MARK_OUT
        self.mark_y1 = skin.bar_y + skin.bar_h + MARK_OUT
        self.mark = self.c.create_rectangle(
            0, 0, 0, 0, fill=P.title, width=0, state="hidden"
        )
        self.hover, self.hover_y1 = skin.due_hover, skin.h  # 게이지 밑 빈 자리까지 봐준다 (화면 맨 아래)

    def set(self, pct: float | None, left: str, due: float | None = None) -> None:
        color = tone(pct)
        value = "--" if pct is None else f"{pct:.0f}%"
        self.c.itemconfigure(self.value, text=value, fill=color)

        room = int(self.x + self.w - (self.vx + self.f_value.measure(value) + VR_GAP))
        self.c.itemconfigure(
            self.left,
            text=_clip(left, self.f_small, room),
            fill=P.sub if pct is not None else P.faint,
        )

        # 내림이라 꽉 찬 게이지는 100% 뿐이다. 값이 있으면 아무리 작아도 한 칸은 켠다.
        # (반올림이면 98~100%가 모두 꽉 참으로 보여 한도 소진 여부를 구분 못 한다.)
        y0, y1 = self.c.coords(self.segs[0])[1::2] if self.segs else (0, 0)
        for i, (seg, fill, w) in enumerate(zip(self.segs, self.fills,
                                               seg_fills(pct, len(self.segs), self.pitch, self.seg_w))):
            self.c.itemconfigure(seg, fill=P.gauge)
            if w <= 0:
                self.c.itemconfigure(fill, state="hidden")
                continue
            x0 = self.x + i * self.pitch
            self.c.coords(fill, x0, y0, x0 + w, y1)
            self.c.itemconfigure(fill, state="normal", fill=color)

        if due is None:
            self.c.itemconfigure(self.mark, state="hidden")
            self.hover.drop(self)
        else:
            x = self.x + mark_x(due, self.w)
            self.c.coords(self.mark, x, self.mark_y0, x + MARK_W, self.mark_y1)
            self.c.itemconfigure(self.mark, state="normal", fill=P.title)
            self.hover.mark(self, x, self.mark_y0 - 2, self.hover_y1, due)


# ---------------------------------------------------------------- 스킨
class SlimSkin(Skin):
    key = "slim"
    name = "작업표시줄 넓은 바"
    # 두 한도 칸이 제 몫(need_cell×2 ≈ 324px)을 가져가고 남는 만큼이 번갈아 칸이다.
    # ★ **긴 글자는 잘리지 않고 훑어서** 보여 주므로 이 폭을 늘릴 까닭이 없다 —
    #   작업표시줄에서 자리를 덜 먹는 쪽이 낫다. (520 까지 넓혔다가 되돌린 값)
    #   더 줄이면 두 한도 칸의 '23시간 59분 후' 부터 잘린다.
    width = 460
    dockable = True
    # 좁은 바(`MiniSkin`)는 참이다. 아래 build·show·번갈아 칸이 이 값으로 갈린다.
    compact = False
    scoped_every = SCOPED_DEFAULT  # 모델별 글자를 띄우는 주기 (앱 설정, 다시 지어도 남는다)
    _scoped: tuple = ()  # 모델별 한도 (이름, %). 글자 칸 폭을 이것으로 정한다 (`fit`)
    _apart = False  # 바 캐릭터가 글자 앞 제 자리를 받는다 (팩 설정, `cooldown_pack.own_room`)
    _need_built: int | None = None  # 지금 본체를 지을 때 쓴 `_slot_need`

    def fit(self, usage: Usage | None) -> bool:
        if usage is not None:
            self._scoped = tuple((s.label, s.pct) for s in usage.scoped if s.pct is not None)
        return self._need_built is not None and self._slot_need() != self._need_built

    def _slot_need(self) -> int:
        """모델별 글자가 기본 칸(MIN_SLOT)에 안 들어갈 때 필요한 폭. 다 들어가면 0.
        넘치는 이름은 100% 일 때로 재서, 숫자가 오르내려도 바 폭이 흔들리지 않게 한다.
        5시간 한도가 없는 바는 넘치는지도 지금 숫자가 아니라 두 자리일 때로 본다: `Fable` 은 100% 가
        돼도 폭이 그대로이고(그 몇 px 은 칸만 넓힌다, `_slot_stretch`), 긴 이름은 0% 부터 넓다."""
        if self.compact:
            return 0
        hot = any(pct >= SCOPED_HOT for _, pct in self._scoped)
        if self.scoped_tunable() and self.scoped_every < 0 and not hot:
            return 0  # 글자를 안 띄운다
        # 짧은 이름도 캐릭터 제 자리와 나란히 선다. 글자가 늘 떠 있을 때만이다: 가끔 뜨는 글자의 자리를
        # 비워 두면 그동안 캐릭터 옆이 휑하다. 빈 자리가 안 남게 지금 자릿수로 잰다.
        if self._apart and (hot or not self.scoped_tunable() or self.scoped_every == 0):
            return min(MAX_SLOT, max((self.f_small.measure(f"{name} {100 if pct >= 99.5 else 99}%")
                                      for name, pct in self._scoped[:MAX_SLOTS]), default=0))
        long = [self.f_small.measure(f"{name} {MAX_VALUE}") for name, pct in self._scoped[:MAX_SLOTS]
                if self.f_small.measure(f"{name} {99 if self.no_five else pct:.0f}%") > MIN_SLOT]
        return min(MAX_SLOT, max(long, default=0))

    def build(self, parent: tk.Misc) -> None:
        # ★ 같은 스킨을 다시 지을 때(캐릭터·밝기 바꾸기) 지난번에 정한 폭이 남아 있다.
        #   그 위에 또 더하면 바가 끝없이 는다(11-20 마당 폭에서 실제로 겪음).
        #   넓은 바는 늘 클래스에 적힌 폭에서, 좁은 바는 아래에서 글꼴로 다시 잰다.
        self.width = type(self).width
        self.buddy_name, self.buddy_root = cooldown_pack.standing() or (None, None)  # 바 캐릭터 (없으면 클로디)
        self._apart = bool(self.buddy_name) and not self.compact and cooldown_pack.own_room(self.buddy_name, self.buddy_root)
        self.f_label = tkfont.Font(parent, family=KR, size=9)
        self.f_value = tkfont.Font(parent, family=NUM, size=13, weight="bold")
        self.f_small = tkfont.Font(parent, family=KR, size=8)
        self.f_msg = tkfont.Font(parent, family=KR, size=9, weight="bold")

        need = self._need_built = self._slot_need()
        roomy = bool(need) and not self.compact  # 캐릭터와 글자 칸이 따로인 넓은 바

        # 창 높이를 작업표시줄에 맞추고, 그 안에서 세로 배치를 나눈다.
        # 작은 작업표시줄(40px)이든 고배율(60px 이상)이든 같은 비율로 앉는다.
        self.h = taskbar_height()
        row_h = self.f_value.metrics("linespace")
        self.bar_h = 6 if self.h >= 44 else 5
        slack = max(0, self.h - row_h - ROW_GAP - self.bar_h)
        top = slack * 45 // 100  # 위가 조금 좁아야 안정돼 보인다
        self.top_y = top + row_h // 2
        self.bar_y = top + row_h + ROW_GAP
        self.div_top = top
        self.div_bot = self.bar_y + self.bar_h

        # ---- 가로 나누기 ----
        # 최대 길이 문자열을 실제 글꼴로 재서 정한다. **캔버스를 만들기 전에** 재는 까닭은
        # 좁은 바가 이 값으로 제 폭(`self.width`)까지 여기서 정하기 때문이다.
        num_w = self.f_value.measure(MAX_VALUE)
        five_w = self.f_label.measure("5시간") + LV_GAP + num_w  # 숫자 줄 폭
        week_w = self.f_label.measure("주간") + LV_GAP + num_w
        if self.compact:
            # 좁은 바: 남은 시간·모델별 칸을 들어내고 두 숫자 줄과 게이지만 남긴다.
            # 칸 폭 = 그 칸의 숫자 줄 폭 (게이지가 숫자 끝에 맞춰 끝난다).
            x1, cell_1, cell_2 = PAD_L_C, five_w, week_w
            mid_gap = GAP_C if self.buddy_name else MGAP_C
            # 바 캐릭터가 있으면 클로디 틈(MGAP_C)이 빈다 — 두 칸을 GAP_C 로 붙이고
            # 캐릭터는 주간 칸 **오른쪽**에 제 자리(CHAR_C)를 받는다(11-20 「불필요하게 넓다」).
            # 5시간 한도가 없으면 주간 칸이 맨 앞이고, 클로디는 그 오른쪽에 앉는다.
            x2 = x1 if self.no_five else x1 + cell_1 + mid_gap
            week_end = x2 + cell_2
            # 문구는 자리를 따로 안 쓰고 **숫자 줄 위를 덮는다** — 그래서 가로 전체가 칸이다.
            self.right_w = week_end - x1
            if self.buddy_name:
                char_w = int(self.h * CHAR_C)
                self.buddy_box = (week_end + DOT_GAP_C, 0, week_end + DOT_GAP_C + char_w, self.h)
                self.width = self.buddy_box[2] + DOT_GAP_C + DOT_BOX
                mascot_cx = (self.buddy_box[0] + self.buddy_box[2]) // 2
            elif self.no_five:
                self.right_w += MGAP_C  # 문구는 클로디 자리까지 덮는다 (칸 하나로는 좁다)
                self.width = week_end + MGAP_C + DOT_BOX
                mascot_cx = week_end + MGAP_C // 2
            else:
                self.width = week_end + DOT_GAP_C + DOT_BOX
                mascot_cx = (x1 + cell_1 + x2) // 2
            self.dot_spot = (self.width - DOT_BOX // 2, DOT_INSET)
        else:
            need_cell = max(
                self.f_label.measure(label)
                + LV_GAP
                + num_w
                + VR_GAP
                + self.f_small.measure(left)
                for label, left in zip(("5시간", "주간"), MAX_LEFT)
            )
            want_right = max(
                self.f_small.measure(MAX_SCOPED),
                self.f_small.measure(MAX_NOTICE),
                self.f_msg.measure(MAX_ERROR),
            )
            # 가로: [띠] 5시간칸 |GAP| 주간칸 |MGAP(마스코트)| 번갈아칸.
            # 두 한도 칸이 먼저 제 몫을 가져가고, 남는 만큼이 번갈아 칸이다.
            # (상태 점은 오른쪽 위 구석이라 이 줄의 가로를 먹지 않는다)
            avail = self.width - PAD_L - PAD_R - GAP - MGAP
            self.right_w = min(want_right, max(MIN_SLOT, avail - need_cell * 2))
            cell_1 = cell_2 = (avail - self.right_w) // 2
            x1 = PAD_L
            x2 = PAD_L + cell_1 + GAP
            # 5시간 한도가 없으면 그 칸과 틈만 걷어 낸다. 주간 칸부터 오른쪽은 아래 셈을 같이 써서
            # 한도가 있을 때와 px 까지 같다 (12-21 사용자).
            if self.no_five:
                self.width -= x2 - x1
                x2 = x1
            # 모델 이름이 길면 글자 칸을 모델별 글자 폭(`_slot_need`)에 맞추고, 바 캐릭터는 글자 칸 앞
            # 제 자리에서만 논다 (글자와 안 겹친다). 이름이 짧은 보통 때는 폭이 그대로다.
            # ★ 가끔 뜨는 알림·오류 폭으로 재지 말 것. 글자가 오른쪽 정렬이라 짧은 `Fable 21%` 앞이
            #   늘 비어 보인다 (12-21 사용자: 캐릭터 옆 여백이 너무 넓다). 긴 문구는 훑는다.
            if need:
                self.right_w = need + 1  # 왼쪽 테두리 1px
            week_end = x2 + cell_2
            mascot_cx = (week_end + 7 + week_end + MGAP) // 2
            if roomy:
                if self.buddy_name:
                    left = week_end + 8  # 구분선 바로 뒤
                    self.buddy_box = (left, 0, left + Buddy.room_for(self.h), self.h)
                    mascot_cx = (self.buddy_box[0] + self.buddy_box[2]) / 2
                    self.width = self.buddy_box[2] + SLOT_GAP + self.right_w + EDGE_R
                else:
                    self.width = week_end + MGAP + self.right_w + PAD_R
            self.dot_spot = (self.width - DOT_INSET, DOT_INSET)

        shift = (min(round(self.h * CHAR_SHIFT), PAD_R - EDGE_R)
                 if self.buddy_name and not self.compact else 0)
        own_room = bool(self.buddy_name) and (self.compact or roomy)  # 캐릭터 제 자리가 따로 있다
        if not own_room:
            mascot_cx += shift

        self.content_w = self.width

        self.c = tk.Canvas(
            parent, width=self.width, height=self.h, bg=P.bg,
            highlightthickness=0, bd=0,
        )
        self.c.pack(fill="both", expand=True)
        self.due_hover = DueHover(self.c, clear_window=True)

        self.accent = self.c.create_rectangle(0, 0, ACC, self.h, fill=P.track, width=0)

        self.five = None if self.no_five else Cell(self, x1, cell_1, "5시간")
        self.week = Cell(self, x2, cell_2, "주간")
        if not self.compact:
            # 구분선: 5시간|주간, 그리고 주간|마스코트틈 (오른쪽은 마스코트가 가른다)
            # 좁은 바에는 안 긋는다 — 틈과 클로디가 이미 가른다.
            for dx in (week_end + 7,) if self.no_five else (x1 + cell_1 + GAP // 2, week_end + 7):
                self.c.create_line(
                    dx, self.div_top, dx, self.div_bot, fill=P.line, width=1
                )

        # 번갈아 칸은 **아래 정렬** — 글자 밑선을 게이지 아래끝(div_bot)에 맞춘다.
        # 가운데에 띄우면 두 한도 칸의 두 줄 사이에 붕 떠 보인다.
        # 좁은 바는 자리가 없어 **숫자 줄을 덮는다** — 있을 때만 보이고(`_slot_face`)
        # 잠깐 뒤 물러나 숫자를 다시 내준다.
        line = self.f_small.metrics("linespace")
        # ★ 좁은 바의 문구 칸은 **바 높이를 다 쓴다** — 숫자 줄만 덮으면 그 뒤에서 놀던
        #   클로디가 허리에서 잘려 다리만 삐죽 나온다(실제로 그랬다).
        slot_h = self.h if self.compact else (line + SLOT_RISE * 2)
        self.slot_h = slot_h
        self._slot_w = self.right_w  # 글자 칸의 지금 폭 (`_slot_stretch` 가 잠깐 넓힌다)
        # ★ 훑는 글자가 옆으로 흘러넘치지 않게 이 칸만 따로 캔버스로 둔다 (테두리에서 잘림)
        self.slot = tk.Canvas(
            self.c, width=self.right_w, height=slot_h, bg=P.bg,
            highlightthickness=0, bd=0,
        )
        if self.compact:
            self._slot_win = self.c.create_window(
                x1, self.h // 2, window=self.slot, anchor="w", state="hidden"
            )
        else:
            self._slot_right = self.content_w - PAD_R + shift
            self._slot_win = self.c.create_window(
                self._slot_right, self.div_bot + SLOT_RISE,
                window=self.slot, anchor="se",
            )
        # ★ 바 캐릭터가 이 칸에 걸쳐 서므로(넓은 바) 글자에 **바탕색 테두리**를 두른다 —
        #   그림 위에서도 글자가 끊겨 보이지 않게(11-20 지시: 겹쳐도 되나 구분되게).
        self._outline = [
            self.slot.create_text(0, 0, text="", font=self.f_small, fill=P.bg)
            for _ in OUTLINE
        ] if (self.buddy_name and not self.compact) else []
        self.model = self.slot.create_text(
            self.right_w, slot_h / 2, text="" if self.compact else LOADING,
            anchor="w" if self.compact else "e",
            font=self.f_small, fill=P.faint,
        )

        # 클로디는 두 칸 사이 빈 틈 가운데에 앉는다. 노는 상자는 **바 전체**다
        # (완주 축하 폭죽이 바를 가로질러 터진다). 좁은 바는 상태 점 네모 앞까지만 —
        # 그 자리에 뛰어들면 앱이 얹은 네모에 가려 사라진 것처럼 보인다.
        # **맨 마지막에 켠다** — 매 프레임 다시 그리므로 늘 맨 위에 온다.
        box_r = week_end if self.compact else self.content_w - PAD_R
        if self.compact and self.no_five:
            box_r = week_end + MGAP_C
        # 바 캐릭터를 골라 뒀으면 클로디 대신 그 캐릭터가 선다. 이름은 그대로 `self.claudi` —
        # 앱·아래 메서드가 같은 약속으로 부른다(buddy.py 머리).
        # 넓은 바: 클로디 틈부터 오른쪽 끝까지(모델별·알림 칸 위)를 거닌다. 알림 칸에도 겹쳐 그린다.
        # 좁은 바: 주간 칸 오른쪽 제 자리(`buddy_box`)에 선다. 모델 이름이 긴 넓은 바도 제 자리가 따로 있다.
        # 제 자리가 있으면 그림이 그 밖의 숫자·글자를 덮지 않는다(`fenced`). 좁은 바는 자리가 좁아 넓은 그림을 거기에 맞춘다.
        if self.buddy_name:
            box = self.buddy_box if own_room else (week_end + MIN_LEFT, 0, self.content_w - PAD_R, self.h)
            self.claudi = Buddy(self.c, box, self.buddy_name, root=self.buddy_root)
            if self.compact:
                self.claudi.max_w = min(self.claudi.max_w, int(box[2] - box[0]) - 2)  # 테두리 1px 씩
            self.claudi.fenced = own_room
            if not self.compact:
                self.claudi.mirror = self.slot
            self.claudi.word_left = self.word_left
            self.claudi.slot_left = self.slot_left
        else:
            self.claudi = Claudi(self.c, (x1, 0, box_r, self.h))
        self.claudi.home(mascot_cx)
        if self.buddy_name:
            self.claudi.open_play()  # 놀이 자료가 있는 캐릭터만 바 위에서 논다
            self.claudi.open_fine()  # 세부 반응 그림이 있는 캐릭터만 손길마다 다르게 반응한다
        self._slot_init()
        if self.no_five and not self.compact:  # 글자가 늘 떠 있는 바: 첫 글자도 칸에 맞춰 앉힌다
            self._slot = [(LOADING, P.faint, False)]
            self._slot_enter(self._slot_gen, SLOT_FRAMES)
        self.claudi.start()  # 코랄 도트 마스코트 — 통통 튀고 눌리면 폴짝

        if self.five is not None:
            self.five.set(None, "")
        self.week.set(None, "")

    # -------------------------------------------------- 번갈아 뜨는 오른쪽 칸
    # 한 자리를 여럿이 나눠 쓴다. `show()` 가 늘 있는 것들(모델별·적정선)을 세우고,
    # `notice()` 가 있을 때만 알림을 얹는다. 둘은 잇달아 불리므로 **바로 반영하지 않고**
    # 한 박자 뒤(after_idle)에 한 번만 반영한다 — 안 그러면 갱신마다 알림이 사라졌다
    # 다시 붙어 순서가 처음으로 되감긴다.
    # 한 가지가 뜨는 흐름:  들어오기 → 멈춤 → (길면 훑기 → 멈춤) → 나가기 → 다음
    def _slot_init(self) -> None:
        self._slot: list[tuple[str, str, bool]] = []  # (글자, 색, 굵게?)
        self._slot_base: list[tuple[str, str, bool]] = []
        self._slot_notice: tuple[str, str, bool] | None = None
        self._slot_seen: list[tuple[str, str, bool]] = []  # 지난번에 반영한 모델별 글자 (값이 달라졌나)
        self._slot_hot = False  # 모델별 한도 가운데 SCOPED_HOT 이상이 있다
        self._slot_i = 0
        self._slot_on = True
        self._slot_pan = 0.0  # 지금 것이 칸보다 넘치는 폭 (0 이면 훑지 않는다)
        self._slot_pending = None
        # build 가 다시 불려도(테마 전환) 세대는 **올리기만** 한다 — 0 으로 되돌리면
        # 옛 캔버스에 걸려 있던 콜백이 새 세대와 번호가 겹쳐 두 루프가 같이 돈다.
        self._slot_gen = getattr(self, "_slot_gen", 0) + 1

    def _slot_queue(self) -> None:
        if self._slot_pending is None:
            try:
                self._slot_pending = self.slot.after_idle(self._slot_commit)
            except tk.TclError:
                pass

    def _slot_cancel(self) -> None:
        """예약해 둔 반영을 물린다. **`None` 으로 두기만 하면 안 된다** — 그러면
        예약은 그대로 살아 있다가 나중에 옛 목록으로 자리를 덮어쓴다."""
        if self._slot_pending is not None:
            try:
                self.slot.after_cancel(self._slot_pending)
            except (tk.TclError, ValueError):
                pass
            self._slot_pending = None

    def _with_blank(self, items: list) -> list:
        """좁은 바는 문구가 **숫자 자리를 덮으므로** 빈 자리 한 칸을 끼워 번갈아 돌린다 —
        문구를 잠깐 보여 주고 물러나 숫자를 다시 내준다. 넓은 바는 그대로 둔다."""
        if not items or not self.compact:
            return items
        return items + [("", P.faint, False)]

    def _quiet(self) -> bool:
        """모델별 글자를 가끔만 띄울 때인가: 주기가 쓰이는 바이고, 급한 한도도 알림도 없다."""
        return bool(self.scoped_tunable() and self.scoped_every != 0 and self._slot_base
                    and not self._slot_hot and self._slot_notice is None)

    def scoped_tunable(self) -> bool:
        """모델별 글자 주기가 쓰이는 모양인가 (5시간 한도가 있는 넓은 바에 바 캐릭터가 섰을 때만). 메인 화면이 본다.
        5시간 한도가 없으면 무엇을 골라 뒀든 늘 띄운다 (12-21 사용자)."""
        return bool(self.buddy_name and not self.compact and not self.no_five)

    def set_scoped_every(self, sec: int) -> None:
        """모델별 글자 주기를 바꾼다. 칸을 비워 두므로 앱이 이어서 `show()` 로 다시 채운다."""
        if sec == self.scoped_every:
            return
        self.scoped_every = sec
        self._slot_seen = []
        self._slot_clear()

    def _slot_clear(self) -> None:
        """번갈아 칸을 비우고 돌던 흐름을 은퇴시킨다."""
        self._slot = []
        self._slot_gen += 1
        try:
            self.slot.itemconfigure(self.model, text="")
            self._outline_sync()
        except tk.TclError:  # 캔버스가 사라졌다 (스킨·테마 전환)
            pass
        self._slot_face(False)

    def _slot_face(self, on: bool) -> None:
        """좁은 바에서만 — 문구 칸을 숫자 위에 올리거나(참) 물린다(거짓)."""
        if not self.compact:
            return
        try:
            self.c.itemconfigure(self._slot_win, state="normal" if on else "hidden")
        except tk.TclError:  # 캔버스가 사라졌다 (스킨·테마 전환)
            pass

    def _slot_commit(self) -> None:
        self._slot_pending = None
        quiet = self._quiet()
        never = self.scoped_tunable() and self.scoped_every < 0 and not self._slot_hot
        items = [] if never else list(self._slot_base)[:MAX_SLOTS]
        if self._slot_notice is not None:
            items.append(self._slot_notice)
        items = items + [("", P.faint, False)] if quiet and items else self._with_blank(items)
        new = [s for s in self._slot_base if s not in self._slot_seen]  # 값이 달라진 것
        self._slot_seen = list(self._slot_base)
        if items == self._slot:
            if not items:  # 처음부터 띄울 것이 없다: 「불러오는 중」을 걷는다
                self._slot_clear()
            return  # 내용이 그대로면 돌던 자리를 지킨다
        # 알림이 새로 떴으면 순서를 기다리지 않고 그것부터 보여 준다
        fresh = self._slot_notice is not None and self._slot_notice not in self._slot
        now = self._slot[self._slot_i] if self._slot_i < len(self._slot) else None
        self._slot = items
        if not items:
            self._slot_clear()
            return
        # ★ 좁은 바는 뒤에 빈 칸이 붙으므로 '맨 뒤'가 알림이 아니다 — 자리를 찾아 앉힌다.
        if fresh:
            self._slot_i = items.index(self._slot_notice)
        elif quiet:
            # 달라진 값은 한 번 보이고, 아니면 보던 것 그대로. 알림·오류가 막 걷혔으면 비운 채로 둔다
            shown = [s for s in (*new, now) if s in items]
            self._slot_i = items.index(shown[0]) if shown else len(items) - 1
        else:
            self._slot_i = min(self._slot_i, len(items) - 1)
        self._slot_gen += 1  # 돌던 흐름을 은퇴시키고
        self._slot_enter(self._slot_gen, SLOT_FRAMES)  # 지금 것을 곧바로 앉힌다

    def _slot_seat(self) -> tuple[str, str, bool]:
        """지금 차례인 것을 글꼴·자리와 함께 앉히고, 넘치는 폭(`_slot_pan`)을 잰다."""
        text, color, bold = self._slot[min(self._slot_i, len(self._slot) - 1)]
        font = self.f_msg if bold else self.f_small
        # 하염없이 흐르지 않게, 칸의 PAN_MAX 배를 넘는 글자는 … 로 줄여서 들인다
        text = _fit(text, font, int(self.right_w * PAN_MAX))
        self._slot_pan = max(0.0, font.measure(text) - self.right_w)
        self._slot_stretch()
        self.slot.itemconfigure(
            self.model, text=text, font=font,
            # 좁은 바는 문구가 띠 쪽(왼쪽)에서 시작한다 — 숫자를 덮는 자리라
            # 오른쪽에 붙이면 덮다 만 것처럼 보인다.
            anchor="w" if (self._slot_pan or self.compact) else "e",
        )
        self._slot_face(bool(text))
        return text, color, bold

    def _slot_stretch(self) -> None:
        """넓은 바에서 몇 px 만 넘치는 글자는 훑지 않고 칸을 그만큼 넓혀 한 번에 다 보인다.
        오른쪽 여백부터 쓰고 모자라면 왼쪽으로 는다. 클로디는 오른쪽 여백만으로 다 들어가 안 가리고,
        바 캐릭터는 오른쪽 여백을 이미 써서 왼쪽으로 늘지만 칸에도 겹쳐 그려(`mirror`) 안 잘린다."""
        if self.compact:
            return
        grow = 0
        if 0 < self._slot_pan <= STRETCH:
            grow, self._slot_pan = math.ceil(self._slot_pan), 0.0
        if self.right_w + grow != self._slot_w:
            self._slot_w = self.right_w + grow
            self.slot.configure(width=self._slot_w)
            room = max(0, self.width - EDGE_R - self._slot_right)
            self.c.coords(self._slot_win, self._slot_right + min(grow, room), self.div_bot + SLOT_RISE)

    def _slot_paint(self, dx: float = 0.0, dy: float = 0.0, fade: float = 0.0) -> None:
        """`dx` 는 훑은 만큼, `dy` 는 위아래 밀림, `fade` 는 바탕에 스민 정도."""
        if not self._slot:
            return
        color = self._slot[min(self._slot_i, len(self._slot) - 1)][1]
        # 훑을 때(와 좁은 바)는 왼쪽 끝에서 시작한다
        x = dx if (self._slot_pan or self.compact) else self._slot_w
        try:
            self.slot.coords(self.model, x, self.slot_h / 2 + dy)
            self.slot.itemconfigure(
                self.model, fill=_mix(color, self.slot.cget("bg"), fade)
            )
            self._outline_sync()
        except tk.TclError:  # 캔버스가 사라졌다 (스킨·테마 전환)
            pass

    def _outline_sync(self) -> None:
        """글자 테두리(바탕색, 사방 1px)를 지금 글자에 맞춘다. 바 캐릭터가 없으면 없다."""
        if not self._outline:
            return
        x, y = self.slot.coords(self.model)
        cfg = {k: self.slot.itemcget(self.model, k) for k in ("text", "font", "anchor")}
        bg = self.slot.cget("bg")
        for item, (ox, oy) in zip(self._outline, OUTLINE):
            self.slot.coords(item, x + ox, y + oy)
            self.slot.itemconfigure(item, fill=bg, **cfg)
        self.slot.tag_raise(self.model)

    def slot_left(self) -> float | None:
        """알림·오류까지 쳐서 글자 칸이 지금 쓰는 왼쪽 끝(본체 x). 비었고 글자도 다 물러났으면 None."""
        if self.compact:
            return None
        try:
            if (not self._slot or self._slot_blank()) and not self.slot.itemcget(self.model, "text").strip():
                return None
            word = self.word_left()
            if word is not None and self._slot and self._slot[min(self._slot_i, len(self._slot) - 1)] in self._slot_base:
                return word
            return self.c.coords(self._slot_win)[0] - self._slot_w
        except (tk.TclError, IndexError):
            return None

    def word_left(self) -> float | None:
        """모델별 글자가 서는 자리의 왼쪽 끝(본체 x). 가끔만 뜨는 바는 뜰 때의 자리. 띄울 글자가 없으면 None."""
        if self.compact:
            return None
        try:
            right = self.c.coords(self._slot_win)[0]
            if self.no_five:
                box = self.slot.bbox(self.model)
                return right - self._slot_w + max(0, box[0]) if box else None
            if not self._slot_base or self.scoped_tunable() and self.scoped_every < 0 and not self._slot_hot:
                return None
            wide = max(self.f_small.measure(t) for t, *_ in self._slot_base[:MAX_SLOTS])
            return right - (wide if wide <= self._slot_w else self.right_w)
        except (tk.TclError, IndexError):
            return None

    def _slot_after(self, gen: int, ms: int, fn) -> None:
        try:
            self.slot.after(ms, lambda: fn(gen))
        except tk.TclError:
            pass

    def _slot_moves(self) -> bool:
        """흐름을 돌릴 까닭이 있나 — 가짓수가 둘 이상이거나, 하나라도 넘쳐서 훑어야 하거나."""
        return self._slot_on and (len(self._slot) > 1 or self._slot_pan > 0)

    def _slot_enter(self, gen: int, n: int) -> None:
        """아래에서 떠오른다. n=SLOT_FRAMES 면 애니메이션 없이 바로 앉힌다."""
        if gen != self._slot_gen or not self._slot:
            return
        if n <= 0 or n >= SLOT_FRAMES:
            self._slot_seat()
        t = min(1.0, n / SLOT_FRAMES)
        self._slot_paint(dy=SLOT_RISE * (1 - t), fade=1 - t)
        if n < SLOT_FRAMES:
            self._slot_after(gen, SLOT_STEP, lambda g: self._slot_enter(g, n + 1))
        elif self._slot_moves():
            # 빈 칸(좁은 바는 숫자를, 넓은 바는 캐릭터를 온전히 보이는 차례)은 더 오래 머문다
            hold = SLOT_HOLD
            if self._slot_blank():
                hold = BLANK_HOLD if self.compact else self.scoped_every * 1000 - SCOPED_SHOWN
            self._slot_after(gen, PAN_WAIT if self._slot_pan else hold,
                             lambda g: self._slot_pan_step(g, 0))

    def _slot_blank(self) -> bool:
        """지금 차례가 빈 칸인가 (좁은 바에서 숫자를 내준 동안, 넓은 바에서 캐릭터만 보이는 동안)."""
        return not self._slot[min(self._slot_i, len(self._slot) - 1)][0]

    def _slot_pan_step(self, gen: int, n: int) -> None:
        """칸보다 긴 글자를 왼쪽으로 훑는다. 넘치는 게 없으면 곧바로 나간다."""
        if gen != self._slot_gen or not self._slot_moves():
            return
        if self._slot_pan <= 0:
            self._slot_out(gen, 1)
            return
        frames = max(PAN_MIN_FRAMES, int(self._slot_pan / PAN_SPEED * 1000 / SLOT_STEP))
        self._slot_paint(dx=-self._slot_pan * min(1.0, n / frames))
        if n < frames:
            self._slot_after(gen, SLOT_STEP, lambda g: self._slot_pan_step(g, n + 1))
        else:  # 꼬리까지 다 보여 준 채로 잠깐 멈췄다 나간다
            self._slot_after(gen, PAN_WAIT, lambda g: self._slot_out(g, 1))

    def _slot_out(self, gen: int, n: int) -> None:
        """보여 주던 것이 위로 밀리며 바탕에 스민다."""
        if gen != self._slot_gen or not self._slot_moves():
            return
        t = n / SLOT_FRAMES
        self._slot_paint(dx=-self._slot_pan, dy=-SLOT_RISE * t, fade=t)
        if n < SLOT_FRAMES:
            self._slot_after(gen, SLOT_STEP, lambda g: self._slot_out(g, n + 1))
        else:
            self._slot_i = (self._slot_i + 1) % len(self._slot)
            self._slot_enter(gen, 0)

    def status_spot(self) -> tuple[int, int, str]:
        """상태 점·새로고침 링을 놓을 자리(창 기준 한가운데)와 그 자리의 바탕색."""
        return self.dot_spot[0], self.dot_spot[1], self.c.cget("bg")

    # -------------------------------------------------- 클로디 (놀이는 claudi.py 에)
    def react(self, x: float | None = None, y: float | None = None) -> None:
        self.claudi.react(*self.claudi.to_local(self, x, y))

    def absorbed(self) -> bool:
        return self.claudi.absorbed()

    def hold(self, x: float, y: float) -> None:
        self.claudi.hold(*self.claudi.to_local(self, x, y))

    def let_go(self) -> None:
        self.claudi.let_go()

    # -------------------------------------------------- 바탕 두 얼굴
    def _paint(self, bg: str, accent: str) -> None:
        self.c.configure(bg=bg)
        self.slot.configure(bg=bg)  # 번갈아 칸도 같은 바탕이라야 이어져 보인다
        self.c.itemconfigure(self.accent, fill=accent)

    # -------------------------------------------------- 값
    def show(self, usage: Usage, stamp: str) -> None:
        self._paint(P.bg, tone(worst(usage)))
        self.feel(usage)  # 사용량 → 캐릭터 기분 (클로디·바 캐릭터 같이, base.feel)
        m = marks(usage)
        # 좁은 바는 남은 시간을 안 적는다 — 게이지의 '지금쯤' 눈금(┃)이 그 자리를 맡고,
        # 숫자로 보려면 메인 화면 > 사용량 이 있다.
        if self.five is not None:
            self.five.set(usage.five.pct, "" if self.compact else usage.five.left, m.five)
        week_left = "" if self.compact else usage.week.left
        self.week.set(usage.week.pct, week_left, m.week_due)

        # 번갈아 칸에 띄울 것들 — 모델별 한도(Fable 7%)와 알림. **적정선은 넣지 않는다**:
        # 게이지에 눈금(┃)으로 이미 서 있어서 숫자를 또 적을 까닭이 없다.
        # 좁은 바는 모델별 한도도 안 띄운다 — 문구가 숫자를 덮으므로 **알릴 것만** 덮는다.
        self._slot_base = [] if self.compact else [
            (f"{s.label} {s.pct:.0f}%", P.label, False)
            for s in usage.scoped
            if s.pct is not None
        ]
        self._slot_hot = any(s.pct is not None and s.pct >= SCOPED_HOT for s in usage.scoped)
        self._slot_notice = None  # 알림은 곧바로 이어 불리는 notice() 가 다시 얹는다
        self._slot_on = True
        self._slot_queue()
        # 상태 점은 앱이 그린다 (stamp 는 안 쓴다: 시각은 작업표시줄 시계에 있다)

    def show_error(self, text: str, keep_values: bool, stamp: str) -> None:
        self._paint(P.red_bg, P.red)
        self.feel_error()
        # 오류가 번갈아 칸을 통째로 쓴다 (굵게·빨강 한 가지만). 길면 훑어서 다 보여 준다.
        self._slot_cancel()  # 조회 성공으로 예약해 뒀던 반영이 오류를 덮지 않게
        self._slot_base = []
        self._slot_notice = None
        self._slot_on = True
        self._slot_i = 0
        # 값이 남아 있으면(일시적 연결 실패) 좁은 바는 문구와 숫자를 번갈아 보여 준다.
        # 값이 없으면(로그인 막힘) 숫자 자리가 '--' 뿐이라 **문구를 그대로 세워 둔다** —
        # 누르면 로그인 상태 창이 열리므로 그 한 줄이 곧 할 일이다.
        one = [(text, P.red, True)]
        self._slot = one if not keep_values else self._with_blank(one)
        self._slot_gen += 1
        self._slot_enter(self._slot_gen, SLOT_FRAMES)
        if not keep_values:
            if self.five is not None:
                self.five.set(None, "")
            self.week.set(None, "")

    def notice(self, text: str) -> None:
        # 값은 멀쩡한데 알릴 것(핑 실패·놓침)을 번갈아 칸에 호박색으로 끼운다.
        # show() 직후 앱이 부른다 — 빈 문자열이면 그대로 둔다(show() 가 이미 비웠다).
        # 뜨는 순간 순서를 기다리지 않고 먼저 보여 준다(_slot_commit 의 fresh).
        if not text:
            return
        self._slot_notice = (text, P.amber, False)
        self._slot_queue()

    def notice_at(self, x: float, y: float) -> bool:
        # 번갈아 칸이 **지금 알림을 띄우고 있을 때만** (모델별 한도 차례에 누른 것은 아니다)
        slot = getattr(self, "_slot", None) or []
        shown = slot[self._slot_i] if 0 <= self._slot_i < len(slot) else None
        return (self._slot_notice is not None and shown == self._slot_notice
                and inside(self.slot, x, y))


# ---------------------------------------------------------------- 좁은 바
class MiniSkin(SlimSkin):
    """같은 슬림 바를 **폭 절반**으로 줄인 것 (약 226px).

        ┃ 5시간 17%   주간 56%  ◆    ●
        ┃ ▪▪▪▪▫▫▫▫▫  ▪▪▪▪▪▪┃▫▫▫

    남은 시간(`4시간 12분 후`)과 모델별 한도(`Fable 7%`)를 들어내고 숫자·게이지·클로디·
    상태 점만 남긴다. 오류·알림은 자리를 따로 두지 않고 **숫자 줄 위를 잠깐 덮었다가**
    물러나 숫자를 다시 내준다(`_with_blank`·`_slot_face`·`BLANK_HOLD`).
    폭은 글꼴을 재서 `build` 가 정한다 — 여기 값은 재기 전에 쓰는 어림수다.
    """

    key = "mini"
    name = "작업표시줄 좁은 바"
    width = 226
    dockable = True
    compact = True
