"""
공룡 점프 — 클로디가 공룡으로 변신해 달리는 미니게임의 **규칙** (Tk 없음)
======================================================================
크롬이 인터넷이 끊기면 띄우는 그 공룡 게임을 그대로 옮겼다. 클로디를 **아주 오래 꾹 누르면**
(끝까지 납작해진 뒤로도 더) 공룡으로 변신하고, **창을 새로 띄우지 않고 그 자리가 판이 된다**
(PC 는 위젯 자체가, 폰은 앱 첫 화면의 게이지 자리가). 모자라면 판 크기만큼 늘어난다.

- **그림표(도트)·수치·규칙이 전부 여기 한 곳이다.** 그리는 쪽(PC `windows/cooldown_dino_view.py`,
  폰 `dino/DinoView.kt`)은 여기서 정한 것을 옮겨 그리기만 한다.
  ★ 폰은 이 파일을 **생성기**(`android/art/make_claudi_icon.py`)로 읽어 그림표와 수치를
  `DinoSpec.kt` 로 뽑는다. 수치·그림을 고쳤으면 그 스크립트를 다시 돌린다.
  규칙(아래 `Game`)은 `DinoGame.kt` 가 손으로 옮긴 것이라 **고치면 거기도 같이 고친다.**
- 수치는 크롬 원본(Runner·Trex·Obstacle config)에서 왔다. 판이 600×150 이고 한 프레임이
  1/60초인 것도 같다. 달라진 것만 적는다:
  · 판 너비는 바뀔 수 있다(`Game(width=)`, PC 위젯 판은 위젯 너비 · 최소 `MIN_W`).
  · 공룡이 조금 작다(38px, 크롬 47px). 머리가 **클로디 머리**(9칸, 모서리 깎음)라서.
  · 충돌은 상자가 아니라 **도트 칸끼리**(`hits`) 본다. 그림이 도트 표라 그대로 쓰면 된다.
  · 새는 높이가 셋(`BIRD_LIFTS`) — 낮은 것은 뛰어넘고, 가운데는 숙이거나 뛰고, 높은 것은 지나간다.
    폰은 가운데를 뺀 둘(`BIRD_LIFTS_TOUCH`, `touch=True`) — 크롬도 휴대폰에선 그렇다.
- 크롬에 없는 것(11-11): 낮↔밤이 1.5초에 걸쳐 서서히 바뀐다(`night_mix`).
- 크롬에 없는 것(12-18): 점수에 따라 **배경·장애물 그림만** 여섯 단계로 바뀐다(`STAGES`, 2600점마다 다시).
  판정은 선인장·새 칸 그대로이고 난수도 안 쓴다. 풍경 높이 표·흩뿌린 자리(`LAND`·`STARS`…)도 여기 있다.
  ★ 보호막·날개 아이템(11-11~12)은 v0.71 에서 뺐다(쓰는 사람 지시, PC·폰 둘 다). 되살리지 말 것.
- 그리는 쪽이 이펙트를 터뜨릴 수 있게 판에서 일어난 일을 `Game.events` 에 적는다(뛰기·착지·부딪힘…).
- 한 걸음(`step`)이 1/60초다. 그리는 쪽은 흐른 시간만큼 `step` 을 불러 맞춘다.
- 난수는 `random.Random(seed)` 하나만 쓴다. 같은 씨앗이면 같은 판이 나온다(확인용).

확인: `python pc/cooldown_dino.py` — 알아서 뛰는 공룡으로 판을 몇 번 돌려 점수를 본다.
"""

from __future__ import annotations

import math
import random

# ---------------------------------------------------------------- 판
FPS = 60                # step 한 번 = 1/60초
W, H = 600, 150         # 판 크기 (px) — 크롬과 같다. 폰은 이 판을 화면 너비에 맞춰 늘린다
MIN_W = 460             # PC 위젯이 판이 될 때 이보다 좁으면 넓힌다 — 장애물이 보이고 닿기까지 틈이 모자라다
                        # (넓은 슬림 바 460 이 그대로 들어간다. 좁은 바·카드는 넓어진다)
GROUND = 138            # 발이 닿는 선 (y)
U = 2                   # 도트 한 칸 (px) — 위젯의 클로디와 같은 칸
DINO_X = 40             # 공룡 그림 왼쪽 끝 (꼬리 끝)

# ---------------------------------------------------------------- 달리기
SPEED0 = 6.0            # 처음 속도 (px/프레임)
SPEED_MAX = 13.0
ACCEL = 0.001           # 프레임마다 이만큼 빨라진다 (6 → 13 까지 약 2분)
CLEAR_FRAMES = 180      # 시작하고 이만큼(3초)은 장애물이 없다
SCORE_COEF = 0.025      # 달린 거리 × 이것 = 점수

# ---------------------------------------------------------------- 뛰기
# 누르고 있는 동안은 높이 오르고, 일찍 떼면 낮게 뛴다(크롬과 같다).
GRAVITY = 0.6
JUMP_V = 10.0           # 뛰어오르는 속도 (+ 지금 속도/10)
DROP_V = 5.0            # 떼면 오르는 속도를 여기까지 꺾는다
MIN_JUMP = 30           # 떼도 이만큼은 오른다 (px)
MAX_JUMP = 63           # 누르고 있어도 이 높이에서 오르기를 꺾는다
FAST_DROP = 3           # 뛰는 중에 ↓ 를 누르면 이 배로 빨리 떨어진다

# ---------------------------------------------------------------- 장애물
GAP_COEF = 0.6
GAP_MAX = 1.5           # 틈은 최소 틈의 1~1.5배 사이
MAX_GROUP = 3           # 선인장은 셋까지 붙어 나온다
MAX_DUP = 2             # 같은 종류는 셋 연달아 안 나온다
BIRD_LIFTS = (0, 22, 42)  # 새 그림 아래끝의 높이 — 뛰어넘기 · 숙이거나 뛰기 · 그냥 지나감
# 폰(손가락)에서는 가운데 높이를 뺀다 — 크롬도 휴대폰에선 새가 두 높이뿐이다(숙일 단추가 없어서).
BIRD_LIFTS_TOUCH = (0, 42)
BIRD_WOBBLE = 0.8       # 새는 제 속도가 조금씩 다르다 (±)

# ---------------------------------------------------------------- 그 밖
IDLE_EXIT = 20 * FPS    # 기다림·부딪힘·멈춤으로 이만큼(20초) 아무도 안 누르면 판을 접고 돌아간다
OVER_WAIT = 45          # 부딪힌 뒤 이만큼(0.75초)은 누르기를 안 받는다 (눌러 대다 바로 다시 시작되지 않게)
RUN_BEAT = 5            # 이 프레임마다 발을 바꾼다 (12fps)
FLAP_BEAT = 10          # 새가 날갯짓을 바꾸는 프레임
BLINK_EVERY = (120, 300)  # 기다리는 동안 눈 깜빡이는 사이 (프레임)
FLASH_EVERY = 100       # 이 점수마다 점수가 반짝인다
FLASH_FRAMES = 60
NIGHT_EVERY = 700       # 이 점수마다 밤이 온다
NIGHT_FRAMES = 720      # 밤은 12초
NIGHT_FADE = 90         # 낮↔밤이 이만큼(1.5초)에 걸쳐 서서히 바뀐다 (밤 12초 안에서 앞뒤로)

