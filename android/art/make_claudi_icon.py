"""클로디 앱 아이콘(`res/drawable/ic_claudi.xml`)을 **데스크탑 위젯의 도트 표에서 그대로** 뽑는다.

    python android/art/make_claudi_icon.py

`windows/skins/slim.py` 의 HEAD·LEGS·ARM·EYES 를 그대로 읽어 벡터 path 로 옮기므로,
마스코트 모양을 고칠 때는 **slim.py 표만 고치고 이 스크립트를 다시 돌리면** 폰이 따라온다.
(손으로 xml 을 고치지 말 것 — 다음 실행에서 덮어써진다)

판 크기는 적응형 아이콘 규격인 108. 한가운데는 (54,54)이고, 원으로 잘리는 런처에서도
안 잘리도록 **지름 66 원 안**에 들어가게 칸 크기를 잡았다(아래 CELL 주석).
★ 눈은 흰 도형이 아니라 **evenOdd 로 뚫은 구멍**이다 — 그래야 단색(monochrome) 아이콘에서도
  얼굴이 남는다(흰색으로 칠하면 통째로 물들어 사라진다).
"""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "pc", "windows"))
sys.path.insert(0, os.path.join(ROOT, "pc"))

from skins.claudi import (  # noqa: E402
    ARM,
    EYES,
    HEAD,
    LAP_BASE,
    LAP_LID,
    LEGS,
    LEGS_RUN,
    LEGS_WIDE,
    MASCOT_COLOR,
    MASCOT_U,
    NAP_Z,
    POP_BASE,
    POP_HAND,
    POP_LEN,
    POP_MOUTH,
    POP_TILT,
    TYPE_ARM,
    TYPE_SHIFT,
)

import cooldown_dino as dino  # noqa: E402  공룡 점프 — 그림표·수치 한 곳 (pc/cooldown_dino.py)

OUT = os.path.join(ROOT, "android", "app", "src", "main", "res", "drawable", "ic_claudi.xml")
OUT_DINO = os.path.join(ROOT, "android", "app", "src", "main", "java", "com", "kyijgnes",
                        "cooldown", "dino", "DinoSpec.kt")
OUT_KT = os.path.join(ROOT, "android", "app", "src", "main", "java", "com", "kyijgnes",
                      "cooldown", "wallpaper", "MascotSprite.kt")

# 칸 크기 — 팔 끝 칸의 바깥 모서리까지가 반지름 33(지름 66) 안에 들어야 한다.
#   팔은 가로 끝 칸(중심에서 5.5칸)이고 세로로는 한가운데 근처(1칸)라
#   sqrt((5.5*C)^2 + (1*C)^2) < 33  →  C < 5.9
CELL = 5.8
MID = 54.0
COLS = (-1, 9)          # 팔이 뻗는 바깥 칸 (가로 전체는 -1..9 = 11칸)
ROWS = len(HEAD) + len(LEGS)


def x(col: float) -> float:
    return MID + (col - 4.5) * CELL   # 가로 한가운데는 칸 4.5 (=-1..9 의 중간)


def y(row: float) -> float:
    return MID + (row - ROWS / 2) * CELL


def rect(col: float, row: float, span: int = 1) -> str:
    """칸 하나(또는 이어진 여러 칸)를 닫힌 사각형 subpath 로."""
    x0, y0 = x(col), y(row)
    x1, y1 = x(col + span), y(row + 1)
    return (f"M{x0:.2f},{y0:.2f} L{x1:.2f},{y0:.2f} "
            f"L{x1:.2f},{y1:.2f} L{x0:.2f},{y1:.2f} Z")


def runs(lines: tuple[str, ...], top: int) -> list[str]:
    """줄마다 이어진 칸을 한 덩이로 — path 가 짧아지고 경계에 실금이 안 생긴다."""
    out = []
    for r, line in enumerate(lines):
        col = 0
        while col < len(line):
            if line[col] != "#":
                col += 1
                continue
            n = 1
            while col + n < len(line) and line[col + n] == "#":
                n += 1
            out.append(rect(col, top + r, n))
            col += n
    return out




