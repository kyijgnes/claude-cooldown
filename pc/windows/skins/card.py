"""
카드형 — 여백을 두고 숫자를 크게 앞세운 기본 모양.
위계: 숫자(24pt) > 남은시간(10pt) > 항목 이름(9pt). 게이지는 3px 선으로 절제.

주간 줄에는 '지금쯤 29% · 알맞음' 이 오른쪽에 붙고, 게이지의 그 자리에 눈금이 선다.
"""

from __future__ import annotations

import tkinter as tk

from cooldown_core import Pace, Usage, marks

from .base import KR, MARK_W, NUM, P, Skin, dot_unit, fill_w, inside, mark_x, pace_color, plus_x, scoped_text, tone, z, zf
from .claudi import Claudi

# 치수는 100% 기준이다. build 첫머리 `_rescale` 이 크기 배율(base.z)대로 다시 잡는다.
_BASE = dict(
    PAD=18,
    # 클로디가 앉는 자리 — 머리말의 제목과 기준 시각 사이 빈 곳
    CLAUDI_W=52, CLAUDI_H=34,
    BAR_H=3,  # 게이지 두께
    BAR_TOP=3,  # 게이지 위 여백 (눈금이 위아래로 삐져나올 자리를 캔버스 안에 둔다)
    BAR_BOX=9,  # 게이지 칸 전체 높이
)
PAD = CLAUDI_W = CLAUDI_H = BAR_H = BAR_TOP = BAR_BOX = 0


def _rescale() -> None:
    globals().update({k: z(v) for k, v in _BASE.items()})


_rescale()


class Section:
    """한 한도 덩어리 — 이름 / 큰 숫자 + 남은시간 / 얇은 게이지."""

    def __init__(self, parent: tk.Misc, label: str, inner: int, hint: bool = False, plan=None):
        self.inner = inner
        self.plan = plan  # 요금제를 올렸으면 전 요금제 기준도 적는다 (주간만)
        box = tk.Frame(parent, bg=P.bg)
        box.pack(fill="x", padx=PAD)

        head = tk.Frame(box, bg=P.bg)
        head.pack(fill="x")
        tk.Label(head, text=label, bg=P.bg, fg=P.label, font=(KR, zf(9)), anchor="w").pack(
            side="left"
        )
        # 속도 자리 — 주간에만 둔다. 5시간 창은 앞쪽에 몰아 쓰는 게 정상이라 뜻이 없다.
        self.verdict = self.due = None
        if hint:
            self.verdict = tk.Label(head, text="", bg=P.bg, fg=P.faint, font=(KR, zf(9)))
            self.verdict.pack(side="right")
            self.due = tk.Label(head, text="", bg=P.bg, fg=P.label, font=(KR, zf(9)))
            self.due.pack(side="right", padx=(0, z(7)))

        row = tk.Frame(box, bg=P.bg)
        row.pack(fill="x")
        self.value = tk.Label(row, text="--", bg=P.bg, fg=P.faint, font=(NUM, zf(24), "bold"))
        self.value.pack(side="left")
        self.plus = None
        if plan is not None:
            self.plus = tk.Label(row, text="", bg=P.bg, fg=P.plus, font=(KR, zf(9), "bold"), padx=0)
            self.plus.pack(side="left", anchor="s", padx=(z(2), 0), pady=(0, z(9)))
        self.left = tk.Label(row, text="", bg=P.bg, fg=P.sub, font=(KR, zf(10)))
        self.left.pack(side="right", anchor="s", pady=(0, z(9)))

        # 바탕은 P.bg 다 — 게이지 띠(P.gauge)는 안에 직접 그린다. 눈금이 띠 위아래로
        # 조금 삐져나와야 채워진 색 위에서도 눈에 걸린다.
        self.bar = tk.Canvas(
            box, height=BAR_BOX, width=inner, bg=P.bg, highlightthickness=0, bd=0
        )
        self.bar.pack(fill="x")

    def set(
        self,
        pct: float | None,
        left: str,
        p: Pace | None = None,
        due: float | None = None,
    ) -> None:
        # p(주간 속도)는 '지금쯤/판정' 글자 + 눈금에 쓰고, due(5시간)는 눈금에만 쓴다.
        color = tone(pct)
        self.value.config(text="--" if pct is None else f"{pct:.0f}%", fg=color)
        self.left.config(text=left, fg=P.sub if pct is not None else P.faint)

        if self.plus is not None:
            self.plus.config(text=self.plan.text(pct))
        if self.due is not None:
            self.due.config(text="" if p is None else f"적정선 {p.due:.0f}%")
            self.verdict.config(
                text="" if p is None else p.verdict,
                fg=P.faint if p is None else pace_color(p.level),
            )

        self.bar.delete("all")
        # 배치 전에는 winfo_width() 가 0 이 아니라 **1** 을 돌려준다.
        # `or` 로 받으면 1 이 참이라 폴백이 죽고, 게이지가 0.4px 로 그려진 뒤
        # 다음 조회(최대 5분)까지 그대로 남는다. 디자인을 바꿀 때 이 경로를 탄다.
        measured = self.bar.winfo_width()
        width = measured if measured > 1 else self.inner
        y0, y1 = BAR_TOP, BAR_TOP + BAR_H
        self.bar.create_rectangle(0, y0, width, y1, fill=P.gauge, width=0)
        cut = plus_x(self.plan, width)
        if cut is not None:
            self.bar.create_rectangle(cut, y0, width, y1, fill=P.plus_gauge, width=0)
        if pct is not None:
            end = fill_w(pct, width)
            self.bar.create_rectangle(0, y0, end, y1, fill=color, width=0)
            if cut is not None and end > cut:
                self.bar.create_rectangle(cut, y0, end, y1, fill=P.plus, width=0)
        mark_due = p.due if p is not None else due
        if mark_due is not None:
            x = mark_x(mark_due, width)
            self.bar.create_rectangle(x, 0, x + MARK_W, BAR_BOX, fill=P.title, width=0)