CEILING = 4             # 공룡 그림 위끝이 이 y 보다 위로는 못 간다
CLOUD_MAX = 6
CLOUD_GAP = (100, 400)
CLOUD_SKY = (32, 72)    # 구름이 뜨는 높이 (y) — 점수 글자(위 30px)와 안 겹치게
CLOUD_SPEED = 0.2       # 달리는 속도의 이만큼으로 흐른다

# ---------------------------------------------------------------- 그림 (도트 표)
# `#` 한 칸이 U px. 방향은 전부 **오른쪽을 본다**(달리는 쪽).
#
# 공룡 — **머리가 클로디 머리다**(9칸, 위 모서리 깎음). 크롬 공룡의 몸·꼬리·팔에 클로디
# 머리를 얹었다. 눈은 표에 없고 `DINO_EYE` 칸을 바탕색으로 파낸다(클로디 `EYES` 와 같은 결).
DINO_BODY = (
    "............#####..",
    "...........#######.",
    "..........#########",
    "..........#########",
    "..........#########",
    "..........#########",
    "..........######...",
    "#........#######...",
    "#.......#########..",
    "##.....#########.#.",
    "###...##########...",
    "###############....",
    ".#############.....",
    "..###########......",
    "...#########.......",
    "....#######........",
)
DINO_LEGS = {
    "stand": ("....###..###.......", "....##....##.......", "....##....##......."),
    "run1": ("....###..###.......", "....##.....##......", "...........##......"),
    "run2": ("....###..###.......", "....##....##.......", "....##............."),
}
# 숙이기 — 납작하게 엎드려 머리를 앞으로 내민다
DINO_DUCK = (
    "........................#####..",
    "#......................#######.",
    "##.......############.#########",
    ".###..#########################",
    "..#############################",
    "...##########################..",
    "....#######################....",
)
DINO_DUCK_LEGS = {
    "duck1": ("......###.....###..............", "......##......##..............."),
    "duck2": ("......###.....###..............", ".......##.....##..............."),
}
# 눈 — (칸, 줄). 서 있을 때와 숙였을 때 자리가 다르다.
DINO_EYE = {
    "open": ((12, 2), (13, 2), (12, 3), (13, 3)),
    "blink": ((12, 3), (13, 3)),
    "dead": ((11, 2), (13, 2), (12, 3), (11, 4), (13, 4)),   # X
}
DUCK_EYE = {
    "open": ((25, 2), (26, 2), (25, 3), (26, 3)),
    "blink": ((25, 3), (26, 3)),
    "dead": ((24, 1), (26, 1), (25, 2), (24, 3), (26, 3)),
}

# 선인장 — 작은 것(8×17)과 큰 것(12×25). 여럿이 붙어 나올 땐 하나 걸러 좌우를 뒤집는다.
CACTUS_S = (
    "...##...",
    "..####..",
    "..####..",
    "..####.#",
    "#.####.#",
    "#.####.#",
    "#.######",
    "#.#####.",
    "######..",
    ".#####..",
    "..####..",
    "..####..",
    "..####..",
    "..####..",
    "..####..",
    "..####..",
    "..####..",
)
CACTUS_L = (
    ".....##.....",
    "....####....",
    "....####....",
    "....####....",
    "....####..#.",
    "....####.###",
    "##..####.###",
    "##..####.###",
    "##..####.###",
    "##..####.###",
    "##..####.###",
    "##..#######.",
    "##..######..",
    "##..####....",
    "########....",
    ".#######....",
    "....####....",
    "....####....",
    "....####....",
    "....####....",
    "....####....",
    "....####....",
    "....####....",
    "....####....",
    "....####....",
)
# 새 — 날개를 올렸다 내렸다. 두 장의 높이를 같게(10줄) 잡아 `BIRD_LIFTS` 가 그림 아래끝을 가리킨다.
# 눈은 `BIRD_EYE` 칸을 바탕색으로 파낸다.
BIRD = (
    (
        "......#...............",
        "......##..............",
        "......###.............",
        "......####............",
        "....#######...........",
        "..###########.........",
        "##############........",
        "..#################...",
        ".......#############..",
        "........#########.....",
    ),
    (
        "......................",
        "......................",
        "......................",
        "....#######...........",
        "..###########.........",
        "##############........",
        "..#################...",
        ".......#############..",
        "......#####...........",
        "......###.............",
    ),
)
BIRD_EYE = ((4, 6), (4, 5))   # 장마다 눈 자리 (날개를 내린 장은 몸이 한 줄 위다)

CLOUD = (
    "......####......",
    "....########....",
    "..############..",
    "################",
)

# 공룡알 — **폰에서 게임으로 들어가는 문**(2026-09-26). 폰은 홈 화면에서 길게 누르기를 런처가
# 채 가므로, 클로디를 **마구 두드려 기절시키면 깨어날 때 알이 굴러 나오고**, 알을 톡톡 두드려
# 깨면(`EGG_CRACKS` 단계 뒤 한 번 더) 공룡이 나와 판이 된다. PC 는 '아주 오래 꾹' 그대로다.
# 칸: `o` 테두리 · `#` 껍데기 · `*` 코랄 점. 금은 테두리 색으로 칸을 덮어 그린다(지그재그로 번진다).
EGG = (
    "...ooo...",
    "..o###o..",
    "..o#*#o..",
    ".o#####o.",
    ".o*###*o.",
    "o#######o",
    "o###*###o",
    "o#*####*o",
    "o#######o",
    ".o##*##o.",
    "..ooooo..",
)
EGG_CRACKS = (
    ((1, 5), (2, 6), (3, 5)),               # 한 번 두드림 — 왼쪽에 금
    ((4, 6), (5, 5), (6, 6), (7, 5)),       # 두 번 — 금이 가로질러 번진다 (세 번째에 깨진다)
)
EGG_SPLIT = 6           # 깨질 때 이 줄 위(뚜껑)가 튀어 오르고 아래(밑동)는 남는다

# 닫기 — 판 왼쪽 위 구석. 글자 대신 도트 ✕ (누르는 자리는 `CLOSE_HIT` 로 넉넉히)
CLOSE = (
    "#...#",
    ".#.#.",
    "..#..",
    ".#.#.",
    "#...#",
)
CLOSE_AT = (10, 10)     # 그림 왼쪽 위 (px)
CLOSE_HIT = 30          # 판 왼쪽 위에서 이만큼(px) 안을 누르면 닫는다

# 다시 하기 — 둥근 화살표
RESTART = (
    "...#####...",
    "..#.....#..",
    ".#.......#.",
    "#.........#",
    "#..........",
    "#.......###",
    "#........##",
    ".#......#.#",
    "..#.....#..",
    "...#####...",
)


