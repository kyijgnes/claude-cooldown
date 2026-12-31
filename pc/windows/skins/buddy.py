"""
바 캐릭터: 클로디 자리에 사용자가 고른 캐릭터 **한 명**을 세운다.

그림은 `cooldown_pack`(사용자 PC 의 `~/.claude_cooldown_pack/<캐릭터>/<동작>/`), 고른 한 명은
`cooldown_pack.standing()`. 클로디(`claudi.py`)와 같은 약속(`home`·`start`·`react`·`hold`·`let_go`·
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
  ★ 누른 순간부터 `MORPH_HOLD`(5초) 안 움직이고 누르고 있으면 펑 하고 작은 공룡이 된 뒤(`MORPH_OPEN`) 앱이 바를
  공룡 점프 판으로 바꾼다(`on_morph`, 12-18 사용자: 마구 누르기는 너무 많이 눌러야 한다). 마지막
  `MORPH_SHAKE_SEC` 동안 점점 세게 떤다. 떼거나 끌면 접힌다. 변신에 쓴 누르기는 뗄 때 앱이 버린다(`morph_press`).
  ★ 놀이에서 차림을 입고 있으면 꾹(`TUNE.STRIP_HOLD`) 누를 때 벗고 그 누르기는 끝난다(12-27 사용자: 벗기 단추 없이).
  맨몸일 때 꾹 누르기는 위 그대로다.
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
  움직이거나 닫히면 떨어져(중력) 돌아오고, 누르거나 `PERCH_SEC` 지나면 내려온다. 엎드린 몸이 있는 인형은 엎드려 쉬다
  자고 `fine.REST_SEC` 뒤에 내려온다(12-31 사용자, `Hands.resting`). 창이 가려지거나 전체 화면이 떠도 허공에 안 남는다.
  내려올 때는 던진 것과 달리 부드럽다(12-16 사용자: 너무 과하게 튄다): 날아감 그림으로(앉은 채 떨어지지 않게), 눌렀을 때만 엉덩이를 떼듯
  살짝 들렸다가(`DROP_LIFT`) `DROP_MAX` 안의 빠르기로 떨어지고, 튕기지 않고 살짝 눌렸다 펴지며 바로 뛰어 돌아간다.
- 먹기: 바 안 사용량 막대 위(캐릭터 칸 왼쪽)에 놓으면 먹기 그림을 `EAT_SEC` 틀고 뛰어 돌아간다(11-22).
  먹기 칸이 비었을 때만 냠냠: 서기 그림을 쭈그렸다 폈다 굽어 씹는다.
- 휠 굴리기: 빙글(굴린 쪽으로, 빙글 그림이 없으면 지금 그림을 돌려 굽는다). `SPIN_WINDOW` 안에 `SPIN_FAINT` 번이면 헤롱.
- 커서(`_watch`): 커서가 가까이(`WATCH_NEAR`) `WATCH_LOOK` 머물러야 쳐다보기(11-22: 지나가는 커서에는 안 본다).
  몸 위에 (조금 떨려도) `HOVER_SEC` 머물면 쳐다보기에서 갸웃으로 오른다. 그 전에는 그 자리에 멈춰 선다
  (거닐던 것도 멈춤, 그림은 지금 것 그대로. 안 멈추면 커서에서 멀어져 못 채운다, v0.62 고침).
  오른 뒤에는 커서가 떠날 때까지 그것 하나. 그사이 몸 위를 좌우로 문지르면(`RUB_TURNS`) 간지럼으로 올라가 그대로.
  누르거나 끈 뒤에는 커서가 한 번 떠났다 와야 다시 본다(누른 손이 곧 커서라 놀람 뒤에 바로 섞이지 않게).
- 하트: 가운데 단추 · 밀기: 거닐다 왼쪽 끝(사용량 막대)에 닿으면 가끔(`PUSH_P`) · 깸: 잠·자리비움 중에 누름 ·
  허우적: 화면 위쪽(`FLAIL_TOP`)에 놓으면 허우적대며 바로 떨어지고, 닿으면 꽈당. 칸이 비면 `pack.FALLBACK`.
- 놓는 자리는 던지기 > 바 위(어지러움 > 먹기 > 복귀) > 창 제목 줄 > 허우적 > 날아 돌아옴.
  누르기는 깸 > 포기 > 짜증·화남 > 깡충 > 놀람.
- 움직이는 그림은 파일에 든 장면 길이 그대로 넘긴다(`pack.read_frames`). 틱(`TICK_MS`)이 장면보다 길면
  사이 장면을 건너뛸 뿐 시간은 맞는다(`_advance`).
- 공룡알(12-18 사용자: 캐릭터 팩에서도 공룡 점프로 이어지게): 흔들어 기절하면(포기로는 안 나온다)
  `EGG_AFTER` 뒤 캐릭터 곁(넓은 쪽)에 알이 굴러 나온다. 알을 두드리면 금이 두 번 번지고 한 번 더에 깨져
  뚜껑이 튀고(`HATCH_SEC`) 그 자리에 작은 공룡이 선 뒤(`MORPH_OPEN`) 앱이 바를 공룡 점프 판으로 바꾼다
  (`on_morph`). 판을 닫으면 `unmorph` 로 펑 하고 캐릭터가 돌아온다. 아무도 안 깨면 `EGG_LIFE` 뒤 깜빡이다
  사라진다. 알·공룡 그림은 `cooldown_dino` 의 `EGG`·`POSES` 그대로(폰 `Mascot.layEgg` 와 같은 길).
  ★ 앱이 `on_morph` 를 걸어 둔 캐릭터만 알을 낳는다(시험·미리보기는 안 낳는다).
- 감정 묶음(슬픔·당황·부끄럼·신남·심심)은 11-21 에 뺐다. 팩에 그 폴더가 남아 있어도 안 쓴다.
  바 끝에 숨던 빼꼼도 12-16 에 같은 식으로 뺐다(사용자: 필요 없다).
  먹기만 11-22 에 상호작용(막대 위에 놓음)으로 되살렸다.
- 그림: 후보(`pack.pick_clip`) 하나 = 그림 한 장(고정 그림은 효과를 구워 움직인다) 또는 이어 붙이기 묶음.
  평소 동작은 후보가 많으면 최근에 튼 절반은 피해 고른다(`_avoid`). 어두운 바에서는 둘레에 1px 밝은
  테두리를 깐다(`pack.halo`, 어두운 선이 묻히지 않게). 여백은 `pack.content_box` 가 걷는다.
- 평소 그림은 천천히(11-20 둘째: 정신없다): 한 그림을 몇 초씩(움직이는 그림은 한 바퀴 넘게 통째로) 두고,
  끝나면 서기 한 장(`pack.rest_clip`)으로 1~3초 쉬었다 다음으로. 바꿀 때는 옛 그림이 옅어진 뒤 새 그림이
  짙어진다(`_fade`). ★ 두 그림을 겹쳐 섞지 않는다(11-21 사용자: 바뀔 때 잔상이 남는다).
  끝난 그림에 「다음」(`pack.next_clips`)이 있으면 대개(`pack.NEXT_RATE`) 거기서 쉬지 않고 이어 고른다.
- 놀이가 켜졌을 때 평소 그림(서기·걷기·밀기 등)이 아직 안 풀렸으면 틱 안에서 풀지 않고, 지금 그림으로 서서
  기다렸다가 풀린 틱에 튼다(`_calmly`). 상호작용은 기다리지 않는다. 밀기는 벽으로 걸어가는 동안 미리 푼다.
- 이동: 걷기는 평소 거닐기만. 제자리로 돌아갈 때·허둥댈 때는 뛰기. 점프는 반길 때·짧은 기쁨.
- 자리비움: PC 입력이 5분 없으면 집에서 자리비움 동작, 돌아오면 폴짝 반긴다(점프, 없으면 인사).
- 사용량 네 단계가 평소 동작에 늘 보인다: 여유(천천히, 자주 인사) · 보통(부지런히 거닒) ·
  허둥(주인공 한도(5시간, 없으면 주간) 80% 넘음, 쉬지 않고 오감) · 잠(한도). 보통·허둥은 주인공만, 잠은 주간도 본다.
  주인공 한도가 풀리면 축하, 오류면 집에서 섬.
  세부 자료가 있는 캐릭터는 이 대신 `_quiet`: 오래 앉아 있고 가끔만 움직이며, 허둥은 얼굴로 보이고 몇 분에 한 번 잠깐 뛴다.

시험은 `pc/tests/test_char_interact.py`·`test_motions.py`: 시계를 `now` 로 바꿔 끼우고 `step(now)` 를 직접 돌린다.
"""

from __future__ import annotations

import math
import random
import time
import tkinter as tk

import cooldown_dino as dino
import cooldown_fine
import cooldown_pack as pack
import cooldown_play
import cooldown_puppet

from . import carry, wins
from .base import P, Annoy, ShakeMeter
from .claudi import Claudi
from .fine import MARGIN, PRESS_FROM, PULL_FROM, REST_SIDE, Hands
from .reels import Raw

