"""
바 캐릭터 놀이의 규칙과 자료. Tk·시계·난수 읽기 없음(전부 인자로 받는다).

    decide(상태, 한 일, 놀이 자료, 난수) -> Scene      무엇을 하면 무슨 장면이 나오나
    settle(상태, 한 일, 장면) -> State                그 장면이 바꾸는 상태 (기억까지)
    load(캐릭터) -> Play | None                       팩의 `놀이/놀이.json` 읽기. 없거나 깨졌으면 None

상호작용을 하나씩 따로 짜지 않는다. 물건의 **성질**, 캐릭터의 **상태**, **한 일**이 맞물려 장면이 나온다.
물건·차림 이름과 그림은 전부 팩이 정하고, 코드가 아는 낱말은 아래 표의 일반 낱말뿐이다.

고르는 차례: ① 팩이 따로 적은 조합(조건 많은 줄 먼저) → ② 성질 기본 규칙(`RULES`) → ③ 받침 반응.
셋째는 늘 답이 있어서 빈 장면이 없다.

엔진이 지킬 것
- 장면의 걸음(`Step`)을 차례로 튼다. `Scene.when` 번째 걸음이 **시작될 때** `Scene.things` 를 물건 창에
  옮기고 `settle` 로 상태를 바꾼다. 그 전에 접힌 장면은 아무것도 바꾸지 않는다.
- 끝까지 튼 장면에 `Scene.then` 이 있으면 그것을 다음 한 일로 다시 묻는다(가서 닿으면 줌, 비가 이어짐 등).
- `Scene.native` 면 원래 하던 반응을 그대로 한다. 걸음은 참고로만 들어 있다.
- `State.spot`·`yard`·`mood` 는 엔진이 물을 때마다 채운다. 나머지는 `settle`·`fade`·`grab` 이 돌려준 것을 쥔다.
- `놓임` 은 사용자가 바닥에 놓았거나 저절로 생겼을 때만 알린다. 장면이 물건을 돌려놓은 것은
  알리지 않는다(알리면 같은 장면이 되풀이된다).
"""

from __future__ import annotations

import json
import os
import random
from dataclasses import dataclass, field, replace
from types import SimpleNamespace

import cooldown_pack as pack

# ---------------------------------------------------------------- 숫자 (전부 여기, 초·px)
TUNE = SimpleNamespace(
    # 물건이 저절로 생기는 때
    SPAWN_FIRST=1800.0, SPAWN_EVERY=(5400.0, 9000.0), SPAWN_STAY=120.0, SPAWN_MIX=0.6, SPAWN_FADE=0.6,
    SPAWN_CLEAR=150, THINGS_MAX=2, PLAY_LEAVE=6.0,
    # 물건은 한 번 쓰면 없어진다. 쥐고 놀기 · 타기 · 앉기 · 숨기처럼 이어지는 움직임은 이만큼까지
    KEEP=15.0,
    # 옷장. 서랍은 열 때마다 다음 DRAWER_N 가지가 들어 있고, 꺼낸 것만 DRAWER_FILL 동안 안 나온다
    WARDROBE_P=0.2, WARDROBE_GAP=300.0, WARDROBE_WAIT=8.0, WARDROBE_OPEN=10.0, DRAWER_N=6, DRAWER_FILL=7200.0,
    # 그림이 바 윗변 위로 나와도 되는 높이 (버섯 갓이 나오는 만큼). 끌거나 던지는 동안과 돌아오는 길, 큰 옷장은 빼고
    OUT_UP=16.0,
    # 상태
    WET=40.0, FULL_MAX=3, FULL_STEP=180.0, MEMORY=8, FORGET=300.0, GRUDGE=120.0,
    TEASE=12.0,
    # 벗기: 꾹 누르고 있는 초 · 손대지 않은 초 (입을 때마다 이 사이에서 하나. 시험할 때는 짧게)
    STRIP_HOLD=1.2, STRIP_AFTER=(300.0, 600.0), STRIP_SOON=60.0,
)

# ---------------------------------------------------------------- 낱말
FOOD, HOLD, WEAR, RIDE, HIDE, SIT, WETS, COVER, FLOAT, GROW, THINK, HEAVY, LOVES_WET, SELF = PROPS = (
    "먹을 것", "쥐는 것", "입는 것", "탈 것", "숨을 곳", "앉을 곳", "젖게 하는 것", "가리는 것",
    "뜨는 것", "자라는 것", "생각거리", "무거운 것", "젖어도 좋음", "제 몸을 먹음")

GIVE, MOUNT, PUT, OVERHEAD, HIGH, THROWN, DROP, FLING, PRESS, SHAKE, MIX, RAIN, DRY, DUE, STRIP = KINDS = (
    "줌", "올라탐", "놓임", "머리 위에 듦", "높이 있음", "던져짐", "떨어뜨림", "날림", "누름", "흔듦",
    "물건끼리", "비 시작", "비 그침", "때 됨", "벗김")

STAY, TO, PACE, AWAY, LIFT, GLIDE, DRIFT, VANISH = PATHS = (
    "제자리", "물건 쪽", "오가기", "물건 반대", "들림", "천천히 내려옴", "떠다님", "숨김")

IN_BAR, FLOOR, AIR, ABOVE, INSIDE, RIGHT_END, LEFT_END = SPOTS = (
    "바 안", "바닥", "공중", "높은 곳", "속", "오른쪽 끝", "왼쪽 끝")
MOODS = ("여유", "보통", "허둥", "잠", "오류")
FXS = ("", "물방울", "물 튐", "그림자", "반짝")
LAYERS = ("", "앞", "뒤", "손", "숨김")  # 빈 값이면 물건 창을 그대로 둔다

# 구실에 그림이 없을 때 대신 트는 원래 동작. 여기 있는 이름은 어느 팩에서나 그림이 나온다.
ROLE_MOTION = {
    "먹음": "먹기", "거절": "짜증", "갸웃": "갸웃", "쳐다봄": "쳐다보기", "쥐고 놂": "딴짓",
    "입음": "빙글", "벗음": "깡충", "탐": "앉기", "내림": "점프", "숨음": "서기", "나옴": "점프",
    "앉음": "앉기", "생각": "갸웃", "깨달음": "놀람", "버둥": "허우적", "숨 고름": "헉헉",
    "올려다봄": "쳐다보기", "조름": "깡충", "토라짐": "화남", "허겁지겁": "허둥", "가림": "서기",
    "비 반김": "축하", "뜸": "서기", "내려앉음": "점프", "제 몸 먹음": "먹기", "파먹음": "먹기", "다음 서기": "서기",
}
BITE = "파먹음"          # 제 몸을 먹는 차림을 누를 때마다 트는 구실
EATEN = "먹음"          # 다 파먹은 차림 단계. 그 앞은 "1", "2" …
SHY = ("쳐다봄", "갸웃", "거절")  # 받침 반응 셋 (되풀이할수록 뒤로)

# 걸음 길이의 바탕값(초). 엔진은 그림 한 바퀴의 정수 배로 맞춘다.
SECS = {"먹음": 3.4, "거절": 1.6, "갸웃": 1.8, "쳐다봄": 2.0, "쥐고 놂": 6.0, "입음": 2.4, "벗음": 1.4,
        "탐": TUNE.KEEP, "내림": 1.6, "나옴": 1.4, "앉음": TUNE.KEEP, "숨음": TUNE.KEEP, "생각": 3.6, "깨달음": 1.8, "버둥": 4.0,
        "숨 고름": 2.6, "올려다봄": 3.0, "토라짐": 2.6, "허겁지겁": 4.0, "가림": 4.0, "비 반김": 4.0,
        "뜸": 5.0, "내려앉음": 1.6, "파먹음": 1.2, "걷기": 6.0, "뛰기": 6.0, "깸": 1.2}


