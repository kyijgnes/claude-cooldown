"""PC 와 폰이 같이 읽는 놀이 사례 (`android/app/src/test/resources/play_cases.json`).

    python pc/tests/play_cases.py                     파일을 다시 만든다. ★ `cooldown_play.py` 를 고쳤으면 꼭 돌린다
    python pc/tests/play_cases.py --줄 줌 [놀이 짝]     전수 지문을 낸 줄을 그대로 찍는다 (폰 것과 한 줄씩 대조할 때)

PC 시험(`test_play_cases.py`)은 사례를 다시 만들어 파일과 같은지, 폰 시험은 같은 파일로 제 규칙이 같은 답을 내는지 본다.
그림은 시험 팩(`test_play_data`)이고 이름은 전부 일반 낱말이다.

파일의 칸
- `낱말`: 낱말 표와 숫자(`TUNE`·`SECS`·`ROLE_MOTION`).
- `놀이`·`놀이 짝`: 시험 팩을 폰팩의 「놀이」 모양으로 적은 것. 그림은 안 굽고 이름만 있다(폭·높이·열 1, 장면 하나).
  `놀이 몸`·`놀이 짝 몸` 은 그 캐릭터의 몸 「동작」 표, `그림 이름` 은 그림마다 원래 파일과 효과. `놀이 짝` 은 성질을 둘씩 가진 물건들이다.
- `표`: 상태 + 한 일 + 주사위 → `장면` 과 `뒤`(`settle` 뒤 상태). `물건 자료` 는 전부 `놀이`.
- `이어 하기`: `일` 을 차례로 한 것. `한 일`(장면의 「이어짐」 을 다섯까지 따라간다) · `지남`(`fade` 초) · `끌기`(`grab`) ·
  `입은 초`(`due` 의 앞, 뒤, 시각. 때가 됐으면 그 일도 한다). `나온 것` 은 일마다 줄 여럿, `끝` 은 마지막 상태.
- `생김`: `다음`(`next_spawn`) · `되나`(`may_spawn`) · `고름`(`pick_spawn`) · `차례`(`in_turn`).
- `그림`: [구실, 차림, 물건, 단계, [차례로 세 번 고른 그림]] (`Play.clip`) · `선 그림`: [상태, 그림] (`Play.stand`).
- `전수`: 자료마다 `차림 → 젖음 → 배부름 → 형편 → 물건 → 다른 것` 차례로 다 돌려(뒤의 것이 먼저 돈다. 다른 것은 「물건끼리」 만)
  장면 글자 한 줄마다 줄바꿈을 붙여 이은 UTF-8 의 SHA-1, 한 일마다 하나.

글자로 적는 법 (빈 값은 빈 글자, 참 1 거짓 0, 초는 10배·빠르기는 100배 한 정수로 반올림)
- 걸음: 구실|초|길|빠르기|좌우|덧그림|물건 순서|누르면 다음|되풀이|글자|끝 글자|가리키는 물건|그림 물건|차림|단계|숨김
- 물건 바꿈: 하는 것|물건|바뀔 물건|덧그림
- 한 일: 한 일|물건|자리|시각|다른 것|초|멂|이어짐
- 장면: 때;원래 반응;결과;이어질 한 일;상태 바꿈;물건 바꿈;걸음. 여럿이면 물건 바꿈은 `+`, 걸음은 `>`, 상태 바꿈은 `,` 로 잇는다.
  상태 바꿈은 차림·단계·젖음·배부름·쥔 것·비 차례로 `이름=값`.
- 상태: 차림|단계|젖음|배부름|쥔 것|자리|기분|비|소화|마당(`,`)|기억(`,` 로 잇고 한 줄은 한 일:물건:시각:결과)
상태와 한 일을 넣는 쪽은 JSON 이고, 없는 칸은 기본값이다(자리 「바 안」, 기분 「보통」, 나머지는 빈 값).

주사위: `u` 하나로 uniform(a, b) = a + (b - a)·u, chance() = u, pick(n) = int(u·n). 몇 번을 물어도 같은 u 다.
"""
import hashlib
import itertools
import json
import os
import sys
import tempfile
from dataclasses import replace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]

import cooldown_pack as pack  # noqa: E402
import cooldown_pack_export as ex  # noqa: E402
import cooldown_play as play  # noqa: E402
import test_play_data as td  # noqa: E402
from cooldown_play import Act, Memo, State  # noqa: E402

FILE = os.path.join(os.path.dirname(os.path.dirname(HERE)), "android", "app", "src", "test", "resources",
                    "play_cases.json")