def main() -> None:
    parts: list[str] = []
    for col, row in ARM[0]:                       # 팔은 옆으로 내린 자세
        parts.append(rect(col, row))
        parts.append(rect(8 - col, row))          # 오른팔은 좌우 뒤집기
    parts += runs(HEAD, 0)
    parts += runs(LEGS, len(HEAD))
    holes = [rect(col, row) for col, row in EYES["idle"]]

    body = "\n            ".join(parts + holes)
    xml = XML_HEAD.format(cell=CELL, color=MASCOT_COLOR, body=body)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(xml)
    write_kotlin()
    write_dino()
    print(f"만듦: {OUT}")
    print(f"만듦: {OUT_KT}")
    print(f"만듦: {OUT_DINO}")
    print(f"  칸 {CELL} · 가로 {11 * CELL:.1f} · 세로 {ROWS * CELL:.1f} (108 판, 안전 원 66)")


XML_HEAD = '''<?xml version="1.0" encoding="utf-8"?>
<!-- 클로디 — 데스크탑 위젯 슬림 바에 사는 도트 마스코트(`windows/skins/slim.py`).

     ★ 이 파일은 **`android/art/make_claudi_icon.py` 가 만든다. 손으로 고치지 말 것.**
       모양을 바꾸려면 slim.py 의 HEAD/LEGS/ARM/EYES 표를 고치고 스크립트를 다시 돌린다.

     몸통도 입도 없이 큰 머리에 짧은 팔 둘·다리 둘. 표정은 눈으로만 낸다.
     한가운데 (54,54), 칸 {cell}. 팔 끝까지 **지름 66 원 안**이라 원으로 잘리는 런처에서도
     안 잘린다. ★ 눈은 흰 도형이 아니라 **evenOdd 로 뚫은 구멍**이다 — 그래야 단색
     아이콘에서도 얼굴이 남는다(흰색으로 칠하면 통째로 물들어 사라진다). -->
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">

    <path
        android:fillColor="{color}"
        android:fillType="evenOdd"
        android:pathData="{body}" />
</vector>
'''


def kt_rows(lines) -> str:
    return ",\n        ".join('"%s"' % r for r in lines)


def kt_cells(cells) -> str:
    return ", ".join("%d, %d" % (c, r) for c, r in cells)


def kt_cellsf(cells) -> str:
    """px 로 적힌 자리를 **칸 단위**로 옮긴다 — 폰은 칸 크기가 화면마다 달라서
    px 를 그대로 쓰면 작은 화면에선 노트북만 커진다."""
    return ", ".join("%gf" % (v / MASCOT_U) for v in cells)


def write_kotlin() -> None:
    """배경화면 마스코트가 쓸 같은 표를 코틀린으로도 뽑는다 — PC·폰이 안 어긋나게."""
    eyes = "\n".join(
        '        "%s" to intArrayOf(%s),' % (k, kt_cells(v)) for k, v in EYES.items()
    )
    arms = "\n".join(
        "        %d to intArrayOf(%s)," % (k, kt_cells(v)) for k, v in sorted(ARM.items())
    )
    type_arm = "\n".join("        intArrayOf(%s)," % kt_cells(pose) for pose in TYPE_ARM)
    lid = kt_cellsf([v for point in LAP_LID for v in point])
    kt = KT_TEMPLATE.format(
        head=kt_rows(HEAD), legs=kt_rows(LEGS), legs_wide=kt_rows(LEGS_WIDE),
        legs_run=kt_rows(LEGS_RUN), nap_z=kt_rows(NAP_Z), arms=arms, eyes=eyes,
        type_arm=type_arm, lap_base=kt_cellsf(LAP_BASE), lap_lid=lid,
        type_shift="%gf" % (TYPE_SHIFT / MASCOT_U),
        # 파티 폭죽 — 길이·반폭은 px 라 칸으로 옮기고, 각도와 손 자리는 이미 칸/라디안이다
        pop_len="%gf" % (POP_LEN / MASCOT_U), pop_base="%gf" % (POP_BASE / MASCOT_U),
        pop_mouth="%gf" % (POP_MOUTH / MASCOT_U), pop_tilt="%gf" % POP_TILT,
        pop_hand="%gf" % POP_HAND,
        last_head=len(HEAD) - 1, leg_row=len(HEAD), foot_row=len(HEAD) + 1,
    )
    with open(OUT_KT, "w", encoding="utf-8") as f:
        f.write(kt)


