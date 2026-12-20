"""
클로드 쿨다운 — 바탕화면 위젯 + 시작표시줄 아이콘 (Windows)
=============================================================
pip install -r ../requirements.txt

실행:  pythonw cooldown_app.py      (검은 콘솔 창 없이)
확인:  python  ../cooldown_core.py  (응답 원본 JSON)

- 작업표시줄 트레이 아이콘을 누르면 메인 화면이 뜬다.
- 위젯은 드래그로 옮기고, 위치는 저장된다. 클로디 밖을 누르면 메인 화면(cooldown_main.py), 우클릭은 꼭 필요한 메뉴만.
- 메인 화면 > 위젯 모양 에서 모양을 바꾼다 (skins/ 폴더).
- 메인 화면 > 앱 설정 > 윈도우 켤 때 자동 실행 을 켜면 시작 프로그램에 등록된다.
"""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import cooldown_env  # noqa: E402

# ★★ tkinter·PIL(ImageTk) 보다 **먼저** 부른다. 오염된 셸에서 띄워지면(클로드 세션 아래,
#   또는 다른 PyInstaller 앱이 물려준 환경) 없어진 `_tcl_data` 폴더에서 Tcl 을 찾다가
#   `Can't find a usable init.tcl` 로 창이 아예 안 뜬다. 자세한 것은 `cooldown_env`.
_ENV_HEALED = cooldown_env.heal_self()

import atexit  # noqa: E402
import faulthandler  # noqa: E402
import json  # noqa: E402
import queue  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
import tkinter as tk  # noqa: E402
import tkinter.font as tkfont  # noqa: E402
import traceback  # noqa: E402
from datetime import datetime  # noqa: E402
from tkinter import filedialog, messagebox  # noqa: E402

import pystray  # noqa: E402
from PIL import Image, ImageDraw, ImageFont, ImageTk  # noqa: E402

from cooldown_core import (  # noqa: E402
    DAY_PP,
    MIN_INTERVAL,
    ConnectionFailed,
    LoginRequired,
    TokenStale,
    Usage,
    UsageError,
    fetch,
    marks,
    settle,
    token_expiry,
    token_stale,
)

import cooldown_api  # noqa: E402  API 키로 부른 것의 비용(기록이 있는 PC 만)
import cooldown_cli  # noqa: E402  클로드 코드(npm) 새 버전이 나오면 바로 받기
import cooldown_job  # noqa: E402  세션에서 띄워져도 클로드 데스크톱과 같이 죽지 않게
import cooldown_login  # noqa: E402
import cooldown_ping  # noqa: E402
import cooldown_push  # noqa: E402
import cooldown_reboot  # noqa: E402  윈도우 업데이트가 묻지도 않고 재시작하는 것
import cooldown_remote  # noqa: E402
import cooldown_stats  # noqa: E402
import cooldown_update  # noqa: E402  [업데이트 대기] 클로드가 고쳐지면 지운다
import cooldown_leftover  # noqa: E402  [남은 식구] 클로드가 고쳐지면 지운다
import cooldown_newver  # noqa: E402  쿨다운 자기 새 버전 알림
import cooldown_selfupdate  # noqa: E402  쿨다운 자기 새 버전 받아 옆에 풀고 바꿔 켜기
import cooldown_pack  # noqa: E402  바 캐릭터 그림 폴더(바뀌면 다시 그림)
import cooldown_dino  # noqa: E402  클로디를 아주 오래 꾹 누르면 뜨는 공룡 점프
import skins  # noqa: E402
from cooldown_dino_view import DinoBoard  # noqa: E402
from cooldown_main import MainScreen  # noqa: E402  메인 화면(사용량 세부 + 모든 설정)
from skins.base import (  # noqa: E402
    KR,
    AwayWatch,
    MARK_W,
    NUM,
    P,
    ZOOMS,
    fill_w,
    mark_x,
    pace_color,
    set_palette,
    set_zoom,
    tone,
)
from skins.slim import SCOPED_DEFAULT, SCOPED_EVERY  # noqa: E402

HOME = os.path.expanduser("~")
STATE_PATH = os.path.join(HOME, ".claude_cooldown_widget.json")
EXPORT_PATH = os.path.join(HOME, ".claude_cooldown.json")
SUMMON_PATH = os.path.join(HOME, ".claude_cooldown.summon")
STARTUP_LNK = os.path.join(
    os.environ.get("APPDATA", HOME),
    r"Microsoft\Windows\Start Menu\Programs\Startup",
    "클로드 쿨다운.lnk",
)

# ---------------------------------------------------------------- 블랙박스
# pythonw·exe(--windowed) 로 돌면 콘솔이 없어 오류가 **어디에도 안 남는다** —
# 앱이 소리 없이 사라져도 원인을 알 길이 없었다. 그래서 켜고·끄고·죽는 순간을
# 여기 한 줄씩 남긴다. 다음에 또 꺼지면 이 파일부터 본다.
#   '종료 — …' 줄 없이 다음 '시작' 이 나오면 = 밖에서 죽임(또는 갑작스런 종료),
#   'Fatal Python error' 뭉치가 있으면 = 파이썬이 스스로 abort (faulthandler 가 남김).
APPLOG_PATH = os.path.join(HOME, ".claude_cooldown_app.log")
APPLOG_KEEP = 400  # 시작할 때 이 줄 수만 남기고 줄인다
_applog_file = None


def open_applog() -> None:
    """로그를 열어 둔다. 돌아가는 동안엔 덧붙이기만 하고, 줄이는 건 시작할 때 한 번.
    faulthandler 가 같은 파일 핸들로 C 스택까지 쏟아부으므로 열어 둔 채로 둔다."""
    global _applog_file
    try:
        if os.path.exists(APPLOG_PATH):
            with open(APPLOG_PATH, encoding="utf-8", errors="replace") as f:
                keep = f.read().splitlines()[-APPLOG_KEEP:]
            with open(APPLOG_PATH, "w", encoding="utf-8") as f:
                f.write("\n".join(keep) + "\n")
        _applog_file = open(APPLOG_PATH, "a", encoding="utf-8", buffering=1)
    except OSError:
        _applog_file = None


def applog(line: str) -> None:
    if _applog_file is None:
        return
    try:
        _applog_file.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {line}\n")
        _applog_file.flush()
    except (OSError, ValueError):
        pass


def install_crash_log() -> None:
    """죽는 길을 전부 로그로 모은다. 콘솔이 없어도 흔적이 남게."""
    open_applog()
    if _applog_file is not None:
        try:
            # 파이썬이 통째로 죽을 때(abort·세그폴트) 마지막 스택을 남긴다.
            # 어젯밤 c0000409(FATAL_APP_EXIT) 같은 게 이 길로 잡힌다.
            faulthandler.enable(file=_applog_file)
        except (OSError, ValueError, RuntimeError):
            pass

    def on_uncaught(exc_type, exc, tb):
        applog("치명적 오류\n" + "".join(traceback.format_exception(exc_type, exc, tb)).rstrip())

    def on_thread_error(args):
        name = getattr(args.thread, "name", "?")
        applog(
            f"스레드 오류 ({name})\n"
            + "".join(
                traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)
            ).rstrip()
        )

    sys.excepthook = on_uncaught
    threading.excepthook = on_thread_error
    # quit() 은 os._exit 로 끝내므로 여기까지 오면 '메뉴로 끝낸 게 아닌' 종료다
    atexit.register(lambda: applog("종료 — 인터프리터 정리"))


WARN_AT = 80  # 한도가 이 % 를 넘으면 알림
WARN_CLEAR = 70  # 이 아래로 내려가면 알림 재무장
RETRY_FIRST = 20  # 연결이 끊겼을 때 첫 재시도까지 (초)
# [업데이트 대기] 클로드 업데이트가 밀려 있는지 보는 간격. 남의 서버가 아니라 내 PC를
# 보는 것이라 자주 해도 무해하지만, 한 번에 0.6초쯤 걸리므로 5분이면 충분하다.
UPDATE_EVERY = 300
# [업데이트 대기] 자동 적용을 버전마다 몇 번까지 · 실패한 뒤 얼마나 띄우고 다시 할지.
# **되풀이를 막는 빗장이자, 한 번 어긋났다고 하루를 버리지 않게 하는 여유다.**
AUTO_TRIES = 3
AUTO_RETRY_GAP = 1800  # 초 (30분)
# [오래 도는 작업] 세션 아래에서 도는 것을 얼마나 자주 볼지 · 얼마나 오래 돌면 알릴지.
# 한 번 보는 데 `cooldown_update.BUSY_SAMPLE`(3초)이 걸리므로 자주 할 일이 아니다.
JOBS_EVERY = 300
# ★ 작업 규칙(`CLAUDE.md` ③-2)이 백그라운드에 두는 천장과 맞춘다 — 빌드·크롤링·남의 세션
#   기다리기가 2시간이다. 그보다 오래 돌고 있으면 한도 대기이거나 잊고 켜 둔 것이다.
#   짧게 잡으면 멀쩡히 도는 빌드마다 알림이 떠 잔소리가 된다.
LONG_JOB_MIN = 120  # 이만큼 넘게 돌고 있으면 알린다 (분)
# [남은 식구] 클로드 식구를 적어 두는 간격(초). 한 번에 0.1초라 자주 해도 된다 —
# 드물면 마지막으로 적은 뒤에 뜬 것을 못 알아본다(그 자식까지는 `leftovers` 가 잡는다).
FAMILY_EVERY = 15
DRAG_SLOP = 4  # 이만큼 안 움직였으면 '끌었다' 로 치지 않는다 (px)
UNDOCK_SLOP = 120  # 붙여 둔 상태에선 이만큼 넘게 끌어야 떼어 낸다 (그 안이면 클릭으로 보고 제자리로)
MANUAL_FLOOR = 15  # '지금 새로고침' 을 연타해도 이 간격은 지킨다 (초)
REVIVE_GAP = 600  # 토큰이 낡았을 때 조용히 되살려 보는 간격 (초)
REVIVE_TRIES = 2  # 연달아 이만큼 실패하면 자동 시도를 멈춘다 (사람이 누를 때까지)
# 자격 파일이 아예 없을 때만 `claude auth status` 로 로그인돼 있나 묻는 간격 (초).
# 파일이 있으면 그것만 보고 판정하므로(공짜) CLI 를 띄울 일이 없다.
AUTH_GAP = 1800
# 로그인·설치 창을 연 뒤 자격 파일을 짧게 자주 본다 — 1분(`_tick`)을 기다리지 않고 곧바로 잇는다.
# 파일 하나 읽는 것뿐이라 공짜다. 창을 열어 두고 잊었으면 CONNECT_WAIT 뒤에 그만 본다.
CONNECT_POLL = 3  # 초
CONNECT_WAIT = 20 * 60  # 초
TICK = 60  # 남은 시간을 다시 그리는 주기 (초)
# 윈도우 업데이트가 재시작을 기다리는지 보는 주기 (초). 레지스트리 두 곳을 읽는
# 것뿐이라 1ms 안쪽이지만, 팻말은 하루에 몇 번 서지도 않으므로 1분이면 넉넉하다.
REBOOT_TICK = 60
PING_TICK = 20  # 자동 핑을 쏠 때가 됐는지 보는 주기 (초). 앵커 여유(GRACE_MIN)보다 촘촘히.
REMOTE_TICK = 30  # 원격 대기가 아직 살아 있는지 보는 주기 (초)
# 폰이 '켜 달라' 고 적어 뒀는지 릴레이에 물어보는 주기 (초).
# ★ 줄이지 말 것 — Upstash 무료는 월 50만 명령이고 사용량 중계만으로 이미 29%(20명)를
#   쓴다. 60초로 하면 20명 기준 한도를 넘긴다. 계산은 server/README.md.
REMOTE_POLL = 120
REMOTE_GIVEUP = 3  # 연달아 이만큼 못 붙으면 스스로 끈다 (안 될 일에 계속 프로세스를 띄우지 않는다)
# 원격 대기를 갈아 끼울 때가 됐는지(`Remote.stale`) 보는 간격 (초). 갈아 끼우면 그 아래
# 세션이 다 죽으므로 조용할 때만 한다 — 그 판정이 몇 초 걸려 30초마다 할 일은 아니다.
RC_REFRESH_EVERY = 300
# 클로드 코드(npm) 새 버전을 묻는 간격 (초). 새 모델이 새 버전과 같이 나오므로 반나절씩
# 늦지 않게 — npm 에 묻는 것은 작은 JSON 하나라 30분이면 부담이 없다.
CLI_EVERY = 1800
CLI_FIRST = 90  # 켜고 나서 처음 묻기까지 (초). 조회·원격 대기가 먼저 자리 잡게.
CLI_TRIES = 3  # 한 버전을 몇 번까지 깔아 볼지. 안 되는 것을 30분마다 영영 되풀이하지 않는다.
PANEL_PAD = 18  # 팝업창 좌우 여백 (px). 카드 스킨의 PAD 와 맞춰 위젯과 같은 결로.
STATS_TABS = ("일별", "주별", "달별", "요일·시간대", "5시간", "전체")  # 메인 화면 `사용 기록` 의 안쪽 탭. 첫 것이 기본
API_TABS = ("요금", "쓴 곳")  # 메인 화면 `API 사용 요금` 의 안쪽 탭. 첫 것이 기본
API_ROWS = 11  # 쓴 곳을 한 번에 보이는 줄 수. 더 많으면 창을 키우지 않고 그 안에서 넘긴다
THEME_TICK = 4  # 윈도우 테마가 바뀌었는지 보는 주기 (초). 'auto' 일 때만 쓴다.
THEMES = (("auto", "윈도우 설정 따라가기"), ("light", "늘 밝게"), ("dark", "늘 어둡게"))

class Label:
    """메뉴·메인 화면 이름 한 곳. 위젯 우클릭 메뉴·트레이 메뉴·메인 화면(`cooldown_main`)이
    **같이** 쓴다(11-11 통일, 11-12 메인 화면).
    이름은 하는 일로 짓고 괄호로 풀어 쓰지 않는다(폴더 규칙). 값은 괄호에 보여 줘도 된다."""

    MAIN = "메인 화면 열기"
    UPDATE = "클로드 새 버전으로 다시 켜기"
    NEWVER = "쿨다운 새 버전으로 업데이트"
    SELF_UPDATE = "자리 비면 쿨다운 업데이트 자동 적용"
    RELOGIN = "클로드 다시 로그인"
    USAGE = "사용량"
    PACE = "이번 주 사용 속도…"
    STATS = "사용 기록…"
    API = "API 사용 요금…"
    LOOK = "위젯 모양"
    THEME = "밝게·어둡게"
    TOPMOST = "다른 창 위에 늘 띄우기"
    PING = "클로드 모닝 스타터"
    PING_ON = "정한 시각에 자동으로 시작"
    PING_NOW = "지금 시작"
    PHONE = "폰 앱"
    PUSH = "폰에 사용량 보내기"
    PAIR = "폰 연결하기…"
    REMOTE = "폰·웹에서 이 PC 쓰기"
    REMOTE_ON = "폰·웹에서 이 PC 에 세션 열기"
    REMOTE_DIR = "세션 열 폴더 정하기…"
    CONF = "앱 설정"
    LOGIN = "클로드 로그인 확인…"
    AUTO_UPDATE = "자리 비면 클로드 업데이트 자동 적용"
    AUTOSTART = "윈도우 켤 때 자동 실행"
    DOCK = "작업표시줄에 고정"
    MAIN_CLICK_AWAY = "메인 화면 밖을 누르면 닫기"
    SCOPED_EVERY = "모델별 한도"
    WIDGET_CLICK = "위젯을 누르면"
    WIDGET_CLICK_MAIN = "메인 화면 열기"
    WIDGET_CLICK_REFRESH = "새로고침만"
    QUIT = "종료"



class _Tray(pystray.Icon):
    """우클릭할 때마다 메뉴를 새로 짓는 트레이 아이콘.

    pystray(win32)는 `update_menu()` 를 부를 때만 메뉴를 짓고 그 모양을 들고 있어서,
    위젯 쪽에서 디자인·체크를 바꾸면 트레이 체크가 옛 값으로 남는다. 띄우기 직전에
    다시 지으면 바꾼 곳마다 `update_menu()` 를 챙길 필요가 없다.
    """

    def _on_notify(self, wparam, lparam):
        if lparam == 0x0205:  # WM_RBUTTONUP
            try:
                self._update_menu()
            except Exception:  # noqa: BLE001 — 못 지으면 옛 메뉴라도 띄운다
                pass
        return super()._on_notify(wparam, lparam)
STAY_TICK = 250  # 붙어 있을 때 다시 맨 앞으로 올리는 주기 (ms). 가려지는 시간이 곧 이 값.
ALPHA = 0.96  # 평소 창 불투명도
BUSY_ALPHA = 0.78  # 새로고침 누른 직후
AWAY_TICK = 5000  # PC 입력이 끊겼는지 이만큼(ms)마다 본다 (캐릭터 자리비움)
HOLD_MS = 340  # 이만큼 누르고 있으면 '꾹 누름' — 마스코트가 기를 모으기 시작한다
STATUS_BOX = 18  # 상태 점 + 새로고침 링을 담는 작은 캔버스 한 변 (px)
DOT_R = 2.0  # 상태 점 반지름 — 링(반지름 7) 안쪽에 넉넉히 들어가게 작게

_MUTEX = None  # 중복 실행 판정용. 프로세스가 살아 있는 동안 붙들고 있어야 한다.
# 시험용 덮어쓰기(가짜 홈으로 띄운 시험 위젯이 사용자 위젯과 안 겹치게). 사용자 PC 에서는 비어 있다.
MUTEX_NAME = os.environ.get("CLAUDE_COOLDOWN_MUTEX") or "claude_cooldown_single_instance"


def already_running() -> bool:
    """이 프로그램이 이미 떠 있는가. 이름 있는 뮤텍스로 판정한다."""
    global _MUTEX
    try:
        import ctypes

        # use_last_error 로 만들어야 ctypes 가 오류 코드를 제대로 넘겨준다
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [
            ctypes.c_void_p,
            ctypes.c_bool,
            ctypes.c_wchar_p,
        ]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        _MUTEX = kernel32.CreateMutexW(None, False, MUTEX_NAME)
        return ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS
    except Exception:  # noqa: BLE001
        return False


def release_mutex() -> None:
    """뮤텍스를 놓는다. 새 버전으로 바꿔 켜기 직전(`cooldown_selfupdate` 3).
    놓은 뒤 다시 잡으려면 `already_running()` 을 부른다."""
    global _MUTEX
    if _MUTEX:
        try:
            import ctypes

            ctypes.WinDLL("kernel32").CloseHandle(ctypes.c_void_p(_MUTEX))
        except Exception:  # noqa: BLE001
            pass
        _MUTEX = None


def summon_running_instance() -> None:
    """이미 떠 있는 쪽더러 앞으로 나오라고 표시만 남긴다 (그쪽이 지우고 나온다)."""
    try:
        with open(SUMMON_PATH, "w", encoding="utf-8") as f:
            f.write("1")
    except OSError:
        pass


def clamp_to_screen(x: int, y: int, w: int, h: int) -> tuple[int, int]:
    """창이 화면 밖으로 나가지 않게 한다.

    모니터를 뺐거나 해상도를 줄이면 저장해 둔 자리가 화면 밖이 될 수 있다.
    제목표시줄이 없어 끌어올 수도 없으니 창째로 안쪽에 넣는다.
    기준은 화면 전체가 아니라 **작업 영역**(작업표시줄을 뺀 자리)이다 —
    전체 기준이면 작업표시줄에 덮여 12px 만 남는다.

    ★ 다만 **작업표시줄 띠 위에 놓은 슬림 바는 그 띠에 둔다**(`_on_band`, 2026-10-03).
      고정을 풀고 작업표시줄을 따라 옮긴 것을 작업 영역으로 밀어 올리면 놓은 자리가
      사라진다. 띠 안에서는 가로만 가두고 세로는 띠 한가운데에 맞춘다.
    """
    bar = taskbar_rect()
    if _on_band(bar, x, y, w, h):
        left, top, right, bottom = bar
        x = left if w >= right - left else max(left, min(x, right - w))
        return x, top + (bottom - top - h) // 2
    try:
        import ctypes
        from ctypes import wintypes

        rect = wintypes.RECT()
        # SPI_GETWORKAREA = 0x0030
        ok = ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)
        if ok:
            left, top, right, bottom = rect.left, rect.top, rect.right, rect.bottom
        else:
            raise OSError
    except Exception:  # noqa: BLE001
        try:
            import ctypes

            user32 = ctypes.windll.user32
            left, top = 0, 0
            right, bottom = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        except Exception:  # noqa: BLE001
            return x, y

    # 창이 화면보다 크면 위/왼쪽을 맞춘다
    x = left if w >= right - left else max(left, min(x, right - w))
    y = top if h >= bottom - top else max(top, min(y, bottom - h))
    return x, y


# ---------------------------------------------------------------- 설정 저장


def load_state() -> dict:
    state = {
        "x": 60,
        "y": 60,
        "topmost": False,
        "dock": True,  # 슬림 바는 작업표시줄에 붙는 게 기본 (자유 위치로 끌면 꺼진다)
        "theme": "auto",  # auto(윈도우 설정 따름) / light / dark
        "skin": skins.DEFAULT,
        # [업데이트 대기] 자리 비면 알아서 껐다 켤지. **켬이 기본**(11-17 지시).
        "auto_update": True,
        # 쿨다운 자기 새 버전: 받아서 자리 비면 바꿔 켤지. **켬이 기본**(내 위젯만 갈아 끼우는 일이다)
        "self_update": True,
        # 메인 화면 밖(다른 앱·바탕화면·위젯)을 누르면 닫을지. **켬이 기본**(11-17 지시)
        "main_click_away": True,
        # 위젯(클로디 밖)을 누르면: "main" 메인 화면 열기 · "refresh" 새로고침만(기본, 11-17 지시)
        "widget_click": "refresh",
        # 위젯 꾸미기(메인 화면 > 위젯 모양): 창 불투명도 · 크기 배율(skins.base.ZOOMS)
        "alpha": ALPHA,
        "zoom": 1.0,
        # 넓은 바에 캐릭터가 서 있을 때 모델별 글자(`Fable 10%`)를 띄우는 주기(초, 0 늘 · -1 안 띄움)
        "scoped_every": SCOPED_DEFAULT,
    }
    try:
        # ★ `utf-8-sig` 로 읽는다 — 손으로 고치다(메모장·파워셸 `Set-Content -Encoding utf8`)
        #   BOM 이 붙으면 `utf-8` 로는 통째로 못 읽고 **자리·밝기·디자인이 조용히 기본값으로
        #   되돌아간다**(오류도 안 난다). `cooldown_remote` 가 이미 겪은 것과 같은 함정.
        with open(STATE_PATH, encoding="utf-8-sig") as f:
            state.update(json.load(f))
    except (OSError, ValueError):
        pass
    # 클로디 색 고르기는 없앴다(v0.47). 바꿔 둔 사람의 저장값은 버리고 기본 코랄로 그린다.
    state.pop("mascot", None)
    return state


def save_state(state: dict) -> None:
    try:
        with open(STATE_PATH, "w", encoding="utf-8") as f:
            json.dump(state, f)
    except OSError:
        pass


def export(usage: Usage) -> None:
    """다른 도구(Rainmeter, 폰 업로더 등)가 읽어가는 파일.
    cooldown_agent.py 와 같은 스키마여야 한다 — Usage.as_dict() 로 통일."""
    try:
        with open(EXPORT_PATH, "w", encoding="utf-8") as f:
            json.dump(usage.as_dict(), f, ensure_ascii=False)
    except OSError:
        pass


# ---------------------------------------------------------------- 자동 실행


def autostart_enabled() -> bool:
    return os.path.exists(STARTUP_LNK)


def launch_command() -> tuple[str, str, str]:
    """(실행 파일, 인자, 작업 폴더) — 지금 이 프로그램을 다시 띄우는 방법.

    exe 로 묶으면 파이썬도 스크립트도 없다. 그때는 exe 자신이 곧 실행 파일이다.
    (exe 는 버전마다 제 폴더 `dist/클로드 쿨다운 v0.24/` 에 든 onedir 이라 이름이 늘 같고,
     새 버전을 한 번 띄우면 `repair_autostart` 가 바로가기를 새 폴더로 옮겨 앉힌다.
     옛 '버전 번호 없는 쌍둥이 exe'(`stable_twin`)는 onefile 시절 것이라 2026-09-08 에 뺐다.)
    """
    if getattr(sys, "frozen", False):  # PyInstaller 로 묶인 상태
        exe = os.path.abspath(sys.executable)
        return exe, "", os.path.dirname(exe)
    pyw = sys.executable.replace("python.exe", "pythonw.exe")
    script = os.path.abspath(__file__)
    return pyw, f'"{script}"', os.path.dirname(script)


def autostart_link() -> tuple[str, str] | None:
    """등록된 바로가기의 (가리키는 파일, 인자). 없거나 못 읽으면 None."""
    if not os.path.exists(STARTUP_LNK):
        return None
    try:
        from win32com.client import Dispatch

        link = Dispatch("WScript.Shell").CreateShortCut(STARTUP_LNK)
        return link.TargetPath, link.Arguments
    except Exception:  # noqa: BLE001
        return None


def autostart_points_here() -> bool | None:
    """등록된 바로가기가 지금 이 프로그램을 가리키는가. 없거나 못 읽으면 None."""
    link = autostart_link()
    if link is None:
        return None
    target, args, _ = launch_command()
    same_exe = os.path.normcase(link[0]) == os.path.normcase(target)
    return same_exe and link[1].strip() == args.strip()


def repair_autostart() -> None:
    """자동 실행 바로가기가 고장났으면 지금 것으로 고쳐 쓴다.

    폴더를 옮기거나 버전을 올리면 바로가기가 **없어진 파일**을 가리키게 되고,
    재부팅해도 아무 일이 일어나지 않는다 — 오류도 안 뜬다. 켜 둔 사람은
    고장난 줄도 모른다.

    ★ **소스로 돌릴 때는 멀쩡한 exe 등록을 빼앗지 않는다.** 손보느라
      `python cooldown_app.py` 를 한 번 돌리면 바로가기가 조용히
      `pythonw + 스크립트` 로 바뀌어, 그 뒤로는 부팅 때 **exe 가 아니라 소스가**
      뜬다(파이썬을 옮기거나 지우면 그대로 먹통이고, 새 기능도 exe 에는 안 들어간다).
      바꾸는 건 사람이 메뉴로 할 일이다.
    """
    if autostart_points_here() is not False:
        return  # 등록이 아예 없거나(꺼 둠) 이미 맞다
    link = autostart_link()
    dangling = not os.path.exists(link[0] if link else "")
    if dangling or getattr(sys, "frozen", False):
        set_autostart(True)


def set_autostart(on: bool) -> None:
    if not on:
        try:
            os.remove(STARTUP_LNK)
        except OSError:
            pass
        return
    try:
        from win32com.client import Dispatch

        target, args, workdir = launch_command()
        link = Dispatch("WScript.Shell").CreateShortCut(STARTUP_LNK)
        link.TargetPath = target
        link.Arguments = args
        link.WorkingDirectory = workdir
        link.Save()
    except Exception:  # noqa: BLE001  pywin32 없거나 권한 문제
        pass


# ---------------------------------------------------------------- 트레이 아이콘


def draw_icon(pct: float | None) -> Image.Image:
    text = "?" if pct is None else str(int(round(pct)))
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 63, 63), radius=15, fill=tone(pct))
    size = 38 if len(text) < 3 else 28
    for name in ("segoeuib.ttf", "arialbd.ttf"):
        try:
            font = ImageFont.truetype(name, size)
            break
        except OSError:
            continue
    else:
        font = ImageFont.load_default()
    box = d.textbbox((0, 0), text, font=font)
    d.text(
        ((64 - box[2] - box[0]) / 2, (64 - box[3] - box[1]) / 2),
        text,
        font=font,
        fill=P.icon_text,
    )
    return img


# ---------------------------------------------------------------- 폴러


class Poller(threading.Thread):
    """백그라운드에서 MIN_INTERVAL 마다 조회해 결과를 큐에 넣는다."""

    def __init__(self, out: queue.Queue):
        super().__init__(daemon=True)
        self.out = out
        self.wake = threading.Event()
        self.stopped = False

    def refresh_now(self) -> None:
        self.wake.set()

    def stop(self) -> None:
        self.stopped = True
        self.wake.set()

    def run(self) -> None:
        misses = 0
        while not self.stopped:
            try:
                self.out.put(fetch())
                misses = 0
                delay = MIN_INTERVAL
            except ConnectionFailed as e:
                # 요청이 서버에 닿지도 않았으니 곧바로 다시 시도해도 rate limit 과 무관하다.
                # 랜선이 잠깐 빠진 것 때문에 5분을 '연결 실패' 로 앉아 있지 않게.
                self.out.put(e)
                misses += 1
                delay = min(MIN_INTERVAL, RETRY_FIRST * 2 ** (misses - 1))
            except UsageError as e:  # 429·5xx·로그인 만료 — 빨리 다시 물어도 소용없다
                self.out.put(e)
                delay = MIN_INTERVAL
            except Exception as e:  # noqa: BLE001  예상 못 한 형식 변경 등
                self.out.put(UsageError(str(e)))
                delay = MIN_INTERVAL
            self.wake.wait(delay)
            self.wake.clear()


def taskbar_slot(width: int, height: int) -> tuple[int, int] | None:
    """작업표시줄의 빈 자리(알림 영역 왼쪽)에 놓을 좌표. 못 찾으면 None.

    윈도우 11 은 작업표시줄 안에 남의 프로그램을 넣는 길(데스크밴드)을 없앴다.
    그래서 '넣는' 게 아니라 그 위에 겹쳐 놓는다 — 보기에는 같다.
    """
    try:
        import win32gui

        bar = win32gui.FindWindow("Shell_TrayWnd", None)
        if not bar:
            return None
        left, top, right, bottom = win32gui.GetWindowRect(bar)
        tray = win32gui.FindWindowEx(bar, 0, "TrayNotifyWnd", None)
        edge = win32gui.GetWindowRect(tray)[0] if tray else right
        x = max(left, edge - width - 8)
        room = bottom - top
        # 작업표시줄보다 크면 아래를 맞춰 위로 넘치게 둔다
        y = top + (room - height) // 2 if height <= room else bottom - height - 2
        return x, y
    except Exception:  # noqa: BLE001
        return None


