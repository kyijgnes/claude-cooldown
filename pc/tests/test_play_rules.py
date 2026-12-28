"""놀이 규칙(`cooldown_play.decide`): 상태 + 한 일 → 장면. 가짜 시계·정해 둔 난수, 화면 없음.
① 규칙 표 한 줄에 시험 한 줄 ② 모든 조합을 돌려 빈 장면 0·맨몸 그림 0 ③ 조합 목록."""
import itertools
import os
import random
import sys
from dataclasses import replace

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import cooldown_pack as pack  # noqa: E402
import cooldown_play as play  # noqa: E402
from cooldown_play import Act, Memo, State  # noqa: E402
from test_play_data import CHAR, OUTFITS, THINGS, make, rel  # noqa: E402

FLOOR = "바닥"


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return make(str(tmp_path_factory.mktemp("규칙") / "팩"))


@pytest.fixture(scope="module")
def p(root):
    return play.load(CHAR, root)


def ask(p, state=None, kind="줌", item="", **kw):
    return play.decide(state or State(spot=FLOOR), Act(kind, item, **kw), p, random.Random(1))


def roles(scene):
    return [s.role for s in scene.steps]


def ops(scene):
    return [(t.op, t.item) for t in scene.things]


def run(p, state, *acts, gap=20.0):
    """한 일들을 차례로 하고 이어지는 장면까지 따라간다 → (장면들, 끝 상태). `gap` 초마다 하나씩."""
    out, now, rng = [], 0.0, random.Random(1)
    for a in acts:
        a = replace(a, at=now)
        for _ in range(5):
            sc = play.decide(state, a, p, rng)
            out.append(sc)
            state = play.settle(state, a, sc)
            if sc.then is None:
                break
            a = sc.then
        now += gap
    return out, state