CHAR = td.CHAR
FLOOR = play.FLOOR


# ================================================================ 시험 팩
def data() -> dict:
    """`test_play_data` 의 자료에 폰이 알아야 할 꼴을 더 넣은 것: 여러 번 파먹기·서랍·비·조합의 조건들."""
    d = td.data()
    new = {"겹빵 옷": td.thing("입는 것"), "양털 구름": td.thing("탈 것", 흔들면="비구름"),
           "종": td.thing([]), "피리": td.thing("쥐는 것", 구실={"쥐고 놂": ["장면/피리 불기.png"], "탐": ["장면/피리 타기.png"]})}
    d["물건"].update({n: {"그림": f"물건/{n}.png", "키": 24, **t} for n, t in new.items()})
    d["차림"]["겹빵"] = {
        "물건": "겹빵 옷", "성질": ["제 몸을 먹음"],
        "구실": {"다음 서기": ["장면/다음 서기.png"], "다음 축하": ["장면/다음 축하.png"]},
        "파먹기": [{"누르면": ["장면/한 입.png"], "그다음": ["장면/한 입 뒤.png"]},
                {"누르면": ["장면/두 입.png"], "그다음": ["장면/두 입 뒤.png"]}, {"누르면": ["장면/세 입.png"]}]}
    d["차림"]["왕관"]["구실"]["입음"] = ["장면/입음.png"]
    d["차림"]["갓"]["구실"]["벗음"] = ["장면/벗음.png"]
    d["그림"]["차림/왕관/장면/입음.png"] = {"크기": 2.4}
    d["조합"] += [
        {"한 일": "줌", "물건": "종", "걸음": [{"구실": "하트", "초": 2.5, "글자": "딩", "빠르기": 0.7}]},
        {"한 일": "줌", "물건": "종", "상태": {"배부름": 2}, "걸음": [{"구실": "축하", "되풀이": True}]},
        {"한 일": "줌", "물건": ["종", "돌"], "상태": {"차림": True}, "걸음": [{"구실": "간지럼", "누르면 다음": True}]},
        {"한 일": "줌", "물건": "종", "상태": {"젖음": True}, "바꿈": {"젖음": 0, "물건": "꽃"},
         "걸음": [{"구실": "어질", "덧그림": "물 튐"}, {"구실": "갸웃", "좌우": "물건 쪽", "가는 곳": "꽃"}]},
        {"한 일": "줌", "물건": "종", "상태": {"쥔 것": "책", "기분": "여유"}, "바꿈": {"쥔 것": "종", "물건": "쥠"},
         "걸음": [{"구실": "딴짓", "물건 순서": "손"}]},
        {"한 일": "누름", "물건": "종", "상태": {"자리": "바닥", "비": False}, "바꿈": {"젖음": 12.5},
         "걸음": [{"구실": "깡충", "길": "오가기", "끝 글자": "♪"}]},
        {"한 일": "올라탐", "성질": "무거운 것", "바꿈": {"배부름": -1}, "걸음": [{"구실": "점프", "덧그림": "그림자"}]},
        {"한 일": "벗김", "상태": {"차림": "겹빵", "단계": "먹음"}, "바꿈": {"단계": ""}, "걸음": [{"구실": "거절"}]},
        {"한 일": "때 됨", "상태": {"차림": "갓"}, "초": 20, "걸음": [{"구실": "덜덜", "초": 4}]},
    ]
    d["옷장"].update({"열림 키": 140, "자리": {"왕관": [4, 20, 9], "우비": [8.5, 20, 9]},
                    "서랍": {"그림": "물건/장 서랍.png", "누르는 곳": [1, 18, 10, 5], "칸": [[3, 22, 4], [8, 22, 4]]}})
    tile = {k: f"비/{n} {k}.webp" for n in ("줄기",) for k in ("밝은 바", "어두운 바")}
    d["비"] = {"빗줄기": [{**tile, "키": 154}], "물방울": {"밝은 바": "비/튀는 것.webp", "키": 9},
              "웅덩이": [{"그림": "비/웅덩이.webp", "키": 14}]}
    d["왼쪽 끝 시험"] = True
    return d


def pairs() -> dict:
    """성질을 둘씩 가진 물건들. 규칙의 차례가 여기서 드러난다."""
    d = td.data()
    keep = {n: d["물건"][n] for n in ("덤불", "비구름", "꽃", "날개", "찐빵 옷")}
    for a, b in itertools.combinations_with_replacement(play.PROPS, 2):
        keep["·".join(dict.fromkeys((a, b)))] = {"그림": "물건/돌.png", "성질": [a, b], "젖으면": "꽃", "저절로": False}
    return {**d, "물건": keep, "차림": {n: d["차림"][n] for n in ("날개", "찐빵")}, "조합": [], "옷장": {}}