# ---------------------------------------------------------------- 상태·한 일·장면
@dataclass(frozen=True)
class Memo:
    """기억 한 줄: 무엇을 했고 어떻게 끝났나."""
    kind: str
    item: str
    at: float
    result: str


@dataclass(frozen=True)
class State:
    outfit: str = ""        # 차림 이름. 파일에 남는다(`outfit_set`)
    stage: str = ""         # 차림 단계: 빈 값 · 1 · 2 …(파먹는 중) · 먹음(다 파먹음). 이것도 파일에 남는다
    wet: float = 0.0        # 젖음이 몇 초 남았나
    full: int = 0           # 배부름 0~3
    held: str = ""          # 쥔 물건
    spot: str = IN_BAR      # 자리 (`SPOTS`)
    mood: str = "보통"      # 기분 (`MOODS`)
    memory: tuple = ()      # 최근 `Memo` 여덟, 오래된 것부터
    yard: tuple = ()        # 마당에 나와 있는 물건 이름들
    rain: bool = False      # 비가 오는 중인가
    digest: float = 0.0     # 배부름이 1 내려가기까지 지난 초


@dataclass(frozen=True)
class Act:
    """한 일 하나. `at` 은 지금 시각(초, 뒤로 안 가는 시계)."""
    kind: str
    item: str = ""          # 물건 이름. `흔듦`·`떨어뜨림`·`날림`·`누름` 에서 비면 캐릭터
    spot: str = ""          # 물건이 있는 자리
    at: float = 0.0
    other: str = ""         # `물건끼리` 의 아래쪽 물건
    sec: float = 0.0        # `때 됨`: 차림을 입은 지 몇 초 (`due` 가 채운다)
    far: bool = False       # `줌`: 물건이 떨어져 있다(물건을 눌러서 줌). 걸어가는 걸음이 앞에 붙는다
    chain: bool = False     # 앞 장면의 `then` 으로 이어진 것


@dataclass(frozen=True)
class Step:
    role: str               # 구실(`ROLE_MOTION`·팩이 정한 이름) 또는 원래 동작 이름
    sec: float = 2.0
    path: str = STAY
    pace: float = 1.0       # 그림 넘기는 빠르기 0.5~1.6
    face: str = ""          # "물건 쪽" 이면 물건을 보고 선다. 빈 값이면 방향을 안 바꾼다(움직이는 길은 가는 쪽)
    fx: str = ""            # 덧그림 (`FXS`)
    layer: str = ""         # 물건 순서 (`LAYERS`)
    tap: bool = False       # 누르면 다음 걸음
    loop: bool = False      # 새 한 일이 오거나 (tap 이면) 누를 때까지 되풀이
    text: str = ""          # 도는 동안 오르는 글자
    last: str = ""          # 걸음 끝에 한 번 오르는 글자
    target: str = ""        # 길이 가리키는 물건
    item: str = ""          # 그림을 고를 때 쓰는 물건 (그 물건만의 그림)
    outfit: str = ""        # 이 걸음에서 입고 있는 차림
    stage: str = ""
    hide: str = ""          # 그림 안에 이미 있어서 걸음 동안 감출 마당 물건


@dataclass(frozen=True)
class ThingOp:
    """물건 바꿈. ★ 준 물건은 한 번 쓰면 없어진다. 없앰 · 쓰고 없앰(그 물건을 쓰는 걸음까지 갔으면 장면 끝에) · 돌려놓음(안 받은
    것이 제자리로) · 바꿈(`to` 로) · 쥠(창을 거두고 손에. `TUNE.KEEP` 뒤에 없어진다) · 가져옴(손 높이로 들고 있다가 장면이
    끝나면 발치에 놓임) · 옷장으로."""
    op: str
    item: str
    to: str = ""
    fx: str = ""


@dataclass(frozen=True)
class Scene:
    steps: tuple
    changes: dict = field(default_factory=dict)  # State 의 칸 이름 → 새 값
    things: tuple = ()
    when: int = 0           # 몇 번째 걸음이 시작될 때 바꾸나
    then: Act | None = None
    native: bool = False    # 원래 반응 그대로
    result: str = ""        # 기억에 남는 결과. 비면 안 남긴다


# ---------------------------------------------------------------- 놀이 자료
@dataclass(frozen=True)
class Item:
    name: str
    image: str              # 그림 파일 (절대 경로)
    height: int
    props: frozenset
    roles: dict             # 구실 → (Clip, …)
    wet_to: str = ""        # 젖으면 되는 물건
    shake_to: str = ""      # 흔들면 되는 물건
    auto: bool = True       # 저절로 생기나


@dataclass(frozen=True)
class Outfit:
    name: str
    item: str               # 옷장에 걸릴 물건
    props: frozenset        # 물건의 성질까지 합친 것
    roles: dict
    bites: tuple = ()       # 누를 때마다 파먹는 차례: ((누르면 트는 그림들, 그다음 서 있는 그림들), …)


@dataclass(frozen=True)
class Combo:
    kind: str
    items: tuple            # 비면 아무 물건
    prop: str
    cond: dict              # 상태 조건
    rest: bool              # 「그 밖」: 맞는 기본 규칙이 없을 때만
    sec: float
    every: bool
    steps: tuple
    full: int
    wet: float | None
    held: str | None
    stage: str | None
    op: str                 # 없앰·돌려놓음·그대로·바꿈
    to: str
    weight: int