# ------------------------------------------------ ① 표 한 줄에 시험 한 줄
# (설명, 상태, 한 일, 걸음 구실들, 걸음 길들, 물건 바꿈, 상태 바꿈)
ST = State(spot=FLOOR)
TABLE = [
    ("줌 × 먹을 것", ST, Act("줌", "사과"), ["먹음"], ["제자리"], [("없앰", "사과")], {"full": 1}),
    ("줌 × 먹을 것, 배부름 3", replace(ST, full=3), Act("줌", "사과"), ["거절"], ["제자리"],
     [("돌려놓음", "사과")], {}),
    ("줌 × 쥐는 것", ST, Act("줌", "책"), ["쥐고 놂"], ["제자리"], [("쥠", "책")], {"held": "책"}),
    ("줌 × 입는 것", ST, Act("줌", "왕관"), ["입음"], ["제자리"], [("없앰", "왕관")],
     {"outfit": "왕관", "stage": ""}),
    ("줌 × 입는 것, 입은 채", replace(ST, outfit="곰"), Act("줌", "왕관"), ["입음"], ["제자리"],
     [("없앰", "왕관"), ("옷장으로", "곰 옷")], {"outfit": "왕관", "stage": ""}),
    ("줌 × 탈 것", ST, Act("줌", "구름"), ["탐", "내림"], ["들림", "제자리"], [("없앰", "구름")], {}),
    ("올라탐 × 탈 것", ST, Act("올라탐", "구름"), ["탐", "내림"], ["들림", "제자리"], [("없앰", "구름")], {}),
    ("줌 × 숨을 곳", ST, Act("줌", "덤불"), ["걷기", "숨음", "나옴"], ["물건 쪽", "숨김", "제자리"],
     [("쓰고 없앰", "덤불")], {}),
    ("올라탐 × 숨을 곳", ST, Act("올라탐", "덤불"), ["숨음", "나옴"], ["숨김", "제자리"], [("쓰고 없앰", "덤불")], {}),
    ("줌 × 앉을 곳", ST, Act("줌", "그루터기"), ["앉음"], ["제자리"], [("쓰고 없앰", "그루터기")], {}),
    ("올라탐 × 앉을 곳", ST, Act("올라탐", "그루터기"), ["앉음"], ["제자리"], [("쓰고 없앰", "그루터기")], {}),
    ("줌 × 생각거리", ST, Act("줌", "물음표"), ["생각", "깨달음"], ["제자리"] * 2, [("없앰", "물음표")], {}),
    ("줌 × 무거운 것", ST, Act("줌", "바구니"), ["버둥", "숨 고름"], ["제자리"] * 2,
     [("없앰", "바구니")], {}),
    ("놓임 × 아무것", State(), Act("놓임", "책"), ["쳐다봄"], ["제자리"], [], {}),
    ("놓임 × 먹을 것, 바 안", State(), Act("놓임", "사과"), ["쳐다봄"], ["제자리"], [], {}),
    ("놓임 × 먹을 것, 놀고 있음", ST, Act("놓임", "사과"), ["걷기"], ["물건 쪽"], [], {}),
    ("머리 위에 듦 × 먹을 것", ST, Act("머리 위에 듦", "사과"), ["올려다봄", "조름", "토라짐"],
     ["제자리"] * 3, [], {}),
    ("높이 있음 × 먹을 것", ST, Act("높이 있음", "사과"), ["걷기", "올려다봄"], ["물건 쪽", "제자리"], [], {}),
    ("던져짐 × 먹을 것", ST, Act("던져짐", "사과"), ["뛰기"], ["물건 쪽"], [], {}),
    ("던져짐 × 그 밖", ST, Act("던져짐", "책"), ["쳐다봄"], ["제자리"], [], {}),
    ("떨어뜨림 × 쥔 것이 뜸", replace(ST, held="우산"), Act("떨어뜨림"), ["쥐고 놂"], ["천천히 내려옴"], [], {}),
    ("날림 × 쥔 것이 뜸", replace(ST, held="우산"), Act("날림"), ["쥐고 놂"], ["천천히 내려옴"], [], {}),
    ("떨어뜨림 × 차림이 뜸", replace(ST, outfit="날개"), Act("떨어뜨림"), ["뜸", "내려앉음"],
     ["떠다님", "천천히 내려옴"], [], {}),
    ("날림 × 차림이 뜸", replace(ST, outfit="날개"), Act("날림"), ["뜸", "내려앉음"],
     ["떠다님", "천천히 내려옴"], [], {}),
    ("비 × 가리는 것을 쥠", replace(ST, held="우산"), Act("비 시작"), ["가림"], ["제자리"], [], {"rain": True}),
    ("비 × 가리는 차림", replace(ST, outfit="갓"), Act("비 시작"), ["가림"], ["제자리"], [], {"rain": True}),
    ("비 × 젖어도 좋음", replace(ST, outfit="우비"), Act("비 시작"), ["비 반김"], ["제자리"], [],
     {"rain": True}),
    ("비 × 숨을 곳이 있음", replace(ST, yard=("책", "덤불")), Act("비 시작"), ["허겁지겁", "숨음", "나옴"],
     ["물건 쪽", "숨김", "제자리"], [("쓰고 없앰", "덤불")], {"rain": True}),
    ("비 × 그 밖", ST, Act("비 시작"), ["허겁지겁"], ["오가기"], [], {"rain": True, "wet": 40.0}),
    ("흔듦(캐릭터), 젖음", replace(ST, wet=9.0), Act("흔듦"), ["끌림"], ["제자리"], [], {"wet": 0.0}),
    ("흔듦 × 탈 것", ST, Act("흔듦", "구름"), ["쳐다봄"], ["제자리"], [("바꿈", "구름")], {}),
    ("물건끼리: 젖게 × 자라는", ST, Act("물건끼리", "비구름", other="새싹"), ["쳐다봄"], ["제자리"],
     [("바꿈", "새싹"), ("없앰", "비구름")], {}),
    ("물건끼리: 먹을 것 × 숨을 곳", ST, Act("물건끼리", "사과", other="덤불"), ["걷기", "숨음", "나옴"],
     ["물건 쪽", "숨김", "제자리"], [("없앰", "사과"), ("쓰고 없앰", "덤불")], {"full": 1}),
    ("누름 × 제 몸을 먹음", replace(ST, outfit="찐빵"), Act("누름"), ["파먹음", "다음 서기"],
     ["제자리"] * 2, [], {"stage": "먹음"}),
    ("그 밖 전부", ST, Act("줌", "돌"), ["쳐다봄"], ["제자리"], [("돌려놓음", "돌")], {}),
]


