"""
바 캐릭터 팩 — 작업표시줄 바의 클로디 자리에 세울 캐릭터들의 그림. Tk 없음.

사용자 팩의 그림은 저장소에 넣지 않는다. 각자 PC 의 `~/.claude_cooldown_pack/` 폴더에만 둔다
(이 저장소는 공개이고 친구들에게 나눠주므로, 남의 그림이 실려 나가면 안 된다).
캐릭터는 여럿 넣어 둘 수 있고, 위젯에는 고른 **한 명**(`standing`)만 나온다. 고른 게 없으면 넣은 것 중
첫 캐릭터, 넣은 캐릭터가 하나도 없으면 프로그램에 든 기본 캐릭터(`DEFAULT`, 12-31 사용자). 클로디는 고를 수 없고
기본 캐릭터의 자료를 못 읽을 때의 대비로만 선다.
기본 캐릭터의 그림은 `builtin/` 에서 exe 에 실린다(`builtin_pack.py` 가 만들어 저장소에 넣어 둔 것. 이용 조건은 저장소 맨 위 `그림 이용 조건.md`). 사용자 팩 폴더에 안 들어가고,
`characters`·`signature` 는 사용자 팩만 보므로 내보내기와 폰으로 보내기에도 안 섞인다.

    ~/.claude_cooldown_pack/
        설정.json                  {"바 캐릭터": "<이름>"}   비었거나 없는 이름이면 첫 캐릭터
        <캐릭터 이름>/              이름은 사용자가 정한다 (폴더 이름 = 캐릭터 이름)
            서기/ 딴짓/ 걷기/ 인사/  뛰기/ 점프/
            놀람/ 눌림/ 짜증/ 화남/ 포기/ 끌림/ 어질/ 헤롱/ 기절/ 깡충/ 빙글/ 날아감/ 헉헉/ 꽈당/
            앉기/ 쳐다보기/ 간지럼/ 갸웃/ 하트/ 밀기/ 깸/ 허우적/ 먹기/
            허둥/ 잠/ 축하/ 자리비움/
                                       (`MOTIONS` 서른셋, 묶음 넷은 `GROUPS`.
                                        11-21 에 뺀 감정 폴더(슬픔·당황 등)와 12-16 에 뺀 빼꼼 폴더가
                                        남아 있어도 안 읽는다(지우지 않는다).
                                        먹기는 11-22 에 상호작용으로 되살렸다)
            설정.json              {"보는 쪽": "오른쪽"}  그림 속 캐릭터가 보는 쪽
            세부/                  손길마다 다른 그림과 움직임.json (`cooldown_fine` 이 읽는다. 없어도 된다)
            놀이/                  놀이.json 과 물건·장면 그림 (`cooldown_play` 가 읽는다. 없어도 된다)
            차림/<차림 이름>/<동작>/  차림을 입은 그림. 같은 폴더 구조의 작은 팩(`layer`)

- 동작 폴더마다 그림(png·gif·webp, 움직이는 것도 됨)을 넣는다. 그 동작을 할 때 후보 하나를 골라 튼다.
  후보 수 한도는 동작마다 다르다(`LIMITS`: 상호작용 1 · 평소·자리비움 16 · 잠 8 · 나머지 4).
  한도보다 많이 든 폴더는 앞에서부터 한도만큼만 쓴다(나머지는 지우지 않고 둔다).
- 동작 폴더의 `움직임.json`(있으면)이 고정 그림에 효과를 주고 여러 장을 한 후보로 잇는다(`motion_meta`).
      {"그림": {"<파일명>": {"효과": "통통", "세기": 2, "보는 쪽": "왼쪽", "크기": 1.3}},
       "이어 붙이기": [{"이름": "..", "그림": ["a.png", "b.png"], "간격": 0.3, "효과": "없음"}],
       "다음": {"<파일명>": ["<평소 동작>/<파일명>", ...]}}
  「크기」는 바 높이의 몇 배로 그리나(0.5~1.7). 우산처럼 위로 긴 그림도 몸이 같은 크기로 보이게 한다.
  1 이 넘는 몫은 바 위에 나와 있을 때만 쓴다(바 안에서는 바 높이까지).
  「다음」은 평소 동작에서 이 그림 다음에 자연스러운 그림들이다(`next_clips`, 대개 `NEXT_RATE` 로 따른다).
  묶음 하나 = 후보 하나. 묶음에만 쓰인 그림은 따로 후보가 되지 않는다. 어디에도 안 적힌 그림은
  따로 후보이고 동작마다 정한 기본 효과(`DEFAULT_FX`)를 받는다. 효과는 PIL 로 장면을 미리 굽는다(`bake`).
- 비어 있는 동작은 `FALLBACK` 으로 빌린다. **서기 한 장만 있어도 캐릭터로 친다.**
- 이름이 `_` 나 `.` 로 시작하는 폴더는 캐릭터가 아니다(잠깐 빼 둔 것).
"""

from __future__ import annotations

import glob
import json
import math
import os
import random
import re
import shutil
import time
from datetime import timezone
from itertools import islice
from typing import NamedTuple

# 시험할 때는 CLAUDE_COOLDOWN_PACK 으로 다른 폴더를 가리킨다(사용자 팩을 안 건드리게)
PACK_DIR = os.environ.get("CLAUDE_COOLDOWN_PACK") or os.path.join(
    os.path.expanduser("~"), ".claude_cooldown_pack")
# 프로그램에 같이 든 캐릭터 (exe 에서는 `_internal/builtin`)
BUILTIN_DIR = os.environ.get("CLAUDE_COOLDOWN_BUILTIN") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "builtin")
DEFAULT = "인테그"
EXTS = (".png", ".gif", ".webp", ".apng")

# 동작 이름 = 폴더 이름 (11-20 둘째: 열일곱 가지, 넷째: 감정 여섯을 더해 스물셋, 11-21: 상호작용 열셋을 더해 서른여섯. 이름은 GPT 그림 분배와 맞춘 것이라 그대로 둔다)
# 평소(거닐며 늘 보이는 것) · 이동 · 상호작용(누르고 끌면 나오는 것) · 상태(사용량·자리비움).
# 11-21 감정 묶음(슬픔·당황·먹기·부끄럼·신남·심심)은 뺐다(사용자: 언제 쓰이는지 모르겠다, 상호작용 그림으로).
EVERYDAY = ("서기", "딴짓", "걷기", "인사")
MOVES = ("뛰기", "점프")
# 상호작용(11-21 사용자: 상호작용 하나에 그림 하나, 대신 종류를 훨씬 많이). 뒤 열셋은 11-21 에 더한 것,
# 이름은 팩 고르기 화면과 맞춘 것이라 그대로 둔다. 그림이 없으면 FALLBACK 으로 빌리고 효과를 입힌다.
# 어질·헤롱·기절은 끌며 흔든 세 단계(11-21). 헉헉(던져져 땅에 닿음)·먹기(막대 위에 놓음)는 11-22.
INTERACT = ("놀람", "눌림", "짜증", "화남", "포기", "끌림", "어질", "헤롱", "기절",
            "깡충", "빙글", "날아감", "헉헉", "꽈당", "앉기", "쳐다보기", "간지럼",
            "갸웃", "하트", "밀기", "깸", "허우적", "먹기")
STATES = ("허둥", "잠", "축하", "자리비움")
MOTIONS = EVERYDAY + MOVES + INTERACT + STATES
GROUPS = (("평소", EVERYDAY), ("이동", MOVES), ("상호작용", INTERACT), ("상태", STATES))
MOTION_LABELS = {
    "서기": "가만히 서 있음",
    "딴짓": "오래 가만있을 때 딴짓",
    "걷기": "천천히 거닒",
    "인사": "가끔 손 흔듦",
    "뛰기": "제자리로 달려감",
    "점프": "반김·축하 폴짝",
    "놀람": "한 번 누름",
    "눌림": "길게 누르는 동안",
    "짜증": "자꾸 누름",
    "화남": "더 자꾸 누름",
    "포기": "계속 눌러 체념함",
    "끌림": "끌어서 옮기는 동안",
    "어질": "끌며 흔듦 (1단계)",
    "헤롱": "더 흔듦 (2단계)",
    "기절": "끝까지 흔듦 (3단계)",
    "깡충": "두 번 누름",
    "빙글": "휠 굴림",
    "날아감": "던져서 버둥대며 날아감",
    "헉헉": "날아가 닿은 뒤 숨 고름",
    "꽈당": "높이서 떨어져 쓰러짐",
    "앉기": "창 제목 줄에 앉아 있음",
    "쳐다보기": "커서가 가까이 2초 머묾",
    "간지럼": "커서로 좌우로 문지름",
    "갸웃": "몸 위에 커서 4초 멈춤",
    "하트": "가운데 단추 누름",
    "밀기": "걷다 막대 끝을 밂",
    "깸": "자는 중에 누름",
    "허우적": "높은 데서 떨어지는 동안",
    "먹기": "사용량 막대 위에 놓음",
    "허둥": "사용량 80% 넘음",
    "잠": "한도 다 참",
    "축하": "한도 풀림",
    "자리비움": "PC를 한참 안 씀",
}
# 빈 동작은 차례대로 빌린다 (한 단계만 본다. 거기도 비었으면 다음 것, 끝내 없으면 아무 그림이나)
FALLBACK = {
    "서기": (),
    "딴짓": ("서기",),
    "걷기": ("서기",),
    "인사": ("놀람", "서기"),
    "뛰기": ("걷기", "서기"),
    "점프": ("축하", "놀람", "서기"),
    "놀람": ("서기",),
    "눌림": ("놀람", "서기"),
    "짜증": ("놀람", "서기"),
    "화남": ("짜증", "놀람", "서기"),
    "포기": ("잠", "눌림", "서기"),
    "끌림": ("놀람", "허둥", "서기"),
    "어질": ("끌림", "놀람", "서기"),
    "헤롱": ("기절", "어질", "끌림", "서기"),
    "기절": ("잠", "눌림", "서기"),  # ★ 기절은 흔들기 3단계 전용. 꽈당을 빌리지 않는다 (11-21)
    "깡충": ("점프", "놀람", "서기"),
    "빙글": ("놀람", "서기"),
    "날아감": ("끌림", "놀람", "서기"),
    "헉헉": ("놀람", "눌림", "서기"),  # 기절·꽈당을 빌리지 않는다 (쓰러지지 않는다)
    "꽈당": ("놀람", "눌림", "서기"),  # ★ 기절을 빌리지 않는다. 빌린 그림은 쓰러졌다 일어난다 (11-21)
    "앉기": ("인사", "서기"),
    "쳐다보기": ("서기",),
    "간지럼": ("인사", "서기"),
    "갸웃": ("서기",),
    "하트": ("인사", "서기"),
    "밀기": ("걷기", "서기"),
    "깸": ("놀람", "서기"),
    "허우적": ("허둥", "끌림", "놀람", "서기"),
    "먹기": (),  # 비면 빌리지 않고 서기 그림을 쭈그렸다 폈다 굽어 씹는다 (바 캐릭터가 한다)
    "허둥": ("뛰기", "걷기", "서기"),
    "잠": ("서기",),
    "축하": ("점프", "인사", "서기"),
    "자리비움": ("잠", "딴짓", "서기"),
}
MAX_CHARS = 8  # 넣어 둘 수 있는 캐릭터 수 (바에는 한 명만 나온다)
CLAUDI = "클로디"
# 동작 하나에 둘 수 있는 후보 수 (이어 붙이기 묶음은 한 개로 센다). 11-21 사용자:
# 상호작용은 하나에 그림 하나(누르면 늘 같은 반응), 대기·자리비움은 여럿 둬도 된다.
# 한도보다 많이 든 팩은 앞에서부터 한도만큼만 쓴다(`candidates`). 지우지는 않는다.
LIMITS = {**{m: 4 for m in MOVES + STATES}, **{m: 1 for m in INTERACT},
          **{m: 16 for m in EVERYDAY}, "자리비움": 16, "잠": 8}
