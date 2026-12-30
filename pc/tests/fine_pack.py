"""세부 반응 시험에 쓰는 임시 캐릭터 「시험족」. 그림은 그 자리에서 그린다(누구의 그림도 아니다).

혼자 돌리면 폴더 하나를 만들어 준다:  python tests/fine_pack.py <팩 폴더>
"""
import json
import math
import os
import sys

from PIL import Image, ImageDraw

CHAR = "시험족"
BASE, BW, BH = 184, 280, 200
WHITE, INK, TIP = (250, 246, 238, 255), (70, 60, 70, 255), (150, 90, 210, 255)


def ferret(body=0.0, tail=0.0, tint=WHITE, squash=1.0, look=(0.0, 0.0), hang=False):
    """오른쪽을 보는 족제비 한 장. `body`·`tail` 은 쏠림(-1~1, + 는 앞), 매달리면 위가 고정되고 아래가 쏠린다."""
    im = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, top = BW / 2, BH - 170 * squash
    lean = body * 34

    def at(p):      # 위에서 p(0~1) 내려온 곳의 가로 자리
        return cx + lean * (p ** 1.5 if hang else (1 - p))
    tx, ty = at(.85) - 34, BH - 34
    pts = []
    for i in range(9):
        q = i / 8
        a = math.pi * (1.0 if not hang else 0.62) + tail * 0.9 * q
        pts.append((tx + math.cos(a) * 62 * q, ty - math.sin(a) * 62 * q * (.4 if not hang else -.5) - (30 * q * q if not hang else 0)))
    d.line(pts, fill=INK, width=30, joint="curve")
    d.line(pts, fill=WHITE, width=22, joint="curve")
    x, y = pts[-1]
    d.ellipse((x - 15, y - 15, x + 15, y + 15), fill=TIP, outline=INK, width=3)
    for i in range(18):
        p = i / 17
        r = 40 + 10 * math.sin(p * math.pi)
        y = top + 50 + (BH - 48 - top - 50) * p
        d.ellipse((at(p) - r, y - 40, at(p) + r, y + 46), fill=INK)
    for i in range(18):
        p = i / 17
        r = 36 + 10 * math.sin(p * math.pi)
        y = top + 50 + (BH - 48 - top - 50) * p
        d.ellipse((at(p) - r, y - 36, at(p) + r, y + 42), fill=tint)
    hx = at(0) + 10
    for s in (-1, 1):
        d.ellipse((hx + s * 26 - 14, top, hx + s * 26 + 14, top + 28), fill=tint, outline=INK, width=4)
    d.ellipse((hx - 46, top + 8, hx + 50, top + 88), fill=tint, outline=INK, width=4)
    for s in (0, 1):
        ex, ey = hx + 2 + s * 28 + look[0] * 9, top + 44 + look[1] * 9
        d.ellipse((ex - 5, ey - 7, ex + 5, ey + 7), fill=INK)
    d.ellipse((hx + 38, top + 54, hx + 50, top + 64), fill=TIP)
    for s in (-26, 18):
        d.ellipse((at(1) + s - 13, BH - 22, at(1) + s + 15, BH - 1), fill=tint, outline=INK, width=3)
    return im


def save(path, frames, ms=80):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # 같은 장면이 이어지면 WebP 가 한 장으로 합친다: 장마다 구석 점 하나를 다르게
    for i, f in enumerate(frames):
        f.putpixel((i % BW, 0), (i + 1, 0, 0, 1))
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=ms, loop=0, lossless=True, exact=True)


def wave(n, tint=WHITE, k=1.0, **kw):
    return [ferret(tail=k * math.sin(i / n * math.tau), body=.12 * k * math.sin(i / n * math.tau), tint=tint, **kw)
            for i in range(n)]


TINTS = {"꼬리": (255, 214, 214, 255), "머리": (214, 235, 255, 255), "얼굴": (255, 240, 200, 255),
         "배": (220, 255, 220, 255), "발": (235, 220, 255, 255)}
PLACES = [["꼬리", [0, .3, .32, 1]], ["머리", [.3, 0, .8, .3]], ["얼굴", [.45, .3, .8, .52]],
          ["발", [.3, .88, .8, 1]], ["배", [.3, .3, .8, .88]]]


