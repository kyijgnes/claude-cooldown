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

MORE = ("흔든 만큼", "삐짐", "말랑", "귀0", "귀1", "발0", "발1", "발2", "발3", "길이", "기움", "납작", "공 각")


def drags():
    def way(fx, fy, n=100):
        return [[round(4000 + fx(i * .04), 3), round(3000 + fy(i * .04), 3)] for i in range(n + 1)]
    return {
        "천천히": way(lambda t: 90 * t, lambda t: 0), "살살": way(lambda t: 40 * math.sin(t * 5), lambda t: 0),
        "세게": way(lambda t: 160 * math.sin(t * 14), lambda t: 20 * math.sin(t * 6)), "위아래": way(lambda t: 0, lambda t: 110 * math.sin(t * 11)),
        "급멈춤": way(lambda t: 900 * min(t, .6), lambda t: 0),
        "바닥 가까이": way(lambda t: 60 * math.sin(t * 6), lambda t: 45 * t)}


def jobs():
    pose = {
        "콕": {"몸": dp.SIT, "길이": 2, "되풀이": False, "삐짐더함": 1.5, "툭": {"쏠림": -30, "눌림": 14, "말랑": 1.5, "귀": 300},
              "줄": [[0, {"얼굴": "놀람", "쏠림": -3}], [.4, {"얼굴": "못마땅", "꼬리각": [170, 14, .28, 0], "굽이": -8}]]},
        "폴짝": {"몸": dp.SIT, "길이": 2, "되풀이": False, "툭": {"뜀": 620},
               "줄": [[0, {"얼굴": "놀람", "옆": 50, "돌림": -5, "말랑": 0.1, "귀": [10, 6, .3, 0]}], [.6, {"얼굴": "못마땅", "쏠림": [0, 2.6, .16, .04], "끝": 14}]]}}
    out = {f"끌기 {n} {'오른' if s > 0 else '왼'}쪽": {"손": w, "틱": 100, "쪽": s} for n, w in drags().items() for s in (1, -1)}
    for n in ("바닥 가까이 오른쪽", "바닥 가까이 왼쪽"):
        out[f"끌기 {n}"]["바닥"] = 3420
    way = [[4000 + 20 * i, 3000 - 12 * i] for i in range(21)]
    out |= {f"던짐 {n}": {"손": way, "틱": 34, "쪽": s, "바닥": 3700} for n, s in (("오른쪽", 1), ("왼쪽", -1))}
    pose["발듦"] = {"몸": dp.LIFT, "길이": 2, "되풀이": False, "툭": {}, "줄": [[0, {"얼굴": "놀람", "쏠림": 3}]]}
    out |= {f"누름 {n}": {"자세": p, "때": 10, "틱": 55, "쪽": s} for s, (n, p) in zip((1, -1, 1), pose.items())}
    def pull(fx, fy, hold=40):
        return [[round(4000 + fx(min(1, i / 16)), 3), round(3000 + fy(min(1, i / 16)), 3)] for i in range(hold + 1)]
    for s in (1, -1):
        for n, w in {"위로": pull(lambda p: 0, lambda p: -260 * p), "비스듬히": pull(lambda p: 190 * p, lambda p: -150 * p),
                     "호떡": pull(lambda p: 5 * p, lambda p: 60 * p), "조금 눌림": pull(lambda p: 0, lambda p: 18 * p)}.items():
            out[f"늘이기 {n} {s}"] = {"손": w, "당김": True, "틱": 90, "쪽": s}
        spin = {str(5 + 4 * i): {"때": "빙글", "번": 4 + i} for i in range(4)}
        out[f"꼬리쫓기 {s}"] = {"일": {"10": {"때": "꼬리쫓기"}}, "틱": 40, "쪽": s}
        out[f"공 {s}"] = {"일": spin | {"40": {"때": "누름"}, "60": {"때": "간지럼", "결": "결대로"}}, "틱": 120, "쪽": s}
    return out | {"가만히": {"틱": 120, "쪽": 1}}