class CardSkin(Skin):
    key = "card"
    name = "카드형"
    width = 260
    PLUS_W = 40  # 요금제를 올렸을 때 더 넓힌다 (`100%  맥스 200%  23시간 59분 후` 가 한 줄에 들어가게)

    def build(self, parent: tk.Misc) -> None:
        _rescale()
        self.width = z(type(self).width + (self.PLUS_W if self.plan is not None else 0))
        inner = self.width - PAD * 2

        # 머리말 — 평소엔 제목, 오류일 땐 빨간 띠. 높이는 그대로 유지된다.
        self.head = tk.Frame(parent, bg=P.bg)
        self.head.pack(fill="x", pady=(0, z(4)))
        self.accent = tk.Frame(self.head, bg=P.bg, width=z(3))
        self.accent.pack(side="left", fill="y")
        self.head_pad = tk.Frame(self.head, bg=P.bg)
        self.head_pad.pack(fill="x", padx=(PAD - z(3), PAD), pady=(z(15), z(9)))
        self.title = tk.Label(
            self.head_pad, text="클로드 사용량", bg=P.bg, fg=P.title, font=(KR, zf(10), "bold"),
            padx=0,
        )
        self.title.pack(side="left")
        # 기준 시각을 클로디보다 먼저 싼다. 오류 문구가 길어 머리말이 모자라면 시각이 아니라
        # 클로디 칸이 좁아진다(`눌러서 다시 연결 · 03:07 기준` 까지는 둘 다 다 들어간다).
        self.stamp = tk.Label(
            self.head_pad, text="", bg=P.bg, fg=P.faint, font=(KR, zf(9)), padx=0
        )
        self.stamp.pack(side="right")
        # 클로디 — 제목 옆 빈자리에서 논다. 축하 폭죽도 이 칸 안에서만 터진다.
        self.pet = tk.Canvas(
            self.head_pad, width=CLAUDI_W, height=CLAUDI_H, bg=P.bg,
            highlightthickness=0, bd=0,
        )
        self.pet.pack(side="left", padx=(z(6), 0))
        self.claudi = Claudi(self.pet, (0, 0, CLAUDI_W, CLAUDI_H), leave=False, unit=dot_unit())
        self.claudi.start()

        self.five = None
        if not self.no_five:
            self.five = Section(parent, "5시간 한도", inner)
            tk.Frame(parent, bg=P.bg, height=z(14)).pack()
        self.week = Section(parent, "주간 한도", inner, hint=True, plan=self.plan)

        tk.Frame(parent, bg=P.line, height=1).pack(fill="x", padx=PAD, pady=(z(18), 0))

        foot = tk.Frame(parent, bg=P.bg)
        foot.pack(fill="x", padx=PAD, pady=(z(9), z(15)))
        self.foot_label = tk.Label(foot, text="", bg=P.bg, fg=P.label, font=(KR, zf(9)))
        self.foot_label.pack(side="left")
        self.foot_value = tk.Label(foot, text="", bg=P.bg, fg=P.sub, font=(KR, zf(9)))
        self.foot_value.pack(side="left", padx=(z(7), 0))
        self.note = tk.Label(foot, text="불러오는 중", bg=P.bg, fg=P.faint, font=(KR, zf(9)))
        self.note.pack(side="right")

    # -------------------------------------------------- 클로디 (놀이는 claudi.py 에)
    def react(self, x: float | None = None, y: float | None = None) -> None:
        self.claudi.react(*self.claudi.to_local(self, x, y))

    def absorbed(self) -> bool:
        return self.claudi.absorbed()

    def hold(self, x: float, y: float) -> None:
        self.claudi.hold(*self.claudi.to_local(self, x, y))

    def let_go(self) -> None:
        self.claudi.let_go()

    # -------------------------------------------------- 머리말 두 얼굴
    def _head_normal(self) -> None:
        # 클로디 칸도 같이 칠한다 — 눈을 바탕색으로 파내므로 안 맞추면 눈이 사라진다
        for w in (self.head, self.head_pad, self.title, self.stamp, self.pet):
            w.configure(bg=P.bg)
        self.accent.configure(bg=P.bg)
        self.title.configure(text="클로드 사용량", fg=P.title)
        self.stamp.configure(fg=P.faint)

    def _head_error(self, text: str) -> None:
        for w in (self.head, self.head_pad, self.title, self.stamp, self.pet):
            w.configure(bg=P.red_bg)
        self.accent.configure(bg=P.red)
        self.title.configure(text=text, fg=P.red)
        self.stamp.configure(fg=P.red_dim)

    # -------------------------------------------------- 값
    def show(self, usage: Usage, stamp: str) -> None:
        self.feel(usage)  # 사용량 → 클로디 기분 (base.feel)
        self._head_normal()
        m = marks(usage)
        if self.five is not None:
            self.five.set(usage.five.pct, usage.five.left, due=m.five)
        self.week.set(usage.week.pct, usage.week.left, m.week)
        self.stamp.config(text=f"{stamp} 기준")

        text = scoped_text(usage)
        self.foot_label.config(text="모델별" if text else "")
        self.foot_value.config(text=text)
        self.note.config(text="")

    def show_error(self, text: str, keep_values: bool, stamp: str) -> None:
        self.feel_error()
        self._head_error(text)
        if not keep_values:
            self.stamp.config(text=f"{stamp} 기준")
            if self.five is not None:
                self.five.set(None, "")
            self.week.set(None, "")
            self.foot_label.config(text="")
            self.foot_value.config(text="")
        self.note.config(text="")

    def notice(self, text: str) -> None:
        # 값은 멀쩡한데 알릴 것(자동 시작 놓침)을 꼬리말 오른쪽에 호박색으로. show()/
        # show_error() 가 note 를 비운 직후 앱이 부른다 — 빈 문자열이면 그대로 둔다.
        if not text:
            return
        self.note.config(text=text, fg=P.amber)

    def notice_at(self, x: float, y: float) -> bool:
        return bool(self.note.cget("text")) and inside(self.note, x, y)