def runs(rows: tuple[str, ...], flip: bool = False, ch: str = "#") -> list[tuple[int, int, int, int]]:
    """도트 표를 **줄마다 이어진 칸 덩이**로 — `(x, y, w, h)` px. 그리기와 충돌이 같이 쓴다.
    `ch` 를 주면 그 글자 칸만(단계 그림의 둘째·셋째 색 `+`·`*`, 눈 `o`).

    한 칸씩 그리면 도형이 세 배다. 경계 식이 같으므로 그림은 한 픽셀도 안 달라진다."""
    out = []
    width = max(len(r) for r in rows)
    for r, line in enumerate(rows):
        line = line.ljust(width, ".")
        if flip:
            line = line[::-1]
        c = 0
        while c < width:
            if line[c] != ch:
                c += 1
                continue
            n = 1
            while c + n < width and line[c + n] == ch:
                n += 1
            out.append((c * U, r * U, n * U, U))
            c += n
    return out


def size(rows: tuple[str, ...]) -> tuple[int, int]:
    """그림 크기 (px)."""
    return max(len(r) for r in rows) * U, len(rows) * U


# 공룡 자세마다의 그림 — 충돌도 이걸로 본다
POSES = {
    "stand": DINO_BODY + DINO_LEGS["stand"],
    "run1": DINO_BODY + DINO_LEGS["run1"],
    "run2": DINO_BODY + DINO_LEGS["run2"],
    "duck1": DINO_DUCK + DINO_DUCK_LEGS["duck1"],
    "duck2": DINO_DUCK + DINO_DUCK_LEGS["duck2"],
}
_POSE_RUNS = {k: runs(v) for k, v in POSES.items()}

# 장애물 종류 — 크롬 Obstacle.types 를 옮긴 것
#   min_gap: 틈 계산의 바탕 · multi: 이 속도를 넘어야 여럿 붙어 나온다 · min_speed: 이 속도부터 나온다
KINDS = {
    "cactus": {"art": (CACTUS_S,), "min_gap": 120, "multi": 4.0, "min_speed": 0.0},
    "cactus_big": {"art": (CACTUS_L,), "min_gap": 120, "multi": 7.0, "min_speed": 0.0},
    "bird": {"art": BIRD, "min_gap": 150, "multi": 999.0, "min_speed": 8.5},
}


# ---------------------------------------------------------------- 단계 (12-18, 그림만 바뀐다)
# 점수에 따라 배경과 장애물 **그림만** 바뀐다. 속도·판정·조작·히트박스는 그대로다:
# 장애물 판정은 늘 `KINDS` 의 선인장·새 칸으로 보고(`Obstacle.parts`), 단계 그림은 보이기만 한다(`Obstacle.look`).
# 사막 0 · 숲 250 · 설원 600 · 수정 동굴 1000 · 바닷속 1500 · 우주 2000, 2600 점에 사막으로 돌아가 다시 돈다.
# 넘어가기: 새 땅이 오른쪽에서 달리는 속도로 들어오고(`stage_edge`) 하늘·풍경은 1.5초에 걸쳐 섞인다(`stage_mix`).
# 이미 나온 장애물은 나올 때의 단계 그림을 끝까지 쓴다(`Obstacle.stage`).
# 그림 칸: `#` 주색 · `+` 둘째 색 · `*` 셋째 색 · `o` 하늘색으로 파낸 눈. 색은 (어두운 테마, 밝은 테마).
STAGE_LOOP = 2600       # 이 점수마다 사막부터 다시
STAGE_FADE = 90         # 하늘·풍경이 이만큼(1.5초)에 걸쳐 섞인다 (낮↔밤과 같다)


def _art(text: str) -> tuple[str, ...]:
    return tuple(text.split())


MUSHROOM = _art("""
..####.. .######. ##**#### ##**##*# ######## ####**## #*##**## ######## .++++++.
..++++.. ..++++.. ..++++.. ..++++.. ..++++.. ..++++.. .++++++. .++++++.""")
SAPLING = _art("""
...##... .######. .###*##. ######## ##*##### ######## #####*## ######## .######. .######.
...++... ...++.+. ...++++. ...+++.. ...++... ...++... ..++++..""")
PINE = _art("""
.....##..... .....##..... ....####.... ....###*.... ...######... ...#####*... ..########..
....####.... ...######... ...#####*... ..######**.. ..########.. .##########.
....####.... ...######... ..#######*.. ..######**.. .########**. .##########. ############
##.######.## .....++..... .....++..... .....++..... ....++++....""")
BEE = (_art("""
.........++++......... ........+++++++....... ........+++++++....... .........+++++........
...####.#**##**#...... ..##o####**##**##..... ..##o####**##**####... ..#######**##**##.....
...####.#**##**#...... .........*...*........"""), _art("""
...................... ...................... ...................... ......................
...####.#**##**#...... ..##o####**##**##..... ..##o####+++++*####... ..#######+++++++#.....
...####.#+++++++...... ..........+++++......."""))

SNOWMAN = _art("""
..****.. ..****.. .******. ..####.. .######. .#o##o#. .######. .++++++. .+####+. .#####++
######## ###oo### ######## ###oo### ######## ######## .######.""")
SNOWTREE = _art("""
...++... ...++... ..++++.. ..+##+.. .++##++. ..####.. ..++++.. .++##++. ++####++ ..####..
..++++.. .++##++. ++####++ ######## ...**... ...**... ..****..""")
ICE = _art("""
.....#...... .....#...... .....##..... ....+##..... ....+##..... ....+###.... ....+###....
....+###.... .#..+###.... .#..+####... .##.+####... +##.+####.#. +##.+####.#. +##.+####.##
+##.+####+## +###+####+## +###+####+## +###+####+## +###+####+## +###+####+## +###+####+##
+###+####+## +###+####+## +########### ############""")
PENGUIN = (_art("""
............##........ ...........###........ ..........###......... ...###...####.........
..#####.##########.... .*#o##############*... **##++#############*.. ...#+++++########.*...
....++++++++++##...... ......++++++.........."""), _art("""
...................... ...................... ...................... ...###................
..#####.##########.... .*#o##############*... **##++#############*.. ...#+++++###+####.*...
....+++++###++##...... ..........###........."""))

