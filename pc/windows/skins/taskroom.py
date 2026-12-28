"""
위젯 옆 작업표시줄의 빈 자리 재기 (`stage.py` 가 씀).

- 창 네모(`MSTaskListWClass` 등)는 윈도우 11 에서 실제 아이콘과 안 맞는다(12-28 실측: 아이콘은 583 까지인데 창은 319).
  그래서 접근성 정보(UI 자동화)로 단추 하나하나의 네모를 읽는다. 다른 프로그램이 띠 위에 얹은 작은 창도 뺀다.
- ★ 읽는 데 수십 ms 가 들고 탐색기가 바쁘면 더 걸린다. 일꾼 스레드가 읽고 화면은 마지막 답만 본다(`side`).
  못 읽었으면 빈 자리가 없는 것으로 친다: 아이콘을 가리느니 물건이 안 나온다.
"""

from __future__ import annotations

import sys
import threading
import time

EDGE = 8            # 아이콘·시계·위젯에서 이만큼 띄운다
NARROW = 4          # 바 오른쪽에 세우는 옷장이 양옆에서 띄우는 폭
WIDE = 150          # 이만큼은 돼야 캐릭터가 걸어 다닌다
FRESH = 2.0         # 노는 동안 다시 재는 사이 (초)
STALE = 30.0        # 아무 일 없을 때 다시 재는 사이


def free_side(bar, band, busy, cap: float) -> tuple[float, float] | None:
    """바(l, t, r, b)에서 가장 가까운 빈틈 (왼쪽 끝, 오른쪽 끝), 바 쪽 끝에서 `cap` 까지. 없으면 None.
    `band` 작업표시줄 네모, `busy` 는 가려선 안 되는 [(왼쪽, 오른쪽)]. 놀 만큼(`WIDE`) 넓은 틈이 있으면 그중 가까운 것,
    없으면 가장 넓은 것. 다른 프로그램의 위젯이 바에 바로 붙어 있으면 그 너머가 된다."""
    l, _, r, _ = bar
    gaps, at = [], band[0]
    for a, b in sorted([*busy, (l, r), (band[2], band[2])]):
        lo, hi = at + (EDGE if at > band[0] else 0), a - EDGE
        if hi > lo:
            gaps.append((lo, hi))
        at = max(at, b)
    if not gaps:
        return None
    far = lambda g: l - g[1] if g[1] <= l else g[0] - r  # noqa: E731
    roomy = [g for g in gaps if g[1] - g[0] >= WIDE]
    lo, hi = min(roomy, key=far) if roomy else max(gaps, key=lambda g: g[1] - g[0])
    return (max(lo, hi - cap), hi) if hi <= l else (lo, min(hi, lo + cap))


def right_gap(bar, band, busy) -> tuple[float, float] | None:
    """바 오른쪽 바로 옆의 빈틈 (왼쪽 끝, 오른쪽 끝). 옷장 하나 세울 자리라 띄우는 폭이 좁다. 없으면 None."""
    r = bar[2]
    if any(a < r < b for a, b in busy):
        return None
    hi = min([band[2], *(a for a, _ in busy if a >= r)]) - NARROW
    return (r + NARROW, hi) if hi > r + NARROW else None


def _buttons(hwnd: int) -> list[tuple[float, float]] | None:
    """작업표시줄 단추들의 (왼쪽, 오른쪽). 띠 네모와의 비율로 옮겨 화면 배율이 달라도 맞는다."""
    import ctypes as C
    from ctypes import wintypes as wt

    class GUID(C.Structure):
        _fields_ = [("a", C.c_ulong), ("b", C.c_ushort), ("c", C.c_ushort), ("d", C.c_ubyte * 8)]

    def guid(text):
        g = GUID()
        C.windll.ole32.CLSIDFromString(C.c_wchar_p(text), C.byref(g))
        return g

    def call(obj, i, *args):
        """i 째 메서드. 실패하면 OSError."""
        table = C.cast(obj, C.POINTER(C.POINTER(C.c_void_p)))[0]
        fn = C.WINFUNCTYPE(C.HRESULT, C.c_void_p, *(type(a) if not hasattr(a, "_obj") else C.c_void_p
                                                    for a in args))(table[i])
        fn(obj, *args)

    def release(obj):
        if obj:
            table = C.cast(obj, C.POINTER(C.POINTER(C.c_void_p)))[0]
            C.WINFUNCTYPE(C.c_ulong, C.c_void_p)(table[2])(obj)

    def rect(el):
        r = wt.RECT()
        call(el, 43, C.byref(r))            # get_CurrentBoundingRectangle
        return r

    ole = C.windll.ole32
    ole.CoInitializeEx(None, 0)
    ui, root, every, found = (C.c_void_p() for _ in range(4))
    try:
        clsid, iid = guid("{FF48DBA4-60EF-4201-AA87-54103EEF594E}"), guid("{30CBE57D-D9D0-452A-AB13-7AC5AC4825EE}")
        if ole.CoCreateInstance(C.byref(clsid), None, 1, C.byref(iid), C.byref(ui)) or not ui:
            return None
        call(ui, 6, wt.HWND(hwnd), C.byref(root))       # ElementFromHandle
        call(ui, 21, C.byref(every))                    # CreateTrueCondition
        call(root, 6, C.c_int(4), every, C.byref(found))    # FindAll(자손)
        n = C.c_int()
        call(found, 3, C.byref(n))
        whole, mine = rect(root), wt.RECT()
        C.windll.user32.GetWindowRect(wt.HWND(hwnd), C.byref(mine))
        k = (mine.right - mine.left) / max(1, whole.right - whole.left)
        out = []
        for i in range(n.value):
            el = C.c_void_p()
            call(found, 4, C.c_int(i), C.byref(el))
            try:
                r = rect(el)
            finally:
                release(el)
            wide = r.right - r.left
            if 0 < wide < (whole.right - whole.left) / 2 and r.bottom > r.top:   # 띠 전체를 감싸는 틀은 뺀다
                out.append((mine.left + (r.left - whole.left) * k, mine.left + (r.right - whole.left) * k))
        return out
    except OSError:
        return None
    finally:
        for obj in (found, every, root, ui):
            release(obj)
        ole.CoUninitialize()