TICK_MS = 40
HURRY = 1.3
POKE_VY = -5.0
SPRING_K = 0.25
SPRING_DAMP = 0.7
EVENT_MIN, EVENT_MAX = 0.9, 4.0
FAINT_SEC = 2.8     # 기절해 제자리에서 비틀대는 시간 (헤롱 효과 한 바퀴)
GIVEUP_SEC = 6.0    # 포기하고 축 처져 있는 시간 (그동안 눌러도 반응 안 함)
REST_MIN, REST_MAX = 1.0, 3.0   # 평소 그림 사이에 서기 한 장으로 쉬는 시간
SHOW_MIN, SHOW_MAX = 3.0, 9.0   # 딴짓·인사 한 그림을 두는 시간 (움직이는 그림은 바퀴 수로 맞춘다)
SHOWS = ("서기", "딴짓", "인사", "점프")  # 끝나면 쉬거나 「다음」으로 잇는 평소 그림
FADE = (0.6, 0.25, 0.45, 0.8)   # 평소 그림이 바뀔 때: 옛 그림 옅게 두 장 → 새 그림 옅게 두 장 (짙기)
FADE_OUT = 2                    # FADE 앞 몇 장이 옛 그림인가
FADE_MS = 50
JOY_P = 0.06                    # 여유일 때 평소 고르기에서 점프(짧은 기쁨)가 나올 몫 (점프 그림이 있을 때만)
WELCOME_SEC = 2.4   # 돌아온 사람을 반기는 시간
WIDE_FX = ("쓰러짐", "빙글")  # 옆으로 눕거나 도는 효과는 폭을 더 준다 (안 주면 작아진다)
WIDE_K = 1.7
# 세부 자료가 있는 캐릭터의 평소 (12-31 사용자: 너무 산만해). 한 자세로 오래 있다가 가끔만 움직인다
REST_LONG = (15.0, 30.0)        # 앉아 있는 시간
STIR_P, STROLL_P = 0.25, 0.20   # 쉬고 나서 딴짓·인사 한 번 / 거닐기. 나머지는 그대로 더 쉰다
STROLL_SEC = 4.0                # 한 번에 이만큼까지만 걷는다
RUSH_GAP, RUSH_SEC = (180.0, 300.0), 4.5    # 급할 때(허둥) 이만큼에 한 번, 이만큼만 허둥댄다
ASIDE_K = 4         # 옷장이 나올 자리를 비킬 때는 걷기보다 이만큼 빠르게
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
GRAB_OUT = {"던짐": 24, "날기": 24, "헉헉": 12, "꽈당": 12, "앉음": 4, "놀이": 0, "늘임": 0}
GRAB_TRAIL = 48     # 빨리 날 때 지난 틱 자리 쪽으로 더 늘리는 한도
GRAB_BAR = 12       # 바 안에서 뛰어 돌아가는 동안의 여유
HEADROOM = 30       # 놀이: 떠 있는 창 위에 두는 여유 (튀는 물방울)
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
SPIN_SEC = 1.2      # 휠 한 번에 도는 시간 (더 굴리면 늘어남)
SPIN_WINDOW = 3.0
SPIN_FAINT = 10     # SPIN_WINDOW 안에 이만큼 굴리면 어지러워 헤롱 (기절은 흔들기 3단계 전용)
WATCH_NEAR = 90     # 커서가 이만큼(px) 안이면 쳐다본다
HOP_LAST = 150.0    # 도는 인형은 이보다 느리게 닿을 때까지 튄다 (px/초)
SPLAT_LIE = 0.8     # 세게 던져져 엎어져 있는 시간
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
PUSH_P = 0.25       # 거닐 곳을 고를 때 사용량 막대 끝으로 가서 미는 몫 (밀기)
PUSH_SEC = 1.8
LATE_MAX = 3.0      # 평소 그림이 아직 안 풀렸으면 이만큼까지 지금 그림으로 기다린다 (넘으면 그 자리에서 푼다)
WAKE_SEC = 1.6
FLAIL_TOP = 0.35    # 화면 위쪽 이만큼(몫) 안에 놓으면 허우적대며 떨어진다
FLAIL_DROP = 200.0  # 그리고 바 바닥보다 이만큼 넘게 위여야
TAG = "buddy"
EGG_TAG = "buddy_egg"
# 공룡알 (12-18): 포기·기절이 공룡 점프로 들어가는 문
EGG_AFTER = 1.0     # 기절한 뒤 이만큼 지나 알이 굴러 나온다 (폰 `EGG_AFTER_FAINT` 와 같은 1초)
EGG_LIFE = 12.0     # 아무도 안 깨면 이만큼 뒤 사라진다 (폰과 같다)
EGG_FADE = 1.5      # 사라지기 전 이만큼 깜빡인다
EGG_ROLL = 0.35     # 굴러 나오는 시간 (캐릭터 발치에서 제자리까지)
EGG_GAP = 6         # 캐릭터 그림 끝과 알 사이 (px)
EGG_HIT = 6         # 알 둘레 누르는 여유 (px)
EGG_WOBBLE = 0.25   # 두드리면 이만큼 흔들린다
HATCH_SEC = 0.5     # 깨질 때 뚜껑이 튀고 공룡이 올라오는 시간
MORPH_HOLD = 5.0    # 누른 순간부터 이만큼 안 움직이고 누르고 있으면 공룡으로 변신
MORPH_SHAKE_SEC = 1.0  # 변신 전 이만큼 동안 점점 세게 떤다
MORPH_SHAKE = 3.0   # 변신 직전 좌우로 떠는 폭 (px)
PUFF_SEC = 0.32     # 펑 하고 조각이 퍼지는 시간 (`MORPH_OPEN` 보다 짧게)
PUFF_N = 10         # 퍼지는 조각 수
MORPH_OPEN = 0.4    # 공룡이 선 뒤 이만큼 있다 판이 된다 (클로디 `MORPH_OPEN` 과 같은 결)
DINO_CELL = 1       # 바에 선 공룡의 도트 한 칸 (px): 클로디 `MORPH_U` 와 같다
EGG_SHELL = "#f4ead8"  # 알 껍데기 (밝게·어둡게 같은 색, 테두리가 바 바탕과 가른다)

# 사용량 단계별 평소 동작: (쉬는 시간 범위(초), 거닐 확률, 인사 확률, 걷는 속도(px/틱), 딴짓까지(초))
STYLE = {
    "여유": ((3.0, 8.0), 0.25, 0.18, 0.40, 25.0),
    "보통": ((1.6, 4.5), 0.50, 0.06, 0.65, 60.0),
}


def _width(frame) -> int:
    """장면 하나의 폭. 창고의 장면은 그림을 만들지 않고 안다."""
    return frame.w if hasattr(frame, "w") else frame[0].width()