CRYSTAL_S = _art("""
...##... ...+#... ..++##.. ..++##.. ..++##.. ..++##.. ..++##.# ..++##.# #.++##+# #+++##+#
#+++##+# #+++##+# #+++##+# #+++##+# #+++##+# #+++#### ########""")
STALAG = _art("""
...#.... ...#.... ...##... ...##... ..+##... ..+##... ..+###.. ..+###.. ..+###.. .++###..
.+#####. .+###+#. .+#####. .+#####. ++###### ++##+### ########""")
CRYSTAL_L = _art("""
......##.... .....+##.... .....+##.... ....++###... ....++###... ....++###... ....++###...
....++###... ....++###... .#..++###... .#..++###... ++#.++###... ++#.++###.#. ++#.++###+##
++#.++###+## ++#.++###+## ++#+++###+## ++#+++###+## ++#+++###+## ++#+++###+## ++#+++###+##
++#+++###+## ++#+++###+## ++##++###### ############""")
BAT = (_art("""
#....................# ##.......#..#.......## +##......####......##+ ++###...######...###++
+++####.#o##o#.####+++ .+++##############+++. ..++++##########++++.. ....++.########.++....
.........####......... ..........##.........."""), _art("""
...................... .........#..#......... .........####......... ........######........
....#####o##o#####.... ..##################.. .###++##########++###. .#+++..########..+++#.
##+.......##.......+## #....................#"""))

CORAL = _art("""
.#....#. ##....#. ##.#..## ##.#..## ##.##.#. .####.#. ..###.## #..##.## ##.##.#. .####.#.
..#####. ...###.. ...##... ...##... ...##... ..+##+.. .++##++.""")
KELP = _art("""
..#..... ..##.... ...##... ...##.+. ..##..++ .##....+ .##...++ ..##.++. ...##++. ...##++.
..##..++ .##...++ .##..++. ..##.++. ..##++.. ...##+.. ..####..""")
ANCHOR = _art("""
....####.... ....#..#.... ....#..#.... ....####.... .....##..... .##########. .##########.
.....#+..... .....#+..... .....#+..... .....#+..... .....#+..... .....#+..... .....#+.....
.....#+..... .....#+..... #....#+....# ##...#+...## ###..#+..### .##..#+..##. .###.#+.###.
..########.. ...######... ....####.... .....##.....""")
FISH = (_art("""
........+++........... .......+++++.......... .....#########......## ...####+####+###...###
..##o##+####+####.###. .######+####+########. ..#####+####+####.###. ...####+####+###...###
.....#########......## ........+++..........."""), _art("""
...................... ........++++.......... .....#########........ ...####+####+###..##..
..##o##+####+####.##.. .######+####+#######.. ..#####+####+####.##.. ...####+####+###..##..
.....#########........ .......+++............"""))

ALIEN = _art("""
*......* .*....*. ..*..*.. ..####.. .######. ######## #oo##oo# #oo##oo# ######## .######.
..####.. .######. #.####.# #.####.# ..####.. ..#..#.. .##..##.""")
ANTENNA = _art("""
...**... ...**... ...++... #......# ##.++.## ###++### .######. ..####.. ...++... ...++...
..+..+.. ..++++.. ..+..+.. .+....+. .++++++. .+....+. ########""")
ROCKET = _art("""
.....++..... .....++..... ....++++.... ....++++.... ...++++++... ...######... ..########..
..########.. ..###**###.. ..##****##.. ..##****##.. ..###**###.. ..########.. ..########..
..########.. .+########+. ++########++ ++########++ ++########++ ++########++ ++.######.++
++.++++++.++ ++..++++..++ +...++++...+ +..........+""")
UFO = (_art("""
.........++++......... .......++++++++....... ......++oo++oo++...... ......++++++++++......
...################... .####################. ##*####**####**####*## .####################.
....##############.... ........######........"""), _art("""
.........++++......... .......++++++++....... ......++oo++oo++...... ......++++++++++......
...################... .####################. ####**####**####**#### .####################.
....##############.... ........######........"""))


def _eyed(rows, cells):
    """눈 칸을 `o` 로 파 넣는다."""
    g = [list(r) for r in rows]
    for c, r in cells:
        g[r][c] = "o"
    return tuple("".join(r) for r in g)


BIRD_LOOK = tuple(_eyed(b, (e,)) for b, e in zip(BIRD, BIRD_EYE))   # 사막 새 (눈까지 그림표에)

# sky 하늘 · far 먼 풍경 · mid 가까운 풍경 · soil 땅속 · line 땅 줄 · dot 땅 무늬 · glow 해·달·행성·빛
# ground: (이름, 그림, 칸 색들) — 폭 8 은 `cactus` 자리, 폭 12 는 `cactus_big` 자리. fly: `bird` 자리 두 장.
STAGES = (
    dict(key="desert", name="사막", at=0,
         sky=("#15171c", "#f3f5f7"), far=("#211f21", "#ebe5db"), mid=("#2b2625", "#e2d7c6"),
         soil=("#15171c", "#f3f5f7"), line=("#8b949e", "#57606a"), dot=("#7d8590", "#616a75"),
         glow=("#3a3428", "#f3dfae"),
         ground=[("선인장", CACTUS_S, (("#3fb950", "#1a7f37"),)),
                 ("큰 선인장", CACTUS_L, (("#3fb950", "#1a7f37"),))],
         fly=("새", BIRD_LOOK, (("#8b949e", "#57606a"),))),
    dict(key="forest", name="숲", at=250,
         sky=("#111a17", "#eff6ef"), far=("#19261f", "#dcead9"), mid=("#213228", "#c9dfc8"),
         soil=("#18241d", "#dbe9d6"), line=("#5f9a6c", "#3c7a4c"), dot=("#4c7d58", "#6fa67a"),
         glow=("#2c4433", "#f3eaa6"),
         ground=[("버섯", MUSHROOM, (("#ff5c61", "#cf222e"), ("#c9bda8", "#8d7b5f"), ("#ffe3d6", "#ffe9dd"))),
                 ("어린 나무", SAPLING, (("#63c96a", "#2c8f3f"), ("#b08a5e", "#80592f"), ("#a5e6a0", "#79c47c"))),
                 ("전나무", PINE, (("#35a564", "#17704a"), ("#b08a5e", "#80592f"), ("#6fd195", "#4fa67c")))],
         fly=("벌", BEE, (("#e3b341", "#c48a00"), ("#aebdc9", "#8fa3b3"), ("#5a4410", "#4a3500")))),
    dict(key="snow", name="설원", at=600,
         sky=("#131a25", "#edf3fa"), far=("#1d2838", "#d8e4f0"), mid=("#2a384c", "#c6d7e8"),
         soil=("#26344a", "#d3e1ee"), line=("#a9c3de", "#6688a8"), dot=("#4d6480", "#a3bdd5"),
         glow=("#4b6280", "#fff3cf"),
         ground=[("눈사람", SNOWMAN, (("#e6edf3", "#7f9db9"), ("#ff5c61", "#cf222e"), ("#8b9db3", "#33475c"))),
                 ("눈 덮인 나무", SNOWTREE, (("#3f9d86", "#1f7563"), ("#dbe8f4", "#93b3cf"), ("#b08a5e", "#80592f"))),
                 ("얼음 기둥", ICE, (("#5fb4ea", "#2f82bd"), ("#c3e7ff", "#85c0e6")))],
         fly=("펭귄", PENGUIN, (("#7f93ab", "#2f4054"), ("#eef4fa", "#a9bfd3"), ("#e3b341", "#d08a00")))),
    dict(key="cave", name="수정 동굴", at=1000,
         sky=("#16131d", "#f3f0f7"), far=("#211c2c", "#e3dbec"), mid=("#2d263b", "#d2c6e0"),
         soil=("#261f33", "#dcd2e7"), line=("#8f80a8", "#6d5c87"), dot=("#5e5078", "#a796c0"),
         glow=("#6a4fa3", "#b493ea"),
         ground=[("수정", CRYSTAL_S, (("#9a6cf0", "#7646cf"), ("#d3bbff", "#b391ee"))),
                 ("돌기둥", STALAG, (("#9c8f90", "#75666a"), ("#c9bdb8", "#a39393"))),
                 ("큰 수정", CRYSTAL_L, (("#3fb3c4", "#14808f"), ("#a8ecf2", "#62bcc8")))],
         fly=("박쥐", BAT, (("#b7a5d6", "#4d3d68"), ("#7a6a98", "#8a78a8")))),
    dict(key="sea", name="바닷속", at=1500,
         sky=("#0d1a25", "#e6f4f9"), far=("#132937", "#cde7f0"), mid=("#1a3748", "#b4dae7"),
         soil=("#22343a", "#ece3c8"), line=("#6fa3b0", "#4b8496"), dot=("#50737a", "#c4b588"),
         glow=("#2f5f78", "#ffffff"),
         ground=[("산호", CORAL, (("#ff7aa8", "#cc2f6d"), ("#a8536f", "#e08bae"))),
                 ("해초", KELP, (("#3fb950", "#1a7f37"), ("#2a8a58", "#58ad6f"))),
                 ("닻", ANCHOR, (("#a7b4c2", "#4e5d6d"), ("#6c7a88", "#8797a6")))],
         fly=("물고기", FISH, (("#f0b43c", "#cf7d00"), ("#fbe3a6", "#8a4e00")))),
    dict(key="space", name="우주", at=2000,
         sky=("#0e0d17", "#efeff8"), far=("#1b1a2b", "#dcdced"), mid=("#28263d", "#cacae1"),
         soil=("#232136", "#d8d8ea"), line=("#9a98bd", "#65638c"), dot=("#4c4a6c", "#aeadcb"),
         glow=("#4a4272", "#c3b8ea"),
         ground=[("외계인", ALIEN, (("#7fd65a", "#3f8f1f"), ("#7fd65a", "#3f8f1f"), ("#e3b341", "#b27a00"))),
                 ("안테나", ANTENNA, (("#c2cad4", "#5c6580"), ("#858db0", "#8d93b4"), ("#ff5c61", "#cf222e"))),
                 ("로켓", ROCKET, (("#d5dbe6", "#75809a"), ("#ff5c61", "#cf222e"), ("#58b9e8", "#bfe6fa")))],
         fly=("비행접시", UFO, (("#9aa6c4", "#555f80"), ("#6fd6d0", "#2c9d98"), ("#ffd75e", "#ffd75e")))),
)