def _bands() -> list[tuple[int, tuple]]:
    """작업표시줄들 [(창, 네모)] (모니터마다 하나)."""
    import win32gui

    out = []
    for name in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
        h = 0
        while h := win32gui.FindWindowEx(0, h, name, None):
            if win32gui.IsWindowVisible(h):
                out.append((h, win32gui.GetWindowRect(h)))
    return out


def _others(band, skip) -> list[tuple[float, float]]:
    """다른 프로그램이 띠 위에 얹어 둔 작은 맨 위 창들의 (왼쪽, 오른쪽)."""
    import os

    import win32gui
    import win32process

    from . import wins

    u, me, out = wins._user32(), os.getpid(), []

    def each(h, _):
        try:
            if h in skip or not win32gui.IsWindowVisible(h) or not win32gui.GetWindowLong(h, -20) & 8:
                return True
            l, t, r, b = win32gui.GetWindowRect(h)
            if (r > band[0] and l < band[2] and b > band[1] + 2 and t < band[3] - 2 and r - l > 4
                    and b - t <= (band[3] - band[1]) * 4 and r - l < (band[2] - band[0]) / 2
                    and win32process.GetWindowThreadProcessId(h)[1] != me and not wins._cloaked(h)):
                out.append((l, r))
        except Exception:  # noqa: BLE001  그사이 닫힌 창
            pass
        return True

    if u is not None:
        win32gui.EnumWindows(each, None)
    return out


def measure(bar) -> tuple[tuple, list] | None:
    """바가 얹힌 작업표시줄의 (네모, 가려선 안 되는 [(왼쪽, 오른쪽)]). 작업표시줄 위가 아니면 None."""
    if sys.platform != "win32":
        return None
    try:
        bands = _bands()
        mid = (bar[0] + bar[2]) / 2, (bar[1] + bar[3]) / 2
        for hwnd, band in bands:
            if band[0] <= mid[0] <= band[2] and band[1] <= mid[1] <= band[3] and band[2] - band[0] > band[3] - band[1]:
                got = _buttons(hwnd)
                if not got:                 # 단추를 하나도 못 읽었다: 모르는 것으로 친다
                    return None
                return band, got + _others(band, {h for h, _ in bands})
    except Exception:  # noqa: BLE001  못 재면 빈 자리가 없는 것
        pass
    return None


class TaskRoom:
    """마지막으로 잰 빈 자리. `ask` 가 일꾼을 부르고 `side` 는 바로 답한다."""

    def __init__(self, look=measure):
        self.look = look
        self.got: tuple | None = None       # (띠, 가려선 안 되는 곳들)
        self.at = -1e9
        self.bar = None
        self._busy = False

    def ask(self, bar, soon: bool) -> None:
        """낡았으면 다시 잰다. `soon` 은 노는 중이라 자주."""
        now = time.monotonic()
        if self.bar is not None and bar[1::2] != self.bar[1::2]:    # 띠에서 떼었다: 옛 답은 안 쓴다
            self.got, self.at = None, -1e9
        if self._busy or now - self.at < (FRESH if soon else STALE) and bar == self.bar:
            return
        if now - self.at < 0.5:             # 끄는 동안 자리마다 재지 않게
            return
        self._busy, self.at, self.bar = True, now, tuple(bar)
        threading.Thread(target=self._work, args=(tuple(bar),), daemon=True).start()

    def _work(self, bar) -> None:
        try:
            self.got = self.look(bar)
        finally:
            self._busy = False

    def _seen(self, bar) -> tuple | None:
        got = self.got
        return got if got is not None and got[0][1] <= (bar[1] + bar[3]) / 2 <= got[0][3] else None

    def side(self, bar, cap: float) -> tuple[float, float] | None:
        got = self._seen(bar)
        return None if got is None else free_side(bar, *got, cap)

    def beside(self, bar) -> tuple[float, float] | None:
        got = self._seen(bar)
        return None if got is None else right_gap(bar, *got)