def make(root: str, d: dict | None = None) -> str:
    """시험 팩을 쓴다. 그림마다 색이 달라서 구운 것이 서로 안 겹친다."""
    d = data() if d is None else d
    td.make(root, d)

    def paint(rel, frames=1):
        r, g, b = hashlib.sha1(rel.encode("utf-8")).digest()[:3]
        td.png(root, rel, (r, g, b, 255), frames)

    for rel in [f"{m}/1.png" for m in td.BODY]:
        paint(rel)
    full = {**d, "옷장": {"닫힘": "물건/장 닫힘.png", "열림": "물건/장 열림.png"}}
    for rel in td.pictures(full):
        paint(rel)
    for name, o in d["차림"].items():
        for row in o.get("파먹기", []):
            for rel in (x for got in row.values() for x in got):
                paint(f"차림/{name}/{rel}")
    if "비" in d:
        paint("놀이/물건/장 서랍.png")
        paint("차림/우비/먹기/1.png")       # 제 먹기 그림이 있는 차림
        for rel in ("줄기 밝은 바", "줄기 어두운 바", "튀는 것", "웅덩이"):
            paint(f"놀이/비/{rel}.webp", 3)
    return root


class Names:
    """굽지 않는 굽기(`ex.Baker` 자리): 그림마다 파일 이름과 효과로 지은 이름만 준다."""

    def __init__(self, home: str):
        self.home, self.names = home, {}

    def _name(self, text: str) -> str:
        name = f"c0/{hashlib.sha1(text.encode('utf-8')).hexdigest()[:16]}.webp"
        self.names[name] = text
        return name

    def _rel(self, path: str) -> str:
        return os.path.relpath(path, self.home).replace("\\", "/")

    def scene(self, clip) -> dict:
        text = "|".join((*map(self._rel, clip.files), clip.effect, str(clip.power), "첫 장" if clip.still else ""))
        return {"그림": self._name(text), "폭": 1, "높이": 1, "열": 1, "ms": [100], "되감기": 0,
                "보는 쪽": clip.faces or "오른쪽", "크기": clip.size}

    def scenes(self, clips) -> list:
        return [self.scene(c) for c in clips]

    def still(self, path: str, k: float | None = None) -> dict:
        return {"그림": self._name(self._rel(path)), "폭": 1, "높이": 1}

    def reel(self, path: str) -> dict:
        return {**self.still(path), "열": 1, "ms": [100], "되감기": 0}

    @staticmethod
    def room(path: str) -> float:
        return 1.0


class Dice:
    """주사위 하나를 정해 둔 난수 (`random.Random` 자리)."""

    def __init__(self, u: float):
        self.u = u

    def uniform(self, a, b):
        return a + (b - a) * self.u

    def random(self):
        return self.u

    def choice(self, seq):
        return seq[int(self.u * len(seq))]


# ================================================================ 글자로 적기
def _n(v, times=10) -> str:
    return str(int(v * times + 0.5))


def _b(v) -> str:
    return "1" if v else "0"


def step_text(s) -> str:
    return "|".join((s.role, _n(s.sec), s.path, _n(s.pace, 100), s.face, s.fx, s.layer, _b(s.tap), _b(s.loop), s.text,
                     s.last, s.target, s.item, s.outfit, s.stage, s.hide))


def op_text(t) -> str:
    return "|".join((t.op, t.item, t.to, t.fx))


def act_text(a) -> str:
    return "|".join((a.kind, a.item, a.spot, _n(a.at), a.other, _n(a.sec), _b(a.far), _b(a.chain))) if a else ""


CHANGES = (("차림", "outfit", str), ("단계", "stage", str), ("젖음", "wet", _n), ("배부름", "full", str),
           ("쥔 것", "held", str), ("비", "rain", _b))


def scene_text(sc) -> str:
    assert set(sc.changes) <= {key for _, key, _ in CHANGES}
    changes = ",".join(f"{name}={show(sc.changes[key])}" for name, key, show in CHANGES if key in sc.changes)
    return ";".join((str(sc.when), _b(sc.native), sc.result, act_text(sc.then), changes,
                     "+".join(map(op_text, sc.things)), ">".join(map(step_text, sc.steps))))


