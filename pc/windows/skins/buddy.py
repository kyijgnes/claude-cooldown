"""
바 캐릭터: 클로디 자리에 사용자가 고른 캐릭터 **한 명**을 세운다.

그림은 `cooldown_pack`(사용자 PC 의 `~/.claude_cooldown_pack/<캐릭터>/<동작>/`), 고른 한 명은
`cooldown_pack.active()`. 클로디(`claudi.py`)와 같은 약속(`home`·`start`·`react`·`hold`·`let_go`·
`absorbed`·`to_local`·`on_morph`·`unmorph`, 11-20 부터 `catch`·`drag`·`drop`·`set_away`·
`set_mood`·`celebrate`)을 지켜서 스킨은 `self.claudi` 이름 그대로 부른다.

- 바 본체 캔버스와 **알림 칸 캔버스(`mirror`)에 같은 그림을 겹쳐 그린다.** 알림 칸은 tk 의 따로 된
  캔버스라 본체 그림이 그 밑으로 숨기 때문이다. 알림 칸에서는 그림을 글자 **아래**에 깔고, 글자는
  스킨이 바탕색 테두리를 둘러 읽히게 한다(11-20 사용자 지시: 알림과 조금 겹쳐도 됨, 대신 구분되게).

상호작용(11-20 사용자: 마당 없이 한 명이니 손에 닿는 반응이 중요하다. 넷째: 「이런 것까지 돼?」 싶은 것도)

★ 1모션 원칙(11-21 사용자: 놀람과 짜증이 번갈아 나온다, 끌 때 다른 게 잠깐 나온다, 쳐다보기도 섞인다).
  상호작용 하나가 시작되면 끝날 때까지 **그 동작 그림 하나만** 보인다. 중간에 평소 그림·다른 상호작용이
  끼지 않고, 겹치면 우선순위 하나만 이긴다. 바뀌는 것은 단계가 오를 때(연타·흔들기)뿐이다.
- 누르기: **누를 때가 아니라 뗄 때** 정한다(`react` 는 받아 두기만, 앱 `_release` 가 `tap_up`). 끌려던 것이면
  아무 그림도 안 비친다(누르는 순간 틀면 끌 때 놀람이 비친다). 떼면 기다리지 않고 바로 놀람.
  ★ 놀람은 **누를 때마다 처음부터** 한 번 튼다(11-21 사용자). 끝나면 마지막 장면으로 멈춰 있다.
  두 번 누르기(둘째가 `DOUBLE_SEC` 안)는 그 뒤 `DOUBLE_SEC` 동안 셋째가 없을 때 깡충으로 오른다(빠르게 셋 넘게
  누르면 연타라 놀람이 이어진다). 깡충이 된 연타는 누를 때마다 깡충을 처음부터.
- 연타: `STREAK_GAP` 안에 잇달아 누르면 한 덩어리다. 단계가 오르면 짜증 → 화남 → 포기로 바뀐다
  (`base.Annoy`, 내려가지 않는다). 짜증·화남은 이어 두고 처음부터 다시 틀지 않는다.
  포기하면 `GIVEUP_SEC` 동안 축 처져 아무 반응 안 하다 회복.
- 길게 누르기: 눌림이 이어지다(`HOLD_WAIT` 더 누르고 있어야 보인다) 놓으면 눌림 그대로 튕겨 오른다.
- 끌기: 캐릭터 위에서 눌러 끌면 **창이 아니라 캐릭터가** 마우스를 따라간다. 판정되는 순간 곧바로 끌림.
  끄는 동안은 투명한 맨 위 작은 창(`carry.Carry`)에 타서 화면 어디로든 가고(조금 크게, `CARRY_K`).
  놓으면 뛰기 그림으로, 처음엔 천천히 나중엔 빠르게 곧은 줄로 제자리에 온다(`carry.return_time`).
- 흔들기 세 단계(`base.ShakeMeter`): 잡고 세게 흔들수록 끌림 → 어질 → 헤롱 → 기절. 멈추면 천천히 내려온다.
  ★ 기절 그림은 흔들기 3단계에만 쓴다. 부딪히거나 떨어져 쓰러지는 것은 꽈당(11-21 사용자: 분리).
  놓으면 그 자리에서 어질·헤롱은 잠깐(`DIZZY_SEC`), 기절은 `FAINT_SEC` 비틀댄 뒤(바 밖이면 떠 있는 창 그대로)
  뛰어 돌아간다. ★ 기절해도 넘어지지 않는다(11-22 사용자): 헤롱 효과는 제자리에서 별이 돌며 비틀댈 뿐.
  어지러운 채로는 던져지지 않는다.
- 다시 잡기(12-16 사용자: 던지거나 놓고 돌아갈 때도 다시 잡게, 판정은 넉넉하게): 나는 중·헉헉·꽈당·앉음·
  돌아오는 중(`GRAB_OUT`)에 누르면 그 자리에 멈추고, 끌면 곧바로 끌림이 되어 다시 던질 수 있다. 끌지 않고
  떼면 하던 일을 잇는다(앉은 중이면 내려온다). 판정은 그림 둘레에 여유를 더한 네모(`_out_rect`)이고, 빨리 나는
  동안은 지난 틱 자리까지 늘린다. 투명한 곳도 눌리게 같은 네모에 잡기 창(`carry.Carry.cover`)을 그동안만 얹는다.
- 던지기: 세게 휙 던지며 놓으면(`THROW_SPEED`) 날아감. 크기는 바 안에 선 그대로(12-16 사용자), 처음에 잠깐 멈칫한 뒤
  (`TOSS_PAUSE`) 조금 느린 시간(`TOSS_SLOW`)으로 중력을 받아 날아 화면 벽·천장·바 끝에 튕기고 바 높이 바닥에서
  통통 튀다 멈춘다. 나는 동안은 날아감 하나에 버둥(`pack` 기본 효과, 움직이는 그림에도 덧입힘). 부딪혀도
  꽈당으로 안 바꾼다(11-22). 멈추면 그 자리에서 헉헉 `PANT_SEC` 숨을 고르고 뛰어 돌아온다.
- 창 제목 줄에 앉기: 다른 창 제목 줄 위에 놓으면(`wins.title_bar_at`) 거기 앉아 있다가(앉기 하나), 그 창이
  움직이거나 닫히면 떨어져(중력) 돌아오고, 누르거나 `PERCH_SEC` 지나면 내려온다.
  내려올 때는 던진 것과 달리 부드럽다(12-16 사용자: 너무 과하게 튄다): 날아감 그림으로(앉은 채 떨어지지 않게), 눌렀을 때만 엉덩이를 떼듯
  살짝 들렸다가(`DROP_LIFT`) `DROP_MAX` 안의 빠르기로 떨어지고, 튕기지 않고 살짝 눌렸다 펴지며 바로 뛰어 돌아간다.
- 먹기: 바 안 사용량 막대 위(캐릭터 칸 왼쪽)에 놓으면 먹기 그림을 `EAT_SEC` 틀고 뛰어 돌아간다(11-22).
  먹기 칸이 비었을 때만 냠냠: 서기 그림을 쭈그렸다 폈다 굽어 씹고 「냠」 글자가 오른다.
- 휠 굴리기: 빙글(굴린 쪽으로, 빙글 그림이 없으면 지금 그림을 돌려 굽는다). `SPIN_WINDOW` 안에 `SPIN_FAINT` 번이면 헤롱.
- 커서(`_watch`): 커서가 가까이(`WATCH_NEAR`) `WATCH_LOOK` 머물러야 쳐다보기(11-22: 지나가는 커서에는 안 본다).
  몸 위에 (조금 떨려도) `HOVER_SEC` 머물면 쳐다보기에서 갸웃으로 오른다. 그 전에는 그 자리에 멈춰 선다
  (거닐던 것도 멈춤, 그림은 지금 것 그대로. 안 멈추면 커서에서 멀어져 못 채운다, v0.62 고침).
  오른 뒤에는 커서가 떠날 때까지 그것 하나. 그사이 몸 위를 좌우로 문지르면(`RUB_TURNS`) 간지럼으로 올라가 그대로.
  누르거나 끈 뒤에는 커서가 한 번 떠났다 와야 다시 본다(누른 손이 곧 커서라 놀람 뒤에 바로 섞이지 않게).
- 하트: 가운데 단추(「♥」가 오름) · 밀기: 거닐다 왼쪽 끝(사용량 막대)에 닿으면 가끔(`PUSH_P`) · 깸: 잠·자리비움 중에 누름 ·
  허우적: 화면 위쪽(`FLAIL_TOP`)에 놓으면 허우적대며 바로 떨어지고, 닿으면 꽈당. 칸이 비면 `pack.FALLBACK`.
- 놓는 자리는 던지기 > 바 위(어지러움 > 먹기 > 복귀) > 창 제목 줄 > 허우적 > 날아 돌아옴.
  누르기는 깸 > 포기 > 짜증·화남 > 깡충 > 놀람.
- 움직이는 그림은 파일에 든 장면 길이 그대로 넘긴다(`pack.read_frames`). 틱(`TICK_MS`)이 장면보다 길면
  사이 장면을 건너뛸 뿐 시간은 맞는다(`_advance`).
- 감정 묶음(슬픔·당황·부끄럼·신남·심심)은 11-21 에 뺐다. 팩에 그 폴더가 남아 있어도 안 쓴다.
  바 끝에 숨던 빼꼼도 12-16 에 같은 식으로 뺐다(사용자: 필요 없다).
  먹기만 11-22 에 상호작용(막대 위에 놓음)으로 되살렸다.
- 그림: 후보(`pack.pick_clip`) 하나 = 그림 한 장(고정 그림은 효과를 구워 움직인다) 또는 이어 붙이기 묶음.
  평소 동작은 후보가 많으면 최근에 튼 절반은 피해 고른다(`_avoid`). 어두운 바에서는 둘레에
  1px 밝은 테두리를 깐다(`pack.halo`, 어두운 선이 묻히지 않게). 여백은 `pack.content_box` 가 걷는다.
- 평소에는 집 자리에서 서기·딴짓 칸의 후보 전부를 섞어 한 그림씩 **두 바퀴쯤** 돌린다
  (`_idle`·`_show`, 12-16 사용자: 한 바퀴는 너무 빨리 넘어가고 네 번씩 되풀이하는 것은 어색하다).
  움직이는 그림은 파일에 든 길이 그대로 두 바퀴, 한 바퀴가 `LAP_LONG` 초 이상이면 한 바퀴, `LAP_SHORT` 초보다
  짧으면 세 바퀴(`laps_of`). 효과를 구운 고정 그림도 효과 바퀴를 같은 규칙으로 센다. 최근에 나온 절반은 피한다.
- 다 돌면 그 그림 그대로 멈춘 채 `HOLD_MIN`~`HOLD_MAX` 초 쉬고 다음으로 간다(12-16 사용자: 끝에 잠깐 멈췄었다).
  멈추는 장면은 마지막과 첫 장면 가운데 동작이 잦아든 쪽(`_rest_at`). 인사·점프 뒤에도 쉰다. 허둥일 때와
  거닐러 나가 잠깐 설 때는 안 쉰다. 쉬는 동안에도 누르기·커서 반응은 바로 된다.
- 볼거리(거닐기·밀기·인사·점프)는 1~2분에 하나만 나오고 곧 집으로 돌아온다(`_show_off`, 12-16 사용자:
  상호작용 없을 때는 더 간소하게). 팩의 「다음」은 바에서 안 쓴다(줄줄이 잇지 않는다). 상호작용·자리비움·
  기분 바뀜이 끝나면 처음부터 다시 센다(`_next_at`).
- 오류일 때와 상호작용 직후 첫 그림은 늘 같은 서기(`pack.rest_clip`, 이름순 첫 서기)다(`_stand`).
- 평소 그림이 바뀔 때는 옛 그림이 옅어진 뒤 새 그림이 짙어진다(`_fade`). ★ 두 그림을 겹쳐 섞지 않는다
  (11-21 사용자: 바뀔 때 잔상이 남는다).
- 이동: 걷기는 평소 거닐기만(나갔다가 잠깐 서 있고 집으로). 제자리로 돌아갈 때·허둥댈 때는 뛰기. 점프는 반길 때·짧은 기쁨.
- 자리비움: PC 입력이 5분 없으면 집에서 자리비움 동작, 돌아오면 폴짝 반긴다(점프, 없으면 인사).
- 사용량 네 단계가 평소 동작에 보인다: 여유(볼거리가 드물고 인사 위주) ·
  보통(조금 더 자주, 거닐기 위주. 차이는 작게) ·
  허둥(5시간 사용량 80% 넘음, 쉬지 않고 오감) · 잠(한도). 보통·허둥은 5시간만, 잠은 주간도 본다.
  5시간 한도가 풀리면 축하, 오류면 집에서 섬.

시험은 `pc/tests/test_char_interact.py`·`test_motions.py`: 시계를 `now` 로 바꿔 끼우고 `step(now)` 를 직접 돌린다.
"""