KT_TEMPLATE = '''package com.kyijgnes.cooldown.wallpaper

/**
 * 클로디 도트 그림표 — **`android/art/make_claudi_icon.py` 가 만든다. 손으로 고치지 말 것.**
 * 원본은 데스크탑 위젯 `windows/skins/slim.py` 의 표이고, 앱 아이콘(`ic_claudi.xml`)도
 * 같은 원본에서 나온다. 모양을 바꾸려면 slim.py 를 고치고 스크립트를 다시 돌린다.
 *
 * 좌표는 '몇 번째 칸'이다 — 가로 0..8 이 머리, 그 밖 -1/9 가 팔.
 * 세로 0..{last_head} 가 머리, {leg_row}·{foot_row} 이 다리와 발. 눈은 바탕색으로 파낸다.
 */
object MascotSprite {{

    val HEAD = arrayOf(
        {head},
    )

    val LEGS = arrayOf(
        {legs},
    )

    /** 기절했을 때 — 다리가 벌어져 주저앉는다. */
    val LEGS_WIDE = arrayOf(
        {legs_wide},
    )

    /** 달려올 때 — 다리가 모였다. 평소 다리(`LEGS`)와 번갈아 쓰면 발을 바꾸는 것으로 보인다. */
    val LEGS_RUN = arrayOf(
        {legs_run},
    )

    /** 팔 한 칸의 자리 — **왼팔 기준**, 오른팔은 `8 - col` 로 뒤집어 쓴다. -1 번쩍 / 0 옆 / 1 늘어뜨림 */
    val ARM = mapOf(
{arms}
    )

    /** 표정별 눈 칸 (col, row 가 번갈아 들어 있다). */
    val EYES = mapOf(
{eyes}
    )

    /**
     * 노트북을 두드리는 **길게 뻗은 팔** 두 자세 (col, row 가 번갈아). 번갈아 그리면
     * 손이 오르내린다. 기본 팔(`ARM`)은 한 칸뿐이라 노트북에 안 닿는다.
     */
    val TYPE_ARM = arrayOf(
{type_arm}
    )

    /**
     * 낮잠 z — ★ **3×3 으로 줄이지 말 것.** 가운데 칸이 정확히 한가운데라 대각선이
     * 안 보여 I(工)로 읽힌다. 4×4 라야 z 가 된다(데스크탑에서 실제로 겪고 고쳤다).
     */
    val NAP_Z = arrayOf(
        {nap_z},
    )

    // ── 노트북 (몸 한가운데 기준 **칸 단위**) ──
    // ★★ 이것만은 도트 격자를 안 쓴다 — 그 해상도로는 무슨 모양을 해도 판때기였다.
    //    **다각형 둘(왼쪽으로 기운 덮개 + 오른쪽으로 뻗는 얇은 받침)** 이면 바로 노트북이 된다.
    /** 받침(키보드) — 왼쪽 x, 윗 y, 오른쪽 x, 아랫 y */
    val LAP_BASE = floatArrayOf({lap_base})

    /** 덮개 — 위가 왼쪽으로 기운 평행사변형 (x, y 가 번갈아) */
    val LAP_LID = floatArrayOf({lap_lid})

    /** 노트북까지 한 그림이 되게 몸을 오른쪽으로 물리는 양 (칸) */
    const val TYPE_SHIFT = {type_shift}

    // ── 파티 폭죽(크래커) — 완주 축하 때 손에 들고 쏘는 물건. 칸 단위 ──
    // ★ 노트북과 같이 **도트가 아니라 다각형**이다(이 크기에 원뿔이 안 나온다).
    /** 길이 · 쥔 쪽 반폭 · 터지는 쪽(입) 반폭 */
    const val POP_LEN = {pop_len}
    const val POP_BASE = {pop_base}
    const val POP_MOUTH = {pop_mouth}

    /** 겨누는 각도 (라디안, 위로) */
    const val POP_TILT = {pop_tilt}

    /** 크래커를 쥔 손이 몸 한가운데에서 떨어진 칸 수 */
    const val POP_HAND = {pop_hand}

    const val COLS = 9
    val ROWS = HEAD.size + LEGS.size
}}
'''


# ---------------------------------------------------------------- 공룡 점프
def _kt_num(v) -> str:
    return f"{v}f" if isinstance(v, float) else str(v)