def state_text(s) -> str:
    memory = ",".join(f"{m.kind}:{m.item}:{_n(m.at)}:{m.result}" for m in s.memory)
    return "|".join((s.outfit, s.stage, _n(s.wet), str(s.full), s.held, s.spot, s.mood, _b(s.rain), _n(s.digest),
                     ",".join(s.yard), memory))


def _filled(row: dict, plain: dict) -> dict:
    return {k: v for k, v in row.items() if v != plain[k]}


def state_json(s) -> dict:
    def row(x):
        return {"차림": x.outfit, "단계": x.stage, "젖음": x.wet, "배부름": x.full, "쥔 것": x.held, "자리": x.spot,
                "기분": x.mood, "기억": [[m.kind, m.item, m.at, m.result] for m in x.memory], "마당": list(x.yard),
                "비": x.rain, "소화": x.digest}
    return _filled(row(s), row(State()))


def act_json(a) -> dict:
    def row(x):
        return {"한 일": x.kind, "물건": x.item, "자리": x.spot, "시각": x.at, "다른 것": x.other, "초": x.sec,
                "멂": x.far, "이어짐": x.chain}
    return _filled(row(a), row(Act("")))


# ================================================================ 사례
def words() -> dict:
    return {"성질": play.PROPS, "한 일": play.KINDS, "길": play.PATHS, "자리": play.SPOTS, "기분": play.MOODS,
            "덧그림": play.FXS, "물건 순서": play.LAYERS, "받침": play.SHY, "구실 대신": play.ROLE_MOTION,
            "초": play.SECS, "숫자": vars(play.TUNE), "늘 같은 동작": pack.INTERACT}


ST = State(spot=FLOOR)
SULK = (Memo("머리 위에 듦", "사과", 90.0, "토라짐"),)
ATE = (Memo("줌", "사과", 60.0, "먹음"), Memo("줌", "사과", 80.0, "먹음"))
SHY = (Memo("줌", "돌", 50.0, "받침"), Memo("줌", "돌", 70.0, "받침"))


