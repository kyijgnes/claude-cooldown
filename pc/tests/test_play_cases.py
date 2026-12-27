"""PC 와 폰이 같이 읽는 놀이 사례(`play_cases.json`)가 지금 규칙과 같은가. 화면·tk 없음.
틀리면 규칙이 바뀐 것이다: `python pc/tests/play_cases.py` 로 다시 만들고 폰의 `PlayRules.kt` 를 같이 고친다."""
import json
import os
import sys
from dataclasses import fields

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]

import cooldown_play as play  # noqa: E402
import play_cases as pc  # noqa: E402

AGAIN = "규칙이나 자료가 바뀜: python pc/tests/play_cases.py 를 돌리고 폰의 PlayRules.kt 를 같이 고친다"


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    return pc.cases(str(tmp_path_factory.mktemp("사례")))


@pytest.fixture(scope="module")
def saved():
    with open(pc.FILE, encoding="utf-8") as f:
        return json.load(f)


def test_file_has_every_part(made, saved):
    assert list(saved) == list(made), AGAIN


@pytest.mark.parametrize("part", ["낱말", "놀이", "놀이 몸", "놀이 짝", "놀이 짝 몸", "표", "이어 하기", "생김", "그림", "선 그림",
                                  "전수", "그림 이름"])
def test_file_is_up_to_date(made, saved, part):
    got, want = made[part], saved[part]
    if isinstance(got, list):
        assert len(got) == len(want), AGAIN
        for a, b in zip(got, want):
            assert a == b, AGAIN
    else:
        assert list(got) == list(want), AGAIN  # 물건이 적힌 차례도 규칙이다
        for key in got:
            assert got[key] == want[key], f"{key}: {AGAIN}"


def test_changed_rule_is_noticed(tmp_path, saved, monkeypatch):
    """규칙의 숫자 하나, 걸음 하나만 달라져도 파일과 어긋난다."""
    p = pc.packs(str(tmp_path))["놀이"]
    want = saved["전수"]["놀이"]["한 일마다"]
    kinds = ("줌", "벗김")
    monkeypatch.setattr(play, "KINDS", kinds)
    assert pc.digests("놀이", p) == {k: want[k] for k in kinds}
    monkeypatch.setitem(play.SECS, "거절", 1.7)
    now = pc.digests("놀이", p)
    assert now["줌"] != want["줌"] and now["벗김"]["줄"] == want["벗김"]["줄"]


def test_cases_cover_the_rules(made):
    """사례가 비어 가지 않는다: 한 일·길·물건 바꿈·상태 칸이 다 한 번은 나온다."""
    lines = [r["장면"] for r in made["표"]] + [x for r in made["이어 하기"] for got in r["나온 것"] for x in got if ";" in x]
    steps = [s.split("|") for x in lines for s in x.split(";")[6].split(">")]
    assert {r["한 일"]["한 일"] for r in made["표"]} >= set(play.KINDS)
    assert {s[2] for s in steps} == set(play.PATHS) - {"물건 반대"}  # 규칙이 안 쓰는 길 하나
    shine = {t.split("|")[3] for x in lines for t in x.split(";")[5].split("+") if t}
    assert {s[5] for s in steps} | shine == set(play.FXS) and {s[6] for s in steps} == set(play.LAYERS)
    assert {t.split("|")[0] for x in lines for t in x.split(";")[5].split("+")} == \
        {"", "없앰", "돌려놓음", "바꿈", "쥠", "내려놓음", "가져옴", "옷장으로"}
    assert {c.split("=")[0] for x in lines for c in x.split(";")[4].split(",")} == \
        {"", "차림", "단계", "젖음", "배부름", "쥔 것", "비"}
    assert len(pc.step_text(play.Step("서기")).split("|")) == len(fields(play.Step))  # 새 칸이 생기면 여기서 안다
    assert len(pc.op_text(play.ThingOp("쥠", "책")).split("|")) == len(fields(play.ThingOp))
    assert len(pc.act_text(play.Act("줌")).split("|")) == len(fields(play.Act))
    assert len(pc.state_text(play.State()).split("|")) == len(fields(play.State))
    assert len(fields(play.Scene)) == 7


def test_layers_do_not_mix(made):
    """차림을 입은 채 고른 그림은 전부 그 차림 폴더 것이다."""
    names = made["그림 이름"]
    for role, outfit, item, stage, got in made["그림"]:
        for x in got:
            home = names[x].split("/")
            assert (home[1] if home[0] == "차림" else "") == outfit, (role, outfit, item, stage)