from __future__ import annotations

import math
import random
import time
import tkinter as tk

import cooldown_pack as pack

from . import carry, wins
from .base import P, Annoy, ShakeMeter

TICK_MS = 40
HURRY = 1.3
POKE_VY = -5.0
SPRING_K = 0.25
SPRING_DAMP = 0.7
EVENT_MIN, EVENT_MAX = 0.9, 4.0
FAINT_SEC = 2.8     # 기절해 제자리에서 비틀대는 시간 (헤롱 효과 한 바퀴)
GIVEUP_SEC = 6.0    # 포기하고 축 처져 있는 시간 (그동안 눌러도 반응 안 함)
STILL_SEC = 2.0     # 전혀 안 움직이는 그림을 두는 시간 (여기에 쉬는 시간이 더해진다)
HOLD_MIN, HOLD_MAX = 1.0, 2.0    # 평소 그림이 다 돌고 멈춰 쉬는 시간
LAP_LONG, LAP_SHORT = 2.5, 1.0   # 한 바퀴가 이보다 길면 한 번 · 짧으면 세 번, 그 사이는 두 번
IDLE = ("서기", "딴짓")         # 집 자리에서 늘 섞어 돌리는 동작
# 평소 그림이 바뀔 때: 옛 그림 옅게 두 장 → 새 그림 옅게 두 장 (짙기). 두 장으로 줄였더니 툭 바뀌어 보였다(12-16)
FADE = (0.6, 0.25, 0.45, 0.8)
FADE_OUT = 2                    # FADE 앞 몇 장이 옛 그림인가
FADE_MS = 50
WELCOME_SEC = 2.4   # 돌아온 사람을 반기는 시간
WIDE_FX = ("쓰러짐", "빙글")  # 옆으로 눕거나 도는 효과는 폭을 더 준다 (안 주면 작아진다)
WIDE_K = 1.7
CARRY_K = 1.3       # 잡고 끄는 동안은 이만큼 크게 (손에 든 느낌, 잘 보이게)
DOUBLE_SEC = 0.35   # 둘째 누름이 이 안이면 두 번 누르기 (깡충)
STREAK_GAP = 1.0    # 이 안에 또 누르면 같은 연타 (그림을 바꾸지 않고 이어 둔다)
HOLD_WAIT = 0.25    # 앱이 꾹 누름을 알린 뒤 이만큼 더 누르고 있어야 눌림 그림 (곧 끌 것일 수 있다)
DIZZY_SEC = {"어질": 0.9, "헤롱": 1.6}  # 어지러운 채로 놓으면 그 자리에서 이만큼 비틀댄 뒤 돌아간다
THROW_SPEED = 1100.0  # 놓는 순간 이보다 빠르면(px/초) 던진 것
THROW_MAX = 4000.0
# 날아감이 빨라 잘 안 보인다(11-21 사용자): 처음에 잠깐 멈칫, 조금 느린 시간으로 난다. 크기는 1배(12-16)
TOSS_PAUSE = 0.14   # 던진 순간 그 자리에서 멈칫하는 시간 (그림이 먼저 눈에 들어오게)
TOSS_SLOW = 0.72    # 나는 동안 시간 흐름 (1 보다 작으면 같은 길을 더 천천히)
SIZE_RATE = 1.6     # 크기가 바뀔 때 1초에 이만큼 (끌기 1.3 과 나머지 1.0 사이를 툭 튀지 않게)
# 바 밖에서 다시 잡을 수 있는 때와, 그림 둘레에 더하는 잡기 여유(px). 움직일 때 더 넉넉하게.
# 앉음은 오래 있으므로 뒤 창을 덜 가리게 좁다
GRAB_OUT = {"던짐": 24, "날기": 24, "헉헉": 12, "꽈당": 12, "앉음": 4}
GRAB_TRAIL = 48     # 빨리 날 때 지난 틱 자리 쪽으로 더 늘리는 한도
GRAB_BAR = 12       # 바 안에서 뛰어 돌아가는 동안의 여유
GRAB_SLOP = 4       # 이만큼 넘게 움직여야 끈 것
GRAVITY = 2600.0    # px/초²
BOUNCE = 0.5        # 바닥에 튕길 때 남는 빠르기
WALL_BOUNCE = 0.6
TOSS_MAX = 6.0      # 던진 뒤 이 시간이 지나면 어디 있든 돌아온다
# 앉은 창에서 내려올 때 (던지기와 따로): 살짝 들렸다 천천히 떨어져 튕기지 않고 내려앉는다
DROP_LIFT = 10.0    # 눌러 내려올 때 들리는 높이 (px)
DROP_GRAVITY = 1800.0
DROP_MAX = 900.0    # 떨어지는 빠르기 한도 (px/초)
SQUASH_SEC = 0.2    # 닿아서 눌렸다 펴지는 시간
SQUASH = 0.14       # 눌리는 몫 (높이)
PERCH_SEC = 40.0    # 창 제목 줄에 앉아 있는 시간
PERCH_CHECK = 4     # 이 틱마다 앉은 창 자리를 본다
EAT_SEC = 2.4       # 사용량 막대 위에서 먹는 시간 (먹기 그림 · 냠냠)
PANT_SEC = 1.5      # 던져져 땅에 닿은 뒤 헉헉 숨 고르는 시간
YUM_EVERY = 0.45    # 「냠」 글자가 나오는 사이
YUM_LIFE = 0.8
SPIN_SEC = 1.2      # 휠 한 번에 도는 시간 (더 굴리면 늘어남)
SPIN_WINDOW = 3.0
SPIN_FAINT = 10     # SPIN_WINDOW 안에 이만큼 굴리면 어지러워 헤롱 (기절은 흔들기 3단계 전용)
WATCH_NEAR = 90     # 커서가 이만큼(px) 안이면 쳐다본다
KAPOW_LIE = 1.3     # 꽈당: 내려앉아 누워 있는 시간 (그다음 일어나는 장면)
RISE_HOLD = 0.15    # 다 일어난 뒤 잠깐 섰다가 돌아간다
RUB_TURNS = 4       # 커서로 캐릭터 위를 좌우로 이만큼 오가면(쓰다듬기) 간지럼
RUB_SWING = 6.0
RUB_WINDOW = 2.0
# 상호작용 하나에 그림 하나 (11-21)
WATCH_LOOK = 2.0    # 커서가 이만큼 가까이 머물러야 쳐다보기 그림 (11-22: 지나가는 커서에는 안 본다)
HOVER_SEC = 4.0     # 커서가 몸 위에 이만큼 머물면 쳐다보기에서 갸웃으로 오른다
HOVER_STILL = 8.0   # 처음 올린 자리에서 이만큼(px) 안이면 머무는 것 (손 떨림 몇 px 은 봐준다)
LOOKS = ("쳐다보기", "갸웃", "간지럼")  # 커서가 가까이 있는 동안의 상호작용 (한 번 정하면 떠날 때까지)
STAGES = ("끌림", "어질", "헤롱", "기절")  # 흔든 단계별 그림
HEART_SEC = 2.2
HEART_N = 3         # 「♥」 글자 수
HEART_EVERY = 0.35
HEART_COLOR = "#ff6f91"
PUSH_P = 0.25       # 거닐러 나갈 때 사용량 막대 끝으로 가서 미는 몫 (밀기)
PUSH_SEC = 1.8
WAKE_SEC = 1.6
FLAIL_TOP = 0.35    # 화면 위쪽 이만큼(몫) 안에 놓으면 허우적대며 떨어진다
FLAIL_DROP = 200.0  # 그리고 바 바닥보다 이만큼 넘게 위여야
TAG = "buddy"
FX_TAG = "buddy_fx"

# 사용량 단계별 평소 동작: (볼거리 사이(초), 걷는 속도(px/틱), 볼거리마다 나올 몫)
# 인사·점프는 제 그림이 있을 때만 고른다. 서기·딴짓은 볼거리가 아니라 늘 돌린다(`_idle`)
STYLE = {
    "여유": ((75.0, 130.0), 0.40, {"인사": 3, "거닐기": 2, "점프": 1}),
    "보통": ((55.0, 95.0), 0.65, {"인사": 1, "거닐기": 5}),
}


# 구운 효과가 잦아든 장면 (나머지는 첫 장면이 바로 선 자세다). 통통 첫 장면은 눌려 있고 떨기는 옆으로 밀려 있다
REST_FX = {"통통": 1, "떨기": 2}


def _differ(a, b) -> float:
    """두 장면이 다른 정도 (0 이면 같다)."""
    from PIL import ImageChops, ImageStat

    return sum(ImageStat.Stat(ImageChops.difference(a, b)).mean)


def laps_of(cyc: float) -> int:
    """한 바퀴가 `cyc` 초일 때 평소에 몇 바퀴 트나 (많아야 세 바퀴)."""
    return 1 if cyc >= LAP_LONG else 3 if cyc < LAP_SHORT else 2