def stage_of(score: int) -> int:
    """점수가 든 단계 번호 (`STAGES` 의 자리). 2600 점마다 처음으로."""
    s = score % STAGE_LOOP
    at = 0
    for i, st in enumerate(STAGES):
        if s >= st["at"]:
            at = i
    return at


def _stage_slots(st) -> tuple[list, tuple]:
    """단계의 땅 그림을 판정 틀로 가른다 — (작은 것들, 큰 것)."""
    small = [(a, c) for _n, a, c in st["ground"] if size(a) == size(CACTUS_S)]
    big = [(a, c) for _n, a, c in st["ground"] if size(a) == size(CACTUS_L)]
    return small, big[0]


for _st in STAGES:   # 크기 틀 검사: 그림만 바뀌므로 지금 선인장·새와 크기가 똑같아야 한다
    _small, _big = _stage_slots(_st)
    assert _small and len(_small) + 1 == len(_st["ground"]), _st["key"]
    for _nm, _a, _ in _st["ground"]:
        assert len({len(r) for r in _a}) == 1, (_nm, [len(r) for r in _a])
    for _a in _st["fly"][1]:
        assert size(_a) == size(BIRD[0]) and len({len(r) for r in _a}) == 1, _st["fly"][0]
    _st["small"], _st["big"] = _small, _big

# ---------------------------------------------------------------- 단계 풍경 (그리는 쪽이 같이 쓴다)
# 풍경은 달린 거리(`distance`)와 프레임(`t`)만으로 그린다(규칙은 모른다). 높이 표와 흩뿌린 자리는 여기서
# 한 번 뽑아 두고 PC·폰이 같은 표를 쓴다(폰은 생성기가 `DinoSpec` 으로 옮긴다).
TILE = 400                      # 풍경 한 장의 길이 (칸) = 800px, 판보다 길어 되풀이가 한 화면에 안 보인다
BASE = (GROUND - 1) // U        # 풍경 아래끝 (칸)


def _humps(seed, n, hmin, hmax, wmin, wmax, shape):
    """봉우리를 이어 붙인 높이 표 (칸). 끝과 처음이 이어진다."""
    rng, hs = random.Random(seed), [0] * TILE
    for i in range(n):
        c, h, w = (i + rng.uniform(0.2, 0.8)) * TILE / n, rng.uniform(hmin, hmax), rng.uniform(wmin, wmax)
        for dx in range(-int(w), int(w) + 1):
            k = (int(c) + dx) % TILE
            hs[k] = max(hs[k], round(h * shape(abs(dx) / w)))
    return hs


def _ROUND(t): return math.sqrt(max(0.0, 1 - t * t))                          # noqa: E704 둥근 덤불·바위
def _PEAK(t): return max(0.0, 1 - t)                                          # noqa: E704 뾰족한 산
def _SOFT(t): return (math.cos(math.pi * min(1, t)) + 1) / 2                  # noqa: E704 모래언덕
def _MESA(t): return 1.0 if t < 0.55 else 0.72 if t < 0.7 else 0.35 if t < 0.85 else 0.12   # noqa: E704 탁자 바위
def _SPIRE(t): return max(0.0, 1 - t) ** 1.6                                  # noqa: E704 돌기둥


def _pines(seed, n, hmin, hmax):
    """전나무 줄: 층층이 벌어지는 톱니."""
    rng, hs = random.Random(seed), [0] * TILE
    for i in range(n):
        c, h = int((i + rng.uniform(0.1, 0.9)) * TILE / n), rng.randint(hmin, hmax)
        half = max(3, round(h * 0.34))
        for dx in range(-half, half + 1):
            k = (c + dx) % TILE
            hs[k] = max(hs[k], round(h * (1 - abs(dx) / (half + 1))) + (abs(dx) % 2))
    return hs


def _maxed(*hs):
    return [max(v) for v in zip(*hs)]