MAX_PER_MOTION = max(LIMITS.values())  # 옛 이름 (가장 큰 한도)
MAX_FILES_PER_MOTION = 64  # 묶음까지 쳐서 동작 폴더 하나에 둘 그림 파일 수 (팩 넣기 막이)

TIGHT_AT = 80.0  # 주인공 한도(5시간, 없으면 주간) 사용량이 이 이상이면 허둥
FULL_AT = 99.5  # 이 이상이면 잠
RESET_DROP = 30.0  # 주인공 한도가 이만큼 넘게 한꺼번에 내려가면 초기화로 본다
BAD_NAME = set('\\/:*?"<>|')


OUTFITS = "차림"  # 캐릭터 폴더 안에서 차림들이 든 폴더
FACES = ("왼쪽", "오른쪽", "정면")  # 그림마다 보는 쪽. 정면은 좌우를 안 뒤집는다


# ---------------------------------------------------------------- 설정 파일
def _read_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8-sig") as f:  # BOM 붙은 것도 읽는다
            got = json.load(f)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_json(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def settings(root: str = PACK_DIR) -> dict:
    return _read_json(os.path.join(root, "설정.json"))


def set_setting(key: str, value, root: str = PACK_DIR) -> None:
    data = settings(root)
    data[key] = value
    _write_json(os.path.join(root, "설정.json"), data)


def active(root: str = PACK_DIR) -> str | None:
    """**사용자가 넣은 캐릭터** 중 고른 것. 고른 것이 그 안에 없으면 첫 캐릭터, 넣은 것이 없으면 None.
    위젯에 서는 것은 `standing` 으로 묻는다(폰으로 보내는 팩만 이쪽을 쓴다)."""
    have = characters(root)
    name = settings(root).get("바 캐릭터")
    return name if name in have else have[0] if have else None


def builtins() -> list[str]:
    """프로그램에 든 캐릭터 (자료가 빠졌으면 빈 줄)."""
    return [DEFAULT] if any_clip(DEFAULT, BUILTIN_DIR) else []


def standing(root: str = PACK_DIR) -> tuple[str, str] | None:
    """위젯에 세울 캐릭터의 (이름, 그림이 있는 폴더). None 이면 클로디(기본 캐릭터의 자료를 못 읽음).
    팩은 있는데 고른 것이 없으면(옛 설정의 「클로디」 도 그 뜻이다) 팩의 첫 캐릭터가 선다. 같은 이름이 둘 다에 있으면 사용자가 넣은 것이 선다."""
    have, name = characters(root), settings(root).get("바 캐릭터")
    if name in have:
        return name, root
    mine = builtins()
    if name in mine:
        return name, BUILTIN_DIR
    return (have[0], root) if have else (mine[0], BUILTIN_DIR) if mine else None


def standing_name(root: str = PACK_DIR) -> str:
    got = standing(root)
    return got[0] if got else CLAUDI


def choices(have: list[str]) -> list[str]:
    """고르는 칸에 놓을 이름: 기본 캐릭터, 넣은 캐릭터(`have`). 클로디는 없다(12-28 사용자)."""
    return [n for n in builtins() if n not in have] + have


def set_active(name: str | None, root: str = PACK_DIR) -> None:
    """고른 캐릭터를 적는다. None 이면 고른 것 없음."""
    set_setting("바 캐릭터", name or CLAUDI, root)


def char_settings(char: str, root: str = PACK_DIR) -> dict:
    return _read_json(os.path.join(root, char, "설정.json"))


def faces_right(char: str, root: str = PACK_DIR) -> bool:
    """그림 속 캐릭터가 오른쪽을 보고 있나 (걷는 쪽에 맞춰 좌우를 뒤집을 때 쓴다)."""
    return char_settings(char, root).get("보는 쪽", "오른쪽") != "왼쪽"


def face_word(v) -> str:
    return v if isinstance(v, str) and v in FACES else ""


def flips(clip, going_right: bool, char_right: bool) -> bool:
    """그 그림을 좌우로 뒤집어야 하나. 그림에 보는 쪽이 안 적혔으면 캐릭터 설정(`faces_right`)을 따른다."""
    if clip is not None and clip.faces == "정면":
        return False
    right = char_right if clip is None or not clip.faces else clip.faces == "오른쪽"
    return going_right != right


# ---------------------------------------------------------------- 캐릭터·그림 찾기
def _body(char: str, layer: str = "") -> str:
    """그림을 찾을 폴더(팩 폴더에서의 자리). `layer` 가 있으면 그 차림 폴더이고 맨몸으로 안 내려간다."""
    return os.path.join(char, OUTFITS, layer) if layer else char


def any_clip(char: str, root: str = PACK_DIR, layer: str = "") -> bool:
    return any(clips(char, m, root, layer) for m in MOTIONS)


def all_characters(root: str = PACK_DIR) -> list[str]:
    """그림이 없어도 폴더가 있는 캐릭터까지 (팩 넣기·내보내기가 쓴다)."""
    if not os.path.isdir(root):
        return []
    return sorted(n for n in os.listdir(root)
                  if not n.startswith(("_", ".")) and os.path.isdir(os.path.join(root, n)))


def characters(root: str = PACK_DIR) -> list[str]:
    """고를 수 있는 캐릭터 (그림이 하나라도 있는 것, 이름 순, `MAX_CHARS` 까지)."""
    return [c for c in all_characters(root) if any(clips(c, m, root) for m in MOTIONS)][:MAX_CHARS]


def signature(root: str = PACK_DIR) -> tuple:
    """팩 폴더 지문(파일 경로·크기·고친 시각). 바뀌었는지만 볼 때 쓴다(앱이 3초마다)."""
    out = []
    if not os.path.isdir(root):
        return ()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(("_", ".")))
        for name in sorted(filenames):
            p = os.path.join(dirpath, name)
            try:
                st = os.stat(p)
            except OSError:
                continue
            out.append((p, st.st_size, int(st.st_mtime)))
    return tuple(out)


def present(root: str = PACK_DIR) -> bool:
    return bool(characters(root))


def clips(char: str, motion: str, root: str = PACK_DIR, layer: str = "") -> list[str]:
    """그 캐릭터(의 차림)·동작 폴더에 바로 들어 있는 그림 파일들 (이름 순)."""
    folder = os.path.join(root, _body(char, layer), motion)
    if not os.path.isdir(folder):
        return []
    return sorted(p for p in glob.glob(os.path.join(folder, "*")) if p.lower().endswith(EXTS))


def pick(char: str, motion: str, root: str = PACK_DIR, avoid: str | None = None) -> str | None:
    """동작 하나에 틀 그림 파일 하나 (옛 약속, 묶음의 첫 장을 준다). 바 캐릭터는 `pick_clip` 을 쓴다."""
    got = pick_clip(char, motion, root, avoid=[avoid] if avoid else ())
    return got.files[0] if got else None