@pytest.mark.parametrize("state,act,want,paths,things,changes", [r[1:] for r in TABLE], ids=[r[0] for r in TABLE])
def test_table(p, state, act, want, paths, things, changes):
    sc = play.decide(state, act, p, random.Random(1))
    assert roles(sc) == want
    assert [s.path for s in sc.steps] == paths
    assert ops(sc) == things
    assert sc.changes == changes
    assert not sc.native


def test_table_details(p):
    assert ask(p, item="사과").steps[0].last == "♥"
    assert ask(p, kind="놓임", item="사과").then.kind == "줌"
    chase = ask(p, kind="던져짐", item="사과")
    assert chase.steps[0].pace == 1.3 and chase.then == Act("줌", "사과", FLOOR, chain=True)
    assert ask(p, kind="던져짐", item="책").steps[0].face == "물건 쪽"
    tease = ask(p, kind="머리 위에 듦", item="사과")
    assert sum(s.sec for s in tease.steps[:2]) == 12 and tease.when == 2
    for item in ("구름", "그루터기", "바구니"):
        assert ask(p, item=item).steps[0].tap
    assert ask(p, kind="올라탐", item="덤불").steps[0].tap  # 누르면 나옴
    wet = ask(p, kind="비 시작")
    assert wet.steps[0].fx == "물방울" and wet.steps[0].loop
    assert ask(p, replace(ST, wet=5.0), "흔듦").steps[0].fx == "물 튐"
    cloud = ask(p, kind="흔듦", item="구름")
    assert cloud.things[0].to == "비구름" and cloud.then.kind == "비 시작"
    grown = ask(p, kind="물건끼리", item="새싹", other="비구름")  # 어느 쪽을 놓아도 같다
    assert (grown.things[0].item, grown.things[0].to, grown.things[0].fx) == ("새싹", "꽃", "반짝")
    bush = ask(p, kind="물건끼리", item="사과", other="덤불")
    assert bush.steps[1].text == "냠" and bush.when == 1
    assert ask(p, replace(ST, full=3), "물건끼리", "사과", other="덤불").things[0].op == "돌려놓음"


def test_given_thing_is_used_once(p):
    """받은 물건은 어느 것이나 쓰고 없어진다: 남는 것은 안 받은 것(거절 · 쳐다봄)뿐이다."""
    for item, i in p.items().items():
        if play.WETS in i.props:            # 비를 다 뿌리면 없어진다 (`Stage._rain`)
            continue
        for kind in ("줌", "올라탐"):
            for s in (ST, State(), replace(ST, outfit="곰"), replace(ST, held="책"), replace(ST, rain=True)):
                sc = ask(p, s, kind, item)
                mine = [t.op for t in sc.things if t.item == item]
                if sc.result == "받침" and not mine:        # 그 차림으로는 못 받는 것
                    continue
                assert mine and mine[0] in ("없앰", "쓰고 없앰", "쥠", "돌려놓음"), (item, kind, s, mine)
                if mine[0] == "돌려놓음":
                    assert not {"먹음", "탐", "숨음", "앉음", "버둥", "쥐고 놂", "생각"} & set(roles(sc)), (item, roles(sc))
    long = [play.SECS[k] for k in ("탐", "앉음", "숨음")]
    assert long == [play.TUNE.KEEP] * 3