def singles() -> list:
    """(이름, 상태, 한 일, 주사위)."""
    from test_play_rules import STORIES, TABLE

    def give(item, **kw):
        return Act("줌", item, at=100.0, **kw)

    rows = [(f"규칙표: {r[0]}", r[1], r[2], 0.3) for r in TABLE]
    rows += [(f"조합: {r[0]}", r[1], r[2][0], 0.3) for r in STORIES]
    rows += [(f"숨는 시간 {u}", ST, Act("올라탐", "덤불"), u) for u in (0.0, 0.13, 0.5, 0.77, 0.99)]
    rows += [
        ("기억: 약 올린 뒤", replace(ST, memory=SULK), give("사과"), 0.3),
        ("기억: 약 올린 지 2분 지남", replace(ST, memory=SULK), Act("줌", "사과", at=211.0), 0.3),
        ("기억: 약 올렸지만 그 뒤 먹음", replace(ST, memory=SULK + (Memo("줌", "하드", 95.0, "먹음"),)), give("사과"), 0.3),
        ("기억: 같은 것 세 번째", replace(ST, memory=ATE), give("사과"), 0.3),
        ("기억: 다른 것을 먹음", replace(ST, memory=ATE), give("하드"), 0.3),
        ("기억: 5분 지난 것", replace(ST, memory=ATE), Act("줌", "사과", at=361.0), 0.3),
        ("기억: 받침 두 번째", replace(ST, memory=SHY[:1]), give("돌"), 0.3),
        ("기억: 받침 세 번째", replace(ST, memory=SHY), give("돌"), 0.3),
        ("기억: 받침은 한 일마다 따로", replace(ST, memory=SHY), Act("머리 위에 듦", "돌", at=100.0), 0.3),
        ("기억: 여덟 줄만", replace(ST, memory=tuple(Memo("줌", "돌", float(i), "받침") for i in range(8))), give("사과"), 0.3),
        ("자다가 받음", State(mood="잠"), give("사과"), 0.3),
        ("오류에서 받음", State(mood="오류"), Act("올라탐", "구름", at=1.0), 0.3),
        ("이어진 장면에서는 안 깸", State(mood="잠"), give("사과", chain=True), 0.3),
        ("멀리 있는 것", ST, give("사과", far=True), 0.3),
        ("멀리 있는 숨을 곳", ST, give("덤불", far=True), 0.3),
        ("멀리 있는 받침", ST, give("돌", far=True), 0.3),
        ("숨어 있는데 간식이 놓임", State(spot="속"), Act("놓임", "사과"), 0.3),
        ("숨어 있는데 책이 놓임", State(spot="속"), Act("놓임", "책"), 0.3),
        ("숨어 있는데 누름", State(spot="속"), Act("누름"), 0.3),
        ("숨어 있는데 비", State(spot="속"), Act("비 시작"), 0.3),
        ("숨어 있는데 비 그침", State(spot="속", rain=True), Act("비 그침"), 0.3),
        ("쥔 채 먹음", replace(ST, held="책"), give("사과"), 0.3),
        ("쥔 채 다른 것을 쥠", replace(ST, held="책"), give("꽃"), 0.3),
        ("쥔 채 배부름", replace(ST, held="책", full=3), give("사과"), 0.3),
        ("쥔 채 입음", replace(ST, held="우산"), give("갓"), 0.3),
        ("비 오는데 먹음", replace(ST, rain=True), give("사과"), 0.3),
        ("비 오는데 우산", replace(ST, rain=True), give("우산"), 0.3),
        ("비 오는데 입음", replace(ST, rain=True, wet=20.0), give("우비"), 0.3),
        ("비구름을 줌", ST, give("비구름"), 0.3),
        ("흔들면 되는 것이 적힌 구름", ST, Act("흔듦", "양털 구름", at=5.0), 0.3),
        ("흔듦 × 그 밖의 물건", ST, Act("흔듦", "책"), 0.3),
        ("마른 채 흔듦", ST, Act("흔듦"), 0.3),
        ("배부른데 숨을 곳에 넣음", replace(ST, full=3), Act("물건끼리", "사과", other="덤불"), 0.3),
        ("물건끼리 거꾸로", ST, Act("물건끼리", "새싹", other="비구름"), 0.3),
        ("물건끼리 아무것도 아님", ST, Act("물건끼리", "책", other="돌"), 0.3),
        ("벗김", replace(ST, outfit="곰"), Act("벗김"), 0.3),
        ("벗김, 벗는 그림이 있음", replace(ST, outfit="갓", held="책"), Act("벗김"), 0.3),
        ("벗김, 맨몸", ST, Act("벗김"), 0.3),
        ("벗김, 파먹다가", replace(ST, outfit="겹빵", stage="1"), Act("벗김"), 0.3),
        ("벗김, 따로 적은 조합", replace(ST, outfit="겹빵", stage="먹음"), Act("벗김"), 0.3),
        ("파먹기 첫 입", replace(ST, outfit="겹빵"), Act("누름"), 0.3),
        ("파먹기 두 입", replace(ST, outfit="겹빵", stage="1"), Act("누름"), 0.3),
        ("파먹기 세 입", replace(ST, outfit="겹빵", stage="2"), Act("누름"), 0.3),
        ("다 파먹은 뒤 누름", replace(ST, outfit="겹빵", stage="먹음"), Act("누름"), 0.3),
        ("모르는 단계", replace(ST, outfit="겹빵", stage="9"), Act("누름"), 0.3),
        ("때 됨 9초", replace(ST, outfit="갓"), Act("때 됨", sec=9.0), 0.3),
        ("때 됨 20초", replace(ST, outfit="갓"), Act("때 됨", sec=20.0), 0.3),
        ("때 됨, 맞는 줄 없음", replace(ST, outfit="갓"), Act("때 됨", sec=7.0), 0.3),
        ("없는 차림", replace(ST, outfit="없는 차림", stage="1"), give("사과"), 0.3),
        ("없는 물건", ST, give("없는 물건"), 0.3),
        ("모르는 한 일", ST, Act("모르는 일", "사과"), 0.3),
        ("종", ST, give("종"), 0.3),
        ("종, 배부름 2", replace(ST, full=2), give("종"), 0.3),
        ("종, 젖음", replace(ST, wet=5.0), give("종"), 0.3),
        ("종, 책을 쥐고 여유", replace(ST, held="책", mood="여유"), give("종"), 0.3),
        ("종, 책을 쥐고 보통", replace(ST, held="책"), give("종"), 0.3),
        ("종, 아무 차림", replace(ST, outfit="우비"), give("종"), 0.3),
        ("종을 누름", ST, Act("누름", "종"), 0.3),
        ("종을 누름, 비", replace(ST, rain=True), Act("누름", "종"), 0.3),
        ("무거운 것에 올라탐", replace(ST, full=2), Act("올라탐", "바구니"), 0.3),
        ("비 오는데 무거운 것에 올라탐", replace(ST, rain=True), Act("올라탐", "바구니"), 0.3),
        ("다른 물건 그림이 있는 쥐는 것", ST, give("피리"), 0.3),
    ]
    return rows