class Play:
    """캐릭터 하나의 놀이 자료. `load` 가 만든다."""

    def __init__(self, char: str, root: str, items: dict, roles: dict, outfits: dict, combos: list,
                 wardrobe: dict | None, rain: dict | None = None, tryout: bool = False):
        self.char, self.root = char, root
        self._items, self.roles, self._outfits = items, roles, outfits
        self.combos = sorted(combos, key=lambda c: -c.weight)  # 같은 무게면 적힌 차례
        self.wardrobe, self.rain = wardrobe, rain
        self.tryout = tryout    # 왼쪽 끝에 놓을 때마다 물건이 차례로 나온다 (당분간 쓰는 시험)
        self._turn: dict = {}

    def items(self) -> dict:
        """이름 → Item."""
        return self._items

    def outfits(self) -> dict:
        """이름 → Outfit."""
        return self._outfits

    def props(self, name: str) -> frozenset:
        it = self._items.get(name)
        return it.props if it else frozenset()

    def worn(self, outfit: str) -> frozenset:
        o = self._outfits.get(outfit)
        return o.props if o else frozenset()

    def _own(self, role: str, outfit: str, item: str) -> tuple:
        """그 구실에 팩이 적은 그림들. 차림을 입었으면 차림 것만 본다(맨몸 그림이 새지 않게)."""
        if outfit in self._outfits:
            return self._outfits[outfit].roles.get(role, ())
        it = self._items.get(item)
        names = (role, "쥐고 놂") if role == "가림" else (role,)  # 쥔 채 비를 가리면 쥔 그림
        for r in names:
            if it and it.roles.get(r):
                return it.roles[r]
        return self.roles.get(role, ())

    def pictured(self, role: str, outfit: str = "", item: str = "") -> bool:
        """그 구실의 제 그림이 있나 (원래 동작으로 대신하지 않고)."""
        if self._own(role, outfit, item):
            return True
        return outfit in self._outfits and role in ("먹음", "제 몸 먹음") \
            and pack.own(self.char, "먹기", self.root, layer=outfit)

    def drawn(self, role: str, outfit: str, item: str) -> bool:
        """그 구실 그림에 물건까지 그려져 있나: 그 물건에 적힌 그림일 때만 (두루 쓰는 그림에는 물건이 없다)."""
        it = self._items.get(item)
        return bool(outfit not in self._outfits and it and it.roles.get(role))

    def clip(self, role: str, outfit: str = "", item: str = "", stage: str = ""):
        """구실 → 틀 그림(`pack.Clip`). 그림이 여럿이면 번갈아 준다. 늘 답이 있다."""
        got = self._own(role, outfit, item)
        if role == BITE and (rows := self.bites(outfit)):
            got = rows[min(self.eaten(outfit, stage), len(rows) - 1)][0]
        if got:
            key = (role, outfit, item, stage if role == BITE else "")
            n = self._turn.get(key, 0)
            self._turn[key] = n + 1
            return got[n % len(got)]
        return self.motion(role if role in pack.MOTIONS else ROLE_MOTION.get(role, "서기"), outfit, stage)

    def motion(self, name: str, outfit: str = "", stage: str = ""):
        """원래 동작 하나의 그림. 차림을 입었으면 차림 층에서만 찾는다."""
        layer = outfit if outfit in self._outfits else ""
        if stage == EATEN and layer and (then := self._own("다음 " + name, outfit, "")):
            return then[0]      # 다 파먹은 뒤의 제 그림
        if name == "먹기" and (stage and self._after(outfit, stage) or not pack.own(self.char, name, self.root, layer=layer)):
            rest = self.rest(outfit, stage)  # 원래 냠냠: 서기 한 장을 쭈그렸다 폈다
            return rest and pack.Clip(f"냠냠<{rest.key}", rest.files[:1], "쭈그러짐", 3, rest.gap,
                                      rest.faces, True, rest.size)
        after = self._after(outfit, stage)
        if after:       # 파먹던 모습을 지킨다: 차림의 다른 동작 그림은 파먹기 전 모습이라 안 쓴다
            return after[0] if name == "서기" else pack.borrowed(after[0], name, still=True)
        return pack.pick_clip(self.char, name, self.root, stable=name in pack.INTERACT, layer=layer)

    def bites(self, outfit: str) -> tuple:
        """제 몸을 먹는 차림을 누를 때마다 파먹는 차례. 팩이 안 적었으면 「제 몸 먹음」 한 번."""
        o = self._outfits.get(outfit)
        if o is None or SELF not in o.props:
            return ()
        return o.bites or ((o.roles["제 몸 먹음"], ()),) if o.bites or "제 몸 먹음" in o.roles else ()

    def eaten(self, outfit: str, stage: str) -> int:
        """몇 번 파먹었나. 다 파먹었으면 차례 수."""
        n = len(self.bites(outfit))
        return n if stage == EATEN else min(n - 1, int(stage)) if n and stage in map(str, range(1, n)) else 0

    def _after(self, outfit: str, stage: str) -> tuple:
        """단계가 바뀐 차림이 서 있는 그림. 그 단계 것이 없으면 앞 단계 것."""
        n, rows = self.eaten(outfit, stage), self.bites(outfit)
        own = self._own("다음 서기", outfit, "") if stage == EATEN and outfit in self._outfits else ()
        return own or next((rest for _, rest in reversed(rows[:n]) if rest), ())

    def rest(self, outfit: str = "", stage: str = ""):
        """차림(과 단계)에 맞는 서기 쉼 그림."""
        layer = outfit if outfit in self._outfits else ""
        after = self._after(outfit, stage)
        return after[0] if after else pack.rest_clip(self.char, self.root, layer=layer)

    def stand(self, state: State):
        """장면이 없을 때 바 위에 서 있는 그림: 쥔 것이 있으면 쥔 그림, 아니면 서기."""
        if state.held and self.pictured("쥐고 놂", state.outfit, state.held):
            return self.clip("쥐고 놂", state.outfit, state.held)
        if not state.outfit and self._own("서기", "", ""):
            return self.clip("서기")
        return self.rest(state.outfit, state.stage)

    def tallest(self) -> float:
        """차림 그림 가운데 가장 큰 「크기」 (떠 있는 창을 그만큼 키운다)."""
        sizes = [1.0]
        for o in self._outfits.values():
            sizes += [c.size for got in o.roles.values() for c in got]
            sizes += [c.size for one in o.bites for got in one for c in got]
            sizes += [c.size for m in pack.MOTIONS for c in pack.candidates(self.char, m, self.root, layer=o.name)]
        return max(sizes)

    def step_clip(self, step: Step):
        return self.clip(step.role, step.outfit, step.item, step.stage)

    def outfit_of(self, item: str) -> str:
        """그 물건을 주면 입는 차림 이름."""
        return next((o.name for o in self._outfits.values() if o.item == item), "")

    def favorites(self, outfit: str) -> list:
        """그 차림이 따로 받는 물건들 (저절로 생길 때 절반은 여기서 고른다)."""
        out = []
        for c in self.combos:
            if outfit and c.cond.get("차림") == outfit:
                out += [i for i in c.items if i not in out]
        return out


# ---------------------------------------------------------------- 규칙
def decide(state: State, act: Act, play: Play, rng: random.Random) -> Scene:
    """상태 + 한 일 → 장면. 같은 입력(난수 씨까지)이면 같은 답이다."""
    if state.outfit and state.outfit not in play.outfits():
        state = replace(state, outfit="", stage="")
    scene = (_combo(state, act, play, rest=False)
             or _rule(state, act, play, rng)
             or _combo(state, act, play, rest=True)
             or _shy(state, act))
    return _finish(state, act, play, scene)


def _step(role: str, sec: float | None = None, path: str = STAY, **kw) -> Step:
    return Step(role, SECS.get(role, 2.0) if sec is None else sec, path, **kw)


def _walk(item: str, role: str = "걷기", **kw) -> Step:
    return _step(role, None, TO, target=item, **kw)


def _look(item: str) -> Step:
    return _step("쳐다봄", face=TO if item else "", target=item)