def test_original_reactions_stay_original(p):
    for kind in ("떨어뜨림", "날림", "누름", "흔듦"):
        for s in (ST, replace(ST, outfit="곰"), replace(ST, held="책"), replace(ST, mood="잠")):
            sc = ask(p, s, kind)
            assert sc.native and sc.steps and sc.then is None and not sc.changes and not sc.things


def test_shy_reaction_climbs(p):
    acts = [Act("줌", "돌")] * 4
    got, s = run(p, ST, *acts)
    assert [roles(g) for g in got] == [["쳐다봄"], ["갸웃"], ["거절"], ["거절"]]
    assert roles(ask(p, s, item="돌", at=1000)) == ["쳐다봄"]           # 5분 지나면 잊는다
    assert roles(ask(p, s, "머리 위에 듦", "돌", at=70)) == ["쳐다봄"]  # 다른 일은 따로 센다


def test_grudge(p):
    s = play.settle(ST, Act("머리 위에 듦", "사과", at=10), ask(p, kind="머리 위에 듦", item="사과", at=10))
    soon = ask(p, s, item="사과", at=100)
    assert roles(soon) == ["거절", "먹음"] and soon.steps[0].sec == 0.8 and soon.when == 1
    assert roles(ask(p, s, item="사과", at=140)) == ["먹음"]            # 2분 지나면 풀린다
    s = play.settle(s, Act("줌", "사과", at=100), soon)
    assert roles(ask(p, s, item="하드", at=105)) == ["먹음"]            # 한 번 먹으면 풀린다


def test_same_food_third_time(p):
    got, _ = run(p, ST, *[Act("줌", "사과")] * 4)
    assert [roles(g) for g in got] == [["먹음"], ["먹음"], ["갸웃", "먹음"], ["거절"]]
    got, _ = run(p, ST, Act("줌", "사과"), Act("줌", "사과"), Act("줌", "하드"))
    assert roles(got[-1]) == ["먹음"]


# ------------------------------------------------ 모든 장면에 붙는 것
def test_wakes_up_first(p):
    for mood in ("잠", "오류"):
        sc = ask(p, State(mood=mood), item="사과")
        assert roles(sc) == ["깸", "먹음"] and sc.when == 1
    assert roles(ask(p, State(mood="잠"), item="사과", chain=True)) == ["먹음"]  # 이어진 장면에서 또 안 깬다
    assert roles(ask(p, State(mood="허둥"), item="사과")) == ["먹음"]


def test_far_thing_is_walked_to(p):
    sc = ask(p, item="사과", far=True)
    assert roles(sc) == ["걷기", "먹음"] and sc.steps[0].target == "사과" and sc.when == 1
    assert roles(ask(p, item="덤불", far=True)) == ["걷기", "숨음", "나옴"]
    assert roles(ask(p, item="돌", far=True)) == ["쳐다봄"]


def test_comes_out_of_hiding_for_food(p):
    s = State(spot="속")
    assert roles(ask(p, s, "놓임", "사과")) == ["나옴", "걷기"]
    assert roles(ask(p, s, "놓임", "책")) == ["쳐다봄"]
    assert roles(ask(p, s, "누름")) == ["나옴"]
    assert roles(ask(p, s, "비 시작"))[0] == "숨음"  # 숨어 있으면 그대로


def test_held_thing_is_used_up(p):
    s = replace(ST, held="책")
    sc = ask(p, s, item="사과")
    assert ("없앰", "책") in ops(sc) and sc.changes["held"] == ""
    sc = ask(p, s, item="꽃")
    assert ("없앰", "책") in ops(sc) and sc.changes["held"] == "꽃"
    for sc in (ask(p, s, item="돌"), ask(p, replace(s, full=3), item="사과")):  # 안 받으면 쥔 채
        assert "held" not in sc.changes and ("없앰", "책") not in ops(sc)
    assert play.grab(s, p) == (ST, (play.ThingOp("없앰", "책"),))
    up = replace(ST, held="우산")
    assert play.grab(up, p) == (up, ())  # 뜨는 것은 쥔 채 끌려가야 천천히 내려온다