NL = "\n"


def _kt_art(rows, indent="        ") -> str:
    return "arrayOf(" + NL + "".join(f'{indent}    "{r}",{NL}' for r in rows) + f"{indent})"


def _kt_pairs(cells) -> str:
    return "intArrayOf(" + ", ".join(f"{c}, {r}" for c, r in cells) + ")"


# 폰으로 옮길 수치 — 이름 그대로 `DinoSpec.<이름>` 이 된다
DINO_CONSTS = (
    "FPS", "W", "H", "GROUND", "U", "DINO_X",
    "SPEED0", "SPEED_MAX", "ACCEL", "CLEAR_FRAMES", "SCORE_COEF",
    "GRAVITY", "JUMP_V", "DROP_V", "MIN_JUMP", "MAX_JUMP", "FAST_DROP",
    "GAP_COEF", "GAP_MAX", "MAX_GROUP", "MAX_DUP", "BIRD_WOBBLE",
    "OVER_WAIT", "RUN_BEAT", "FLAP_BEAT", "FLASH_EVERY", "FLASH_FRAMES",
    "NIGHT_EVERY", "NIGHT_FRAMES", "CLOUD_MAX", "CLOUD_SPEED", "IDLE_EXIT", "CLOSE_HIT",
    "EGG_SPLIT", "NIGHT_FADE", "CEILING",
    "STAGE_LOOP", "STAGE_FADE", "TILE", "BASE", "SOIL_SPAN",
)
DINO_PAIRS = ("BIRD_LIFTS", "BIRD_LIFTS_TOUCH", "BLINK_EVERY", "CLOUD_GAP", "CLOUD_SKY", "CLOSE_AT")


def _kt_color(hex_: str) -> str:
    return f"0xFF{hex_[1:].upper()}.toInt()"


def _kt_pair(pair) -> str:
    """색 한 쌍 (어두운, 밝은) → intArrayOf(어두운, 밝은)."""
    return f"intArrayOf({_kt_color(pair[0])}, {_kt_color(pair[1])})"


def _kt_look(frames, colors, indent) -> str:
    fr = ", ".join(_kt_art(f, indent + "    ") for f in frames)
    cs = ", ".join(f"{_kt_color(c[0])}, {_kt_color(c[1])}" for c in colors)
    return f"Look(arrayOf({fr}), intArrayOf({cs}))"


def _kt_heights(hs) -> str:
    """높이 표 (칸) → 글자 한 줄 (`'0'` + 높이). 숫자 배열로 두면 클래스 초기화 코드가 64KB 를 넘는다."""
    assert max(hs) < 43, max(hs)   # '\\'(92) · '"' 를 피한다
    return '"' + "".join(chr(48 + h) for h in hs) + '"'


def _kt_stages() -> str:
    out = []
    ind = "        "
    for st in dino.STAGES:
        cols = ", ".join(f"{k} = {_kt_pair(st[k])}" for k in ("sky", "far", "mid", "soil", "line", "dot", "glow"))
        small = ", ".join(_kt_look((a,), c, ind + "    ") for a, c in st["small"])
        big = _kt_look((st["big"][0],), st["big"][1], ind + "    ")
        fly = _kt_look(st["fly"][1], st["fly"][2], ind + "    ")
        far, mid = st["key"] and dino.LAND[st["key"]]
        bits = ", ".join(f"{a}, {b}, {c}" for a, b, c in dino.SOIL_BITS[st["key"]])
        out.append(
            f'{ind}Stage(\n{ind}    key = "{st["key"]}", at = {st["at"]}, {cols},\n'
            f'{ind}    small = arrayOf({small}),\n{ind}    big = {big},\n{ind}    fly = {fly},\n'
            f'{ind}    land = arrayOf(heights({_kt_heights(far)}),\n{ind}        heights({_kt_heights(mid)})),\n'
            f'{ind}    soilBits = intArrayOf({bits}),\n{ind}),')
    stages = "\n".join(out)
    roof = ", ".join(f"heights({_kt_heights(r)})" for r in dino.ROOF)
    flat = lambda rows: ", ".join(str(v) for r in rows for v in r)   # noqa: E731
    return (f"    val STAGES = arrayOf(\n{stages}\n    )\n\n"
            f"    /** 동굴 천장 높이 (먼 · 가까운, 칸) */\n    val ROOF = arrayOf({roof})\n\n"
            f"    /** 바닷속 고래 (`o` 는 하늘색 눈) */\n    val WHALE = {_kt_art(dino.WHALE, '    ')}\n\n"
            f"    /** 별 (가로 천분율, y, 깜빡임 박자) 셋씩. 우주는 40 개, 나머지는 앞 16 개 */\n"
            f"    val STARS = intArrayOf({flat(dino.STARS)})\n\n"
            f"    /** 눈송이 (가로 천분율, y, 떨어지는 빠르기 %) 셋씩 */\n    val FLAKES = intArrayOf({flat(dino.FLAKES)})\n\n"
            f"    /** 공기 방울 (가로 천분율, y) 둘씩 */\n    val BUBBLES = intArrayOf({flat(dino.BUBBLES)})\n")