def _rule(s: State, a: Act, play: Play, rng: random.Random) -> Scene | None:
    """성질 기본 규칙 (설계 3.2 의 표). 맞는 줄이 없으면 None."""
    p = play.props(a.item)
    worn, held = play.worn(s.outfit), play.props(s.held)
    k = a.kind
    if k in (GIVE, MOUNT):
        return _give(s, a, play, p)
    if k == PUT:
        if FOOD in p and s.spot != IN_BAR:  # 이미 놀고 있다: 걸어가서 먹는다
            return Scene((_walk(a.item),), then=_then(a, GIVE))
        return Scene((_look(a.item),))
    if k == OVERHEAD and FOOD in p:
        first = SECS["올려다봄"]
        return Scene((_step("올려다봄"), _step("조름", TUNE.TEASE - first), _step("토라짐")),
                     when=2, result="토라짐")
    if k == HIGH and FOOD in p:
        if FLOAT in worn:  # 날아올라 가져온다
            return Scene((_step("뜸", 3.0, TO, target=a.item, pace=0.6),
                          _step("뜸", 2.0, LIFT, target=a.item, pace=0.6),
                          _step("뜸", 3.0, GLIDE, pace=0.6, layer="손")),
                         things=(ThingOp("가져옴", a.item),), when=2, result="가져옴")
        return Scene((_walk(a.item), _step("올려다봄", loop=True, target=a.item)))
    if k == THROWN:
        if FOOD in p:
            return Scene((_walk(a.item, "뛰기", pace=1.3),), then=_then(a, GIVE))
        return Scene((_look(a.item),))
    if k in (DROP, FLING):
        if FLOAT in held:
            return Scene((_step("쥐고 놂", 4.0, GLIDE, item=s.held),), result="내려옴")
        if FLOAT in worn:
            return Scene((_step("뜸", None, DRIFT, pace=0.6), _step("내려앉음", None, GLIDE)),
                         result="떠다님")
        return Scene((_step("허우적" if k == DROP else "날아감"),), native=True)
    if k == PRESS and not a.item:
        if s.spot == INSIDE:
            return Scene((_step("나옴"),))
        n, all_ = play.eaten(s.outfit, s.stage), len(play.bites(s.outfit))
        if n < all_:                # 누를 때마다 한 입. 다 파먹으면 얼굴이 나온 채로 남는다
            bite, done = _step(BITE, stage=s.stage, text="냠"), n + 1 == all_
            return Scene((replace(bite, last="♥"), _step("다음 서기", 1.6, stage=EATEN)) if done else (bite,),
                         {"stage": EATEN if done else str(n + 1)}, result=BITE)
        return Scene((_step("놀람"),), native=True)
    if k == SHAKE:
        if not a.item:
            wet = s.wet > 0
            return Scene((_step("끌림", fx="물 튐" if wet else ""),), {"wet": 0.0} if wet else {},
                         native=not wet, result="마름" if wet else "")
        to = _rain_of(play, a.item)
        if RIDE in p and to:
            return Scene((_look(a.item),), things=(ThingOp("바꿈", a.item, to),),
                         then=Act(RAIN, to, at=a.at, chain=True), result="바뀜")
        return None
    if k == MIX:
        return _mix(s, a, play)
    if k == RAIN:
        return _rain(s, a, play, held, worn)
    if k == DRY:
        return Scene((_step("나옴") if s.spot == INSIDE else _step("쳐다봄"),), {"rain": False})
    if k == STRIP and s.outfit:
        own = s.outfit if play.pictured("벗음", s.outfit) else ""  # 그 차림만의 벗는 그림
        return Scene((_step("벗음", outfit=own),), {"outfit": "", "stage": ""},
                     (ThingOp("옷장으로", play.outfits()[s.outfit].item),), result="벗음")
    return None


def _then(a: Act, kind: str) -> Act:
    return Act(kind, a.item, FLOOR, a.at, chain=True)


def _give(s: State, a: Act, play: Play, p: frozenset) -> Scene | None:
    item = a.item
    gone = (ThingOp("없앰", item),)
    if FOOD in p and (not s.outfit or play.pictured("먹음", s.outfit, item)):
        if s.full >= TUNE.FULL_MAX:
            return _refuse(item)
        first = _manners(s, a)
        own = play.pictured("먹음", s.outfit, item)  # 제 그림에는 물건이 이미 그려져 있다
        eat = _step("먹음", item=item, text="냠", last="♥", layer="숨김" if own else "손")
        return Scene((*first, eat), {"full": s.full + 1}, gone, when=len(first), result="먹음")
    new = play.outfit_of(item) if WEAR in p else ""
    if new and new != s.outfit:
        ops = gone
        if s.outfit:
            ops += (ThingOp("옷장으로", play.outfits()[s.outfit].item),)
        return Scene((_step("입음", outfit=new),), {"outfit": new, "stage": ""}, ops, result="입음")
    if RIDE in p:
        return Scene((_step("탐", None, LIFT, tap=True, pace=0.6, item=item,
                            layer="숨김" if play.drawn("탐", s.outfit, item) else "뒤"),
                      _step("내림", item=item, layer="숨김")),  # 내려앉을 때 구름은 안 보인다
                     things=(ThingOp("없앰", item),), when=1, result="탐")
    if HIDE in p:
        walk = () if a.kind == MOUNT else (_walk(item),)
        return Scene((*walk, _hidden(item), _step("나옴", item=item)), things=(ThingOp("쓰고 없앰", item),),
                     when=len(walk), result="숨음")
    if SIT in p:
        return Scene((_step("앉음", tap=True, item=item, target=item,
                            layer="숨김" if play.drawn("앉음", s.outfit, item) else "뒤"),),
                     things=(ThingOp("쓰고 없앰", item),), result="앉음")
    if HEAVY in p:
        return Scene((_step("버둥", tap=True, item=item, layer="숨김"), _step("숨 고름", item=item, layer="숨김")),
                     things=gone, when=1, result="버둥")
    if HOLD in p and (not s.outfit or play.pictured("쥐고 놂", s.outfit, item)):
        own = play.pictured("쥐고 놂", s.outfit, item)
        role, loop = ("가림", True) if s.rain and COVER in p else ("쥐고 놂", False)
        return Scene((_step(role, item=item, layer="숨김" if own else "손", loop=loop, tap=not loop),),
                     {"held": item}, (ThingOp("쥠", item),), result="쥠")
    if THINK in p:
        return Scene((_step("생각", item=item), _step("깨달음", item=item)), things=gone, result="생각")
    if WETS in p:  # 비구름을 머리 위에 놓았다: 비를 맞는다
        return _rain(s, a, play, play.props(s.held), play.worn(s.outfit))
    return None


def _refuse(item: str) -> Scene:
    return Scene((_step("거절"),), things=(ThingOp("돌려놓음", item),), result="거절")


def _manners(s: State, a: Act) -> tuple:
    """먹기 앞에 붙는 걸음: 약 올렸으면 잠깐 토라지고, 같은 것이 세 번째면 갸웃한다."""
    if _sulking(s, a.at):
        return (_step("거절", 0.8),)
    return (_step("갸웃"),) if _same_food(s, a.item, a.at) >= 2 else ()


def _hidden(item: str, **kw) -> Step:
    return _step("숨음", None, VANISH, tap=True, target=item, layer="앞", **kw)


def _mix(s: State, a: Act, play: Play) -> Scene | None:
    for x, y in ((a.item, a.other), (a.other, a.item)):  # 어느 쪽을 어느 쪽에 놓아도 같다
        px, py = play.props(x), play.props(y)
        if WETS in px and GROW in py:
            to = play.items()[y].wet_to
            return Scene((_look(y),), things=(ThingOp("바꿈", y, to, "반짝"), ThingOp("없앰", x)), result="자람")
        if FOOD in px and HIDE in py:
            if s.full >= TUNE.FULL_MAX:
                return _refuse(x)
            nap = replace(_hidden(y, text="냠"), sec=3.4)
            return Scene((_walk(y), nap, _step("나옴", item=y, last="♥")), {"full": s.full + 1},
                         (ThingOp("없앰", x), ThingOp("쓰고 없앰", y)), when=1, result="먹음")
    return None