def test_changing_outfit_uses_the_right_layer(p):
    sc = ask(p, replace(ST, outfit="곰"), item="왕관")
    assert sc.steps[0].outfit == "왕관"
    assert roles(ask(p, replace(ST, outfit="왕관"), item="왕관")) == ["쳐다봄"]
    off = ask(p, replace(ST, outfit="곰"), "벗김")
    assert off.steps[0].outfit == "" and off.changes["outfit"] == "" and ops(off) == [("옷장으로", "곰 옷")]
    late = ask(p, State(outfit="곰", mood="잠"), item="왕관")
    assert [s.outfit for s in late.steps] == ["곰", "왕관"]  # 깰 때까지는 입던 차림


def test_rain_goes_on_after_other_scenes(p):
    s = replace(ST, rain=True)
    assert ask(p, s, item="사과").then.kind == "비 시작"
    sc = ask(p, s, item="우산")
    assert roles(sc) == ["가림"] and sc.changes == {"held": "우산"} and sc.then is None
    got, end = run(p, s, Act("줌", "우비"))
    assert [roles(g) for g in got] == [["입음"], ["비 반김"]] and end.outfit == "우비" and not end.wet
    dry = ask(p, s, "비 그침")
    assert dry.changes == {"rain": False} and dry.then is None


def test_wet_look(p):
    s = replace(ST, wet=10.0)
    assert ask(p, s, item="사과").steps[0].fx == "물방울"
    assert play.fade(s, 4).wet == 6 and play.fade(s, 40).wet == 0


def test_fullness_goes_down():
    s = State(full=3)
    assert play.fade(s, 179).full == 3
    assert play.fade(play.fade(s, 100), 81).full == 2
    assert play.fade(s, 10_000).full == 0
    assert play.fade(State(), 5) == State()


def test_memory_keeps_eight(p):
    s = State(memory=tuple(Memo("줌", str(i), 0, "받침") for i in range(8)))
    s = play.settle(s, Act("줌", "사과", at=1), ask(p, item="사과"))
    assert len(s.memory) == 8 and s.memory[-1] == Memo("줌", "사과", 1, "먹음")
    s = play.settle(s, Act("줌", "사과", at=400), ask(p, item="사과"))
    assert len(s.memory) == 1  # 5분 지난 것은 잊는다


def test_due(p):
    bun, hat = State(outfit="찐빵"), State(outfit="갓")
    assert play.due(bun, p, 0, 9999) is None          # 저절로는 안 파먹는다. 눌러야 한다
    hits = [t for t in range(1, 40) if play.due(hat, p, t - 1, t)]
    assert hits == [9, 18, 27, 36]
    assert play.due(State(), p, 0, 100) is None


def test_pure_and_repeatable(p):
    s, a = replace(ST, yard=("덤불",)), Act("줌", "덤불")
    one, two = (play.decide(s, a, p, random.Random(7)) for _ in range(2))
    assert one == two and s == replace(ST, yard=("덤불",))


def test_gone_outfit_and_unknown_words(p):
    assert ask(p, State(outfit="없는 차림", spot=FLOOR), item="사과").steps[0].outfit == ""
    assert roles(ask(p, item="없는 물건")) == ["쳐다봄"]
    assert roles(ask(p, kind="모르는 일")) == ["쳐다봄"]