def taskbar_rect() -> tuple[int, int, int, int] | None:
    try:
        import win32gui

        bar = win32gui.FindWindow("Shell_TrayWnd", None)
        return tuple(win32gui.GetWindowRect(bar)) if bar else None
    except Exception:  # noqa: BLE001
        return None


def _on_band(rect, x: int, y: int, w: int, h: int) -> bool:
    """그 자리가 **작업표시줄 띠 위**인가 (띠 높이 안에 들어가고 한가운데가 띠 안).

    고정을 풀고 작업표시줄을 따라 옮겨 둔 슬림 바가 여기에 든다. 그런 바도 작업표시줄에
    덮이지 않게 지키고(`_stay_above`), 다시 켤 때 그 자리를 지킨다(`clamp_to_screen`).
    """
    if rect is None:
        return False
    left, top, right, bottom = rect
    return (h <= bottom - top and top <= y + h // 2 <= bottom
            and x < right and x + w > left)


def on_taskbar(x: int, y: int, w: int, h: int) -> bool:
    return _on_band(taskbar_rect(), x, y, w, h)


_TASKBAR_CLASSES = ("Shell_TrayWnd", "Shell_SecondaryTrayWnd")


def taskbar_over(root: tk.Tk) -> bool:
    """**작업표시줄이** 이 창을 덮고 있는가.

    ★★ 맨 앞으로 다시 올리는 것은 이때만이다(2026-10-03). 붙어 있는 동안 250ms 마다
      무조건 올렸더니, 옆에 붙은 어드민 상담 알림판이 이 바에 조금이라도 걸치는 동안
      두 위젯이 서로 제가 앞이라고 번갈아 올라서서 **깜빡였다.** 작업표시줄은 눌릴 때마다
      스스로 맨 앞으로 오므로 그것만 이기면 된다. 다른 위젯과는 다투지 않는다.

    창과 작업표시줄이 겹치는 띠 안의 세 점을 `WindowFromPoint` 로 짚어, 그 창의 맨 위
    조상(GA_ROOT)이 작업표시줄이면 덮인 것이다(작업표시줄 안의 XAML 자식 창이 잡혀도
    조상은 작업표시줄이다). 작업표시줄과 안 겹치면 늘 거짓.
    ★ `WindowFromPoint` 는 제 스레드의 창에 메시지를 보낼 수 있어 `gil_held` 로 부른다.
    """
    rect = taskbar_rect()
    if rect is None:
        return False
    try:
        import ctypes
        from ctypes import wintypes

        u = gil_held("user32")
        u.WindowFromPoint.restype = wintypes.HWND
        u.WindowFromPoint.argtypes = [wintypes.POINT]
        u.GetAncestor.restype = wintypes.HWND
        u.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        x0, y0 = root.winfo_rootx(), root.winfo_rooty()
        left, top = max(x0, rect[0]), max(y0, rect[1])
        right = min(x0 + root.winfo_width(), rect[2])
        bottom = min(y0 + root.winfo_height(), rect[3])
        if right - left < 4 or bottom - top < 4:
            return False
        buf = ctypes.create_unicode_buffer(64)
        for fx in (0.25, 0.5, 0.75):
            hwnd = u.WindowFromPoint(
                wintypes.POINT(int(left + (right - left) * fx), (top + bottom) // 2)
            )
            if not hwnd:
                continue
            u.GetClassNameW(u.GetAncestor(hwnd, 2) or hwnd, buf, 64)  # 2 = GA_ROOT
            if buf.value in _TASKBAR_CLASSES:
                return True
        return False
    except Exception:  # noqa: BLE001
        return False


def gil_held(lib: str):
    """호출하는 동안 GIL 을 놓지 않는 DLL 핸들 (창을 만지는 Win32 호출 전용).

    ★ 창을 건드리는 Win32 함수(SetWindowPos·EndMenu·DwmSetWindowAttribute…)는
    **부르는 그 자리에서** 창 프로시저로 메시지를 보내고, Tk 는 그 안에서 밀려
    있던 after 콜백을 실행한다. 그런데 `ctypes.windll` 과 pywin32 는 호출하는
    동안 GIL 을 놓으므로, 그 콜백이 **파이썬 스레드 상태가 없는 채로** 들어와
    `Fatal Python error: PyEval_RestoreThread` 로 앱이 통째로 죽는다
    (2026-08-03 02:43 실제 크래시 — 예외 0xC0000409, 로그에 아무 흔적도 안 남는다).
    `PyDLL` 은 GIL 을 안 놓으므로 그 콜백이 정상적으로 돈다.
    """
    dll = _GIL_DLL.get(lib)
    if dll is None:
        import ctypes

        dll = _GIL_DLL[lib] = ctypes.PyDLL(lib)
    return dll


_GIL_DLL: dict = {}


def raise_above_taskbar(root: tk.Tk) -> None:
    """항상 위 창들 중에서도 맨 앞으로 올린다.

    작업표시줄도 '항상 위' 라서, 그냥 topmost 로 두면 작업표시줄이 위에 와서
    붙여 놓은 위젯이 가려진다. 작업표시줄은 조작할 때마다 스스로를 올리므로
    붙어 있는 동안은 주기적으로 다시 올려야 한다.

    ★ 올리는 일은 **Tk 를 통해서** 한다 (`win32gui.SetWindowPos` 로 직접 부르지 말 것).
    pywin32 는 부르는 동안 GIL 을 놓는데, 그 사이 Tk 가 밀린 after 콜백을 실행하다
    앱이 통째로 죽는다 (`gil_held` 주석 참고 — 실제로 났던 크래시다). Tk 의 raise 는
    Tcl 안에서 같은 SetWindowPos 를 부르므로 그 문제가 없다.
    작업표시줄을 이기는 효과는 win32 방식과 같은 것으로 확인했다.
    """
    try:
        root.lift()
    except tk.TclError:
        pass


def popup_menu_open() -> bool:
    """지금 화면에 열려 있는 팝업 메뉴가 있는가.

    붙여 둔 위젯을 계속 맨 앞으로 올리다 보면 **우클릭 메뉴까지 덮어 버린다.**
    메뉴가 떠 있는 동안에는 올리지 않는다. (#32768 은 윈도우 기본 메뉴 창)
    """
    try:
        import win32gui

        # FindWindow 는 다 쓰고 숨겨 둔 메뉴 창까지 찾아낸다 — 보이는 것만 센다
        handle = 0
        while True:
            handle = win32gui.FindWindowEx(0, handle, "#32768", None)
            if not handle:
                return False
            if win32gui.IsWindowVisible(handle):
                return True
    except Exception:  # noqa: BLE001
        return False


def fullscreen_over(root: tk.Tk) -> bool:
    """**전체화면 앱이 위젯이 있는 화면을 덮고 있는가** (영상·게임·발표).

    작업표시줄에 붙어 있으면 위젯도 '항상 위'라, 유튜브를 전체화면으로 켜도 그 위에
    남아 있었다. 그때는 잠시 물러나야 한다(`_stay_above` 가 topmost 를 내린다).

    - 판정은 **맨 앞 창이 제 모니터를 꽉 채우는가**로 한다. 바탕화면·작업표시줄은 뺀다
      (그것들도 화면 전체 크기라 안 빼면 늘 전체화면으로 보인다).
    - **위젯과 같은 모니터일 때만** 참이다 — 두 번째 화면에서 영상을 봐도 이쪽 위젯이
      사라지면 그게 더 이상하다.
    - 여기서 부르는 win32 함수들은 메시지를 돌리지 않으므로 GIL 을 놓아도 안전하다
      (창을 옮기는 `SetWindowPos` 만 위험하다 — `raise_above_taskbar` 주석 참고).
    """
    try:
        import ctypes  # ★ 이 파일은 ctypes 를 **함수 안에서** 들여온다 (모듈 전역에 없다)
        import win32api
        import win32con
        import win32gui

        # ① 윈도우 자신의 판단 — 알림을 띄워도 되는 상태인가.
        #    전체화면 게임(D3D)·발표 모드처럼 창 크기만으로는 못 잡는 것까지 잡아 준다.
        #    2 QUNS_BUSY(전체화면 앱) · 3 D3D 전체화면 · 4 발표 모드
        busy = ctypes.c_int(0)
        if ctypes.windll.shell32.SHQueryUserNotificationState(
                ctypes.byref(busy)) == 0 and busy.value in (2, 3, 4):
            return True

        # ② 맨 앞 창이 제 모니터를 꽉 채우는가 (바탕화면·작업표시줄은 뺀다)
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return False
        if win32gui.GetClassName(hwnd) in (
            "Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
        ):
            return False
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        screen = win32api.GetMonitorInfo(
            win32api.MonitorFromWindow(hwnd, win32con.MONITOR_DEFAULTTONEAREST)
        )["Monitor"]
        if (right - left < screen[2] - screen[0]
                or bottom - top < screen[3] - screen[1]):
            return False
        mine = win32api.MonitorFromPoint(
            (root.winfo_x() + root.winfo_width() // 2,
             root.winfo_y() + root.winfo_height() // 2),
            win32con.MONITOR_DEFAULTTONEAREST,
        )
        return win32api.GetMonitorInfo(mine)["Monitor"] == screen
    except Exception:  # noqa: BLE001  못 물어봤으면 하던 대로 둔다
        return False


def dismiss_menus() -> None:
    """열려 있는 팝업 메뉴를 닫는다.

    Tk 의 메뉴는 윈도우 기본 메뉴 창(#32768)이라 `unpost()` 로는 안 닫힌다.
    주인 창을 감추면 메뉴만 화면에 덩그러니 남으므로 직접 끝내 준다.
    """
    try:
        # 메뉴를 끝내면 그 자리에서 창 프로시저가 돈다 — GIL 을 쥔 채로 부른다
        gil_held("user32").EndMenu()
    except Exception:  # noqa: BLE001
        pass


def round_corners(root: tk.Tk) -> None:
    """윈도우 11 둥근 모서리. 안 되는 환경이면 조용히 넘어간다."""
    try:
        from ctypes import byref, c_int

        root.update_idletasks()
        # 모서리를 바꾸면 비클라이언트 영역이 다시 그려진다 — GIL 을 쥔 채로 부른다
        user32 = gil_held("user32")
        hwnd = user32.GetParent(root.winfo_id()) or root.winfo_id()
        gil_held("dwmapi").DwmSetWindowAttribute(hwnd, 33, byref(c_int(2)), 4)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- 앱


class App:
    def __init__(self):
        # 설정 파일이 없으면 처음 켠 것 — 윈도우 켤 때 자동 실행을 켜 둔다(기본 켬, 11-17 지시)
        self._first_run = not os.path.exists(STATE_PATH)
        self.state = load_state()
        self.results: queue.Queue = queue.Queue()
        self.commands: queue.Queue = queue.Queue()
        self.warned = {"five": False, "week": False}
        # [업데이트 대기] 클로드 앱 업데이트가 실행 중인 세션을 죽이기 전에 알린다
        self.update_out: queue.Queue = queue.Queue()
        # 쿨다운 자기 새 버전 — 묻는 스레드가 번호(또는 None)를 넣는다
        self.newver_out: queue.Queue = queue.Queue()
        self._new_version: str | None = None
        # 쿨다운 자기 업데이트. 묻는 스레드가 쓰고 화면이 읽는다(값 하나씩 갈아 끼우기만)
        self._latest: str | None = None  # 릴리스 최신 번호. 못 물어봤으면 None
        self._latest_at: float = 0.0  # 마지막으로 물어본 때(time.time)
        self._latest_fail = False  # 마지막 물음이 실패했나
        self._selfupd_state = ""  # "" · 받는 중 · 받아 둠 · 받기 실패 · 바꿔 켜는 중 · 바꿔 켜기 실패
        self._selfupd_why = ""
        self._selfupd_said = ""  # 위젯에 마지막으로 얹은 업데이트 문구 (`_pump_once` 가 바뀌면 다시 그린다)
        self._selfupd_now = False  # [지금 업데이트] 를 눌렀다. 조용함을 기다리지 않는다
        self._selfupd_failed: str | None = None  # 바꿔 켜다 실패한 버전. 다시 켤 때까지 알아서는 안 함
        self._selfupd_retry = 0.0  # 받기 실패 뒤 다시 받을 때
        self._selfupd_now_at = 0.0  # 그걸 누른 때
        self._newver_ask = False  # 단추를 눌러 바로 물어야 한다 (한도에 걸리면 `_newver_ok_at` 까지 미룬다)
        self._newver_ok_at = 0.0
        self._newver_wake = threading.Event()
        self._newver_rel: cooldown_newver.Release | None = None  # 마지막으로 읽은 릴리스
        self._newver_next = 0.0  # 다음에 알아서 물을 때
        self._newver_limit = cooldown_newver.AskLimit()
        self._latest_pending = False  # 새 버전이 나왔는데 exe zip 이 아직 안 붙었다 (파일 준비 중)
        self._pending_since = 0.0
        # ★ 결과도 큐로 돌려받는다. **작업 스레드에서 root.after 를 부르면 안 된다** —
        #   Tk 는 스레드 안전하지 않아 조용히 씹히거나 죽는다(실제로 씹혔다).
        self.update_done: queue.Queue = queue.Queue()
        self._update_pending: cooldown_update.Pending | None = None
        self._update_warned = ""  # 알림을 이미 띄운 대기 버전 (버전마다 한 번만)
        self._update_busy = False
        # ★ 버전마다 **몇 번 해 봤나 · 마지막으로 언제 해 봤나**. 적용은 클로드를 죽이는
        #   일이라 5분마다 되풀이하면 밤새 앱이 사라진다(2026-08-14). 그렇다고 한 번에
        #   손을 떼면 잠깐 어긋난 것 하나로 **하루 종일 안 올라간다**(2026-08-19 에
        #   그랬다 — 09:28 에 한 번 실패하고 그날은 끝이었다). 그래서 사이를 넉넉히
        #   띄우고 몇 번만 한다(`AUTO_TRIES` · `AUTO_RETRY_GAP`).
        self._update_tries: dict[str, int] = {}
        self._update_last: dict[str, float] = {}
        # [오래 도는 작업] 세션이 돌리고 있는 것. 자동 적용이 물러나는 까닭이기도 하고,
        # **잊고 켜 둔 백그라운드**를 사람에게 알려 주는 자리이기도 하다 — 그대로 두면
        # 클로드가 강제로 업데이트될 때 통째로 날아간다.
        self.jobs_out: queue.Queue = queue.Queue()
        self._jobs: list[tuple[str, int, int]] = []  # (이름, 몇 분째, 프로세스 번호)
        # 알린 프로세스 번호. **그 프로세스가 끝날 때까지** 다시 안 알린다.
        self._jobs_warned: int | None = None
        # [남은 식구] 강제 업데이트 뒤 세션이 띄운 것이 남아 클로드가 안 켜지면 치우고 다시 켠다
        self.leftover_out: queue.Queue = queue.Queue()
        # 윈도우 업데이트 재시작 대기 — 이쪽은 클로드만 죽는 게 아니라 **PC 가 통째로**
        # 꺼진다. 판정은 레지스트리 읽기뿐이라 스레드도 큐도 없이 Tk 차례에서 본다.
        self._reboot_pending: cooldown_reboot.Pending | None = None
        # 이미 알린 것 — `대기표|단계`. 대기마다 두 번까지 알린다(밀린 걸 안 때 · 창이 열릴 때).
        self._reboot_warned: set[str] = set()
        self.height = 0
        self.alive = True
        self.last_usage: Usage | None = None
        self.last_error: Exception | None = None
        self.last_error_stamp = ""
        self.last_manual = 0.0
        self._dragging = False
        self._hold_job = None   # '꾹 누름' 판정 예약
        self._holding = False   # 지금 꾹 누르고 있는가
        self._on_char = False   # 누른 자리가 캐릭터 위였나 (끌면 창 대신 캐릭터를 끈다)
        self._char_drag = False  # 지금 캐릭터를 끌고 있는가
        self._away = AwayWatch()  # PC 입력이 5분 없으면 캐릭터가 자리비움
        self._menu_open = False
        # 지금 창에 걸어 둔 '항상 위' 값 — 전체화면일 때 내렸다가 끝나면 되돌린다
        self._topmost_now: bool | None = None
        self._behind = False    # 전체화면 앞에서 물러나 있는 중인가
        self._panels: list[tk.Toplevel] = []  # 열려 있는 팝업들 (한 번에 하나만 둔다)
        # 메인 화면(사용량 세부 + 모든 설정) — 팝업과 따로 센다. 팝업(폰 연결·로그인)을
        # 메인 화면 위에 열어도 메인 화면은 안 닫힌다(`_close_panels` 는 팝업만 닫는다).
        self.main = MainScreen(self, sys.modules[__name__])
        self._autostart_locked = False  # 시작 폴더에 못 쓰는 PC — 메인 화면이 스위치를 잠근다
        self._stats_period = STATS_TABS[0]  # 사용 기록에서 보던 기간 (메인 화면을 새로 열면 일별로)
        self._api_view = API_TABS[0]  # API 사용 요금에서 보던 안쪽 탭 (새로 열면 요금부터)

        # 자동 핑(모닝 스타터) 상태 — _build_menu 가 참조하므로 그 전에 잡아 둔다
        self.ping_cfg = cooldown_ping.load_cfg()
        self.ping_out: queue.Queue = queue.Queue()
        self._ping_busy = False
        self._last_ping_dt = cooldown_ping._parse_iso(self.ping_cfg.get("last_ping"))
        # 앱이 떠서 처리한 가장 최근 앵커 / 컴퓨터 꺼짐 등으로 놓친 앵커 (자동 시작)
        self._last_anchor_dt = cooldown_ping._parse_iso(self.ping_cfg.get("last_anchor"))
        self._missed_dt = cooldown_ping._parse_iso(self.ping_cfg.get("last_missed"))
        # 마지막 자동 시작 실패 (시각, 까닭). 다음 성공·기능 끄기·실행 기록 열기로 지운다.
        # 껐다 켜면 사라진다 — 지난 실패는 '실행 기록' 이 갖고 있다.
        self._ping_fail: tuple[datetime, str] | None = None

        # 로그인(토큰) 되살리기 — 토큰은 발급 8시간 뒤 만료되고, 새로 발급하는 건
        # 클로드 코드 CLI 뿐이다. 낡으면 조용히 되살려 보고, 안 되면 클릭 한 번으로.
        self.login_out: queue.Queue = queue.Queue()
        self._revive_busy = False
        self._revive_at = 0.0  # 마지막 자동 시도 (monotonic)
        self._revive_fails = 0  # 연달아 실패한 횟수 — 쌓이면 자동 시도를 멈춘다
        self._login_state = ""  # cooldown_login 의 상태 낱말 (모르면 빈 문자열)
        self._login_account = ""  # 로그인된 계정 (알아냈을 때만)
        self._login_render = None  # 로그인 팝업이 떠 있으면 그걸 다시 그리는 함수
        self._setup_shown = False  # 처음 쓰는 PC 에 설치·로그인 팝업을 띄웠나 (켤 때마다 한 번)
        self._connect_until = 0.0  # 로그인·설치 창을 열어 기다리는 중이면 그만 볼 시각(monotonic)
        self._connect_mark = None  # 창을 열 때 자격 파일의 (수정 시각, 크기). 없으면 None
        self._connect_job = None
        # 로그인 자체가 끝나는 날 — 리프레시 토큰은 약 한 달 뒤 **절대 만료**된다.
        # 자격 파일만 보고 1분마다 판정한다(`_expiry_tick`). 모르면 None.
        self._expiry: cooldown_login.Expiry | None = None
        self._login_shown = ""  # 위젯에 얹어 둔 로그인 한 마디 (바뀔 때만 다시 그린다)
        self._relogin_item = False  # 트레이 메뉴에 `클로드 다시 로그인` 이 보이나
        # 자격 파일이 없을 때만 CLI 에게 묻는다 — 그 답(로그인됐나, 모르면 None)
        self.auth_out: queue.Queue = queue.Queue()
        self._auth_busy = False
        self._auth_at = float("-inf")  # 마지막으로 물은 때 (monotonic)
        self._auth_logged_in: bool | None = None

        # 폰으로 보내기 — 조회에 성공할 때마다 퍼센트만 릴레이 서버로 올린다
        self.push_cfg = cooldown_push.load_cfg()
        self.push_out: queue.Queue = queue.Queue()
        self._push_busy = False
        self.push_error = ""  # 마지막 전송 실패 사유 (성공하면 비운다)

        # 원격 대기 — 폰·웹에서 이 PC 에 새 세션을 열려면 `claude rc` 가 상주해야 한다.
        # 그러자고 검은 창을 하루 종일 켜 둘 까닭이 없어서 위젯이 대신 들고 있는다.
        self.remote_cfg = cooldown_remote.load_cfg()
        self.remote = cooldown_remote.Remote()
        self.remote_error = ""  # 마지막 실패 까닭 (성공하면 비운다)
        self._remote_fails = 0  # 연달아 못 붙은 횟수 — REMOTE_GIVEUP 이면 스스로 끈다
        # 폰에서 켜고 끄기 — 릴레이에 적힌 '원하는 상태' 를 REMOTE_POLL 마다 읽어 따라간다
        self.remote_out: queue.Queue = queue.Queue()
        self._remote_busy = False
        self._remote_poll_at = 0.0  # 마지막 물어본 때 (monotonic)
        self._remote_said = ""  # 릴레이에 마지막으로 적어 둔 상태 (같으면 다시 안 적는다)
        # 원격 대기 갈아 끼우기 — 옛 버전 위젯이 띄운 것(오염된 환경)·클로드 코드가 올라간 것
        self.rc_refresh_out: queue.Queue = queue.Queue()
        self._rc_refresh_busy = False
        self._rc_refresh_at = 0.0  # 마지막으로 본 때 (monotonic)
        self._rc_refresh_said = ""  # 로그에 '미룸' 을 적어 둔 까닭 (같은 까닭은 한 번만 적는다)

        # 클로드 코드(npm) 새 버전 받기 — 결과만 큐로 받는다(까는 데 몇 분 걸린다)
        self.cli_out: queue.Queue = queue.Queue()
        self._cli_tries: dict[str, int] = {}  # 버전마다 깔아 본 횟수 (감시 스레드만 만진다)

        self.root = tk.Tk()
        # 숨긴 채로 만들고 run() 에서 편다. 시작 프로그램·바로가기로 띄우면 부모가
        # '최소화로 시작' 표시 상태를 넘기는 경우가 있어, withdraw → deiconify 를
        # 거쳐 저장된 위치·크기로 확실히 펴지게 한다.
        self.root.withdraw()
        # Tk 콜백에서 난 오류는 원래 stderr 로 나가는데, 콘솔이 없으면 그대로 증발한다.
        # (그림 그리다 한 번 어긋나면 그 뒤로 조용히 안 도는 식) — 블랙박스로 돌린다.
        self.root.report_callback_exception = lambda exc, val, tb: applog(
            "화면 오류\n" + "".join(traceback.format_exception(exc, val, tb)).rstrip()
        )
        self.applied_theme = set_palette(self.state["theme"])
        self.root.configure(bg=P.bg)

        if self._first_run and getattr(sys, "frozen", False) and not autostart_enabled():
            set_autostart(True)  # 처음 켠 exe 만. 소스 실행은 등록을 건드리지 않는다
        repair_autostart()
        cooldown_stats.trim()  # 오래된 기록 덜어내기 — 켤 때 한 번이면 된다

        self.body: tk.Frame | None = None
        # 공룡 점프 — 판이 떠 있는 동안 위젯 본체 대신 이것이 창을 채운다 (`open_dino`)
        self._dino_board: DinoBoard | None = None
        self._dino_frame: tk.Frame | None = None
        self.skin = skins.make(self.state["skin"])
        self._build_body()
        self._build_menu()

        self.poller = Poller(self.results)
        self.poller.start()
        self.tray = self._build_tray()
        threading.Thread(target=self.tray.run, daemon=True).start()
        # [업데이트 대기] 사용량 조회와 무관하므로 폴러에 얹지 않고 따로 돈다
        threading.Thread(target=self._update_watch, daemon=True).start()
        threading.Thread(target=self._newver_watch, daemon=True).start()
        # [오래 도는 작업] 재는 동안 몇 초 자므로 반드시 제 스레드에서 돈다
        threading.Thread(target=self._jobs_watch, daemon=True).start()
        # [남은 식구] 치울 때는 수십 초를 기다리므로 제 스레드에서 돈다
        threading.Thread(target=self._leftover_watch, daemon=True).start()
        # 클로드 코드 새 버전 받기 — 까는 데 몇 분 걸리므로 제 스레드에서 돈다
        threading.Thread(target=self._cli_watch, daemon=True).start()

        self.root.after(200, self._pump)
        self.root.after(STAY_TICK, self._stay_above)
        self.root.after(TICK * 1000, self._tick)
        self.root.after(THEME_TICK * 1000, self._theme_watch)
        self.root.after(3000, self._ping_tick)  # 첫 조회가 들어올 시간을 준 뒤 시작
        # 재시작 대기는 켜자마자 본다 — 자고 일어나면 이미 밀려 있는 것이 흔하다
        self.root.after(1000, self._reboot_tick)
        # 로그인이 끝나는 날도 켜자마자 — 자격 파일 하나 읽는 것이라 기다릴 까닭이 없다
        self.root.after(1200, self._expiry_tick)
        # 원격 대기는 사용량과 무관하므로 곧바로 — 켜 두기로 했으면 여기서 되살아난다
        self.root.after(1500, self._remote_tick)
        self.root.after(AWAY_TICK, self._away_tick)

    # -------------------------------------------------- 5시간 한도가 없는 계정 (Ultra)
    @property
    def no_five(self) -> bool:
        """5시간 한도가 없는 계정인가. 판정은 `cooldown_core.settle` 한 곳이고, 아직 값을 못 받았으면
        지난번 판정(설정 파일의 `no_five`)을 쓴다. 켜자마자 5시간 칸이 떴다 사라지지 않게."""
        u = self.last_usage
        return u.no_five if u is not None else bool(self.state.get("no_five"))

    def _ping_on(self) -> bool:
        """자동 시작이 지금 도는가. 켜 뒀어도 5시간 한도가 없으면 열 창이 없어 쉰다(설정은 그대로)."""
        return bool(self.ping_cfg.get("enabled")) and not self.no_five

    def _five_changed(self, gone: bool) -> None:
        """5시간 한도가 없어졌거나(참) 다시 생겼다(거짓)."""
        applog("5시간 한도 없음: 주간 기준으로 바꿈" if gone else "5시간 한도 다시 생김")
        self.state["no_five"] = gone
        save_state(self.state)
        self.warned["five"] = False
        if not gone and self.ping_cfg.get("enabled"):
            # 한도가 없던 동안 지나간 시각을 놓친 것으로 잡지 않게 기준점을 지금에 맞춘다
            self._ping_from_now()
            self._ping_fail = None
            self._missed_dt = None
            self.ping_cfg["last_missed"] = None
            cooldown_ping.save_cfg(self.ping_cfg)

    def _sync_layout(self) -> None:
        """본체가 지금 판정과 다른 모양이면 다시 짓는다(5시간 칸을 넣거나 빼고 창 크기를 다시 잰다).
        공룡 점프 중이거나 끌고 있으면 미룬다. 판을 닫을 때와 1분마다 다시 본다."""
        if (self.skin.no_five == self.no_five or self._dino_board is not None
                or self._dragging or self._char_drag):
            return
        self._build_body()
        self.height = 0
        self._replay()
        self._apply_notice()
        self.show_window()

    # -------------------------------------------------- 본체(스킨) 그리기
    def _build_body(self) -> None:
        self.close_dino(restore=False)   # 놀던 판은 접는다 (새 본체로 다시 짓는다)
        if self.body is not None:
            self.body.destroy()
        self.body = tk.Frame(self.root, bg=P.bg)
        self.body.pack(fill="both", expand=True)
        # 크기 배율 — 작업표시줄 바는 띠 높이를 따르므로 늘 100%
        set_zoom(1.0 if self.skin.dockable else self._zoom())
        self.skin.no_five = self.no_five
        self.skin.build(self.body)
        if hasattr(self.skin, "set_scoped_every"):
            self.skin.set_scoped_every(self._scoped_every())
        # 클로디를 아주 오래 꾹 누르면 공룡으로 변신하고, 바 캐릭터는 5초 꾹 누르거나 기절 뒤
        # 나온 공룡알을 깨면 공룡이 된다(12-18): 그때 공룡 점프 판을 띄운다
        claudi = getattr(self.skin, "claudi", None)
        if claudi is not None:
            claudi.on_morph = self.open_dino
        # ★★ 드래그·우클릭은 **창(toplevel)에만** 건다. tk 이벤트는 자식에서 창으로
        #   올라오므로 이것만으로 어느 자식을 눌러도 잡힌다 — 자식마다 또 걸면
        #   **한 번 누른 게 두 번 처리된다**(마스코트가 두 배로 튀고, 기절 누적도 두 배로
        #   쌓이고, 클릭 한 번에 반짝이가 터졌다. 2026-08-03 에 실제로 그러고 있었다).
        self._bind_drag(self.root)
        if self._away.away:  # 다시 지은 캐릭터도 자리비움 중이었으면 그대로 잇는다
            try:
                self.skin.set_away(True)
            except Exception:  # noqa: BLE001
                pass
        # 상태 점은 스킨 위에 얹는 별도 캔버스라 스킨을 다시 그릴 때마다 자리를 다시 잡는다.
        # (root 의 자식이라 _bind_drag 가 못 걸지만, 이벤트가 root 로 올라가 똑같이 동작한다)
        self._sync_status()

    def _bind_drag(self, widget: tk.Misc) -> None:
        """드래그·우클릭을 건다. **창에만 걸 것** — 자식에도 걸면 두 번 처리된다."""
        widget.bind("<Button-1>", self._press)
        widget.bind("<B1-Motion>", self._drag)
        widget.bind("<ButtonRelease-1>", self._release)
        widget.bind("<Button-3>", self._popup)
        widget.bind("<MouseWheel>", self._wheel)
        widget.bind("<Button-2>", self._middle)

    def _middle(self, e):
        """캐릭터를 가운데 단추로 누르면 하트 (11-21). 캐릭터 밖이면 아무 일 없음."""
        try:
            self.skin.middle(e.x_root - self.root.winfo_rootx(), e.y_root - self.root.winfo_rooty())
        except Exception:  # noqa: BLE001
            pass

    def _wheel(self, e):
        """캐릭터 위에서 휠을 굴리면 빙글 돈다 (11-20 넷째). 캐릭터 밖이면 아무 일 없음."""
        try:
            self.skin.wheel(e.x_root - self.root.winfo_rootx(),
                            e.y_root - self.root.winfo_rooty(), int(e.delta))
        except Exception:  # noqa: BLE001
            pass

    def switch_skin(self, key: str) -> None:
        self._close_panels()  # 디자인을 바꾸면 옛 팝업(옛 색·자리)이 떠돌지 않게 닫는다
        if key == self.skin.key:
            # 이미 이 디자인이다 — 슬림 바를 다시 고르면 작업표시줄로 되붙인다.
            # (자유 위치로 떼어 낸 걸 되돌리는 유일한 길. 붙이기 토글은 없앴다.)
            if self.skin.dockable and not self.state["dock"]:
                self.state["dock"] = True
                save_state(self.state)
                self.show_window()
            return
        self.state["skin"] = key
        self.skin = skins.make(key)
        # 붙일 수 있는 디자인(슬림 바)이면 자동으로 작업표시줄에 붙는다.
        # 아니면 저장된 자유 위치로 돌아간다.
        self.state["dock"] = self.skin.dockable
        save_state(self.state)
        self._build_body()
        self.height = 0  # 스킨마다 크기가 다르므로 다시 잰다
        self._replay()
        self.show_window()
        self.var_skin.set(self.skin.key)

    def switch_theme(self, kind: str) -> None:
        self.state["theme"] = kind
        save_state(self.state)
        self.var_theme.set(kind)
        self._apply_theme(force=True)

    def reload_pack(self) -> None:
        """팩 그림이 바뀌었다 — 스킨을 다시 지어 새 그림(또는 클로디)으로 앉힌다."""
        self._pack_sig = cooldown_pack.signature()
        self._build_body()
        self._replay()
        self.show_window()

    def _pack_watch(self) -> None:
        """바 캐릭터 폴더를 밖에서(탐색기·다른 프로그램) 고쳐도 껐다 켤 것 없이 반영한다.
        3초마다 폴더 지문만 잰다(파일 이름·크기·고친 시각). 공룡 판이 떠 있으면 미룬다."""
        try:
            if self.alive and self._dino_board is None:
                sig = cooldown_pack.signature()
                if getattr(self, "_pack_sig", None) is None:
                    self._pack_sig = sig
                elif sig != self._pack_sig:
                    applog("바 캐릭터 폴더가 바뀜 — 다시 그림")
                    self.reload_pack()
        except Exception:  # noqa: BLE001  지켜보기 하나 때문에 앱이 서면 안 된다
            pass
        finally:
            if self.alive:
                self.root.after(3000, self._pack_watch)

    def restart(self) -> None:
        """앱 다시 시작 (메인 화면 > 앱 설정). 새로 하나 띄우고, 그쪽이 뮤텍스를 잡으면 이쪽이 끝난다.
        새 버전 바꿔 켜기(`_swap_to`)와 같은 순서: 자리·설정 저장 → 뮤텍스 놓기 → 띄우기 → 기다리기."""
        import subprocess

        if getattr(self, "_restarting", False) or not self.alive:
            return
        self._restarting = True
        applog("다시 시작 — 앱 설정")
        self._remember_spot()
        save_state(self.state)
        exe, args, cwd = launch_command()
        argv = [exe] + ([args.strip('"')] if args else [])
        argv += [cooldown_selfupdate.ARG, str(os.getpid())]  # 새 것이 이쪽이 끝나길 기다린다
        if cooldown_job.MARK in sys.argv[1:]:
            argv.append(cooldown_job.MARK)
        release_mutex()
        try:
            proc = subprocess.Popen(argv, cwd=cwd, env=cooldown_env.clean_env(), close_fds=True,
                                    creationflags=cooldown_selfupdate._DETACHED)
        except OSError as e:
            applog(f"다시 시작 실패 — 못 띄움 {e}")
            already_running()  # 놓았던 뮤텍스를 다시 잡는다
            self._restarting = False
            return

        def wait():
            if cooldown_selfupdate.wait_mutex(MUTEX_NAME, proc):
                self.commands.put(lambda: self.quit("다시 시작"))
            else:
                def failed():
                    if already_running():  # 늦게라도 떴다
                        self.quit("다시 시작 (늦게 뜸)")
                    else:
                        applog("다시 시작 실패 — 새 것이 안 뜸")
                        self._restarting = False
                self.commands.put(failed)

        threading.Thread(target=wait, daemon=True).start()

    def _apply_theme(self, force: bool = False) -> None:
        """색을 바꿔 끼우고 다시 그린다. 색은 만들 때 위젯에 박히므로 새로 그려야 한다."""
        picked = set_palette(self.state["theme"])
        if picked == self.applied_theme and not force:
            return
        self._close_panels()  # 밝기를 바꾸면 옛 색 팝업이 떠돌지 않게 닫는다
        self.applied_theme = picked
        self.root.configure(bg=P.bg)
        self._build_body()
        self._replay()
        self.show_window()
        if self.last_usage is not None:
            self.tray.icon = draw_icon(self.last_usage.main.pct)

    def _alpha(self) -> float:
        """위젯 창 불투명도. 설정 `alpha`, 이상한 값이면 기본(ALPHA)."""
        try:
            return max(0.5, min(1.0, float(self.state.get("alpha", ALPHA))))
        except (TypeError, ValueError):
            return ALPHA

    def set_alpha(self, value: float) -> None:
        """위젯 창 불투명도 (메인 화면 > 위젯 모양). 공룡 판이 떠 있으면 닫을 때 따라간다."""
        self.state["alpha"] = value
        save_state(self.state)
        if self._dino_board is None:
            self.root.attributes("-alpha", self._alpha())

    def _zoom(self) -> float:
        """위젯 크기 배율. 설정 `zoom`, 목록(ZOOMS)에 없는 값이면 1.0."""
        try:
            v = float(self.state.get("zoom", 1.0))
        except (TypeError, ValueError):
            return 1.0
        return min(ZOOMS, key=lambda x: abs(x - v)) if abs(v - 1.0) > 0.005 else 1.0

    def set_zoom(self, value: float) -> None:
        """위젯 크기 (메인 화면 > 위젯 모양). 치수가 지을 때 박히므로 본체를 다시 짓는다."""
        self.state["zoom"] = value
        save_state(self.state)
        if self.skin.dockable:
            return  # 바는 늘 100% — 저장만 해 두고 다른 디자인으로 바꾸면 그때 먹는다
        self._close_panels()
        self._build_body()
        self.height = 0  # 크기가 바뀌었으니 다시 잰다
        self._replay()
        self.show_window()

    def _scoped_every(self) -> int:
        """모델별 글자를 띄우는 주기(초). 목록에 없는 값이면 기본(1분)."""
        v = self.state.get("scoped_every")
        return v if v in SCOPED_EVERY and not isinstance(v, bool) else SCOPED_DEFAULT

    def set_scoped_every(self, sec: int) -> None:
        """모델별 글자 주기 (메인 화면 > 위젯 모양). 고르면 바에 바로 반영한다."""
        self.state["scoped_every"] = sec
        save_state(self.state)
        if hasattr(self.skin, "set_scoped_every"):
            self.skin.set_scoped_every(self._scoped_every())
            self._replay()

    def _theme_watch(self) -> None:
        """윈도우의 밝기 설정을 따라간다 ('윈도우 설정 따름' 일 때만)."""
        try:
            if self.state["theme"] == "auto":
                self._apply_theme()
        except Exception:  # noqa: BLE001
            pass
        finally:
            if self.alive:
                self.root.after(THEME_TICK * 1000, self._theme_watch)

    def _replay(self) -> None:
        """새로 그린 스킨에 마지막 상태를 다시 먹인다."""
        if self.last_usage is not None:
            self.skin.show(self.last_usage, self._stamp(self.last_usage))
        if self.last_error is not None:
            # 오류가 난 시각을 그대로 쓴다. 지금 시각으로 찍으면 디자인만 바꿨는데
            # 방금 실패한 것처럼 보인다.
            self.skin.show_error(
                self._error_text(self.last_error),
                keep_values=self.last_usage is not None,
                stamp=self.last_error_stamp,
            )
        self._apply_notice()

    # -------------------------------------------------- 메뉴
    def _build_menu(self) -> None:
        self.var_topmost = tk.BooleanVar(self.root, bool(self.state["topmost"]))
        self.var_dock = tk.BooleanVar(self.root, bool(self.state["dock"]))
        self._dock_item = False   # 메뉴에 `작업표시줄에 고정` 이 들어 있나 (`_sync_dock_item`)
        self.var_autostart = tk.BooleanVar(self.root, autostart_enabled())
        self.var_skin = tk.StringVar(self.root, self.skin.key)
        self.var_theme = tk.StringVar(self.root, self.state["theme"])
        self.var_ping = tk.BooleanVar(self.root, bool(self.ping_cfg.get("enabled")))
        self.var_push = tk.BooleanVar(self.root, bool(self.push_cfg.get("enabled")))
        self.var_remote = tk.BooleanVar(self.root, bool(self.remote_cfg.get("enabled")))
        # [업데이트 대기]
        self.var_auto_update = tk.BooleanVar(
            self.root, bool(self.state.get("auto_update"))
        )

        # 우클릭 메뉴는 **꼭 필요한 것만**(2026-11-12 지시). 사용량 세부와 모든 설정은
        # 메인 화면(`open_main`, `cooldown_main.py`) 한 곳에 있다. 메뉴에 남는 것:
        #   (그럴 때만) 클로드 새 버전으로 다시 켜기 · 클로드 다시 로그인 · 쿨다운 새 버전 받기
        #   메인 화면 열기 · 다른 창 위에 늘 띄우기 · (바일 때만) 작업표시줄에 고정 · 종료
        # 맨 위 그럴 때만 서는 줄은 `_sync_top_items`, 고정은 `_sync_dock_item` 이 넣고 뺀다.
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label=Label.MAIN, command=self.open_main)
        self.menu.add_separator()
        self.menu.add_checkbutton(
            label=Label.TOPMOST, variable=self.var_topmost, command=self.toggle_topmost
        )
        self.menu.add_separator()
        self.menu.add_command(label=Label.QUIT, command=self.quit)

    def _build_tray(self) -> pystray.Icon:
        """트레이 메뉴 = 위젯 우클릭 메뉴와 **같은 차례·같은 이름**(11-11 지시: 통일).
        아이콘을 누르면 도는 기본 항목은 `메인 화면 열기`(11-12). 차례만 다르다:
        트레이는 메인 화면이 맨 위, 위젯 메뉴는 그럴 때만 서는 줄이 맨 위.

        ★ 여기 lambda 는 **트레이 스레드**에서 돈다. Tk 를 직접 부르지 말고 전부
          `self.commands` 로 넘긴다(`_tk`). 체크 표시도 Tk 변수가 아니라 저장 값을 읽는다.
        ★ 메뉴를 새로 고칠 때 위젯 메뉴(`_build_menu`)도 같이 고친다.
        """
        M, I = pystray.Menu, pystray.MenuItem
        tk_ = self._tk

        return _Tray(
            "claude_cooldown",
            draw_icon(None),
            "클로드 쿨다운 — 불러오는 중",
            menu=M(
                # default=True — 아이콘을 클릭(더블클릭 포함)하면 이게 실행된다
                I(Label.MAIN, tk_(self.open_main), default=True),
                # [업데이트 대기]·다시 로그인·새 버전: 그럴 때만 나타난다. 위젯 메뉴도 같은 셋.
                I(
                    lambda item: self._update_menu_label(),
                    tk_(self.apply_update),
                    visible=lambda item: self._update_pending is not None,
                ),
                I(
                    Label.RELOGIN,
                    tk_(self.relogin),
                    visible=lambda item: self._relogin_item,
                ),
                I(
                    lambda item: f"{Label.NEWVER} ({self._new_version})",
                    tk_(self.update_now),
                    visible=lambda item: bool(self._new_version),
                ),
                M.SEPARATOR,
                I(
                    Label.TOPMOST,
                    tk_(self.toggle_topmost),
                    checked=lambda item: bool(self.state["topmost"]),
                ),
                M.SEPARATOR,
                # 위젯 메뉴처럼 작업표시줄 바일 때만 `종료` 바로 위에 선다
                I(
                    Label.DOCK,
                    tk_(self._tray_toggle_dock),
                    checked=lambda item: bool(self.state["dock"]),
                    visible=lambda item: bool(self.skin.dockable),
                ),
                I(Label.QUIT, tk_(self.quit)),
            ),
        )

    def _tk(self, fn):
        """트레이 항목이 부를 것 — Tk 스레드(`_pump`)에서 돌도록 큐에 넣는다."""
        return lambda: self.commands.put(fn)

    def _tray_toggle_dock(self) -> None:
        # 위젯 메뉴의 체크 칸은 누르면 변수부터 바뀐 뒤 `toggle_dock` 이 그걸 읽는다
        self.var_dock.set(not bool(self.state["dock"]))
        self.toggle_dock()

    # -------------------------------------------------- 드래그
    def _press(self, e):
        self._close_panels()  # 위젯을 누르면(새로고침·드래그) 떠 있던 팝업을 닫는다
        self._dx = e.x_root - self.root.winfo_x()
        self._dy = e.y_root - self.root.winfo_y()
        self._from = (e.x_root, e.y_root)
        self._dragging = True
        self._char_drag = False
        # 캐릭터 위를 눌렀나 — 그러면 끌 때 창이 아니라 캐릭터가 위젯 안에서 따라온다
        try:
            self._on_char = bool(self.skin.catch(self._dx, self._dy))
        except Exception:  # noqa: BLE001
            self._on_char = False
        # 누른 순간 마스코트가 반응한다 (스킨이 지원하면). 끌기로 이어져도 무해하다.
        # _dx/_dy 는 창 기준 누른 자리 = 캔버스 좌표(창을 꽉 채우므로) — 마스코트를
        # 직접 찔렀는지 스킨이 이 값으로 판단한다.
        try:
            self.skin.react(self._dx, self._dy)
        except Exception:  # noqa: BLE001
            pass
        # 그대로 누르고 있으면 '꾹 누름'으로 넘긴다 (마스코트가 기를 모은다)
        self._hold_job = self.root.after(
            HOLD_MS, lambda x=self._dx, y=self._dy: self._begin_hold(x, y)
        )

    def _begin_hold(self, x, y):
        self._hold_job = None
        if self._holding or not self._dragging:
            return
        self._holding = True
        try:
            self.skin.hold(x, y)
        except Exception:  # noqa: BLE001
            pass

    def _cancel_hold(self):
        """꾹 누름을 **놓지 않고** 접는다 (캐릭터 끌기로 이어질 때. 튕겨 오르지 않게)."""
        if getattr(self, "_hold_job", None) is not None:
            try:
                self.root.after_cancel(self._hold_job)
            except (tk.TclError, ValueError):
                pass
            self._hold_job = None
        self._holding = False

    def _end_hold(self):
        """누르기가 끝났거나(뗌) 끌기로 바뀌었다 — 꾹 누름을 접는다."""
        if getattr(self, "_hold_job", None) is not None:
            try:
                self.root.after_cancel(self._hold_job)
            except (tk.TclError, ValueError):
                pass
            self._hold_job = None
        if getattr(self, "_holding", False):
            self._holding = False
            try:
                self.skin.let_go()
            except Exception:  # noqa: BLE001
                pass

    def _morph_press(self) -> bool:
        """지금 누르고 있는 손이 바 캐릭터를 공룡으로 바꾼 그 누르기인가 (`Buddy.morph_press`, 다음 누름까지 참)."""
        return bool(getattr(getattr(self.skin, "claudi", None), "morph_press", False))

    def _drag(self, e):
        if self._dino_board is not None:   # 변신하고도 손을 안 뗐다 — 판을 끌고 다니지 않는다
            return
        if self._morph_press():   # 판이 뜨기 직전이거나, 누른 채 판을 닫았다
            return
        # 끌기 시작한 순간 꾹 누름은 접는다 (옮기려던 것이지 놀려던 게 아니다)
        start = getattr(self, "_from", (e.x_root, e.y_root))
        far = max(abs(e.x_root - start[0]), abs(e.y_root - start[1])) > DRAG_SLOP
        if self._on_char:
            # ★ 캐릭터를 잡고 끈다(11-20): 창은 그대로, 캐릭터만 위젯 안에서 마우스를 따라간다.
            #   꾹 누름은 놓아 튕기지 않고 조용히 접는다(끌림으로 이어지므로).
            if far or self._char_drag:
                if not self._char_drag:
                    self._char_drag = True
                    self._cancel_hold()
                try:
                    self.skin.drag(e.x_root - self.root.winfo_rootx(),
                                   e.y_root - self.root.winfo_rooty())
                except Exception:  # noqa: BLE001
                    pass
            return
        if far:
            self._end_hold()
        self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _release(self, e):
        if self._morph_press():  # 꾹 눌러 변신시킨 손을 뗐다: 클릭도 끌기도 아니다
            self._cancel_hold()
            self._dragging = self._on_char = self._char_drag = False
            return
        if self._char_drag:  # 캐릭터를 끌다 놓았다 — 제자리로 돌아간다. 클릭도 창 옮기기도 아니다
            self._char_drag = self._on_char = False
            self._dragging = False
            try:
                self.skin.put_down()
            except Exception:  # noqa: BLE001
                pass
            return
        self._on_char = False
        self._end_hold()
        self._dragging = False
        # 그냥 한 번 누른 것과 끌어서 옮긴 것을 구분한다.
        start = getattr(self, "_from", (e.x_root, e.y_root))
        moved = max(abs(e.x_root - start[0]), abs(e.y_root - start[1]))
        docked = bool(self.state["dock"]) and self.skin.dockable

        # 붙여 둔 상태에서는 웬만큼 움직여도 '클릭'으로 본다.
        # 그냥 눌러 새로고침하려다 마우스가 몇 px 밀렸을 뿐인데 작업표시줄에서
        # 떨어져 위로 떠 버리는 걸 막는다 — UNDOCK_SLOP 안이면 제자리로 다시 붙인다.
        threshold = UNDOCK_SLOP if docked else DRAG_SLOP
        if moved < threshold:
            if docked:
                self._reassert_dock()  # 밀린 만큼 작업표시줄 자리로 다시 붙인다
            # ★ 클릭 두 가지(2026-11-12 지시):
            #   · **클로디를 누름**(`absorbed`) = 놀이 + 새로고침. 박자 놀이로 수십 번을 눌러도
            #     조회는 `refresh_now` 의 수동 하한(`MANUAL_FLOOR` 15초)에 한 번뿐이고, 나머지는
            #     스피너만 돈다. 로그인이 막혀 있으면 새로고침은 헛일이라 놀이만 한다.
            #   · **클로디 밖을 누름** = 메인 화면. 로그인이 막혀 있으면 메인 화면 맨 위에
            #     로그인 잇기 띠가 선다(`cooldown_main`). 클로디가 없는 스킨은 어디를 눌러도
            #     메인 화면이고, 새로고침은 메인 화면 `사용량` 탭의 [새로고침] 단추로 한다.
            try:  # 팩 캐릭터는 누를 때 받아 둔 반응을 뗄 때 정한다 (끌려던 것이면 아무 그림도 안 비친다)
                self.skin.tap_up()
            except Exception:  # noqa: BLE001
                pass
            try:
                played = self.skin.absorbed()
            except Exception:  # noqa: BLE001
                played = False
            # 앱 설정 `메인 화면 밖을 누르면 닫기` 가 켜져 있으면 위젯 클릭도 밖 클릭이다.
            # 포커스가 위젯으로 안 넘어오는 때도 있어 여기서 직접 닫는다(같은 클릭으로 다시 열지 않음).
            was_open = self.main.is_open()
            if was_open and self.state.get("main_click_away"):
                self.main.close_away()
            #   · 앱 설정 `위젯을 누르면` 이 `새로고침만` 이면 클로디 밖도 클로디처럼 새로고침만 한다
            #     (메인 화면은 우클릭·트레이 `메인 화면 열기` 로 연다).
            # 위젯에 뜬 `새 버전 0.47` 문구를 눌렀으면 곧바로 업데이트한다(우클릭 메뉴와 같은 일)
            if not played and self._notice_is_update() and self._notice_hit():
                self.update_now()
                return
            if played or self.state.get("widget_click") == "refresh":
                if not (isinstance(self.last_error, LoginRequired) or self._login_gone()):
                    self.refresh_now()
                return
            if self.main.just_closed():
                # 메인 화면이 떠 있을 때 위젯을 눌러 `밖을 누르면 닫기` 로 막 닫혔다. 다시 열지 않는다
                return
            self.open_main()
            return

        # 확실히 끌어 옮겼다 — 자유 위치로 떼어 낸다. (다시 붙이려면 우클릭 > 작업표시줄에 고정)
        # 작업표시줄을 따라 옮겼으면 작업표시줄 위 그대로 둔다(`clamp_to_screen`).
        x, y = clamp_to_screen(
            self.root.winfo_x(), self.root.winfo_y(), self.skin.width, self.height
        )
        self.root.geometry(f"+{x}+{y}")
        self.state.update(x=x, y=y, dock=False)
        on_bar = on_taskbar(x, y, self.skin.width, self.height)
        self.root.attributes("-topmost", on_bar or bool(self.state["topmost"]))
        self._topmost_now = None   # 손으로 건드렸다 — 다음 tick 이 다시 맞춘다
        save_state(self.state)

    def _sync_dock_item(self) -> None:
        """작업표시줄 바(슬림·좁은 슬림)일 때만 메뉴 맨 아래, `종료` 바로 위에
        `작업표시줄에 고정` 을 세운다. 다른 디자인에선 뺀다(붙일 수 없는 디자인이다).

        ★ 갈래 안이 아니라 **메인 메뉴에 곧바로** 둔다(2026-10-03 지시: 누르기 편하게).
          바가 화면 맨 아래라 메뉴는 위로 펼쳐지고, 맨 아래 줄이 손가락에서 가장 가깝다.
          예전엔 고정 토글이 없어 '디자인 > 슬림 바 다시 고르기' 로만 되붙였다.
        """
        want = bool(self.skin.dockable)
        if want and not self._dock_item:
            at = self._menu_at("command", Label.QUIT)
            self.menu.insert_checkbutton(
                self.menu.index("end") + 1 if at is None else at,
                label=Label.DOCK, variable=self.var_dock,
                command=self.toggle_dock,
            )
            self._dock_item = True
        elif self._dock_item and not want:
            at = self._menu_at("checkbutton", Label.DOCK)
            if at is not None:
                self.menu.delete(at)
            self._dock_item = False
        self.var_dock.set(bool(self.state["dock"]) and want)

    def _menu_at(self, kind: str, label: str) -> int | None:
        """메인 메뉴에서 그 이름의 줄 번호. ★ Tk 의 이름 찾기(`index("종료")`)는 글로브
        무늬로 맞춰 보므로 쓰지 않고 줄마다 대조한다."""
        end = self.menu.index("end")
        for i in range((end if end is not None else -1) + 1):
            if self.menu.type(i) == kind and self.menu.entrycget(i, "label") == label:
                return i
        return None

    def toggle_dock(self) -> None:
        """고정을 켜면 작업표시줄 빈 자리로 붙고, 끄면 **그 자리에 그대로** 둔다
        (끌어서 옮길 수 있게 될 뿐 옛 떼어 둔 자리로 튀지 않는다)."""
        want = bool(self.var_dock.get())
        if want:
            self.state["dock"] = True
            save_state(self.state)
            self.show_window()
        else:
            self.state.update(dock=False, x=self.root.winfo_x(), y=self.root.winfo_y())
            save_state(self.state)
            self.show_window()   # 같은 자리 · 작업표시줄 위면 '항상 위' 를 그대로 지킨다
        applog(f"작업표시줄 고정 → {want}")

    def _sync_top_items(self) -> None:
        """트레이 메뉴와 같이, 그럴 때만 `메인 화면 열기` 바로 아래에 서는 셋:
        `Label.UPDATE` · `Label.RELOGIN` · `Label.NEWVER`."""
        at = 2  # 0 = 메인 화면 열기, 1 = 구분선
        n = getattr(self, "_top_n", 0)
        if n:
            self.menu.delete(at, at + n - 1)
        items = []
        if self._update_pending is not None:
            items.append((self._update_menu_label(), self.apply_update))
        if self._relogin_item:
            items.append((Label.RELOGIN, self.relogin))
        if self._new_version:
            items.append((f"{Label.NEWVER} ({self._new_version})", self.update_now))
        for i, (label, fn) in enumerate(items):
            self.menu.insert_command(at + i, label=label, command=fn)
        if items:
            self.menu.insert_separator(at + len(items))
        self._top_n = len(items) + (1 if items else 0)

    def _popup(self, e):
        self._sync_top_items()
        self._sync_dock_item()
        # 트레이·메인 화면에서 바꿨을 수 있다 — 위젯 메뉴 체크도 저장 값에 맞춘다
        self.var_topmost.set(bool(self.state["topmost"]))
        # 메뉴가 떠 있는 동안에는 위젯을 위로 올리지 않는다 (올리면 메뉴를 덮는다)
        self._menu_open = True
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self._menu_open = False

    # -------------------------------------------------- 동작
    def open_main(self, tab: str | None = None) -> None:
        """메인 화면 — 위젯에서 클로디 밖을 누르거나, 우클릭·트레이 `메인 화면 열기`."""
        self._close_panels()
        self.main.open(tab)

    def refresh_now(self):
        # 연타해도 최소 간격은 지킨다 (수동 경로로 rate limit 규칙을 우회하지 않게)
        now = time.monotonic()
        if now - self.last_manual < MANUAL_FLOOR:
            # 너무 자주 눌렀다. 눌린 티(스피너)만 내고 조회는 하지 않는다 —
            # 아무 반응이 없으면 고장난 줄 안다.
            self._spin_once()
            return
        self.last_manual = now
        # 눌렀다는 티: 깜빡임(창 흐리기) 대신 오른쪽 위에 작은 스피너를 한 바퀴 돌린다.
        self._spin_once()
        self.poller.refresh_now()

    # ---- 상태 점 + 새로고침 링 (한 자리를 나눠 쓴다) ----
    # 스킨이 `status_spot()` 으로 자리를 알려 주면 그 한가운데에 **상태 점**을 늘 띄우고,
    # 새로고침을 누르면 **그 점 둘레로 링이 한 바퀴** 돈다. 둘을 한 캔버스에 그려야
    # 겹쳐도 따로 놀지 않는다 (tk 위젯은 투명이 안 돼 포개면 아래가 가려진다).
    def _sync_status(self):
        """스킨이 바뀌거나 값·오류·테마가 바뀔 때 상태 캔버스를 제자리에 다시 놓는다."""
        if self._dino_board is not None:   # 공룡 점프 중 — 판을 닫을 때 다시 놓는다
            return
        try:
            spot = self.skin.status_spot()
        except Exception:  # noqa: BLE001
            spot = None
        box = getattr(self, "_status", None)
        if box is None:
            box = self._status = tk.Canvas(
                self.root, width=STATUS_BOX, height=STATUS_BOX,
                highlightthickness=0, bd=0,
            )
        self._status_dot = spot is not None
        try:
            if spot is None:
                # 점을 안 쓰는 스킨 — 링만 옛날처럼 오른쪽 위 구석에 잠깐 뜬다
                box.configure(bg=P.bg)
                box.place_forget()
            else:
                x, y, bg = spot
                box.configure(bg=bg)
                box.place(x=int(x), y=int(y), anchor="center")
                self._raise_status(box)
                self._draw_status()
        except tk.TclError:
            pass

    @staticmethod
    def _raise_status(box: tk.Canvas) -> None:
        """상태 캔버스를 형제 위젯 맨 위로 올린다.
        ★ 본체(`_build_body`)를 다시 지으면 새 프레임이 이 캔버스보다 나중에 생겨 그 위에 쌓인다
          (tk 형제 순서 = 만든 순서). 그러면 점도 링도 통째로 가려진다(12-18 v0.70, 팩 다시 읽기 뒤).
          Canvas 의 `lift` 는 그림 조각을 올리는 `tag_raise` 라서 위젯을 올리려면 `Misc.tkraise` 를 부른다."""
        try:
            tk.Misc.tkraise(box)
        except tk.TclError:
            pass

    def _draw_status(self, spin: int | None = None):
        """점(있으면)과 도는 링(새로고침 중일 때)을 한 캔버스에 그린다."""
        box = getattr(self, "_status", None)
        if box is None:
            return
        mid = STATUS_BOX / 2
        ring = STATUS_BOX / 2 - 2
        box.delete("all")
        if spin is not None:
            box.create_oval(
                mid - ring, mid - ring, mid + ring, mid + ring,
                outline=P.track, width=2,  # 배경 링
            )
            box.create_arc(
                mid - ring, mid - ring, mid + ring, mid + ring,
                start=(90 - spin * 30) % 360, extent=110,
                style="arc", outline=P.title, width=2,  # 도는 조각(밝게)
            )
        if not self._status_dot:
            return
        if self.last_error is not None:
            color = P.red
        elif self.last_usage is None:
            color = P.faint  # 아직 한 번도 못 받았다
        else:
            color = P.green
        box.create_oval(
            mid - DOT_R, mid - DOT_R, mid + DOT_R, mid + DOT_R, fill=color, width=0
        )

    def _spin_once(self):
        """새로고침을 눌렀다는 표시 — 상태 점 둘레로 링이 한 바퀴 돈다.
        점을 안 쓰는 스킨에서는 오른쪽 위 구석에 링만 잠깐 뜬다."""
        if self._dino_board is not None:   # 공룡 점프 중 — 판 위에 링을 얹지 않는다
            return
        try:
            box = getattr(self, "_status", None)
            if box is None:
                self._sync_status()
                box = self._status
            if not self._status_dot:  # 구석에 잠깐 띄우는 옛 방식
                box.configure(bg=P.bg)
                box.place(relx=1.0, rely=0.0, x=-6, y=6, anchor="ne")
            self._raise_status(box)  # 다시 지은 본체에 깔려 있으면 링이 안 보인다
            if getattr(self, "_spinning", False):
                return  # 이미 도는 중이면 겹쳐 시작하지 않는다
            self._spinning = True
            frames = 12  # 12칸 × 42ms ≈ 0.5초에 한 바퀴

            def step(n):
                if not self.alive:
                    self._spinning = False
                    return
                try:
                    self._draw_status(spin=n)
                except Exception:  # noqa: BLE001  어떤 오류든 `_spinning` 이 굳어 다시는 안 도는 일이 없게
                    self._spinning = False
                    return
                if n < frames:
                    self.root.after(42, lambda: step(n + 1))
                else:
                    self._spinning = False
                    try:
                        if self._status_dot:
                            self._draw_status()  # 링만 걷고 점은 남긴다
                        else:
                            box.place_forget()
                    except tk.TclError:
                        pass

            step(0)
        except Exception:  # noqa: BLE001
            pass

    def _clear_busy(self):
        self.root.attributes("-alpha", self._alpha())

    def toggle_topmost(self):
        self.state["topmost"] = not self.state["topmost"]
        self.root.attributes("-topmost", bool(self.state["topmost"]))
        self._topmost_now = None   # 손으로 건드렸다 — 다음 tick 이 다시 맞춘다
        self.var_topmost.set(bool(self.state["topmost"]))
        save_state(self.state)

    def toggle_main_click_away(self) -> None:
        self.state["main_click_away"] = not self.state.get("main_click_away", False)
        save_state(self.state)
        applog(f"메인 화면 밖 클릭 닫기 → {self.state['main_click_away']}")

    def set_widget_click(self, mode: str) -> None:
        """위젯(클로디 밖)을 누를 때 할 일: "main" 메인 화면 열기 · "refresh" 새로고침만."""
        self.state["widget_click"] = "refresh" if mode == "refresh" else "main"
        save_state(self.state)
        applog(f"위젯 클릭 → {self.state['widget_click']}")

    def toggle_autostart(self):
        want = not autostart_enabled()
        set_autostart(want)
        got = autostart_enabled()
        self.var_autostart.set(got)
        if got != want:
            # 시작 폴더에 못 쓰는 환경(정책·보안 솔루션)이다. 체크가 도로 풀려서
            # 눌러도 아무 일이 없는 것처럼 보이므로, 아예 잠가 이유를 드러낸다.
            self._autostart_locked = True  # 메인 화면이 이 스위치를 잠근다
        try:
            self.tray.update_menu()  # 트레이 쪽 체크는 스스로 갱신되지 않는다
        except Exception:  # noqa: BLE001
            pass

    def _remember_spot(self):
        """자유 위치를 저장한다. 붙어 있는 동안에는 저장하지 않는다 —
        작업표시줄 좌표가 원래 자리를 덮으면, 나중에 풀었을 때 12px 만 남는다."""
        if (self.state["dock"] and self.skin.dockable) or self._dino_board is not None:
            return   # 판만큼 늘려 둔 자리는 위젯 자리가 아니다
        self.state.update(x=self.root.winfo_x(), y=self.root.winfo_y())

    def bring_to_front(self):
        """트레이 아이콘을 눌렀을 때 — 숨어 있으면 꺼내고 맨 앞으로 올린다."""
        self.show_window()
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.update_idletasks()
        docked = bool(self.state["dock"]) and self.skin.dockable
        if not (docked or self.state["topmost"]):
            # 잠깐 맨 위로 올렸다 내리면 '항상 위' 를 켜지 않고도 맨 앞에 선다.
            # 붙여 둔 상태에서는 내리면 안 된다 — 작업표시줄 뒤로 사라졌다 돌아온다.
            self.root.after(400, lambda: self.root.attributes("-topmost", False))

    def show_window(self):
        """창을 저장된 자리에 편다. 시작할 때와 다시 켤 때 모두 여기를 쓴다."""
        if self._dino_board is not None:   # 공룡 점프 중 — 판 크기·자리를 그대로 둔다
            self.root.deiconify()
            return
        self.root.deiconify()
        self.root.overrideredirect(True)
        self.root.attributes("-alpha", self._alpha())
        self.root.update_idletasks()
        self.height = self.height or self.root.winfo_reqheight()

        docked = bool(self.state["dock"]) and self.skin.dockable
        spot = taskbar_slot(self.skin.width, self.height) if docked else None
        if spot is None:
            docked = False
            spot = clamp_to_screen(
                self.state["x"], self.state["y"], self.skin.width, self.height
            )
        # 작업표시줄 자체가 항상 위라, 그 위에 얹으려면 이쪽도 항상 위여야 한다
        # (고정을 풀고 작업표시줄 위에 옮겨 둔 것도 같다)
        on_bar = docked or on_taskbar(spot[0], spot[1], self.skin.width, self.height)
        self.root.attributes("-topmost", on_bar or bool(self.state["topmost"]))
        self._topmost_now = None   # 손으로 건드렸다 — 다음 tick 이 다시 맞춘다
        self.root.geometry(f"{self.skin.width}x{self.height}+{spot[0]}+{spot[1]}")
        round_corners(self.root)
        if docked:
            raise_above_taskbar(self.root)

    def quit(self, why: str = "메뉴"):
        self.alive = False
        self._remember_spot()
        save_state(self.state)
        self.poller.stop()
        try:
            self.tray.stop()
        except Exception:  # noqa: BLE001
            pass
        applog(f"종료 — {why}")
        # ★ 원격 대기(claude rc)는 **일부러 안 끈다.** 폰에서 열어 둔 세션이 돌고 있을 수
        #   있어서, 위젯을 닫았다고 그걸 죽이면 사고다. 앱을 다시 켜면 PID 파일을 보고
        #   그 놈을 이어받는다(`Remote.adopt`). 끄는 것은 메뉴에서 사람이 정한다.
        try:
            self.root.destroy()
        except tk.TclError:
            pass
        # 데몬 스레드(트레이·폴러·핑)가 살아 있는 채로 인터프리터를 정리하면 파이썬이
        # abort() 로 죽는다 — WER 에 c0000409 / FATAL_APP_EXIT 로 찍힌 그 크래시다.
        # 저장은 위에서 이미 끝냈으니 뒷정리를 건너뛰고 곧바로 끝낸다.
        os._exit(0)

    # -------------------------------------------------- 화면 갱신
    def _pump(self):
        """화면 갱신과 명령 처리. **여기서 예외가 새면 앱이 통째로 얼어붙는다** —
        다시 예약하는 줄까지 못 가면 갱신이 멈추고, 트레이의 '종료' 마저
        이 큐를 거치므로 작업 관리자로 죽여야 한다. 그래서 통째로 감싼다."""
        try:
            self._pump_once()
        except Exception:  # noqa: BLE001
            pass
        finally:
            if self.alive:
                try:
                    self.root.after(300, self._pump)
                except tk.TclError:  # 종료 중
                    pass

    def _pump_once(self):
        # 두 번째로 실행된 프로세스가 남긴 표시 — 새 창을 띄우는 대신 이쪽이 나선다
        if os.path.exists(SUMMON_PATH):
            try:
                os.remove(SUMMON_PATH)
            except OSError:
                pass
            self.bring_to_front()

        while True:
            try:
                cmd = self.commands.get_nowait()
            except queue.Empty:
                break
            if callable(cmd):  # 트레이 메뉴 항목(`_tk`)
                cmd()
                if cmd == self.quit:
                    return
                continue
            {
                "quit": self.quit,
                "front": self.bring_to_front,
                "toggle_autostart": self.toggle_autostart,
                "pace": lambda: self.open_main("pace"),
                "stats": lambda: self.open_main("stats"),
                "api": lambda: self.open_main("api"),
                "login": self.open_login,
                "relogin": self.relogin,
                "apply_update": self.apply_update,  # [업데이트 대기]
            }[cmd]()
            if cmd == "quit":
                return

        # [업데이트 대기] 감시 스레드가 넣어 둔 판정을 받는다
        while True:
            try:
                pending = self.update_out.get_nowait()
            except queue.Empty:
                break
            self._on_update_state(pending)

        # 쿨다운 자기 새 버전
        while True:
            try:
                ver = self.newver_out.get_nowait()
            except queue.Empty:
                break
            self._on_new_version(ver)

        # 쿨다운 자기 업데이트 상태(받는 중 등)는 작업 스레드가 값만 바꾼다 — 바뀌면 위젯 문구를 고친다
        said = self._selfupd_notice()
        if said != self._selfupd_said:
            self._selfupd_said = said
            self._redraw()

        # [오래 도는 작업] 세션이 돌리고 있는 것 — 재는 스레드가 넣어 둔다
        while True:
            try:
                jobs = self.jobs_out.get_nowait()
            except queue.Empty:
                break
            self._on_jobs(jobs)

        # [남은 식구] 치운 결과 — 지켜보는 스레드가 넣어 둔다
        while True:
            try:
                res = self.leftover_out.get_nowait()
            except queue.Empty:
                break
            self._on_leftover(res)

        # 폰이 릴레이에 적어 둔 '원하는 상태' — 물어본 스레드가 넣어 둔다
        while True:
            try:
                got = self.remote_out.get_nowait()
            except queue.Empty:
                break
            self._on_want(got)

        # 원격 대기를 갈아 끼워도 되는지 — 재는 스레드가 넣어 둔다
        while True:
            try:
                got = self.rc_refresh_out.get_nowait()
            except queue.Empty:
                break
            self._on_rc_refresh(*got)

        # 클로드 코드 새 버전을 깐 결과
        while True:
            try:
                got = self.cli_out.get_nowait()
            except queue.Empty:
                break
            self._on_cli(*got)

        while True:
            try:
                auto, ok, detail, target = self.update_done.get_nowait()
            except queue.Empty:
                break
            self._on_update_done(auto, ok, detail, target)

        while True:
            try:
                item = self.results.get_nowait()
            except queue.Empty:
                break
            if isinstance(item, Usage):
                self._show(item)
            else:
                self._show_error(item)

        while True:
            try:
                ok, detail, manual, when = self.ping_out.get_nowait()
            except queue.Empty:
                break
            self._on_ping_result(ok, detail, manual, when)

        while True:
            try:
                ok, state, account = self.login_out.get_nowait()
            except queue.Empty:
                break
            self._on_revive_result(ok, state, account)

        # 자격 파일이 없을 때 CLI 에게 물어본 답 (로그인됐나)
        while True:
            try:
                logged_in = self.auth_out.get_nowait()
            except queue.Empty:
                break
            self._auth_busy = False
            self._auth_logged_in = logged_in
            self._on_expiry()

        while True:
            try:
                self.push_error = self.push_out.get_nowait()
            except queue.Empty:
                break

    @staticmethod
    def _stamp(usage: Usage) -> str:
        return usage.fetched_at.astimezone().strftime("%H:%M")

    def _error_text(self, err: Exception) -> str:
        """위젯에 뜰 오류 한 마디. cooldown_core 가 이미 짧은 명사형으로 던진다 —
        '연결 실패' / '요청 과다' / '형식 변경'.

        **로그인 쪽만 여기서 갈아 끼운다** — 무엇이 잘못됐는지가 아니라 **무엇을 하면
        되는지**를 쓴다. 토큰이 낡은 건 로그아웃이 아니라 '한 번 이어 주면 되는' 일이라,
        옛 문구 '로그인 만료'(로그아웃된 줄 안다)를 되살리지 말 것.
        """
        if isinstance(err, LoginRequired):
            if self._revive_busy:
                return "다시 연결 중"
            if self._login_state == cooldown_login.NO_CLI:
                return "눌러서 클로드 코드 설치"
            # 로그아웃(CLI 가 말함) · 로그인이 끝남(자격 파일로 확실) — 잇기로는 안 된다
            if self._login_gone():
                return "클로드 코드 로그인 필요"
            if isinstance(err, TokenStale):
                return "눌러서 다시 연결"
            return "클로드 코드 로그인 필요"
        return str(err) or "알 수 없는 오류"

    def _tick(self):
        """1분마다 마지막 값으로 다시 그린다. 남은 시간이 조회 시점에 굳어
        '1분 후' 라고 떠 있는 동안 이미 초기화가 끝나 있는 일을 막는다.

        ★ 로그인이 막혀 있는 동안에는 **토큰이 되살아났는지도 여기서 본다.** 자격
        파일을 읽는 것뿐이라 공짜고(조회를 안 한다), 사용자가 클로드 코드를 한 번
        쓰면 **1분 안에 저절로 이어진다.** 이게 없으면 되살리기가 한 번 실패한 뒤
        폴링 간격(300초)·재시도 간격(600초)을 다 기다려야 해서, 정작 사람이 직접
        고쳐 놓은 뒤에도 위젯만 한참 멎어 있었다.
        """
        try:
            self._sync_layout()
            if isinstance(self.last_error, LoginRequired) and token_stale() is False:
                self.poller.refresh_now()
            elif isinstance(self.last_error, LoginRequired) and self.last_usage is None:
                self._recheck_setup()
            elif self.last_usage is not None and self.last_error is None:
                self.skin.show(self.last_usage, self._stamp(self.last_usage))
                self._apply_notice()
            elif self.last_usage is not None:
                # ★ 오류가 떠 있어도(연결 실패·토큰 낡음) 마지막 값으로 눈금·남은 시간은 계속 센다.
                #   옛날엔 여기를 건너뛰어, 밤새 토큰이 낡아 있으면 위젯 적정선이 그 시각에 멈추고
                #   메인 화면(1분마다 다시 셈)과 몇 %씩 벌어졌다(2026-11-15). 오류 표시는 다시 얹는다.
                self._replay()
        except Exception:  # noqa: BLE001
            pass
        finally:
            if self.alive:
                self.root.after(TICK * 1000, self._tick)

    def _stay_above(self):
        """붙어 있는 동안 작업표시줄에 가리지 않게 지킨다.

        작업표시줄은 눌릴 때마다 스스로를 맨 앞으로 올린다. 그때 가려지는 시간이
        곧 주기이므로 짧게 잡는다 — SetWindowPos 한 번이라 비용은 사실상 없다.
        다만 메뉴가 떠 있는 동안 올리면 그 메뉴를 덮어 버리므로 그때는 쉰다.

        ★ **전체화면 앱이 이 화면을 덮으면 잠시 물러난다** — 영상을 전체화면으로 보는데
          위젯만 맨 앞에 남아 있었다. '항상 위'를 내리는 것으로 충분하다(창을 감추면
          돌아올 때 자리·모양을 다시 잡아야 한다). 끝나면 원래대로 되돌린다.
        """
        try:
            # 고정을 풀었어도 작업표시줄 위에 옮겨 둔 바는 붙어 있는 것처럼 지킨다
            docked = (self.state["dock"] and self.skin.dockable) or self._on_taskbar()
            behind = fullscreen_over(self.root)
            want = False if behind else (docked or bool(self.state["topmost"]))
            if want != self._topmost_now:
                self._topmost_now = want
                self.root.attributes("-topmost", want)
            if behind != self._behind:
                self._behind = behind
                applog("전체화면 — 물러남" if behind else "전체화면 끝 — 돌아옴")
                if behind:
                    # ★ '항상 위'를 내리는 것만으로는 모자란다 — 방금 위젯을 눌렀다면
                    #   그 자리에서 여전히 영상 위에 있다. 한 번 **맨 뒤로 내린다.**
                    #   (Tk 의 lower 는 Tcl 안에서 SetWindowPos 를 부르므로 GIL 문제가 없다)
                    self.root.lower()
            # ★★ **작업표시줄에 덮였을 때만** 올린다(`taskbar_over`). 무조건 올리면 옆의
            #   어드민 상담 알림판과 걸쳐 있는 동안 둘이 번갈아 앞에 서며 깜빡인다.
            if (not behind and docked and not self._menu_open
                    and not popup_menu_open() and taskbar_over(self.root)):
                raise_above_taskbar(self.root)
        except Exception:  # noqa: BLE001
            pass
        finally:
            if self.alive:
                self.root.after(STAY_TICK, self._stay_above)

    def _on_taskbar(self) -> bool:
        """고정을 풀었어도 작업표시줄 위에 놓여 있는가 (슬림 바를 작업표시줄을 따라 옮긴 것)."""
        r = self.root
        return on_taskbar(r.winfo_x(), r.winfo_y(), r.winfo_width(), r.winfo_height())

    def _reassert_dock(self):
        """작업표시줄 아이콘이 늘거나 줄면 빈 자리가 옮겨간다 — 갱신할 때마다 다시 맞춘다."""
        # 끌고 있는 중이면 건드리지 않는다 (손 안에서 창이 작업표시줄로 튄다)
        # ★ 공룡 점프 중에도 — 판만큼 늘려 둔 창을 갱신 때마다 바 크기로 줄여 버린다
        if (self._dragging or self._dino_board is not None
                or not (self.state["dock"] and self.skin.dockable)):
            return
        spot = taskbar_slot(self.skin.width, self.height)
        if spot:
            self.root.geometry(
                f"{self.skin.width}x{self.height}+{spot[0]}+{spot[1]}"
            )

    # ---------------------------------------------------- [업데이트 대기]
    # 클로드 앱은 새 버전을 받아 두고 나중에 **실행 중인 세션을 죽이면서** 갈아끼운다.
    # 대기 중인지 미리 알려 주면 편할 때 껐다 켜서 피할 수 있다.
    # 판정은 cooldown_update 에만 있다. 클로드가 고쳐지면 이 블록째로 지운다.

    def _update_watch(self) -> None:
        """UPDATE_EVERY 마다 대기 여부를 물어 큐에 넣는다. 조회는 0.6초쯤 걸린다."""
        while self.alive:
            try:
                self.update_out.put(cooldown_update.check())
            except Exception:  # noqa: BLE001  못 물어봤으면 다음 차례에 다시
                pass
            time.sleep(UPDATE_EVERY)

    # -------------------------------------------------- 쿨다운 자기 새 버전
    def _newver_watch(self) -> None:
        """켜고 조금 뒤 한 번, 그 뒤로 `CHECK_EVERY` 마다 릴리스를 묻고, 새 버전이면 받아 둔다.
        받아 둔 것은 사람 입력이 `IDLE_MIN` 분 없을 때(또는 [지금 업데이트]) 바꿔 켠다.
        ★ 여기는 작업 스레드다. 화면 일(바꿔 켜기)은 `commands` 큐로 넘긴다."""
        time.sleep(cooldown_newver.FIRST_WAIT)
        selfup = cooldown_selfupdate.can_self_update()
        if selfup:
            try:
                done, kept = cooldown_selfupdate.cleanup()
                if done or kept:
                    applog("옛 버전 폴더 정리 — 지움 " + (", ".join(done) or "없음")
                           + (" · 못 지움 " + ", ".join(kept) if kept else ""))
            except Exception as e:  # noqa: BLE001
                applog(f"옛 버전 폴더 정리 실패 — {type(e).__name__}: {e}")
        while self.alive:
            wait = self._newver_turn(time.time(), selfup)
            if self._newver_wake.wait(wait):
                self._newver_wake.clear()

    def _newver_turn(self, now: float, selfup: bool) -> float:
        """감시 한 차례: 물을 때면 묻고, 받을 것이 있으면 받는다. 다음 차례까지 쉴 초를 준다."""
        if self._newver_ask or now >= self._newver_next:
            self._newver_ok_at = self._newver_limit.ok_at(now)
            if now >= self._newver_ok_at:
                self._ask_release(now)
                self._newver_ask = False
        if self._newver_ask:  # 방금 물어서 조금 뒤에 묻는다. 옛 주소로 받지 않는다
            return max(1.0, min(30.0, self._newver_ok_at - now))
        try:
            self._selfupd_step(self._newver_rel, selfup, now)
        except Exception as e:  # noqa: BLE001 — 한 번 어긋나도 감시는 이어 간다
            applog(f"쿨다운 업데이트 오류 — {type(e).__name__}: {e}")
        return 30.0

    def _ask_release(self, now: float) -> None:
        """릴리스를 묻고 새 버전·파일 준비 중·다음에 물을 때를 정한다(작업 스레드)."""
        self._newver_limit.asked(now)
        got, why = None, ""
        try:
            got = cooldown_newver.release()
            why = cooldown_newver.last_error
        except Exception as e:  # noqa: BLE001
            why = type(e).__name__
        self._latest_at = now
        self._latest_fail = got is None
        if got is None:
            applog(f"쿨다운 새 버전 확인 실패 — {why or '모름'}")
        else:
            old = self._newver_rel
            if old is not None and old.version != got.version and "실패" in self._selfupd_state:
                self._selfupd_state = self._selfupd_why = ""  # 옛 버전을 못 받은 것이다
            self._newver_rel = got
            self._latest = got.version
        rel = self._newver_rel
        newer = rel is not None and cooldown_newver.is_newer(rel.version, cooldown_newver.current())
        pending = newer and not rel.url
        if pending and not self._latest_pending:
            self._pending_since = now
            applog(f"쿨다운 {rel.version} 파일 준비 중 — 릴리스에 zip 이 아직 없음")
        self._latest_pending = pending
        self.newver_out.put(rel.version if newer and not pending else None)
        if pending:
            waited = now - self._pending_since
            self._newver_next = now + (cooldown_newver.PENDING_EVERY if waited < cooldown_newver.PENDING_LONG
                                       else cooldown_newver.PENDING_SLOW)
        else:
            self._newver_next = now + cooldown_newver.CHECK_EVERY

    def _selfupd_step(self, rel, selfup: bool, now: float) -> None:
        """받아 둘 것이 있으면 받고, 바꿔 켤 때면 화면 쪽에 넘긴다(작업 스레드)."""
        if not selfup or rel is None:
            return
        if not cooldown_newver.is_newer(rel.version, cooldown_newver.current()):
            return
        want_now = self._selfupd_now
        if not (want_now or self.state.get("self_update", True)):
            return
        if self._selfupd_state == "바꿔 켜는 중":
            return
        exe = cooldown_selfupdate.ready(rel.version)
        if exe is None and not rel.url:  # 파일 준비 중: 붙으면 이어서 받는다
            if want_now and now - self._selfupd_now_at > cooldown_selfupdate.NOW_KEEP:
                self._selfupd_now = False
            return
        if exe is None:
            if self._selfupd_state == "받기 실패" and not want_now and now < self._selfupd_retry:
                return
            self._selfupd_state, self._selfupd_why = "받는 중", ""
            exe, why = cooldown_selfupdate.fetch(rel)
            if exe is None:
                self._selfupd_state, self._selfupd_why = "받기 실패", why
                self._selfupd_now = False
                self._selfupd_retry = now + cooldown_newver.CHECK_EVERY
                applog(f"쿨다운 {rel.version} 받기 실패 — {why}")
                return
            applog(f"쿨다운 {rel.version} 받아 둠 — {os.path.dirname(exe)}")
        if self._selfupd_state != "바꿔 켜기 실패":
            self._selfupd_state, self._selfupd_why = "받아 둠", ""
        if want_now:
            self.commands.put(lambda: self._swap_to(exe, rel.version, True))
            return
        if self._selfupd_failed == rel.version:
            return
        try:
            idle = cooldown_update.user_idle_min()
        except Exception:  # noqa: BLE001
            return
        if idle >= cooldown_selfupdate.IDLE_MIN:
            self.commands.put(lambda: self._swap_to(exe, rel.version, False))

    def check_now(self) -> None:
        """[업데이트 확인] — 바로 묻는다. 방금 물었거나 한도에 걸리면 물어도 되는 때에 한 번 묻는다."""
        self._newver_ok_at = self._newver_limit.ok_at(time.time())
        self._newver_ask = True
        self._newver_wake.set()

    def update_now(self) -> None:
        """[지금 업데이트] — 조용함을 기다리지 않고 받아서 바꿔 켠다. 소스로 돌면 릴리스 페이지.
        zip 주소가 없거나 앞서 받기에 실패했으면 릴리스부터 다시 묻는다(그사이 붙었거나 주소가 바뀌었을 수 있다)."""
        if not cooldown_selfupdate.can_self_update():
            self.open_release()
            return
        self._selfupd_now_at = time.time()
        self._selfupd_now = True
        rel = self._newver_rel
        if self._selfupd_state == "받기 실패" or rel is None or not rel.url:
            self._newver_ok_at = self._newver_limit.ok_at(time.time())
            self._newver_ask = True
        if self._selfupd_state in ("받기 실패", "바꿔 켜기 실패"):
            self._selfupd_state = self._selfupd_why = ""
        self._newver_wake.set()

    def _swap_to(self, exe: str, ver: str, forced: bool) -> None:
        """새 버전을 띄우고 이쪽은 끝낸다(Tk 차례). 내 뮤텍스를 먼저 놓는다(`cooldown_selfupdate` 3)."""
        if self._selfupd_state == "바꿔 켜는 중" or not self.alive:
            return
        if not forced and self.main.is_open():
            return  # 메인 화면을 보는 중 — 다음 차례에
        self._selfupd_now = False
        self._selfupd_state = "바꿔 켜는 중"
        applog(f"쿨다운 {ver} 로 바꿔 켬 — {'지금 업데이트' if forced else '자리 빔'}")
        self._remember_spot()
        save_state(self.state)
        release_mutex()
        try:
            proc = cooldown_selfupdate.launch(exe, sys.argv)
        except OSError as e:
            self._swap_failed(ver, f"못 띄움 {e}")
            return
        threading.Thread(target=self._swap_wait, args=(proc, ver), daemon=True).start()

    def _swap_wait(self, proc, ver: str) -> None:
        if cooldown_selfupdate.wait_mutex(MUTEX_NAME, proc):
            self.commands.put(lambda: self.quit(f"새 버전 {ver} 로 바꿔 켬"))
            return
        code = proc.poll()
        why = f"새 것이 끝남 {code}" if code is not None else "새 것이 안 뜸"
        self.commands.put(lambda: self._swap_failed(ver, why))

    def _swap_failed(self, ver: str, why: str) -> None:
        if already_running():  # 그 사이 누가 잡았다(새 것이 늦게 떴다) — 그쪽에 맡긴다
            self.quit(f"새 버전 {ver} 로 바꿔 켬 (늦게 뜸)")
            return
        self._selfupd_state, self._selfupd_why = "바꿔 켜기 실패", why
        self._selfupd_failed = ver
        applog(f"쿨다운 {ver} 로 바꿔 켜기 실패 — {why}")

    def _on_new_version(self, ver: str | None) -> None:
        """메뉴 맨 위 항목을 세우고, **버전마다 한 번** 트레이로 알린다.
        알아서 바꿔 켤 것이면(exe·스위치 켬) 알리지 않는다 — 곧 바뀐다."""
        self._new_version = ver
        try:
            self.tray.update_menu()
        except Exception:  # noqa: BLE001
            pass
        auto = cooldown_selfupdate.can_self_update() and self.state.get("self_update", True)
        if ver and not auto and self.state.get("newver_told") != ver:
            self.state["newver_told"] = ver
            save_state(self.state)
            applog(f"쿨다운 새 버전 {ver} 알림")
            self._tray_say(f"클로드 쿨다운 새 버전 {ver}\n우클릭 > {Label.NEWVER}")

    def toggle_self_update(self) -> None:
        self.state["self_update"] = not self.state.get("self_update", True)
        save_state(self.state)
        if self.state["self_update"]:
            self._newver_wake.set()

    def open_release(self) -> None:
        """릴리스 페이지를 브라우저로 연다. ★ `os.startfile` 금지(하지 말 것 절) — explorer 로 넘긴다."""
        import subprocess

        try:
            subprocess.Popen(["explorer.exe", cooldown_newver.RELEASE_PAGE],
                             env=cooldown_env.clean_env(), close_fds=True)
        except OSError as e:
            self._tray_say(f"릴리스 페이지를 못 열었습니다 · {e}")

    def _update_menu_label(self) -> str:
        """트레이 메뉴 항목 이름 = 하는 일 + 지금 값."""
        p = self._update_pending
        if p is None:
            return Label.UPDATE
        return f"{Label.UPDATE} ({p.target})"

    def toggle_auto_update(self) -> None:
        self.state["auto_update"] = not bool(self.state.get("auto_update"))
        self.var_auto_update.set(bool(self.state["auto_update"]))
        save_state(self.state)

    def _on_update_state(self, pending: cooldown_update.Pending | None) -> None:
        was = self._update_pending
        self._update_pending = pending

        if pending is None:
            self._update_warned = ""
        elif self._update_warned != pending.target:
            # ★★ **버전마다 딱 한 번**이다. 예전엔 적용이 끝날 때마다 이 표시를 지워서,
            #   적용이 안 먹히면 5분마다 같은 알림이 다시 떴다 — 하룻밤에 100통이
            #   쌓였다(2026-08-14). 새 버전이 나오기 전에는 다시 알리지 않는다.
            # 자동으로 갈 수 있는 것만 자동이라고 말한다 — 자동 적용은 윈도우가 실제로
            # 등록을 미뤄 뒀을 때(`staged`)만 돈다(`_auto_update_try`).
            auto_will = bool(self.state.get("auto_update")) and pending.staged
            hint = (
                "작업이 없고 자리를 비우면 알아서 적용합니다"
                if auto_will
                else f"우클릭 > {Label.UPDATE}"
            )
            self.tray.notify(
                f"{pending.line}\n"
                "그대로 두면 작업 도중 클로드가 강제로 닫힙니다.\n" + hint,
                "클로드 쿨다운",
            )
            self._update_warned = pending.target

        # 문구가 실제로 바뀌었을 때만 다시 그린다
        if (was.target if was else None) != (pending.target if pending else None):
            self._redraw()

        if pending is not None and self.state.get("auto_update"):
            self._auto_update_try(pending)

    def _auto_update_try(self, pending: cooldown_update.Pending) -> None:
        """조용하면 묻지 않고 적용한다. 아니면 다음 차례(5분 뒤)에 다시 본다.

        ★★ **되풀이하지 않는다.** 적용은 클로드를 죽이는 일이라, 안 끝난 것을 5분마다
        다시 하면 **밤새 클로드가 5분마다 사라진다**(2026-08-14 03:53~13:09 에 실제로
        그랬다 — 원격 대기까지 같이 죽었다). 그래서 버전마다 `AUTO_TRIES`(3번)까지,
        실패하면 `AUTO_RETRY_GAP`(30분) 띄우고 다시 한다. 그 뒤로는 손 떼고 사람이
        메뉴에서 부르기를 기다린다.
        """
        if self._update_busy:
            return
        if self._update_tries.get(pending.target, 0) >= AUTO_TRIES:
            return
        last = self._update_last.get(pending.target, 0.0)
        if last and time.time() - last < AUTO_RETRY_GAP:
            return
        # ★ 윈도우가 실제로 등록을 미뤄 뒀을 때만 자동으로 한다(이벤트 658).
        #   업데이터가 새 버전을 '봤다' 는 것뿐이면 껐다 켜도 끝낼 것이 없다.
        if not pending.staged:
            return
        ok, _why = cooldown_update.safe_now()
        if not ok:
            return

        self._update_busy = True
        target = pending.target

        def worker():
            # 판정과 실행 사이에 작업이 시작됐을 수 있다 — 죽이기 직전에 한 번 더 본다.
            # ★ 여기서만 `deep=True` 다: 세션 아래에서 **실제로 도는 프로세스**까지 본다
            #   (긴 빌드·백그라운드 작업은 도는 동안 세션 기록을 안 써서 '조용함' 으로 보인다).
            #   몇 초 걸리므로 화면 차례가 아니라 이 작업 스레드에서만 부른다.
            still, why = cooldown_update.safe_now(deep=True)
            if not still:
                applog(f"업데이트 자동 적용 접음 — {why}")
                self.update_done.put((True, True, "", target))  # 조용히 물러난다
                return
            ok, detail = False, ""
            try:
                ok, detail = cooldown_update.apply(target=target)
                # 다시 판정도 여기서(작업 스레드에서) 한다 — 0.6초 걸려 화면을 붙잡으면 안 된다
                self.update_out.put(cooldown_update.check())
            except Exception as e:  # noqa: BLE001
                ok, detail = False, str(e)
            finally:
                # ★ 무슨 일이 있어도 **결과를 돌려준다.** 여기서 빠져나가면 `_update_busy`
                #   가 True 로 굳어 자동 적용이 그날 이후로 영영 안 돈다.
                self.update_done.put((True, ok, detail, target))

        threading.Thread(target=worker, daemon=True).start()

    def apply_update(self) -> None:
        """클로드를 껐다 켜서 미뤄둔 등록을 지금 끝낸다. 되돌릴 수 없어 한 번 묻는다."""
        if self._update_busy:
            return
        p = self._update_pending
        if p is None:
            messagebox.showinfo(
                "클로드 쿨다운", "대기 중인 업데이트가 없습니다.", parent=self.root
            )
            return

        when = f"\n내려받은 시각   {p.since:%m/%d %H:%M}" if p.since else ""
        # [오래 도는 작업] 무엇이 끊기는지 **이름을 대고** 묻는다. 마지막으로 잰 값이라
        # 몇 분 묵었을 수 있지만, 여기서 몇 초를 붙잡아 다시 재면 창이 늦게 뜬다.
        running = ""
        if self._jobs:
            names = " · ".join(
                f"{n} ({self._job_age(m)})" for n, m, _pid in self._jobs[:3]
            )
            running = f"\n지금 도는 것   {names}"
        if not messagebox.askyesno(
            Label.UPDATE,
            f"지금 버전   {p.current}\n"
            f"대기 버전   {p.target}{when}{running}\n\n"
            "클로드를 지금 닫고 새 버전으로 다시 켭니다.\n"
            "돌고 있는 작업은 여기서 중단됩니다 (대화 기록은 남습니다).\n\n"
            "계속할까요?",
            parent=self.root,
        ):
            return

        self._update_busy = True

        target = p.target

        def worker():
            ok, detail = False, ""
            try:
                ok, detail = cooldown_update.apply(target=target)
                # 다시 판정도 여기서(작업 스레드에서) 한다 — 0.6초 걸려 화면을 붙잡으면 안 된다
                self.update_out.put(cooldown_update.check())
            except Exception as e:  # noqa: BLE001
                ok, detail = False, str(e)
            finally:
                self.update_done.put((False, ok, detail, target))

        threading.Thread(target=worker, daemon=True).start()

    def _on_update_done(self, auto: bool, ok: bool, detail: str, target: str) -> None:
        self._update_busy = False
        if detail:
            applog(f"업데이트 {'자동 ' if auto else ''}적용 — {target} — {detail}")
            # ★ **자동은 성공만 알린다.** 자리를 비운 사이에 실패해서 뜬 오류 알림은
            #   돌아와 볼 때 할 일이 없는 잔소리다 — 어차피 30분 뒤에 다시 한다.
            #   실패는 로그(`~/.claude_cooldown_app.log`)에만 남는다.
            if ok:
                head = "조용해서 자동으로 적용했습니다\n" if auto else ""
                self.tray.notify(head + detail, "클로드 쿨다운")
            elif not auto:
                self.tray.notify(detail, "클로드 쿨다운")
        if auto and target and detail:
            # 물러난 것(detail 이 빈 것)은 시도로 세지 않는다 — 죽인 적이 없다.
            # ★★ **죽였으면 센다 — 됐든 안 됐든.** 실패했을 때만 세면, 안 끝났는데 끝났다고
            #    돌아온 한 번이 빗장을 통째로 지나가 **30분마다 밤새** 클로드를 죽인다
            #    (2026-08-14 사고가 주기만 늘려 되살아나는 길이다). 진짜로 끝났으면 대기가
            #    사라져 여기 다시 안 오므로, 성공을 세도 잃는 것이 없다.
            self._update_last[target] = time.time()
            n = self._update_tries.get(target, 0) + 1
            self._update_tries[target] = n
            if not ok and n >= AUTO_TRIES:
                applog(f"업데이트 자동 적용 그만둠 — {target} (이제 사람이 눌러야 함)")
        if not ok and not auto:
            messagebox.showwarning(
                "클로드 쿨다운", detail or "적용하지 못했습니다", parent=self.root
            )

    # ------------------------------------------------ [업데이트 대기] 끝

    # ---------------------------------------------------- [오래 도는 작업]
    # 세션이 백그라운드로 돌려 놓은 것(긴 빌드·스크립트·개발 서버)은 **클로드 데스크톱과
    # 한 묶음(job)** 이라, 앱이 강제로 업데이트될 때 통째로 죽는다. 그러고 나면 옛 버전을
    # 붙잡은 프로세스가 남아 다음 실행이 `이 파일을 다른 응용 프로그램에서 사용 중입니다`
    # 로 막히기도 한다. 오래 떠 있을수록 그 창에 걸릴 확률이 올라가므로, **잊고 켜 둔 것을
    # 사람에게 알려 준다.** 자동 적용이 물러나는 까닭도 같은 값에서 나온다.

    def _jobs_watch(self) -> None:
        """JOBS_EVERY 마다 세션 아래에 달린 것을 재어 큐에 넣는다. 한 번에 몇 초 걸린다.

        ★ **`busy_only=False`** — 여기는 '지금 일하는가' 가 아니라 '떠 있는가' 를 본다.
          CPU 로 세면 멎은 셸이 목록에서 들락거려 알림이 되풀이된다(`cooldown_update` 맨 위).
        ★ **못 쟀으면(None) 큐에 안 넣는다** — 빈 목록으로 넘기면 '작업이 끝났다' 로 읽혀
          알림이 다시 무장되고, 다음 차례에 같은 것으로 또 알린다.
        """
        while self.alive:
            try:
                jobs = cooldown_update.session_jobs(busy_only=False)
                if jobs is not None:
                    self.jobs_out.put(jobs)
            except Exception:  # noqa: BLE001  못 쟀으면 다음 차례에 다시
                pass
            time.sleep(JOBS_EVERY)

    @staticmethod
    def _job_age(mins: int) -> str:
        """위젯의 좁은 자리에 얹을 기간. 명사형 한 마디."""
        return f"{mins // 60}시간째" if mins >= 120 else f"{mins}분째"

    def _long_job(self) -> tuple[str, int, int] | None:
        """LONG_JOB_MIN 을 넘겨 떠 있는 것. 없으면 None (오래된 것부터 온다)."""
        if self._jobs and self._jobs[0][1] >= LONG_JOB_MIN:
            return self._jobs[0]
        return None

    def _on_jobs(self, jobs: list[tuple[str, int, int]]) -> None:
        was = self._long_job()
        self._jobs = jobs
        now = self._long_job()

        # ★★ **무장을 푸는 것은 알린 그 프로세스가 끝났을 때뿐이다**(2026-09-21).
        #   옛 코드는 '지금 오래 도는 것이 없으면' 풀었는데, 목록이 한 번만 비어도
        #   (못 쟀거나 CPU 로 세다 놓쳤거나) 다음 차례에 같은 것으로 또 알렸다 —
        #   6시간째 멎어 있던 bash 하나로 알림이 밤새 쌓였다.
        live = {pid for _name, _mins, pid in jobs}
        if self._jobs_warned is not None and self._jobs_warned not in live:
            self._jobs_warned = None  # 끝났으니 다음에 또 생기면 다시 알린다

        if now is not None and self._jobs_warned is None:
            # ★ **한 프로세스에 한 번만 알린다.** 개발 서버처럼 온종일 도는 것도 여기
            #   잡히는데, 5분마다 다시 띄우면 하룻밤에 알림이 쌓인다(업데이트 대기에서
            #   이미 겪었다).
            # ★ 이름 뒤에 조사를 붙이지 않는다 — `node.exe 를` · `gradle 를` 처럼
            #   받침에 따라 틀린 조사가 그대로 나간다. 이름은 괄호로 값만 보여 준다.
            name, mins, pid = now
            self.tray.notify(
                f"오래 도는 세션 작업: {name} ({self._job_age(mins)})\n"
                "클로드가 업데이트되면 여기서 끊깁니다.",
                "클로드 쿨다운",
            )
            self._jobs_warned = pid

        # 문구가 실제로 바뀔 때만 다시 그린다
        if (was is not None) != (now is not None):
            self._redraw()

    # ------------------------------------------------ [오래 도는 작업] 끝

    # ---------------------------------------------------- [남은 식구]
    # 강제 업데이트는 클로드 본체만 죽이고 세션이 띄운 셸·스크립트는 남길 수 있다. 그것이
    # 옛 앱 컨테이너(job)를 붙잡아 새 버전이 `이 파일을 다른 응용 프로그램에서 사용 중입니다`
    # 로 안 켜진다(2026-09-23 02:14~05:22, 재부팅으로만 풀림). 판정·치우기는
    # `cooldown_leftover` 에만 있다. 클로드가 고쳐지면 이 블록째로 지운다.

    def _leftover_watch(self) -> None:
        """FAMILY_EVERY 마다 클로드 식구를 적고, 앱이 사라진 채 막혀 있으면 치운다."""
        watch = cooldown_leftover.Watch()
        while self.alive:
            try:
                res = watch.step()
                if res is not None:
                    self.leftover_out.put(res)
            except Exception as e:  # noqa: BLE001  못 봤으면 다음 차례에 다시
                applog(f"남은 식구 보기 오류 — {e}")
            time.sleep(FAMILY_EVERY)

    def _on_leftover(self, res: cooldown_leftover.Result) -> None:
        names = " · ".join(res.names[:4])
        applog(
            f"클로드 안 켜짐 풀기 — {res.why} — 남은 것 {names}"
            + (f" — 안 죽은 것 {' · '.join(res.stuck)}" if res.stuck else "")
            + f" — {'다시 켜짐' if res.ok else '안 켜짐'}"
        )
        if res.ok:
            self.tray.notify(
                f"클로드가 다시 켜졌습니다 ({res.why})\n"
                f"옛 세션이 남긴 것 정리: {names}",
                "클로드 쿨다운",
            )
        else:
            # ★ 안 되면 되풀이하지 않는다(`Watch` 가 사라질 때마다 한 번만 한다).
            #   남은 길은 재부팅뿐이라 그렇게 말한다.
            self.tray.notify(
                "클로드가 안 켜집니다\n윈도우를 다시 시작해야 합니다",
                "클로드 쿨다운",
            )

    # ------------------------------------------------ [남은 식구] 끝

    # --------------------------------------------- 클로드 코드(npm) 새 버전 받기
    # 새 모델은 클로드 코드 새 버전과 같이 나온다. 원격 대기·그 아래 세션·핑이 쓰는 npm 전역
    # 클로드 코드는 스스로 안 올라가서(대화형으로 켤 때만 올라간다), 2026-09-23 Opus 5.5 를
    # 반나절 넘게 못 썼다. 판정·설치는 `cooldown_cli` 에만 있다.

    def _cli_watch(self) -> None:
        """CLI_EVERY 마다 npm 에 새 버전을 묻고, 있으면 바로 깐다. 결과만 큐로 넘긴다.

        ★ 까는 것은 돌던 세션을 안 죽인다(`cooldown_cli` 맨 위) — 그래서 조용할 때를
          기다리지 않는다. 새로 여는 세션부터 새 버전이다.
        """
        time.sleep(CLI_FIRST)
        said = None  # 손대지 않는 까닭 — 바뀔 때만 로그에 적는다
        while self.alive:
            try:
                c = cooldown_cli.check()
                if c.skip != said and c.skip not in ("", "npm 에 못 물어봄"):
                    applog(f"클로드 코드 새 버전 받기 안 함 — {c.skip}")
                said = c.skip
                if c.behind:
                    n = self._cli_tries.get(c.latest, 0)
                    if n < CLI_TRIES:
                        self._cli_tries[c.latest] = n + 1
                        ok, detail = cooldown_cli.install(c.latest)
                        self.cli_out.put((ok, c.current, c.latest, detail, n + 1))
                        if ok:
                            # 전에 옆으로 치워 둔 옛 버전 폴더 중 이제 놓인 것을 지운다
                            gone = cooldown_cli.sweep()
                            if gone:
                                applog(f"클로드 코드 옛 버전 폴더 지움 — {gone}개")
            except Exception as e:  # noqa: BLE001  못 했으면 다음 차례에 다시
                applog(f"클로드 코드 새 버전 받기 오류 — {e}")
            time.sleep(CLI_EVERY)

    def _on_cli(self, ok: bool, was: str, new: str, detail: str, tries: int) -> None:
        applog(f"클로드 코드 새 버전 {'받음' if ok else '못 받음'} — {was} → {new} — {detail}")
        if ok:
            # ★ 성공만 알린다(업데이트 자동 적용과 같은 결). 실패는 30분 뒤 다시 하고,
            #   `CLI_TRIES` 번 다 안 되면 로그에만 남는다.
            # ★ 원격 대기는 갈아 끼우지 않는다 — 세션을 경로로 띄우므로 새로 여는 세션은
            #   이미 새 버전이다(`Remote.stale` 설명). 갈아 끼우면 열어 둔 세션만 죽는다.
            self._tray_say(f"클로드 코드 {new} 설치됨\n새로 여는 세션부터 새 버전")
        elif tries >= CLI_TRIES:
            applog(f"클로드 코드 {new} 받기 그만둠 (다음 버전을 기다림)")

    # ------------------------------------------- 윈도우 업데이트 재시작 대기
    # 클로드 앱 업데이트(위)는 클로드만 죽이지만, 이쪽은 **PC 가 통째로** 꺼진다.
    # 2026-09-09 12:29 에 그렇게 당했다 — 활성 시간(18~12) 이 끝나자마자 윈도우가
    # 오전에 깔아 둔 업데이트 셋을 적용하느라 연달아 세 번 재시작했고, 돌던 세션이 날아갔다.
    # 판정은 cooldown_reboot 에만 있다. 여기는 언제 알릴지만 정한다.

    def _reboot_tick(self) -> None:
        """재시작이 밀려 있는지 본다. 레지스트리 읽기뿐이라 스레드로 뺄 것도 없다."""
        try:
            self._on_reboot_state(cooldown_reboot.check())
        except Exception:  # noqa: BLE001  못 읽었으면 다음 차례에 다시
            pass
        finally:
            if self.alive:
                self.root.after(REBOOT_TICK * 1000, self._reboot_tick)

    def _on_reboot_state(self, pending: cooldown_reboot.Pending | None) -> None:
        was = self._reboot_pending
        self._reboot_pending = pending

        if pending is None:
            self._reboot_warned.clear()  # 재시작이 끝났거나 취소됐다 — 다시 알릴 수 있게
        else:
            # **대기마다 두 번까지.** 밀린 걸 안 때 한 번, 재시작 창이 실제로 열릴 때
            # 한 번. 창이 열리기 전 알림은 '몇 시부터' 를 알려 주는 값이 있고, 열릴 때
            # 알림은 '지금 피하라' 는 값이 있다. 그 뒤로는 잠자코 위젯에만 남겨 둔다 —
            # 클로드 업데이트 알림이 하룻밤에 100통 쌓였던 일(2026-08-14)을 되풀이하지 않는다.
            key = f"{pending.sig}|{'now' if pending.imminent else 'wait'}"
            if key not in self._reboot_warned:
                self.tray.notify(
                    f"{pending.line}\n"
                    f"{pending.when} — 돌던 작업이 통째로 날아갑니다.\n"
                    "편할 때 직접 재시작해 두세요.",
                    "클로드 쿨다운",
                )
                self._reboot_warned.add(key)

        # 문구가 실제로 바뀌었을 때만 다시 그린다 (1분마다 깜빡이지 않게)
        if (was.short if was else "") != (pending.short if pending else ""):
            self._redraw()

    # --------------------------------------- 윈도우 업데이트 재시작 대기 끝

    # ------------------------------------------- 클로드 코드 로그인이 끝나는 날
    # 아래 '로그인 잇기' 는 리프레시 토큰이 살아 있어야 되는 일이다. 그 리프레시 토큰은 발급
    # 약 한 달 뒤 **절대 만료**되고(원격 대기가 쉬지 않고 돌아도 안 늘어난다) 그때는 사람이
    # `claude auth login` 을 다시 해야 한다. 2026-10-07 에 폰 원격 세션이 '다시 로그인해야
    # 합니다' 로 멎고서야 알았다. 판정은 cooldown_login.expiry 에만 있다. 여기는 언제 알릴지만.

    def _expiry_tick(self) -> None:
        """자격 파일을 읽어 판정한다(CLI 를 안 부른다, 1분마다). 파일이 없을 때만 CLI 에게 묻는다."""
        try:
            exp = cooldown_login.expiry()
            # 못 읽은 것(CLI 가 쓰는 중)은 옛 판정을 지킨다 — 안 그러면 줄이 1분 사라졌다 돌아온다.
            # 파일이 아예 없을 때만 '모름' 으로 바꾸고 CLI 에게 묻는다.
            if exp is not None or not os.path.exists(cooldown_login.cred_path()):
                self._expiry = exp
            if self._expiry is None:
                self._auth_check()
            else:
                self._auth_logged_in = None  # 파일이 있으면 그것만 본다
            self._on_expiry()
        except Exception:  # noqa: BLE001  못 읽었으면 다음 차례에 다시
            pass
        finally:
            if self.alive:
                self.root.after(TICK * 1000, self._expiry_tick)

    def _auth_check(self) -> None:
        """`claude auth status` 를 창 없이 묻는다(몇 초 걸려 제 스레드에서). AUTH_GAP 에 한 번."""
        now = time.monotonic()
        if self._auth_busy or now - self._auth_at < AUTH_GAP:
            return
        self._auth_busy = True
        self._auth_at = now

        def worker():
            try:
                status = cooldown_login.auth_status()
                self.auth_out.put(None if status is None else bool(status.get("loggedIn")))
            except Exception:  # noqa: BLE001
                self.auth_out.put(None)

        threading.Thread(target=worker, daemon=True).start()

    def _login_gone(self) -> bool:
        """다시 로그인해야 하나 — 자격 파일이 1순위, 파일이 없으면 CLI 가 말한 것."""
        if self._login_state == cooldown_login.LOGGED_OUT:
            return True
        if self._expiry is not None:
            return self._expiry.gone
        return self._auth_logged_in is False

    def _login_short(self) -> str:
        """위젯 알림 자리의 한 마디 — `로그인 필요` · `로그인 만료 D-3`. 없으면 빈 문자열."""
        if self._login_gone():
            return "로그인 필요"
        return self._expiry.short if self._expiry is not None else ""

    def _login_line(self) -> str:
        """트레이 풍선 도움말·알림의 한 줄. 위젯보다 자리가 있어 끝나는 시각까지 말한다."""
        if self._login_gone():
            return "클로드 코드 로그인 필요"
        exp = self._expiry
        if exp is None or not exp.soon:
            return ""
        return f"클로드 코드 {exp.short} ({exp.when})"

    def _on_expiry(self) -> None:
        """판정이 바뀌었으면 위젯·트레이 메뉴를 고치고, 알릴 날이면 한 번 알린다."""
        short = self._login_short()
        if short != self._login_shown:
            self._login_shown = short
            self._redraw()
            self._refresh_error_text()  # 막혀 있으면 오류 한 줄도 (`클로드 코드 로그인 필요`)
            self._render_login()
            if self.last_usage is not None and self.last_error is None:
                self.tray.title = self._tray_text(self.last_usage)[:127]
        item = bool(short)
        if item != self._relogin_item:
            self._relogin_item = item
            try:
                self.tray.update_menu()
            except Exception:  # noqa: BLE001 — 트레이가 아직 안 떴으면 뜰 때 짓는다
                pass
        self._login_warn()

    def _login_warn(self) -> None:
        """트레이 알림은 **종류마다 하루 한 번만**(`D-3` · `로그인 필요`).

        보낸 날을 상태 파일에 적어 두므로 껐다 켜도 같은 날은 다시 안 뜬다. 판정이 들락거려도
        (CLI 가 파일을 쓰는 순간 등) 날짜로 막으므로 되풀이되지 않는다 — 업데이트 대기 알림이
        하룻밤에 100통 쌓였던 일(2026-08-14)을 되풀이하지 않는다.
        """
        line = self._login_line()
        if not line:
            return
        kind = "gone" if self._login_gone() else "soon"
        today = f"{datetime.now():%Y-%m-%d}"
        warned = self.state.get("login_warned")
        if not isinstance(warned, dict):
            warned = {}
        if warned.get(kind) == today:
            return
        warned[kind] = today
        self.state["login_warned"] = warned
        save_state(self.state)
        applog(f"로그인 알림 — {line}")
        self._tray_say(f"{line}\n우클릭 > {Label.RELOGIN}")

    def relogin(self) -> None:
        """`클로드 다시 로그인` — 장기 토큰을 뺀 파워셸 창에 `claude auth login` 을 띄운다.
        로그인은 사람이 브라우저에서 한다. 끝나면 `_expiry_tick` 이 1분 안에 알아챈다."""
        if cooldown_login.open_login_console():
            applog("클로드 다시 로그인 — 로그인 창 열기")
            self._watch_connect()
        else:
            self.install_cli()

    def install_cli(self) -> None:
        """`설치하고 로그인` — 처음 쓰는 PC. 파워셸 창에서 공식 설치기 → `auth login` 까지.
        끝나면 자격 파일이 생기고 `_tick` 이 1분 안에 알아채 조회를 다시 한다."""
        if cooldown_login.open_install_console():
            applog("클로드 코드 설치 — 설치 창 열기")
            self._watch_connect()
        else:
            applog("클로드 코드 설치 — 설치 창을 못 엶")
            self._tray_say(
                "설치 창을 못 열었어요.\n파워셸에서 irm https://claude.ai/install.ps1 | iex 실행 뒤 "
                "claude auth login"
            )

    # -------------------------------------------------- 로그인·설치 창이 끝나기 기다리기
    @staticmethod
    def _cred_mark():
        """자격 파일의 (수정 시각, 크기). 없으면 None — 창을 연 뒤 바뀌었는지만 본다."""
        try:
            st = os.stat(cooldown_login.cred_path())
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return None

    def _connecting(self) -> bool:
        """로그인·설치 창을 열어 두고 끝나기를 기다리는 중인가."""
        return time.monotonic() < self._connect_until

    def _watch_connect(self) -> None:
        """창을 열었다 — CONNECT_POLL 마다 자격 파일을 보고, 새 로그인이 적히면 곧바로 잇는다."""
        self._connect_until = time.monotonic() + CONNECT_WAIT
        self._connect_mark = self._cred_mark()
        if self._connect_job is None:
            self._connect_job = self.root.after(CONNECT_POLL * 1000, self._connect_poll)
        self._render_login()

    def _connect_poll(self) -> None:
        self._connect_job = None
        try:
            mark = self._cred_mark()
            if mark is not None and mark != self._connect_mark and token_stale() is False:
                # 새 로그인이 적혔다 — 판정을 다 지우고 곧바로 조회한다
                self._connect_until = 0.0
                self._login_state = ""
                self._revive_fails = 0
                self._auth_logged_in = None
                self._expiry = cooldown_login.expiry()
                applog("클로드 코드 연결됨 — 로그인 창에서 로그인 마침")
                self._tray_say("클로드 코드와 연결됐어요")
                self.poller.refresh_now()
                self._on_expiry()
                self._refresh_error_text()
                self._render_login()
                return
            self._recheck_setup()
        except Exception:  # noqa: BLE001  못 읽었으면 다음 차례에 다시
            pass
        if self.alive and self._connecting():
            self._connect_job = self.root.after(CONNECT_POLL * 1000, self._connect_poll)
        else:
            self._render_login()  # 그만 본다 — 팝업 문구를 '기다리는 중' 에서 되돌린다

    def _recheck_setup(self) -> None:
        """처음 쓰는 PC 의 판정(`클로드 코드 없음`·`로그인 안 함`)을 다시 본다. CLI 를 안 부른다.

        옛날엔 한 번 정하면 붙들고 있어서, 설치만 마치고 로그인 전에 창을 닫으면 위젯이 계속
        `눌러서 클로드 코드 설치` 를 내밀었다(이미 깔렸는데 또 설치 창).
        """
        if self._login_state not in (cooldown_login.NO_CLI, cooldown_login.LOGGED_OUT):
            return
        if cooldown_ping.find_claude() is None:
            st = cooldown_login.NO_CLI
        elif not os.path.exists(cooldown_login.cred_path()):
            st = cooldown_login.LOGGED_OUT
        else:
            st = self._login_state  # 파일이 생겼다 — 나머지는 조회·되살리기가 가른다
        if st != self._login_state:
            self._login_state = st
            self._refresh_error_text()
            self._render_login()

    # --------------------------------------- 클로드 코드 로그인이 끝나는 날 끝

    def _notice_text(self) -> str:
        """위젯에 얹을 알림 문구 (값은 멀쩡할 때) — 자동 시작이 실패했거나 놓쳤을 때.

        위젯 자리가 좁아 **여기서만은 '핑' 으로 짧게 쓴다**(메뉴·팝업·트레이는 그대로
        '자동 시작'). 시각을 앞세우고 **까닭은 붙이지 않는다** — 까닭은 트레이 알림과
        실행 기록에 있다.
        """
        # 맨 앞은 윈도우 재시작 대기다 — 클로드만 죽는 게 아니라 PC 가 통째로 꺼진다
        if self._reboot_pending is not None:
            return self._reboot_pending.short
        # [업데이트 대기] 핑보다 앞선다 — 이건 놓치면 작업이 통째로 날아간다
        if self._update_pending is not None:
            return self._update_pending.short
        # 클로드 코드 로그인이 끝났으면 핑·원격 대기도 다 막힌다 — 그 실패들의 뿌리라 앞에 둔다
        login = self._login_short()
        if login and self._login_gone():
            return login
        if self._ping_on():
            if self._ping_fail is not None:  # 실패가 놓침보다 급하다 (지금 안 열린 것)
                return f"{self._ping_fail[0]:%H:%M} 시작 실패"
            if self._missed_dt is not None:
                return f"{self._missed_dt:%H:%M} 시작 놓침"
        # 끝나는 날이 다가오는 것(`로그인 만료 D-3`)은 핑 뒤다 — 지금 막힌 것은 없다
        if login:
            return login
        # [오래 도는 작업] 핑보다 뒤다 — 지금 당장 잃는 것은 없지만, 클로드가 업데이트되면
        # 끊기므로 사람이 알고는 있어야 한다. 이름은 자리가 없어 빼고 기간만 말한다.
        long_job = self._long_job()
        if long_job is not None:
            return f"세션 작업 {self._job_age(long_job[1])}"
        # 원격 대기는 맨 뒤다 — 지금 잃는 것은 없고 폰에서 새 세션만 못 연다.
        # 여기서도 **까닭은 붙이지 않는다**(자리가 없다. 까닭은 트레이 알림에 있다).
        if self.remote_error:
            return "원격 연결 끊김"
        # 쿨다운 자기 새 버전은 맨 뒤다 — 자리가 비면 알아서 바꿔 켠다. 이 문구를 누르면 바로 한다
        return self._selfupd_notice()

    def _selfupd_notice(self) -> str:
        """위젯에 얹을 쿨다운 자기 업데이트 상태. 새 버전이 없으면 빈 문자열."""
        if self._selfupd_state == "바꿔 켜는 중":
            return "업데이트 중"
        if not self._new_version:
            return ""
        if self._selfupd_state == "받는 중":
            return "새 버전 받는 중"
        return f"새 버전 {self._new_version}"

    def _apply_notice(self) -> None:
        """스킨에 알림 문구를 얹는다. 오류가 떠 있으면(자리가 겹친다) 얹지 않는다."""
        try:
            self.skin.notice("" if self.last_error is not None else self._notice_text())
        except Exception:  # noqa: BLE001
            pass

    def _notice_is_update(self) -> bool:
        """지금 위젯 알림 자리에 뜬 것이 쿨다운 업데이트 문구인가. 바꿔 켜는 중이면 누를 것이 없다."""
        said = self._selfupd_notice()
        return (bool(said) and self.last_error is None and said != "업데이트 중"
                and self._notice_text() == said)

    def _notice_hit(self) -> bool:
        try:
            return bool(self.skin.notice_at(self._dx, self._dy))
        except Exception:  # noqa: BLE001
            return False

    def _redraw(self) -> None:
        """마지막 값으로 화면을 다시 그리고 알림을 다시 얹는다.
        알림이 사라질 때 스킨의 그 자리를 정상값으로 되돌리려면 show() 를 한 번 태워야 한다."""
        try:
            if self.last_usage is not None and self.last_error is None:
                self.skin.show(self.last_usage, self._stamp(self.last_usage))
            self._apply_notice()
        except Exception:  # noqa: BLE001
            pass

    def _show(self, usage: Usage):
        had_none = self.no_five
        usage = settle(usage, self.last_usage, had_none)
        self.last_usage = usage
        self.last_error = None
        if usage.no_five != had_none:
            self._five_changed(usage.no_five)
        # 조회가 됐다 = 로그인이 멀쩡하다. 되살리기 예산을 되돌려 놓는다 —
        # 안 그러면 며칠에 걸쳐 실패가 쌓여 자동 되살리기가 영영 멈춘다.
        self._revive_fails = 0
        self._revive_at = 0.0
        self._login_state = ""
        self._clear_busy()
        self._sync_layout()
        self.skin.show(usage, self._stamp(usage))
        self._apply_notice()
        self._sync_status()  # 상태 점을 초록으로 (바탕색도 정상으로 돌아왔다)
        self._reassert_dock()
        export(usage)
        cooldown_stats.record(usage)  # 통계용 기록 (값이 그대로면 안 쌓인다)
        self._start_push(usage)

        self.tray.icon = draw_icon(usage.main.pct)
        self.tray.title = self._tray_text(usage)[:127]

        # 5시간·주간을 따로 본다. 주간이 차면 며칠을 묶이므로 이쪽이 오히려 아프다.
        for key, limit in (("five", usage.five), ("week", usage.week)):
            if limit.pct is None:
                continue
            if limit.pct >= WARN_AT and not self.warned[key]:
                self.tray.notify(
                    f"{limit.label} 한도 {limit.pct:.0f}% 사용   {limit.left}",
                    "클로드 쿨다운",
                )
                self.warned[key] = True
            elif limit.pct < WARN_CLEAR:
                self.warned[key] = False

    def _tray_text(self, usage: Usage) -> str:
        parts = ["클로드 쿨다운"]
        for limit in (usage.five, usage.week):
            if limit.pct is not None:
                parts.append(f"{limit.label} {limit.pct:.0f}%  {limit.left}")
        # 좁은 스킨(슬림 바)에는 눈금만 서므로, 숫자는 여기서도 읽을 수 있게 한다
        p = marks(usage).week
        if p is not None:
            parts.append(f"이번 주 적정선 {p.due:.0f}%  ·  {p.verdict}")
        # 위젯 알림 자리는 한 줄뿐이라 '몇 건인지'까지는 못 적는다 — 여기서 마저 말한다
        if self._reboot_pending is not None:
            parts.append(f"{self._reboot_pending.line}  ·  {self._reboot_pending.when}")
        login = self._login_line()
        if login:
            parts.append(login)
        if self._ping_on():
            if self._missed_dt is not None:
                parts.append(f"자동 시작 놓침 {self._missed_dt:%H:%M} (컴퓨터 꺼짐 등)")
            times = cooldown_ping.parse_times(self.ping_cfg["times"])
            nxt = cooldown_ping.predict_next(datetime.now(), times, self._five_resets_local())
            parts.append(f"다음 시작 {nxt:%H:%M}")
        return "\n".join(parts)

    def _show_error(self, err: Exception):
        self.last_error = err
        self.last_error_stamp = datetime.now().strftime("%H:%M")
        self._clear_busy()
        # 무엇이든 마지막으로 받은 값은 남긴다. 그 값이 언제 것인지는 기준 시각이
        # 이미 보여 주므로, 지워 버리는 쪽이 오히려 정보를 없앤다.
        # (토큰은 8시간마다 만료돼서 자고 일어나면 매번 걸린다 — 그때마다 값이
        #  전부 사라지면 정작 궁금한 '얼마나 썼나' 를 볼 수가 없다)
        keep = self.last_usage is not None
        if isinstance(err, TokenStale):
            # 토큰만 낡았다 — 사용량을 안 쓰는 길로 조용히 되살려 본다.
            # (문구는 되살리기가 시작되면 '로그인 잇는 중' 으로 바뀐다)
            self._maybe_revive()
        elif not isinstance(err, LoginRequired):
            self._login_state = ""  # 로그인 문제가 아니면 옛 판정을 붙들지 않는다
        else:
            # 자격 파일이 아예 없다 = 처음 쓰는 PC 다. 되살리기 사다리를 탈 일이 아니라
            # 깔거나(클로드 코드 없음) 로그인해야(한 번도 안 함) 한다. 둘 다 CLI 를 안 부르고 안다.
            if not self._login_state:
                if cooldown_ping.find_claude() is None:
                    self._login_state = cooldown_login.NO_CLI
                elif not os.path.exists(cooldown_login.cred_path()):
                    self._login_state = cooldown_login.LOGGED_OUT
            # 켜자마자 할 일을 보여 준다 — 위젯에 '클로드 코드 없음' 만 떠 있으면 무엇을 할지 모른다
            if not self._setup_shown and self._login_state in (
                cooldown_login.NO_CLI, cooldown_login.LOGGED_OUT
            ):
                self._setup_shown = True
                self.root.after(800, self.open_login)
        text = self._error_text(err)
        self.skin.show_error(text, keep, self.last_error_stamp)
        self._sync_status()  # 상태 점을 빨강으로 (붉은 바탕에 맞춰 자리도 다시)
        self.tray.icon = draw_icon(None)
        detail = f"{type(err).__name__}: {err}" if not str(err) else text
        self.tray.title = f"클로드 쿨다운 — {detail}"[:127]

    # -------------------------------------------------- 로그인(토큰) 잇기
    # 위젯이 쓰는 accessToken 은 **발급 8시간 뒤 만료**되고, 새로 발급할 수 있는 건
    # 클로드 코드 CLI 뿐이다 — 그래서 클로드 코드를 하룻밤 안 쓰면 로그인은 멀쩡한데
    # 위젯만 멎는다. 위젯이 직접 재발급하지 않는 까닭은 cooldown_login 머리말 참고.
    def _five_open(self) -> bool:
        """지금 5시간 창이 열려 있나 (마지막으로 받은 값 기준).
        열려 있으면 핑을 보내도 경계가 안 밀리므로, 되살리기에 써도 잃는 게 없다.
        5시간 한도가 없는 계정도 새로 열 창이 없으니 같다."""
        if self.no_five:
            return True
        when = self._five_resets_local()
        return when is not None and when > datetime.now()

    def _maybe_revive(self) -> None:
        """조용한 자동 되살리기. 사용량을 쓰지 않는 길만 밟는다 —
        다만 5시간 창이 이미 열려 있으면 핑까지 밟는다(그 창에는 경계가 안 밀린다).

        실패가 REVIVE_TRIES 만큼 쌓이면 멈춘다 — 안 될 일에 5분마다 프로세스를
        띄우지 않는다. 그 뒤로는 사람이 '지금 잇기' 를 누를 때 다시 시도한다.
        """
        if self._revive_busy or self._revive_fails >= REVIVE_TRIES:
            return
        # 로그인 자체가 끝났으면(자격 파일로 확실) CLI 도 새 토큰을 못 낸다 — 헛걸음 안 한다
        if self._expiry is not None and self._expiry.gone:
            return
        now = time.monotonic()
        if self._revive_at and now - self._revive_at < REVIVE_GAP:
            return
        self._revive_at = now
        self._start_revive(paid=self._five_open())

    def _start_revive(self, paid: bool = False) -> None:
        """되살리기를 백그라운드에서 시작한다 (CLI 를 부르므로 Tk 를 막으면 안 된다).

        `paid` 가 참이면 공짜 계단이 다 실패했을 때 `claude -p` 핑까지 간다 —
        **5시간 창이 닫혀 있었다면 그 순간 열린다.** 그래서 자동으로는 창이 이미
        열려 있을 때만 참이고, 닫혀 있을 땐 사람이 그 버튼을 눌렀을 때만 참이다.
        """
        if self._revive_busy:
            return
        self._revive_busy = True
        cfg = dict(self.ping_cfg)
        self._refresh_error_text()  # '로그인 잇는 중' 으로 바꿔 단다
        self._render_login()

        def worker():
            try:
                ok = cooldown_login.revive_free()
                if not ok and paid:
                    # ★★ '핑이 나갔다' 와 '토큰이 새로 나왔다' 는 다른 말이다.
                    #   보내고 나서 자격 파일을 다시 본다 — 안 그러면 갱신이 안 됐는데도
                    #   성공으로 쳐서 예산이 되돌아가고, **10분마다 핑이 나가며 한도만
                    #   깎는다**(2026-08-14 오전 08:05~09:56 에 열두 번 그랬다).
                    ok = cooldown_ping.send_ping(cfg)[0] and token_stale() is False
                if ok:
                    self.login_out.put((True, cooldown_login.OK, ""))
                    return
                # 왜 안 됐는지는 CLI 가 안다 — 로그아웃인지, 아예 없는지.
                status = cooldown_login.auth_status()
                self.login_out.put(
                    (False, cooldown_login.state(status), cooldown_login.account(status))
                )
            except Exception as e:  # noqa: BLE001
                applog(f"스레드 오류 (로그인 잇기)\n{e}")
                self.login_out.put((False, cooldown_login.UNKNOWN, ""))

        threading.Thread(target=worker, daemon=True).start()

    def _on_revive_result(self, ok: bool, state: str, account: str) -> None:
        self._revive_busy = False
        self._login_state = "" if ok else state
        if account:
            self._login_account = account
        if ok:
            self._revive_fails = 0
            self.poller.refresh_now()  # 토큰이 새로 나왔으니 곧바로 다시 조회
        else:
            self._revive_fails += 1
        self._refresh_error_text()
        self._render_login()
        self._on_expiry()  # 로그아웃으로 판정됐으면 `로그인 필요`·트레이 메뉴도 곧바로

    def _refresh_error_text(self) -> None:
        """오류가 떠 있는 채로 로그인 상태만 바뀌었을 때 그 한 줄만 다시 단다."""
        try:
            if self.last_error is not None:
                self.skin.show_error(
                    self._error_text(self.last_error),
                    self.last_usage is not None,
                    self.last_error_stamp,
                )
        except Exception:  # noqa: BLE001
            pass

    def _render_login(self) -> None:
        """로그인 팝업이 떠 있으면 내용을 다시 그린다 (안 떠 있으면 아무것도 안 한다)."""
        render = self._login_render
        if render is None:
            return
        try:
            render()
        except tk.TclError:
            self._login_render = None

    # -------------------------------------------------- 자동 핑 (모닝 스타터)
    def _five_resets_local(self) -> datetime | None:
        """지금 5시간 창이 풀리는 시각(로컬, naive). 창이 없으면 None.
        응답의 resets_at 은 UTC(aware)라 로컬 naive 로 바꿔 스케줄 계산과 맞춘다."""
        u = self.last_usage
        if u is None or u.five.resets_at is None:
            return None
        try:
            return u.five.resets_at.astimezone().replace(tzinfo=None)
        except (ValueError, OSError):
            return None

    def _ping_tick(self):
        """앵커 시각이 됐고 창이 비어 있으면 핑을 쏜다. _pump 와 달리 20초마다.
        여기서 예외가 새도 다음 예약까지는 가야 하므로 통째로 감싼다."""
        try:
            cfg = self.ping_cfg
            if (
                self._ping_on()
                and self.last_usage is not None  # 창 상태를 모르면 함부로 쏘지 않는다
            ):
                now = datetime.now()
                times = cooldown_ping.parse_times(cfg["times"])
                resets_local = self._five_resets_local()
                # 이 앵커의 여유 구간에 앱이 떠 있으면 '처리 중'으로 기록 — 놓침에서 제외.
                # (핑을 쏘든, 창이 활성이라 건너뛰든, 떠 있었다는 사실만으로 놓침이 아니다)
                in_grace = cooldown_ping.anchor_in_grace(now, times)
                if in_grace is not None:
                    self._note_anchor_handled(in_grace)
                if not self._ping_busy and cooldown_ping.should_ping_now(
                    now, times, resets_local, self._last_ping_dt
                ):
                    self._start_ping(anchor_now=now)
                # 컴퓨터가 꺼져 있던 등으로 앵커를 놓쳤으면 위젯·트레이에 표시
                self._detect_missed(now, times, resets_local)
        except Exception:  # noqa: BLE001
            pass
        finally:
            if self.alive:
                self.root.after(PING_TICK * 1000, self._ping_tick)

    def _note_anchor_handled(self, anchor: datetime) -> None:
        """앱이 떠서 이 앵커를 처리했다고 기록한다 (놓침 판정에서 제외)."""
        if self._last_anchor_dt is not None and anchor <= self._last_anchor_dt:
            return
        self._last_anchor_dt = anchor
        self.ping_cfg["last_anchor"] = anchor.isoformat()
        cooldown_ping.save_cfg(self.ping_cfg)

    def _detect_missed(self, now: datetime, times, resets_local: datetime | None) -> None:
        """컴퓨터 꺼짐 등으로 놓친 앵커가 있으면 붙잡아 위젯에 표시하고 한 번 알린다."""
        anchor = cooldown_ping.missed_since(
            now, times, resets_local, self._last_ping_dt, self._last_anchor_dt
        )
        if anchor is None:
            return
        # 이 기능을 켜고 처음 도는 순간(핑·처리 기록이 아예 없음)엔 놓친 걸로 치지 않는다 —
        # 지금 이후부터 지켜보도록 기준점만 잡는다.
        if self._last_ping_dt is None and self._last_anchor_dt is None:
            self._note_anchor_handled(anchor)
            return
        if self._missed_dt is not None and anchor <= self._missed_dt:
            return  # 이미 붙잡아 알린 놓침
        self._missed_dt = anchor
        # 알린 앵커는 '처리함'으로 올려, 다음(더 최근) 놓침만 새로 잡히게 한다
        self._last_anchor_dt = anchor
        self.ping_cfg["last_missed"] = anchor.isoformat()
        self.ping_cfg["last_anchor"] = anchor.isoformat()
        cooldown_ping.save_cfg(self.ping_cfg)
        self._apply_notice()
        try:
            self.tray.notify(
                f"{anchor:%H:%M} 자동 시작을 놓쳤어요 (컴퓨터 꺼짐 등)", "클로드 쿨다운"
            )
        except Exception:  # noqa: BLE001
            pass

    def _start_ping(self, anchor_now: datetime | None = None, manual: bool = False):
        """핑 전송을 백그라운드 스레드에서 시작한다. Tk 스레드를 막지 않게."""
        if self._ping_busy or self.no_five:
            return
        self._ping_busy = True
        # 자동 핑은 같은 앵커에 두 번 쏘지 않도록 낙관적으로 지금을 마지막으로 세운다.
        # (실패하면 이 앵커는 건너뛴다 — 다음 앵커가 다시 정렬한다)
        if not manual and anchor_now is not None:
            self._last_ping_dt = anchor_now

        def worker():
            ok, detail = cooldown_ping.send_ping(self.ping_cfg)
            self.ping_out.put((ok, detail, manual, datetime.now()))

        threading.Thread(target=worker, daemon=True).start()

    def _on_ping_result(self, ok: bool, detail: str, manual: bool, when: datetime):
        self._ping_busy = False
        self.ping_cfg["last_result"] = (
            f"{when:%H:%M} " + ("성공 · " if ok else "실패 · ") + detail
        )
        if ok and not manual:
            self.ping_cfg["last_ping"] = when.isoformat()
            self._last_ping_dt = when
        if ok and self._missed_dt is not None:
            # 핑이 나갔으니 창이 그 앵커에 다시 정렬됐다 — 놓침 표시를 지운다
            self._missed_dt = None
            self.ping_cfg["last_missed"] = None
        cooldown_ping.save_cfg(self.ping_cfg)
        if ok:
            self._ping_fail = None
            self._redraw()  # 실패·놓침 표시가 있었으면 곧바로 지운다
            self.poller.refresh_now()  # 창이 열렸으니 위젯 숫자를 곧바로 갱신
        else:
            reason = cooldown_ping.friendly_error(detail)
            self._ping_fail = (when, reason)
            self._redraw()  # 위젯 오른쪽 칸에도 띄운다 (트레이 알림은 놓치기 쉽다)
            try:
                self.tray.notify(f"자동 시작 실패 · {reason}", "클로드 쿨다운")
            except Exception:  # noqa: BLE001
                pass

    def _ping_from_now(self) -> None:
        """이미 지나간 시작 시각은 처리한 것으로 친다 (저장은 부르는 쪽이 한다)."""
        base = cooldown_ping.last_due_anchor(
            datetime.now(), cooldown_ping.parse_times(self.ping_cfg["times"]))
        if base is not None:
            self._last_anchor_dt = base
            self.ping_cfg["last_anchor"] = base.isoformat()

    def toggle_ping(self):
        self.ping_cfg["enabled"] = not self.ping_cfg.get("enabled")
        if self.ping_cfg["enabled"]:
            # 켠 순간 이전에 지나간 앵커를 놓친 걸로 잘못 잡지 않게 기준점을 지금에 맞춘다
            self._ping_from_now()
        else:
            # 껐으면 실패·놓침 표시도 지운다 (더는 지킬 게 없다)
            self._missed_dt = None
            self._ping_fail = None
            self.ping_cfg["last_missed"] = None
        cooldown_ping.save_cfg(self.ping_cfg)
        self.var_ping.set(bool(self.ping_cfg["enabled"]))
        self._redraw()

    def save_ping_times(self, items) -> str:
        """시작 시각을 저장한다(메인 화면 모닝 스타터 탭). 못 하면 까닭 한 줄, 했으면 ''.
        시각들은 5시간 1분 이상 벌어져 있어야 한다(`cooldown_ping.gap_error`)."""
        items = sorted(set(items))
        if not cooldown_ping.parse_times(items):
            return "시각을 하나 이상 남겨 주세요."
        msg = cooldown_ping.gap_error(items)
        if msg:
            return msg
        self.ping_cfg["times"] = items
        cooldown_ping.save_cfg(self.ping_cfg)
        return ""

    def send_ping_now(self):
        """지금 한 번 쏜다 (테스트/즉시 창 열기). 앵커 정렬과 무관."""
        self._start_ping(manual=True)

    # -------------------------------------------------- 클로드 코드 원격
    def _tray_say(self, text: str) -> None:
        try:
            self.tray.notify(text, "클로드 쿨다운")
        except Exception:  # noqa: BLE001 — 트레이가 아직 없거나 알림이 막혀 있을 수 있다
            pass

    def toggle_remote(self):
        """폰·웹에서 이 PC 에 세션을 열 수 있게 `claude rc` 를 창 없이 띄워 둔다."""
        want = not self.remote_cfg.get("enabled")
        self.remote_cfg["enabled"] = want
        cooldown_remote.save_cfg(self.remote_cfg)
        self.var_remote.set(want)
        self._remote_fails = 0
        if want:
            ok, msg = self.remote.start(self.remote_cfg["folder"])
            self.remote_error = "" if ok else cooldown_remote.friendly_error(msg)
            if not ok:
                self._tray_say(f"원격 연결 실패 · {self.remote_error}")
        else:
            self.remote.stop()
            self.remote_error = ""
        self._say_state("on" if (want and not self.remote_error) else "off")
        self._apply_notice()

    def _away_tick(self):
        """PC 입력이 AWAY_AFTER(5분) 넘게 없으면 캐릭터가 자리비움, 돌아오면 반긴다."""
        try:
            changed = self._away.poll()
            if changed is not None:
                self.skin.set_away(changed)
        except Exception:  # noqa: BLE001
            pass
        finally:
            if self.alive:
                try:
                    self.root.after(AWAY_TICK, self._away_tick)
                except tk.TclError:  # 종료 중
                    pass

    def _remote_tick(self):
        """켜 두기로 했으면 살아 있는지 REMOTE_TICK 마다 보고, 죽었으면 다시 살린다.
        다만 **붙지 못하는 상태**(로그인·폴더 신뢰)라면 되살려 봐야 소용없으므로
        REMOTE_GIVEUP 번 연달아 실패하면 스스로 끄고 알린다 — 안 될 일에 30초마다
        프로세스를 띄우지 않는다(자동 되살리기와 같은 결)."""
        try:
            self._remote_once()
        except Exception:  # noqa: BLE001
            pass
        finally:
            if self.alive:
                try:
                    self.root.after(REMOTE_TICK * 1000, self._remote_tick)
                except tk.TclError:  # 종료 중
                    pass

    def _remote_once(self):
        self._remote_ask()  # 폰이 켜 달라고 적어 뒀는지 먼저 본다 (꺼져 있어도 물어봐야 켤 수 있다)
        if not self.remote_cfg.get("enabled"):
            self._say_state("off")
            return
        if self.remote.running():
            if self.remote_error:  # 되살아났다
                self.remote_error = ""
                self._remote_fails = 0
                self._apply_notice()
            self._say_state("on")
            self._rc_refresh_check()
            return

        why = self.remote.died()  # 아직 한 번도 안 띄웠으면 None
        if why == cooldown_remote.ERR_DROPPED:
            # ★★ 잘 돌다 끊긴 것은 **못 붙은 게 아니다** — 밖에서 죽인 것이니 그냥 다시
            #   띄운다(아래로 내려간다). 이걸 실패로 세면 세 번 만에 스스로 꺼져 폰에서
            #   세션을 못 연다 — 2026-08-14 새벽에 업데이트 자동 적용이 `claude.exe` 를
            #   싹 죽이는 바람에 그렇게 꺼졌다(그쪽도 고쳤다: cooldown_update.PKG_MARK).
            applog("원격 대기 끊김 — 다시 띄움")
            self.remote_error = ""
        elif why:
            self._remote_fails += 1
            self.remote_error = cooldown_remote.friendly_error(why)
            if self._remote_fails >= REMOTE_GIVEUP:
                self.remote_cfg["enabled"] = False
                cooldown_remote.save_cfg(self.remote_cfg)
                self.var_remote.set(False)
                self._tray_say(f"원격 연결 꺼짐 · {self.remote_error}")
                self._say_state("fail")  # 폰에도 '안 됐다' 가 보이게
                self._apply_notice()
                return
        elif self.remote.adopt():
            # 앱만 다시 뜬 경우 — 지난번에 띄워 둔 놈이 아직 돌고 있으면 이어받는다.
            # (모르고 또 띄우면 같은 폴더에 원격이 둘 붙어 폰에 두 번 뜬다)
            self.remote_error = ""
            self._apply_notice()
            return

        ok, msg = self.remote.start(self.remote_cfg["folder"])
        if ok:
            self.remote_error = ""  # 실제로 붙었는지는 다음 tick 이 본다
        else:
            self._remote_fails += 1
            self.remote_error = cooldown_remote.friendly_error(msg)
        self._apply_notice()

    def _rc_refresh_check(self) -> None:
        """이어받은 원격 대기를 갈아 끼울 때가 됐으면, 조용한지 재 보게 한다.

        ★★ **이어받기만 하면 원격 대기는 며칠이고 산다.** 옛 버전 위젯이 띄운 것이면 그
          환경(`TCL_LIBRARY` 등)이 폰에서 여는 세션마다 내려간다(2026-09-23 어드민 빌드가
          멈춘 뿌리). 그래서 까닭이 있으면(`Remote.stale`) 새로 띄운다.
        ★ 가지째 끄므로 **그 아래 세션도 같이 죽는다** — 업데이트 자동 적용과 같은 잣대로
          조용할 때만 한다: 세션 기록 45분 조용 · 사람 입력 20분 없음 · 세션이 띄운 것 중
          지금 CPU 를 쓰는 것 없음(`busy_under`). 몇 초 걸리므로 재는 것은 작업 스레드에서.
        """
        if self._rc_refresh_busy:
            return
        now = time.monotonic()
        if now - self._rc_refresh_at < RC_REFRESH_EVERY:
            return
        self._rc_refresh_at = now
        why = self.remote.stale()
        if not why:
            return
        pid = self.remote.pid
        self._rc_refresh_busy = True

        def worker():
            ok, block = False, ""
            try:
                ok, block = cooldown_update.safe_now()
                if ok:
                    busy = cooldown_remote.busy_under(pid)
                    if busy is None:
                        ok, block = False, "세션 작업을 못 잼"
                    elif busy:
                        ok, block = False, f"세션 작업 도는 중: {busy[0][0]}"
            except Exception as e:  # noqa: BLE001
                ok, block = False, str(e)[:80]
            finally:
                # ★ 무슨 일이 있어도 돌려준다 — 빠지면 `_rc_refresh_busy` 가 굳는다
                self.rc_refresh_out.put((ok, why, block, pid))

        threading.Thread(target=worker, daemon=True).start()

    def _on_rc_refresh(self, ok: bool, why: str, block: str, pid: int) -> None:
        self._rc_refresh_busy = False
        if not ok:
            # 까닭 하나에 한 번만 적는다 — '12분 전까지 작업 중' 처럼 숫자가 바뀌어도 같은 일이다
            if self._rc_refresh_said != why:
                applog(f"원격 대기 새로 띄우기 미룸 — {why} — {block}")
                self._rc_refresh_said = why
            return
        # 재는 사이에 사람이 끄거나 다른 것으로 바뀌었으면 손대지 않는다
        if (
            not self.remote_cfg.get("enabled")
            or self.remote.pid != pid
            or not self.remote.running()
        ):
            return
        self.remote.stop()
        started, msg = self.remote.start(self.remote_cfg["folder"])
        self._rc_refresh_said = ""
        applog(f"원격 대기 새로 띄움 — {why}" + ("" if started else f" — 실패 {msg}"))
        if not started:
            self._remote_fails += 1
            self.remote_error = cooldown_remote.friendly_error(msg)
        self._apply_notice()

        def sweep():
            time.sleep(20)  # 옛 원격 대기가 파일을 놓을 때까지
            try:
                n = cooldown_cli.sweep()
                if n:
                    applog(f"클로드 코드 옛 버전 폴더 지움 — {n}개")
            except Exception:  # noqa: BLE001
                pass

        threading.Thread(target=sweep, daemon=True).start()

    def _remote_ask(self) -> None:
        """폰이 릴레이에 적어 둔 '원하는 상태' 를 REMOTE_POLL 마다 물어본다.
        네트워크는 별도 스레드 — Tk 를 붙잡으면 위젯이 언다(핑·푸시와 같은 결).

        ★★ **평소에는 아예 안 물어본다** — 사용량을 올릴 때(5분) 그 응답에 want 가 얹혀
        오기 때문이다(`_start_push`). 이 폴링이 무료 한도의 60%를 먹던 항목이었다.
        남겨 둔 건 **'폰으로 보내기'를 꺼 둔 채 짝만 지어 둔 경우** 하나뿐이다 —
        그때는 올리는 요청 자체가 없어서 얹어 받을 자리가 없다.
        """
        if self._remote_busy or not cooldown_remote.relay_ready(self.push_cfg):
            return  # 폰과 짝지어져 있지 않으면 아예 안 물어본다 (무료 한도를 안 쓴다)
        if cooldown_push.ready(self.push_cfg):
            return  # 올릴 때 같이 받는다 — 따로 물어볼 까닭이 없다
        now = time.monotonic()
        if now - self._remote_poll_at < REMOTE_POLL:
            return
        self._remote_poll_at = now
        self._remote_busy = True

        def worker():
            try:
                self.remote_out.put(cooldown_remote.fetch_want(self.push_cfg))
            except Exception:  # noqa: BLE001
                self.remote_out.put(None)
            finally:
                self._remote_busy = False

        threading.Thread(target=worker, daemon=True).start()

    def _on_want(self, got) -> None:
        """폰이 원한 상태를 따라간다. `_pump_once` 가 큐에서 꺼내 부른다
        (★ 작업 스레드에서 Tk 를 건드리면 조용히 씹힌다 — 이 저장소의 규칙)."""
        if not got:
            return
        want, at = got
        # 같은 것을 두 번 따르지 않는다 — 안 그러면 사흘 전 폰에서 켠 것이
        # PC 에서 끌 때마다 되살아난다.
        if at == (self.remote_cfg.get("last_want_at") or ""):
            return
        self.remote_cfg["last_want_at"] = at
        on = want == "on"
        if on != bool(self.remote_cfg.get("enabled")):
            self.remote_cfg["enabled"] = on
            self.var_remote.set(on)
            self._remote_fails = 0
            if on:
                ok, msg = self.remote.start(self.remote_cfg["folder"])
                self.remote_error = "" if ok else cooldown_remote.friendly_error(msg)
            else:
                self.remote.stop()
                self.remote_error = ""
            self._tray_say("폰에서 원격 연결 " + ("켬" if on else "끔"))
            self._apply_notice()
        cooldown_remote.save_cfg(self.remote_cfg)
        # 결과를 **여기서 바로** 알린다 — 다음 tick(30초)까지 미루면 누른 사람 화면에는
        # 그동안 '전하는 중' 이 남아, 됐는지 안 됐는지 모른 채 기다리게 된다.
        self._say_state(
            "on" if self.remote.running() else ("fail" if self.remote_error else "off")
        )

    def _say_state(self, state: str) -> None:
        """지금 상태를 릴레이에 적어 둔다 — 폰이 켜졌는지 보고 알 수 있게.
        **바뀌었을 때만** 적는다(주기마다 적으면 무료 한도를 그냥 태운다)."""
        if state == self._remote_said or not cooldown_remote.relay_ready(self.push_cfg):
            return
        self._remote_said = state
        threading.Thread(
            target=cooldown_remote.publish_state,
            args=(self.push_cfg, state),
            daemon=True,
        ).start()

    def open_remote_folder(self):
        """`claude rc` 는 **폴더 하나**에 붙는다 — 거기서 열린 세션만 폰에서 쓸 수 있다.
        붙은 뒤에는 폴더를 못 바꾸므로, 바꾸면 껐다 다시 띄운다."""
        now = self.remote_cfg.get("folder") or cooldown_remote.default_folder()
        picked = filedialog.askdirectory(title="원격으로 열 폴더", initialdir=now)
        if not picked:
            return
        picked = os.path.normpath(picked)
        if picked == os.path.normpath(now):
            return
        self.remote_cfg["folder"] = picked
        cooldown_remote.save_cfg(self.remote_cfg)
        if self.remote_cfg.get("enabled"):
            self.remote.stop()
            self._remote_fails = 0
            ok, msg = self.remote.start(picked)
            self.remote_error = "" if ok else cooldown_remote.friendly_error(msg)
            self._apply_notice()

    # -------------------------------------------------- 폰으로 보내기
    def toggle_push(self):
        self.push_cfg["enabled"] = not self.push_cfg.get("enabled")
        cooldown_push.save_cfg(self.push_cfg)
        self.var_push.set(bool(self.push_cfg["enabled"]))
        if self.push_cfg["enabled"] and self.last_usage is not None:
            self._start_push(self.last_usage)  # 켜자마자 한 번 올려 폰이 바로 받게

    def _start_push(self, usage: Usage) -> None:
        """퍼센트만 릴레이 서버로. 네트워크는 별도 스레드 — Tk 를 붙잡으면 위젯이 언다.
        폰은 5시간 값이 둘 다 비면 한도 없음으로 읽으므로, 아직 모를 때는 올리지 않는다."""
        if usage.unsure or self._push_busy or not cooldown_push.ready(self.push_cfg):
            return
        self._push_busy = True

        def worker():
            try:
                data = cooldown_push.push(usage, self.push_cfg)
                # 올린 응답에 폰이 원한 상태가 얹혀 온다 — 그것 하나 때문에 2분마다
                # 따로 물어보던 요청이 사라졌다(무료 한도 절약. `_remote_ask` 참고).
                self.remote_out.put(cooldown_remote.want_of(data))
                self.push_out.put("")
            except Exception as e:  # noqa: BLE001
                self.push_out.put(str(e) or "전송 실패")
            finally:
                self._push_busy = False

        threading.Thread(target=worker, daemon=True).start()

    def open_phone_link(self):
        """폰 연결 — 서버 주소를 넣고, 폰 앱이 찍을 QR 을 본다."""
        try:
            top, body = self._open_panel("폰 연결", click_away=False)
            wrap = tk.Frame(body, bg=P.bg)
            wrap.pack(fill="both", expand=True, padx=PANEL_PAD, pady=(4, PANEL_PAD))
            width = 300

            row = tk.Frame(wrap, bg=P.bg)
            row.pack(fill="x")
            tk.Label(
                row, text="서버 주소", bg=P.bg, fg=P.label, font=(KR, 9)
            ).pack(side="left", padx=(0, 8))
            entry = tk.Entry(
                row,
                bg=P.track,
                fg=P.title,
                insertbackground=P.title,
                relief="flat",
                highlightthickness=0,
                font=(NUM, 9),
            )
            entry.pack(side="left", fill="x", expand=True, ipady=4)
            entry.insert(0, self.push_cfg.get("url") or "")

            hold = tk.Frame(wrap, bg=P.bg)  # QR 또는 안내가 들어가는 자리
            hold.pack(fill="x", pady=(12, 0))

            state = tk.Label(wrap, text="", bg=P.bg, fg=P.faint, font=(KR, 8), anchor="w")
            state.pack(fill="x", pady=(10, 0))

            def render():
                for child in hold.winfo_children():
                    child.destroy()
                uri = cooldown_push.pair_uri(self.push_cfg)
                img = cooldown_push.qr_image(uri)
                if img is not None:
                    photo = ImageTk.PhotoImage(img)
                    lbl = tk.Label(hold, image=photo, bg=P.bg, bd=0)
                    lbl.image = photo  # 참조를 잡아 두지 않으면 지워져 빈칸이 된다
                    lbl.pack()
                    tk.Label(
                        hold, text="폰 앱에서 QR 스캔", bg=P.bg, fg=P.sub, font=(KR, 9)
                    ).pack(pady=(8, 0))
                elif uri:
                    # qrcode 가 없어 그림을 못 만든다 — 폰에 손으로 넣을 값을 보여 준다
                    tk.Label(
                        hold,
                        text=cooldown_push.read_url(self.push_cfg),
                        bg=P.bg,
                        fg=P.sub,
                        font=(NUM, 8),
                        wraplength=width - PANEL_PAD * 2,
                        justify="left",
                    ).pack(anchor="w")
                else:
                    tk.Label(
                        hold,
                        text="주소를 넣으면 QR 이 나와요.",
                        bg=P.bg,
                        fg=P.faint,
                        font=(KR, 9),
                    ).pack(anchor="w")

                when = cooldown_push.last_ok_at(self.push_cfg)
                if self.push_error:
                    state.config(text=f"마지막 전송 실패 · {self.push_error}", fg=P.red)
                elif when:
                    state.config(text=f"마지막 전송  {self._friendly_time(when)}", fg=P.faint)
                else:
                    state.config(text="아직 보낸 적이 없어요.", fg=P.faint)
                self._refit_panel(top, width)

            def save():
                url = cooldown_push.normalize_url(entry.get())
                entry.delete(0, "end")
                entry.insert(0, url)
                self.push_cfg["url"] = url
                # 주소를 넣었다는 건 보내겠다는 뜻이다 — 체크박스를 따로 켜게 하지 않는다
                self.push_cfg["enabled"] = bool(url)
                cooldown_push.save_cfg(self.push_cfg)
                self.var_push.set(bool(self.push_cfg["enabled"]))
                render()
                if self.last_usage is not None:
                    self._start_push(self.last_usage)

            def regen():
                self.push_cfg["key"] = cooldown_push.new_key()
                self.push_cfg["last_ok"] = ""
                cooldown_push.save_cfg(self.push_cfg)
                self.push_error = ""
                render()
                if self.last_usage is not None:
                    self._start_push(self.last_usage)

            entry.bind("<Return>", lambda _e: save())

            buttons = tk.Frame(wrap, bg=P.bg)
            buttons.pack(fill="x", pady=(14, 0))
            self._themed_button(buttons, "저장", save, primary=True).pack(side="right")
            self._themed_button(buttons, "키 바꾸기", regen).pack(side="right", padx=(0, 8))

            render()
            self._finalize_panel(top, width)
            entry.focus_set()
        except Exception:  # noqa: BLE001
            pass

    # -------------------------------------------------- 로그인 상태
    def open_login(self):
        """로그인 상태 — 위젯이 사용량을 읽을 수 있는지, 막혔으면 여기서 잇는다.

        말로 설명하지 않는다. **두 줄이 곧 설명**이다:
        `클로드 코드`(로그인돼 있나) · `사용량 읽기`(위젯이 읽을 수 있나, 언제까지).
        고칠 게 있을 때만 버튼이 뜨고, **버튼 이름이 그 값을 치른다는 뜻까지 담는다**
        (`5시간 창 열고 잇기`) — 그래야 툴팁으로 부연할 일이 없다.
        """
        W = 300
        try:
            top, body = self._open_panel("클로드 로그인")
            wrap = tk.Frame(body, bg=P.bg)
            wrap.pack(fill="both", expand=True, padx=PANEL_PAD, pady=(2, PANEL_PAD))

            def render():
                for w in wrap.winfo_children():
                    w.destroy()

                stale = token_stale()
                busy = self._revive_busy
                st = self._login_state
                if not st and self._login_gone():
                    st = cooldown_login.LOGGED_OUT  # 자격 파일만 봐도 끝난 게 확실하다
                expiry = token_expiry()
                login = self._expiry

                # ---- 클로드 코드: 로그인돼 있나
                # 아직 안 알아본 상태(빈 문자열)에서 '로그인됨' 이라고 적지 않는다 —
                # 확인하기 전에는 확인 중이라고만 쓴다.
                if st == cooldown_login.NO_CLI:
                    account, color = "설치 안 됨", P.red
                elif st == cooldown_login.LOGGED_OUT:
                    account, color = "로그아웃됨", P.red
                elif st == cooldown_login.UNKNOWN and not busy:
                    account, color = "확인 실패", P.amber
                elif stale and not st:
                    account, color = "확인 중…", P.faint
                else:
                    account = self._login_account or "로그인됨"
                    color = P.green
                self._pair(wrap, "클로드 코드", account, color)

                # ---- 사용량 읽기: 위젯이 지금 읽을 수 있나, 언제까지
                if stale is False:
                    when = f"{expiry.astimezone():%H:%M} 까지" if expiry else "됨"
                    self._pair(wrap, "사용량 읽기", when, P.green)
                else:
                    since = f"{expiry.astimezone():%H:%M} 부터 막힘" if expiry else "막힘"
                    self._pair(wrap, "사용량 읽기", since, P.red)

                # ---- 로그인 유지: 다시 로그인해야 하는 때 (약 한 달마다 온다)
                if login is not None and (login.at is not None or login.gone):
                    if login.gone:
                        until = f"{login.when} 끝남" if login.at else "끝남"
                        self._pair(wrap, "로그인 유지", until, P.red)
                    elif login.soon:
                        until = (
                            f"오늘 {login.at.astimezone():%H:%M} 까지"
                            if login.days == 0
                            else f"D-{login.days} · {login.when} 까지"
                        )
                        self._pair(wrap, "로그인 유지", until, P.amber)
                    else:
                        self._pair(wrap, "로그인 유지", f"{login.when} 까지", P.green)

                if stale is False and not busy and st != cooldown_login.LOGGED_OUT:
                    tk.Label(
                        wrap, text="이어져 있어요.", bg=P.bg, fg=P.faint,
                        font=(KR, 9), anchor="w",
                    ).pack(fill="x", pady=(10, 2))
                    if login is not None and login.soon:
                        # 끝나는 날 전에 다시 로그인하면 거기서부터 한 달이 새로 선다
                        self._themed_button(
                            wrap, "다시 로그인", self.relogin, primary=True, width=0
                        ).pack(anchor="e")
                    self._refit_panel(top, W)
                    return

                tk.Frame(wrap, bg=P.line, height=1).pack(fill="x", pady=(12, 0))

                if busy:
                    tk.Label(
                        wrap, text="다시 연결 중…", bg=P.bg, fg=P.sub, font=(KR, 9), anchor="w"
                    ).pack(fill="x", pady=(10, 2))
                    self._refit_panel(top, W)
                    return

                if st == cooldown_login.LOGGED_OUT or st == cooldown_login.NO_CLI:
                    # 여기서부터는 사람이 해야 한다 — 위젯이 자격 증명을 대신 넣지 않는다.
                    tk.Label(
                        wrap,
                        text=(
                            # 창을 열어 두고 기다리는 중 — 무엇을 하면 끝나는지만 말한다
                            "설치 창이 끝나고 브라우저에서 승인하면 저절로 이어져요."
                            if st == cooldown_login.NO_CLI and self._connecting()
                            else "브라우저에서 승인하고 코드를 붙여 넣으면 저절로 이어져요."
                            if self._connecting()
                            else "클로드 코드 설치와 로그인이 필요해요."
                            if st == cooldown_login.NO_CLI
                            else "클로드 코드 로그인이 필요해요."
                        ),
                        bg=P.bg, fg=P.sub, font=(KR, 9), anchor="w",
                        wraplength=W - PANEL_PAD * 2, justify="left",
                    ).pack(fill="x", pady=(10, 8))
                    if st == cooldown_login.NO_CLI:
                        self._themed_button(
                            wrap, "설치 창 다시 열기" if self._connecting() else "설치하고 로그인",
                            self.install_cli, primary=not self._connecting(), width=0,
                        ).pack(anchor="e")
                    elif st == cooldown_login.LOGGED_OUT:
                        self._themed_button(
                            wrap, "로그인 창 다시 열기" if self._connecting() else "로그인 창 열기",
                            self.relogin, primary=not self._connecting(), width=0,
                        ).pack(anchor="e")
                    self._refit_panel(top, W)
                    return

                # 낡았다 — 사용량을 안 쓰는 되살리기가 먼저다.
                # ★ 버튼은 **늘 하나**다. '지금 잇기' 와 '5시간 창 열고 잇기' 를 나란히
                #   놓아 봤더니, 앞엣것은 어차피 또 실패할 길인데 둘 중 뭘 눌러야 하는지가
                #   화면에서 안 보였다. 다음에 밟을 계단 하나만 내놓고, **값을 치르는
                #   계단이면 버튼 이름이 그걸 말한다.**
                tried = self._revive_fails > 0
                costs_window = tried and not self._five_open()
                tk.Label(
                    wrap,
                    text=(
                        "클로드 코드를 한 번 쓰면 저절로 이어져요."
                        if tried
                        else "클로드 코드가 열쇠를 새로 내주면 이어져요."
                    ),
                    bg=P.bg, fg=P.sub, font=(KR, 9), anchor="w",
                    wraplength=W - PANEL_PAD * 2, justify="left",
                ).pack(fill="x", pady=(10, 8))
                self._themed_button(
                    wrap,
                    "5시간 창 열고 다시 연결" if costs_window else "다시 연결",
                    lambda paid=costs_window or self._five_open(): self._start_revive(paid=paid),
                    primary=True,
                    width=0 if costs_window else 7,
                ).pack(anchor="e")
                self._refit_panel(top, W)

            # 막혀 있는데 아직 까닭을 안 알아봤으면(앱을 막 켰다 등) 여기서 알아본다.
            # `_login_render` 를 아직 안 걸어 둔 자리라 다시 그리기가 겹치지 않는다.
            # 로그인 자체가 끝났으면 잇기로는 안 된다 — 헛걸음 안 하고 곧바로 `로그인 창 열기`.
            if (
                token_stale()
                and not self._login_state
                and not self._revive_busy
                and not self._login_gone()
            ):
                self._start_revive(paid=self._five_open())

            render()
            self._login_render = render
            top.bind(
                "<Destroy>",
                lambda e, t=top: setattr(self, "_login_render", None) if e.widget is t else None,
                add="+",
            )
            self._finalize_panel(top, W)
            # 팝업을 여는 사이에 토큰이 되살아나 있었으면(클로드 코드를 그새 썼다)
            # 굳이 기다리게 하지 않고 곧바로 다시 조회한다.
            if token_stale() is False and self.last_error is not None:
                self.poller.refresh_now()
        except Exception:  # noqa: BLE001
            pass

    # -------------------------------------------------- 공룡 점프 (클로디를 아주 오래 꾹)
    def open_dino(self) -> None:
        """클로디가 공룡으로 변신했다 — **위젯 자체가** 크롬 공룡 게임 판이 된다(`cooldown_dino`).

        창을 새로 띄우지 않는다(2026-09-26 쓰는 사람 지시). 본체(스킨)를 잠깐 치우고 그 자리에
        판을 얹는다. 판은 `max(위젯 너비, MIN_W)` × `H` 라 모자라면 위젯이 그만큼 늘어난다 —
        붙여 둔 바는 **아래끝을 지킨 채 위로**, 떠 있는 위젯은 왼쪽 위를 지킨 채 자란다.
        닫으면(✕ · Esc · 20초 그대로) 원래 모양·자리로 돌아가고 클로디가 펑 하고 돌아온다."""
        if self._dino_board is not None:
            return
        if self._morph_press():   # 누른 채 변신했다: 뗀 것을 판이 받아 갈 수 있으니 누르기를 여기서 끝낸다
            self._cancel_hold()
            self._dragging = self._on_char = False
        self._close_panels()
        r = self.root
        x, y, h0 = r.winfo_x(), r.winfo_y(), r.winfo_height()
        w, h = max(self.skin.width, cooldown_dino.MIN_W), cooldown_dino.H
        # 작업표시줄 위에 옮겨 둔 바도 붙은 바처럼 위로 자란다
        docked = (bool(self.state["dock"]) and self.skin.dockable) or self._on_taskbar()
        x, y = clamp_to_screen(x, y + h0 - h if docked else y, w, h)
        self.body.pack_forget()
        if getattr(self, "_status", None) is not None:
            self._status.place_forget()   # 상태 점·새로고침 링이 판 위에 얹히지 않게
        self._dino_frame = tk.Frame(r, bg=P.bg)
        self._dino_frame.pack(fill="both", expand=True)
        self._dino_board = DinoBoard(self._dino_frame, width=w,
                                     best=int(self.state.get("dino_best", 0) or 0),
                                     on_best=self._dino_best, on_exit=self.close_dino)
        self._dino_board.c.pack()
        r.geometry(f"{w}x{h}+{x}+{y}")
        r.attributes("-alpha", 1.0)   # 위젯은 살짝 비치게 두지만(ALPHA) 판은 또렷하게 — 닫으면 show_window 가 되돌린다
        self._dino_board.focus()   # 스페이스가 곧바로 먹게

    def close_dino(self, restore: bool = True) -> None:
        """판을 접고 위젯으로 돌아간다. `restore=False` 는 본체를 곧 새로 지을 때
        (디자인·밝기 바꾸기) — 크기·자리는 그쪽이 `show_window` 로 잡는다."""
        if self._dino_board is None:
            return
        self._dino_board = None
        try:
            self._dino_frame.destroy()
        except tk.TclError:
            pass
        self._dino_frame = None
        claudi = getattr(self.skin, "claudi", None)
        if not restore:
            return
        self.body.pack(fill="both", expand=True)
        self.show_window()
        self._sync_status()
        if claudi is not None:
            claudi.unmorph()
        self._sync_layout()  # 노는 사이 5시간 한도가 없어졌거나 다시 생겼으면 이제 바꾼다

    def _dino_best(self, score: int) -> None:
        """최고 기록 — 위젯 설정 파일에 같이 둔다(판을 닫았다 열어도, 다시 켜도 남게)."""
        self.state["dino_best"] = int(score)
        save_state(self.state)

    # -------------------------------------------------- 이번 주 사용 속도
    def _pace_body(self, wrap: tk.Misc, inner: int) -> None:
        """주간 한도를 '지금쯤 얼마나 썼어야 하나' 와 대조해 보여 준다(메인 화면 `사용 속도`).

        주간 창은 달력 주가 아니라 초기화 시각에서 7일 뺀 순간부터다. 창이 흐른
        만큼이 곧 알맞은 사용률이고, 게이지의 눈금이 그 자리다.
        """
        p = marks(self.last_usage).week if self.last_usage is not None else None
        if p is None:
            tk.Label(
                wrap, text="주간 한도 값을 아직 못 받았어요.",
                bg=P.bg, fg=P.faint, font=(KR, 9),
            ).pack(anchor="w", pady=16)
            return

        tk.Label(
            wrap, text=p.verdict, bg=P.bg, fg=pace_color(p.level),
            font=(KR, 16, "bold"),
        ).pack(anchor="w")

        # 판정을 한 줄로 풀어 준다 — 적정선(고르게 쓸 때)보다 얼마나 앞섰나/뒤졌나.
        tk.Label(
            wrap, text=self._gap_sentence(p), bg=P.bg, fg=P.sub, font=(KR, 10),
        ).pack(anchor="w", pady=(3, 0))

        # 채운 색 = 지금까지 쓴 양, 눈금 = 적정선. 색이 눈금을 앞질렀으면 빨리 쓰는 중.
        bar = tk.Canvas(
            wrap, width=inner, height=10, bg=P.bg, highlightthickness=0, bd=0
        )
        bar.pack(fill="x", pady=(12, 12))
        bar.create_rectangle(0, 0, inner, 10, fill=P.gauge, width=0)
        bar.create_rectangle(0, 0, fill_w(p.used, inner), 10, fill=tone(p.used), width=0)
        x = mark_x(p.due, inner)
        bar.create_rectangle(x, 0, x + MARK_W, 10, fill=P.title, width=0)

        self._pair(wrap, "지금까지 사용", f"{p.used:.0f}%", tone(p.used))
        # 괄호로 `(고르게 쓸 때)` 를 달지 않는다 — 바로 위 `_gap_sentence` 가
        # `고르게 쓸 때보다 N%p 덜 썼어요` 로 이미 말했다. 이름은 어디서나 `적정선`.
        self._pair(wrap, "적정선", f"{p.due:.0f}%", P.sub)

        tk.Frame(wrap, bg=P.line, height=1).pack(fill="x", pady=(10, 8))

        # 이대로 계속 쓰면 초기화 시점에 몇 %가 되는가 (지금 속도를 창 끝까지 늘린 값).
        if p.projected is not None:
            self._pair(
                wrap, "이대로 계속 쓰면",
                f"초기화 때 {min(999, p.projected):.0f}%",
                pace_color(p.level),
            )
        # 초기화까지 남은 예산을 남은 날로 나눈 값 — 하루에 이만큼씩 쓰면 딱 맞는다.
        per = p.per_day
        if per is not None:
            self._pair(wrap, "하루 이만큼까지 OK", f"{per:.0f}%", P.sub)
        else:
            self._pair(wrap, "남은 양", f"{max(0.0, 100 - p.used):.0f}%", P.sub)
        if p.runout is not None:
            self._pair(wrap, "이대로면 다 쓰는 때", self._when_text(p.runout), P.red)
        reset = self.last_usage.week.resets_at
        if reset is not None:
            self._pair(wrap, "초기화", self._when_text(reset), P.sub)

    # -------------------------------------------------- 사용량 통계
    def _stats_body(self, wrap: tk.Misc, inner: int, refit) -> None:
        """쌓아 둔 기록에서 '언제 얼마나 썼나' 를 셈해 보여 준다(메인 화면 `사용 기록`).

        사용량 단위는 **주간 한도 %p**: 5시간 퍼센트는 5시간마다 0으로 돌아가
        더할 수가 없고, 주간 퍼센트가 오른 만큼이 곧 그 사이에 쓴 양이다.
        셈은 전부 `cooldown_stats` 가 하고, 여기서는 그리기만 한다.

        위쪽 안쪽 탭(일별·주별·달별·요일·시간대·5시간·전체)로 갈아 가며 본다. 고른 기간은
        `self._stats_period` 에 남아 탭을 오가도 그대로다(메인 화면을 새로 열면 일별). 갈아 낀 뒤 `refit()`.
        """
        rep = cooldown_stats.analyze(cooldown_stats.read_samples())
        if rep.samples < 2:
            tk.Label(
                wrap, text="쌓인 기록 없음", bg=P.bg, fg=P.title, font=(KR, 12, "bold")
            ).pack(anchor="w", pady=(6, 2))
            tk.Label(
                wrap, text="위젯이 떠 있는 동안 5분마다 쌓임",
                bg=P.bg, fg=P.faint, font=(KR, 9),
            ).pack(anchor="w", pady=(0, 10))
            return

        def draw(content, period):
            # ★ 여기 한 줄이 화면 전체의 단위를 말한다. 없으면 '오늘 7%' 가 무엇의
            #   7% 인지 알 길이 없다(쓰는 사람이 실제로 물었다, 2026-08-20).
            head = f"기록 {rep.span_days:.0f}일"
            if rep.first is not None:
                head += f" ({rep.first:%m/%d} 부터)"
            self._unit_line(content, f"{head} · 모든 % 는 {'5시간' if period == '5시간' else '주간'} 한도 기준")
            self._draw_stats(content, rep, inner, period)

        # 5시간 한도가 없는 계정은 지난 기록도 없으면 그 탭을 아예 안 세운다
        names = [n for n in STATS_TABS if n != "5시간" or rep.windows]
        self._inner_tabs(wrap, names, self._stats_period,
                         lambda n: setattr(self, "_stats_period", n), draw, refit)

    @staticmethod
    def _unit_line(wrap: tk.Misc, text: str) -> None:
        """안쪽 탭 바로 밑 한 줄: 이 화면의 숫자가 언제부터 쌓인 무엇인지."""
        tk.Label(wrap, text=text, bg=P.bg, fg=P.faint, font=(KR, 8), anchor="w").pack(
            fill="x", pady=(0, 6))

    # -------------------------------------------------- API 사용량
    def _api_body(self, wrap: tk.Misc, inner: int, refit) -> None:
        """API 키로 부른 것이 얼마 들었나(메인 화면 `API 사용 요금`). 구독 한도와는 따로 내는 돈이다.

        재료는 API 를 부르는 프로그램이 남긴 기록(`cooldown_api.sources`). 셈은 전부
        `cooldown_api.analyze` 가 하고, 여기서는 그리기만 한다.

        안쪽 탭 둘(요금·쓴 곳, 12-20). 쓴 곳은 부르는 프로그램 수만큼 길어져 창 전체를 키웠다.
        """
        rep = cooldown_api.analyze(cooldown_api.read_rows())
        if not rep.rows:
            tk.Label(
                wrap, text="쌓인 기록 없음", bg=P.bg, fg=P.title, font=(KR, 12, "bold")
            ).pack(anchor="w", pady=(6, 10))
            return

        def draw(content, view):
            if view == "쓴 곳":
                self._api_who(content, rep, inner)
            else:
                self._api_money(content, rep, inner)

        self._inner_tabs(wrap, API_TABS, self._api_view,
                         lambda n: setattr(self, "_api_view", n), draw, refit)

    def _api_money(self, wrap: tk.Misc, rep, inner: int) -> None:
        """이번 달 쓴 돈과 날마다 쓴 돈."""
        usd = cooldown_api.usd_text
        now = datetime.now()
        # 맨 위 한 줄이 단위를 말한다(사용 기록과 같은 결)
        span = (now.date() - rep.first.date()).days + 1
        self._unit_line(wrap, f"기록 {span}일 ({rep.first:%m/%d} 부터) · 응답 토큰으로 센 달러")
        self._section(wrap, "이번 달", f"{now.month}월 · {rep.month_count}건")
        self._pair(wrap, "쓴 돈", usd(rep.month_usd), P.title)
        self._pair(wrap, "오늘", f"{usd(rep.today_usd)} · {rep.today_count}건", P.sub)
        if rep.forecast is not None:
            self._pair(wrap, "이 속도면 달말에", usd(rep.forecast), P.sub)
        if rep.last_month_usd > 0:
            self._pair(wrap, "지난 달", usd(rep.last_month_usd), P.sub)

        self._rule(wrap)
        self._section(wrap, "일별", f"최근 {len(rep.days)}일")
        self._chart_usd_days(wrap, rep.days, inner)
        busiest = max(rep.days, key=lambda dv: dv[1])
        if busiest[1] > 0:
            self._pair(wrap, "가장 많이 쓴 날",
                       f"{self._day_text(busiest[0])} {usd(busiest[1])}", P.sub)

    def _api_who(self, wrap: tk.Misc, rep, inner: int) -> None:
        """이번 달 돈을 쓴 프로그램들, 많이 쓴 차례. `API_ROWS` 줄이 넘으면 이 목록 안에서만 휠로 넘긴다."""
        total = len(rep.by_who)
        self._unit_line(wrap, f"이번 달 · 많이 쓴 차례 · {total}곳" if total else "이번 달 기록 없음")
        area = tk.Frame(wrap, bg=P.bg)
        area.pack(fill="x")
        cv = tk.Canvas(area, width=inner, height=1, bg=P.bg, highlightthickness=0, bd=0)
        cv.pack(fill="x")
        rows = tk.Frame(cv, bg=P.bg)
        long = total > API_ROWS
        width = inner - (12 if long else 0)  # 넘길 게 있으면 오른쪽에 바가 설 자리
        cv.create_window((0, 0), window=rows, anchor="nw", width=width)
        name_font, num_font = tkfont.Font(font=(KR, 9)), tkfont.Font(font=(KR, 9, "bold"))
        for name, n, value in rep.by_who:
            money, count = cooldown_api.usd_text(value), f" · {n:,}건"
            room = width - num_font.measure(money) - name_font.measure(count) - 24
            self._pair(rows, self._cut(name, name_font, room) + count, money, P.sub)
        rows.update_idletasks()
        full = rows.winfo_reqheight()
        if not long:
            cv.configure(height=max(1, full))
            return
        step = full / total
        height = int(step * API_ROWS)
        cv.configure(height=height, scrollregion=(0, 0, width, full), yscrollincrement=max(1, round(step)))
        bar = tk.Frame(area, bg=P.faint, width=4)
        tk.Frame(area, bg=P.gauge, width=4).place(relx=1.0, rely=0, relheight=1, anchor="ne")

        def paint():
            lo, hi = cv.yview()
            bar.place(relx=1.0, rely=lo, relheight=hi - lo, anchor="ne")
            bar.lift()

        def wheel(e):
            cv.yview_scroll(-2 if e.delta > 0 else 2, "units")
            paint()
            return "break"  # 본문까지 같이 넘어가지 않게

        def bind(w):
            w.bind("<MouseWheel>", wheel)
            for c in w.winfo_children():
                bind(c)

        bind(area)
        cv.bind("<Configure>", lambda _e: paint())  # 자리가 잡힌 뒤에야 yview 가 맞는다

    @staticmethod
    def _cut(text: str, font, room: int) -> str:
        """`room` px 에 안 들어가면 뒤를 줄여 `…` 로 맺는다."""
        if font.measure(text) <= room:
            return text
        while text and font.measure(text + "…") > room:
            text = text[:-1]
        return text.rstrip() + "…"

    @staticmethod
    def _chart_usd_days(parent: tk.Misc, days: list, width: int, height: int = 52) -> None:
        """날짜별 달러 막대. 한도가 없는 돈이라 적정선도 등급색도 없다 — 오늘만 밝게."""
        c = tk.Canvas(
            parent, width=width, height=height + 13, bg=P.bg, highlightthickness=0, bd=0
        )
        c.pack(fill="x", pady=(0, 8))
        n = max(1, len(days))
        pitch = width / n
        bar_w = max(3.0, pitch - 4)
        top_v = max([v for _d, v in days] + [0.0]) * 1.15 or 1.0
        today = datetime.now().date()
        for i, (day, value) in enumerate(days):
            x = i * pitch + (pitch - bar_w) / 2
            if value <= 0:  # 안 쓴 날도 자리는 남긴다
                c.create_rectangle(x, height - 2, x + bar_w, height, fill=P.gauge, width=0)
            else:
                h = value / top_v * height
                c.create_rectangle(
                    x, height - max(2.0, h), x + bar_w, height,
                    fill=P.title if day == today else P.label, width=0,
                )
            c.create_text(
                x + bar_w / 2, height + 7,
                text="월화수목금토일"[day.weekday()],
                font=(KR, 7), fill=P.title if day == today else P.faint,
            )

    @staticmethod
    def _inner_tabs(wrap, names, now: str, keep, draw, refit) -> None:
        """안쪽 탭 줄(사용 기록·API 사용 요금 같이 씀). 고른 것만 밝고 밑에 초록 밑줄이 선다.
        `keep(이름)` 은 고른 것을 남기고, `draw(틀, 이름)` 이 그 밑을 그린다. 갈아 낀 뒤 `refit()`."""
        bar = tk.Frame(wrap, bg=P.bg)
        bar.pack(fill="x", pady=(0, 6))
        content = tk.Frame(wrap, bg=P.bg)
        content.pack(fill="both", expand=True)
        tabs: dict[str, tk.Label] = {}
        picked = [now if now in names else names[0]]

        def paint(name: str, inside: bool = False) -> None:
            on, lb = name == picked[0], tabs[name]
            lb.config(fg=P.title if on or inside else P.label,
                      font=(KR, 9, "bold") if on else (KR, 9))
            lb.rule.config(bg=P.green if on else P.line)

        def show(name: str) -> None:
            picked[0] = name
            keep(name)
            for key in tabs:
                paint(key)
            for w in content.winfo_children():
                w.destroy()
            draw(content, name)
            refit()

        for name in names:
            cell = tk.Frame(bar, bg=P.bg)
            cell.pack(side="left", expand=True, fill="x")
            lb = tk.Label(cell, text=name, bg=P.bg, fg=P.label, font=(KR, 9),
                          cursor="hand2", pady=5)
            lb.pack(fill="x")
            lb.rule = tk.Frame(cell, bg=P.line, height=2)
            lb.rule.pack(fill="x")
            lb.bind("<Button-1>", lambda _e, n=name: show(n))
            lb.bind("<Enter>", lambda _e, n=name: paint(n, True))
            lb.bind("<Leave>", lambda _e, n=name: paint(n))
            tabs[name] = lb

        show(picked[0])

    def _draw_stats(self, wrap, rep, inner: int, period: str) -> None:
        """고른 기간 하나를 그린다. 셈은 이미 `analyze` 가 다 해 뒀다."""
        if period == "일별":
            self._stats_daily(wrap, rep, inner)
        elif period == "주별":
            self._stats_weekly(wrap, rep, inner)
        elif period == "달별":
            self._stats_monthly(wrap, rep, inner)
        elif period == "요일·시간대":
            self._stats_when(wrap, rep, inner)
        elif period == "5시간":
            self._stats_five(wrap, rep, inner)
        else:
            self._stats_total(wrap, rep, inner)

    # ---- 일별 ----
    def _stats_daily(self, wrap, rep, inner: int) -> None:
        """막대 밑 숫자는 2열 격자로 촘촘히 (11-13: 한 줄에 하나씩이면 창 높이를 이 탭이 끌어올렸다)."""
        self._section(wrap, "일별 사용량", "하루에 쓴 만큼")
        self._chart_days(wrap, rep.days, inner)
        cells = [
            ("오늘", f"{rep.today:.0f}%", pace_color(self._day_level(rep.today))),
            ("어제", f"{rep.yesterday:.0f}%", P.sub),
            ("최근 7일 하루 평균", f"{rep.avg_day:.0f}%", P.sub),
            # 차트의 점선이 무엇인지 숫자로 말해 준다 (한도를 7일에 고르게 나눈 값)
            ("하루 적정선", f"{DAY_PP:.0f}%", P.faint),
        ]
        if rep.busiest is not None:
            day, value = rep.busiest
            cells.append(("가장 많이 쓴 날", f"{self._day_text(day)} {value:.0f}%", P.sub))
        self._grid(wrap, cells)

    # ---- 5시간 ----
    def _stats_five(self, wrap, rep, inner: int) -> None:
        """5시간 창마다 어디까지 찼나. 일별 밑에 같이 있던 것을 12-20 에 제 탭으로 나눴다(창 높이)."""
        # 5시간 한도가 없어진 계정에는 더 안 쌓인다. 남아 있는 지난 기록만 보인다
        self._section(wrap, "5시간 창 최고",
                      f"{'지난 기록' if self.no_five else '최근'} {len(rep.windows)}개 · 시작한 시")
        self._chart_windows(wrap, rep.windows, inner)
        self._pair(wrap, "평균 최고", f"{rep.win_avg:.0f}%", tone(rep.win_avg))
        self._pair(wrap, "90% 넘긴 창", f"{rep.win_full}개", P.red if rep.win_full else P.sub)

    # ---- 주별 ----
    def _stats_weekly(self, wrap, rep, inner: int) -> None:
        """주는 **달력 주가 아니라 주간 한도 창**이다 — 초기화 시각에서 7일 뺀 데서 시작한다.
        그래서 0~100% 고정 눈금으로 그리고, 그 값이 곧 그 주에 쓴 한도다."""
        if not rep.limits:
            tk.Label(wrap, text="아직 한 주가 안 찼음", bg=P.bg, fg=P.faint,
                     font=(KR, 9)).pack(anchor="w", pady=(2, 8))
            return
        self._section(wrap, "주간 한도 창", "한 주에 쓴 만큼")
        self._chart_weeks(wrap, rep.limits, inner)
        if rep.week_now is not None:
            self._pair(wrap, "지금 창", f"{rep.week_now.used:.0f}%",
                       tone(rep.week_now.used))
        if rep.week_prev is not None:
            w = rep.week_prev
            self._pair(wrap, "지난 창" + (" (도중부터)" if w.partial else ""),
                       f"{w.used:.0f}%", P.sub)
        if rep.avg_week is not None:
            self._pair(wrap, "다 채운 창 평균", f"{rep.avg_week:.0f}%", tone(rep.avg_week))
        # 지금 도는 창이 곧 최고면 바로 위 줄과 같은 말이라 적지 않는다
        if rep.busiest_week is not None and rep.busiest_week is not rep.week_now:
            w = rep.busiest_week
            self._pair(wrap, "가장 많이 쓴 창",
                       f"{w.start.month}/{w.start.day:02d} 시작 {w.used:.0f}%", P.sub)

    # ---- 달별 ----
    def _stats_monthly(self, wrap, rep, inner: int) -> None:
        """달마다 날수가 다르고 이번 달·첫 달은 잘려 있어, 막대 색은 **하루 평균**으로 정한다."""
        self._section(wrap, "달별 사용량", "한 달에 쓴 만큼")
        self._chart_months(wrap, rep.months, inner)
        self._pair(wrap, "이번 달", f"{rep.this_month:.0f}%", P.title)
        self._pair(wrap, "지난 달", f"{rep.last_month:.0f}%", P.sub)
        cur = rep.months[-1] if rep.months else None
        if cur is not None and cur[2] >= 1:  # 기록이 하루도 안 되는 달은 평균이 뜻이 없다
            avg = cur[1] / cur[2]
            self._pair(wrap, "이번 달 하루 평균", f"{avg:.0f}%",
                       pace_color(self._day_level(avg)))
        if rep.busiest_month is not None:
            when, value, span = rep.busiest_month
            self._pair(wrap, "가장 많이 쓴 달",
                       f"{when.month}월 {value:.0f}%"
                       + (f" (하루 {value / span:.0f}%)" if span >= 1 else ""), P.sub)

    # ---- 요일·시간대 ----
    def _stats_when(self, wrap, rep, inner: int) -> None:
        """쌓인 기록 전부로 본 '언제 쓰나': 어느 요일에, 몇 시에 몰리나."""
        self._section(wrap, "요일별", "그 요일 하루 평균")
        self._chart_weekdays(wrap, rep.weekdays, inner)
        if rep.peak_weekday is not None:
            self._pair(wrap, "가장 많이 쓰는 요일",
                       f"{'월화수목금토일'[rep.peak_weekday]}요일 "
                       f"{rep.weekdays[rep.peak_weekday]:.0f}%", P.sub)

        self._rule(wrap)
        self._section(wrap, "시간대", "0~23시")
        self._chart_hours(wrap, rep.hours, inner)
        if rep.peak_hour is not None:
            self._pair(
                wrap, "가장 많이 쓰는 때",
                f"{rep.peak_hour:02d}~{(rep.peak_hour + 1) % 24:02d}시", P.sub,
            )

    # ---- 전체 ----
    def _stats_total(self, wrap, rep, inner: int) -> None:
        """쌓인 기록 전부를 한 장으로: 얼마나 썼나 · 늘고 있나 · 못 센 시간."""
        self._section(wrap, "쌓인 기록 전부", self._span_text(rep))
        self._pair(wrap, "그동안 쓴 합계", f"{rep.total:.0f}%", P.title)
        self._pair(wrap, "하루 평균", f"{rep.total_avg_day:.0f}%",
                   pace_color(self._day_level(rep.total_avg_day)))
        self._pair(wrap, "이 속도면 한 주에", f"{min(999, rep.total_avg_day * 7):.0f}%",
                   tone(rep.total_avg_day * 7))
        if rep.trend is not None:
            self._pair(
                wrap, "최근 7일 (그 전 7일 대비)", f"{rep.trend * 100:+.0f}%",
                P.red if rep.trend > 0.25 else (P.green if rep.trend < -0.25 else P.sub),
            )

        # 통계는 위젯이 떠 있는 동안만 쌓인다 — 못 센 시간이 길면 위 숫자가 그만큼
        # 실제보다 적다. 그 사실을 숨기지 않되, 한 줄로만 말한다.
        self._rule(wrap)
        self._section(wrap, "기록", "위젯이 떠 있는 동안만 쌓임")
        self._pair(wrap, "못 센 시간 (컴퓨터 꺼짐)", f"{rep.gap_hours:.0f}시간",
                   P.sub if rep.gap_hours < 24 else P.amber)

    # ---- 통계 화면 조각 ----
    @staticmethod
    def _rule(parent: tk.Misc) -> None:
        tk.Frame(parent, bg=P.line, height=1).pack(fill="x", pady=(8, 8))

    @staticmethod
    def _day_text(day) -> str:
        return f"{day.month}/{day.day:02d}({'월화수목금토일'[day.weekday()]})"

    @staticmethod
    def _span_text(rep) -> str:
        if rep.first is None or rep.last is None:
            return ""
        return f"{rep.first:%m/%d} ~ {rep.last:%m/%d}"

    @staticmethod
    def _section(parent: tk.Misc, title: str, note: str = "") -> None:
        """작은 제목 한 줄 — 왼쪽 이름, 오른쪽에 무엇을 재는지."""
        row = tk.Frame(parent, bg=P.bg)
        row.pack(fill="x", pady=(0, 5))
        tk.Label(row, text=title, bg=P.bg, fg=P.title, font=(KR, 9, "bold")).pack(
            side="left"
        )
        if note:
            tk.Label(row, text=note, bg=P.bg, fg=P.faint, font=(KR, 8)).pack(side="right")

    @staticmethod
    def _day_level(value: float) -> int:
        """하루 사용량을 적정선(DAY_PP)과 견준 등급 — 0 여유 · 1 조금 빠름 · 2 많이 빠름.
        주간 판정(cooldown_core.pace)과 같은 잣대라 색이 서로 어긋나지 않는다."""
        if value <= DAY_PP:
            return 0
        return 1 if value <= DAY_PP * 1.5 else 2

    @staticmethod
    def _chart_days(parent: tk.Misc, days: list, width: int, height: int = 62) -> None:
        """날짜별 막대 + 하루 적정선(점선). 막대 색은 적정선과 견준 결과다 —
        게이지의 초록/노랑/빨강과 같은 뜻(여유·조금 빠름·많이 빠름)."""
        c = tk.Canvas(
            parent, width=width, height=height + 13, bg=P.bg, highlightthickness=0, bd=0
        )
        c.pack(fill="x", pady=(0, 8))
        n = max(1, len(days))
        pitch = width / n
        bar_w = max(3.0, pitch - 4)
        # 눈금(적정선)이 늘 보이도록 꼭대기는 적정선보다 반드시 높게 잡는다
        top_v = max([v for _d, v in days] + [DAY_PP]) * 1.15
        today = datetime.now().date()
        for i, (day, value) in enumerate(days):
            x = i * pitch + (pitch - bar_w) / 2
            h = value / top_v * height if top_v > 0 else 0
            if value <= 0:  # 안 쓴 날도 자리는 남긴다 (기록이 없는 것과 구분)
                c.create_rectangle(
                    x, height - 2, x + bar_w, height, fill=P.gauge, width=0
                )
            else:
                c.create_rectangle(
                    x, height - max(2.0, h), x + bar_w, height,
                    fill=pace_color(App._day_level(value)), width=0,
                )
            c.create_text(
                x + bar_w / 2, height + 7,
                text="월화수목금토일"[day.weekday()],
                font=(KR, 7), fill=P.title if day == today else P.faint,
            )
        y = height - DAY_PP / top_v * height
        c.create_line(0, y, width, y, fill=P.title, width=1, dash=(3, 3))

    @staticmethod
    def _chart_hours(parent: tk.Misc, hours: list, width: int, height: int = 40) -> None:
        """0~23시 막대 — 하루 중 언제 쓰는지. 가장 많은 때만 밝게."""
        c = tk.Canvas(
            parent, width=width, height=height + 13, bg=P.bg, highlightthickness=0, bd=0
        )
        c.pack(fill="x", pady=(0, 8))
        top_v = max(hours) or 1.0
        peak = max(range(24), key=lambda h: hours[h])
        pitch = width / 24
        bar_w = max(3.0, pitch - 3)
        for h in range(24):
            x = h * pitch + (pitch - bar_w) / 2
            bar_h = hours[h] / top_v * height
            c.create_rectangle(
                x, height - max(2.0, bar_h), x + bar_w, height,
                fill=(P.title if h == peak and hours[h] > 0 else P.label)
                if hours[h] > 0 else P.gauge,
                width=0,
            )
            if h % 6 == 0:
                c.create_text(
                    x + bar_w / 2, height + 7, text=f"{h}", font=(NUM, 7), fill=P.faint
                )

    @staticmethod
    def _chart_windows(parent: tk.Misc, windows: list, width: int,
                       height: int = 62) -> None:
        """5시간 창마다 '어디까지 찼나' — 0~100% 고정 눈금이라 창끼리 바로 견준다."""
        c = tk.Canvas(
            parent, width=width, height=height + 13, bg=P.bg, highlightthickness=0, bd=0
        )
        c.pack(fill="x", pady=(0, 8))
        n = max(1, len(windows))
        pitch = width / n
        bar_w = max(4.0, pitch - 5)
        for i, w in enumerate(windows):
            x = i * pitch + (pitch - bar_w) / 2
            c.create_rectangle(x, 0, x + bar_w, height, fill=P.gauge, width=0)
            filled = w.peak / 100 * height
            c.create_rectangle(
                x, height - max(2.0, filled), x + bar_w, height,
                fill=tone(w.peak), width=0,
            )
            # 창이 열린 시각 — 하루 경계가 헷갈리지 않게 시(時)만 적는다
            c.create_text(
                x + bar_w / 2, height + 7, text=f"{w.start.hour}",
                font=(NUM, 7), fill=P.faint,
            )

    @staticmethod
    def _chart_weeks(parent: tk.Misc, weeks: list, width: int, height: int = 46) -> None:
        """주간 한도 창마다 '한 주를 얼마나 썼나' — 0~100% 고정 눈금이라 주끼리 바로 견준다.
        도중부터 기록한 창은 **성긴 무늬**로 칠한다(그 값은 실제보다 적다)."""
        c = tk.Canvas(
            parent, width=width, height=height + 14, bg=P.bg, highlightthickness=0, bd=0
        )
        c.pack(fill="x", pady=(0, 8))
        n = max(1, len(weeks))
        pitch = width / n
        bar_w = max(6.0, min(38.0, pitch - 6))
        for i, w in enumerate(weeks):
            x = i * pitch + (pitch - bar_w) / 2
            c.create_rectangle(x, 0, x + bar_w, height, fill=P.gauge, width=0)
            filled = min(100.0, w.used) / 100 * height
            c.create_rectangle(
                x, height - max(2.0, filled), x + bar_w, height, fill=tone(w.used),
                width=0, stipple="gray50" if w.partial else "",
            )
            c.create_text(
                x + bar_w / 2, height + 8, text=f"{w.start.month}/{w.start.day}",
                font=(NUM, 7), fill=P.faint,
            )

    @staticmethod
    def _chart_months(parent: tk.Misc, months: list, width: int, height: int = 52) -> None:
        """달마다 쓴 %p. 달 길이가 다르고 이번 달은 아직 안 끝나서, **색은 하루 평균**으로
        정한다(막대 길이는 합계 그대로) — 잘린 달이 억울하게 빨개지지 않게."""
        c = tk.Canvas(
            parent, width=width, height=height + 14, bg=P.bg, highlightthickness=0, bd=0
        )
        c.pack(fill="x", pady=(0, 8))
        n = max(1, len(months))
        pitch = width / n
        bar_w = max(6.0, min(38.0, pitch - 8))
        top_v = max([v for _d, v, _s in months] + [1.0]) * 1.12
        for i, (when, value, span) in enumerate(months):
            x = i * pitch + (pitch - bar_w) / 2
            if value <= 0:  # 기록이 없던 달도 자리는 남긴다
                c.create_rectangle(x, height - 2, x + bar_w, height, fill=P.gauge, width=0)
            else:
                h = value / top_v * height
                c.create_rectangle(
                    x, height - max(2.0, h), x + bar_w, height,
                    fill=pace_color(App._day_level(value / max(1.0, span))), width=0,
                )
            c.create_text(
                x + bar_w / 2, height + 8, text=f"{when.month}월",
                font=(KR, 7), fill=P.faint,
            )

    @staticmethod
    def _chart_weekdays(parent: tk.Misc, values: list, width: int, height: int = 46) -> None:
        """요일별 하루 평균 + 하루 적정선(점선). 일별 막대와 같은 잣대·같은 색이다."""
        c = tk.Canvas(
            parent, width=width, height=height + 14, bg=P.bg, highlightthickness=0, bd=0
        )
        c.pack(fill="x", pady=(0, 8))
        pitch = width / 7
        bar_w = max(6.0, min(34.0, pitch - 8))
        top_v = max(list(values) + [DAY_PP]) * 1.15
        for i, value in enumerate(values):
            x = i * pitch + (pitch - bar_w) / 2
            if value <= 0:
                c.create_rectangle(x, height - 2, x + bar_w, height, fill=P.gauge, width=0)
            else:
                h = value / top_v * height
                c.create_rectangle(
                    x, height - max(2.0, h), x + bar_w, height,
                    fill=pace_color(App._day_level(value)), width=0,
                )
            c.create_text(
                x + bar_w / 2, height + 8, text="월화수목금토일"[i],
                font=(KR, 7), fill=P.faint,
            )
        y = height - DAY_PP / top_v * height
        c.create_line(0, y, width, y, fill=P.title, width=1, dash=(3, 3))

    @staticmethod
    def _gap_sentence(p) -> str:
        """판정을 한 줄로 — 적정선(고르게 쓸 때)보다 얼마나 앞섰나/뒤졌나."""
        if p.used >= 99.5:
            return "이번 주 한도를 거의 다 썼어요"
        d = p.over  # 지금까지 사용 − 적정선
        if d <= -1:
            return f"고르게 쓸 때보다 {abs(d):.0f}%p 덜 썼어요"
        if d >= 1:
            return f"고르게 쓸 때보다 {d:.0f}%p 더 썼어요"
        return "고르게 쓰는 속도와 거의 같아요"

    @staticmethod
    def _grid(parent: tk.Misc, cells: list, cols: int = 2, gap: int = 24) -> None:
        """이름 · 값 칸을 `cols` 열 격자로. 칸마다 왼쪽 이름, 오른쪽 값 (`_pair` 를 접어 놓은 꼴)."""
        box = tk.Frame(parent, bg=P.bg)
        box.pack(fill="x", pady=(0, 2))
        for c in range(cols):
            box.columnconfigure(c, weight=1, uniform="cell")
        for i, (label, value, color) in enumerate(cells):
            r, c = divmod(i, cols)
            cell = tk.Frame(box, bg=P.bg)
            cell.grid(row=r, column=c, sticky="ew", pady=1,
                      padx=(0 if c == 0 else gap // 2, gap // 2 if c < cols - 1 else 0))
            tk.Label(cell, text=label, bg=P.bg, fg=P.label, font=(KR, 9)).pack(side="left")
            tk.Label(cell, text=value, bg=P.bg, fg=color, font=(KR, 9, "bold")).pack(side="right")

    @staticmethod
    def _pair(parent: tk.Misc, label: str, value: str, color: str) -> None:
        """왼쪽 이름 · 오른쪽 값 한 줄."""
        row = tk.Frame(parent, bg=P.bg)
        row.pack(fill="x", pady=2)
        tk.Label(row, text=label, bg=P.bg, fg=P.label, font=(KR, 9)).pack(side="left")
        tk.Label(row, text=value, bg=P.bg, fg=color, font=(KR, 9, "bold")).pack(
            side="right"
        )

    @staticmethod
    def _when_text(when: datetime) -> str:
        """'8/02(토) 09:12' — 응답은 UTC 라 로컬로 돌려서 보여 준다."""
        try:
            t = when.astimezone()
        except (ValueError, OSError):
            return ""
        return f"{t.month}/{t.day:02d}({'월화수목금토일'[t.weekday()]}) {t:%H:%M}"

    # -------------------------------------------------- 위젯과 같은 결의 팝업
    # 팝업도 본체 위젯과 똑같이: 테두리 없는 둥근 창 + 왼쪽 액센트 바 + 볼드 제목,
    # 드래그로 이동, ✕·Esc 로 닫기. OS 창틀을 쓰지 않아 카드 스킨과 한 몸처럼 보인다.
    def _open_panel(self, title: str, click_away: bool = True):
        """(top, body) 를 돌려준다. body 에 내용을 채운 뒤 _finalize_panel(top, w) 호출.

        새 팝업을 열면 먼저 떠 있던 팝업은 닫는다(한 번에 하나). `click_away` 가 참이면
        팝업 밖(위젯·바탕화면·다른 앱)을 누르면 저절로 닫힌다 — 읽기 전용 팝업용.
        편집 팝업(시각 설정·폰 연결)은 타이핑 중 사라지지 않게 False 로 연다."""
        self._close_panels()
        top = tk.Toplevel(self.root)
        top.withdraw()
        top.overrideredirect(True)
        top.configure(bg=P.bg)
        top.attributes("-topmost", True)
        top._click_away = click_away  # _finalize 가 이 값을 보고 포커스를 잡는다
        self._panels.append(top)
        top.bind("<Destroy>", lambda e, t=top: self._forget_panel(t) if e.widget is t else None)
        if click_away:
            top.bind("<FocusOut>", lambda _e, t=top: self._panel_focus_out(t))

        head = tk.Frame(top, bg=P.bg)
        head.pack(fill="x")
        accent = tk.Frame(head, bg=P.green, width=3)  # 카드 머리말의 액센트 바와 같은 결
        accent.pack(side="left", fill="y")
        pad = tk.Frame(head, bg=P.bg)
        pad.pack(side="left", fill="x", expand=True, padx=(PANEL_PAD - 3, PANEL_PAD), pady=(14, 10))
        title_lbl = tk.Label(pad, text=title, bg=P.bg, fg=P.title, font=(KR, 10, "bold"))
        title_lbl.pack(side="left")
        close = tk.Label(pad, text="✕", bg=P.bg, fg=P.faint, font=(KR, 11), cursor="hand2")
        close.pack(side="right")
        close.bind("<Button-1>", lambda _e: top.destroy())
        close.bind("<Enter>", lambda _e: close.config(fg=P.title))
        close.bind("<Leave>", lambda _e: close.config(fg=P.faint))

        body = tk.Frame(top, bg=P.bg)
        body.pack(fill="both", expand=True)

        # 제목표시줄이 없으니 머리말을 잡고 끌어 옮긴다
        self._bind_panel_drag(top, head, pad, title_lbl, accent)
        top.bind("<Escape>", lambda _e: top.destroy())
        top.focus_set()
        return top, body

    def _bind_panel_drag(self, top: tk.Toplevel, *widgets: tk.Misc) -> None:
        st = {"x": 0, "y": 0}

        def press(e):
            st["x"] = e.x_root - top.winfo_x()
            st["y"] = e.y_root - top.winfo_y()

        def drag(e):
            top.geometry(f"+{e.x_root - st['x']}+{e.y_root - st['y']}")

        for w in widgets:
            w.bind("<Button-1>", press)
            w.bind("<B1-Motion>", drag)

    def _finalize_panel(self, top: tk.Toplevel, width: int, grab: bool = False) -> None:
        """내용을 다 채운 뒤 크기를 재고 위젯 옆에 띄운다."""
        top.update_idletasks()
        height = top.winfo_reqheight()
        # 메인 화면에서 연 팝업(폰 연결·로그인)은 메인 화면 위에 띄운다
        ax, ay = self.main.anchor() or (self.root.winfo_x(), self.root.winfo_y())
        x, y = clamp_to_screen(ax + 28, ay + 28, width, height)
        top.geometry(f"{width}x{height}+{x}+{y}")
        top.deiconify()
        round_corners(top)  # 본체와 같은 둥근 모서리
        if grab:
            try:
                top.grab_set()
            except tk.TclError:
                pass
        elif getattr(top, "_click_away", False):
            # 포커스를 쥐어야 '밖을 누르면 포커스가 빠져나가 닫힌다'가 동작한다
            try:
                top.focus_force()
            except tk.TclError:
                pass

    def _close_panels(self) -> None:
        """열려 있는 팝업을 모두 닫는다 (디자인·밝기 바꾸거나 위젯을 누를 때)."""
        for top in list(self._panels):
            try:
                top.destroy()
            except tk.TclError:
                pass
        self._panels.clear()

    def _forget_panel(self, top: tk.Toplevel) -> None:
        if top in self._panels:
            self._panels.remove(top)
        try:
            self.main.panel_closed(top)  # 메인 화면 `밖을 누르면 닫기` 가 이어서 판단한다
        except Exception:  # noqa: BLE001
            pass

    def _panel_focus_out(self, top: tk.Toplevel) -> None:
        """팝업이 포커스를 잃으면(밖을 누름) 닫는다. 포커스가 팝업 안에 그대로 있으면 둔다.
        포커스가 옮겨가 자리 잡을 틈을 주려 조금 뒤에 확인한다."""
        def check():
            try:
                if not top.winfo_exists():
                    return
                foc = top.focus_displayof()
            except (KeyError, tk.TclError):
                foc = None
            if foc is None or foc.winfo_toplevel() is not top:
                try:
                    top.destroy()
                except tk.TclError:
                    pass
        try:
            top.after(120, check)
        except tk.TclError:
            pass

    def _refit_panel(self, top: tk.Toplevel, width: int) -> None:
        """내용이 바뀌어(경고문 표시·행 추가/삭제) 높이가 달라지면 창을 다시 잰다.
        보더리스 고정 크기 창이라 이걸 안 하면 늘어난 내용이 창 밖으로 잘린다.
        아직 안 띄운(withdraw) 상태면 _finalize_panel 이 위치를 잡을 때까지 건드리지 않는다."""
        try:
            if not top.winfo_ismapped():
                return
            top.update_idletasks()
            height = top.winfo_reqheight()
            x, y = clamp_to_screen(top.winfo_x(), top.winfo_y(), width, height)
            top.geometry(f"{width}x{height}+{x}+{y}")
        except tk.TclError:
            pass

    def _themed_button(self, parent, text, command, primary=False, width=7) -> tk.Button:
        """팔레트 색을 입힌 납작한 버튼. primary 는 초록 강조.

        `width` 는 **글자 수**라 7 을 넘는 이름은 그대로 잘린다 (`5시간 창 열고 잇기` 가
        `간 창 열고 잇` 으로 보였다). 긴 이름은 `width=0` 으로 넘겨 글자에 맞춰 늘린다.
        """
        if primary:
            bg, fg, active = P.green, P.bg, P.green
        else:
            bg, fg, active = P.track, P.title, P.line
        hover = App._mix(bg, P.title, 0.1)
        b = tk.Button(
            parent,
            text=text,
            command=command,
            width=width,
            bg=bg,
            fg=fg,
            activebackground=active,
            activeforeground=fg,
            relief="flat",
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            padx=10,
            pady=5,
            font=(KR, 9, "bold") if primary else (KR, 9),
        )
        # 윈도우의 tk 단추는 올려도 티가 안 난다. 눌리는 것임을 바탕색으로 보인다
        b.bind("<Enter>", lambda _e: b.config(bg=hover) if str(b["state"]) != "disabled" else None)
        b.bind("<Leave>", lambda _e: b.config(bg=bg))
        return b

    @staticmethod
    def _mix(a: str, b: str, k: float) -> str:
        """`#rrggbb` 두 색을 섞는다 (`k` 만큼 `b` 쪽으로)."""
        return "#" + "".join(
            f"{round(int(a[i:i + 2], 16) * (1 - k) + int(b[i:i + 2], 16) * k):02x}" for i in (1, 3, 5))

    @staticmethod
    def _friendly_time(when: datetime) -> str:
        """'오늘 00:04' / '어제 23:33' / '07/26 14:00' — 사람이 읽는 시각."""
        today = datetime.now().date()
        day = when.date()
        hm = when.strftime("%H:%M")
        if day == today:
            return f"오늘 {hm}"
        if (today - day).days == 1:
            return f"어제 {hm}"
        return when.strftime("%m/%d ") + hm

    def run(self):
        self.show_window()
        self.root.after(3000, self._pack_watch)
        self.root.mainloop()


if __name__ == "__main__":
    # ★ 클로드 코드 세션에서 띄워져 클로드 데스크톱과 한 job 에 들었으면 밖으로 다시 뜨고 끝낸다 —
    #   그대로 두면 클로드 강제 업데이트 때 같이 죽는다(cooldown_job 맨 위 설명).
    #   **뮤텍스를 잡기 전에** 한다: 잡고 나서 띄우면 새 프로세스가 '이미 떠 있음' 으로 보고 끝난다.
    #   이미 딴 위젯이 떠 있으면 다시 띄울 것 없이 아래에서 그쪽을 부르고 끝난다.
    escaped = cooldown_job.escaped(sys.argv)  # 빠져나오려고 다시 띄운 쪽인가
    in_claude = cooldown_job.claude_in_my_job()
    escape_fail = ""
    if in_claude and not escaped and not cooldown_job.mutex_exists(MUTEX_NAME):
        ok, escape_fail = cooldown_job.relaunch_outside(*launch_command(), MUTEX_NAME)
        if ok:
            sys.exit(0)
    # 두 번 실행해도 위젯이 둘로 늘지 않는다 — 이미 떠 있으면 그쪽을 앞으로 부른다.
    # (시작 프로그램 + 바로가기 + .bat 이 겹쳐 눌리기 쉽다)
    # 로그는 이 판정 뒤에 연다 — 겹쳐 눌린 프로세스가 로그를 어지럽히지 않게.
    if already_running():
        summon_running_instance()
        sys.exit(0)
    install_crash_log()
    old_pid = cooldown_selfupdate.after_update(sys.argv)
    if old_pid:  # 옛 버전이 바꿔 켜 준 것. 옛 것이 자리·설정을 저장하고 끝날 때까지 기다린다
        gone = cooldown_selfupdate.wait_exit(old_pid)
        applog(f"시작 — 새 버전 {cooldown_newver.current()} 로 바뀜"
               + ("" if gone else f" (옛 것 {old_pid} 이 안 끝남)"))
    if escaped and not in_claude:
        applog("시작 — 클로드 묶음에서 빠져나와 다시 뜸")
    elif escaped:
        applog("시작 — 클로드 묶음에서 빠져나오려 다시 떴지만 아직 묶음 안")
    elif in_claude:
        applog(f"시작 — 클로드 묶음 안, 빠져나오지 못함 ({escape_fail})")
    else:
        applog("시작")
    if _ENV_HEALED:  # 물려받은 남의 PyInstaller 자국을 걷어냈다
        applog("환경 정리 — " + ", ".join(_ENV_HEALED))
    App().run()
    applog("종료 — 창이 닫힘")  # quit() 을 안 거치고 mainloop 이 끝난 길