def _rain(s: State, a: Act, play: Play, held: frozenset, worn: frozenset) -> Scene:
    on = {"rain": True}
    if s.spot == INSIDE:  # 이미 숨어 있다
        return Scene((Step("숨음", 4.0, VANISH, tap=True, loop=True, layer="앞"), _step("나옴")), on)
    if COVER in held:
        return Scene((_step("가림", item=s.held, loop=True),), on)
    if COVER in worn:
        return Scene((_step("가림", loop=True),), on)
    if LOVES_WET in worn:
        return Scene((_step("비 반김", loop=True),), on)
    bush = next((n for n in s.yard if HIDE in play.props(n)), "")
    if bush:
        return Scene((_step("허겁지겁", None, TO, target=bush, fx="물방울"),
                      Step("숨음", 4.0, VANISH, tap=True, loop=True, layer="앞", target=bush),
                      _step("나옴", item=bush)), on, (ThingOp("쓰고 없앰", bush),))
    return Scene((_step("허겁지겁", None, PACE, fx="물방울", loop=True),), {**on, "wet": TUNE.WET})


def _rain_of(play: Play, item: str) -> str:
    """흔들면 되는 비구름. 안 적혔으면 젖게 하는 물건 가운데 첫째."""
    it = play.items().get(item)
    if it and it.shake_to:
        return it.shake_to
    return next((n for n, i in play.items().items() if WETS in i.props and n != item), "")


def _shy(s: State, a: Act) -> Scene:
    """받침 반응: 처음이면 쳐다봄, 5분 안에 또 하면 갸웃, 세 번째부터 거절."""
    n = sum(1 for m in s.memory if m.result == "받침" and (m.kind, m.item) == (a.kind, a.item)
            and a.at - m.at <= TUNE.FORGET)
    role = SHY[min(n, 2)]
    step = _look(a.item) if role == "쳐다봄" else _step(role)
    back = (ThingOp("돌려놓음", a.item),) if a.item and a.kind in (GIVE, MIX) else ()
    return Scene((step,), things=back, result="받침")


def _sulking(s: State, now: float) -> bool:
    """약 올려 토라지게 한 지 2분 안이고 그 뒤로 아직 안 줬나."""
    last = next((m for m in reversed(s.memory) if m.result in ("토라짐", "먹음")), None)
    return last is not None and last.result == "토라짐" and now - last.at <= TUNE.GRUDGE


def _same_food(s: State, item: str, now: float) -> int:
    """이 먹을 것을 잇달아 몇 번 먹었나 (다른 것을 먹으면 0 부터)."""
    n = 0
    for m in reversed(s.memory):
        if m.result != "먹음" or now - m.at > TUNE.FORGET:
            continue
        if m.item != item:
            break
        n += 1
    return n


def _combo(s: State, a: Act, play: Play, rest: bool) -> Scene | None:
    """팩이 따로 적은 조합 가운데 맞는 첫 줄. ★ 차림 조건이 없는 줄은 맨몸일 때만 쓴다
    (그 줄의 그림은 맨몸 그림이라 차림을 입은 채로는 못 튼다)."""
    for c in play.combos:
        if c.rest != rest or c.kind != a.kind:
            continue
        if c.items and a.item not in c.items or c.prop and c.prop not in play.props(a.item):
            continue
        if a.kind == DUE and c.sec != a.sec:
            continue
        if not _holds(s, c.cond):
            continue
        op = "쓰고 없앰" if c.op == "그대로" and a.kind in (GIVE, MOUNT) and not rest else c.op
        ops = (ThingOp(op, a.item, c.to),) if a.item and op != "그대로" else ()
        ops += tuple(ThingOp("쓰고 없앰", n) for n in dict.fromkeys(st.hide for st in c.steps if st.hide))
        before = ()
        if c.full > 0 and a.kind in (GIVE, MOUNT) and "배부름" not in c.cond:
            if s.full >= TUNE.FULL_MAX:
                return _refuse(a.item)
            before = _manners(s, a)
        changes: dict = {}
        if c.full:
            changes["full"] = max(0, min(TUNE.FULL_MAX, s.full + c.full))
        for key, v in (("wet", c.wet), ("held", c.held), ("stage", c.stage)):
            if v is not None:
                changes[key] = v
        steps = tuple(replace(st, item=st.item or a.item, target=st.target or a.item) for st in c.steps)
        return Scene((*before, *steps), changes, ops, when=len(before),
                     result="받침" if rest else "먹음" if c.full > 0 else "조합")
    return None


def _holds(s: State, cond: dict) -> bool:
    if not cond.get("차림") and s.outfit:
        return False
    now = {"차림": s.outfit, "단계": s.stage, "배부름": s.full, "젖음": s.wet > 0, "쥔 것": s.held,
           "자리": s.spot, "기분": s.mood, "비": s.rain}
    for key, want in cond.items():
        if key == "마당":
            if want not in s.yard:
                return False
        elif want is True and key != "젖음" and key != "비":  # 「차림: true」 = 아무 차림
            if not now[key]:
                return False
        elif now[key] != want:
            return False
    return True


def _finish(s: State, a: Act, play: Play, scene: Scene) -> Scene:
    """모든 장면에 똑같이 붙는 것: 차림·젖음 덧그림·깸·나옴·걸어가기·쥐고 놀던 것 없애기·이어지는 비."""
    changes, things, steps = dict(scene.changes), list(scene.things), list(scene.steps)
    when, then = scene.when, scene.then
    if not scene.native:
        before = []
        kind = a.kind
        if s.mood in ("잠", "오류") and not a.chain and kind in (GIVE, MOUNT):
            before.append(_step("깸"))
        away = kind in (GIVE, MOUNT, PUT, MIX) and scene.result != "받침"
        if s.spot == INSIDE and away and all(st.path != VANISH for st in steps) \
                and (kind != PUT or steps[0].path == TO):
            before.append(_step("나옴"))  # 숨어 있는데 간식이 놓이면 나와서 먹는다
        if kind == GIVE and a.far and steps[0].path not in (TO, PACE) and scene.result != "받침":
            before.append(_walk(a.item))
        steps = before + steps
        when += len(before)
        took = changes.get("held") if "held" in changes else None
        accept = kind in (GIVE, MOUNT) and (
            scene.result in ("먹음", "입음", "탐", "숨음", "앉음", "버둥", "쥠", "생각")
            or scene.result == "조합" and all(t.op != "돌려놓음" for t in things))
        if s.held and s.held != a.item and (accept or took is not None) and took != s.held:
            things.append(ThingOp("없앰", s.held))  # 다른 것을 받으면 쥐고 놀던 것은 다 쓴 것이다
            changes.setdefault("held", "")
        if s.rain and then is None and kind not in (RAIN, DRY) and changes.get("rain") is not True \
                and not steps[-1].loop:
            then = Act(RAIN, at=a.at, chain=True)  # 아직 비가 온다
    wet = s.wet > 0 and changes.get("wet") != 0.0
    out = []
    for i, st in enumerate(steps):
        outfit = st.outfit or (changes["outfit"] if "outfit" in changes and i >= when else s.outfit)
        stage = st.stage or (s.stage if outfit == s.outfit else "")
        fx = st.fx or ("물방울" if wet and st.path != VANISH and not scene.native else "")
        out.append(replace(st, outfit=outfit, stage=stage, fx=fx))
    return replace(scene, steps=tuple(out), changes=changes, things=tuple(things), when=when, then=then)