# ---------------------------------------------------------------- 움직임.json · 후보
META = "움직임.json"
EFFECTS = ("없음", "통통", "좌우", "흔들", "떨기", "숨쉬기", "쭈그러짐", "쓰러짐", "빙글", "헤롱", "버둥")
# 움직임.json 에 안 적힌 고정 그림이 받는 효과 (동작에 알맞게). 기절은 제자리에서 헤롱헤롱 비틀댄다(11-22: 안 넘어짐).
# 날아감은 버둥(팔다리 허우적대듯 빠르게 뒤틀림). 버둥은 움직이는 그림에도 장면마다 덧입힌다.
# ★ 빌려 온 그림도 **빌린 동작의 기본 효과**를 받는다(`pick_clip`): 기절 그림이 없어 서기를 빌려도 헤롱.
DEFAULT_FX = {
    "서기": ("숨쉬기", 1), "딴짓": ("좌우", 1), "걷기": ("통통", 1), "인사": ("흔들", 2),
    "뛰기": ("통통", 2), "점프": ("통통", 3),
    "놀람": ("쭈그러짐", 2), "눌림": ("쭈그러짐", 1), "짜증": ("떨기", 1), "화남": ("떨기", 3),
    "포기": ("숨쉬기", 1), "끌림": ("흔들", 3),
    "어질": ("흔들", 3), "헤롱": ("헤롱", 2), "기절": ("헤롱", 3),
    "깡충": ("통통", 3), "빙글": ("빙글", 2), "날아감": ("버둥", 2), "헉헉": ("숨쉬기", 2),
    "꽈당": ("쓰러짐", 2), "먹기": ("통통", 1),
    "앉기": ("숨쉬기", 1), "쳐다보기": ("숨쉬기", 1), "간지럼": ("떨기", 1), "갸웃": ("좌우", 1),
    "하트": ("통통", 2), "밀기": ("떨기", 1), "깸": ("떨기", 3),
    "허우적": ("흔들", 3),
    "허둥": ("떨기", 2), "잠": ("숨쉬기", 2), "축하": ("통통", 3), "자리비움": ("숨쉬기", 1),
}
NEXT_RATE = 0.7  # 평소 동작 다음 그림을 「다음」에 적힌 것에서 고르는 몫
NEXT_MAX = 16    # 「다음」 한 칸에 적을 수 있는 그림 수
GAP_MIN, GAP_MAX = 0.1, 1.0
SIZE_MIN, SIZE_MAX = 0.5, 3.0     # 큰 쪽: 머리에 쓴 것이 몸보다 큰 그림


class Clip(tuple):
    """후보 하나: (key, files, effect, power, gap, faces, still, size). key 는 캐시·같은 것 피하기에 쓰는 이름.
    faces 는 그림이 보는 쪽(`FACES`, 빈 값이면 캐릭터 설정), still 이면 움직이는 그림도 첫 장만 쓴다.
    size 는 바 높이의 몇 배로 그리나(1 이 넘는 몫은 바 위에 나와 있을 때만)."""
    __slots__ = ()

    def __new__(cls, key: str, files: tuple, effect: str = "없음", power: int = 2, gap: float = 0.3,
                faces: str = "", still: bool = False, size: float = 1.0):
        return super().__new__(cls, (key, tuple(files), effect, power, gap, faces, still, size))

    key = property(lambda s: s[0])
    files = property(lambda s: s[1])
    effect = property(lambda s: s[2])
    power = property(lambda s: s[3])
    gap = property(lambda s: s[4])
    faces = property(lambda s: s[5])
    still = property(lambda s: s[6])
    size = property(lambda s: s[7])


def _fx(v) -> str | None:
    return v if isinstance(v, str) and v in EFFECTS else None


def _power(v) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 3 else 2