def stories() -> list:
    """(이름, 처음 상태, 주사위, [일]). 일은 Act · ("지남", 초) · ("끌기",) · ("입은 초", 앞, 뒤, 시각)."""
    def acts(*rows, gap=20.0):
        return [replace(a, at=i * gap) if isinstance(a, Act) else a for i, a in enumerate(rows)]

    apple = Act("줌", "사과")
    return [
        ("네 번 먹이고 기다렸다 또 줌", ST, 0.3, acts(apple, apple, apple, apple, ("지남", 200.0), replace(apple, item="하드"))),
        ("약 올리다 주고 또 줌", ST, 0.3, acts(Act("머리 위에 듦", "사과"), apple, Act("줌", "하드"))),
        ("받침을 네 번", ST, 0.3, acts(*[Act("줌", "돌")] * 4)),
        ("받침을 5분 뒤에", ST, 0.3, acts(*[Act("줌", "돌")] * 3, gap=301.0)),
        ("구름을 흔들어 비, 우산, 비 그침, 흔들어 말림", ST, 0.5,
         acts(Act("흔듦", "구름"), ("지남", 3.5), Act("줌", "우산"), Act("비 그침"), Act("흔듦"))),
        ("우산을 쥔 채 끌려가 떨어짐", ST, 0.3, acts(Act("줌", "우산"), ("끌기",), Act("떨어뜨림"))),
        ("책을 쥔 채 끌려감", ST, 0.3, acts(Act("줌", "책"), ("끌기",), Act("떨어뜨림"))),
        ("젖은 채 마름", ST, 0.3, acts(Act("비 시작"), Act("비 그침"), ("지남", 39.0), apple, ("지남", 2.0), apple)),
        ("갈아입고 벗음", ST, 0.3, acts(Act("줌", "곰 옷"), Act("줌", "국수"), apple, Act("줌", "왕관"), Act("줌", "센베이"),
                                Act("벗김"))),
        ("여러 번 파먹고 벗음", replace(ST, outfit="겹빵"), 0.3, acts(*[Act("누름")] * 4, Act("벗김"), Act("벗김"))),
        ("갓을 쓰고 때를 기다림", State(outfit="갓"), 0.3,
         [("입은 초", 0.0, 8.9, 9.0), ("입은 초", 8.9, 9.1, 9.0), ("입은 초", 17.0, 21.0, 21.0), ("입은 초", 21.0, 26.0, 26.0),
          ("입은 초", 26.0, 46.0, 46.0)]),
        ("맨몸은 때가 안 됨", ST, 0.3, [("입은 초", 0.0, 100.0, 100.0)]),
        ("간식을 던지고 덤불에 넣음", replace(ST, yard=("덤불",)), 0.77,
         acts(Act("던져짐", "사과"), Act("물건끼리", "사과", other="덤불"), Act("비 시작"), Act("비 그침"))),
        ("새싹에 물 주고 꽃을 쥠", ST, 0.3, acts(Act("물건끼리", "비구름", other="새싹"), Act("줌", "꽃"), Act("줌", "책"))),
        ("자다가 비 오는데 먹음", State(mood="잠", rain=True), 0.3, acts(apple, ("지남", 0.0), Act("비 그침"))),
        ("배가 꺼지는 때", State(full=3), 0.3, [("지남", 179.0), ("지남", 1.5), ("지남", 400.0), ("지남", 5.0)]),
        ("날개를 달고 높은 곳", ST, 0.3, acts(Act("줌", "날개"), Act("높이 있음", "사과"), Act("날림"), Act("줌", "사과"))),
    ]


def play_story(p, state: State, u: float, todo: list) -> tuple[list, State]:
    dice, out = Dice(u), []

    def do(a):
        nonlocal state
        lines = []
        for _ in range(5):
            sc = play.decide(state, a, p, dice)
            lines.append(scene_text(sc))
            state = play.settle(state, a, sc)
            if sc.then is None:
                break
            a = sc.then
        return lines

    for one in todo:
        if isinstance(one, Act):
            out.append(do(one))
        elif one[0] == "지남":
            state = play.fade(state, one[1])
            out.append([state_text(state)])
        elif one[0] == "끌기":
            state, ops = play.grab(state, p)
            out.append([op_text(t) for t in ops])
        else:
            a = play.due(state, p, *one[1:])
            out.append([act_text(a), *do(a)] if a else [])
    return out, state


def _todo_json(one) -> dict:
    if isinstance(one, Act):
        return {"한 일": act_json(one)}
    return {one[0]: True if len(one) == 1 else one[1] if len(one) == 2 else list(one[1:])}