# ---------------------------------------------------------------- 상태가 바뀌는 때
def settle(state: State, act: Act, scene: Scene) -> State:
    """장면이 바꾸는 상태를 옮기고 기억에 남긴다. `Scene.when` 걸음이 시작될 때 한 번 부른다."""
    new = replace(state, **scene.changes)
    if scene.changes.get("full", 0) > state.full:
        new = replace(new, digest=0.0)
    if scene.result:
        item = act.item
        if act.kind == MIX and scene.result == "먹음":  # 숨을 곳에 넣어 준 먹을 것
            item = next((t.item for t in scene.things if t.op == "없앰"), item)
        keep = [m for m in state.memory if act.at - m.at <= TUNE.FORGET]
        new = replace(new, memory=(*keep, Memo(act.kind, item, act.at, scene.result))[-TUNE.MEMORY:])
    return new


def fade(state: State, dt: float) -> State:
    """때가 `dt` 초 지난 뒤의 상태: 마르고 배가 꺼진다."""
    if dt <= 0 or not (state.wet or state.full):
        return state
    full, digest = state.full, state.digest + dt
    while full and digest >= TUNE.FULL_STEP:
        full, digest = full - 1, digest - TUNE.FULL_STEP
    return replace(state, wet=max(0.0, state.wet - dt), full=full, digest=digest if full else 0.0)


def grab(state: State, play: Play) -> tuple[State, tuple]:
    """캐릭터를 잡아 끌기 시작했다: 쥐고 놀던 것은 없어진다. 뜨는 것은 쥔 채로 끌려 간다(놓으면 천천히 내려오게)."""
    if not state.held or FLOAT in play.props(state.held):
        return state, ()
    return replace(state, held=""), (ThingOp("없앰", state.held),)