def play(job, want):
    was, cp.LULL_SEC = cp.LULL_SEC, 1.5     # 쉬는 꼬리는 만져보기가 위젯보다 빠르다. 셈만 대조하게 빠르기를 맞춘다
    try:
        return _play(job, want)
    finally:
        cp.LULL_SEC = was


def _play(job, want):
    """위젯의 셈에 같은 손길을 넣는다 → [(값, [꼬리, 몸, 귀, 발])]. 떨어지는 빠르기와 높이는 위젯이 따로 셈하므로 기준의 것을 쓴다."""
    p, sign, rows = cp.Puppet(cp.Model(dp.model(), ""), 1), job["쪽"], []
    pulled = job.get("당김")
    p.pose, p.lull = {**p.pose, "몸": dp.HANG if "손" in job and not pulled else dp.SIT}, True
    if pulled:
        p.pull_on()
    elif "손" in job:
        p.grab(*job["손"][0])
    for i in range(job["틱"]):
        if job.get("때") == i:
            p.begin(cp.clean_pose(job["자세"]))
        now, hand, hung = want[i], job["손"][i + 1] if i + 1 < len(job.get("손", ())) else None, p.grip
        act = job.get("일", {}).get(str(i))
        if act and p.ball is None:
            p.chase_on() if act["때"] == "꼬리쫓기" else p.ball_on()
        elif act:
            {"빙글": lambda: p.ball_push(330), "누름": lambda: p.ball_push(160, hop=True), "간지럼": p.ball_nap}[act["때"]]()
        if pulled:
            if hand is None:
                p.pull_off()
            else:
                (x0, y0), (x, y) = job["손"][1], hand
                p.pull_to((x - x0) * sign, y0 - y)
                hand = None
        elif hand is None and "손" in job:
            if now["때"] != "떨어짐":
                break           # 닿은 틱부터는 위젯이 다른 차례로 내려앉는다
            p.let_go()
        p.tick(hand, sign, (now["낙하"][0] * sign, now["낙하"][1]) if now["때"] == "떨어짐" else None,
               floor=job.get("바닥", 8000) - now["y"] + hung[1] if hung else None)
        gx, gy = p.grip or (0, 0)       # 만져보기는 쥔 손에서, 위젯은 발에서 잰다
        rows.append(([p.v[k].v for k in KEYS] + [p.shaken, p.sulk, p.v["말랑"].v] + [e.v for e in p.ears] + [f.v for f in p.paws[:4]]
                    + [p.long.v, p.lean.v, p.flat.v, p.ball["각"] if p.ball else 0.0],
                     [[c, *m[:4], m[4] - sign * gx, m[5] - gy] for _, c, m in p.plan(sign)[:-1]]))
    return rows


def gaps(want):
    """{손길: (값의 가장 큰 차이, 어디서)}."""
    out = {}
    for name, job in jobs().items():
        worst = (0.0, "")
        got = play(job, want[name])
        assert len(got) == job["틱"] or name.startswith("던짐") and len(got) > 25, (name, len(got))
        assert len(want[name]) == job["틱"]
        for i, (row, (vals, plan)) in enumerate(zip(want[name], got)):
            assert len(row["그림"]) == len(plan)
            for k, a, b in zip(KEYS + MORE, row["값"], vals):
                worst = max(worst, (abs(a - b), f"{i}틱 {k} {a} {b:.4f}"))
            for part, a, b in zip(range(9), row["그림"], plan):
                worst = max(worst, *((abs(x - y), f"{i}틱 {part} 그림[{n}] {x} {y:.4f}") for n, (x, y) in enumerate(zip(a, b))))
        out[name] = worst
    return out


def test_same_hand_gives_same_values_as_the_browser():
    with open(SAVED, encoding="utf-8") as f:
        got = gaps(json.load(f))
    bad = {k: v for k, v in got.items() if v[0] > 0.001}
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