def build(root, name=CHAR, detail=True):
    """기본 동작 여섯과 세부 그림을 갖춘 팩."""
    home = os.path.join(root, name)
    for m, frames in {"서기": wave(8), "놀람": wave(6, k=1.6), "끌림": wave(8, hang=True), "뛰기": wave(6),
                      "앉기": wave(8, squash=.8), "간지럼": wave(6, k=2), "눌림": wave(4, squash=.6)}.items():
        save(os.path.join(home, m, m + ".webp"), frames)
    with open(os.path.join(home, "설정.json"), "w", encoding="utf-8") as f:
        json.dump({"보는 쪽": "오른쪽"}, f, ensure_ascii=False)
    if not detail:
        return home
    acts, fine = {}, os.path.join(home, "세부")

    def pic(name, frames=None, tint=WHITE, ms=80, **kw):
        save(os.path.join(fine, name), frames or wave(6, tint, **kw), ms)
        return name
    acts["누름"] = [
        {"그림": pic("누름_꼬리_3.webp", tint=(255, 120, 120, 255)), "자리": "꼬리", "같은 자리": [3, 99], "재생": "한 번",
         "다음": pic("누름_꼬리_끝.webp", tint=(255, 170, 170, 255))},
        *({"그림": pic(f"누름_{p}.webp", tint=t), "자리": p, "단계": [0, 1], "재생": "한 번", "다시": 2}
          for p, t in TINTS.items())]
    grid = [ferret(b / 3, t / 2, hang=True) for b in range(-3, 4) for t in range(-2, 3)]
    acts["끌림"] = [
        {"그림": pic("끌림_꼬리.webp", tint=TINTS["꼬리"], hang=True), "자리": "꼬리", "잡는 점": [.2, .8]},
        {"그림": pic("끌림_심심.webp", hang=True, k=.4), "멈춘 초": [3, 999], "잡는 점": [.5, .15]},
        {"그림": pic("끌림_흔들.webp", grid), "격자": [["몸", 7], ["꼬리", 5]], "잡는 점": [.5, .15]}]
    acts["쳐다보기"] = [{"그림": pic("시선.webp", [ferret(look=(x / 2, y)) for x in range(-2, 3) for y in (-1, 0, 1)]),
                     "격자": [["시선가로", 5], ["시선세로", 3]]}]
    acts["간지럼"] = [{"그림": pic("쓰담_결.webp", tint=TINTS["배"]), "결": "결대로", "초": [0, 2]},
                   {"그림": pic("쓰담_결_풀림.webp", tint=(180, 255, 180, 255)), "결": "결대로"},
                   {"그림": pic("쓰담_거꾸로.webp", tint=TINTS["꼬리"]), "결": "거꾸로"}]
    for when in ("눌림뗌", "잡음", "급멈춤", "홱", "벽튕김", "바닥튕김", "놓임", "돌아옴", "떠남"):
        acts[when] = [{"그림": pic(when + ".webp", tint=(255, 255, 160, 255), ms=60), "재생": "한 번"}]
    acts["앉아서누름"] = [{"그림": pic("앉아서누름.webp", tint=TINTS["얼굴"], squash=.8), "번": [1, 2]}]
    acts["눌림"] = [{"그림": pic("눌림_배.webp", tint=TINTS["배"], squash=.6), "자리": "배"}]
    acts["날아감"] = [{"그림": pic("날아감_위.webp", tint=TINTS["머리"]), "방향": "위"},
                   {"그림": pic("날아감_아래.webp", tint=TINTS["발"]), "방향": "아래"}]
    acts["빙글"] = [{"그림": pic("빙글_위.webp"), "방향": "위"}, {"그림": pic("빙글_아래.webp"), "방향": "아래"}]
    acts["하트"] = [{"그림": pic("하트_배.webp", tint=TINTS["배"]), "자리": "배"}]
    acts["잠"] = [{"그림": pic("잠.webp", squash=.5)}]
    acts["깸"] = [{"그림": pic("깸_2.webp", squash=.7), "번": [2, 99]}, {"그림": pic("깸_1.webp", squash=.8)}]
    mids = {f"{m}/{m}.webp": .5 for m in ("서기", "놀람", "끌림", "뛰기", "앉기", "간지럼", "눌림")}
    conf = {"기준 높이": BASE, "몸 가운데": mids, "자리": {"기본": PLACES}, "반응": acts}
    with open(os.path.join(fine, "움직임.json"), "w", encoding="utf-8") as f:
        json.dump(conf, f, ensure_ascii=False, indent=1)
    return home


if __name__ == "__main__":
    print(build(sys.argv[1]))