# ------------------------------------------------ ② 전부 돌리기
def test_everything_has_a_scene_and_no_naked_picture(p, root):
    """물건 × 한 일 × 차림 × 젖음 × 배부름 × 비 × 자리 × 쥔 것 × 기분. 빈 장면 0, 차림을 입었을 때 맨몸 그림 0."""
    home, layer_of = os.path.join(root, CHAR), {}

    def layer(step):
        key = (step.role, step.outfit, step.item, step.stage)
        if key not in layer_of:
            parts = set()
            for _ in range(3):  # 번갈아 나오는 그림까지
                clip = p.step_clip(step)
                assert clip is not None and clip.files, key
                for f in clip.files:
                    assert os.path.isfile(f)
                    bits = os.path.relpath(f, home).split(os.sep)
                    parts.add(bits[1] if bits[0] == "차림" else "")
            assert len(parts) == 1, key
            layer_of[key] = parts.pop()
        return layer_of[key]

    rng, n = random.Random(1), 0
    for outfit, wet, full, rain in itertools.product(("", *OUTFITS), (0.0, 20.0), (0, 1, 2, 3), (False, True)):
        for spot, held, mood, yard in ((FLOOR, "", "보통", ()), ("바 안", "", "잠", ()), ("속", "", "여유", ("덤불",)),
                                       ("공중", "우산", "허둥", ("그루터기",)), ("높은 곳", "책", "오류", ())):
            s = State(outfit, "", wet, full, held, spot, mood, (), yard, rain)
            for kind in play.KINDS:
                for item in ("", *THINGS):
                    a = Act(kind, item, other="덤불" if kind == "물건끼리" else "", sec=40 if kind == "때 됨" else 0)
                    sc = play.decide(s, a, p, rng)
                    n += 1
                    assert sc.steps and 0 <= sc.when < len(sc.steps), (s, a)
                    after = play.settle(s, a, sc)
                    assert 0 <= after.full <= 3 and after.wet >= 0
                    for st in sc.steps:
                        assert st.sec > 0 and st.path in play.PATHS and st.fx in play.FXS and st.layer in play.LAYERS
                        assert layer(st) == st.outfit, (s, a, st)
                    if outfit and "outfit" not in sc.changes:
                        assert all(st.outfit == outfit for st in sc.steps)
    assert n == 7 * 2 * 4 * 2 * 5 * len(play.KINDS) * (len(THINGS) + 1)


def test_every_pair_of_properties(p, root):
    """성질을 둘씩 가진 물건도 모든 한 일에 답이 있다."""
    img = p.items()["돌"].image
    items = dict(p.items())
    for a, b in itertools.combinations_with_replacement(play.PROPS, 2):
        items[f"{a}+{b}"] = play.Item(f"{a}+{b}", img, 20, frozenset((a, b)), {}, wet_to="꽃")
    q = play.Play(CHAR, root, items, p.roles, p.outfits(), p.combos, None)
    for name, kind, outfit, full in itertools.product(items, play.KINDS, ("", *OUTFITS), (0, 3)):
        for other in ("덤불", "비구름", name):
            sc = play.decide(State(outfit, full=full, spot=FLOOR), Act(kind, name, other=other), q, random.Random(0))
            assert sc.steps and all(isinstance(t.op, str) for t in sc.things)


# ------------------------------------------------ ③ 조합 목록 (설계 4절)
def shown(p, root, scenes):
    """튼 그림의 이름들 (폴더/파일에서 확장자만 뺀 것). 숨은 걸음은 (숨김)."""
    return [("(숨김)" if s.path == "숨김" else rel(p.step_clip(s), root)[:-4]) for sc in scenes for s in sc.steps]