LAND = {   # 단계마다 (먼 풍경, 가까운 풍경)
    "desert": (_humps(5, 5, 14, 25, 18, 34, _MESA), _humps(8, 7, 4, 9, 40, 60, _SOFT)),
    "forest": (_humps(3, 26, 15, 26, 9, 16, _ROUND), _pines(4, 26, 9, 19)),
    "snow": (_humps(11, 8, 20, 38, 34, 52, _PEAK), _maxed(_humps(2, 8, 4, 8, 40, 60, _SOFT), _pines(9, 11, 7, 13))),
    "cave": (_humps(6, 17, 10, 30, 8, 17, _SPIRE), _humps(7, 22, 5, 14, 5, 12, _SPIRE)),
    "sea": (_humps(12, 10, 8, 20, 18, 34, _ROUND), _humps(13, 17, 3, 8, 8, 18, _ROUND)),
    "space": (_humps(21, 7, 8, 18, 30, 48, _SOFT), _humps(22, 15, 2, 7, 8, 20, _ROUND)),
}
ROOF = (_humps(31, 19, 8, 22, 7, 15, _SPIRE), _humps(32, 24, 3, 11, 5, 10, _SPIRE))   # 동굴 천장

WHALE = _art("""
..........................#...#.
..........................##.##.
......##########...........###..
...################.......###...
..####################...###....
.##########################.....
.#########################......
.o#######################.......
.######################.........
..###################...........
....##############..............
........####....................""")

_rng = random.Random(77)   # 별: (가로 천분율, y, 깜빡임 박자). 우주는 40 개, 나머지는 앞 16 개
STARS = tuple((_rng.randrange(1000), _rng.randrange(6, 92, 2), _rng.randrange(5)) for _ in range(40))
_rng = random.Random(9)    # 눈송이: (가로 천분율, y, 떨어지는 빠르기 %)
FLAKES = tuple((_rng.randrange(1000), _rng.randrange(GROUND), _rng.randrange(40, 91)) for _ in range(34))
BUBBLES = tuple((_rng.randrange(1000), _rng.randrange(GROUND)) for _ in range(12))   # 공기 방울
# 땅속 무늬: 단계마다 34 개 (밀림 0~14, 깊이, 폭). 720px 마다 되풀이
SOIL_SPAN = 720
SOIL_BITS = {}
for _st in STAGES:
    _rng = random.Random(40 + len(_st["key"]))
    SOIL_BITS[_st["key"]] = tuple((_rng.randrange(15), _rng.choice((2, 4, 6)), _rng.choice((2, 2, 4)))
                                  for _ in range(34))
del _rng, _st, _small, _big, _nm, _a



class Obstacle:
    """판 위의 장애물 하나(선인장 여럿이 붙은 무리도 하나다)."""

    def __init__(self, kind: str, x: float, count: int, lift: int, wobble: float, gap: int,
                 stage: int = 0, variant: int = 0):
        self.kind = kind
        self.stage = stage       # 나올 때의 단계 — 단계가 바뀌어도 이 그림으로 지나간다
        self.variant = variant   # 단계에 작은 그림이 둘이면 어느 것 (번갈아)
        self.x = x
        self.count = count       # 붙어 나온 개수 (새는 늘 1)
        self.lift = lift         # 그림 아래끝이 땅에서 뜬 높이 (새만)
        self.wobble = wobble     # 제 속도 보탬 (새만)
        self.gap = gap           # 다음 장애물까지 띄울 틈
        self.frame = 0           # 새 날갯짓 (0/1)
        self.follow = False      # 다음 장애물을 이미 불렀나
        art = KINDS[kind]["art"][0]
        self.one_w, self.h = size(art)
        self.w = self.one_w * count

    @property
    def y(self) -> float:
        """그림 위끝."""
        return GROUND - self.lift - self.h

    def parts(self):
        """그릴 조각들 — `(그림 표, x, y, 뒤집기)`. 선인장 무리는 하나 걸러 뒤집는다."""
        arts = KINDS[self.kind]["art"]
        art = arts[self.frame % len(arts)]
        for i in range(self.count):
            yield art, self.x + i * self.one_w, self.y, i % 2 == 1

    def look(self) -> tuple[tuple[str, ...], tuple]:
        """보이는 그림과 칸 색들 — 단계 그림이다(판정은 `parts` 의 선인장·새 칸으로 본다)."""
        st = STAGES[self.stage]
        if self.kind == "bird":
            frames, colors = st["fly"][1], st["fly"][2]
            return frames[self.frame % len(frames)], colors
        if self.kind == "cactus":
            return st["small"][self.variant % len(st["small"])]
        return st["big"]

    def look_parts(self):
        """그릴 조각들 — `(그림 표, x, y, 뒤집기)`. `parts` 와 자리·뒤집기가 같다."""
        rows, _ = self.look()
        for i in range(self.count):
            yield rows, self.x + i * self.one_w, self.y, i % 2 == 1

    def hit_runs(self):
        for art, x, y, flip in self.parts():
            for rx, ry, rw, rh in _art_runs(art, flip):
                yield x + rx, y + ry, rw, rh


_RUN_CACHE: dict = {}


def _art_runs(art, flip, ch="#"):
    key = (id(art), flip, ch)
    if key not in _RUN_CACHE:
        _RUN_CACHE[key] = runs(art, flip, ch)
    return _RUN_CACHE[key]


