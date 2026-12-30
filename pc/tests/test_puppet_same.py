"""그림 쪽 만져보기 화면(인형.js)과 위젯(cooldown_puppet.py)에 같은 손길을 넣으면 같은 값이 나오는가.

기준은 `puppet_same.json` 이다(임시 캐릭터 「인형족」의 모델로 뜬 수뿐, 누구의 그림도 아니다). 인형.js 의 셈이 바뀌면 다시 뜬다:
    python tests/test_puppet_same.py <인형.js>
"""
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import doll_pack as dp  # noqa: E402
import cooldown_puppet as cp  # noqa: E402

SAVED = os.path.join(HERE, "puppet_same.json")
KEYS = ("쏠림", "눌림", "흔들", "휨", "늘임", "꼬리각", "굽이", "끝", "뜀", "옆", "돌림")


def drags():
    def way(fx, fy, n=100):
        return [[round(4000 + fx(i * .04), 3), round(3000 + fy(i * .04), 3)] for i in range(n + 1)]
    return {
        "천천히": way(lambda t: 90 * t, lambda t: 0), "살살": way(lambda t: 40 * math.sin(t * 5), lambda t: 0),
        "세게": way(lambda t: 160 * math.sin(t * 14), lambda t: 20 * math.sin(t * 6)), "위아래": way(lambda t: 0, lambda t: 110 * math.sin(t * 11)),
        "급멈춤": way(lambda t: 900 * min(t, .6), lambda t: 0)}


def jobs():
    # 줄의 시각은 40ms 의 배수를 피한다: 만져보기는 소수를 더해 가다 한 틱 늦게 넘어갈 때가 있다
    pose = {
        "콕": {"몸": dp.SIT, "길이": 2, "되풀이": False, "삐짐더함": 1.5, "툭": {"쏠림": -30, "눌림": 14},
              "줄": [[0, {"얼굴": "놀람", "쏠림": -3}], [.41, {"얼굴": "못마땅", "꼬리각": [170, 14, .28, 0], "굽이": -8}]]},
        "폴짝": {"몸": dp.SIT, "길이": 2, "되풀이": False, "툭": {"뜀": 620},
               "줄": [[0, {"얼굴": "놀람", "옆": 50, "돌림": -5}], [.61, {"얼굴": "못마땅", "쏠림": [0, 2.6, .16, .04], "끝": 14}]]}}
    out = {f"끌기 {n} {'오른' if s > 0 else '왼'}쪽": {"손": w, "틱": 100, "쪽": s} for n, w in drags().items() for s in (1, -1)}
    out |= {f"누름 {n}": {"자세": p, "때": 10, "틱": 55, "쪽": s} for s, (n, p) in zip((1, -1), pose.items())}
    return out | {"가만히": {"틱": 120, "쪽": 1}}


def play(job):
    """위젯의 셈에 같은 손길을 넣는다 → [(값, [꼬리, 몸])]."""
    p, sign, rows = cp.Puppet(cp.Model(dp.model(), ""), 1), job["쪽"], []
    p.pose = {**p.pose, "몸": dp.HANG if "손" in job else dp.SIT}
    if "손" in job:
        p.grab(*job["손"][0])
    for i in range(job["틱"]):
        if job.get("때") == i:
            p.begin(cp.clean_pose(job["자세"]))
        p.tick(job["손"][i + 1] if "손" in job else None, sign)
        gx, gy = p.grip or (0, 0)       # 만져보기는 쥔 손에서, 위젯은 발에서 잰다
        rows.append(([p.v[k].v for k in KEYS] + [p.shaken, p.sulk],
                     [[c, *m[:4], m[4] - sign * gx, m[5] - gy] for _, c, m in p.plan(sign)[:2]]))
    return rows


def gaps(want):
    """{손길: (값의 가장 큰 차이, 어디서)}."""
    out = {}
    for name, job in jobs().items():
        worst = (0.0, "")
        assert len(want[name]) == job["틱"]
        for i, (row, (vals, plan)) in enumerate(zip(want[name], play(job))):
            for k, a, b in zip(KEYS + ("흔든 만큼", "삐짐"), row["값"], vals):
                worst = max(worst, (abs(a - b), f"{i}틱 {k} {a} {b:.4f}"))
            for part, a, b in zip(("꼬리", "몸"), row["그림"], plan):
                worst = max(worst, *((abs(x - y), f"{i}틱 {part} 그림[{n}] {x} {y:.4f}") for n, (x, y) in enumerate(zip(a, b))))
        out[name] = worst
    return out


def test_same_hand_gives_same_values_as_the_browser():
    with open(SAVED, encoding="utf-8") as f:
        got = gaps(json.load(f))
    bad = {k: v for k, v in got.items() if v[0] > 0.03}
    assert not bad, bad


if __name__ == "__main__":
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        for n, v in (("m.json", dp.model()), ("j.json", jobs())):
            with open(os.path.join(d, n), "w", encoding="utf-8") as f:
                json.dump(v, f, ensure_ascii=False)
        got = subprocess.run(["node", os.path.join(HERE, "puppet_same.js"), sys.argv[1], os.path.join(d, "m.json"), os.path.join(d, "j.json")],
                             capture_output=True, encoding="utf-8", check=True).stdout
    with open(SAVED, "w", encoding="utf-8", newline="\n") as f:
        f.write(got)
    for k, v in gaps(json.loads(got)).items():
        print(k, round(v[0], 4), v[1])