def write_dino() -> None:
    """공룡 점프의 그림표·수치를 `dino/DinoSpec.kt` 로 — 규칙(`DinoGame.kt`)은 손으로 옮긴 것이다."""
    consts = []
    for name in DINO_CONSTS:
        v = getattr(dino, name)
        # 판 크기·자리처럼 곱셈에 섞이는 값은 Float 로 둔다 (정수 나눗셈 함정을 피하려고)
        if name in ("W", "H", "GROUND", "U", "DINO_X", "MIN_JUMP", "MAX_JUMP",
                    "CEILING"):
            v = float(v)
        consts.append(f"    const val {name} = {_kt_num(v)}")
    pairs = []
    for name in DINO_PAIRS:
        vals = getattr(dino, name)
        if any(isinstance(v, float) for v in vals):
            pairs.append(f"    val {name} = floatArrayOf({', '.join(f'{float(v)}f' for v in vals)})")
        else:
            pairs.append(f"    val {name} = intArrayOf({', '.join(str(v) for v in vals)})")
    poses = "".join(f'        "{k}" to {_kt_art(v, "        ")},{NL}' for k, v in dino.POSES.items())
    eyes = "".join(f'        "{k}" to {_kt_pairs(v)},{NL}' for k, v in dino.DINO_EYE.items())
    duck_eyes = "".join(f'        "{k}" to {_kt_pairs(v)},{NL}' for k, v in dino.DUCK_EYE.items())
    birds = ", ".join(_kt_art(b, "        ") for b in dino.BIRD)
    art_name = {id(dino.CACTUS_S): "CACTUS_S", id(dino.CACTUS_L): "CACTUS_L", id(dino.BIRD): "BIRD"}
    kinds = []
    for key, spec in dino.KINDS.items():
        art = spec["art"]
        ref = art_name.get(id(art)) or art_name.get(id(art[0]))
        ref = f"arrayOf({ref})" if ref != "BIRD" else "BIRD"
        kinds.append(f'        "{key}" to Kind({ref}, {spec["min_gap"]}, {float(spec["multi"])}f, '
                     f'{float(spec["min_speed"])}f),')
    kt = DINO_TEMPLATE.format(
        consts=NL.join(consts), pairs=NL.join(pairs), poses=poses, eyes=eyes,
        duck_eyes=duck_eyes, cactus_s=_kt_art(dino.CACTUS_S, "    "),
        cactus_l=_kt_art(dino.CACTUS_L, "    "), birds=birds,
        bird_eye=_kt_pairs(dino.BIRD_EYE), cloud=_kt_art(dino.CLOUD, "    "),
        restart=_kt_art(dino.RESTART, "    "), close=_kt_art(dino.CLOSE, "    "),
        egg=_kt_art(dino.EGG, "    "),
        cracks=", ".join(_kt_pairs(c) for c in dino.EGG_CRACKS),
        kinds=NL.join(kinds),
        stages=_kt_stages(),
    )
    os.makedirs(os.path.dirname(OUT_DINO), exist_ok=True)
    with open(OUT_DINO, "w", encoding="utf-8") as f:
        f.write(kt)