class Game:
    """한 판. 상태는 셋 — `ready`(기다림) · `run`(달리는 중) · `over`(부딪힘).

    누르기: `press_jump`/`release_jump`(스페이스·↑·클릭·탭), `press_duck`/`release_duck`(↓).
    `step()` 한 번이 1/60초. 그리는 쪽은 `pose`·`dino_y`·`obstacles`·`clouds`·`score`… 를 읽는다.

    `events` 는 판에서 방금 일어난 일 — 그리는 쪽이 걸음마다 읽고 비운다(이펙트용, 규칙은 안 읽는다):
    `("jump",)` · `("land", 떨어지던 속도)` · `("crash", 장애물, x, y)` · `("score", 점수)` · `("stage", 단계)`.
    """

    def __init__(self, seed: int | None = None, best: int = 0, touch: bool = False,
                 width: int = W):
        self.rng = random.Random(seed)
        self.w = width                 # 판 너비 — 장애물·구름이 여기서 나온다(높이는 늘 H)
        self.best = int(best)
        self.lifts = BIRD_LIFTS_TOUCH if touch else BIRD_LIFTS
        self.t = 0
        self.events: list[tuple] = []
        self._reset()
        self.state = "ready"

    # -------------------------------------------------- 판 새로
    def _reset(self) -> None:
        self.state = "run"
        self.speed = SPEED0
        self.distance = 0.0
        self.run_t = 0             # 이 판에서 달린 프레임
        self.h = 0.0               # 공룡이 땅에서 뜬 높이 (px, 위가 +)
        self.vy = 0.0              # 오르는 속도 (위가 +)
        self.jumping = False
        self.reached_min = False
        self.fast_drop = False
        self.holding = False       # 뛰기를 누르고 있다
        self.down = False          # ↓ 를 누르고 있다
        self.ducking = False       # 숙이고 있다 (땅에서 ↓)
        self.obstacles: list[Obstacle] = []
        self.history: list[str] = []   # 최근에 나온 종류 (같은 것 셋 연달아 금지)
        self.over_t = 0
        self.flash = 0             # 점수 반짝임 남은 프레임
        self.flash_score = 0
        self.night = 0             # 밤 남은 프레임
        self.blink = 0
        self.next_blink = self.rng.randint(*BLINK_EVERY)
        self.new_best = False
        self.hit_xy = (0.0, 0.0)   # 마지막으로 부딪힌 자리 (판 좌표)
        self.stage = 0             # 지금 단계 (`STAGES` 자리) — 그림만 바뀐다
        self.stage_from = 0        # 넘어오기 전 단계 (섞는 동안 뒤에 그린다)
        self.stage_k = STAGE_FADE  # 단계가 바뀌고 흐른 프레임
        self.stage_edge = 0.0      # 새 땅이 시작되는 x — 오른쪽 끝에서 달리는 속도로 들어온다
        self.made = 0              # 지금까지 나온 장애물 수 (작은 그림 번갈아 쓰기, 난수를 안 쓴다)
        self.clouds: list[list[float]] = [[self.rng.uniform(self.w * 0.3, self.w), self.rng.uniform(*CLOUD_SKY)]]
        self.cloud_gap = self.rng.uniform(*CLOUD_GAP)
        # 땅의 자갈 — (x, 땅 아래 깊이, 폭). 흘러가다 왼쪽으로 빠지면 오른쪽에서 다시 나온다.
        self.pebbles = [[self.rng.uniform(0, self.w), self.rng.choice((2, 4, 6)), self.rng.choice((2, 2, 4))]
                        for _ in range(18)]

    # -------------------------------------------------- 누르기
    def press_jump(self) -> None:
        if self.state == "ready":        # 첫 누르기 — 뛰어오르며 출발
            self._reset()
            self._jump()
        elif self.state == "run":
            if not self.jumping and not self.ducking:
                self._jump()
        elif self.state == "over" and self.over_t >= OVER_WAIT:
            self._reset()                # 다시 하기 — 뛰지 않고 그냥 달린다(크롬과 같다)
        self.holding = True

    def release_jump(self) -> None:
        self.holding = False
        if self.jumping:
            self._end_jump()

    def press_duck(self) -> None:
        self.down = True
        if self.state != "run":
            return
        if self.jumping:              # 공중이면 빨리 떨어진다 (내려앉으면 그대로 숙인다)
            if not self.fast_drop:
                self.fast_drop = True
                self.vy = -1.0
        else:
            self.ducking = True

    def release_duck(self) -> None:
        self.down = False
        self.ducking = False
        self.fast_drop = False

    def _jump(self) -> None:
        self.jumping = True
        self.reached_min = False
        self.fast_drop = False
        self.vy = JUMP_V + self.speed / 10
        self._say("jump")

    def _say(self, *event) -> None:
        """그리는 쪽에 알릴 일 하나. 아무도 안 읽어도(확인용 판) 쌓이지 않게 끝 몇 개만 둔다."""
        self.events.append(event)
        if len(self.events) > 16:
            del self.events[:-16]

    def _end_jump(self) -> None:
        if self.reached_min and self.vy > DROP_V:
            self.vy = DROP_V

    # -------------------------------------------------- 한 걸음
    def step(self) -> None:
        self.t += 1
        if self.state == "ready":
            self._step_blink()
            return
        if self.state == "over":
            self.over_t += 1
            return
        self.run_t += 1
        if self.jumping:
            self._step_jump()
        if self.speed < SPEED_MAX:
            self.speed = min(SPEED_MAX, self.speed + ACCEL)
        self.distance += self.speed
        self._step_stage()
        self._step_obstacles()
        self._step_scenery()
        before = self.flash_score
        self.flash_score = self.score // FLASH_EVERY * FLASH_EVERY
        if self.flash_score > before and self.flash_score > 0:
            self.flash = FLASH_FRAMES
            self._say("score", self.flash_score)
            if self.flash_score % NIGHT_EVERY == 0:
                self.night = NIGHT_FRAMES
        elif self.flash > 0:
            self.flash -= 1
        if self.night > 0:
            self.night -= 1
        hit = self._collides()
        if hit is not None:
            self._crash()
            self._say("crash", hit, *self.hit_xy)

    def _step_stage(self) -> None:
        """단계 넘어가기 — 장애물보다 먼저 봐서, 바뀐 걸음에 나오는 장애물부터 새 그림이다."""
        if self.stage_edge > 0:
            self.stage_edge = max(0.0, self.stage_edge - self.speed)
        if self.stage_k < STAGE_FADE:
            self.stage_k += 1
        now = stage_of(self.score)
        if now != self.stage:
            self.stage_from, self.stage = self.stage, now
            self.stage_k = 0
            self.stage_edge = float(self.w)
            self._say("stage", now)

    def _step_jump(self) -> None:
        self.h += self.vy * (FAST_DROP if self.fast_drop else 1)
        self.vy -= GRAVITY
        rise = self.h
        top = GROUND - self.h - size(POSES["stand"])[1]
        if top < CEILING:          # 판 위끝 — 머리를 박고 내려온다
            self.h = GROUND - CEILING - size(POSES["stand"])[1]
            self.vy = min(self.vy, 0.0)
        if rise > MIN_JUMP or self.fast_drop:
            self.reached_min = True
        if rise > MAX_JUMP or self.fast_drop:
            self._end_jump()
        elif not self.holding:
            self._end_jump()
        if self.h <= 0:           # 내려앉았다 — ↓ 를 누른 채면 그대로 숙인다
            self._say("land", -self.vy * (FAST_DROP if self.fast_drop else 1))
            self.h = 0.0
            self.vy = 0.0
            self.jumping = False
            self.fast_drop = False
            self.ducking = self.down

    def _step_blink(self) -> None:
        if self.blink > 0:
            self.blink -= 1
            return
        self.next_blink -= 1
        if self.next_blink <= 0:
            self.blink = 8
            self.next_blink = self.rng.randint(*BLINK_EVERY)

    def _step_obstacles(self) -> None:
        for ob in self.obstacles:
            ob.x -= self.speed + ob.wobble
            if ob.kind == "bird" and self.t % FLAP_BEAT == 0:
                ob.frame ^= 1
        self.obstacles = [ob for ob in self.obstacles if ob.x + ob.w > 0]
        if self.run_t < CLEAR_FRAMES:
            return
        last = self.obstacles[-1] if self.obstacles else None
        if last is None:
            self._add_obstacle()
        elif not last.follow and last.x + last.w + last.gap < self.w:
            last.follow = True
            self._add_obstacle()

    def _add_obstacle(self) -> None:
        kinds = [k for k, v in KINDS.items() if self.speed >= v["min_speed"]]
        for _ in range(10):
            kind = self.rng.choice(kinds)
            recent = self.history[-MAX_DUP:]
            if len(recent) == MAX_DUP and all(k == kind for k in recent):
                continue
            break
        spec = KINDS[kind]
        count = self.rng.randint(1, MAX_GROUP) if self.speed > spec["multi"] else 1
        lift, wobble = 0, 0.0
        if kind == "bird":
            lift = self.rng.choice(self.lifts)
            wobble = self.rng.choice((-BIRD_WOBBLE, BIRD_WOBBLE))
        one_w, _ = size(spec["art"][0])
        min_gap = round(one_w * count * self.speed + spec["min_gap"] * GAP_COEF)
        gap = self.rng.randint(min_gap, round(min_gap * GAP_MAX))
        ob = Obstacle(kind, float(self.w), count, lift, wobble, gap, self.stage, self.made)
        self.made += 1
        self.obstacles.append(ob)
        self.history = (self.history + [kind])[-MAX_DUP:]

    def _step_scenery(self) -> None:
        drift = self.speed * CLOUD_SPEED
        for c in self.clouds:
            c[0] -= drift
        cw, _ = size(CLOUD)
        self.clouds = [c for c in self.clouds if c[0] + cw > 0]
        last = self.clouds[-1] if self.clouds else None
        if len(self.clouds) < CLOUD_MAX and (last is None or last[0] < self.w - self.cloud_gap):
            self.clouds.append([float(self.w), self.rng.uniform(*CLOUD_SKY)])
            self.cloud_gap = self.rng.uniform(*CLOUD_GAP)
        for p in self.pebbles:
            p[0] -= self.speed
            if p[0] + p[2] < 0:
                p[0] += self.w + self.rng.uniform(0, 40)
                p[1] = self.rng.choice((2, 4, 6))
                p[2] = self.rng.choice((2, 2, 4))

    # -------------------------------------------------- 부딪힘
    def dino_runs(self):
        """지금 자세의 도트 덩이 — 판 좌표."""
        top = self.dino_y
        for rx, ry, rw, rh in _POSE_RUNS[self.pose]:
            yield DINO_X + rx, top + ry, rw, rh

    def _collides(self) -> Obstacle | None:
        """부딪힌 장애물 (없으면 None)."""
        dx0, dy0 = DINO_X, self.dino_y
        dw, dh = size(POSES[self.pose])
        mine = None
        for ob in self.obstacles:
            # 먼저 그림 테두리끼리 — 안 겹치면 칸을 볼 것도 없다
            if ob.x >= dx0 + dw or ob.x + ob.w <= dx0 or ob.y >= dy0 + dh or ob.y + ob.h <= dy0:
                continue
            if mine is None:
                mine = list(self.dino_runs())
            for ox, oy, ow, oh in ob.hit_runs():
                for mx, my, mw, mh in mine:
                    if ox < mx + mw and mx < ox + ow and oy < my + mh and my < oy + oh:
                        # 겹친 자리 한가운데 — 그리는 쪽이 여기서 파편을 터뜨린다
                        self.hit_xy = ((max(ox, mx) + min(ox + ow, mx + mw)) / 2,
                                       (max(oy, my) + min(oy + oh, my + mh)) / 2)
                        return ob
        return None

    def _crash(self) -> None:
        self.state = "over"
        self.over_t = 0
        self.jumping = False
        self.holding = False
        self.ducking = False
        self.fast_drop = False
        if self.score > self.best:
            self.best = self.score
            self.new_best = True

    # -------------------------------------------------- 그리는 쪽이 읽는 것
    @property
    def score(self) -> int:
        return int(self.distance * SCORE_COEF)

    @property
    def pose(self) -> str:
        """지금 자세 — POSES 의 열쇠."""
        if self.state != "run" or self.jumping:
            return "stand"
        beat = (self.run_t // RUN_BEAT) % 2
        if self.ducking:
            return "duck2" if beat else "duck1"
        return "run2" if beat else "run1"

    @property
    def eye(self) -> str:
        if self.state == "over":
            return "dead"
        if self.state == "ready" and self.blink > 0:
            return "blink"
        return "open"

    @property
    def dino_y(self) -> float:
        """공룡 그림 위끝."""
        return GROUND - self.h - size(POSES[self.pose])[1]

    @property
    def night_mix(self) -> float:
        """밤이 든 정도 0~1 — 밤 들 때 `NIGHT_FADE` 동안 0→1, 끝날 때 1→0 으로 서서히."""
        if self.night <= 0:
            return 0.0
        into = NIGHT_FRAMES - self.night          # 밤이 시작되고 흐른 프레임
        return max(0.0, min(1.0, into / NIGHT_FADE, self.night / NIGHT_FADE))

    @property
    def stage_mix(self) -> float:
        """새 단계의 하늘·풍경이 든 정도 0~1 (`STAGE_FADE` 동안 0→1). 뒤에는 `stage_from` 을 그린다."""
        return min(1.0, self.stage_k / STAGE_FADE)

    @property
    def shown_score(self) -> int:
        """화면에 적을 점수 — 100점을 넘길 때마다 그 숫자에서 반짝인다(크롬과 같다)."""
        return self.flash_score if self.flash > 0 else self.score

    @property
    def score_visible(self) -> bool:
        """반짝이는 동안 켜졌다 꺼졌다 한다 (1/4초마다)."""
        return self.flash <= 0 or (self.flash // 15) % 2 == 0


# ---------------------------------------------------------------- 확인
def _bot(g: Game) -> None:
    """알아서 뛰는 공룡 — 가까운 장애물을 보고 뛰거나 숙인다(규칙이 이길 만한지 보는 용도)."""
    ahead = [ob for ob in g.obstacles if ob.x + ob.w > DINO_X]
    if not ahead:
        g.release_duck()
        return
    ob = ahead[0]
    dist = ob.x - (DINO_X + size(POSES["stand"])[0])
    if ob.kind == "bird" and ob.lift >= BIRD_LIFTS[2]:
        g.release_duck()
        return
    if ob.kind == "bird" and ob.lift == BIRD_LIFTS[1]:
        if dist < g.speed * 6:
            g.press_duck()
        return
    g.release_duck()
    if 0 < dist < g.speed * 9 and not g.jumping:
        g.press_jump()
    elif g.jumping and g.h > MAX_JUMP - 8:
        g.release_jump()


def _selftest(rounds: int = 8) -> None:
    import statistics

    scores = []
    for seed in range(rounds):
        g = Game(seed=seed)
        g.press_jump()
        g.release_jump()
        while g.state == "run" and g.run_t < FPS * 60 * 4:
            _bot(g)
            g.step()
        scores.append(g.score)
        print(f"씨앗 {seed}: {g.score}점 · 속도 {g.speed:.1f} · {g.run_t / FPS:.0f}초"
              + (" · 끝까지 달림" if g.state == "run" else ""))
    print(f"평균 {statistics.mean(scores):.0f}점")


if __name__ == "__main__":
    _selftest()