def mascot(canvas: tk.Canvas, box: tuple[float, float, float, float], **claudi):
    """카드·아크·표의 마스코트: 고른 캐릭터나 기본 캐릭터, 둘 다 없으면 클로디(`claudi` 는 클로디에만 주는 값).
    캐릭터는 상자를 안 넘고, 바 위 놀이는 안 켠다. 그림은 창고(`reels.Reels`)에 상한을 두고 쥔다."""
    got = pack.standing()
    if got is None:
        return Claudi(canvas, box, **claudi)
    from .reels import Reels

    b = Buddy(canvas, box, got[0], root=got[1])
    b.fenced = True
    b.max_w = min(b.max_w, int(box[2] - box[0]) - 2)  # 어두운 바탕의 밝은 테두리 1px 씩
    b._reels = Reels(canvas)
    for motion in ("놀람", "뛰기", "날아감", "헉헉", "허우적", "어질", "헤롱", "기절"):  # 누르고 끌 때 멈칫하지 않게
        b._warm(b._pick(motion, stable=True), now=False)
    b._warm(b._pick("끌림", stable=True), CARRY_K, now=False)
    b.open_fine()
    return b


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
        self.fenced = False  # 상자 밖에 글자가 있다: 바 안에서는 그림이 상자를 안 넘는다 (`room_for` 폭)
        self.right = pack.faces_right(name, root)
        self.on_morph = None  # 앱이 건다: 5초 꾹 누르거나 알이 깨지면 불러 바를 공룡 점프 판으로 (`open_dino`)
        self.mirror: tk.Canvas | None = None  # 알림 칸: 같은 그림을 겹쳐 그린다
        self.word_left = lambda: None  # 바가 건다: 늘 떠 있는 글자의 왼쪽 끝 x. 없으면 None (옷장 볼 때 비켜 선다)
        self.slot_left = lambda: None  # 바가 건다: 알림까지 쳐서 글자 칸이 지금 쓰는 왼쪽 끝 x. 비었으면 None
        self.home_x = (self.x0 + self.x1) / 2
        self.x = self.home_x
        self.dir = 1 if self.right else -1
        self.target: float | None = None
        self.motion = ""
        self.clip: pack.Clip | None = None
        self.frames: list = []
        self.loop_from = 0  # 다 돌면 여기로 되감는다 (쓰러짐은 누운 채로만 돈다)
        self._cut = 0  # 끝에서 이만큼은 돌 때 안 튼다 (꽈당의 일어나는 장면, 일어날 때만)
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
        self._touched = self.now()
        self._last = self._touched
        self._items: dict = {}
        self._dirty = True  # 틱 밖에서 바뀐 것(끌기·동작 바꿈)이 있다. 다음 틱에 다시 그린다
        self._annoy = Annoy()
        self._shake = ShakeMeter()
        self._stage = 0  # 끄는 동안 흔든 단계 (0 끌림 · 1 어질 · 2 헤롱 · 3 기절)
        self._shown = False  # 지금 튼 것이 평소 그림(SHOWS)이다. 끝나면 쉬거나 「다음」으로 잇는다
        self._walk_clip: pack.Clip | None = None  # 「다음」이 고른 걷기 그림 (이번 거닐기에만)
        self._fade_n = 0  # self.frames 앞에 붙인 겹침 장면 수
        self._grab_off = (0.0, 0.0)
        self._ret: tuple[float, float, float] | None = None  # 바 안 뛰어 돌아가기: (떠난 x, 떠난 때, 걸릴 시간)
        self._pace = 1.0  # 그림 넘기는 빠르기 (뛰어 돌아갈 때 점점 빨라진다)
        self._trail: list[tuple[float, float, float]] = []  # 최근 끈 자리 (때, x, 발 y) — 던진 빠르기
        self._toss: dict | None = None  # 던져져 날아가는 중 (화면 좌표)
        self._behind = False
        self._perch: dict | None = None  # 창 제목 줄에 앉은 중
        self._tap_at = -99.0
        self._spins: list[float] = []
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
        self._push_next = False  # 이번 거닐기 끝(왼쪽 끝)에 닿으면 민다
        self._rush_at = self._rush_end = 0.0    # 다음에 허둥댈 때 · 허둥대는 중이면 끝날 때 (`_quiet`)
        self._later: tuple | None = None  # 풀리기를 기다리는 평소 그림 (후보, 트는 일, 언제까지)
        try:  # 어두운 바면 그림 둘레에 밝은 테두리
            rgb = canvas.winfo_rgb(P.bg)
            self._halo = (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 65535 < 0.5
        except (tk.TclError, AttributeError):
            self._halo = False
        self._recent: dict[str, list] = {}  # 동작마다 최근에 튼 후보 key
        self._carry: carry.Carry | None = None  # 끄는 동안·날아오는 동안 타는 창
        self._flight: carry.Flight | None = None
        self._held_at = (0.0, 0.0)  # 끌고 있는 자리 (캔버스 좌표, 바 밖일 수 있다): 가운데 x, 발 y
        # 공룡알 (12-18): 낳을 때 · 놓인 알 · 공룡으로 서 있음 · 판을 열 때
        self._egg_due: float | None = None
        self._egg: dict | None = None  # {"x": 가운데, "from": 굴러 나온 자리, "born", "hits", "tap", "hatch"}
        self._dino_at: float | None = None  # 변신했거나 알에서 깬 공룡이 선 자리 (x). 있으면 캐릭터 대신 공룡을 그린다
        self._open_at: float | None = None
        # 꾹 눌러 변신 (12-18)
        self._press_at: float | None = None  # 캐릭터를 누른 때 (떼거나 끌면 없앤다)
        self._puff_at: float | None = None  # 펑 한 때
        self._strip_from: float | None = None  # 차림을 입은 캐릭터를 누른 때 (바 안팎 모두. 떼거나 끌면 없앤다)
        self.morph_press = False  # 지금 누른 손이 변신에 쓰였다: 뗄 때 앱이 클릭으로 안 친다 (다음 누름까지)
        self._egg_dirty = False  # 알을 다시 그릴 것 (알이 없어진 틱에 한 번 더 지운다)
        # 바 안팎 놀이 (12-27): 놀이 자료가 있는 캐릭터만 (`open_play`). 없으면 둘 다 None 이고 전과 똑같이 돈다
        self.fun = None     # stage.Stage
        self._reels = None  # reels.Reels: 그림을 눌러 쥐고 상한을 둔다
        self._img = None    # 지금 보이는 그림 (창고가 버려도 화면에서 안 사라지게 쥔다)
        self._tripped = ""  # 틱에서 마지막으로 난 예외
        self.fine: Hands | None = None  # 세부 반응 (`open_fine`): `세부` 그림이 있는 팩만. 없으면 전과 똑같이 돈다
        self.keep = 0.0     # 바 안에 선 물건에게 내준 오른쪽 폭
        self.on_poke = None  # 앱이 건다: 바 옆에서 노는 캐릭터를 눌렀다 (바를 누른 것처럼 새로 고침)

    def open_play(self, inline: bool = False) -> None:
        """놀이 자료가 있으면 물건과 옷장을 켠다."""
        play = cooldown_play.load(self.name, self.root)
        if play is None:
            return
        from .reels import Reels
        from .stage import Stage

        self._reels = Reels(self.c, inline=inline)
        self.fun = Stage(self, play)

    def open_fine(self, inline: bool = False) -> None:
        """세부 반응 그림이 있는 팩이면 켠다 (`fine.py`)."""
        got = cooldown_fine.load(self.name, self.root)
        if got is None:
            return
        from .fine import PACKED
        from .reels import Reels

        if self._reels is None:
            self._reels = Reels(self.c, packed=PACKED, inline=inline)
        else:
            self._reels.packed_max = max(self._reels.packed_max, PACKED)
        self.fine = Hands(self, got, inline)
        self.fine.warm()

    def set_behind(self, on: bool) -> None:
        """바가 전체 화면 창 뒤로 갔다(`on`)·돌아왔다: 물건을 거두고 바 안에서 쉰다."""
        self._behind = on
        if self.fun is not None:
            self.fun.behind = on

    # -------------------------------------------------- 차림을 입었으면 그 차림 그림에서 찾는다
    def _layer(self) -> str:
        return self.fun.state.outfit if self.fun is not None else ""

    def _own(self, motion: str) -> bool:
        return pack.own(self.name, motion, self.root, layer=self._layer()) \
            or self.fine is not None and motion in self.fine.f.shots

    def _rest(self) -> "pack.Clip | None":
        if self.fine is not None:
            got = self.fine.clip("서기")
            if got is not None:
                return got
        if self.fun is not None:
            return self.fun.play.rest(self.fun.state.outfit, self.fun.state.stage)
        return pack.rest_clip(self.name, self.root)

    def _pick(self, motion: str, stable: bool = False) -> "pack.Clip | None":
        if self.fine is not None:
            got = self.fine.clip(motion)
            if got is not None:
                return got
        if self.fun is not None and self.fun.state.stage:
            return self.fun.play.motion(motion, self.fun.state.outfit, self.fun.state.stage)
        return pack.pick_clip(self.name, motion, self.root, avoid=self._avoid(motion), stable=stable,
                              layer=self._layer())

    @staticmethod
    def room_for(bar_h: int) -> int:
        """바 높이가 이만큼일 때 보통 그림이 다 들어가는 상자 폭 (어두운 바의 밝은 테두리까지)."""
        return int(max(16, bar_h - 2) * 1.4) + 2

    def _wide(self, k: float = 1.0) -> int:
        """눕거나 도는 그림의 폭 한도. 상자를 못 넘을 때는 보통 그림만큼 (바 밖에 나가 있으면 그대로)."""
        if self._carry is not None or not (self._tight() or self.fenced):
            return int(self.max_w * k * WIDE_K)
        room = self.reach() - self.x0 - 2       # 테두리 1px 씩
        return int(max(16, min(self.max_w * k, room)) if self._tight() else self.max_w * k)

    def word_room(self) -> float:
        """바 안에서 글자를 안 건드리고 쓸 수 있는 폭."""
        word = self.word_left()
        return min(self.x1, self.x1 if word is None else word) - self.x0

    def _tight(self) -> bool:
        """바 안에서 글자나 물건 앞까지만 쓰는 때: 놀이 중이거나 곁에 물건이 서 있다."""
        return self._carry is None and (self.mode == "놀이" or self.keep > 0)

    def reach(self) -> float:
        """바 안에서 그림이 닿아도 되는 오른쪽 끝: 노는 동안은 글자 앞까지, 물건이 서 있으면 그 앞까지."""
        words = (self.word_left(), self.slot_left()) if self._tight() else ()
        return min(self.x1 - self.keep, *(w for w in words if w is not None), self.x1)

    def _fence(self) -> None:
        """그림이 상자를 못 넘을 때: 넘친 만큼 안으로 당긴다 (끝에 선 채 더 넓은 그림으로 바뀌었을 때).
        사용자가 상자 밖에 놓아 제자리로 뛰어오는 동안은 그대로 둔다."""
        lo, hi = self._bounds()
        if not (self.fenced or self._tight()) or self._carry is not None or not self.x0 <= self.x <= self.x1 or lo > hi:
            return
        if self.mode == "복귀" and self._ret is not None and not self.x0 <= self._ret[0] <= self.x1:
            return
        self.x = min(max(self.x, lo), hi)
        if self.target is not None:
            self.target = min(max(self.target, lo), hi)  # 못 닿을 곳으로 제자리걸음하지 않게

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
        self._play("서기", random.uniform(*STYLE["여유"][0]))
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
        if self._dino_at is not None:  # 공룡으로 서 있다 (곧 판이 된다)
            self._played = True
            return
        if self._egg_hit(x, y):  # 알부터: 캐릭터 곁이라 누르는 자리가 겹칠 수 있다
            self._played = True
            self._crack_egg()
            return
        if not self._hit(x, y):
            return
        now = self.now()
        self._played = True
        self._touched = now
        self._watch_armed = False
        self._pending = self._press_at = now
        if self.fine is not None:
            self.fine.touch(x, y)
        self._press_worn(now)

    def tap_up(self) -> None:
        """누른 손을 끌지 않고 뗐다: 받아 둔 누르기를 이제 정한다."""
        self._grabbed = False
        self._pad_from = None
        self._press_at = self._strip_from = None
        if self._out_press:  # 바 밖에서 눌렀다 그냥 뗐다: 하던 일을 잇는다. 앉은 중이면 내려온다
            self._out_press = False
            if self.mode == "앉음":
                if self.fine is None or not self.fine.poked_out():
                    self._hop_off()
            elif self.mode == "놀이":
                self._tap(self.now())
                if self.on_poke is not None:
                    self.on_poke()
            return
        if self._pending is None:
            return
        self._pending = None
        self._tap(self.now())

    def _tap(self, now: float) -> None:
        if self.mode == "공":
            self.fine.pup.ball_push(160.0, hop=True)
            return
        if self.mode in ("기절", "포기", "냠냠", "끌림", "헉헉", "늘임"):  # 뻗었거나 체념했거나 먹는 동안은 받기만 하고 아무 일 없음
            return
        if self.mode == "자리비움":  # 누른 사람이 곧 돌아온 사람이다: 화들짝 깬다
            self.set_away(False, woke=True)
            return
        if self.fun is not None and (self.fun.tapped(now) if self.mode == "놀이" else self.fun.nibble(now)):
            return  # 장면이 받았다. 아니면 원래 누르기 반응
        if self.mode == "" and self.motion == "잠":  # 한도가 차 자고 있다: 화들짝 깼다가 다시 잔다
            if self.fine is not None and self.fine.doze(now):   # 한두 번은 자면서 뒤척인다
                return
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
        if self.fine is not None and self.fine.tap(now, stage, self._taps):     # 누른 자리와 수에 맞는 그림
            self.vy += POKE_VY * 0.5
            self._tap_motion = self.motion
            self.until = now + max(self._cycle(), STREAK_GAP)
            return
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
        if self.mode not in ("", "복귀", "놀이") or self.held or self._tap_motion != "놀람" or self._taps != 2:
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
        """가운데 단추로 눌렀다: 하트."""
        if not self._hit(x, y) or self.mode not in ("", "복귀", "봄") or self.held:
            return
        now = self.now()
        self._played = True
        self._touched = now
        self._watch_armed = False
        if self.fun is not None:
            self.fun.touch()
        self._end_look()
        self.target = None
        self._ret = None
        self._then_home = self.mode == "복귀" or abs(self.x - self.home_x) > 2
        self.mode = ""
        if self.fine is not None:
            self.fine.touch(x, y)
        self.vy += POKE_VY * 0.5
        self._play("하트", HEART_SEC, busy=True, restart=True)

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
        if (self.mode in ("기절", "끌림", "자리비움", "포기", "냠냠", "공", "늘임") or self._dino_at is not None
                or self._egg_hit(x, y) or not self._hit(x, y)):
            return
        self._ret = None
        self._played = True
        self._touched = self.now()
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

    def _shaking(self, now: float) -> float:
        """곧 변신한다: 떠는 세기 0~1 (`MORPH_SHAKE_SEC` 동안 점점 세진다)."""
        if self._press_at is None or self.on_morph is None:
            return 0.0
        left = self._press_at + MORPH_HOLD - now
        return min(1.0, max(0.0, 1.0 - left / MORPH_SHAKE_SEC))

    def _hold_morph(self, now: float) -> bool:
        """`MORPH_HOLD` 를 다 눌렀다: 알 없이 바로 펑 하고 공룡이 된다. 변신했으면 참."""
        if self._press_at is None or self.on_morph is None or now - self._press_at < MORPH_HOLD:
            return False
        if not carry.button_down():  # 뗀 것을 앱이 못 받았다: 판을 열지 않는다
            self.let_go()
            self._press_at = None
            return False
        self._press_at = self._pending = self._hold_show = self._hop_at = None
        if self.fun is not None:
            self.fun.fold()
        self._end_look()
        self.held = self.busy = self._grabbed = self._then_home = False
        if self.mode == "공":
            self.fine.ball_off()
        self.mode = ""
        self.target = self._ret = None
        self._egg = self._egg_due = None  # 기절해 나온 알이 있었으면 거둔다
        self.morph_press = True
        self._dino_at = self.x
        self._puff_at = now
        self._open_at = now + MORPH_OPEN
        self._egg_dirty = True
        return True

    def _press_worn(self, now: float) -> None:
        if self.fun is not None:
            self.fun.touch()
            self._strip_from = now if self.fun.state.outfit else None

    def _hold_strip(self, now: float) -> bool:
        """차림을 입은 캐릭터를 `STRIP_HOLD` 동안 꾹 눌렀다: 벗는다. 그 누르기는 거기서 끝난다
        (떼도 튕기거나 놀라지 않고, 계속 눌러도 변신하지 않는다). 벗었으면 참."""
        if self._strip_from is None or now - self._strip_from < self.fun.hold_strip:
            return False
        self._strip_from = None
        if not carry.button_down() or not self.fun.state.outfit \
                or self.mode in ("기절", "끌림", "자리비움", "포기", "냠냠"):
            return False
        self._press_at = self._pending = self._hold_show = self._hop_at = None
        if self.held:
            self.held = self.busy = False
            self.until = 0
        self._out_press = False
        self.fun.strip()
        return True

    def let_go(self) -> None:
        self._press_at = self._strip_from = None
        if not self.held:
            return
        self.held = False
        if self._hold_show is not None:  # 눌림이 보이기 전에 뗐다: 보통 누르기 (뗄 때 tap_up 이 정한다)
            self._hold_show = None
            self.until = self.now()
            return
        self.vy += POKE_VY * 1.2
        if self.fine is not None and self.fine.after("눌림뗌", "눌림"):
            return
        self._play("눌림", 0.6, busy=True)  # 눌림 그대로 튕겨 오른다 (같은 그림이라 바뀌지 않는다)

    def unmorph(self) -> None:
        """공룡 점프 판이 닫혔다: 공룡이 펑 사라지고 캐릭터가 제자리로 돌아와 폴짝."""
        if self._dino_at is None and self._open_at is None:
            return
        self._dino_at = self._open_at = self._puff_at = None
        self._egg = None
        self._egg_due = None
        self._clear_egg()
        self.mode = ""
        self._annoy.reset()
        self.x, self.y, self.target, self._ret = self.home_x, 0.0, None, None
        self.vy = POKE_VY * 1.4
        self._play("점프", 1.2, busy=True, restart=True)
        self._dirty = True

    # -------------------------------------------------- 공룡알 (12-18)
    def _egg_soon(self) -> None:
        """기절했다: `EGG_AFTER` 뒤에 알을 낳는다 (판을 열 곳이 있을 때만, 알이 이미 있으면 안 낳는다)."""
        if self.on_morph is None or self._egg is not None or self._dino_at is not None:
            return
        self._egg_due = self.now() + EGG_AFTER

    def _egg_u(self) -> int:
        """알 도트 한 칸 (px): 알이 캐릭터 키의 절반 남짓이 되게."""
        return max(1, min(3, round(self.height * 0.55 / len(dino.EGG))))

    def _egg_size(self) -> tuple[int, int]:
        u = self._egg_u()
        return len(dino.EGG[0]) * u, len(dino.EGG) * u

    def _lay_egg(self, now: float) -> None:
        """캐릭터 곁, 바 안에서 자리가 넓은 쪽에 알을 굴려 놓는다."""
        ew, _ = self._egg_size()
        cw, _ = self._area()
        off = self.w / 2 + EGG_GAP + ew / 2
        right, left = self.x + off, self.x - off
        if right + ew / 2 <= cw and (left - ew / 2 < 0 or cw - right >= left):
            x = right
        elif left - ew / 2 >= 0:
            x = left
        else:
            x = min(max(right, ew / 2), cw - ew / 2)
        self._egg = {"x": x, "from": self.x, "born": now, "hits": 0, "tap": -99.0, "hatch": None}
        self._dirty = True

    def _egg_box(self) -> tuple[float, float, float, float] | None:
        """놓인 알의 그림 테두리 (캔버스 좌표)."""
        e = self._egg
        if e is None:
            return None
        ew, eh = self._egg_size()
        k = min(1.0, (self.now() - e["born"]) / EGG_ROLL)
        x = e["from"] + (e["x"] - e["from"]) * k
        x0, bottom = round(x - ew / 2), round(self.y1)
        return x0, bottom - eh, x0 + ew, bottom

    def _egg_hit(self, x, y) -> bool:
        box = self._egg_box()
        if box is None or x is None or y is None or self._egg["hatch"] is not None:
            return False
        return box[0] - EGG_HIT <= x <= box[2] + EGG_HIT and box[1] - EGG_HIT <= y <= box[3] + EGG_HIT

    def _crack_egg(self) -> None:
        """알을 두드렸다: 금이 번지고(`EGG_CRACKS`), 다 번진 뒤 한 번 더면 깨진다."""
        e = self._egg
        now = self.now()
        e["tap"] = now
        e["born"] = min(e["born"], now - EGG_ROLL)  # 굴러 나오는 중이면 바로 제자리에
        e["hits"] += 1
        if e["hits"] > len(dino.EGG_CRACKS):
            e["hatch"] = now
        self._dirty = True

    def _step_egg(self, now: float) -> bool:
        """알·공룡 한 틱. 그릴 게 있으면 참."""
        if self._egg_due is not None and now >= self._egg_due:
            if self._carry is None and self._egg is None and self._dino_at is None:
                self._egg_due = None
                self._lay_egg(now)
            elif self._egg is not None or self._dino_at is not None:
                self._egg_due = None
            # 바 밖에 떠 있으면 돌아올 때까지 기다린다
        e = self._egg
        if e is not None:
            if e["hatch"] is not None:
                if now - e["hatch"] >= HATCH_SEC:  # 다 깼다: 캐릭터는 펑 사라지고 공룡이 알 자리에 선다
                    self._dino_at = e["x"]
                    self._egg = None
                    self._open_at = now + MORPH_OPEN
                    self.target, self._ret = None, None
            elif now - e["born"] >= EGG_LIFE:  # 아무도 안 깼다: 사라진다
                self._egg = None
                self._clear_egg()
                return True
            return True
        if self._open_at is not None and now >= self._open_at:
            self._open_at = None
            if self.on_morph is not None:
                self.on_morph()
        return self._dino_at is not None

    def _clear_egg(self) -> None:
        for canvas in self._views():
            try:
                canvas[0].delete(EGG_TAG)
            except tk.TclError:
                pass

    def _draw_egg(self) -> None:
        """알(또는 깨는 중·깬 공룡)을 바 본체와 알림 칸에 같은 자리로 그린다. 매 틱 지우고 다시."""
        self._clear_egg()
        now = self.now()
        cells = []  # (x0, y0, x1, y1, 색)
        if self._dino_at is not None:
            u = DINO_CELL
            rows = dino.POSES["stand"]
            w, h = len(rows[0]) * u, len(rows) * u
            x0 = round(self._dino_at - w / 2)
            y0 = round(self.y1 - h + (1 if int(now * 4) % 2 else 0))  # 숨 쉬듯 1px 오르내림
            for rx, ry, rw, rh in dino._art_runs(rows, False):
                k = u / dino.U
                cells.append((x0 + rx * k, y0 + ry * k, x0 + (rx + rw) * k, y0 + (ry + rh) * k, P.mascot))
            for col, row in dino.DINO_EYE["open"]:
                cells.append((x0 + col * u, y0 + row * u, x0 + (col + 1) * u, y0 + (row + 1) * u, "bg"))
            k = 1.0 if self._puff_at is None else (now - self._puff_at) / PUFF_SEC
            if k < 1.0:  # 펑: 조각이 사방으로 퍼지며 작아진다
                r, half = self.height * (0.35 + 0.45 * k), 2.5 * (1 - k) + 0.5
                for i in range(PUFF_N):
                    a = 2 * math.pi * i / PUFF_N
                    cx = self._dino_at + r * 1.3 * math.cos(a)
                    cy = self.y1 - self.height / 2 + r * 0.6 * math.sin(a)
                    cells.append((round(cx - half), round(cy - half), round(cx + half), round(cy + half),
                                  P.label if i % 2 else P.mascot))
        else:
            e, box = self._egg, self._egg_box()
            if e is None or box is None:
                return
            age = now - e["born"]
            if e["hatch"] is None and EGG_LIFE - age < EGG_FADE and int(age * 8) % 2:
                return  # 사라지기 전 깜빡임
            u = self._egg_u()
            x0, y0 = box[0], box[1]
            if now - e["tap"] < EGG_WOBBLE:  # 두드린 뒤 좌우로 흔들린다
                x0 += u if int((now - e["tap"]) * 24) % 2 else -u
            k = 0.0 if e["hatch"] is None else min(1.0, (now - e["hatch"]) / HATCH_SEC)
            cracks = {c for part in dino.EGG_CRACKS[:min(e["hits"], len(dino.EGG_CRACKS))] for c in part}
            ink = {"o": P.label, "#": EGG_SHELL, "*": P.mascot}
            for r, line in enumerate(dino.EGG):
                lift = -round(k * len(dino.EGG) * u * 1.2) if r < dino.EGG_SPLIT and k > 0 else 0
                if lift and k > 0.8:
                    continue  # 뚜껑이 날아가 사라졌다
                for col, ch in enumerate(line):
                    if ch not in ink:
                        continue
                    color = P.label if (col, r) in cracks else ink[ch]
                    cells.append((x0 + col * u, y0 + r * u + lift, x0 + (col + 1) * u, y0 + (r + 1) * u + lift, color))
        for canvas, dx, dy in self._views():
            bg = canvas.cget("bg")
            try:
                for a, b, c, d, color in cells:
                    canvas.create_rectangle(a - dx, b - dy, c - dx, d - dy, width=0,
                                            fill=bg if color == "bg" else color, tags=EGG_TAG)
                canvas.tag_raise(EGG_TAG)
            except tk.TclError:
                pass

    def _views(self) -> list:
        """그릴 캔버스들: (캔버스, 본체에서 본 x 어긋남, y 어긋남). 알림 칸(`mirror`)이 있으면 그것도."""
        views = [(self.c, 0, 0)]
        if self.mirror is not None:
            try:
                views.append((self.mirror, self.mirror.winfo_rootx() - self.c.winfo_rootx(),
                              self.mirror.winfo_rooty() - self.c.winfo_rooty()))
            except tk.TclError:
                pass
        return views

    # -------------------------------------------------- 끌기
    def catch(self, x: float | None, y: float | None) -> bool:
        """누른 자리가 캐릭터 위인가. 끌기를 시작하면 이 자리를 잡은 채로 따라간다."""
        self._grabbed = False
        self.morph_press = False  # 새로 누른 손이다
        if self._carry is not None:
            return self._catch_out(x, y)
        if self._dino_at is not None or self._egg_hit(x, y) or not self._hit(x, y):
            return False  # 알을 두드린 것은 끌기가 아니다
        self._grabbed = True
        self._grab_from = (x, y)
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
        self._press_worn(self.now())

    def _out_size(self) -> tuple[float, float]:
        """떠 있는 창에 지금 그려진 그림의 폭·높이."""
        if self.fine is not None:       # 기운 그림의 빈 둘레는 빼고 몸만큼
            return self.fine.size(self._k)
        img = self._out_image()
        if img is None:
            return self.w * self._k, self.height * self._k
        return img.width(), img.height()

    def _out_rect(self):
        """다시 잡히는 화면 네모 (left, top, right, bottom). 지금 못 잡는 때면 None."""
        pad = GRAB_OUT.get(self.mode)
        if self.mode == "늘임" and self.fine.pup.pull is not None:
            pad = None  # 아직 손에 쥐고 있다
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
        if self.mode == "늘임" and self.fine.pup.pull is not None:
            self.fine.dragged(x, y)
            return
        if self.mode == "" and self.held and self._hold_show is None and self._carry is None \
                and self.fine is not None and self.fine.can_pull():
            dx, dy = x - self._grab_from[0], y - self._grab_from[1]
            if math.hypot(dx, dy) >= PULL_FROM or dy >= max(PRESS_FROM, abs(dx)):
                self._pull(x, y)
            return
        if self.mode != "끌림":
            # 끌기로 판정된 순간 곧바로 끌림 하나 (누를 때 받아 둔 누르기·꾹 누름은 버린다, 11-21 1모션)
            if self.fun is not None:
                self.fun.grabbed()
            self._end_look()
            self._out_press = False
            self._squash_at = None
            self._toss = self._flight = self._perch = self._kapow = None  # 날거나 쉬던 것을 다시 잡았다
            self._pending = self._hold_show = self._hop_at = self._press_at = self._strip_from = None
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
            if self.fine is not None:
                self.fine.grabbed(x, y)
            self._play("끌림", 3600, busy=True, restart=True)
            if self.fine is not None:
                self.fine.flash("잡음", 0.0)
        now = self.now()
        self._touched = now
        if self.fine is not None:
            self._drag_fine(x, y, now)
            return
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

    def _pull(self, x: float, y: float) -> None:
        """꾹 누른 뒤 손을 안 떼고 끌었다: 발은 바닥에 둔 채 떡처럼 늘어나거나 납작해진다 (`fine.pull_on`).
        바보다 커지므로 떠 있는 창에 타고, 다 돌아오면 바로 내려앉는다."""
        self._end_look()
        self._pending = self._hop_at = self._press_at = self._strip_from = None
        self._watch_armed = self.held = False
        self.target = self._ret = self._walk_clip = None
        self.y = self.vy = 0.0
        self.mode = "늘임"
        self._played = True
        self._touched = self.now()
        self._lift_out(pulled=True)
        if self._carry is None:
            self.mode, self.busy, self.until = "", False, 0
            return
        self._carry.move(*carry.screen_of(self.c, self.x, self.y1))
        self.fine.pull_on(x, y)

    def _pulling(self, now: float) -> bool:
        p = self.fine.pup
        if self._carry is None:     # 앱이 떠 있는 창을 거뒀다
            self.fine.pull_off()
            self.mode, self.busy, self.until = "", False, 0
        elif p.popped:              # 너무 당겼다: 발이 떨어져 손에 매달린다
            x, y = self.fine.hand
            self._grab_off = (self.x - x, self.y1 - y)
            self.fine.pup.pull = None
            self.mode = ""
            self._grabbed = True
            self.drag(x, y)
        elif p.pull is not None:
            self._touched = now
            if not carry.button_down():
                self.put_down()     # 놓은 것을 앱이 못 받았다
        elif not p.bent:
            self._land()
            self.mode = ""
            self.fine.pull_done()
        return True

    def _drag_fine(self, x: float, y: float, now: float) -> None:
        """세부 반응이 있는 캐릭터를 끄는 중: 몸이 늦게 따라오는 것은 틱마다 `fine` 이 셈한다. 좌우로 안 뒤집는다."""
        self._set_stage(self._shake.feed(x, y, now))
        self.fine.dragged(x, y)
        ox, oy = self.fine.hold_off(now)
        self._held_at = (x + ox, y + oy)
        self._trail = [p for p in self._trail if now - p[0] <= 0.15] + [(now, x, y)]
        self.vy = 0.0
        if self._carry is None:
            self._lift_out()
        if self._carry is not None:
            try:
                self._carry.move(*carry.screen_of(self.c, *self._held_at))
            except tk.TclError:
                pass
        self._dirty = True

    def _set_stage(self, stage: int) -> None:
        """흔든 단계가 바뀌었을 때만 그림을 바꾼다 (끌림 · 어질 · 헤롱 · 기절)."""
        if stage == self._stage:
            return
        if self.fun is not None and stage > self._stage:
            self.fun.shaken()
        self._stage = stage
        self._play(STAGES[stage], 3600, busy=True, restart=True)
        self._dirty = True

    def _lift_out(self, pulled: bool = False) -> None:
        """떠 있는 창을 만든다 (그림은 `_draw` 가 그 창에 그린다)."""
        try:
            k = CARRY_K
            w = int(self.max_w * WIDE_K * k) + 8
            h = int(self.height * k) + 12 + (HEADROOM if self.fun is not None else 0)
            if self.fun is not None:        # 머리에 쓴 것이 큰 차림도 안 잘리게
                w, h = max(w, int(self.max_w * self.fun.tallest * k) + 8), max(
                    h, int(self.height * self.fun.tallest * k) + 12 + HEADROOM)
            low = 4
            if self.fine is not None:       # 기울고 늘어난 몸이 안 잘리게
                w, h, low = w + 2 * MARGIN, h + 2 * MARGIN, low + MARGIN
            if pulled:                      # 끝까지 늘어나 옆으로 누운 몸까지
                w, h = max(w, self.height * 5), max(h, self.height * 3 + low)
            if self.fine is not None:
                half, up, down = self.fine.room()
                w, h, low = max(w, 2 * half), max(h - low, up) + max(low, down), max(low, down)
            self._carry = carry.Carry(self.c, w, h, (w / 2, h - low))
            self._carry.on_grip(self._pad_down, self._pad_move, self._pad_up)
            self._k = 1.0
            self._resize()
        except tk.TclError:
            self._carry = None

    def _resize(self) -> None:
        """바 안팎을 오가면 「크기」가 1 이 넘는 그림은 다른 크기로 그린다."""
        if self.clip is not None and self.clip.size > 1:
            self._refresh_frames()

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
        self._resize()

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
        if self.mode == "늘임":
            self.fine.pull_off()
            return
        if self.mode != "끌림":
            if self.held:       # 꾹 누른 채 조금 움직이다 뗐다: 늘어나지 않았다
                self.let_go()
            return
        now = self.now()
        on_hand = self.fine is not None and self.fine.dropped()
        nx, bottom = self._held_at
        if self._carry is not None:
            self._out_prev = self._carry.at
        stage = self._shake.level(now)
        dizzy = stage > 0
        self._shake.reset()
        self._stage = 0
        throw = self._throw_velocity(now)
        self._trail = []
        on_bar = self._carry is None or on_hand or carry.inside(self.c, nx, bottom - self.height / 2)
        if dizzy and not on_bar:
            # 바 밖에서 흔들다 놓았다: 떠 있는 창 그대로 그 자리에서 비틀대거나 뻗었다가 돌아간다
            self.target = None
            self._faint(STAGES[stage])
            return
        if self.fun is not None and not dizzy and self.fun.put_down(throw, on_bar, nx):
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
            elif self.fine is not None and self.fine.set_down():    # 살며시 놓았다: 한마디 하고 돌아간다
                self.mode = ""
                self._then_home = True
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
        if self.fine is not None:
            self.fine.fell = floor - y
        fall = math.sqrt(2 * (floor - y) / GRAVITY)
        vx = max(-THROW_MAX, min(THROW_MAX, (fx - x) / max(0.1, fall)))
        self._start_toss(vx, 0.0, flail=True)
        return True

    def _return_home(self) -> None:
        """지금 자리에서 제자리로 뛰어간다. 떠 있는 창에 타 있으면 곧은 줄로(화면 위), 아니면 바 안에서.
        놀러 바 옆에 나가 있었으면 나간 길로 돌아온다(숫자 위를 안 지난다)."""
        if self.fun is not None and self.fun.out and self._carry is not None:
            self.fun.descend()
            return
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
        doll = self.fine is not None and self.fine.tumbles
        if doll:        # 도는 몸이라 던진 쪽으로 돌아서지 않고, 멈칫하지도 않는다
            self._toss["t"] = now
            self._toss["fast"] = 0.0 if drop else math.hypot(vx, vy)
            self.fine.launch()
        elif vx:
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
        doll = "fast" in t
        t["vy"] += GRAVITY * dt
        t["x"] += t["vx"] * dt
        t["y"] += t["vy"] * dt
        left, top, right, _ = t["box"]
        k, vx = self._k, t["vx"]
        half = self.max_w * k / 2
        # 벽·천장·바 끝에 부딪히면 튕기기만 한다. 그림은 날아감 그대로 (11-22: 꽈당으로 안 바꾼다)
        if t["x"] < left + half:
            t["x"], t["vx"] = left + half, abs(t["vx"]) * WALL_BOUNCE
            if not doll:
                self._face(1)
        elif t["x"] > right - half:
            t["x"], t["vx"] = right - half, -abs(t["vx"]) * WALL_BOUNCE
            if not doll:
                self._face(-1)
        if t["y"] - self.height * k < top:
            t["y"], t["vy"] = top + self.height * k, abs(t["vy"]) * 0.5
        self._bar_end_hit(t, half)
        if self.fine is not None and vx * t["vx"] < 0:
            self.fine.bounced("벽튕김")
        settled = False
        if t["y"] >= t["floor"]:
            t["y"] = t["floor"]
            if t["vy"] > (HOP_LAST if doll else 260) and not t["flail"]:  # 바닥에 튕긴다 (허우적대며 떨어진 건 그대로 내려앉는다)
                t["vy"] = -t["vy"] * BOUNCE
                t["vx"] *= 0.75
                t["bounces"] += 1
                if doll:        # 눌린 채 잠깐 붙어 있다가 뜬다
                    t["t"] = now + min(0.1, 0.03 + abs(t["vy"]) * 0.00006)
                if self.fine is not None:
                    self.fine.bounced("바닥튕김")
            else:
                settled = True
        try:
            self._carry.move(t["x"], t["y"])
        except tk.TclError:
            pass
        if settled and t["flail"]:  # 화면 위쪽에서 허우적대며 떨어졌다: 땅에서 꽈당
            self._kapow_land(now)
        elif settled and doll and t["fast"] > cooldown_puppet.SPLAT and self.fine.flop("헉헉", 3600):      # 세게 던져졌다: 엎어졌다가 일어난다
            self._toss = None
            self.mode, self.target = "꽈당", None
            self._kapow = {"rise_at": now + SPLAT_LIE}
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
        if self.fine is not None and self.fine.flop("꽈당", 3600):
            self.until = now + 3600
            self._kapow = {"rise_at": now + KAPOW_LIE}
            return
        if self.motion != "꽈당":
            self._play("꽈당", 3600, busy=True, restart=True)
        self.until = now + 3600
        lie = KAPOW_LIE if self.fine is None or self.fine.shot is None else max(KAPOW_LIE, self._cycle())
        self._kapow = {"rise_at": now + lie}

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
            if self.fine is not None and self.fine.tumbles:
                self.until = now + (self.fine.rise(self.motion) or RISE_HOLD)
                return True
            n = pack.rise_steps(self.clip) if self.clip is not None else 0
            if n and len(self.frames) > n:
                self._rising = True
                self._refresh_frames()
                self.fi = len(self.frames) - n
                self.left_ms = self.frames[self.fi][1]
                self.until = now + sum(f[1] for f in self.frames[-n:]) / 1000 + RISE_HOLD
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
            rest = self.fine is not None and self.fine.rest()
            side = REST_SIDE if rest else wins.SIDE_IN
            sx = min(max(self._carry.at[0], l + side), r - side)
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

    def _fall_off(self) -> None:
        woke = self.fine is not None and self.fine.asleep
        self._start_toss(0.0, 0.0, drop=True)
        if woke:
            self.fine.startle()

    def _perching(self, now: float) -> bool:
        p = self._perch
        if p is None or self._carry is None:
            self._return_home()
            return True
        nap = self.fine is not None and self.fine.nap is not None
        if nap and self._behind:        # 전체 화면이 떴다: 그 위를 날아가지 않고 곧장 바 안에 가 있는다
            self._land()
            self.mode, self.x, self.y, self.busy, self.until = "", self.home_x, 0.0, False, 0
            self._play("서기", 1.2)
            return True
        if self._ticks % PERCH_CHECK == 0:
            rect = wins.rect_of(p["hwnd"])
            if rect is None or max(abs(a - b) for a, b in zip(rect, p["rect"])) > 2:
                self._fall_off()  # 앉은 창이 움직이거나 닫혔다: 떨어진다
                return True
        if nap:
            how = self.fine.resting(now)
            if how:
                self._fall_off() if how == "떨어짐" else self._hop_off()
                return True
        elif now - p["since"] > PERCH_SEC:
            self._hop_off()
            return True
        if now >= self.until:  # 앉아 있는 동안 내내 앉기 하나 (빌린 그림이어도 같은 것을 이어 둔다)
            self.until = now + 3.0
        return False

    # -------------------------------------------------- 냠냠 (사용량 막대 위에 놓음)
    def _eat(self) -> None:
        """사용량 막대 위에 놓였다: 먹기 그림 하나를 `EAT_SEC` 튼다. 먹기 칸이 비었으면 냠냠
        (서기 그림을 쭈그렸다 폈다 굽는다)."""
        self.mode = "냠냠"
        self.target = None
        now = self.now()
        if self._own("먹기"):
            self._play("먹기", EAT_SEC, busy=True, restart=True)
        else:
            frames = self._chew_frames()
            if frames:
                self._play_frames("냠냠", frames, EAT_SEC)
            else:
                self._play("서기", EAT_SEC, busy=True)
        self._eat_until = now + EAT_SEC

    def _chew_frames(self) -> list:
        """서기 한 장을 쭈그렸다 폈다 굽는다 (씹는 시늉)."""
        rest = self._rest()
        if rest is None:
            return []
        flip = self._flip(rest)
        key = ("chew", rest.key, flip)
        if key not in self._cache:
            out = []
            try:
                from PIL import ImageTk

                raw = self._raw_for(rest, flip)[0]
                if raw:
                    baked, _ = pack.bake([raw[0][0]], "쭈그러짐", 3)
                    fitted = pack.fit_frames(baked, self.height, 1.0, self._wide())
                    out = [(ImageTk.PhotoImage(im, master=self.c), int(ms * 0.6)) for im, ms in fitted]
            except Exception:  # noqa: BLE001 — 꾸밈일 뿐이다
                out = []
            self._cache[key] = out
        return self._cache[key]

    def _eating(self, now: float) -> bool:
        if now >= self._eat_until:  # 다 먹었다: 그대로 뛰어 돌아간다
            self.mode = ""
            self.vy += POKE_VY * 0.8
            if abs(self.x - self.home_x) > 2:
                self._go_home()
            else:
                self.busy = False
                self.until = 0
            return True
        return True

    # -------------------------------------------------- 휠 → 빙글
    def wheel(self, x: float | None, y: float | None, delta: int) -> None:
        if self.mode == "공" and self._hit(x, y):
            now = self._touched = self.now()
            self._spins = [t for t in self._spins if now - t <= SPIN_WINDOW] + [now]
            if len(self._spins) >= SPIN_FAINT:      # 너무 돌렸다: 풀리며 어질하다
                self._spins = []
                self.fine.ball_off()
            else:
                self.fine.pup.ball_push(330.0)
            return
        if not self._hit(x, y) or self.mode not in ("", "복귀", "봄") or self.held:
            return
        now = self.now()
        self._touched = now
        self._watch_armed = False
        if self.fun is not None:
            self.fun.touch()
        self._end_look()
        if self.fine is not None:
            self.fine.touch(x, y)
            self.fine.way = "위" if delta > 0 else "아래"
        self._spins = [t for t in self._spins if now - t <= SPIN_WINDOW] + [now]
        if len(self._spins) >= SPIN_FAINT:  # 너무 돌렸다: 어지러워 비틀댄다 (기절은 흔들기 3단계 전용)
            self._spins = []
            self._faint("헤롱")
            return
        if self.fine is not None and self._carry is None and self.fine.ball_on(len(self._spins)):
            self.mode = "공"
            self.target = self._ret = None
            self.y = self.vy = 0.0
            return
        if self.motion == "빙글" and self.busy:
            self.until = min(now + 3.0, self.until + 0.5)
            return
        if self._own("빙글"):  # 제 빙글 그림이 있으면 그것 (효과는 움직임.json 대로)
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
        clip = self.clip or self._rest()
        if clip is None:
            return []
        flip = self._flip(clip)
        key = ("spin", clip.key, flip, ccw)
        if key not in self._cache:
            out = []
            try:
                from PIL import Image, ImageTk

                raw = self._raw_for(clip, flip)[0]
                if raw:
                    baked, _ = pack.bake([raw[0][0]], "빙글", 2)
                    baked = baked[:-1]  # 끝의 쉬는 장면은 빼고 계속 돈다
                    if ccw:
                        baked = [(im.transpose(Image.FLIP_LEFT_RIGHT), ms) for im, ms in baked]
                    fitted = pack.fit_frames(baked, self.height, 1.0, self._wide())
                    out = [(ImageTk.PhotoImage(im, master=self.c), ms) for im, ms in fitted]
            except Exception:  # noqa: BLE001
                out = []
            self._cache[key] = out
        return self._cache[key]

    def _play_frames(self, motion: str, frames: list, seconds: float) -> None:
        """팩 후보가 아닌 장면(빙글·냠냠, 지금 그림을 돌리거나 굽은 것)을 튼다."""
        self.clip = None
        self.motion = motion
        self.frames = list(frames)
        self.loop_from = 0
        self.fi = 0
        self._fade_n = 0
        self._shown = False
        self.left_ms = self.frames[0][1] if self.frames else 200
        if self.frames:
            self.w = _width(self.frames[0])
            self._fence()
        self.until = self.now() + seconds
        self.busy = True
        self._dirty = True

    # -------------------------------------------------- 커서 (쳐다보기 · 갸웃 · 간지럼)
    def _cursor(self) -> tuple | None:
        """커서와 몸 가운데의 화면 자리 (px, py, cx, cy). 모르면 None."""
        try:
            if self.pointer is not None:
                px, py = self.pointer()
            else:
                if not self.c.winfo_viewable():
                    return None
                px, py = self.c.winfo_pointerxy()
            return (px, py, self.c.winfo_rootx() + self.x,
                    self.c.winfo_rooty() + self.y1 + self.y - self.height / 2)
        except (tk.TclError, TypeError, ValueError):
            return None

    def _watch(self, now: float) -> None:
        """커서가 가까이 오면 한 번 정해 떠날 때까지 그것 하나 (11-21 1모션).
        가까이 WATCH_LOOK 머물러야 쳐다보기, 몸 위에 HOVER_SEC 머물면 갸웃으로 오른다.
        그 전에는 그 자리에 멈춰 선다(`_freeze`). 그사이 문지르면 간지럼으로 올라간다."""
        at = self._cursor()
        if at is None:
            return
        px, py, cx, cy = at
        if self.fine is not None:
            self.fine.saw(now, px - cx, py - cy)
        if abs(px - cx) > WATCH_NEAR or abs(py - cy) > WATCH_NEAR:  # 커서가 갔다
            self._rub["x"] = None
            self._hover = None
            self._watch_armed = True
            if self._look is not None:
                saw = self._look.get("pick")
                self._end_look()
                if saw and self.fine is not None:
                    self.fine.after("떠남", "서기")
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
        if self.fine is not None:
            rubbed = self.fine.rub(px, py, cx, cy, now, rubbed)
        if look["pick"] == "간지럼":
            return
        if rubbed:  # 문질렀다: 간지럼으로 올라가 떠날 때까지 그대로
            self._pick_look("간지럼")
            return
        if self.fine is not None and (self.fine.playing or self.fine.staring):     # 사냥·눈싸움은 끝까지. 끝난 뒤부터 다시 센다
            look["since"] = max(look["since"], now - WATCH_LOOK / 2)
            self._hover = None
            self._freeze(now)
            return
        # 몸 위에 (조금 떨려도) HOVER_SEC 머물면 갸웃. 쳐다보기에서 한 단계 올라가는 것이라 1모션에 맞다
        tilt = self._hovering(px, py, cx, cy, now)
        if look["pick"] in (None, "쳐다보기") and tilt:
            self._pick_look("갸웃")
            return
        if look["pick"] is not None:
            if abs(px - cx) > 6 and not (self.fine is not None and self.fine.dizzy()):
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
            if self.mode == "놀이":  # 놀던 물건을 거두고 바 안으로
                self.fun.fold()
            if self.mode in ("기절", "끌림", "날기", "던짐", "꽈당", "헉헉", "앉음", "냠냠", "늘임", "공"):
                return  # 지금 손에 잡혀 있거나 뻗어 있거나 바 밖이다. 다음에 앱이 다시 알려 준다
            self._ret = None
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
        self._touched = self.now()
        self.target = None
        if woke:  # 눌러서 깨웠다: 깸 하나 (반기기는 안 잇는다, 1모션)
            self._wake()
            return
        welcome = "점프" if self._own("점프") else "인사"
        self.vy += POKE_VY
        self._play(welcome, WELCOME_SEC, busy=True)

    # -------------------------------------------------- 사용량
    def set_mood(self, mood: str) -> None:
        if mood == self._mood:
            return
        self._mood = mood
        if self.mode or self._interacting():  # 상호작용 중이면 그 일을 마친 뒤 새 기분으로
            return
        self.target = None
        self.until = 0  # 지금 동작을 끊고 새 분위기로 바로 다시 고른다
        self.busy = False

    def _interacting(self) -> bool:
        """누르기 반응처럼 mode 없이 도는 상호작용 그림을 트는 중인가."""
        return ((self.busy and self.motion in pack.INTERACT) or self._pending is not None or self.held
                or self._hop_at is not None or self.fine is not None and self.fine.sulking)

    def freed(self, left: float, shown) -> None:
        """한도가 풀렸고 아직 안 보여 줬다 (세부 자료가 있는 캐릭터만, `base.feel`). `left` 초 안에 사람이 보면 `shown()`."""
        self.fine.freed(left, shown)

    def celebrate(self) -> None:
        if self.mode or self._interacting():
            return
        self.vy += POKE_VY * 1.3
        self.target = None
        self._play("축하", 2.6, busy=True)

    # -------------------------------------------------- 그림
    def _raw_for(self, clip: pack.Clip, flip: bool, big: float = 1.0) -> tuple[list, int]:
        """후보 → ([(PIL RGBA, ms)], 되감을 자리), 바 높이에 맞춘 것 (굽기는 한 번만).
        `big` 은 떠 있는 창에 크게 태울 배수 (`_want_k`)."""
        big = float(big or 1.0) * self._size(clip)
        if self._reels is not None:
            reel = self._reels.get(*self._reel(clip, big, 1.0))
            return Raw(reel, flip), reel.loop
        wide = clip.effect in (*WIDE_FX, "헤롱")
        key = ("raw", clip.key, flip, big, wide and self._wide())
        if key not in self._cache:
            from PIL import Image
            width = self._wide(big) if wide else int(self.max_w * big)
            try:
                raw, loop_from = pack.load_clip(clip, int(self.height * big), width)
                if self._halo:
                    raw = [(pack.halo(im), ms) for im, ms in raw]
            except Exception:  # 깨진 그림 하나 때문에 위젯이 죽으면 안 된다
                raw, loop_from = [], 0
            if flip:
                raw = [(im.transpose(Image.FLIP_LEFT_RIGHT), ms) for im, ms in raw]
            self._cache[key] = (raw, loop_from)
        return self._cache[key]

    def _size(self, clip: pack.Clip) -> float:
        """그림에 적힌 크기. 바 안과 바 옆에서 노는 동안은 바의 높이를, 떨어져 바에 누웠거나 숨을 고르는 동안은
        `OUT_UP` 을 더한 높이를 못 넘는다."""
        if self.fine is not None and self.fine.loads(clip):
            return 1.0      # 판째 한 배율이라 따로 줄이지 않는다
        free = self._carry is not None and not (self.fun is not None and self.fun.out)
        if free and self.mode in ("꽈당", "헉헉"):
            return min(clip.size, (self.y1 - self.y0 + cooldown_play.TUNE.OUT_UP + 0.01) / self.height)
        return clip.size if free else min(1.0, clip.size)

    def _reel(self, clip: pack.Clip, big: float, size: float | None = None) -> tuple:
        """창고에서 찾을 이름과, 없으면 그림을 푸는 일 (다른 스레드에서 돈다: 여기서 Tk 를 부르지 않는다)."""
        wide = clip.effect in (*WIDE_FX, "헤롱")
        big = k = float(big or 1.0) * (self._size(clip) if size is None else size)
        whole = self.fine is not None and self.fine.loads(clip)
        width, height, halo = self._wide(k) if wide or whole else int(self.max_w * k), int(self.height * k), self._halo
        read = self.fine.frames if whole else pack.load_clip

        def make():
            raw, loop_from = read(clip, height, width)
            return ([(pack.halo(im), ms) for im, ms in raw] if halo else raw), loop_from

        return (clip.key, clip.effect, big, width), make

    def _warm(self, clip: "pack.Clip | None", big: float = 1.0, now: bool = True) -> None:
        """곧 틀 그림을 미리 풀어 둔다."""
        if clip is not None and self._reels is not None:
            self._reels.ask(*self._reel(clip, big), now=now)

    def _ready(self, clip: "pack.Clip | None") -> bool:
        """멈칫하지 않고 바로 틀 수 있나."""
        return clip is None or self._reels is None or self._reels.ready(*self._reel(clip, 1.0))

    def _calmly(self, clip: "pack.Clip", play) -> None:
        """평소 그림을 튼다(`play`). 아직 안 풀렸으면 지금 그림으로 서서 기다렸다가 풀린 틱에 튼다.
        ★ 틱 안에서 풀면 그동안 바가 통째로 멈춘다 (12-28 실측: 곰 잠옷 밀기 한 틱이 57~155ms)."""
        if self._ready(clip):
            play()
        else:
            self._later = clip, play, self.now() + LATE_MAX

    def _late(self, now: float) -> bool:
        """기다리던 그림이 풀렸으면 튼다."""
        clip, play, end = self._later
        if now < end and not self._ready(clip):
            return False
        self._later = None
        play()
        return True

    @staticmethod
    def drag_k() -> float:
        return CARRY_K

    def _frames_for(self, clip: pack.Clip, flip: bool, solid: bool = False,
                    big: float = 1.0) -> tuple[list, int]:
        """후보 → ([(PhotoImage, ms)], 되감을 자리). `solid` 는 떠 있는 창에 태울 그림(알파 반 자름)."""
        if self._reels is not None:
            reel = self._reels.get(*self._reel(clip, big))
            return self._reels.cels(reel, flip, solid), reel.loop
        key = (clip.key, flip, solid, big, self._size(clip), self._wide())
        if key not in self._cache:
            from PIL import ImageTk
            raw, loop_from = self._raw_for(clip, flip, big)
            self._cache[key] = ([(ImageTk.PhotoImage(carry.solid(im) if solid else im, master=self.c), ms)
                                 for im, ms in raw], loop_from)
        return self._cache[key]

    def _flip(self, clip: "pack.Clip | None" = None) -> bool:
        return pack.flips(clip or self.clip, self.dir > 0, self.right)

    def _refresh_frames(self) -> None:
        if self.clip:
            self.frames, self.loop_from = self._frames_for(self.clip, self._flip())
            if self.frames:
                self.w = _width(self.frames[0])
                self._fence()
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

            old = self._raw_for(old_clip, self._flip(old_clip))[0]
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
        n = len(pack.candidates(self.name, motion, self.root, layer=self._layer()))
        keep = max(0, min(n - 1, n // 2))
        return self._recent.get(motion, [])[-keep:] if keep else []

    def _play(self, motion: str, seconds: float | None = None, busy: bool = False,
              restart: bool = False, once: bool = False) -> None:
        # 상호작용은 빌린 그림이어도 늘 같은 것 (누를 때마다 다른 그림이 나오지 않게)
        clip = self._pick(motion, stable=motion in pack.INTERACT)
        if clip is None:
            return
        self._play_clip(motion, clip, seconds, busy, restart, once=once)

    def _play_clip(self, motion: str, clip: pack.Clip, seconds: float | None = None,
                   busy: bool = False, restart: bool = False, fade: bool = False,
                   once: bool = False) -> None:
        """`once` 면 한 번만 틀고 마지막 장면에 멈춘다 (되감지 않는다)."""
        self._shown = False
        self._later = None      # 다른 그림이 먼저 나왔다
        if clip != self.clip or motion != self.motion or restart:
            if self.fine is not None:
                once = self.fine.begun(motion, clip, once, fade)
            self._once, self._rising = once, False
            old_clip = self.clip
            old_fi = self.fi - self._fade_n
            self.clip, self.motion = clip, motion
            hist = self._recent.setdefault(motion, [])
            hist.append(clip.key)
            del hist[:-pack.MAX_PER_MOTION]
            self._fade_n = 0
            self._refresh_frames()
            self.fi = 0
            if fade and old_fi >= 0 and old_clip is not None and old_clip.key != clip.key \
                    and not (self.fine is not None and self.fine.cuts(old_clip, clip)):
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
        return sum(f[1] for f in real) / 1000 if len(real) > 1 else 0.0

    def _show(self, motion: str, want: float, clip: pack.Clip | None = None) -> None:
        """평소 그림 하나를 넉넉히 둔다: `want` 초쯤, 움직이는 그림은 바퀴가 끝나는 데까지."""
        if clip is None:
            clip = self._pick(motion)
            if clip is None:
                return
        self._calmly(clip, lambda: self._show_clip(motion, want, clip))

    def _show_clip(self, motion: str, want: float, clip: pack.Clip) -> None:
        self._play_clip(motion, clip, 1.0, busy=True, fade=True)
        cyc = self._cycle()
        if cyc > 0:
            n = max(1, math.ceil(want / cyc - 1e-6))
            while n > 1 and n * cyc > SHOW_MAX:
                n -= 1
            want = n * cyc
        self.until = self.now() + want + self._fade_n * FADE_MS / 1000
        self._shown = True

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
        return self.x0 + self.w / 2, self.reach() - self.w / 2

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
        if self.fine is not None and not self.mode and self._mood not in ("잠", "오류") and self.fine.sulks():
            return
        if self.mode == "자리비움" or self._mood in ("잠", "오류"):
            if abs(self.x - self.home_x) > 2:
                self.target = self.home_x
            elif self.mode == "자리비움":
                self._play("자리비움", 3.0)
            elif self._mood == "잠":
                self._play("잠", 3.0)
            else:
                self._play("서기", 2.0)
            return
        if self.fine is not None:
            self._quiet(now, lo, hi)
            return
        if self._mood == "허둥" and hi > lo:  # 허둥댈 땐 쉬지 않고 오간다
            self.target = random.uniform(lo, hi)
            return
        idle, stroll, wave, _speed, bored = STYLE.get(self._mood, STYLE["여유"])
        finished = self.clip if self._shown and self.motion in SHOWS else None
        self._shown = False
        if finished is not None:
            # 평소 그림 하나가 끝났다: 「다음」이 있으면 대개 거기서 바로 잇고, 아니면 서기 한 장으로 쉰다
            if random.random() < pack.NEXT_RATE:
                nxt = pack.next_clips(self.name, finished, self.root, layer=self._layer())
                if nxt:
                    m, c = random.choice(nxt)
                    if m != "걷기":
                        self._show(m, self._want(m, idle), c)
                        return
                    if hi > lo:
                        self._walk_clip = c
                        self.target = random.uniform(lo, hi)
                        return
            rest = self._rest()
            if rest is not None and rest.key != finished.key:
                sec = random.uniform(REST_MIN, REST_MAX)
                self._calmly(rest, lambda: self._play_clip("서기", rest, sec, fade=True))
                return
        if self.fun is not None and self.fun.stroll(now):  # 오른쪽 끝으로 옷장을 보러 간다
            return
        if abs(self.x - self.home_x) > 2 and random.random() < 0.5:
            self.target = self.home_x  # 거닐다가 집으로 돌아온다
            return
        r = random.random()
        if now - self._touched > bored and r < 0.2 and self._own("딴짓"):
            self._show("딴짓", self._want("딴짓", idle))
        elif r < 0.2 + wave and self._own("인사"):
            self._show("인사", self._want("인사", idle))
        elif r < 0.2 + wave + stroll and hi > lo:
            if random.random() < PUSH_P:  # 왼쪽 끝 사용량 막대까지 가서 밀어 본다
                self.target = lo
                self._push_next = True
                if self.fun is not None:
                    self._warm(self._pick("밀기", stable=True))     # 가는 동안 풀어 둔다
            else:
                self.target = random.uniform(lo, hi)
        elif (self._mood == "여유" and r < 0.2 + wave + stroll + JOY_P
              and self._own("점프")):
            self._show("점프", 0.5)
        else:
            self._show("서기", self._want("서기", idle))

    def _quiet(self, now: float, lo: float, hi: float) -> None:
        """세부 자료가 있는 캐릭터의 평소: 오래 앉아 있고, 가끔 딴짓하거나 거닌다. 급하면 몇 분에 한 번 잠깐 허둥댄다."""
        self._shown = False
        if self._mood != "허둥":
            self._rush_at = self._rush_end = 0.0
        elif not self._rush_at:
            self._rush_at = now + random.uniform(*RUSH_GAP)
        elif now >= self._rush_at and hi - lo > 4:
            if not self._rush_end:
                self._rush_end = now + RUSH_SEC
            room = (self._rush_end - now) * 1000 / TICK_MS * HURRY      # 끝날 때까지 갈 수 있는 거리
            if room > 8:
                far = lo if self.x - lo > hi - self.x else hi
                self.target = self.x + max(-room, min(room, far - self.x)) * random.uniform(0.7, 1.0)
                return
            self._rush_at, self._rush_end = now + random.uniform(*RUSH_GAP), 0.0
        rest = random.uniform(*REST_LONG)
        if self._mood == "허둥":
            rest = max(3.0, min(rest, self._rush_at - now))
        rested = self.motion == "서기" and self.clip is not None
        if rested:
            if self.fun is not None and self.fun.stroll(now):  # 오른쪽 끝으로 옷장을 보러 간다
                return
            r = random.random()
            if r < STIR_P:
                bored = now - self._touched > STYLE["여유"][4]
                for m in ("딴짓", "인사") if bored and random.random() < 0.6 else ("인사", "딴짓"):
                    if self._own(m):
                        self._show(m, SHOW_MIN)
                        return
            elif r < STIR_P + STROLL_P and hi > lo:
                far = STROLL_SEC * 1000 / TICK_MS * self._walk_speed()
                if abs(self.x - self.home_x) > 2 and random.random() < 0.5:
                    self.target = self.home_x
                elif random.random() < PUSH_P and self.x - lo <= far:
                    self.target, self._push_next = lo, True
                    if self.fun is not None:
                        self._warm(self._pick("밀기", stable=True))
                else:
                    self.target = random.uniform(lo, hi)
                self.target = max(self.x - far, min(self.x + far, self.target))
                return
            self.until, self.busy = now + rest, True      # 그 자세 그대로 더 쉰다
            return
        clip = self._pick("서기")
        if clip is None:
            self.until = now + 1.0
            return
        self._calmly(clip, lambda: self._play_clip("서기", clip, rest, busy=True, fade=True))

    def _hurried(self) -> bool:
        """허둥대며 뛰는 중인가."""
        return self._mood == "허둥" and (self.fine is None or self._rush_end > 0)

    @staticmethod
    def _want(motion: str, idle: tuple[float, float]) -> float:
        if motion == "서기":
            return random.uniform(*idle)
        if motion == "점프":
            return 0.5
        return random.uniform(SHOW_MIN, SHOW_MIN + 2.0)

    def _walk_motion(self) -> str:
        """걸어 움직일 때 틀 동작. 돌아갈 때·허둥댈 때는 뛰기(그림이 없으면 pack 이 걷기·서기를 빌린다)."""
        if self.mode == "복귀" or self._aside():
            return "뛰기"
        if self._hurried():
            if self._own("뛰기"):
                return "뛰기"
            return "허둥" if self._own("허둥") else "걷기"
        return "걷기"

    def _walk_speed(self) -> float:
        if self._hurried():
            return HURRY
        return STYLE.get(self._mood, STYLE["여유"])[3] * (ASIDE_K if self._aside() else 1)

    def _aside(self) -> bool:
        """오른쪽 끝에서 옷장이 나올 자리를 비켜 주는 길인가."""
        return self.fun is not None and self.fun.to_closet == "비킴"

    def _advance(self, ms: float) -> bool:
        if len(self.frames) < 2 or self.fine is not None and self.fine.on_grid():
            return False
        self.left_ms -= ms
        moved = False
        end = len(self.frames) - self._cut
        if end <= self.loop_from:
            end = len(self.frames)
        while self.left_ms <= 0:
            if self.fi == len(self.frames) - 1 and self.loop_from == self.fi:  # 마지막 장면에 멈춘다
                self.left_ms = 0.0
                return moved
            self.fi += 1
            if self.fi >= end:
                self.fi = self.loop_from if self.loop_from < len(self.frames) else 0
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
        self._end_look()
        self._pending = self._hold_show = self._hop_at = None
        if motion != "기절":
            self._play(motion, DIZZY_SEC.get(motion, 1.0), busy=True)
            return
        self._play("기절", FAINT_SEC, busy=True, restart=self.motion != "기절")
        self._egg_soon()

    def step(self, now: float | None = None) -> bool:
        """한 틱. 그릴 게 바뀌었으면 참. 앱은 `_tick` 으로 40ms 마다, 시험은 직접 부른다."""
        now = self.now() if now is None else now
        if self.fun is not None:
            self.fun.pulse(now)
        if self.fine is not None:
            return self._step_fine(now)
        if self._carry is None:
            return self._step(now)
        self._out_prev = self._carry.at
        self._ease_size(now - self._last)
        dirty = self._step(now)
        if self._carry is not None:
            self._carry.cover(self._out_rect())  # 잡기 창을 새 자리로 (잡을 수 없는 때면 걷는다)
        return dirty

    def _step_fine(self, now: float) -> bool:
        if self._carry is not None:
            self._out_prev = self._carry.at
            self._ease_size(now - self._last)
        dirty = self._step(now)
        dirty = self.fine.tick(now) or dirty
        if self._carry is not None:
            self._carry.cover(self._out_rect())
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
        if self._egg_due is not None or self._egg is not None or self._dino_at is not None or self._open_at:
            if self._step_egg(now):
                self._egg_dirty = True
            if self._dino_at is not None:  # 공룡으로 서 있다: 캐릭터는 숨어 쉰다
                return True
        if self._hold_strip(now) or self._hold_morph(now):
            return True
        dirty = self._advance(dt * self._pace) or self._shaking(now) > 0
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
        if self.mode == "냠냠":
            dirty = self._eating(now) or dirty
        if self.mode != "끌림" and (abs(self.y) > 0.05 or abs(self.vy) > 0.05):
            self.vy = (self.vy - self.y * SPRING_K) * SPRING_DAMP
            self.y = max(self.y + self.vy, -(self.y1 - self.y0) * 0.35)
            if abs(self.y) <= 0.05 and abs(self.vy) <= 0.05:
                self.y = self.vy = 0.0
            dirty = True
        if self.mode == "늘임":
            return self._pulling(now) or dirty
        if self.mode == "공":
            self.fine.ball_tick(now)
            return True
        if self.mode == "놀이":
            return self.fun.play_tick(now, dt / 1000) or dirty
        speed = self._walk_speed()
        if self._later is not None and (self.mode or self._look is not None or self._interacting()):
            self._later = None  # 그사이 다른 일이 생겼다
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
                if self._carry is not None:  # 바 옆에서 놀다 체념했다
                    self._return_home()
        elif self.mode in ("끌림", "냠냠") or self.held:
            pass
        elif self._later is not None:
            dirty = self._late(now) or dirty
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
                if self.fine is not None:
                    self.fine.after("돌아옴", "서기")
            dirty = True
        elif self.target is not None and not self.busy:
            d = self.target - self.x
            if abs(d) <= speed:
                self.x, self.target = self.target, None
                self.until = 0
                self._walk_clip = None
                if self.mode == "복귀":
                    self.mode = ""
                # 사용량 막대 끝에 닿았다: 민다 (가다가 다른 일로 끊겼다 다른 곳에 닿은 것은 아님)
                if self._push_next and not self.mode and abs(self.x - self._bounds()[0]) < 1:
                    self._face(-1)
                    push = self._pick("밀기", stable=True)
                    if push is not None:
                        self._calmly(push, lambda: self._play_clip("밀기", push, PUSH_SEC, busy=True))
                self._push_next = False
                if self.fun is not None:
                    self.fun.arrived()
            else:
                self._face(1 if d > 0 else -1)
                walk = self._walk_motion()
                clip = None
                if walk == "걷기" and self._walk_clip is not None:
                    clip = self._walk_clip if self.clip != self._walk_clip else None
                elif self.motion != walk:
                    clip = self._pick(walk)
                if clip is not None:
                    self._calmly(clip, lambda: self._play_clip(walk, clip, 60))
                if self._later is None:     # 걷는 그림이 나온 다음에 움직인다 (선 채로 미끄러지지 않게)
                    self.x += speed if d > 0 else -speed
            dirty = True
        elif now >= self.until and self.mode != "봄":
            self.busy = False
            self._choose(now)
            dirty = True
        self._fence()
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
            rest = self._rest()
            if rest is not None:
                self._play_clip("서기", rest, random.uniform(REST_MIN, REST_MAX))
            if self.fine is not None:
                self.fine.after("돌아옴", "서기")
        return True

    def _tick(self, gen: int) -> None:
        if gen != self._gen or not self.c.winfo_exists():
            if self.fun is not None:
                self.fun.close()
            if self._reels is not None and (self.fun is not None or self.fine is not None):
                self._reels.close()
            return
        try:
            if self.step() or self._dirty or not self._items:
                self._dirty = False
                self._draw()
            if self._egg_dirty:
                self._egg_dirty = self._egg is not None or self._dino_at is not None
                self._draw_egg()
        except Exception as e:  # noqa: BLE001  ★ 틱이 끊기면 떠 있던 물건과 캐릭터가 화면에 그대로 남는다
            self._stumble(e)
        finally:
            try:
                self.c.after(TICK_MS, lambda: self._tick(gen))
            except tk.TclError:     # 앱이 닫히는 중
                pass

    def _stumble(self, e: Exception) -> None:
        """틱에서 예외가 났다: 놀던 것을 거두고 다음 틱을 잇는다. 같은 예외는 한 번만 앱 기록에 남긴다."""
        if self.fun is not None:
            try:
                self.fun.fold()
            except Exception:  # noqa: BLE001
                self.fun.things.close_all()
        if self._carry is not None and self.mode != "끌림":     # 화면 어딘가에 멈춰 있지 않게
            self._land()
            self.mode, self.x, self.y, self.vy = "", self.home_x, 0.0, 0.0
        if repr(e) != self._tripped:
            self._tripped = repr(e)
            raise e

    def _draw(self) -> None:
        if not self.frames:
            return
        if self._carry is not None:
            self._draw_carried()
            return
        bent = self.fine.image(1.0, 1.0) if self.fine is not None else None
        img = self._img = bent[0] if bent and bent[0] else self.frames[self.fi % len(self.frames)][0]
        x, y = self.x, self.y1 + self.y + (2 if self.held else 0)
        if bent:
            x, y = x + bent[1], y + bent[2]
        shake = self._shaking(self.now())
        if shake > 0:  # 곧 변신한다: 틱마다 좌우로
            x += max(1.0, MORPH_SHAKE * shake) * (1 if self._ticks % 2 else -1)
        hide = self._dino_at is not None  # 공룡이 서 있는 동안 캐릭터는 숨는다
        for canvas, dx, dy in self._views():
            under = canvas is not self.c
            try:
                item = self._items.get(canvas)
                if item is None or not canvas.type(item):
                    item = canvas.create_image(x - dx, y - dy, image=img, anchor="s", tags=TAG)
                    self._items[canvas] = item
                else:
                    canvas.itemconfigure(item, image=img)
                    canvas.coords(item, x - dx, y - dy)
                canvas.itemconfigure(item, state="hidden" if hide else "normal")
                if under:
                    canvas.tag_lower(item)  # 알림 칸에서는 글자 아래에 깐다
                else:
                    canvas.tag_raise(item)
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
        bent = self.fine.image(self._want_k(), self._k) if self.fine is not None else None
        img = bent[0] if bent else self._out_image()
        if img is None:
            return
        self._img = img
        try:
            if not cv.find_withtag(TAG):
                cv.create_image(self._carry.ax, self._carry.ay, image=img, anchor="s", tags=TAG)
            else:
                cv.itemconfigure(TAG, image=img)
            if self.fine is not None:
                cv.coords(TAG, self._carry.ax + (bent[1] if bent else 0), self._carry.ay + (bent[2] if bent else 0))
            if self.fun is not None:
                cv.itemconfigure(TAG, state="hidden" if self.fun.gone else "normal")
        except tk.TclError:
            pass