def spawns(p) -> dict:
    def mem(s):
        return None if s is None else [s.at, s.bonus, s.last]

    S = play.Spawn
    nexts = []
    for was, now, u, gave in ((None, 50.0, 0.3, False), (S(600.0), 700.0, 0.0, False), (S(600.0), 700.0, 0.5, True),
                              (S(600.0, 1, "사과"), 700.0, 0.9, True), (S(600.0, 2, "사과"), 700.0, 0.9, True),
                              (S(600.0, 2, "책"), 700.0, 0.25, False)):
        nexts.append({"앞": mem(was), "지금": now, "주사위": u, "줬나": gave,
                      "뒤": mem(play.next_spawn(was, now, Dice(u), gave))})
    may = []
    for state in (State(), ST, State(yard=("책",)), State(mood="오류"), State(mood="잠", outfit="곰")):
        for now, on in ((99.0, ""), (100.0, ""), (100.0, "전체 화면"), (100.0, "자리 비움"), (100.0, "바쁨"), (100.0, "공룡")):
            key = {"전체 화면": "fullscreen", "자리 비움": "away", "바쁨": "busy", "공룡": "dino"}.get(on)
            got = play.may_spawn(S(100.0), now, state=state, **({key: True} if key else {}))
            may.append({"때": 100.0, "지금": now, "상태": state_json(state), "막는 것": on, "되나": got})
    picks = []
    for outfit in ("", "곰", "왕관", "우비"):
        for last in ("", "사과", "국수", "센베이"):
            for u in (0.0, 0.2, 0.45, 0.55, 0.62, 0.8, 0.99):
                picks.append({"차림": outfit, "마지막": last, "주사위": u,
                              "고름": play.pick_spawn(p, State(outfit), S(last=last), Dice(u))})
    return {"다음": nexts, "되나": may, "고름": picks,
            "차례": {"다": play.in_turn(p), "입는 것 빼고": play.in_turn(p, wear=False)}}


def pictures(p, names: Names) -> list:
    """구실마다 고르는 그림. 맨몸은 물건마다, 차림은 단계마다."""
    rows = []
    for item in ("", *(n for n, i in p.items().items() if i.roles)):
        roles = (*play.ROLE_MOTION, "걷기", "뛰기", "하트") if not item else (*p.items()[item].roles, "가림", "먹음")
        rows += [(r, "", item, "") for r in dict.fromkeys(roles)]
    for name, o in p.outfits().items():
        for stage in ("", *ex._stages(p, name)):
            rows += [(r, name, "", stage) for r in dict.fromkeys((*play.ROLE_MOTION, *o.roles, "걷기", "축하", "잠"))]
    p._turn.clear()
    return [[*row, [names.scene(p.clip(*row))["그림"] for _ in range(3)]] for row in rows]


def stands(p, names: Names) -> list:
    p._turn.clear()
    return [[state_json(s), names.scene(p.stand(s))["그림"]] for s in (
        State(), State(held="책"), State(held="새싹"), State("곰"), State("곰", held="책"),
        State("겹빵", "1"), State("겹빵", "2"), State("겹빵", "먹음"), State("찐빵", "먹음"))]


# ================================================================ 전수 지문
GRID = {
    "놀이": {"차림": [["", ""], ["곰", ""], ["우비", ""], ["갓", ""], ["왕관", ""], ["날개", ""], ["찐빵", ""], ["겹빵", ""],
                  ["겹빵", "1"], ["겹빵", "먹음"]],
           "배부름": [0, 2, 3], "다른 것": ["덤불", "비구름", "새싹", "사과"]},
    "놀이 짝": {"차림": [["", ""], ["날개", ""], ["찐빵", ""]], "배부름": [0, 3], "다른 것": ["덤불", "비구름"]},
}
# 형편: 자리·쥔 것·기분·마당·비·기억이 같이 바뀐다. 멂·이어짐은 한 일의 칸
SETTINGS = [
    (State(), False, False),
    (State(spot=FLOOR), True, False),
    (State(spot="속", mood="여유", yard=("덤불",), memory=ATE), False, False),
    (State(spot="공중", held="우산", mood="허둥", yard=("그루터기", "덤불"), rain=True), False, False),
    (State(spot="높은 곳", held="책", mood="오류", memory=SULK), True, True),
    (State(spot="오른쪽 끝", held="꽃", mood="잠", rain=True, memory=SHY), False, False),
]
GRID_U, GRID_AT, GRID_SEC = 0.3, 100.0, 9.0