class Buddy:
    def __init__(self, canvas: tk.Canvas, box: tuple[float, float, float, float],
                 name: str, max_w: int | None = None, root: str = pack.PACK_DIR):
        self.c = canvas
        self.root = root
        self.name = name
        self.now = time.monotonic  # 시험은 가짜 시계로 바꿔 끼운다
        self.x0, self.y0, self.x1, self.y1 = box
        self.height = max(16, int(self.y1 - self.y0) - 2)
        self.max_w = max_w or int(self.height * 1.4)
        self.right = pack.faces_right(name, root)
        self.on_morph = None  # 앱이 걸어 두지만 쓰지 않는다 (공룡 변신 없음)
        self.mirror: tk.Canvas | None = None  # 알림 칸: 같은 그림을 겹쳐 그린다
        self.home_x = (self.x0 + self.x1) / 2
        self.x = self.home_x
        self.dir = 1 if self.right else -1
        self.target: float | None = None
        self.motion = ""
        self.clip: pack.Clip | None = None
        self.frames: list = []
        self.loop_from = 0  # 다 돌면 여기로 되감는다 (쓰러짐은 누운 채로만 돈다)
        self._cut = 0  # 끝에서 이만큼은 돌 때 안 튼다 (꽈당의 일어나는 장면, 일어날 때만)
        self._laps = 0  # 평소 그림이 앞으로 돌 바퀴 (`_show`)
        self._stop: int | None = None  # 바퀴를 다 돌고 멈출 장면 번호 (겹침 장면 빼고). 없으면 계속 돈다
        self._once = False  # 한 번만 틀고 마지막 장면에 멈춘다 (놀람·깡충)
        self._rising = False  # 꽈당에서 일어나는 중
        self._kapow: dict | None = None  # 꽈당하고 누워 있는 중: {"rise_at": 일어날 때·None}
        self.fi = 0
        self.left_ms = 0.0
        self.until = 0.0
        self.busy = False
        self.y = 0.0
        self.vy = 0.0
        self.held = False
        # 지금 하는 큰 일: "" 평소 · "기절" · "끌림" · "날기"(바 밖에 놓아 날아오는 중) · "던짐" ·
        # "꽈당"(높은 데서 떨어져 누워 있음) · "헉헉"(던져져 땅에 닿아 숨 고름) · "복귀"(바 위에 놓아 걸어 돌아가는 중) · "자리비움"
        self.mode = ""
        self.w = self.height
        self._mood = "여유"
        self._cache: dict = {}
        self._played = False
        self._gen = 0
        self._last = self.now()
        self._items: dict = {}
        self._dirty = True  # 틱 밖에서 바뀐 것(끌기·동작 바꿈)이 있다. 다음 틱에 다시 그린다
        self._annoy = Annoy()
        self._shake = ShakeMeter()
        self._stage = 0  # 끄는 동안 흔든 단계 (0 끌림 · 1 어질 · 2 헤롱 · 3 기절)
        self._next_at: float | None = None  # 다음 볼거리를 보일 때 (None 이면 평소 그림으로 돌아와서 새로 정한다)
        self._settle = True  # 다음 평소 그림은 첫 서기 (켠 직후 · 상호작용이 막 끝남)
        self._walk_clip: pack.Clip | None = None  # 이번 거닐기의 걷기 그림 (갈 때와 올 때 같게)
        self._fade_n = 0  # self.frames 앞에 붙인 겹침 장면 수
        self._grab_off = (0.0, 0.0)
        self._ret: tuple[float, float, float] | None = None  # 바 안 뛰어 돌아가기: (떠난 x, 떠난 때, 걸릴 시간)
        self._pace = 1.0  # 그림 넘기는 빠르기 (뛰어 돌아갈 때 점점 빨라진다)
        self._trail: list[tuple[float, float, float]] = []  # 최근 끈 자리 (때, x, 발 y) — 던진 빠르기
        self._toss: dict | None = None  # 던져져 날아가는 중 (화면 좌표)
        self._perch: dict | None = None  # 창 제목 줄에 앉은 중
        self._tap_at = -99.0
        self._spins: list[float] = []
        self._yum: list[tuple[int, float]] = []  # (글자 항목, 나온 때)
        self._yum_next = 0.0
        self._eat_until = 0.0
        self._then_home = False  # 지금 동작이 끝나면 뛰어 돌아간다
        # 누르기 (11-21 1모션): 누른 때는 받아 두고 뗄 때 정한다. 연타는 한 덩어리
        self._pending: float | None = None  # 눌렀는데 아직 안 뗐다 (누른 때)
        self._last_tap = -99.0
        self._taps = 0  # 이번 연타에서 누른 수
        self._tap_motion = ""  # 이번 연타의 그림 (놀람·깡충·짜증·화남)
        self._hop_at: float | None = None  # 두 번 눌렀다: 이때까지 셋째가 없으면 깡충
        self._hold_show: float | None = None  # 이때 넘게 누르고 있으면 눌림 그림
        # 커서 (11-21 1모션): 가까이 온 동안 한 번 정한 그림 하나
        self._look: dict | None = None  # {"since": 가까이 온 때, "pick": None·LOOKS 하나}
        self._watch_armed = True  # 누르거나 끈 뒤에는 커서가 한 번 떠나야 다시 본다
        self._ticks = 0
        self.pointer = None  # 커서 자리 (화면) 를 주는 함수. None 이면 tk 로 잰다 (시험은 바꿔 끼운다)
        self._k = 1.0  # 떠 있는 창의 그림 배수 (`_want_k` 로 부드럽게 다가간다)
        self._squash_at: float | None = None  # 앉은 데서 내려와 땅에 닿은 때 (잠깐 눌렸다 펴진다)
        self._mid: tuple = (None, None)  # 크기가 바뀌거나 눌린 사이의 그림 한 장 (key, PhotoImage)
        self._grabbed = False  # 지금 누른 손이 캐릭터를 잡았다 (떼면 풀린다. 안 잡은 끌기는 안 받는다)
        self._out_press = False  # 바 밖의 캐릭터를 눌렀고 아직 안 끌었다 (그동안 멈춰 있다)
        self._pad_from: tuple[float, float] | None = None  # 떠 있는 창에서 누른 자리 (화면)
        self._out_prev = (0.0, 0.0)  # 지난 틱의 떠 있는 자리
        self._rub: dict = {"x": None, "dir": 0, "peak": 0.0, "turns": []}
        self._hover: tuple[float, float, float] | None = None  # 커서가 몸 위에 머문 (때, x, y)
        self._hearts: list[float] = []  # 아직 안 띄운 「♥」 글자의 때
        self._push_next = False  # 이번 거닐기 끝(왼쪽 끝)에 닿으면 민다
        try:  # 어두운 바면 그림 둘레에 밝은 테두리
            rgb = canvas.winfo_rgb(P.bg)
            self._halo = (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 65535 < 0.5
        except (tk.TclError, AttributeError):
            self._halo = False
        self._idled: list[str] = []  # 최근에 나온 평소 그림(서기·딴짓) key
        self._recent: dict[str, list] = {}  # 동작마다 최근에 튼 후보 key
        self._carry: carry.Carry | None = None  # 끄는 동안·날아오는 동안 타는 창
        self._flight: carry.Flight | None = None
        self._held_at = (0.0, 0.0)  # 끌고 있는 자리 (캔버스 좌표, 바 밖일 수 있다): 가운데 x, 발 y

    # -------------------------------------------------- 약속
    def home(self, cx: float, cy: float | None = None) -> None:
        self.home_x = self.x = cx

    def to_local(self, widget: tk.Misc, x: float | None, y: float | None):
        if x is None or y is None:
            return None, None
        top = self.c.winfo_toplevel()
        return (x - (self.c.winfo_rootx() - top.winfo_rootx()),
                y - (self.c.winfo_rooty() - top.winfo_rooty()))

    def start(self) -> None:
        self._stand()
        self._gen += 1
        self._last = self.now()
        self._tick(self._gen)

    def absorbed(self) -> bool:
        played, self._played = self._played, False
        return played

    def react(self, x: float | None = None, y: float | None = None) -> None:
        """눌렀다 (앱 `_press`). 그림은 아직 안 바꾸고 받아 두기만 한다: 끌기로 이어지면 끌림만,
        꾹 누르면 눌림만, 그냥 떼면(`tap_up`) 그때 누르기 반응을 정한다 (11-21 1모션)."""
        if self._out_press:  # 바 밖에 떠 있는 캐릭터를 바 창 쪽에서 눌렀다 (`catch` 가 잡아 둠)
            self._played = True
            return
        if not self._hit(x, y):
            return
        now = self.now()
        self._played = True
        self._watch_armed = False
        self._pending = now

    def tap_up(self) -> None:
        """누른 손을 끌지 않고 뗐다: 받아 둔 누르기를 이제 정한다."""
        self._grabbed = False
        self._pad_from = None
        if self._out_press:  # 바 밖에서 눌렀다 그냥 뗐다: 하던 일을 잇는다. 앉은 중이면 내려온다
            self._out_press = False
            if self.mode == "앉음":
                self._hop_off()
            return
        if self._pending is None:
            return
        self._pending = None
        self._tap(self.now())

    def _tap(self, now: float) -> None:
        if self.mode in ("기절", "포기", "냠냠", "끌림", "헉헉"):  # 뻗었거나 체념했거나 먹는 동안은 받기만 하고 아무 일 없음
            return
        if self.mode == "자리비움":  # 누른 사람이 곧 돌아온 사람이다: 화들짝 깬다
            self.set_away(False, woke=True)
            return
        if self.mode == "" and self.motion == "잠":  # 한도가 차 자고 있다: 화들짝 깼다가 다시 잔다
            self._wake()
            return
        if self.mode == "봄":  # 쳐다보던 중에 눌렸다: 누르기가 이긴다
            self._end_look()
        streak = now - self._last_tap <= STREAK_GAP and (self._taps > 0)
        double = streak and self._taps == 1 and now - self._last_tap <= DOUBLE_SEC and self._tap_motion == "놀람"
        self._hop_at = None
        self._last_tap = now
        self._taps = self._taps + 1 if streak else 1
        if not streak:
            self._tap_motion = ""
        stage = self._annoy.tap(now)
        if stage >= 3:
            self._give_up()
            return
        self.target = None
        self._ret = None
        self._walk_clip = None
        self.mode = "" if self.mode == "복귀" else self.mode
        keep = now + STREAK_GAP  # 다음 누름까지 지금 그림 그대로 (사이에 평소 그림이 안 끼게)
        if stage == 0 and self._tap_motion not in ("짜증", "화남"):
            # ★ 누를 때마다 처음부터 한 번 (11-21 사용자: 놀람은 누를 때마다). 빠른 둘째 누름은 깡충 후보:
            # 셋째가 곧 안 오면 `_hop_settle` 이 깡충으로 올린다
            want = "깡충" if self._tap_motion == "깡충" else "놀람"
            self.vy += POKE_VY * (1.8 if want == "깡충" else 1.0)
            self._tap_motion = want
            if double:
                self._hop_at = now + DOUBLE_SEC
            self._play(want, busy=True, restart=True, once=True)
            self.until = now + max(self._cycle(), STREAK_GAP)
            return
        want = ("짜증", "화남")[max(stage, 1) - 1]
        if self._tap_motion in ("짜증", "화남"):  # 연타 단계는 내려가지 않는다
            want = ("짜증", "화남")[max(("짜증", "화남").index(self._tap_motion), stage - 1)]
        self.vy += POKE_VY * (0.6, 0.6, 0.35)[stage] * (0.5 if want == self.motion else 1.0)
        self._tap_motion = want
        if self.motion == want and self.busy:  # 같은 그림 이어 두기 (다시 처음부터 틀지 않는다)
            self.until = max(self.until, keep)
            return
        self._play(want, busy=True)
        self.until = max(self.until, keep)

    def _hop_settle(self, now: float) -> bool:
        """두 번 누른 뒤 셋째가 안 왔다: 깡충 (높이). 그사이 다른 일이 시작됐으면 없던 일."""
        if self._hop_at is None or now < self._hop_at:
            return False
        self._hop_at = None
        if self.mode not in ("", "복귀") or self.held or self._tap_motion != "놀람" or self._taps != 2:
            return False
        self._tap_motion = "깡충"
        self.vy += POKE_VY * 1.8
        self._play("깡충", busy=True, restart=True, once=True)
        self.until = now + max(self._cycle(), STREAK_GAP)
        return True

    def _wake(self) -> None:
        """자다가 눌렸다: 화들짝 깬다 (짜증 단계는 안 센다)."""
        self.target = None
        self.vy += POKE_VY * 1.4
        self._play("깸", WAKE_SEC, busy=True, restart=True)

    def middle(self, x: float | None = None, y: float | None = None) -> None:
        """가운데 단추로 눌렀다: 하트 (「♥」 글자가 오른다)."""
        if not self._hit(x, y) or self.mode not in ("", "복귀", "봄") or self.held:
            return
        now = self.now()
        self._played = True
        self._watch_armed = False
        self._end_look()
        self.target = None
        self._ret = None
        self._then_home = self.mode == "복귀" or abs(self.x - self.home_x) > 2
        self.mode = ""
        self.vy += POKE_VY * 0.5
        self._play("하트", HEART_SEC, busy=True, restart=True)
        self._hearts = [now + i * HEART_EVERY for i in range(HEART_N)]

    def _give_up(self) -> None:
        """자꾸 눌러 체념했다. 한동안 축 처져 아무 반응 안 하다 회복한다."""
        self.mode = "포기"
        self.held = False
        self.target = None
        self.vy = 0.0
        self._taps = 0
        self._tap_motion = ""
        self._hop_at = None
        self._play("포기", GIVEUP_SEC, busy=True)

    def hold(self, x: float, y: float) -> None:
        """꾹 누르고 있다 (앱이 HOLD_MS 뒤 한 번). 곧 끌 수도 있으니 HOLD_WAIT 더 지나야 눌림 그림."""
        if self.mode in ("기절", "끌림", "자리비움", "포기", "냠냠") or not self._hit(x, y):
            return
        self._ret = None
        self._played = True
        self.held = True
        self.target = None
        self._hold_show = self.now() + HOLD_WAIT
        self.busy = True
        self.until = max(self.until, self._hold_show + 1.0)  # 그동안 지금 그림 그대로

    def _hold_settle(self, now: float) -> bool:
        if self._hold_show is None or now < self._hold_show or not self.held:
            return False
        self._hold_show = None
        self._pending = self._hop_at = None  # 꾹 누름이다 (뗄 때 누르기로 치지 않는다)
        if self.mode == "봄":
            self._end_look()
        self._play("눌림", 3600, busy=True)
        return True

    def let_go(self) -> None:
        if not self.held:
            return
        self.held = False
        if self._hold_show is not None:  # 눌림이 보이기 전에 뗐다: 보통 누르기 (뗄 때 tap_up 이 정한다)
            self._hold_show = None
            self.until = self.now()
            return
        self.vy += POKE_VY * 1.2
        self._play("눌림", 0.6, busy=True)  # 눌림 그대로 튕겨 오른다 (같은 그림이라 바뀌지 않는다)

    def unmorph(self) -> None:
        pass

    # -------------------------------------------------- 끌기
    def catch(self, x: float | None, y: float | None) -> bool:
        """누른 자리가 캐릭터 위인가. 끌기를 시작하면 이 자리를 잡은 채로 따라간다."""
        self._grabbed = False
        if self._carry is not None:
            return self._catch_out(x, y)
        if not self._hit(x, y):
            return False
        self._grabbed = True
        self._grab_off = (self.x - x, (self.y1 + self.y) - y)
        self._held_at = (self.x, self.y1 + self.y)
        return True

    def _catch_out(self, x: float | None, y: float | None) -> bool:
        """바 밖에 떠 있는 캐릭터를 바 창 쪽에서 눌렀나 (바가 떠 있는 창 위로 올라와 있을 때)."""
        box = self._out_rect()
        if box is None or x is None or y is None:
            return False
        sx, sy = carry.screen_of(self.c, x, y)
        if not (box[0] <= sx <= box[2] and box[1] <= sy <= box[3]):
            return False
        self._seize(sx, sy)
        return True

    def _seize(self, sx: float, sy: float) -> None:
        """떠 있는 캐릭터를 화면 (sx, sy) 에서 잡았다. 끌거나 뗄 때까지 그 자리에 멈춘다.
        넉넉한 판정이라 몸 밖을 눌렀을 수 있다: 끌면 손이 몸 위에 오게 잡은 자리를 몸 안으로 당긴다."""
        ox, oy = carry.screen_of(self.c, 0, 0)
        x, bottom = self._carry.at
        w, h = self._out_size()
        self._grab_off = (max(-w / 2, min(w / 2, x - sx)), max(0.0, min(h, bottom - sy)))
        self._held_at = (x - ox, bottom - oy)
        self._grabbed = self._out_press = True

    def _out_size(self) -> tuple[float, float]:
        """떠 있는 창에 지금 그려진 그림의 폭·높이."""
        img = self._out_image()
        if img is None:
            return self.w * self._k, self.height * self._k
        return img.width(), img.height()

    def _out_rect(self):
        """다시 잡히는 화면 네모 (left, top, right, bottom). 지금 못 잡는 때면 None."""
        pad = GRAB_OUT.get(self.mode)
        if self.mode == "끌림" and self._pad_from is not None:
            pad = 0  # 잡기 창이 누름을 쥐고 있다: 걷지 말고 몸만큼만 따라온다
        if pad is None or self._carry is None:
            return None
        w, h = self._out_size()
        x, y = self._carry.at
        dx, dy = (max(-GRAB_TRAIL, min(GRAB_TRAIL, p - q)) if pad else 0
                  for p, q in zip(self._out_prev, (x, y)))
        return (x - w / 2 - pad + min(0, dx), y - h - pad + min(0, dy),
                x + w / 2 + pad + max(0, dx),
                y + (0 if self.mode == "앉음" else pad) + max(0, dy))  # 앉은 창의 제목 줄은 안 가린다

    # 떠 있는 창·잡기 창에서 온 누름 (화면 좌표). 바 창에서 온 것은 앱이 catch·drag·put_down 으로 부른다
    def _pad_down(self, sx: float, sy: float) -> None:
        if self.mode in GRAB_OUT and self._carry is not None:
            self._pad_from = (sx, sy)
            self._seize(sx, sy)

    def _pad_move(self, sx: float, sy: float) -> None:
        if self._pad_from is None:
            return
        if self.mode != "끌림" and max(abs(sx - self._pad_from[0]), abs(sy - self._pad_from[1])) <= GRAB_SLOP:
            return
        ox, oy = carry.screen_of(self.c, 0, 0)
        self.drag(sx - ox, sy - oy)

    def _pad_up(self, _sx: float, _sy: float) -> None:
        if self._pad_from is None:
            return
        if self.mode == "끌림":
            self.put_down()
        else:
            self.tap_up()

    def drag(self, x: float | None, y: float | None) -> None:
        """끄는 중 (캔버스 좌표, 바 밖일 수 있다). 캐릭터는 떠 있는 창에 타서 화면 어디로든 따라온다."""
        if x is None or y is None or not self._grabbed or self.mode == "기절":
            return
        if self.mode != "끌림":
            # 끌기로 판정된 순간 곧바로 끌림 하나 (누를 때 받아 둔 누르기·꾹 누름은 버린다, 11-21 1모션)
            self._clear_yum()
            self._end_look()
            self._out_press = False
            self._squash_at = None
            self._toss = self._flight = self._perch = self._kapow = None  # 날거나 쉬던 것을 다시 잡았다
            self._pending = self._hold_show = self._hop_at = None
            self._taps = 0
            self._tap_motion = ""
            self._watch_armed = False
            self.mode = "끌림"
            self.held = False
            self.target = None
            self._ret = None
            self._walk_clip = None
            self._played = True
            self._shake.reset()
            self._stage = 0
            self._trail = []
            self._play("끌림", 3600, busy=True, restart=True)
        now = self.now()
        nx, bottom = x + self._grab_off[0], y + self._grab_off[1]
        self._set_stage(self._shake.feed(nx, bottom, now))
        self._trail = [p for p in self._trail if now - p[0] <= 0.15] + [(now, nx, bottom)]
        if abs(nx - self._held_at[0]) > 0.5:
            self._face(1 if nx > self._held_at[0] else -1)
        self._held_at = (nx, bottom)
        self.vy = 0.0
        if self._carry is None:
            self._lift_out()
        if self._carry is not None:
            try:
                self._carry.move(*carry.screen_of(self.c, nx, bottom))
            except tk.TclError:
                pass
        self._dirty = True

    def _set_stage(self, stage: int) -> None:
        """흔든 단계가 바뀌었을 때만 그림을 바꾼다 (끌림 · 어질 · 헤롱 · 기절)."""
        if stage == self._stage:
            return
        self._stage = stage
        self._play(STAGES[stage], 3600, busy=True, restart=True)
        self._dirty = True

    def _lift_out(self) -> None:
        """떠 있는 창을 만든다 (그림은 `_draw` 가 그 창에 그린다)."""
        try:
            k = CARRY_K
            w = int(self.max_w * WIDE_K * k) + 8
            h = int(self.height * k) + 12
            self._carry = carry.Carry(self.c, w, h, (w / 2, h - 4))
            self._carry.on_grip(self._pad_down, self._pad_move, self._pad_up)
            self._k = 1.0
        except tk.TclError:
            self._carry = None

    def _land(self) -> None:
        if self._carry is not None:
            self._carry.close()
        self._carry = None
        self._flight = None
        self._toss = None
        self._perch = None
        self._out_press = False
        self._pad_from = None
        self._k = 1.0
        self._squash_at = None
        self._dirty = True

    def _throw_velocity(self, now: float) -> tuple[float, float] | None:
        """놓기 직전 0.12초 동안 손이 움직인 빠르기. 세게 휙 놓았으면 (vx, vy), 아니면 None."""
        pts = [p for p in self._trail if now - p[0] <= 0.12]
        if len(pts) < 2 or pts[-1][0] - pts[0][0] < 0.015:
            return None
        dt = pts[-1][0] - pts[0][0]
        vx, vy = (pts[-1][1] - pts[0][1]) / dt, (pts[-1][2] - pts[0][2]) / dt
        if math.hypot(vx, vy) < THROW_SPEED:
            return None
        clamp = lambda v: max(-THROW_MAX, min(THROW_MAX, v))  # noqa: E731
        return clamp(vx), clamp(vy)

    def put_down(self) -> None:
        self._grabbed = False
        self._pad_from = None
        if self.mode != "끌림":
            return
        now = self.now()
        nx, bottom = self._held_at
        if self._carry is not None:
            self._out_prev = self._carry.at
        stage = self._shake.level(now)
        dizzy = stage > 0
        self._shake.reset()
        self._stage = 0
        throw = self._throw_velocity(now)
        self._trail = []
        on_bar = self._carry is None or carry.inside(self.c, nx, bottom - self.height / 2)
        if dizzy and not on_bar:
            # 바 밖에서 흔들다 놓았다: 떠 있는 창 그대로 그 자리에서 비틀대거나 뻗었다가 돌아간다
            self.target = None
            self._faint(STAGES[stage])
            return
        if throw is not None and not dizzy and self._carry is not None:
            self._start_toss(*throw)
            return
        if on_bar:
            # 바 위에 놓았다: 그 자리에 내려앉는다 (흔들렸으면 그 자리에서 기절, 사용량 막대 위면 먹기)
            self._land()
            cw, ch = self._area()
            lo, hi = self.w / 2, cw - self.w / 2
            self.x = min(max(nx, lo), hi) if hi > lo else nx
            self.y = min(max(bottom, float(self.height)), float(ch)) - self.y1
            if dizzy:
                self._faint(STAGES[stage])
            elif self.x < self.x0 - 2:
                self._eat()
            else:
                self._go_home()
            return
        # 바 밖에 놓았다: 창 제목 줄 위면 걸터앉고, 화면 위쪽이면 허우적대며 떨어지고,
        # 아니면 그 자리에서 제자리로 뛰어온다
        try:
            found = wins.title_bar_at(*carry.screen_of(self.c, nx, bottom))
        except Exception:  # noqa: BLE001
            found = None
        if found:
            self._sit(found)
            return
        if self._flail_drop():
            return
        self._return_home()

    def _flail_drop(self) -> bool:
        """화면 위쪽 높은 곳에 놓였다: 허우적대며 바(제자리)로 떨어진다. 떨어지면 참."""
        if self._carry is None:
            return False
        try:
            x, y = self._carry.at
            fx, floor = carry.screen_of(self.c, self.home_x, self.y1)
            box = wins.screen_box(self.c)
        except (tk.TclError, TypeError, ValueError):
            return False
        top, bottom = box[1], box[3]
        if floor - y < FLAIL_DROP or not top <= y <= top + (bottom - top) * FLAIL_TOP:
            return False
        fall = math.sqrt(2 * (floor - y) / GRAVITY)
        vx = max(-THROW_MAX, min(THROW_MAX, (fx - x) / max(0.1, fall)))
        self._start_toss(vx, 0.0, flail=True)
        return True

    def _return_home(self) -> None:
        """지금 자리에서 제자리로 뛰어간다. 떠 있는 창에 타 있으면 곧은 줄로(화면 위), 아니면 바 안에서."""
        self._toss = None
        self._perch = None
        if self._carry is None:
            self._go_home()
            return
        self.mode = "날기"
        self.target = None
        try:
            start = self._carry.at
            end = carry.screen_of(self.c, self.home_x, self.y1)
        except tk.TclError:
            self._land()
            self.mode = ""
            return
        self._flight = carry.Flight(start, end, self.now(), ease="in")
        if end[0] != start[0]:
            self._face(1 if end[0] > start[0] else -1)
        self._play("뛰기", 60, busy=True)  # 떠 있는 동안 뛴다 (그림이 없으면 걷기·서기를 빌린다)

    def _go_home(self) -> None:
        """놓인 자리에서 제자리로 뛰어간다. 처음엔 천천히 나중엔 빠르게, 시간은 `carry.return_time`."""
        self.mode = "복귀"
        self.busy = False
        self.until = 0
        self.target = None
        self._ret = (self.x, self.now(), carry.return_time(self.home_x - self.x))

    # -------------------------------------------------- 던지기 (중력·튕김)
    def _start_toss(self, vx: float, vy: float, flail: bool = False, drop: bool = False) -> None:
        """던졌다(`drop` 은 앉은 창에서 내려옴: 땅에 닿아도 헉헉 없이 돌아간다)."""
        if self._carry is None:
            self._go_home()
            return
        try:
            x, y = self._carry.at
            floor = carry.screen_of(self.c, self.home_x, self.y1)[1]
            box = wins.screen_box(self.c)
        except tk.TclError:
            self._land()
            self.mode = ""
            return
        try:  # 바 양 끝 (화면 x) · 바 윗변 (화면 y): 낮게 날다 바 끝에 부딪힌다
            cw, _ = self._area()
            bl, btop = carry.screen_of(self.c, 0, 0)
            bar = (bl, bl + cw, btop)
        except (tk.TclError, TypeError, ValueError):
            bar = None
        if y > floor + 2:  # 바보다 아래에서 던졌다 (바가 화면 위쪽): 화면 바닥까지 떨어진다
            floor = box[3]
        self.mode = "던짐"
        self.target = None
        now = self.now()
        pause = 0.0 if flail or drop else TOSS_PAUSE  # 던진 순간 그 자리에서 잠깐 멈칫 (허우적·내려옴은 바로 떨어진다)
        self._toss = {"x": x, "y": y, "vx": vx, "vy": vy, "t": now + pause, "start": now,
                      "floor": floor, "box": box, "bounces": 0, "bar": bar, "flail": flail,
                      "drop": drop}
        if vx:
            self._face(1 if vx > 0 else -1)
        self._play("허우적" if flail else "날아감", 3600, busy=True, restart=True)

    def _tossing(self, now: float) -> bool:
        t = self._toss
        if t is None or self._carry is None:
            self._return_home()
            return True
        if t["drop"]:
            return self._dropping(now)
        if now < t["t"]:  # 멈칫하는 중
            return True
        dt = min(0.06, max(0.0, now - t["t"])) * (1.0 if t["flail"] else TOSS_SLOW)
        t["t"] = now
        t["vy"] += GRAVITY * dt
        t["x"] += t["vx"] * dt
        t["y"] += t["vy"] * dt
        left, top, right, _ = t["box"]
        k = self._k
        half = self.max_w * k / 2
        # 벽·천장·바 끝에 부딪히면 튕기기만 한다. 그림은 날아감 그대로 (11-22: 꽈당으로 안 바꾼다)
        if t["x"] < left + half:
            t["x"], t["vx"] = left + half, abs(t["vx"]) * WALL_BOUNCE
            self._face(1)
        elif t["x"] > right - half:
            t["x"], t["vx"] = right - half, -abs(t["vx"]) * WALL_BOUNCE
            self._face(-1)
        if t["y"] - self.height * k < top:
            t["y"], t["vy"] = top + self.height * k, abs(t["vy"]) * 0.5
        self._bar_end_hit(t, half)
        settled = False
        if t["y"] >= t["floor"]:
            t["y"] = t["floor"]
            if t["vy"] > 260 and not t["flail"]:  # 바닥에 튕긴다 (허우적대며 떨어진 건 그대로 내려앉는다)
                t["vy"] = -t["vy"] * BOUNCE
                t["vx"] *= 0.75
                t["bounces"] += 1
            else:
                settled = True
        try:
            self._carry.move(t["x"], t["y"])
        except tk.TclError:
            pass
        if settled and t["flail"]:  # 화면 위쪽에서 허우적대며 떨어졌다: 땅에서 꽈당
            self._kapow_land(now)
        elif settled:  # 날아갔다 땅에 닿았다: 헉헉 숨 고르고 돌아간다
            self._pant(now)
        elif now - t["start"] > TOSS_MAX:
            self._return_home()
        return True

    def _dropping(self, now: float) -> bool:
        """앉은 창에서 내려오는 중: 곧게 떨어져 튕기지 않고 살짝 눌렸다 펴지며 바로 뛰어 돌아간다 (헉헉 없음)."""
        t = self._toss
        dt = min(0.06, max(0.0, now - t["t"]))
        t["t"] = now
        t["vy"] = min(DROP_MAX, t["vy"] + DROP_GRAVITY * dt)
        t["y"] = min(t["floor"], t["y"] + t["vy"] * dt)
        try:
            self._carry.move(t["x"], t["y"])
        except tk.TclError:
            pass
        if t["y"] >= t["floor"] or now - t["start"] > TOSS_MAX:
            if t["y"] >= t["floor"]:
                self._squash_at = now
            self._return_home()
        return True

    def _squashed(self) -> float:
        """땅에 닿아 눌린 몫 (0 이면 안 눌림)."""
        if self._squash_at is None:
            return 0.0
        p = (self.now() - self._squash_at) / SQUASH_SEC
        if p >= 1.0:
            self._squash_at = None
            return 0.0
        return SQUASH * math.sin(math.pi * max(0.0, p) ** 0.6)  # 빨리 눌리고 천천히 펴진다

    def _pant(self, now: float) -> None:
        """던져져 땅에 닿았다: 그 자리에서 헉헉 그림 하나로 `PANT_SEC` 숨을 고른 뒤 뛰어 돌아간다."""
        self._toss = None
        self.mode = "헉헉"
        self.target = None
        self._play("헉헉", PANT_SEC, busy=True, restart=True)
        self.until = now + PANT_SEC

    def _panting(self, now: float) -> bool:
        if now >= self.until:
            self.mode = ""
            self._return_home()
        return True

    def _kapow_land(self, now: float) -> None:
        """허우적대며 떨어져 땅에 닿았다: 꽈당 그림 하나로 누워 있다가(`KAPOW_LIE`) 일어나서 돌아간다."""
        self._toss = None
        self.mode = "꽈당"
        self.target = None
        if self.motion != "꽈당":
            self._play("꽈당", 3600, busy=True, restart=True)
        self.until = now + 3600
        self._kapow = {"rise_at": now + KAPOW_LIE}

    def _kapowing(self, now: float) -> bool:
        k = self._kapow
        if k is None:
            self.mode = ""
            self._return_home()
            return True
        if k["rise_at"] is not None:
            if now < k["rise_at"]:
                return False
            k["rise_at"] = None  # 일어난다: 꽈당 그림 끝의 일어나는 장면 (없으면 곧 돌아간다)
            n = pack.rise_steps(self.clip) if self.clip is not None else 0
            if n and len(self.frames) > n:
                self._rising = True
                self._refresh_frames()
                self.fi = len(self.frames) - n
                self.left_ms = self.frames[self.fi][1]
                self.until = now + sum(ms for _, ms in self.frames[-n:]) / 1000 + RISE_HOLD
            else:
                self.until = now + RISE_HOLD
            return True
        if now >= self.until:
            self._kapow = None
            self._rising = False
            self.mode = ""
            self._return_home()
        return True

    @staticmethod
    def _bar_end_hit(t: dict, half: float) -> float:
        """바 높이로 낮게 날다 바 밖에서 바 끝으로 들어오면 튕긴다. 부딪힌 빠르기 (안 부딪혔으면 0)."""
        bar = t.get("bar")
        px = t.get("px", t["x"])
        t["px"] = t["x"]
        if not bar:
            return 0.0
        bl, br, btop = bar
        if t["y"] <= btop + 2:
            return 0.0
        hit = 0.0
        if px <= bl - half < t["x"]:  # 왼쪽 밖에서 오른쪽으로 들어왔다
            hit = abs(t["vx"])
            t["x"], t["vx"] = bl - half, -abs(t["vx"]) * WALL_BOUNCE
        elif px >= br + half > t["x"]:
            hit = abs(t["vx"])
            t["x"], t["vx"] = br + half, abs(t["vx"]) * WALL_BOUNCE
        t["px"] = t["x"]
        return hit

    # -------------------------------------------------- 창 제목 줄에 앉기
    def _sit(self, found) -> None:
        hwnd, (l, t, r, b) = found
        try:
            sx = min(max(self._carry.at[0], l + wins.SIDE_IN), r - wins.SIDE_IN)
            self._carry.move(sx, t + 1)
        except (tk.TclError, AttributeError):
            self._return_home()
            return
        self.mode = "앉음"
        self.target = None
        self._perch = {"hwnd": hwnd, "rect": (l, t, r, b), "since": self.now()}
        self._play("앉기", 3.0, busy=True, restart=True)  # 앉기 그림이 없으면 인사(손 흔들며 앉음)를 빌린다

    def _hop_off(self) -> None:
        """앉은 창에서 내려온다: 엉덩이를 떼듯 살짝 들렸다 떨어진다 (눌렀을 때 · 오래 앉아 있었을 때)."""
        if self.mode == "앉음":
            self._start_toss(0.0, -math.sqrt(2 * DROP_GRAVITY * DROP_LIFT), drop=True)

    def _perching(self, now: float) -> bool:
        p = self._perch
        if p is None or self._carry is None:
            self._return_home()
            return True
        if self._ticks % PERCH_CHECK == 0:
            rect = wins.rect_of(p["hwnd"])
            if rect is None or max(abs(a - b) for a, b in zip(rect, p["rect"])) > 2:
                self._start_toss(0.0, 0.0, drop=True)  # 앉은 창이 움직이거나 닫혔다: 떨어진다
                return True
        if now - p["since"] > PERCH_SEC:
            self._hop_off()
            return True
        if now >= self.until:  # 앉아 있는 동안 내내 앉기 하나 (빌린 그림이어도 같은 것을 이어 둔다)
            self.until = now + 3.0
        return False

    # -------------------------------------------------- 냠냠 (사용량 막대 위에 놓음)
    def _eat(self) -> None:
        """사용량 막대 위에 놓였다: 먹기 그림 하나를 `EAT_SEC` 튼다. 먹기 칸이 비었으면 냠냠
        (서기 그림을 쭈그렸다 폈다 굽고 「냠」 글자를 띄운다)."""
        self.mode = "냠냠"
        self.target = None
        now = self.now()
        self._yum_next = None
        if pack.own(self.name, "먹기", self.root):
            self._play("먹기", EAT_SEC, busy=True, restart=True)
        else:
            self._yum_next = now
            frames = self._chew_frames()
            if frames:
                self._play_frames("냠냠", frames, EAT_SEC)
            else:
                self._play("서기", EAT_SEC, busy=True)
        self._eat_until = now + EAT_SEC

    def _chew_frames(self) -> list:
        """서기 한 장을 쭈그렸다 폈다 굽는다 (씹는 시늉)."""
        rest = pack.rest_clip(self.name, self.root)
        if rest is None:
            return []
        key = ("chew", rest.key, self._flip())
        if key not in self._cache:
            out = []
            try:
                from PIL import ImageTk

                raw = self._raw_for(rest, self._flip())[0]
                if raw:
                    baked, _ = pack.bake([raw[0][0]], "쭈그러짐", 3)
                    fitted = pack.fit_frames(baked, self.height, 1.0, int(self.max_w * WIDE_K))
                    out = [(ImageTk.PhotoImage(im, master=self.c), int(ms * 0.6)) for im, ms in fitted]
            except Exception:  # noqa: BLE001 — 꾸밈일 뿐이다
                out = []
            self._cache[key] = out
        return self._cache[key]

    def _float_texts(self, now: float) -> bool:
        """오르는 글자(「냠」·「♥」)를 올리고 다 된 것은 지운다. 띄울 「♥」가 남았으면 띄운다."""
        moved = bool(self._yum)
        for item, born in list(self._yum):
            if now - born > YUM_LIFE:
                self._drop_item(item)
                self._yum.remove((item, born))
            else:
                try:
                    self.c.move(item, 0, -0.8)
                except tk.TclError:
                    pass
        while self._hearts and now >= self._hearts[0]:
            self._hearts.pop(0)
            if self.motion == "하트" and self._carry is None:
                self._pop_text("♥", HEART_COLOR, now)
                moved = True
        return moved

    def _pop_text(self, text: str, color: str, now: float) -> None:
        try:
            top = self.y1 + self.y - self.height
            item = self.c.create_text(self.x + random.uniform(-self.w / 3, self.w / 3), top + 6,
                                      text=text, fill=color, font=("Malgun Gothic", 8, "bold"),
                                      tags=FX_TAG)
            self._yum.append((item, now))
        except tk.TclError:
            pass

    def _eating(self, now: float) -> bool:
        if now >= self._eat_until:  # 다 먹었다: 그대로 뛰어 돌아간다
            self._clear_yum()
            self.mode = ""
            self.vy += POKE_VY * 0.8
            if abs(self.x - self.home_x) > 2:
                self._go_home()
            else:
                self.busy = False
                self.until = 0
            return True
        if self._yum_next is not None and now >= self._yum_next:  # 먹기 그림이면 글자 없이
            self._yum_next = now + YUM_EVERY
            self._pop_text("냠", P.title, now)
        return True

    def _drop_item(self, item) -> None:
        try:
            self.c.delete(item)
        except tk.TclError:
            pass

    def _clear_yum(self) -> None:
        for item, _ in self._yum:
            self._drop_item(item)
        self._yum = []
        self._hearts = []

    # -------------------------------------------------- 휠 → 빙글
    def wheel(self, x: float | None, y: float | None, delta: int) -> None:
        if not self._hit(x, y) or self.mode not in ("", "복귀", "봄") or self.held:
            return
        now = self.now()
        self._watch_armed = False
        self._end_look()
        self._spins = [t for t in self._spins if now - t <= SPIN_WINDOW] + [now]
        if len(self._spins) >= SPIN_FAINT:  # 너무 돌렸다: 어지러워 비틀댄다 (기절은 흔들기 3단계 전용)
            self._spins = []
            self._faint("헤롱")
            return
        if self.motion == "빙글" and self.busy:
            self.until = min(now + 3.0, self.until + 0.5)
            return
        if pack.own(self.name, "빙글", self.root):  # 제 빙글 그림이 있으면 그것 (효과는 움직임.json 대로)
            self.mode = ""
            self.target = None
            self._ret = None
            self._then_home = abs(self.x - self.home_x) > 2
            self._play("빙글", SPIN_SEC, busy=True, restart=True)
            return
        frames = self._spin_frames(delta > 0)
        if not frames:
            return
        self.mode = ""
        self.target = None
        self._ret = None
        self._then_home = abs(self.x - self.home_x) > 2
        self._play_frames("빙글", frames, SPIN_SEC)

    def _spin_frames(self, ccw: bool) -> list:
        clip = self.clip or pack.rest_clip(self.name, self.root)
        if clip is None:
            return []
        key = ("spin", clip.key, self._flip(), ccw)
        if key not in self._cache:
            out = []
            try:
                from PIL import Image, ImageTk

                raw = self._raw_for(clip, self._flip())[0]
                if raw:
                    baked, _ = pack.bake([raw[0][0]], "빙글", 2)
                    baked = baked[:-1]  # 끝의 쉬는 장면은 빼고 계속 돈다
                    if ccw:
                        baked = [(im.transpose(Image.FLIP_LEFT_RIGHT), ms) for im, ms in baked]
                    fitted = pack.fit_frames(baked, self.height, 1.0, int(self.max_w * WIDE_K))
                    out = [(ImageTk.PhotoImage(im, master=self.c), ms) for im, ms in fitted]
            except Exception:  # noqa: BLE001
                out = []
            self._cache[key] = out
        return self._cache[key]

    def _play_frames(self, motion: str, frames: list, seconds: float) -> None:
        """팩 후보가 아닌 장면(빙글·냠냠, 지금 그림을 돌리거나 굽은 것)을 튼다."""
        self.clip = None
        self._once, self._laps, self._stop = False, 0, None
        self.motion = motion
        self.frames = list(frames)
        self.loop_from = 0
        self.fi = 0
        self._fade_n = 0
        self.left_ms = self.frames[0][1] if self.frames else 200
        if self.frames:
            self.w = self.frames[0][0].width()
        self.until = self.now() + seconds
        self.busy = True
        self._dirty = True

    # -------------------------------------------------- 커서 (쳐다보기 · 갸웃 · 간지럼)
    def _watch(self, now: float) -> None:
        """커서가 가까이 오면 한 번 정해 떠날 때까지 그것 하나 (11-21 1모션).
        가까이 WATCH_LOOK 머물러야 쳐다보기, 몸 위에 HOVER_SEC 머물면 갸웃으로 오른다.
        그 전에는 그 자리에 멈춰 선다(`_freeze`). 그사이 문지르면 간지럼으로 올라간다."""
        try:
            if self.pointer is not None:
                px, py = self.pointer()
            else:
                if not self.c.winfo_viewable():
                    return
                px, py = self.c.winfo_pointerxy()
            cx = self.c.winfo_rootx() + self.x
            cy = self.c.winfo_rooty() + self.y1 + self.y - self.height / 2
        except (tk.TclError, TypeError, ValueError):
            return
        if abs(px - cx) > WATCH_NEAR or abs(py - cy) > WATCH_NEAR:  # 커서가 갔다
            self._rub["x"] = None
            self._hover = None
            self._watch_armed = True
            if self._look is not None:
                self._end_look()
            return
        if not self._watch_armed:  # 방금 누르거나 끈 손이다 (한 번 떠났다 와야 본다)
            return
        look = self._look
        if look is None:
            # 지금 누르기 반응 같은 상호작용을 하는 중이면 끼어들지 않는다 (끝난 뒤에 본다)
            if self.mode != "" or self.held or (self.busy and self.motion in pack.INTERACT):
                return
            look = self._look = {"since": now, "pick": None}
            self._rub["x"] = None
            self._hover = None
        rubbed = self._rubbed(px, py, cx, cy, now)
        if look["pick"] == "간지럼":
            return
        if rubbed:  # 문질렀다: 간지럼으로 올라가 떠날 때까지 그대로
            self._pick_look("간지럼")
            return
        # 몸 위에 (조금 떨려도) HOVER_SEC 머물면 갸웃. 쳐다보기에서 한 단계 올라가는 것이라 1모션에 맞다
        tilt = self._hovering(px, py, cx, cy, now)
        if look["pick"] in (None, "쳐다보기") and tilt:
            self._pick_look("갸웃")
            return
        if look["pick"] is not None:
            if abs(px - cx) > 6:
                self._face(1 if px > cx else -1)  # 같은 그림을 커서 쪽으로 돌린다
            return
        self._freeze(now)
        if now - look["since"] >= WATCH_LOOK:  # 가까이(몸 위든 옆이든) 머물렀다: 쳐다보기
            if abs(px - cx) > 6:
                self._face(1 if px > cx else -1)
            self._pick_look("쳐다보기")

    def _freeze(self, now: float) -> None:
        """커서가 가까이 있는 동안 그 자리에 멈춰 선다. 그림은 지금 것 그대로, 새 그림·거닐기를 고르지 않는다.
        ★ 거닐던 것을 멈추지 않으면 커서에서 멀어져 WATCH_LOOK·HOVER_SEC 를 못 채운다 (v0.62 에서 깨짐)."""
        self.target = None
        self._walk_clip = None
        self._push_next = False
        self.until = max(self.until, now + 0.2)

    def _pick_look(self, motion: str) -> None:
        self._look["pick"] = motion
        self.mode = "봄"
        self.target = None
        self._ret = None
        self._walk_clip = None
        self._play(motion, 3600, busy=True, restart=True)

    def _end_look(self) -> None:
        """커서 상호작용을 접는다 (커서가 갔거나 다른 상호작용이 이겼다)."""
        was = self._look is not None and self._look.get("pick")
        self._look = None
        if self.mode == "봄":
            self.mode = ""
        if was and self.motion in LOOKS:
            self.busy = False
            self.until = 0

    def _hovering(self, px: float, py: float, cx: float, cy: float, now: float) -> bool:
        """커서가 몸 위에 HOVER_SEC 넘게 머물렀나 (처음 올린 자리에서 HOVER_STILL 안, 떨림은 봐준다)."""
        if abs(px - cx) > self.w / 2 + 2 or abs(py - cy) > self.height / 2 + 2:
            self._hover = None
            return False
        h = self._hover
        if h is None or abs(px - h[1]) > HOVER_STILL or abs(py - h[2]) > HOVER_STILL:
            self._hover = (now, px, py)
            return False
        if now - h[0] >= HOVER_SEC:
            self._hover = None
            return True
        return False

    def _rubbed(self, px: float, py: float, cx: float, cy: float, now: float) -> bool:
        """커서가 캐릭터 몸 위에서 좌우로 RUB_TURNS 번 넘게 오갔나 (단추 안 누르고 문지르기)."""
        r = self._rub
        if abs(px - cx) > self.w / 2 + 4 or abs(py - cy) > self.height / 2 + 4:
            r["x"] = None
            return False
        if r["x"] is None:
            r.update(x=px, dir=0, peak=px, turns=[])
            return False
        r["x"] = px
        if r["dir"] == 0:
            if abs(px - r["peak"]) >= RUB_SWING:
                r["dir"] = 1 if px > r["peak"] else -1
                r["peak"] = px
        elif (px - r["peak"]) * r["dir"] > 0:
            r["peak"] = px
        elif abs(px - r["peak"]) >= RUB_SWING:
            r["turns"].append(now)
            r["dir"] = -r["dir"]
            r["peak"] = px
        r["turns"] = [t for t in r["turns"] if now - t <= RUB_WINDOW]
        if len(r["turns"]) >= RUB_TURNS:
            r["turns"] = []
            return True
        return False

    # -------------------------------------------------- 자리비움 (PC 입력 없음)
    def set_away(self, away: bool, woke: bool = False) -> None:
        """`woke` 는 자리비움 중에 캐릭터를 눌러 돌아왔다 (화들짝 깬 뒤 반긴다)."""
        if away:
            if self.mode in ("기절", "끌림", "날기", "던짐", "꽈당", "헉헉", "앉음", "냠냠"):
                return  # 지금 손에 잡혀 있거나 뻗어 있거나 바 밖이다. 다음에 앱이 다시 알려 준다
            self._ret = None
            self._clear_yum()
            self._end_look()
            self.mode = "자리비움"
            self.held = False
            self.busy = False
            self.until = 0
            self.target = None
            return
        if self.mode != "자리비움":
            return
        self.mode = ""
        self.target = None
        if woke:  # 눌러서 깨웠다: 깸 하나 (반기기는 안 잇는다, 1모션)
            self._wake()
            return
        welcome = "점프" if pack.own(self.name, "점프", self.root) else "인사"
        self.vy += POKE_VY
        self._play(welcome, WELCOME_SEC, busy=True)

    # -------------------------------------------------- 사용량
    def set_mood(self, mood: str) -> None:
        if mood == self._mood:
            return
        self._mood = mood
        self._next_at = None
        self._walk_clip = None
        if self.mode or self._interacting():  # 상호작용 중이면 그 일을 마친 뒤 새 기분으로
            return
        self.target = None
        self.until = 0  # 지금 동작을 끊고 새 분위기로 바로 다시 고른다
        self.busy = False

    def _interacting(self) -> bool:
        """누르기 반응처럼 mode 없이 도는 상호작용 그림을 트는 중인가."""
        return ((self.busy and self.motion in pack.INTERACT) or self._pending is not None or self.held
                or self._hop_at is not None)

    def celebrate(self) -> None:
        if self.mode or self._interacting():
            return
        self.vy += POKE_VY * 1.3
        self.target = None
        self._next_at = None
        self._play("축하", 2.6, busy=True)

    # -------------------------------------------------- 그림
    def _raw_for(self, clip: pack.Clip, flip: bool, big: float = 1.0) -> tuple[list, int]:
        """후보 → ([(PIL RGBA, ms)], 되감을 자리), 바 높이에 맞춘 것 (굽기는 한 번만).
        `big` 은 떠 있는 창에 크게 태울 배수 (`_want_k`)."""
        key = ("raw", clip.key, flip, big)
        if key not in self._cache:
            from PIL import Image
            k = float(big or 1.0)
            width = int(self.max_w * k * (WIDE_K if clip.effect in (*WIDE_FX, "헤롱") else 1))
            try:
                raw, loop_from = pack.load_clip(clip, int(self.height * k), width)
                if self._halo:
                    raw = [(pack.halo(im), ms) for im, ms in raw]
            except Exception:  # 깨진 그림 하나 때문에 위젯이 죽으면 안 된다
                raw, loop_from = [], 0
            if flip:
                raw = [(im.transpose(Image.FLIP_LEFT_RIGHT), ms) for im, ms in raw]
            self._cache[key] = (raw, loop_from)
        return self._cache[key]

    def _frames_for(self, clip: pack.Clip, flip: bool, solid: bool = False,
                    big: float = 1.0) -> tuple[list, int]:
        """후보 → ([(PhotoImage, ms)], 되감을 자리). `solid` 는 떠 있는 창에 태울 그림(알파 반 자름)."""
        key = (clip.key, flip, solid, big)
        if key not in self._cache:
            from PIL import ImageTk
            raw, loop_from = self._raw_for(clip, flip, big)
            self._cache[key] = ([(ImageTk.PhotoImage(carry.solid(im) if solid else im, master=self.c), ms)
                                 for im, ms in raw], loop_from)
        return self._cache[key]

    def _flip(self) -> bool:
        return (self.dir > 0) != self.right

    def _refresh_frames(self) -> None:
        if self.clip:
            self.frames, self.loop_from = self._frames_for(self.clip, self._flip())
            if self.frames:
                self.w = self.frames[0][0].width()
            if self.loop_from >= len(self.frames):
                self.loop_from = 0
            # 꽈당의 일어나는 장면은 일어날 때까지 안 튼다. 한 번만 틀 것·다 일어난 것은 마지막 장면에 멈춘다
            rise = pack.rise_steps(self.clip) if self.motion == "꽈당" else 0
            self._cut = rise if rise < len(self.frames) - self.loop_from and not self._rising else 0
            if self._once or self._rising:
                self.loop_from = max(0, len(self.frames) - 1)
            if self._fade_n:  # 겹침 장면을 걷어 낸다 (돌아서는 등). 자리는 그만큼 당긴다
                self.fi = max(0, self.fi - self._fade_n)
                self._fade_n = 0

    def _fade(self, old_clip: pack.Clip, old_fi: int) -> None:
        """지금 그림에서 새 그림으로 부드럽게 바뀌게 장면 몇 장을 앞에 붙인다(평소 그림만).
        옛 그림이 옅어진 뒤 새 그림이 짙어진다. ★ 두 그림을 한 장에 겹쳐 섞지 않는다: 섞으면 옛 그림
        윤곽이 새 그림 위에 비쳐 잔상으로 보인다(11-21 사용자)."""
        if self._carry is not None or not self.frames:
            return
        try:
            from PIL import Image, ImageTk

            old = self._raw_for(old_clip, self._flip())[0]
            new = self._raw_for(self.clip, self._flip())[0]
            if not old or not new:
                return
            a, b = old[old_fi % len(old)][0], new[0][0]
            w, h = max(a.width, b.width), max(a.height, b.height)

            def on_board(im):
                board = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                board.paste(im, ((w - im.width) // 2, h - im.height))
                return board

            def faint(im, t):
                out = im.copy()
                out.putalpha(im.getchannel("A").point(lambda v: int(v * t)))
                return out

            a, b = on_board(a), on_board(b)
            mixed = [(ImageTk.PhotoImage(faint(a if i < FADE_OUT else b, t), master=self.c), FADE_MS)
                     for i, t in enumerate(FADE)]
        except Exception:  # noqa: BLE001 — 꾸밈일 뿐이다
            return
        self.frames = mixed + list(self.frames)
        self.loop_from += len(mixed)
        self._fade_n = len(mixed)

    def _avoid(self, motion: str) -> list:
        """최근에 튼 후보들 (피할 것). 후보가 n 개면 최근 n//2 개(적어도 하나는 남긴다)."""
        n = len(pack.candidates(self.name, motion, self.root))
        keep = max(0, min(n - 1, n // 2))
        return self._recent.get(motion, [])[-keep:] if keep else []

    def _play(self, motion: str, seconds: float | None = None, busy: bool = False,
              restart: bool = False, once: bool = False) -> None:
        # 상호작용은 빌린 그림이어도 늘 같은 것 (누를 때마다 다른 그림이 나오지 않게)
        clip = pack.pick_clip(self.name, motion, self.root, avoid=self._avoid(motion),
                              stable=motion in pack.INTERACT)
        if clip is None:
            return
        self._play_clip(motion, clip, seconds, busy, restart, once=once)

    def _play_clip(self, motion: str, clip: pack.Clip, seconds: float | None = None,
                   busy: bool = False, restart: bool = False, fade: bool = False,
                   once: bool = False) -> None:
        """`once` 면 한 번만 틀고 마지막 장면에 멈춘다 (되감지 않는다)."""
        if clip != self.clip or motion != self.motion or restart:
            self._once, self._rising = once, False
            self._laps, self._stop = 0, None
            old_clip = self.clip
            old_fi = self.fi - self._fade_n
            self.clip, self.motion = clip, motion
            hist = self._recent.setdefault(motion, [])
            hist.append(clip.key)
            del hist[:-pack.MAX_PER_MOTION]
            self._fade_n = 0
            self._refresh_frames()
            self.fi = 0
            if fade and old_fi >= 0 and old_clip is not None and old_clip.key != clip.key:
                self._fade(old_clip, old_fi)
            self.left_ms = self.frames[0][1] if self.frames else 200
        if seconds is None:
            seconds = max(EVENT_MIN, min(EVENT_MAX, self._cycle() or 1.6))
        self.until = self.now() + seconds
        self.busy = busy
        self._dirty = True

    def _cycle(self) -> float:
        """지금 그림 한 바퀴(초). 한 장짜리면 0. 겹침 장면·안 트는 끝 장면(`_cut`)은 빼고 센다."""
        real = self.frames[self._fade_n:len(self.frames) - self._cut]
        return sum(ms for _, ms in real) / 1000 if len(real) > 1 else 0.0

    def _show(self, motion: str, clip: pack.Clip | None = None, fade: bool = True, hold: bool = True) -> None:
        """평소 그림 하나를 두 바퀴쯤(`laps_of`) 틀고, `hold` 면 잦아든 장면에 멈춰 잠깐 쉰다."""
        if clip is None:
            clip = pack.pick_clip(self.name, motion, self.root, avoid=self._avoid(motion))
        if clip is None:
            return
        self._play_clip(motion, clip, 1.0, busy=True, restart=True, fade=fade)
        hold = hold and self._mood != "허둥"
        cyc = self._cycle()
        sec = STILL_SEC
        if cyc > 0:
            self._laps = laps_of(cyc)
            sec = self._laps * cyc
            real = self.frames[self._fade_n:]
            # 안 쉬면 마지막 장면에서 끝낸다 (넘어가는 틱에 첫 장면이 비치지 않게)
            self._stop = self._rest_at(clip) if hold else len(real) - 1
            if self._stop < len(real) - 1:
                sec += sum(ms for _, ms in real[:self._stop]) / 1000
        if hold:
            sec += random.uniform(HOLD_MIN, HOLD_MAX)
        self.until = self.now() + sec + self._fade_n * FADE_MS / 1000 - 0.001

    def _rest_at(self, clip: pack.Clip) -> int:
        """다 돌고 멈출 장면 번호. 구운 효과는 바로 선 장면(`REST_FX`), 움직이는 그림은 마지막과 첫 장면 가운데
        앞뒤와 차이가 작고 오래 보이는 쪽. 끝에서 처음으로 크게 튀는 그림은 되감지 않고 마지막 장면."""
        key = ("rest", clip.key)
        if key not in self._cache:
            raw, loop_from = self._raw_for(clip, self._flip())
            last = len(raw) - 1
            at = last
            if last > 0 and loop_from == 0 and clip.effect != "빙글":
                if self._baked(clip):
                    at = REST_FX.get(clip.effect, 0)
                else:
                    gap = [_differ(raw[i][0], raw[(i + 1) % len(raw)][0]) for i in range(len(raw))]
                    calm_last = (gap[last - 1] + gap[last]) / raw[last][1]
                    calm_first = (gap[last] + gap[0]) / raw[0][1]
                    if calm_first < calm_last and gap[last] <= max(gap[:last]):
                        at = 0
            self._cache[key] = min(at, last)
        return self._cache[key]

    def _baked(self, clip: pack.Clip) -> bool:
        """효과를 구워 움직이는 고정 그림(또는 이어 붙이기)인가. 움직이는 그림 파일이면 거짓."""
        key = ("baked", clip.key)
        if key not in self._cache:
            still = True
            if len(clip.files) == 1:
                try:
                    from PIL import Image
                    with Image.open(clip.files[0]) as im:
                        still = getattr(im, "n_frames", 1) < 2
                except Exception:  # noqa: BLE001 (깨진 그림은 고정 그림으로 친다)
                    pass
            self._cache[key] = still
        return self._cache[key]

    def _stand(self, fade: bool = True, hold: bool = True) -> None:
        """쉬는 자리의 서기 하나 (늘 같은 것). 오류일 때 · 상호작용 직후 · 거닐러 나가 잠깐 설 때."""
        self._settle = False
        rest = pack.rest_clip(self.name, self.root)
        if rest is None:
            return
        if self._idled[-1:] != [rest.key]:  # 바로 다음에 같은 그림이 또 나오지 않게
            self._idled.append(rest.key)
        self._show("서기", rest, fade, hold)

    def _idle(self) -> None:
        """평소 그림 하나: 서기·딴짓 후보를 한데 섞어 최근에 나온 절반은 피해 고른다."""
        pool = [(m, c) for m in IDLE for c in pack.candidates(self.name, m, self.root)]
        if not pool:
            self._stand()  # 서기도 딴짓도 없다: 빌린 그림
            return
        keep = min(len(pool) - 1, len(pool) // 2)
        self._idled = self._idled[-keep:] if keep else []
        motion, clip = random.choice([(m, c) for m, c in pool if c.key not in self._idled])
        self._idled.append(clip.key)
        self._show(motion, clip)

    def _style(self) -> tuple:
        return STYLE.get(self._mood, STYLE["여유"])

    def _face(self, d: int) -> None:
        if d and d != self.dir:
            self.dir = d
            self._refresh_frames()

    def _hit(self, x, y) -> bool:
        if x is None or y is None or self._carry is not None:
            return False
        bottom = self.y1 + self.y
        pad = GRAB_BAR if self.mode == "복귀" else 2  # 뛰어 돌아가는 동안은 넉넉하게
        return (abs(x - self.x) <= self.w / 2 + pad
                and bottom - self.height - pad <= y <= bottom + pad)

    def _area(self) -> tuple[float, float]:
        """끌어서 갈 수 있는 곳 = 바 캔버스 전체 (캐릭터가 통째로 안에 남게 가둔다)."""
        try:
            w, h = self.c.winfo_width(), self.c.winfo_height()
            if w <= 1:
                w, h = int(float(self.c.cget("width"))), int(float(self.c.cget("height")))
            return float(w), float(h)
        except (tk.TclError, ValueError):
            return self.x1, self.y1

    # -------------------------------------------------- 움직임
    def _bounds(self) -> tuple[float, float]:
        return self.x0 + self.w / 2, self.x1 - self.w / 2

    def _choose(self, now: float) -> None:
        lo, hi = self._bounds()
        if self._then_home and not self.mode:  # 냠냠·빙글이 끝났다: 뛰어 돌아간다
            self._then_home = False
            if abs(self.x - self.home_x) > 2:
                self._go_home()
                return
        if self.mode == "복귀":  # 돌아가다 눌려 멈췄다: 그 자리에서 다시 뛴다
            if abs(self.x - self.home_x) > 2:
                self._go_home()
            else:
                self.mode = ""
            return
        if self.mode == "자리비움" or self._mood in ("잠", "오류"):
            if abs(self.x - self.home_x) > 2:
                self.target = self.home_x
            elif self.mode == "자리비움":
                self._play("자리비움", 3.0)
            elif self._mood == "잠":
                self._play("잠", 3.0)
            else:
                self._stand()
            return
        if self._mood == "허둥" and hi > lo:  # 허둥댈 땐 쉬지 않고 오간다
            self.target = random.uniform(lo, hi)
            return
        if abs(self.x - self.home_x) > 2:
            self.target = self.home_x  # 거닐러 나갔거나 멈춰 섰던 자리에서 집으로 돌아온다
            return
        if self._next_at is None:
            self._next_at = now + random.uniform(*self._style()[0])
        if now >= self._next_at:
            self._next_at = None  # 이 볼거리가 끝나고 돌아오면 새로 센다
            self._show_off(lo, hi)
        elif self._settle:
            self._stand()
        else:
            self._idle()

    def _show_off(self, lo: float, hi: float) -> None:
        """볼거리 하나 (인사 · 점프 · 거닐기). 끝나면 `_choose` 가 집의 평소 그림으로 돌린다."""
        odds = {m: k for m, k in self._style()[2].items()
                if (hi > lo if m == "거닐기" else pack.own(self.name, m, self.root))}
        if not odds:
            self._idle()
            return
        pick = random.choices(list(odds), list(odds.values()))[0]
        if pick != "거닐기":
            self._show(pick)
            return
        self._walk_clip = pack.pick_clip(self.name, "걷기", self.root, avoid=self._avoid("걷기"))
        self._push_next = random.random() < PUSH_P  # 왼쪽 끝 사용량 막대까지 가서 밀어 본다
        self.target = lo if self._push_next else random.uniform(lo, hi)

    def _walk_motion(self) -> str:
        """걸어 움직일 때 틀 동작. 돌아갈 때·허둥댈 때는 뛰기(그림이 없으면 pack 이 걷기·서기를 빌린다)."""
        if self.mode == "복귀":
            return "뛰기"
        if self._mood == "허둥":
            if pack.own(self.name, "뛰기", self.root):
                return "뛰기"
            return "허둥" if pack.own(self.name, "허둥", self.root) else "걷기"
        return "걷기"

    def _walk_speed(self) -> float:
        if self._mood == "허둥":
            return HURRY
        return self._style()[1]

    def _resting(self) -> bool:
        """평소 그림이 정한 바퀴를 다 돌고 멈출 장면에 와 있나."""
        if self._stop is None or self.fi - self._fade_n != self._stop:
            return False
        return self._laps <= (1 if self.fi == len(self.frames) - 1 else 0)

    def _advance(self, ms: float) -> bool:
        if len(self.frames) < 2:
            return False
        self.left_ms -= ms
        moved = False
        end = len(self.frames) - self._cut
        if end <= self.loop_from:
            end = len(self.frames)
        while self.left_ms <= 0:
            if self._resting():  # 평소 그림이 다 돌았다: 이 장면에 멈춰 쉰다
                self.left_ms = 0.0
                return moved
            if self.fi == len(self.frames) - 1 and self.loop_from == self.fi:  # 마지막 장면에 멈춘다
                self.left_ms = 0.0
                return moved
            self.fi += 1
            if self.fi >= end:
                self.fi = self.loop_from if self.loop_from < len(self.frames) else 0
                self._laps = max(0, self._laps - 1)
            self.left_ms += self.frames[self.fi][1]
            moved = True
        return moved

    def _faint(self, motion: str = "기절") -> None:
        """흔들려 어지러운 채로 놓였다(휠을 너무 돌렸다): 그 자리에서. 기절은 `FAINT_SEC`, 어질·헤롱은
        `DIZZY_SEC` 제자리에서 비틀댄 뒤 뛰어 돌아간다. 넘어지지 않는다(11-22).
        잡혀 있던 그림 그대로 이어 간다 (같은 그림을 처음부터 다시 틀지 않는다)."""
        self.mode = "기절"
        self.held = False
        self.target = None
        self._ret = None
        self._clear_yum()
        self._end_look()
        self._pending = self._hold_show = self._hop_at = None
        if motion != "기절":
            self._play(motion, DIZZY_SEC.get(motion, 1.0), busy=True)
            return
        self._play("기절", FAINT_SEC, busy=True, restart=self.motion != "기절")

    def step(self, now: float | None = None) -> bool:
        """한 틱. 그릴 게 바뀌었으면 참. 앱은 `_tick` 으로 40ms 마다, 시험은 직접 부른다."""
        now = self.now() if now is None else now
        if self._carry is None:
            return self._step(now)
        self._out_prev = self._carry.at
        self._ease_size(now - self._last)
        dirty = self._step(now)
        if self._carry is not None:
            self._carry.cover(self._out_rect())  # 잡기 창을 새 자리로 (잡을 수 없는 때면 걷는다)
        return dirty

    def _want_k(self) -> float:
        """떠 있는 창에서 지금 있어야 할 크기 배수: 끌 때만 크고 나머지는 바 안에 선 크기 (12-16 사용자)."""
        return CARRY_K if self.mode == "끌림" else 1.0

    def _ease_size(self, dt: float) -> None:
        want = self._want_k()
        if self._k != want:
            move = SIZE_RATE * max(0.0, dt)
            self._k = min(want, self._k + move) if self._k < want else max(want, self._k - move)
            self._dirty = True

    def _wait_held(self, dt: float) -> bool:
        """바 밖에서 눌린 채 아직 안 끌었다: 그 자리에 멈춰 기다린다 (하던 일의 때를 그만큼 미룬다)."""
        if not carry.button_down():
            self.tap_up()  # 뗀 것을 못 받았다
            return False
        self.until += dt
        if self._toss is not None:
            self._toss["t"] += dt
            self._toss["start"] += dt
        if self._flight is not None:
            self._flight.t0 += dt
        if self._kapow is not None and self._kapow["rise_at"] is not None:
            self._kapow["rise_at"] += dt
        return True

    def _step(self, now: float) -> bool:
        dt = (now - self._last) * 1000
        self._last = now
        self._ticks += 1
        if self.mode or self._interacting():  # 상호작용이 끝나면 첫 서기로 쉬고 볼거리는 새로 센다
            self._next_at = None
            self._settle = True
        dirty = self._advance(dt * self._pace)
        if self._out_press and self._wait_held(dt / 1000):
            return dirty
        if self.mode == "끌림" and self._carry is not None and not carry.button_down():
            self.put_down()  # 놓은 것을 앱이 못 받았다 (창 전환 등). 떠 있는 채로 남지 않게
        if self.mode == "끌림":  # 흔들기를 멈추면 단계가 천천히 내려온다 (헤롱 → 어질 → 끌림)
            before = self._stage
            self._set_stage(self._shake.level(now))
            dirty = dirty or before != self._stage
        if self._pending is not None and not self.held and not carry.button_down():
            self.tap_up()  # 뗀 것을 앱이 못 알렸다 (시험·창 전환). 받아 둔 누르기를 이제 정한다
        dirty = self._hop_settle(now) or self._hold_settle(now) or dirty
        self._pace = 1.0
        if self.mode == "날기":
            if self._flight is not None:  # 뛰어 오는 동안 점점 빨리 발을 놀린다
                self._pace = 0.6 + 1.0 * self._flight.progress(now)
            return self._fly(now)
        if self.mode == "던짐":
            return self._tossing(now)
        if self.mode == "앉음":
            return self._perching(now) or dirty
        if self.mode == "꽈당":
            return self._kapowing(now) or dirty
        if self.mode == "헉헉":
            return self._panting(now) or dirty
        if self.mode == "기절" and self._carry is not None:  # 바 밖에서 뻗어 있다
            if now >= self.until:
                self.mode = ""
                self._return_home()
            return True
        if self._yum or self._hearts:
            dirty = self._float_texts(now) or dirty
        if self.mode == "냠냠":
            dirty = self._eating(now) or dirty
        if self.mode != "끌림" and (abs(self.y) > 0.05 or abs(self.vy) > 0.05):
            self.vy = (self.vy - self.y * SPRING_K) * SPRING_DAMP
            self.y = max(self.y + self.vy, -(self.y1 - self.y0) * 0.35)
            if abs(self.y) <= 0.05 and abs(self.vy) <= 0.05:
                self.y = self.vy = 0.0
            dirty = True
        speed = self._walk_speed()
        if self.mode == "기절":
            if now >= self.until:  # 깨어난다. 놓인 자리가 제자리가 아니면 뛰어 돌아간다
                self.mode = ""  # 다른 그림(놀람 등)을 끼우지 않고 곧장 돌아가거나 평소로
                if abs(self.x - self.home_x) > 2:
                    self._go_home()
                else:
                    self.busy = False
                    self.until = 0
                dirty = True
        elif self.mode == "포기":
            if now >= self.until:  # 다시 기운을 차린다 (쌓인 짜증도 비운다)
                self.mode = ""
                self._annoy.reset()
                self.busy = False
                self.until = 0
                dirty = True
        elif self.mode in ("끌림", "냠냠") or self.held:
            pass
        elif self.mode == "복귀" and self._ret is not None and not self.busy:
            # 제자리로 뛰어간다: 처음엔 천천히 나중엔 빠르게 (바 밖에서 놓았을 때와 같은 셈)
            x0, t0, dur = self._ret
            if self._pending is not None:  # 눌려 있다: 잡히거나 뗄 때까지 멈춘다
                t0 += dt / 1000
                self._ret = (x0, t0, dur)
            p = min(1.0, max(0.0, (now - t0) / dur))
            self._pace = 0.6 + 1.0 * p
            d = self.home_x - self.x
            if abs(d) > 0.5:
                self._face(1 if d > 0 else -1)
            if self.motion != "뛰기":
                self._play("뛰기", 60)
            self.x = x0 + (self.home_x - x0) * carry.ease_in(p)
            if p >= 1.0:
                self.x = self.home_x
                self._ret = None
                self.mode = ""
                self.until = 0
            dirty = True
        elif self.target is not None and not self.busy:
            d = self.target - self.x
            if abs(d) <= speed:
                self.x, self.target = self.target, None
                self.until = 0
                if self.mode == "복귀":
                    self.mode = ""
                # 사용량 막대 끝에 닿았다: 민다 (가다가 다른 일로 끊겼다 다른 곳에 닿은 것은 아님)
                if self._push_next and not self.mode and abs(self.x - self._bounds()[0]) < 1:
                    self._face(-1)
                    self._play("밀기", PUSH_SEC, busy=True)
                elif abs(self.x - self.home_x) <= 2:
                    self._walk_clip = None
                elif not self.mode and self._mood in STYLE:  # 나간 자리에서 잠깐 섰다가 돌아온다
                    self._stand(hold=False)
                self._push_next = False
            else:
                self._face(1 if d > 0 else -1)
                walk = self._walk_motion()
                if walk == "걷기" and self._walk_clip is not None:
                    if self.clip != self._walk_clip:
                        self._play_clip("걷기", self._walk_clip, 60)
                elif self.motion != walk:
                    self._play(walk, 60)
                self.x += speed if d > 0 else -speed
            dirty = True
        elif now >= self.until and self.mode != "봄":
            self.busy = False
            self._choose(now)
            dirty = True
        if self.mode in ("", "봄") and not self.held and self._pending is None:
            before = self.motion
            self._watch(now)  # 커서 자리 읽기는 가볍다 (쓰다듬기를 놓치지 않게 틱마다)
            dirty = dirty or before != self.motion
        return dirty

    def _fly(self, now: float) -> bool:
        """날아오는 중 한 틱. 다 오면 바에 내려앉아 폴짝."""
        done = True
        if self._flight is not None and self._carry is not None:
            x, y, done = self._flight.at(now)
            self._carry.move(x, y)
        if done:  # 살며시 내려앉는다 (튀지 않게)
            self._land()
            self.mode = ""
            self.x, self.y, self.vy = self.home_x, 0.0, 0.0
            self._stand(fade=False)
        return True

    def _tick(self, gen: int) -> None:
        if gen != self._gen or not self.c.winfo_exists():
            return
        if self.step() or self._dirty or not self._items:
            self._dirty = False
            self._draw()
        self.c.after(TICK_MS, lambda: self._tick(gen))

    def _draw(self) -> None:
        if not self.frames:
            return
        if self._carry is not None:
            self._draw_carried()
            return
        img = self.frames[self.fi % len(self.frames)][0]
        x, y = self.x, self.y1 + self.y + (2 if self.held else 0)
        views = [(self.c, 0, 0, False)]
        if self.mirror is not None:
            try:
                dx = self.mirror.winfo_rootx() - self.c.winfo_rootx()
                dy = self.mirror.winfo_rooty() - self.c.winfo_rooty()
                views.append((self.mirror, dx, dy, True))
            except tk.TclError:
                pass
        for canvas, dx, dy, under in views:
            try:
                item = self._items.get(canvas)
                if item is None or not canvas.type(item):
                    item = canvas.create_image(x - dx, y - dy, image=img, anchor="s", tags=TAG)
                    self._items[canvas] = item
                else:
                    canvas.itemconfigure(item, image=img)
                    canvas.coords(item, x - dx, y - dy)
                canvas.itemconfigure(item, state="normal")
                if under:
                    canvas.tag_lower(item)  # 알림 칸에서는 글자 아래에 깐다
                else:
                    canvas.tag_raise(item)
                    canvas.tag_raise(FX_TAG)  # 오르는 글자(「냠」·「♥」)는 그림 위에
            except tk.TclError:
                pass

    def _out_image(self):
        """떠 있는 창에 그릴 그림 한 장. 크기가 바뀌는 사이는 그 장면만 그때그때 줄이거나 키운다."""
        if not self.clip:
            return None
        want, flip = self._want_k(), self._flip()
        frames, _ = self._frames_for(self.clip, flip, solid=True, big=want)
        if not frames:
            return None
        i = self.fi % len(frames)
        low = self._squashed()
        if abs(self._k - want) < 0.01 and low < 0.01:
            return frames[i][0]
        key = (self.clip.key, flip, want, i, round(self._k, 2), round(low, 2))
        if self._mid[0] != key:
            from PIL import Image, ImageTk
            im = self._raw_for(self.clip, flip, want)[0][i][0]
            k = self._k / want
            size = max(1, round(im.width * k * (1 + low * 0.6))), max(1, round(im.height * k * (1 - low)))
            self._mid = (key, ImageTk.PhotoImage(carry.solid(im.resize(size, Image.LANCZOS)), master=self.c))
        return self._mid[1]

    def _draw_carried(self) -> None:
        """떠 있는 창에 그린다. 바 안 제자리(본체·알림 칸)는 비운다."""
        for canvas, item in list(self._items.items()):
            try:
                canvas.itemconfigure(item, state="hidden")
            except tk.TclError:
                pass
        cv = self._carry.canvas
        img = self._out_image()
        if img is None:
            return
        try:
            if not cv.find_withtag(TAG):
                cv.create_image(self._carry.ax, self._carry.ay, image=img, anchor="s", tags=TAG)
            else:
                cv.itemconfigure(TAG, image=img)
        except tk.TclError:
            pass