def due(state: State, play: Play, before: float, now: float, at: float = 0.0) -> Act | None:
    """차림을 입은 지 `before` 초였다가 `now` 초가 된 사이에 때가 된 일. 없으면 None."""
    if not state.outfit:
        return None
    hits = []
    for c in play.combos:
        if c.kind == DUE and c.sec and _holds(state, c.cond):
            if (int(before // c.sec) < int(now // c.sec)) if c.every else before < c.sec <= now:
                hits.append(c.sec)
    return Act(DUE, at=at, sec=max(hits)) if hits else None


# ---------------------------------------------------------------- 물건이 저절로 생기는 때
@dataclass(frozen=True)
class Spawn:
    at: float = 0.0         # 다음에 생길 때
    last: str = ""          # 마지막에 생긴 물건
    seen: tuple = ()        # 나왔던 물건들 (오래된 것부터). 고르게 돌아가게 요즘 나온 것은 뺀다


def next_spawn(mem: Spawn | None, now: float, rng: random.Random) -> Spawn:
    """다음에 생길 때를 정한다. 켰을 때(`mem` 없음)와 물건이 없어졌을 때 부른다."""
    if mem is None:
        return Spawn(at=now + TUNE.SPAWN_FIRST)
    return replace(mem, at=now + rng.uniform(*TUNE.SPAWN_EVERY))


def may_spawn(mem: Spawn, now: float, *, state: State, fullscreen: bool = False, away: bool = False,
              busy: bool = False, dino: bool = False) -> bool:
    """지금 하나 생겨도 되나. `busy` 는 장면이나 원래 상호작용 중."""
    return now >= mem.at and not (fullscreen or away or busy or dino or state.yard
                                  or state.mood == "오류" or state.spot != IN_BAR)


def pick_spawn(play: Play, state: State, mem: Spawn, rng: random.Random) -> str:
    """생길 물건 이름. 먹을 것 6 : 그 밖 4, 같은 것은 잇달아 안 나오고 요즘 나온 것은 쉰다. 낼 것이 없으면 빈 글자."""
    fav = _rested([n for n in play.favorites(state.outfit) if n != mem.last], mem.seen)
    if fav and rng.random() < 0.5:
        return rng.choice(fav)
    pool = [i for i in play.items().values() if i.auto]
    pool = [i for i in pool if i.name != mem.last] or pool
    food = _rested([i.name for i in pool if FOOD in i.props], mem.seen)
    rest = _rested([i.name for i in pool if FOOD not in i.props], mem.seen)
    first, second = (food, rest) if rng.random() < TUNE.SPAWN_MIX else (rest, food)
    return rng.choice(first or second) if pool else ""


def _rested(names: list, seen: tuple) -> list:
    """`names` 에서 요즘 나온 절반을 뺀 것."""
    late = [n for n in dict.fromkeys(reversed(seen)) if n in names][:len(names) // 2]
    return [n for n in names if n not in late]


def in_turn(play: Play, wear: bool = True) -> list:
    """물건을 차례로 다 만나는 줄: 먹을 것과 그 밖을 번갈아. `wear` 가 거짓이면 입는 것은 뺀다."""
    names = [n for n, i in play.items().items() if wear or WEAR not in i.props]
    food = [n for n in names if FOOD in play.props(n)]
    rest = [n for n in names if n not in food]
    pairs = [x for two in zip(food, rest) for x in two]
    return pairs + food[len(rest):] + rest[len(food):]


# ---------------------------------------------------------------- 입은 차림 기억
def play_file() -> str:
    """차림을 적어 두는 파일. 팩 폴더 안에 두면 앱이 팩이 바뀐 줄 알고 본체를 다시 짓는다.
    시험(`CLAUDE_COOLDOWN_PACK`)에서는 그 폴더 옆에 둬서 사용자 것을 안 건드린다."""
    other = os.environ.get("CLAUDE_COOLDOWN_PACK")
    if other:
        return other.rstrip("/\\") + "_play.json"
    return os.path.join(os.path.expanduser("~"), ".claude_cooldown_play.json")


def outfit_get(char: str, path: str | None = None) -> str:
    """그 캐릭터가 입고 있던 차림 이름. 없으면 빈 글자."""
    return note_get(char, "차림", "", path)


def outfit_set(char: str, outfit: str, path: str | None = None, after: float = 0.0) -> None:
    """입은 차림을 적는다. 빈 글자면 벗은 것. `after` 는 손대지 않으면 벗는 때(초)."""
    note_set(char, {"차림": outfit, "단계": "", "그대로": 0, "벗는 때": round(after) if outfit else 0}, path)


def alone_get(char: str, path: str | None = None) -> float:
    """차림을 입은 채 손대지 않고 지난 초 (앱을 껐다 켜도 이어 센다)."""
    return float(_num(note_get(char, "그대로", 0, path), 0, 1e6, 0.0))


def alone_set(char: str, sec: float, path: str | None = None) -> None:
    note_set(char, {"그대로": round(sec)}, path)


def note_get(char: str, key: str, default, path: str | None = None):
    """캐릭터마다 적어 둔 것 하나: 차림 · 단계 · 그대로 · 벗는 때 · 왼쪽 차례 · 서랍 차례 · 꺼낸 때 · 나온 차례. 꼴이 다르면 `default`."""
    got = _dict(_read(path or play_file()).get(key)).get(char)
    return got if type(got) is type(default) else default


def note_set(char: str, notes: dict, path: str | None = None) -> None:
    """여러 칸을 한 번에 적는다. 못 적어도 앱은 그대로 돈다."""
    path = path or play_file()
    data = _read(path)
    for key, value in notes.items():
        _mark(data, key, char, value)
    _save(path, data)


def _mark(data: dict, key: str, char: str, value) -> None:
    """캐릭터마다 적는 칸 하나. 빈 값이면 그 캐릭터 줄을 뺀다."""
    row = {k: v for k, v in _dict(data.get(key)).items() if k != char}
    if value:
        row[char] = value
    data[key] = row


def _save(path: str, data: dict) -> None:
    try:
        tmp = path + ".tmp"
        pack._write_json(tmp, data)
        os.replace(tmp, path)
    except OSError:
        pass


# ---------------------------------------------------------------- 놀이.json 읽기
MAX_JSON = 1024 * 1024
MAX_PIC = pack.PACK_MAX_CLIP
SIZE = (8, 120)  # 물건 키 (px)


def _read(path: str) -> dict:
    """json 하나. 없거나 깨졌거나 지나치게 크면 빈 것."""
    try:
        if os.path.getsize(path) > MAX_JSON:
            return {}
        return pack._read_json(path)
    except (OSError, RecursionError):
        return {}


def _num(v, low: float, high: float, default):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:  # v != v 는 NaN
        return default
    return min(high, max(low, v))


def _dict(v) -> dict:
    return {k: x for k, x in v.items() if isinstance(k, str) and k} if isinstance(v, dict) else {}


def _words(v, known) -> frozenset:
    return frozenset(x for x in v if isinstance(x, str) and x in known) if isinstance(v, list) else frozenset()


def _picture(rel, home: str, inside: str) -> str:
    """그림 상대 경로 → 파일. `home` 아래에서 찾고 `inside` 폴더 밖이면 안 받는다. 아니면 빈 글자."""
    if not isinstance(rel, str) or len(rel) > 240 or "\x00" in rel:
        return ""
    parts = rel.split("/")
    if not rel.lower().endswith(pack.EXTS) or any(not p or pack.clean_name(p) != p for p in parts):
        return ""
    path = os.path.join(home, *parts)
    try:
        real, base = os.path.realpath(path), os.path.realpath(inside)
        if os.path.commonpath([real, base]) != base or not os.path.isfile(real) \
                or os.path.getsize(real) > MAX_PIC:
            return ""
    except (OSError, ValueError):
        return ""
    return path


class _Reader:
    """놀이.json 한 벌을 걸러 읽는다. 모르는 것·틀린 것은 그 줄만 버린다."""

    def __init__(self, char: str, root: str, raw: dict):
        self.home = os.path.join(root, char)
        self.char, self.root, self.raw = char, root, raw
        self.pics = _dict(raw.get("그림"))

    def clip(self, rel, home: str, inside: str):
        path = _picture(rel, home, inside)
        if not path:
            return None
        full = os.path.relpath(path, self.home).replace("\\", "/")
        conf = self.pics.get(full, self.pics.get(rel))  # 같은 이름이 겹치면 캐릭터 폴더부터 적은 쪽이 이긴다
        conf = conf if isinstance(conf, dict) else {}
        return pack.Clip("장면|" + path, [path], pack._fx(conf.get("효과")) or "없음",
                         pack._power(conf.get("세기")), 0.3, pack.face_word(conf.get("보는 쪽")),
                         size=pack.size_of(conf.get("크기")))

    def roles(self, raw, *homes) -> dict:
        """구실 → 그림들. `homes` 는 (찾는 폴더, 벗어나면 안 되는 폴더) 차례."""
        out = {}
        for role, pics in _dict(raw).items():
            got = []
            for rel in pics if isinstance(pics, list) else [pics]:
                if homes[0][0] == os.path.join(self.home, "놀이") and str(rel).startswith(pack.OUTFITS + "/"):
                    continue  # 맨몸 구실에 차림 그림은 안 받는다
                c = next((c for h, i in homes if (c := self.clip(rel, h, i))), None)
                if c:
                    got.append(c)
            if got:
                out[role] = tuple(got)
        return out

    def body(self):
        play = os.path.join(self.home, "놀이")
        return (play, play), (self.home, self.home)

    def items(self) -> dict:
        play = os.path.join(self.home, "놀이")
        out = {}
        for name, row in _dict(self.raw.get("물건")).items():
            if not isinstance(row, dict) or name == "그 밖":
                continue
            image = _picture(row.get("그림"), play, play)
            if not image:
                continue
            props = _words(row.get("성질"), PROPS)
            auto = row.get("저절로")
            out[name] = Item(name, image, int(_num(row.get("키"), *SIZE, 21)), props,
                             self.roles(row.get("구실"), *self.body()),
                             row.get("젖으면") if isinstance(row.get("젖으면"), str) else "",
                             row.get("흔들면") if isinstance(row.get("흔들면"), str) else "",
                             auto if isinstance(auto, bool) else WEAR not in props)
        for name, it in out.items():  # 없는 물건으로 바뀌는 줄은 안 바뀌는 물건으로
            wet = it.wet_to if it.wet_to in out and it.wet_to != name else ""
            shake = it.shake_to if it.shake_to in out and it.shake_to != name else ""
            out[name] = replace(it, wet_to=wet, shake_to=shake,
                                props=it.props if wet else it.props - {GROW})
        return out

    def outfits(self, items: dict) -> dict:
        out = {}
        for name, row in _dict(self.raw.get("차림")).items():
            if not isinstance(row, dict) or pack.clean_name(name) != name or name.startswith(("_", ".")):
                continue
            hung = items.get(row["물건"]) if isinstance(row.get("물건"), str) else None
            if hung is None or not pack.any_clip(self.char, self.root, layer=name):
                continue
            home = os.path.join(self.home, pack.OUTFITS, name)
            homes = (home, home), (self.home, home)
            rows = row.get("파먹기")
            rows = [self.roles(x, *homes) for x in (rows[:9] if isinstance(rows, list) else [])]
            out[name] = Outfit(name, hung.name, _words(row.get("성질"), PROPS) | hung.props,
                               self.roles(row.get("구실"), *homes),
                               tuple((x["누르면"], x.get("그다음", ())) for x in rows if "누르면" in x))
        return out

    COND = {"차림": str, "단계": str, "배부름": int, "젖음": bool, "쥔 것": str, "자리": str, "기분": str,
            "마당": str, "비": bool}
    TOP = {"한 일", "물건", "성질", "상태", "초", "마다", "걸음", "바꿈"}

    def combo(self, row, items: dict, outfits: dict, roles: dict) -> Combo | None:
        """조합 한 줄. ★ 모르는 조건이 하나라도 있으면 줄째 버린다: 그 칸만 빼면 엉뚱한 때에도 맞는다."""
        if not isinstance(row, dict) or set(row) - self.TOP or row.get("한 일") not in KINDS:
            return None
        kind = row["한 일"]
        named = row.get("물건", [])
        named = named if isinstance(named, list) else [named]
        rest = named == ["그 밖"]
        if not rest and any(not isinstance(n, str) or n not in items for n in named):
            return None
        prop = row.get("성질", "")
        if prop and prop not in PROPS:
            return None
        cond = row.get("상태", {})
        if not isinstance(cond, dict):
            return None
        for key, v in cond.items():
            if key not in self.COND or not (isinstance(v, self.COND[key]) and
                                            (self.COND[key] is not int or not isinstance(v, bool))
                                            or key == "차림" and v is True):
                return None
            if key == "차림" and v and v is not True and v not in outfits:
                return None
            if key in ("쥔 것", "마당") and v and v not in items:
                return None
        sec = _num(row.get("초"), 0.5, 86400, 0.0)
        if kind == DUE and not sec:
            return None
        steps = self.steps(row.get("걸음"), items, outfits, roles, cond.get("차림"), named)
        if not steps:
            return None
        change = _dict(row.get("바꿈"))
        op, to = change.get("물건", "돌려놓음" if kind == GIVE else "그대로"), ""
        if op not in ("없앰", "돌려놓음", "그대로", "쥠"):
            op, to = ("바꿈", op) if isinstance(op, str) and op in items else ("그대로", "")
        held = change.get("쥔 것")
        weight = len(cond) + (2 if named and not rest else 0) + bool(prop)
        return Combo(kind, () if rest else tuple(named), prop, dict(cond), rest, sec, row.get("마다") is True,
                     steps, int(_num(change.get("배부름"), -3, 3, 0)),
                     _num(change.get("젖음"), 0.0, 600.0, None),
                     held if isinstance(held, str) and (not held or held in items) else None,
                     change.get("단계") if change.get("단계") in ("", "먹음") else None, op, to, weight)

    def steps(self, raw, items, outfits, roles, outfit, named) -> tuple:
        """걸음들. 하나라도 못 틀 걸음(모르는 길·그림 없는 구실)이 있으면 빈 것."""
        out = []
        for st in raw if isinstance(raw, list) else []:
            if not isinstance(st, dict) or not isinstance(st.get("구실"), str):
                return ()
            role, path = st["구실"], st.get("길", STAY)
            here = {} if outfit is True else outfits[outfit].roles if outfit else roles
            known = role in here or role in ROLE_MOTION or role in pack.MOTIONS \
                or (not outfit and any(role in items[n].roles for n in named if n in items))
            if not known or not isinstance(path, str) or path not in PATHS:
                return ()

            def word(key, allowed, default=""):
                v = st.get(key, default)
                return v if isinstance(v, str) and v in allowed else default

            text = [st[k][:4] if isinstance(st.get(k), str) else "" for k in ("글자", "끝 글자")]
            out.append(Step(role, float(_num(st.get("초"), 0.2, 60, SECS.get(role, 2.0))), path,
                            float(_num(st.get("빠르기"), 0.5, 1.6, 1.0)), word("좌우", (TO,)),
                            word("덧그림", FXS), word("물건 순서", LAYERS), st.get("누르면 다음") is True,
                            st.get("되풀이") is True, text[0], text[1],
                            word("가는 곳", items), "", "", "", word("숨김", items)))
        return tuple(out)

    def rain(self) -> dict | None:
        """비 그림 {"빗줄기": 여럿, "물방울": 하나, "웅덩이": 여럿}. 빗줄기가 없으면 None (코드가 물방울을 떨어뜨린다).
        빗줄기와 물방울은 왼쪽 끝과 오른쪽 끝이 이어지는 그림이고, 바가 밝을 때와 어두울 때 것을 따로 적는다."""
        row = _dict(self.raw.get("비"))
        play = os.path.join(self.home, "놀이")

        def many(key, read, *rest):
            rows = row.get(key)
            return tuple(got for x in (rows if isinstance(rows, list) else []) if (got := read(x, *rest)))

        def tile(x, high):
            x = _dict(x)
            light, dark = (_picture(x.get(k), play, play) for k in ("밝은 바", "어두운 바"))
            return {"밝은 바": light or dark, "어두운 바": dark or light, "키": int(_num(x.get("키"), 4, 300, high))} \
                if light or dark else None

        def pool(x):
            path = _picture(_dict(x).get("그림"), play, play)
            return {"그림": path, "키": int(_num(x.get("키"), *SIZE, 16))} if path else None

        lines = many("빗줄기", tile, 154)
        return {"빗줄기": lines, "물방울": tile(row.get("물방울"), 9), "웅덩이": many("웅덩이", pool)} if lines else None

    def wardrobe(self) -> dict | None:
        row = _dict(self.raw.get("옷장"))
        play = os.path.join(self.home, "놀이")
        shut, wide = (_picture(row.get(k), play, play) for k in ("닫힘", "열림"))
        if not shut or not wide:
            return None
        # 「열림 키」 열린 장의 높이(px) · 「자리」 물건 이름 → 열린 장 그림 안의 [가운데 x, 바닥 y, 높이]. 둘 다 없어도 된다
        spots = {n: tuple(float(x) for x in v) for n, v in _dict(row.get("자리")).items()
                 if isinstance(v, list) and len(v) == 3 and all(_num(x, 0, 4000, None) == x for x in v) and v[2] > 0}
        return {"닫힘": shut, "열림": wide, "키": int(_num(row.get("키"), *SIZE, 44)),
                "열림 키": int(_num(row.get("열림 키"), 60, 300, 150)), "자리": spots,
                "서랍": self.drawer(row.get("서랍"))}

    @staticmethod
    def _box(v, n: int) -> tuple | None:
        """옷장 그림 안의 숫자 `n` 개. 끝은 크기라 0 보다 커야 한다."""
        ok = isinstance(v, list) and len(v) == n and all(_num(x, 0, 4000, None) == x for x in v) and v[-1] > 0
        return tuple(float(x) for x in v) if ok else None

    def drawer(self, row) -> dict | None:
        """옷장 아래 서랍 {"그림": 서랍이 열린 옷장, "누르는 곳": (x, y, w, h), "칸": ((가운데 x, 바닥 y, 높이), …)}.
        좌표는 열린 옷장 그림과 같은 px 이고, 두 그림은 왼쪽 위가 같은 자리다."""
        row, play = _dict(row), os.path.join(self.home, "놀이")
        path, box = _picture(row.get("그림"), play, play), self._box(row.get("누르는 곳"), 4)
        rows = row.get("칸")
        cells = tuple(c for v in (rows[:12] if isinstance(rows, list) else []) if (c := self._box(v, 3)))
        return {"그림": path, "누르는 곳": box, "칸": cells} if path and box and box[2] > 0 and cells else None


def load(char: str, root: str = pack.PACK_DIR) -> Play | None:
    """캐릭터의 놀이 자료. 없거나 깨졌거나 쓸 물건이 하나도 없으면 None (엔진은 놀이를 안 켠다)."""
    raw = _read(os.path.join(root, char, "놀이", "놀이.json"))
    if not raw or not pack.any_clip(char, root):
        return None
    r = _Reader(char, root, raw)
    items = r.items()
    if not items:
        return None
    outfits = r.outfits(items)
    roles = r.roles(raw.get("구실"), *r.body())
    rows = raw.get("조합")
    combos = [c for row in (rows if isinstance(rows, list) else []) if (c := r.combo(row, items, outfits, roles))]
    return Play(char, root, items, roles, outfits, combos, r.wardrobe(), r.rain(), raw.get("왼쪽 끝 시험") is True)


if __name__ == "__main__":
    # 팩 점검: 무엇이 읽혔고 무엇이 버려졌는지
    for name in pack.characters():
        got = load(name)
        if got is None:
            print(f"{name}: 놀이 자료 없음")
            continue
        raw = _read(os.path.join(pack.PACK_DIR, name, "놀이", "놀이.json"))
        print(f"{name}: 물건 {len(got.items())} · 차림 {len(got.outfits())} · 조합 {len(got.combos)}")
        for key, have in (("물건", got.items()), ("차림", got.outfits())):
            lost = [n for n in _dict(raw.get(key)) if n not in have]
            if lost:
                print(f"  버린 {key}: {', '.join(lost)}")
        rows = raw.get("조합")
        if isinstance(rows, list) and len(rows) > len(got.combos):
            print(f"  버린 조합: {len(rows) - len(got.combos)}줄")