DINO_TEMPLATE = '''package com.kyijgnes.cooldown.dino

/**
 * 공룡 점프 그림표·수치 — **`android/art/make_claudi_icon.py` 가 만든다. 손으로 고치지 말 것.**
 * 원본은 `pc/cooldown_dino.py` 한 곳이다(PC 위젯과 같은 판). 모양·수치를 바꾸려면 그쪽을
 * 고치고 스크립트를 다시 돌린다. 규칙은 `DinoGame.kt` 가 손으로 옮긴 것이라 같이 고친다.
 *
 * 그림은 `#` 한 칸이 `U` px(판 좌표). 판은 600×150, 한 걸음은 1/60초다.
 */
object DinoSpec {{

{consts}

{pairs}

    /** 공룡 자세마다의 그림 — 충돌도 이걸로 본다. 눈은 없고 `DINO_EYE` 칸을 파낸다. */
    val POSES = mapOf(
{poses}    )

    /** 눈 (col, row 가 번갈아) — 서 있을 때 */
    val DINO_EYE = mapOf(
{eyes}    )

    /** 눈 — 숙였을 때 */
    val DUCK_EYE = mapOf(
{duck_eyes}    )

    val CACTUS_S = {cactus_s}

    val CACTUS_L = {cactus_l}

    /** 새 — 날개 올림 / 내림. 두 장의 높이가 같다. */
    val BIRD = arrayOf({birds})

    /** 새 눈 — 장마다 (col, row) */
    val BIRD_EYE = {bird_eye}

    val CLOUD = {cloud}

    /** 다시 하기 — 둥근 화살표 */
    val RESTART = {restart}

    /** 닫기 — 판 왼쪽 위 구석의 도트 ✕ (`CLOSE_AT` 에 그리고 `CLOSE_HIT` 안을 누르면 닫는다) */
    val CLOSE = {close}

    /**
     * 공룡알 — 폰에서 게임으로 들어가는 문. 클로디를 기절시키면 깨어날 때 굴러 나오고, 톡톡 두드려
     * 깨면 판이 된다. `o` 테두리 · `#` 껍데기 · `*` 코랄 점. 칸 크기는 클로디와 같다.
     */
    val EGG = {egg}

    /** 두드릴 때마다 더해지는 금 (col, row 가 번갈아) — 다 쓰고 한 번 더 두드리면 깨진다. */
    val EGG_CRACKS = arrayOf({cracks})

    /** 장애물 종류 — 그림(여러 장이면 번갈아) · 틈 바탕 · 여럿 붙는 속도 · 나오기 시작하는 속도 */
    class Kind(val art: Array<Array<String>>, val minGap: Int, val multi: Float, val minSpeed: Float)

    val KINDS = linkedMapOf(
{kinds}
    )

    // ------------------------------------------------------------ 단계 (그림만 바뀐다)
    /**
     * 단계 그림 — 칸 글자 `#` `+` `*` 마다 색 한 쌍(어두운 테마, 밝은 테마)이 `colors` 에 차례로, `o` 는 하늘색.
     * 크기는 판정 틀(선인장·새)과 같다. 판정은 늘 `KINDS` 그림으로 본다.
     */
    class Look(val frames: Array<Array<String>>, val colors: IntArray)

    /**
     * 단계 하나 — 색은 `intArrayOf(어두운, 밝은)`. `small` 은 `cactus` 자리(번갈아), `big` 은 `cactus_big`,
     * `fly` 는 `bird` 자리. `land` 는 먼·가까운 풍경 높이(칸, `TILE` 길이), `soilBits` 는 땅속 무늬 (밀림, 깊이, 폭) 셋씩.
     */
    class Stage(
        val key: String, val at: Int,
        val sky: IntArray, val far: IntArray, val mid: IntArray, val soil: IntArray,
        val line: IntArray, val dot: IntArray, val glow: IntArray,
        val small: Array<Look>, val big: Look, val fly: Look,
        val land: Array<IntArray>, val soilBits: IntArray,
    )

    private fun heights(s: String) = IntArray(s.length) {{ s[it] - '0' }}

{stages}
    /** 점수가 든 단계 번호 (`STAGES` 의 자리). `STAGE_LOOP` 점마다 처음으로. */
    fun stageOf(score: Int): Int {{
        val s = score % STAGE_LOOP
        var at = 0
        for (i in STAGES.indices) if (s >= STAGES[i].at) at = i
        return at
    }}
}}
'''


main()