D = "놀이/장면/"
STORIES = [
    ("먹을 것을 줌", ST, [Act("줌", "사과")], [D + "사과 먹기"]),
    ("네 번째는 거절", replace(ST, full=3), [Act("줌", "하드")], ["짜증/1"]),
    ("머리 위에 들어 약 올림", ST, [Act("머리 위에 듦", "사과")], [D + "올려다봄", "서기/1", "짜증/1"]),
    ("약 올린 뒤 줌", ST, [Act("머리 위에 듦", "사과"), Act("줌", "사과")],
     [D + "올려다봄", "서기/1", "짜증/1", "짜증/1", D + "사과 먹기"]),
    ("먹을 것을 던짐", ST, [Act("던져짐", "사과")], ["뛰기/1", D + "사과 먹기"]),
    ("창 제목 줄에 얹었다 떨어짐", ST, [Act("높이 있음", "사과"), Act("놓임", "사과")],
     ["걷기/1", D + "올려다봄", "걷기/1", D + "사과 먹기"]),
    ("먹을 것을 덤불에 넣음", ST, [Act("물건끼리", "사과", other="덤불")], ["걷기/1", "(숨김)", "서기/1"]),
    ("먹을 것을 옷장 앞에 둠", ST, [Act("놓임", "하드", "오른쪽 끝")], ["걷기/1", D + "하드 먹기"]),
    ("책을 줌", ST, [Act("줌", "책")], [D + "책 읽기"]),
    ("그림 없는 쥐는 것", ST, [Act("줌", "새싹")], ["딴짓/1"]),
    ("물음표를 줌", ST, [Act("줌", "물음표")], ["갸웃/1", "서기/1"]),
    ("바구니를 줌", ST, [Act("줌", "바구니")], ["허둥/1", "서기/1"]),
    ("그루터기 위에 놓음", ST, [Act("올라탐", "그루터기")], [D + "그루터기 앉기"]),
    ("덤불 위에 놓음", ST, [Act("올라탐", "덤불")], ["(숨김)", "서기/1"]),
    ("구름 위에 놓음", ST, [Act("올라탐", "구름")], ["서기/1", "서기/1"]),
    ("구름을 흔들어 비", ST, [Act("흔듦", "구름")], ["쳐다보기/1", "허둥/1"]),
    ("비, 덤불이 있음", replace(ST, yard=("덤불",)), [Act("비 시작")], ["허둥/1", "(숨김)", "서기/1"]),
    ("비, 우산을 쥠", replace(ST, held="우산"), [Act("비 시작")], [D + "우산 쓰기"]),
    ("비 오는 중에 우산을 줌", ST, [Act("비 시작"), Act("줌", "우산")], ["허둥/1", D + "우산 쓰기"]),
    ("젖은 채 흔듦", ST, [Act("비 시작"), Act("비 그침"), Act("흔듦")], ["허둥/1", "쳐다보기/1", "끌림/1"]),
    ("우산을 쥔 채 떨어짐", ST, [Act("줌", "우산"), Act("떨어뜨림")], [D + "우산 쓰기"] * 2),
    ("비구름을 새싹에, 핀 꽃을 줌", ST, [Act("물건끼리", "비구름", other="새싹"), Act("줌", "꽃")],
     ["쳐다보기/1", D + "꽃 들기"]),
    ("차림을 줌", ST, [Act("줌", "곰 옷")], ["차림/곰/장면/입음"]),
    ("갈아입음", replace(ST, outfit="왕관"), [Act("줌", "곰 옷")], ["차림/곰/장면/입음"]),
    ("우비 + 비", ST, [Act("줌", "우비"), Act("비 시작")], ["차림/우비/서기/1", "차림/우비/장면/비 반김"]),
    ("갓 + 비", ST, [Act("줌", "갓"), Act("비 시작")], ["차림/갓/서기/1"] * 2),
    ("날개 + 높은 데서 놓음", replace(ST, outfit="날개"), [Act("떨어뜨림")],
     ["차림/날개/장면/동동", "차림/날개/서기/1"]),
    ("날개 + 높은 곳의 먹을 것", replace(ST, outfit="날개"), [Act("높이 있음", "사과")],
     ["차림/날개/장면/동동", "차림/날개/장면/파닥", "차림/날개/장면/동동"]),
    ("찐빵을 쓴 채 누름", replace(ST, outfit="찐빵"), [Act("누름")],
     ["차림/찐빵/장면/파먹기", "차림/찐빵/장면/빼꼼"]),
    ("차림을 입은 채 누름", replace(ST, outfit="곰"), [Act("누름")], ["차림/곰/서기/1"]),
    ("맞는 규칙이 없음", ST, [Act("줌", "돌")] * 3, ["쳐다보기/1", "갸웃/1", "짜증/1"]),
    ("맞는 규칙이 없음, 차림", replace(ST, outfit="왕관"), [Act("줌", "사과")] * 3, ["차림/왕관/서기/1"] * 3),
    ("곰 + 국수", replace(ST, outfit="곰"), [Act("줌", "국수")], ["차림/곰/장면/국수", "차림/곰/장면/파닥"]),
    ("곰 + 안 맞는 물건", replace(ST, outfit="곰"), [Act("줌", "책"), Act("줌", "사과")],
     ["차림/곰/장면/손사래"] * 2),
    ("곰 + 물건이 놓임", State(outfit="곰"), [Act("놓임", "책")], ["차림/곰/장면/가리킴"]),
    ("왕관 + 센베이", replace(ST, outfit="왕관"), [Act("줌", "센베이")], ["차림/왕관/장면/센베이"]),
    ("갓을 쓴 채 9초마다", replace(ST, outfit="갓"), [Act("때 됨", sec=9)], ["차림/갓/장면/덜덜"]),
    ("과자 + 그루터기가 있음", replace(ST, yard=("그루터기",)), [Act("줌", "봉지 과자")], [D + "과자 먹기"]),
]