def grid(which: str, p) -> dict:
    g = GRID[which]
    return {**g, "젖음": [0.0, 20.0], "물건": ["", *p.items()], "주사위": GRID_U, "시각": GRID_AT, "초": GRID_SEC,
            "형편": [{"상태": state_json(s), "멂": far, "이어짐": chain} for s, far, chain in SETTINGS]}


def grid_lines(which: str, p, kind: str):
    g, dice = grid(which, p), Dice(GRID_U)
    others = g["다른 것"] if kind == play.MIX else [""]
    acts = [[Act(kind, item, at=GRID_AT, other=other, sec=GRID_SEC if kind == play.DUE else 0.0, far=far, chain=chain)
             for item in g["물건"] for other in others] for _, far, chain in SETTINGS]
    for (outfit, stage), wet, full in itertools.product(g["차림"], g["젖음"], g["배부름"]):
        for (s, _, _), row in zip(SETTINGS, acts):
            s = replace(s, outfit=outfit, stage=stage, wet=wet, full=full)
            for a in row:
                yield scene_text(play.decide(s, a, p, dice))


def digests(which: str, p) -> dict:
    out = {}
    for kind in play.KINDS:
        h, n = hashlib.sha1(), 0
        for line in grid_lines(which, p, kind):
            h.update(line.encode("utf-8") + b"\n")
            n += 1
        out[kind] = {"줄": n, "지문": h.hexdigest()}
    return out


# ================================================================ 파일
def packs(home: str) -> dict:
    """임시 폴더에 시험 팩 둘을 쓰고 읽는다."""
    return {"놀이": play.load(CHAR, make(os.path.join(home, "하나"))),
            "놀이 짝": play.load(CHAR, make(os.path.join(home, "둘"), pairs()))}


def cases(home: str) -> dict:
    got = packs(home)
    p, names, out = got["놀이"], {}, {"낱말": words()}
    for key, q in got.items():
        names[key] = b = Names(os.path.join(q.root, CHAR))
        out[key + " 몸"] = {m: b.scenes(ex.play_clips(q, m)) for m in ex.motions(q)}
        out[key] = ex.play_table(q, b)
    rows = []
    for name, state, act, u in singles():
        sc = play.decide(state, act, p, Dice(u))
        rows.append({"이름": name, "상태": state_json(state), "한 일": act_json(act), "주사위": u,
                     "장면": scene_text(sc), "뒤": state_text(play.settle(state, act, sc))})
    out["표"] = rows
    out["이어 하기"] = []
    for name, state, u, todo in stories():
        lines, end = play_story(p, state, u, todo)
        out["이어 하기"].append({"이름": name, "상태": state_json(state), "주사위": u, "일": [_todo_json(x) for x in todo],
                             "나온 것": lines, "끝": state_text(end)})
    out["생김"] = spawns(p)
    out["그림"] = pictures(p, names["놀이"])
    out["선 그림"] = stands(p, names["놀이"])
    out["전수"] = {key: {"차례": grid(key, q), "한 일마다": digests(key, q)} for key, q in got.items()}
    out["그림 이름"] = {k: v for b in names.values() for k, v in b.names.items()}
    return json.loads(json.dumps(out, ensure_ascii=False))  # 파일에서 읽은 것과 같은 꼴로


def _write(node, depth: int, pad: str = "") -> str:
    """위의 두 층은 줄을 나누고 그 아래는 한 줄로 (사례 하나가 한 줄이라 바뀐 것이 눈에 띈다)."""
    if not depth or not node or not isinstance(node, (dict, list)):
        return json.dumps(node, ensure_ascii=False, separators=(",", ":"))
    inner = pad + " "
    rows = [f"{inner}{json.dumps(k, ensure_ascii=False)}: {_write(v, depth - 1, inner)}" for k, v in node.items()] \
        if isinstance(node, dict) else [inner + _write(v, depth - 1, inner) for v in node]
    return ("{\n%s\n%s}" if isinstance(node, dict) else "[\n%s\n%s]") % (",\n".join(rows), pad)


def text(got: dict) -> str:
    return _write(got, 2) + "\n"


def main(args: list) -> None:
    with tempfile.TemporaryDirectory() as home:
        if args[:1] == ["--줄"]:
            which = args[2] if len(args) > 2 else "놀이"
            for line in grid_lines(which, packs(home)[which], args[1]):
                print(line)
            return
        got = text(cases(home))
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write(got)
    print(f"{FILE} · {len(got.encode('utf-8')) / 1024:.0f}KB")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
