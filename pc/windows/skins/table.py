"""
표형 — 한도 하나가 한 줄. 4열(한도 / 사용률 / 게이지 / 초기화까지)로 세로 정렬한다.
모델별 한도도 같은 표의 마지막 한 줄. 값이 없으면 줄 자리는 남기고 안만 비운다.
위계: 사용률 숫자(12pt) > 한도 이름·열 이름·기준 시각(9pt) > 초기화까지 값(8pt).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont

from cooldown_core import Usage, marks

from .base import KR, MARK_W, NUM, P, Skin, dot_unit, inside, mark_x, plus_x, scoped_text, seg_fills, tone, z, zf
from .claudi import Claudi

# 치수는 100% 기준이다. build 첫머리 `_rescale` 이 크기 배율(base.z)대로 다시 잡는다.
_BASE = dict(
    PAD=14,
    # 클로디가 앉는 자리 — 머리말의 제목과 기준 시각 사이 빈 곳
    CLAUDI_W=52, CLAUDI_H=34,
    CHROME=6,  # 라벨이 글자 말고 더 먹는 폭
    GAUGE_W=60, GAUGE_H=8,
    ROW_PAD=2,
)
# 한도 / 사용률 / 게이지 / 초기화까지
# 가장 긴 문자열('Claude Sonnet' · '100%' · '10시간 00분 후')을 재고 글자 상자 여백 6을
# 더해 잡은 폭. 합 288 + 좌우 여백 28 = 316
_COL = (86, 48, 72, 82)
_PLUS = 56  # 요금제를 올렸을 때만 사용률 옆에 서는 `맥스로` 열
SEGS, GAP = 10, 1.5
PAD = CLAUDI_W = CLAUDI_H = CHROME = GAUGE_W = GAUGE_H = ROW_PAD = 0
COL = _COL


def _rescale() -> None:
    globals().update({k: z(v) for k, v in _BASE.items()})
    globals()["COL"] = tuple(z(w) for w in _COL)


_rescale()


class Row:
    """표 한 줄 — 이름 / 사용률 / 눈금 게이지 / 초기화까지."""

    def __init__(self, body: tk.Misc, r: int, name: str = "", plan=None):
        self.plan = plan
        self.plus = None
        if plan is not None:
            self.plus = tk.Label(body, text="", bg=P.bg, fg=P.plus, font=(NUM, zf(10), "bold"), anchor="e")
            self.plus.grid(row=r, column=4, sticky="e", pady=ROW_PAD)
        self.name = tk.Label(body, text=name, bg=P.bg, fg=P.sub, font=(KR, zf(9)), anchor="w")
        self.name.grid(row=r, column=0, sticky="w", pady=ROW_PAD)

        self.pct = tk.Label(
            body, text="--", bg=P.bg, fg=P.faint, font=(NUM, zf(12), "bold"), anchor="e"
        )
        self.pct.grid(row=r, column=1, sticky="e", pady=ROW_PAD)

        self.bar = tk.Canvas(
            body, width=GAUGE_W, height=GAUGE_H, bg=P.bg, highlightthickness=0, bd=0
        )
        self.bar.grid(row=r, column=2, sticky="w", padx=(z(10), 0), pady=ROW_PAD)

        self.left = tk.Label(body, text="", bg=P.bg, fg=P.faint, font=(KR, zf(8)), anchor="e")
        self.left.grid(row=r, column=3, sticky="e", pady=ROW_PAD)

    def rename(self, text: str) -> None:
        self.name.config(text=text)

    def set(self, pct: float | None, left: str, due: float | None = None) -> None:
        color = tone(pct)
        self.pct.config(text="--" if pct is None else f"{pct:.0f}%", fg=color)
        self.left.config(text=left)
        if self.plus is not None:
            self.plus.config(text="" if pct is None else f"{pct * self.plan.ratio:.0f}%")

        # 켜진 한 칸 = 이미 넘긴 10%. 내림이라 꽉 찬 게이지는 100% 뿐이다.
        # (반올림이면 95~100%가 모두 꽉 참으로 보여 한도 소진 여부를 구분 못 한다.)
        # 값이 있으면 아무리 작아도 한 칸은 켠다.
        # 걸친 칸은 걸친 만큼만 채운다 — 눈금과 같은 잣대(`seg_fills`, 메인 화면과 같은 값).
        step = GAUGE_W / SEGS
        self.bar.delete("all")
        cut = plus_x(self.plan, GAUGE_W)
        for i, w in enumerate(seg_fills(pct, SEGS, step, step - GAP)):
            x0 = i * step
            self.bar.create_rectangle(x0, 0, x0 + step - GAP, GAUGE_H, fill=P.gauge, width=0)
            if w > 0:
                self.bar.create_rectangle(x0, 0, x0 + w, GAUGE_H, fill=color, width=0)
            if cut is not None and x0 + step - GAP > cut:  # 전 요금제 한도를 넘긴 자리
                at = max(x0, cut)
                self.bar.create_rectangle(at, 0, x0 + step - GAP, GAUGE_H, fill=P.plus_gauge, width=0)
                if x0 + w > at:
                    self.bar.create_rectangle(at, 0, x0 + w, GAUGE_H, fill=P.plus, width=0)
        # '지금쯤' 눈금 — 칸 사이 틈에 떨어져도 보이게 맨 위에 대비색으로 긋는다
        if due is not None:
            x = mark_x(due, GAUGE_W)
            self.bar.create_rectangle(x, 0, x + MARK_W, GAUGE_H, fill=P.title, width=0)

    def clear(self) -> None:
        """줄 자리는 그대로 두고 안만 비운다 — 해당 한도가 아예 없을 때."""
        self.name.config(text="")
        self.pct.config(text="")
        self.left.config(text="")
        self.bar.delete("all")


class TableSkin(Skin):
    key = "table"
    name = "표형"
    width = 316

    def build(self, parent: tk.Misc) -> None:
        _rescale()
        self.width = z(type(self).width + (_PLUS if self.plan is not None else 0))
        self._kr9 = tkfont.Font(font=(KR, zf(9)))

        # 머리말 — 평소엔 제목, 오류일 땐 같은 자리가 빨간 띠가 된다.
        self.head = tk.Frame(parent, bg=P.bg)
        self.head.pack(fill="x")
        self.accent = tk.Frame(self.head, bg=P.bg, width=z(3))
        self.accent.pack(side="left", fill="y")
        self.head_pad = tk.Frame(self.head, bg=P.bg)
        self.head_pad.pack(fill="x", padx=(PAD - z(3), PAD), pady=(z(13), z(10)))
        self.title = tk.Label(
            self.head_pad, text="클로드 사용량", bg=P.bg, fg=P.title, font=(KR, zf(10), "bold")
        )
        self.title.pack(side="left")
        # 클로디 — 제목 옆 빈자리에서 논다. 축하 폭죽도 이 칸 안에서만 터진다.
        self.pet = tk.Canvas(
            self.head_pad, width=CLAUDI_W, height=CLAUDI_H, bg=P.bg,
            highlightthickness=0, bd=0,
        )
        self.pet.pack(side="left", padx=(z(10), 0))
        self.claudi = Claudi(self.pet, (0, 0, CLAUDI_W, CLAUDI_H), leave=False, unit=dot_unit())
        self.stamp = tk.Label(self.head_pad, text="", bg=P.bg, fg=P.faint, font=(KR, zf(9)))
        self.stamp.pack(side="right")
        self.claudi.start()

        body = tk.Frame(parent, bg=P.bg)
        body.pack(fill="x", padx=PAD, pady=(0, z(14)))
        for i, w in enumerate(COL):
            body.grid_columnconfigure(i, minsize=w)

        # 열 이름 — 게이지 열은 보면 아는 것이라 이름을 두지 않는다.
        hf = (KR, zf(9))
        tk.Label(body, text="한도", bg=P.bg, fg=P.label, font=hf).grid(
            row=0, column=0, sticky="w"
        )
        tk.Label(body, text="사용률", bg=P.bg, fg=P.label, font=hf).grid(
            row=0, column=1, sticky="e"
        )
        tk.Label(body, text="초기화까지", bg=P.bg, fg=P.label, font=hf).grid(
            row=0, column=3, sticky="e"
        )
        span = 4
        if self.plan is not None:
            span = 5
            body.grid_columnconfigure(4, minsize=z(_PLUS))
            tk.Label(body, text=f"{self.plan.base}로", bg=P.bg, fg=P.plus, font=hf).grid(
                row=0, column=4, sticky="e"
            )
        tk.Frame(body, bg=P.line, height=1).grid(
            row=1, column=0, columnspan=span, sticky="ew", pady=(z(3), z(4))
        )

        self.five = None if self.no_five else Row(body, 2, "5시간")
        self.week = Row(body, 3, "주간", self.plan)

        # 모델별 한도 줄과의 구분선. 그 줄이 비면 자리(1px)는 두고 색만 지운다.
        self.model_rule = tk.Frame(body, bg=P.line, height=1)
        self.model_rule.grid(row=4, column=0, columnspan=span, sticky="ew", pady=(z(4), z(4)))

        # 모델별 한도 — 값이 없어도 이 줄은 사라지지 않는다 (창 높이 고정).
        self.model = Row(body, 5)
        # 알림 — 모델 줄의 게이지·초기화까지 두 칸을 함께 쓴다. 알림이 뜬 동안만 게이지를
        # 걷고 그 자리에 놓는다(사용률 숫자는 그대로 남는다). 평소에는 숨겨 둔다.
        self.note = tk.Label(body, text="", bg=P.bg, fg=P.amber, font=(KR, zf(9)), anchor="e")
        self.note.grid(row=5, column=2, columnspan=2, sticky="e", padx=(z(10), 0), pady=ROW_PAD)
        self.note.grid_remove()

        # 줄 높이를 못 박아 둔다. 비어 있는 줄도 같은 높이를 차지한다.
        cell = tkfont.Font(font=(NUM, zf(12), "bold")).metrics("linespace") + z(4)
        for r in (3, 5) if self.no_five else (2, 3, 5):
            body.grid_rowconfigure(r, minsize=max(cell, GAUGE_H) + ROW_PAD * 2)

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
    # 상태 점은 두지 않는다 — 사용률 숫자 색이 이미 같은 말을 한다.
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

    # -------------------------------------------------- 이름 칸에 맞춰 자르기
    def _fit(self, text: str, px: int | None = None) -> str:
        """긴 글자는 그 칸 안에서 잘라 넣는다 (열이 밀려나지 않게)."""
        if px is None:
            px = COL[0] - CHROME
        if self._kr9.measure(text) <= px:
            return text
        while text and self._kr9.measure(text + "…") > px:
            text = text[:-1]
        return text + "…"

    # -------------------------------------------------- 값
    def show(self, usage: Usage, stamp: str) -> None:
        self.feel(usage)  # 사용량 → 클로디 기분 (base.feel)
        self._head_normal()
        m = marks(usage)
        if self.five is not None:
            self.five.set(usage.five.pct, usage.five.left, m.five)
        self.week.set(usage.week.pct, usage.week.left, m.week_due)
        self.stamp.config(text=f"{stamp} 기준")
        self._note_off()

        # 모델별 한도가 없으면 base.scoped_text 가 빈 문자열을 준다 — 그 줄은 비운다.
        if scoped_text(usage, 1):
            top = max(
                (s for s in usage.scoped if s.pct is not None), key=lambda s: s.pct
            )
            self.model.rename(self._fit(top.label))
            self.model.set(top.pct, top.left)
            self.model_rule.configure(bg=P.line)
        else:
            self.model.clear()
            self.model_rule.configure(bg=P.bg)

    def show_error(self, text: str, keep_values: bool, stamp: str) -> None:
        self.feel_error()
        self._head_error(text)
        if not keep_values:
            self.stamp.config(text=f"{stamp} 기준")
            if self.five is not None:
                self.five.set(None, "")
            self.week.set(None, "")
            self.model.clear()
            self.model_rule.configure(bg=P.bg)
        self._note_off()

    def _note_off(self) -> None:
        self.note.grid_remove()
        self.model.bar.grid()
        self.model.left.grid()

    def notice(self, text: str) -> None:
        # 값은 멀쩡한데 알릴 것(자동 시작 놓침)을 모델 줄 오른쪽(게이지·초기화까지 자리)에
        # 호박색으로. 제목 자리에 두면 사용량 경고처럼 읽힌다. show() 가 그 자리를 되돌린
        # 직후 앱이 부른다. 빈 문자열이면 그대로 둔다.
        if not text:
            return
        self.model.bar.grid_remove()
        self.model.left.grid_remove()
        self.note.config(text=self._fit(text, COL[2] + COL[3] - z(10) - CHROME))
        self.note.grid()

    def notice_at(self, x: float, y: float) -> bool:
        return inside(self.note, x, y)