@pytest.mark.parametrize("state,acts,want", [s[1:] for s in STORIES], ids=[s[0] for s in STORIES])
def test_story(root, state, acts, want):
    q = play.load(CHAR, root)  # 번갈아 나오는 차례를 처음부터
    scenes, _ = run(q, state, *acts)
    assert shown(q, root, scenes) == want


def test_story_ends(p):
    """장면이 끝난 뒤의 상태가 이어진다."""
    _, s = run(p, ST, Act("흔듦", "구름"))
    assert s.rain and s.wet == 40
    _, s = run(p, s, Act("비 그침"), Act("흔듦"))
    assert not s.rain and s.wet == 0
    _, s = run(p, replace(ST, outfit="곰"), *[Act("줌", "국수")] * 4)
    assert s.full == 3 and s.memory[-1].result == "거절"  # 따로 적은 조합도 배부르면 안 먹는다
    snack = ask(p, replace(ST, yard=("그루터기",)), item="봉지 과자")
    assert snack.steps[0].hide == "그루터기"
    assert ask(p, item="봉지 과자").steps[0].hide == ""
    fetch = ask(p, replace(ST, outfit="날개"), "높이 있음", "사과")
    assert ops(fetch) == [("가져옴", "사과")] and [x.path for x in fetch.steps] == ["물건 쪽", "들림", "천천히 내려옴"]


def test_combo_order_and_naked_only(root):
    """조건 많은 줄이 먼저. 차림 조건이 없는 줄은 맨몸에서만, 「차림: true」 는 아무 차림에서나."""
    from test_play_data import data, write

    d = data()
    d["조합"] = [{"한 일": "줌", "물건": "돌", "걸음": [{"구실": "하트"}]},
               {"한 일": "줌", "물건": "돌", "상태": {"배부름": 2}, "걸음": [{"구실": "축하"}]},
               {"한 일": "줌", "물건": "돌", "상태": {"차림": True}, "걸음": [{"구실": "간지럼"}]}]
    other = root + " 둘째"
    make(other)
    write(other, d)
    q = play.load(CHAR, other)
    assert roles(ask(q, item="돌")) == ["하트"]
    assert roles(ask(q, replace(ST, full=2), item="돌")) == ["축하"]
    assert roles(ask(q, replace(ST, outfit="곰"), item="돌")) == ["간지럼"]
    assert pack.MOTIONS


def test_press_after_eating_is_the_usual_one(p):
    assert play.decide(State(outfit="찐빵", stage="먹음"), Act("누름"), p, random.Random(1)).native
    assert play.decide(State(outfit="곰"), Act("누름"), p, random.Random(1)).native


def test_in_turn_meets_everything_once(p):
    names = play.in_turn(p)
    assert sorted(names) == sorted(p.items())
    assert "비구름" in names and "곰 옷" in names and "국수" in names    # 저절로 안 나오는 것까지
    shelf = play.in_turn(p, wear=False)
    assert "비구름" in shelf and not [n for n in shelf if "입는 것" in p.props(n)]