def size_of(v) -> float:
    """그림에 적힌 「크기」. 없거나 틀리면 1."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
        return 1.0
    return float(min(SIZE_MAX, max(SIZE_MIN, v)))


def _pic_name(name) -> bool:
    return isinstance(name, str) and bool(name) and clean_name(name) == name \
        and name.lower().endswith(EXTS)


def meta_empty(meta: dict) -> bool:
    return not (meta["그림"] or meta["이어 붙이기"] or meta["다음"])


def clean_meta(got) -> dict:
    """움직임.json 내용을 약속대로 걸러 낸다. 모르는 칸·틀린 값은 버린다(없는 것처럼)."""
    out: dict = {"그림": {}, "이어 붙이기": [], "다음": {}}
    if not isinstance(got, dict):
        return out
    nxt = got.get("다음")
    if isinstance(nxt, dict):
        for name, targets in nxt.items():
            if not _pic_name(name) or not isinstance(targets, list):
                continue
            keep = []
            for t in targets:
                if not isinstance(t, str) or t.count("/") != 1:
                    continue
                m, f = t.split("/")
                if m in EVERYDAY and _pic_name(f) and t not in keep:
                    keep.append(t)
            if keep:
                out["다음"][name] = keep[:NEXT_MAX]
    pics = got.get("그림")
    if isinstance(pics, dict):
        for name, conf in pics.items():
            if not isinstance(name, str) or clean_name(name) != name or not name.lower().endswith(EXTS):
                continue
            conf = conf if isinstance(conf, dict) else {}
            face = face_word(conf.get("보는 쪽"))
            row = {"효과": _fx(conf.get("효과")) or "없음", "세기": _power(conf.get("세기"))}
            size = size_of(conf.get("크기"))
            if (face or size != 1) and "효과" not in conf:
                row = {}  # 보는 쪽·크기만 적은 그림은 동작의 기본 효과를 그대로 받는다
            if face:
                row["보는 쪽"] = face
            if size != 1:
                row["크기"] = size
            out["그림"][name] = row
    groups = got.get("이어 붙이기")
    if isinstance(groups, list):
        for i, g in enumerate(groups):
            if not isinstance(g, dict) or not isinstance(g.get("그림"), list):
                continue
            files = [f for f in g["그림"] if isinstance(f, str) and clean_name(f) == f
                     and f.lower().endswith(EXTS)]
            if not files:
                continue
            gap = g.get("간격")
            gap = min(GAP_MAX, max(GAP_MIN, float(gap))) if isinstance(gap, (int, float)) \
                and not isinstance(gap, bool) else 0.3
            name = g.get("이름") if isinstance(g.get("이름"), str) else f"묶음 {i + 1}"
            out["이어 붙이기"].append({"이름": name, "그림": files, "간격": gap,
                                   "효과": _fx(g.get("효과")) or "없음", "세기": _power(g.get("세기"))})
    return out


def motion_meta(char: str, motion: str, root: str = PACK_DIR, layer: str = "") -> dict:
    """그 동작 폴더의 움직임.json (걸러 낸 것). 없거나 깨졌으면 빈 약속."""
    return clean_meta(_read_json(os.path.join(root, _body(char, layer), motion, META)))


def plan_clips(names: list[str], meta: dict, motion: str, folder: str = "") -> list[Clip]:
    """폴더 안 그림 이름들 + 움직임.json → 후보들. 파일이 없는 묶음 그림은 뺀다."""
    have = set(names)
    out = []
    grouped = set()
    pics = meta["그림"]
    for i, g in enumerate(meta["이어 붙이기"]):
        files = [f for f in g["그림"] if f in have]
        grouped.update(g["그림"])
        if files:
            out.append(Clip(f"{folder}|{i}|{g['이름']}", [os.path.join(folder, f) for f in files],
                            g["효과"], g["세기"], g["간격"], pics.get(files[0], {}).get("보는 쪽", ""),
                            size=pics.get(files[0], {}).get("크기", 1.0)))
    singles = []
    for n in names:
        conf = pics.get(n, {})
        if "효과" not in conf and n in grouped:
            continue  # 묶음에만 쓰인 그림
        fx, power = (conf["효과"], conf["세기"]) if "효과" in conf else DEFAULT_FX.get(motion, ("없음", 2))
        singles.append(Clip(os.path.join(folder, n), [os.path.join(folder, n)], fx, power,
                            faces=conf.get("보는 쪽", ""), size=conf.get("크기", 1.0)))
    return singles + out


def candidates(char: str, motion: str, root: str = PACK_DIR, layer: str = "") -> list[Clip]:
    """그 동작의 후보들 (그림 하나 또는 이어 붙이기 묶음 하나가 후보 하나). 한도까지만."""
    files = clips(char, motion, root, layer)
    if not files:
        return []
    folder = os.path.dirname(files[0])
    got = plan_clips([os.path.basename(p) for p in files], motion_meta(char, motion, root, layer), motion,
                     folder)
    return got[:limit(motion)]


def limit(motion: str) -> int:
    return LIMITS.get(motion, 2)


def own(char: str, motion: str, root: str = PACK_DIR, layer: str = "") -> bool:
    """그 동작 그림을 제 것으로 갖고 있나 (빌리지 않고)."""
    return bool(clips(char, motion, root, layer))


def borrowed(clip: Clip, motion: str, still: bool = False) -> Clip:
    """빌려 온 후보에 빌린 동작의 기본 효과를 준다(기절 그림이 없어 서기를 빌려도 헤롱헤롱).
    key 에 동작을 붙여 제 것과 캐시가 안 겹치게 한다. 움직이는 그림은 효과가 원래 안 먹는데,
    `still`(차림)이면 첫 장만 뽑아 효과를 준다: 서기 하나뿐인 차림도 끌림·기절·잠이 다르게 보인다."""
    fx, power = DEFAULT_FX.get(motion, ("없음", 2))
    return Clip(f"{motion}<{clip.key}", clip.files, fx, power, clip.gap, clip.faces, still, clip.size)


def pick_clip(char: str, motion: str, root: str = PACK_DIR, avoid=(), stable: bool = False,
              layer: str = "") -> Clip | None:
    """동작 하나에 틀 후보 하나. 없으면 빌려 오고(FALLBACK), 그래도 없으면 아무 그림이나.
    `avoid` 는 최근에 튼 것들의 key — 남는 게 있으면 그것들을 피한다(평소 동작이 잇달아 같지 않게).
    `stable` 이면 늘 첫 후보 (상호작용: 빌려 온 동작에 그림이 여럿이어도 같은 반응).
    `layer`(차림 이름)를 주면 그 차림 폴더 안에서만 찾고 빌린다. 맨몸 그림은 절대 안 나온다."""
    for m in (motion, *FALLBACK.get(motion, ()), *MOTIONS):
        found = candidates(char, m, root, layer)
        if found:
            if m != motion:
                found = [borrowed(c, motion, still=bool(layer)) for c in found]
            if stable:
                return found[0]
            rest = [c for c in found if c.key not in avoid]
            return random.choice(rest or found)
    return None


def rest_clip(char: str, root: str = PACK_DIR, layer: str = "") -> Clip | None:
    """평소 그림 사이에 잠깐 쉬는 서기 한 장 (늘 같은 것: 서기 첫 후보. 없으면 빌린 것)."""
    found = candidates(char, "서기", root, layer)
    return found[0] if found else pick_clip(char, "서기", root, layer=layer)


def next_clips(char: str, clip: Clip, root: str = PACK_DIR, layer: str = "") -> list[tuple[str, Clip]]:
    """이 평소 그림 다음에 자연스러운 그림들 [(동작, 후보)] (그 폴더 움직임.json 의 「다음」).
    묶음은 첫 장 이름으로 찾는다. 없는 동작·없는 파일·한도 밖 후보는 빼고 낸다."""
    if not clip or not clip.files:
        return []
    folder = os.path.dirname(clip.files[0])
    if os.path.basename(folder) not in EVERYDAY:
        return []
    meta = clean_meta(_read_json(os.path.join(folder, META)))
    targets = meta["다음"].get(os.path.basename(clip.files[0]), [])
    out = []
    for t in targets:
        m, f = t.split("/")
        for c in candidates(char, m, root, layer):
            if os.path.basename(c.files[0]) == f:
                out.append((m, c))
                break
    return out


# ---------------------------------------------------------------- 사용량 → 분위기
def mood(main: float | None, week: float | None) -> str:
    """사용량으로 캐릭터 기분을 정한다: 여유 · 허둥 · 잠. `main` 은 주인공 한도(5시간, 없으면 주간).
    잠은 주인공·주간 어느 쪽이든 한도에 닿으면, 허둥은 주인공만 본다."""
    if any(p is not None and p >= FULL_AT for p in (main, week)):
        return "잠"
    if main is not None and main >= TIGHT_AT:
        return "허둥"
    return "여유"


def was_reset(before: float | None, after: float | None) -> bool:
    """주인공 한도가 초기화됐는가. 크게 떨어졌을 때만 (작은 오르내림은 무시)."""
    return before is not None and after is not None and before - after >= RESET_DROP


FREED_LATE = 1200.0     # 미리 풀린 것은 이만큼(초) 안에 이어 받은 값이어야 믿는다
FREED_KEEP = 12 * 3600.0    # 풀린 지 이만큼(초) 안에 사람이 돌아오면 한 번 보여 준다
FREED_SAME = 120.0      # 초기화 시각은 받을 때마다 조금 다르다. 이 안이면 같은 시각


class Freed:
    """한도가 진짜로 막 풀렸나. 값이 크게 내려가고, 그 창의 초기화 시각이 지금 지났을 때 창 하나에 한 번만.
    처음 받은 값, 꺼져 있던 사이에 풀린 것, 값이 잠깐 튄 것은 아니다. 보여 줄 것은 `shown()` 까지 하나만 남긴다."""

    def __init__(self):
        self.last: dict = {}    # 한도 → (퍼센트, 초기화 시각, 받은 때)
        self.done: dict = {}    # 한도 → 이미 알린 창의 초기화 시각
        self.till = 0.0         # 아직 못 보여 준 것은 이때까지만

    @staticmethod
    def _sec(when) -> float | None:
        if when is None:
            return None
        return (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).timestamp()

    def feed(self, usage) -> bool:
        """새 사용량. 이번에 풀린 한도가 있으면 참."""
        at, hit = self._sec(usage.fetched_at), False
        for name in ("five", "week"):
            limit = getattr(usage, name)
            if limit.pct is None:
                continue
            was, now = self.last.get(name), (limit.pct, self._sec(limit.resets_at), at)
            self.last[name] = now
            if was is None or not was_reset(was[0], now[0]):
                continue
            end, done = was[1], self.done.get(name)
            if end is None or done is not None and abs(end - done) < FREED_SAME:
                continue
            early = now[1] is not None and now[1] > end + FREED_LATE and at - was[2] <= FREED_LATE     # 회사가 미리 풀어 줬다
            if -FREED_SAME <= at - end <= FREED_KEEP or at < end and early:
                self.done[name], hit = end, True
                self.till = max(self.till, min(at, end) + FREED_KEEP)
        return hit

    def left(self, usage) -> float:
        """보여 줄 것이 남았으면 버릴 때까지 남은 초, 없으면 0."""
        return max(0.0, self.till - self._sec(usage.fetched_at))

    def shown(self) -> None:
        self.till = 0.0


# ---------------------------------------------------------------- 그림 읽기·맞추기
FRAME_MIN_MS = 10   # 이보다 짧은 장면 길이는 이만큼으로 (0·없음은 FRAME_ZERO_MS)
FRAME_ZERO_MS = 100


def frame_ms(ms) -> int:
    """파일에 든 장면 길이 → 틀 길이(ms). 길이가 없거나 0 이면 브라우저처럼 100ms."""
    try:
        ms = int(round(float(ms)))
    except (TypeError, ValueError):
        return FRAME_ZERO_MS
    return FRAME_ZERO_MS if ms <= 0 else max(FRAME_MIN_MS, ms)


def read_frames(path: str, most: int = 0):
    """그림 파일 → [(RGBA, ms), ...] (크기 그대로). ms 는 **그 장면의** 길이(파일에 든 그대로).
    ★ WebP 는 장면을 읽어야(`convert`·`load`) 그 장면 길이가 info 에 담긴다. 읽기 전에 보면 앞 장면
    길이가 나와 한 장씩 밀리고 첫 장은 100ms 가 됐다(11-21 사용자: 놀람이 원래보다 느리다).
    `most` 를 주면 앞에서 그만큼만 읽는다."""
    return list(islice(_each_frame(path), most or None))


def _each_frame(path: str):
    """`read_frames` 를 한 장씩. 다 쥐지 않아도 될 때 쓴다(75장짜리 하나가 34MB 다)."""
    from PIL import Image, ImageSequence

    with Image.open(path) as im:
        for frame in ImageSequence.Iterator(im):
            rgba = frame.convert("RGBA")
            yield rgba, frame_ms(frame.info.get("duration"))


_RUN = re.compile(rb"\xff+")  # 한 줄에서 이어진 진한 점들
CROP_ALPHA = 40      # 이보다 옅은 점은 테두리를 잴 때 없는 것으로 본다 (그림자·번진 가장자리)
CROP_TAIL = 0.004    # 가장자리 쪽에 이만큼(몫)도 안 되는 점들은 잘라 낸다 (멀리 떨어진 작은 꾸밈)
CROP_PART = 0.1      # 한 장면에서 가장 큰 덩어리(몸)의 이만큼이 넘는 덩어리도 몸으로 보고 안 자른다


def _body_box(mask):
    """한 장면의 **이어진 몸** 네모. `mask` 는 0/255 그림. 떨어진 작은 덩어리는 뺀다. 없으면 None.
    줄마다 이어진 토막을 찾아 윗줄 토막과 닿으면(비스듬히도) 한 덩어리로 묶는다."""
    w, h = mask.size
    data = mask.tobytes()
    parts = []   # 덩어리: [넓이, 왼쪽, 위, 오른쪽, 아래]
    up = []      # 덩어리 번호 → 합쳐진 번호

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i

    prev = []
    for y in range(h):
        cur, k = [], 0
        for m in _RUN.finditer(data, y * w, (y + 1) * w):
            x0, x1 = m.start() - y * w, m.end() - y * w
            me = len(parts)
            parts.append([x1 - x0, x0, y, x1, y + 1])
            up.append(me)
            while k < len(prev) and prev[k][1] < x0:
                k += 1
            j = k
            while j < len(prev) and prev[j][0] <= x1:
                a, b = root(prev[j][2]), root(me)
                if a != b:
                    p, q = parts[a], parts[b]
                    parts[a] = [p[0] + q[0], min(p[1], q[1]), min(p[2], q[2]), max(p[3], q[3]), max(p[4], q[4])]
                    up[b] = a
                j += 1
            cur.append((x0, x1, me))
        prev = cur
    whole = [parts[i] for i in range(len(parts)) if up[i] == i]
    if not whole:
        return None
    least = max(p[0] for p in whole) * CROP_PART
    return _join([p[1:] for p in whole if p[0] >= least])


def _join(boxes):
    """네모들을 다 담는 네모."""
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def content_box(images):
    """여러 장에 걸친 **캐릭터가 있는 네모** (left, top, right, bottom). 없으면 None.

    11-20 넷째(그림이 잘 안 보인다): 카카오 이모티콘은 캐릭터에서 멀리 떨어진 옅은 점·작은 꾸밈이
    한두 장면에 있어서, 그것까지 넣어 자르면 캐릭터가 칸 한쪽에 작게 그려졌다. 그래서 옅은 점은 빼고
    (`CROP_ALPHA`), 모든 장면을 합친 진하기를 가로·세로로 더해 양 끝의 아주 적은 몫(`CROP_TAIL`)은 걷는다.
    그러고 나서 장면마다 이어진 몸(`_body_box`)은 도로 다 담는다: 몫만 보고 걷으면 귀 끝·발끝이 잘린다(12-16).
    ★ 장면마다 따로 자르지 않는다 (움직일 때 들썩인다)."""
    from PIL import ImageChops

    total, masks, boxes = None, [], []
    for im in images:
        boxes.append(im.getbbox())
        a = im.getchannel("A").point(lambda v: 255 if v >= CROP_ALPHA else 0)
        total = a if total is None or total.size != a.size else ImageChops.lighter(total, a)
        one = a.getbbox()
        if one:
            masks.append((one, a.crop(one)))
    if total is None:
        return None
    box = total.getbbox()
    if box is None:  # 다 옅다: 그래도 무언가 있으면 그 테두리
        boxes = [b for b in boxes if b]
        return _join(boxes) if boxes else None
    from PIL import Image

    core = total.crop(box)
    bw, bh = core.size
    # 열·줄마다 진한 점의 몫 (평균으로 줄이면 더한 것과 비례한다, 점마다 돌지 않아 빠르다)
    def flat(im):
        get = getattr(im, "get_flattened_data", None) or im.getdata
        return list(get())

    cols = [v * bh for v in flat(core.convert("F").resize((bw, 1), Image.BOX))]
    rows = [v * bw for v in flat(core.convert("F").resize((1, bh), Image.BOX))]
    mass = sum(rows)

    def trim(prof):
        cut = mass * CROP_TAIL
        lo, hi = 0, len(prof)
        acc = 0.0
        while lo < hi - 1 and acc + prof[lo] <= cut:
            acc += prof[lo]
            lo += 1
        acc = 0.0
        while hi - 1 > lo and acc + prof[hi - 1] <= cut:
            acc += prof[hi - 1]
            hi -= 1
        return lo, hi

    l, r = trim(cols)
    t, b = trim(rows)
    out = (box[0] + l, box[1] + t, box[0] + r, box[1] + b)
    for one, mask in masks:
        if _join([out, one]) != out:    # 이미 다 담긴 장면은 덩어리를 세지 않는다 (결과가 같고, 세는 일이 가장 느리다)
            body = _body_box(mask)
            out = _join([out, (one[0] + body[0], one[1] + body[1], one[0] + body[2], one[1] + body[3])])
    return out


def halo(img, alpha: int = 110):
    """그림 둘레에 1px 밝은 테두리를 깐다 (어두운 바에서 어두운 선이 묻히지 않게)."""
    from PIL import Image, ImageFilter

    a = img.getchannel("A")
    ring = a.filter(ImageFilter.MaxFilter(3)).point(lambda v: alpha if v >= 60 else 0)
    under = Image.new("RGBA", img.size, (255, 255, 255, 0))
    under.putalpha(ring)
    return Image.alpha_composite(under, img)


def fit_frames(frames, height: int, speed: float = 1.0, width: int | None = None):
    """[(RGBA, ms)] 의 투명 테두리를 걷고 높이·폭 안에 맞춘다(바닥 가운데 정렬).
    ★ 모든 프레임에 걸친 네모 하나로 자른다 — 프레임마다 따로 자르면 움직일 때 들썩인다."""
    return _fit(lambda: frames, height, speed, width)


def _fit(shots, height: int, speed: float = 1.0, width: int | None = None):
    """`fit_frames` 의 속. `shots()` 는 장면을 처음부터 하나씩 낸다: 테두리를 잴 때와 맞출 때 두 번 부른다."""
    from PIL import Image

    sizes = []

    def seen():
        for f, _ in shots():
            sizes.append(f.size)
            yield f

    box = content_box(seen())
    if not sizes:
        return []
    w = box[2] - box[0] if box else max(s[0] for s in sizes)
    h = box[3] - box[1] if box else max(s[1] for s in sizes)
    scale = height / h
    if width:
        scale = min(scale, width / w)
    tw, th = max(1, round(w * scale)), max(1, round(h * scale))
    out = []
    for f, ms in shots():
        f = f.crop(box) if box else f   # 한 장씩 자른다: 다 잘라 쥐면 원본만큼 메모리가 더 든다
        canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        canvas.paste(f, ((w - f.width) // 2, h - f.height))
        out.append((canvas.resize((tw, th), Image.LANCZOS), max(FRAME_MIN_MS, round(ms / max(0.1, speed)))))
    return out


def load_frames(path: str, height: int, speed: float = 1.0, width: int | None = None):
    return fit_frames(read_frames(path), height, speed, width)


# ---------------------------------------------------------------- 고정 그림 움직임 (효과 굽기)
# ★ 효과는 tk 에서 돌리지 않고 PIL 로 장면을 미리 굽는다. 모든 장면이 같은 크기의 판 위에 있어서
#   `fit_frames` 가 장면 전체에 걸친 네모 하나로 잘라 맞추면 바닥이 안 흔들린다.
#   세기 1·2·3 = 폭 0.6·1·1.5 배. `bake` 는 (장면들, 되감을 자리) 를 낸다. 되감을 자리는 쓰러짐처럼
#   한 번 쓰러진 뒤 누운 채로만 도는 효과에 쓴다(처음부터 다시 쓰러지지 않게).
# ★ 판은 그림이 닿는 만큼만 쓴다(`_paint`): 넉넉한 빈 판에 구우면 장면 수십 장에 80~210MB 가 잠깐 들었다(12-28 실측).
FX_FRAMES = {  # 효과: (장면 수, 한 장면 ms). 쓰러짐·빙글은 아래 셈에서 따로 붙는다
    "통통": (12, 55), "좌우": (16, 80), "흔들": (16, 70), "떨기": (8, 40),
    "숨쉬기": (20, 90), "쭈그러짐": (12, 60), "버둥": (8, 55),
}
FALL_STEPS, FALL_MS = 7, 45      # 쓰러지는 장면
FALL_BOUNCE = (78, 90, 85, 90)   # 바닥에 닿고 한 번 들썩 (도)
FALL_TAIL, FALL_TAIL_MS = 4, 160  # 누운 채 별이 도는 장면 (여기만 되돌아 돈다)
# 꽈당(11-21): 쓰러짐 뒤에 털고 일어나는 장면을 붙인다. 누운 장면만 돌다가 바 캐릭터가 일어날 때
# 마지막 RISE 장면을 튼다(`buddy`). 붙였는지는 `rise_steps`.
SPIN_STEPS, SPIN_MS, SPIN_REST = 12, 45, 700
# 헤롱: 제자리에서 비틀비틀 기울며 머리 위로 별이 돈다(11-22 사용자: 기절해도 넘어지지 않는다).
# 한 번 도는 데 2.8초(바 캐릭터 기절 시간과 같다), 끝 장면이 처음과 이어진다(되풀이해 돈다).
DIZZY_WOBBLE, DIZZY_MS = 40, 70   # 비틀거리는 장면
DIZZY_UP, DIZZY_UP_MS = 6, 55     # 꽈당에서 일어나는 장면
STAR = (255, 213, 74, 255)
STAR_EDGE = (90, 60, 10, 255)


_RISEN: dict = {}  # 일어나는 장면을 붙여 구운 후보 key → 그 장면 수


def kapow(clip: Clip) -> bool:
    """꽈당 칸의 후보인가 (제 것이든 빌린 것이든)."""
    if clip.key.startswith("꽈당<"):
        return True
    return bool(clip.files) and os.path.basename(os.path.dirname(clip.files[0])) == "꽈당"


def rise_steps(clip: Clip) -> int:
    """이 후보를 구운 장면 끝에 일어나는 장면이 몇 장 붙었나 (`load_clip` 뒤에 묻는다). 없으면 0."""
    return _RISEN.get(clip.key, 0)


def fx_count(effect: str, power: int = 2) -> int:
    """고정 그림 한 장에 그 효과를 주면 나오는 장면 수 (시험이 쓴다)."""
    if effect in FX_FRAMES:
        return FX_FRAMES[effect][0]
    if effect == "쓰러짐":
        return FALL_STEPS + len(FALL_BOUNCE) + FALL_TAIL
    if effect == "빙글":
        return SPIN_STEPS * (2 if power >= 3 else 1) + 1
    if effect == "헤롱":
        return DIZZY_WOBBLE
    return 1


def _k(power: int) -> float:
    return {1: 0.6, 2: 1.0, 3: 1.5}.get(power, 1.0)


def _foot(w: int, h: int) -> tuple:
    """발이 놓일 점. 소수 자리가 바뀌면 가장자리 점이 달라지니 이 셈을 바꾸지 않는다."""
    return 2 * (w + h) / 2, 2 * (w + h) * 0.7


class _Pose(NamedTuple):
    """그림 한 장을 놓을 자리. 다 정한 뒤 `_paint` 가 한꺼번에 그린다."""

    img: object
    at: tuple           # 축이 놓일 점
    pivot: tuple        # 축 (그림 안 좌표)
    angle: float
    sx: float
    sy: float
    stars: tuple = ()   # (가운데, 가로 반지름, 세로 반지름, 별 크기, 개수, 돌아간 만큼)

    def box(self) -> tuple:
        """그림과 별이 닿는 네모."""
        co, si = math.cos(math.radians(self.angle)), math.sin(math.radians(self.angle))
        (cx, cy), (px, py), (w, h) = self.at, self.pivot, self.img.size
        pts = [(cx + co * self.sx * (u - px) - si * self.sy * (v - py),
                cy + si * self.sx * (u - px) + co * self.sy * (v - py)) for u in (0, w) for v in (0, h)]
        if self.stars:
            (x, y), rx, ry, r, *_ = self.stars
            pts += [(x - rx - r, y - ry - r), (x + rx + r, y + ry + r)]
        return _join([(x, y, x, y) for x, y in pts])


def _pose(img, base, angle=0.0, sx=1.0, sy=1.0, dx=0.0, dy=0.0, pivot=None) -> _Pose:
    """그림 한 장을 놓을 자리를 정한다. 쉬는 자리는 바닥 가운데가 `base`. `pivot`(그림 안 좌표)을
    축으로 돌리고(도, 시계 방향) 늘이고 옮긴다."""
    w, h = img.size
    px, py = pivot if pivot is not None else (w / 2, h)
    return _Pose(img, (base[0] - w / 2 + px + dx, base[1] - h + py + dy), (px, py), angle, sx, sy)


def _paint(poses, box=None):
    """정한 자리대로 한 장씩 그린다. 낸 그림은 모두 같은 크기이고, 전체가 닿는 네모만 하다.
    테두리가 거뭇해지지 않게 곱한 알파(RGBa)로 돌린다."""
    from PIL import Image

    box = box or _join([p.box() for p in poses])
    box = max(0, math.floor(box[0]) - 3), max(0, math.floor(box[1]) - 3), math.ceil(box[2]) + 3, math.ceil(box[3]) + 3
    for p in poses:
        (px, py), (cx, cy) = p.pivot, p.at
        a = math.radians(p.angle)
        co, si = math.cos(a), math.sin(a)
        m00, m01, m10, m11 = co / p.sx, si / p.sx, -si / p.sy, co / p.sy
        # ★ 판의 왼쪽 위는 그대로 두고 그린 뒤 자른다. 자리를 당겨 그리면 소수 끝자리가 달라져 가장자리 점이 바뀐다
        data = (m00, m01, px - m00 * cx - m01 * cy, m10, m11, py - m10 * cx - m11 * cy)
        f = p.img.convert("RGBa").transform(box[2:], Image.AFFINE, data, Image.BICUBIC)
        yield _stars(f.convert("RGBA"), *p.stars).crop(box) if p.stars else f.crop(box).convert("RGBA")


def _stars(frame, center, rx, ry, r, count, phase):
    """기절한 머리 위를 도는 별."""
    from PIL import ImageDraw

    d = ImageDraw.Draw(frame)
    for j in range(count):
        a = phase + j * math.tau / count
        x, y = center[0] + math.cos(a) * rx, center[1] + math.sin(a) * ry
        pts = []
        for t in range(10):
            rr = r if t % 2 == 0 else r * 0.45
            b = -math.pi / 2 + t * math.pi / 5
            pts.append((x + math.cos(b) * rr, y + math.sin(b) * rr))
        d.polygon(pts, fill=STAR, outline=STAR_EDGE)
    return frame


def bake(imgs, effect: str, power: int = 2, gap_ms: int = 300, rise: bool = False):
    """고정 그림(들) → ([(RGBA, ms)], 되감을 자리). 그림이 여럿이면(이어 붙이기) `gap_ms` 마다 갈아 끼우며
    효과를 같이 준다. 그림은 크기가 같아야 한다(`same_height`). `rise` 면 쓰러짐 끝에 일어나는 장면
    `DIZZY_UP` 장을 붙인다 (되감을 자리는 그대로 누운 장면 처음)."""
    imgs = list(imgs) if isinstance(imgs, (list, tuple)) else [imgs]
    n_img = len(imgs)
    w = max(im.width for im in imgs)
    h = max(im.height for im in imgs)
    if effect not in FX_FRAMES and effect not in ("쓰러짐", "빙글", "헤롱"):
        if n_img == 1:
            return [(imgs[0], 1000)], 0
        return [(im, gap_ms) for im in imgs], 0
    k = _k(power)
    base = _foot(w, h)

    def img_at(ms_from_start: float):
        return imgs[int(ms_from_start // max(1, gap_ms)) % n_img] if n_img > 1 else imgs[0]

    out = []
    if effect in FX_FRAMES:
        n, ms = FX_FRAMES[effect]
        total = n  # 그림을 갈아 끼우는 한 주기까지 다 돌도록 효과를 되풀이한다
        while n_img > 1 and total * ms < n_img * gap_ms:
            total += n
        for i in range(total):
            p = (i % n) / n
            im = img_at(i * ms)
            iw, ih = im.size
            if effect == "통통":
                s = math.sin(math.pi * p)
                squash = 0.10 * k * (1 - s) ** 3
                f = _pose(im, base, sx=1 + squash * 0.6, sy=1 - squash, dy=-0.10 * ih * k * s)
            elif effect == "좌우":
                f = _pose(im, base, dx=0.10 * iw * k * math.sin(math.tau * p),
                          angle=2.5 * k * math.sin(math.tau * p))
            elif effect == "흔들":
                f = _pose(im, base, angle=8 * k * math.sin(math.tau * p))
            elif effect == "떨기":
                jx = (1, -1, 0.5, -0.5, 1, -1, -0.5, 0.5)[i % 8]
                jy = (0, -0.5, 0.5, 0, -0.5, 0.5, 0, -0.3)[i % 8]
                f = _pose(im, base, dx=0.025 * iw * k * jx, dy=0.02 * ih * k * jy,
                          angle=1.5 * k * jx)
            elif effect == "숨쉬기":
                s = math.sin(math.tau * p)
                f = _pose(im, base, sx=1 - 0.015 * k * s, sy=1 + 0.04 * k * s)
            elif effect == "버둥":
                f = _flutter(im, base, i, k)
            else:  # 쭈그러짐
                squash = 0.22 * k * math.sin(math.pi * p)
                f = _pose(im, base, sx=1 + squash * 0.7, sy=1 - squash)
            out.append((f, ms))
        return _painted(out), 0
    if effect == "쓰러짐":
        t_ms = 0.0
        pivot = (w, h)  # 오른쪽 발끝을 축으로 옆으로 픽
        steps = [90 * ((i + 1) / FALL_STEPS) ** 2 for i in range(FALL_STEPS)] + list(FALL_BOUNCE)
        for j, ang in enumerate(steps):
            ms = FALL_MS if j < FALL_STEPS else 50
            out.append((_pose(img_at(t_ms), base, angle=ang, pivot=pivot), ms))
            t_ms += ms
        loop_from = len(out)
        bx, by = base[0] + w / 2, base[1]  # 축(발끝)이 놓인 자리
        count = 2 + power
        for j in range(FALL_TAIL):
            f = _pose(img_at(t_ms), base, angle=90, pivot=pivot)
            f = f._replace(stars=((bx + h * 0.78, by - w - h * 0.12), h * 0.18 * (0.8 + 0.2 * k),
                                  h * 0.06, max(2.0, h * 0.06), count, j * math.tau / FALL_TAIL / count))
            out.append((f, FALL_TAIL_MS))
            t_ms += FALL_TAIL_MS
        if rise:
            for j in range(DIZZY_UP):  # 털고 일어난다 (끝은 똑바로 선다)
                ang = 90 * (1 - (j + 1) / DIZZY_UP) ** 1.5
                out.append((_pose(img_at(t_ms), base, angle=ang, pivot=pivot), DIZZY_UP_MS))
                t_ms += DIZZY_UP_MS
        return _painted(out), loop_from
    if effect == "헤롱":
        return _painted(_dizzy(img_at, base, w, h, k, power)), 0
    # 빙글: 한가운데를 축으로 한 바퀴(세기 3 은 두 바퀴), 그리고 잠깐 쉰다
    steps = SPIN_STEPS * (2 if power >= 3 else 1)
    t_ms = 0.0
    for i in range(steps):
        out.append((_pose(img_at(t_ms), base, angle=360 * i / SPIN_STEPS,
                          pivot=(w / 2, h / 2)), SPIN_MS))
        t_ms += SPIN_MS
    out.append((_pose(img_at(t_ms), base), SPIN_REST))
    return _painted(out), 0


def _painted(shots) -> list:
    """[(자리, ms)] → [(RGBA, ms)]"""
    return list(zip(_paint([p for p, _ in shots]), [ms for _, ms in shots]))


def _dizzy(img_at, base, w, h, k, power):
    """헤롱헤롱 장면들: 제자리에서 비틀비틀(별이 머리 위를 돎). 쓰러지지 않는다(11-22).
    휘청임이 사인 두 바퀴라 끝 장면이 처음과 이어져 되풀이해 돌아도 튀지 않는다."""
    out = []
    t_ms = 0.0
    count = 2 + power
    head = (base[0], base[1] - h - h * 0.10)  # 서 있을 때 머리 위
    for i in range(DIZZY_WOBBLE):
        p = i / DIZZY_WOBBLE
        amp = (0.8 + 0.2 * math.sin(math.tau * p)) * k  # 크게 작게 휘청인다
        a = 13 * amp * math.sin(math.tau * 4 * p)
        dx = 0.08 * w * amp * math.sin(math.tau * 4 * p + 0.8)
        f = _pose(img_at(t_ms), base, angle=a, dx=dx, pivot=(w / 2, h))
        f = f._replace(stars=((head[0] + dx * 1.6 + h * math.sin(math.radians(a)), head[1]),
                              w * 0.42, h * 0.07, max(2.0, h * 0.055), count, i * math.tau / 16))
        out.append((f, DIZZY_MS))
        t_ms += DIZZY_MS
    return out


FLUTTER = ((-11, -0.06, 0.03), (9, 0.05, -0.02), (-6, 0.03, 0.04), (12, -0.05, -0.03),
           (-9, 0.06, 0.02), (7, -0.03, -0.04), (-12, -0.04, 0.03), (8, 0.05, -0.02))


def _flutter(im, base, i, k):
    """버둥: 몸 가운데를 축으로 빠르게 이리저리 뒤틀고 살짝 늘었다 줄었다 (팔다리 허우적대는 느낌)."""
    a, dx, sq = FLUTTER[i % len(FLUTTER)]
    iw, ih = im.size
    return _pose(im, base, angle=a * k, dx=dx * iw * k, sx=1 + sq * k, sy=1 - sq * k,
                 pivot=(iw / 2, ih / 2))


def flutter_frames(raw, power: int = 2):
    """움직이는 그림(장면 여러 장)에 버둥을 덧입힌다. 장면 길이는 그대로 두고 장면마다 뒤튼다.
    판이 모두 같은 크기라 `fit_frames` 가 장면 전체에 걸친 네모로 맞춘다."""
    if not raw:
        return raw
    k, base = _k(power), _foot(max(im.width for im, _ in raw), max(im.height for im, _ in raw))
    return _painted([(_flutter(im.convert("RGBA"), base, i, k), ms) for i, (im, ms) in enumerate(raw)])


def same_height(imgs, height: int):
    """여러 그림을 투명 테두리를 걷고 같은 높이·같은 폭 판으로 맞춘다(작은 도트 그림은 또렷하게 키운다)."""
    from PIL import Image

    out = []
    for im in imgs:
        box = im.getbbox()
        im = im.crop(box) if box else im
        scale = height / max(1, im.height)
        size = (max(1, round(im.width * scale)), height)
        out.append(im.resize(size, Image.NEAREST if scale > 1 else Image.LANCZOS))
    w = max(im.width for im in out)
    padded = []
    for im in out:
        c = Image.new("RGBA", (w, height), (0, 0, 0, 0))
        c.paste(im, ((w - im.width) // 2, 0))
        padded.append(c)
    return padded


def clip_frames(clip: Clip, work_h: int = 140):
    """후보 하나 → ([(RGBA, ms)], 되감을 자리), 크기는 아직 안 맞춘 것. 움직이는 그림(여러 장)은
    그대로 쓰고 효과는 안 준다. 고정 그림·이어 붙이기는 `work_h` 높이로 맞춘 뒤 굽는다."""
    rise = clip.effect == "쓰러짐" and kapow(clip)
    _RISEN.pop(clip.key, None)
    if len(clip.files) == 1:
        raw = read_frames(clip.files[0], 1 if clip.still else 0)
        # 움직이는 그림은 효과를 안 준다. 단 꽈당이 빌린 움직이는 그림(놀람 등)은 첫 장을 쓰러뜨리고,
        # 버둥(날아감)은 장면마다 덧입힌다
        if len(raw) > 1 and clip.effect == "버둥":
            return flutter_frames(raw, clip.power), 0
        if (len(raw) > 1 and not (rise and "<" in clip.key)) or clip.effect == "없음":
            return raw, 0
        got = bake(same_height([raw[0][0]], work_h), clip.effect, clip.power, rise=rise)
        if rise:
            _RISEN[clip.key] = DIZZY_UP
        return got
    stills = []
    for p in clip.files:
        try:
            raw = read_frames(p, 1)
        except Exception:  # 묶음 안 그림 하나가 깨졌으면 그것만 뺀다
            continue
        if raw:
            stills.append(raw[0][0])
    if not stills:
        return [], 0
    got = bake(same_height(stills, work_h), clip.effect, clip.power, int(clip.gap * 1000), rise=rise)
    if rise:
        _RISEN[clip.key] = DIZZY_UP
    return got


def _moving(clip: Clip) -> bool:
    """장면을 파일 그대로 (버둥이면 장면마다 뒤틀어) 쓰는 움직이는 그림인가. 첫 장만 쓰거나 굽는 것은 아니다."""
    from PIL import Image

    if len(clip.files) != 1 or clip.still or clip.effect == "쓰러짐" and kapow(clip):
        return False
    with Image.open(clip.files[0]) as im:
        return getattr(im, "n_frames", 1) > 1


def _moving_shots(clip: Clip):
    """움직이는 그림의 장면을 하나씩 낸다 (`clip_frames` 와 같은 그림, 다 쥐지 않는다)."""
    if clip.effect != "버둥":
        yield from _each_frame(clip.files[0])
        return
    k, box = _k(clip.power), None
    for i, (im, ms) in enumerate(_each_frame(clip.files[0])):   # 장면 크기는 한 파일 안에서 다 같다
        base = _foot(*im.size)
        box = box or _join([_flutter(im, base, j, k).box() for j in range(len(FLUTTER))])
        yield next(_paint([_flutter(im, base, i, k)], box)), ms


def load_clip(clip: Clip, height: int, width: int | None = None):
    """후보 하나를 바에 세울 크기로: ([(RGBA, ms)], 되감을 자리)."""
    if _moving(clip):
        return _fit(lambda: _moving_shots(clip), height, 1.0, width), 0
    frames, loop_from = clip_frames(clip, max(64, min(160, height * 3)))
    return fit_frames(frames, height, 1.0, width), loop_from


# ---------------------------------------------------------------- 움직임.json 에서 이름 걷기 (팩 넣기)
def _named(meta: dict) -> set:
    """움직임.json 에 적힌 그림 이름 전부."""
    return set(meta["그림"]) | {f for g in meta["이어 붙이기"] for f in g["그림"]}


def _forget(meta: dict, names: set) -> dict:
    """움직임.json 에서 지운 그림 이름을 걷어 낸다. 그림이 다 빠진 묶음은 없앤다."""
    meta["그림"] = {k: v for k, v in meta["그림"].items() if k not in names}
    groups = []
    for g in meta["이어 붙이기"]:
        g = dict(g, 그림=[f for f in g["그림"] if f not in names])
        if g["그림"]:
            groups.append(g)
    meta["이어 붙이기"] = groups
    meta["다음"] = {k: v for k, v in meta.get("다음", {}).items() if k not in names}
    return meta


# ---------------------------------------------------------------- 캐릭터팩 파일 (내보내기·넣기)
# 캐릭터 하나 = zip 하나. 이름은 `<캐릭터>.캐릭터팩.zip` (그냥 zip 이라 어디서나 열리고 이름으로 알아본다).
#     팩.json                {"형식": 1, "캐릭터": "<이름>"}
#     <이름>/설정.json        캐릭터 설정 (보는 쪽 등)
#     <이름>/<동작>/<그림>    동작 폴더마다 그림
#     <이름>/세부/움직임.json · <이름>/세부/<그림>    세부 반응 (있으면. 옛 버전은 모르는 동작으로 보고 건너뛴다)
#     <이름>/놀이/놀이.json · <이름>/놀이/{물건,장면}/<그림>            놀이 자료 (있으면)
#     <이름>/차림/<차림>/<동작>/<그림> · <이름>/차림/<차림>/장면/<그림>   차림 (있으면)
# ★ 남이 만든 파일을 받는 길이라 넣을 때 다 의심한다: 경로 탈출(`..`·절대경로·드라이브)·
#   그림 아닌 파일·한도(캐릭터 수·동작당 장수)·지나치게 큰 파일. 하나라도 걸리면 통째로 거절하고
#   팩 폴더에는 아무것도 안 남긴다(임시 폴더 `_넣는 중…` 에 풀어 다 맞으면 이름만 바꿔 옮긴다).
PACK_SUFFIX = ".캐릭터팩.zip"
PACK_FORMAT = 1
PACK_MANIFEST = "팩.json"
PACK_MAX_FILE = 60 * 1024 * 1024  # 팩 파일 자체 (놀이·차림 그림까지 든 팩)
PACK_MAX_CLIP = 8 * 1024 * 1024  # 풀었을 때 그림 한 장
PACK_MAX_TOTAL = 120 * 1024 * 1024  # 풀었을 때 전부
DETAIL = "세부"     # `cooldown_fine.FOLDER`
MODEL = "모델.json"  # `cooldown_puppet.MODEL`
PLAY = "놀이"
PLAY_JSON = "놀이.json"
SCENES, THINGS = "장면", "물건"  # 동작이 아닌 그림 폴더 (평소에는 안 나온다)
MAX_SCENES = 256   # 장면·물건 폴더 하나에 둘 그림 수
MAX_OUTFITS = 32
PACK_SKIP = {"thumbs.db", "desktop.ini", ".ds_store"}  # 탐색기가 저절로 만드는 것


class PackError(ValueError):
    """팩을 넣지 못한 까닭 (화면에 한 줄로 그대로 보여 준다)."""


def clean_name(name: str) -> str:
    return "".join(ch for ch in name.strip() if ch not in BAD_NAME and ord(ch) >= 32).strip(" .")


def free_name(name: str, root: str = PACK_DIR) -> str:
    """겹치지 않는 캐릭터 이름: `솜구름` 이 있으면 `솜구름 (2)`, `솜구름 (3)` …"""
    taken = {n.casefold() for n in os.listdir(root)} if os.path.isdir(root) else set()
    if name.casefold() not in taken:
        return name
    n = 2
    while f"{name} ({n})".casefold() in taken:
        n += 1
    return f"{name} ({n})"


def export_pack(char: str, dest: str, root: str = PACK_DIR) -> str:
    """캐릭터 하나를 팩 파일 하나로 저장한다. 저장한 경로를 돌려준다."""
    import zipfile

    if char not in all_characters(root):
        raise PackError("없는 캐릭터")
    if not any(clips(char, m, root) for m in MOTIONS):
        raise PackError("그림 없는 캐릭터")
    tmp = dest + ".쓰는중"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(PACK_MANIFEST, json.dumps({"형식": PACK_FORMAT, "캐릭터": char},
                                             ensure_ascii=False, indent=1))
        conf = char_settings(char, root)
        if conf:
            z.writestr(f"{char}/설정.json", json.dumps(conf, ensure_ascii=False, indent=1))
        layers = outfit_names(char, root)
        for layer in ("", *layers):
            home = f"{char}/{OUTFITS}/{layer}" if layer else char
            for m in MOTIONS:
                for p in clips(char, m, root, layer):
                    z.write(p, f"{home}/{m}/{os.path.basename(p)}")
                meta = motion_meta(char, m, root, layer)
                if clips(char, m, root, layer) and not meta_empty(meta):
                    z.writestr(f"{home}/{m}/{META}", json.dumps(meta, ensure_ascii=False, indent=1))
            if layer:
                for p in clips(char, SCENES, root, layer):
                    z.write(p, f"{home}/{SCENES}/{os.path.basename(p)}")
        detail = _detail(_read_json(os.path.join(root, char, DETAIL, META)))
        if detail["반응"]:
            z.writestr(f"{char}/{DETAIL}/{META}", json.dumps(detail, ensure_ascii=False))
            model = _model(_read_json(os.path.join(root, char, DETAIL, MODEL)))
            if model:
                z.writestr(f"{char}/{DETAIL}/{MODEL}", json.dumps(model, ensure_ascii=False))
            for p in clips(char, DETAIL, root):
                z.write(p, f"{char}/{DETAIL}/{os.path.basename(p)}")
        data = _read_json(os.path.join(root, char, PLAY, PLAY_JSON))
        if data:
            z.writestr(f"{char}/{PLAY}/{PLAY_JSON}", json.dumps(data, ensure_ascii=False, indent=1))
            for sub in (THINGS, SCENES):
                for p in clips(os.path.join(char, PLAY), sub, root):
                    z.write(p, f"{char}/{PLAY}/{sub}/{os.path.basename(p)}")
    os.replace(tmp, dest)
    return dest


def _detail(got) -> dict:
    """`세부/움직임.json` 을 걸러 낸 것."""
    import cooldown_fine

    return cooldown_fine.clean(got)


def _model(got) -> dict | None:
    """`세부/모델.json` 이 부품 인형의 모델이면 그대로, 아니면 None."""
    import cooldown_puppet

    try:
        cooldown_puppet.Model(got, "")
        return got
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError, AttributeError):
        return None


def outfit_names(char: str, root: str = PACK_DIR) -> list[str]:
    """그 캐릭터의 차림 폴더 이름들 (동작 그림이 하나라도 있는 것)."""
    folder = os.path.join(root, char, OUTFITS)
    if not os.path.isdir(folder):
        return []
    return [n for n in sorted(os.listdir(folder)) if not n.startswith(("_", ".")) and any_clip(char, root, n)]


PACK_MAX_META = 64 * 1024  # 움직임.json 한 개
PACK_MAX_PLAY = 1024 * 1024  # 놀이.json


def _pack_folder(parts: list[str]) -> str | None:
    """캐릭터 폴더 아래 폴더 이름들 → 넣을 자리. 이 앱이 모르는 동작이면 None, 모양이 틀리면 PackError."""
    if len(parts) == 1:
        return parts[0] if parts[0] in MOTIONS or parts[0] == DETAIL else None
    if len(parts) == 2 and parts[0] == PLAY:
        return "/".join(parts) if parts[1] in (THINGS, SCENES) else None
    if len(parts) == 3 and parts[0] == OUTFITS:
        if not parts[1] or clean_name(parts[1]) != parts[1] or parts[1].startswith("_"):
            raise PackError("차림 이름이 잘못됨")
        return "/".join(parts) if parts[2] in MOTIONS or parts[2] == SCENES else None
    raise PackError("팩 안에 모르는 파일")


def _pack_plan(z) -> tuple[str, dict, list, dict, dict]:
    """zip 을 훑어 (캐릭터 이름, 캐릭터 설정, [(zip 안 이름, 폴더, 파일 이름)], {폴더: 움직임}, 놀이 자료) 를 낸다.
    폴더는 `서기`·`차림/<이름>/서기`·`놀이/물건` 꼴. 후보 수는 움직임.json 까지 보고 센다(묶음은 하나).
    틀리면 PackError."""
    try:
        meta = json.loads(z.read(PACK_MANIFEST).decode("utf-8-sig"))
    except KeyError:
        raise PackError("캐릭터팩 파일이 아님") from None
    except ValueError:
        raise PackError("팩 정보가 깨짐") from None
    if not isinstance(meta, dict) or not isinstance(meta.get("형식"), int):
        raise PackError("팩 정보가 깨짐")
    if meta["형식"] > PACK_FORMAT:
        raise PackError("더 새 버전에서 만든 팩 · 앱 업데이트 필요")
    name = clean_name(str(meta.get("캐릭터") or ""))
    if not name or name.startswith("_"):
        raise PackError("캐릭터 이름이 잘못됨")
    conf, files, total, play, detail, model = {}, [], 0, {}, {}, None
    per_motion: dict[str, list] = {}
    metas: dict[str, dict] = {}
    for info in z.infolist():
        raw = info.filename
        parts = raw.replace("\\", "/").split("/")
        if raw.startswith(("/", "\\")) or ":" in raw or any(p in ("..", ".") for p in parts):
            raise PackError("잘못된 경로가 든 팩")
        if info.is_dir():
            continue
        if raw == PACK_MANIFEST:
            continue
        if parts[-1].casefold() in PACK_SKIP:
            continue
        if info.file_size > PACK_MAX_CLIP:
            raise PackError(f"그림 한 장이 {PACK_MAX_CLIP // 1024 // 1024}MB 넘음")
        total += info.file_size
        if total > PACK_MAX_TOTAL:
            raise PackError(f"풀면 {PACK_MAX_TOTAL // 1024 // 1024}MB 넘음")
        if len(parts) == 2 and parts[1] == "설정.json":
            try:
                got = json.loads(z.read(info).decode("utf-8-sig"))
            except ValueError:
                raise PackError("캐릭터 설정이 깨짐") from None
            conf = {k: v for k, v in got.items() if isinstance(k, str)} if isinstance(got, dict) else {}
            continue
        if len(parts) == 3 and parts[1:] == [PLAY, PLAY_JSON]:
            if info.file_size > PACK_MAX_PLAY:
                raise PackError("놀이 설정이 너무 큼")
            try:
                got = json.loads(z.read(info).decode("utf-8-sig"))
                json.dumps(got, ensure_ascii=False).encode()  # 적을 수 없는 글자가 들었으면 여기서 걸린다
            except (ValueError, RecursionError):
                raise PackError("놀이 설정이 깨짐") from None
            play = got if isinstance(got, dict) else {}
            continue
        if len(parts) == 3 and parts[1:] == [DETAIL, MODEL]:
            if info.file_size > PACK_MAX_META:
                raise PackError("인형 설정이 너무 큼")
            try:
                model = _model(json.loads(z.read(info).decode("utf-8-sig")))
            except (ValueError, RecursionError):
                model = None
            if model is None:
                raise PackError("인형 설정이 깨짐")
            continue
        if len(parts) < 3 or not parts[-1]:
            raise PackError("팩 안에 모르는 파일")
        motion, fname = _pack_folder(parts[1:-1]), parts[-1]
        if fname == META:
            if info.file_size > (PACK_MAX_PLAY if motion == DETAIL else PACK_MAX_META):
                raise PackError("움직임 설정이 너무 큼")
            try:
                got = json.loads(z.read(info).decode("utf-8-sig"))
            except ValueError:
                raise PackError("움직임 설정이 깨짐") from None
            if motion == DETAIL:
                detail = _detail(got)
            elif motion and _last(motion) in MOTIONS:
                metas[motion] = clean_meta(got)
            continue
        if not fname.lower().endswith(EXTS) or clean_name(fname) != fname:
            raise PackError("그림이 아닌 파일이 든 팩")
        if motion is None:
            continue  # 더 새 버전의 동작(이 앱은 모르는 것)은 건너뛴다
        per_motion.setdefault(motion, []).append(fname)
        most = MAX_FILES_PER_MOTION if _last(motion) in MOTIONS else MAX_SCENES
        if len(per_motion[motion]) > most:
            raise PackError(f"{motion} 그림이 {most}장 넘음")
        files.append((info, motion, fname))
    if not any(m in MOTIONS for m in per_motion):
        raise PackError("그림 없는 팩")
    if len({m.split("/")[1] for m in per_motion if m.startswith(OUTFITS + "/")}) > MAX_OUTFITS:
        raise PackError(f"차림이 {MAX_OUTFITS}벌 넘음")
    empty = clean_meta({})
    for motion, names in per_motion.items():
        last = _last(motion)
        if last in MOTIONS and len(plan_clips(sorted(names), metas.get(motion, empty), last)) > limit(last):
            raise PackError(f"{motion} 후보가 {limit(last)}개 넘음")
    # 그림이 없는 동작의 움직임.json 은 버리고, 남은 것은 그 폴더 그림 이름만 남긴다
    metas = {m: _forget(meta, (_named(meta) | set(meta["다음"])) - set(per_motion[m]))
             for m, meta in metas.items() if m in per_motion}
    if detail.get("반응") and DETAIL in per_motion:
        metas[DETAIL] = {**detail, **({MODEL: model} if model else {})}
    have = {f"{m}/{f}" for m, names in per_motion.items() for f in names}
    for m, meta in ((m, v) for m, v in metas.items() if m != DETAIL):  # 「다음」은 팩 안(차림이면 그 차림 안)에 있는 그림만 가리키게
        home = m[:-len(_last(m))]
        nxt = {k: [t for t in v if home + t in have] for k, v in meta["다음"].items()}
        meta["다음"] = {k: v for k, v in nxt.items() if v}
    return name, conf, files, metas, play


def _last(folder: str) -> str:
    return folder.rsplit("/", 1)[-1]


def import_pack(src: str, root: str = PACK_DIR) -> str:
    """팩 파일을 넣는다. 넣은 캐릭터 이름(겹치면 `이름 (2)`)을 돌려준다. 고른 캐릭터는 안 바꾼다."""
    import zipfile

    try:
        if os.path.getsize(src) > PACK_MAX_FILE:
            raise PackError(f"팩 파일이 {PACK_MAX_FILE // 1024 // 1024}MB 넘음")
        z = zipfile.ZipFile(src)
    except OSError:
        raise PackError("파일을 못 읽음") from None
    except zipfile.BadZipFile:
        raise PackError("캐릭터팩 파일이 아님") from None
    with z:
        name, conf, files, metas, play = _pack_plan(z)
        if len(all_characters(root)) >= MAX_CHARS:
            raise PackError(f"캐릭터는 {MAX_CHARS}명까지 · 하나 빼고 넣기")
        os.makedirs(root, exist_ok=True)
        tmp = os.path.join(root, f"_넣는 중 {os.getpid()} {time.time_ns()}")
        try:
            for info, motion, fname in files:
                folder = os.path.join(tmp, *motion.split("/"))
                os.makedirs(folder, exist_ok=True)
                out = os.path.join(folder, fname)
                left = PACK_MAX_CLIP
                with z.open(info) as fin, open(out, "wb") as fout:
                    # 적힌 크기를 믿지 않고 실제로 읽은 만큼 센다(크기를 속인 zip)
                    while chunk := fin.read(65536):
                        left -= len(chunk)
                        if left < 0:
                            raise PackError(f"그림 한 장이 {PACK_MAX_CLIP // 1024 // 1024}MB 넘음")
                        fout.write(chunk)
                try:
                    from PIL import Image

                    with Image.open(out) as im:
                        im.verify()
                except Exception:
                    raise PackError("열리지 않는 그림이 든 팩") from None
            if conf:
                _write_json(os.path.join(tmp, "설정.json"), conf)
            model = metas.get(DETAIL, {}).pop(MODEL, None)
            if model:
                _write_json(os.path.join(tmp, DETAIL, MODEL), model)
            for motion, meta in metas.items():
                if motion == DETAIL or not meta_empty(meta):
                    _write_json(os.path.join(tmp, *motion.split("/"), META), meta)
            if play:
                _write_json(os.path.join(tmp, PLAY, PLAY_JSON), play)
            final = free_name(name, root)
            os.rename(tmp, os.path.join(root, final))
            return final
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise


if __name__ == "__main__":
    # 팩 점검: 캐릭터마다 어느 동작을 제 그림으로 갖고 있는지
    print("팩 폴더:", PACK_DIR, "· 바 캐릭터", standing_name())
    for c in characters():
        mine = [m for m in MOTIONS if clips(c, m)]
        print(f"  {c}: " + ", ".join(f"{m} {len(clips(c, m))}" for m in mine))
    if not present():
        print("  캐릭터 없음 → 클로디")
