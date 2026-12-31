"""부품 인형 시험에 쓰는 임시 캐릭터 「인형족」. 그림은 그 자리에서 그린다(누구의 그림도 아니다).

혼자 돌리면 폴더 하나를 만들어 준다:  python tests/doll_pack.py <팩 폴더>
"""
import json
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fine_pack as fp  # noqa: E402

CHAR = "인형족"
WHITE, INK, TIP = fp.WHITE, fp.INK, fp.TIP
SIT, WALK, HANG, LIFT, BACK, PRONE = "앉음", "걷기", "매달림", "발듦", "등돌림", "엎드림"
LONGS, FLATS = (1.3, 1.63, 1.95, 2.27), (0.67, 0.46)
FACES = [f"보통_{x}_{y}" for y in (-1, 0, 1) for x in (-2, -1, 0, 1, 2)] + [
    "반감음", "감음", "못마땅", "못마땅_-2", "못마땅_2", "놀람", "어질", "흐뭇", "도는눈_0", "도는눈_1", "도는눈_2", "질끈", "헉", "아찔", "더못마땅", "화남"]
BENDS, TIPS = [-36, -18, 0, 18, 36], [-28, 0, 28]
# 앉은 몸의 자리 (발에서 잰 무대 px)
PLACES = {"기본": [["머리", [-70, -330, 90, -230]], ["볼", [-70, -230, 90, -150]], ["발", [-70, -25, 80, 20]], ["배", [-70, -150, 80, -25]]]}


def sheet(path, cells, w, h, row):
    im = Image.new("RGBA", (w * row, h * -(-len(cells) // row)), (0, 0, 0, 0))
    for i, c in enumerate(cells):
        im.paste(c, (i % row * w, i // row * h))
    im.save(path, lossless=True)


def body(lean=0, low=False):
    im = Image.new("RGBA", (300, 360), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if low:
        d.ellipse((30, 170, 270, 330), fill=WHITE, outline=INK, width=9)
    else:
        for i in range(12):
            y, x = 300 - i * 18, 150 + lean * i * 1.4
            d.ellipse((x - 72, y - 50, x + 72, y + 50), fill=INK)
        for i in range(12):
            y, x = 300 - i * 18, 150 + lean * i * 1.4
            d.ellipse((x - 63, y - 41, x + 63, y + 41), fill=WHITE)
    for x in (110, 190):
        d.ellipse((x - 20, 325, x + 20, 350), fill=WHITE, outline=INK, width=6)
    return im


def on_floor(im, high=700):
    out = Image.new("RGBA", (im.width, high), (0, 0, 0, 0))
    out.paste(im, (0, high - im.height))
    return out


def longer(k):
    """머리 높이가 `k` 배인 몸."""
    im = body()
    return im.resize((im.width, round(im.height * k))) if k * im.height <= 700 else im.resize((im.width, 700))


def round_body():
    im = Image.new("RGBA", (300, 360), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((62, 164, 246, 348), fill=WHITE, outline=INK, width=9)
    return im


def ball_tail():
    im = Image.new("RGBA", (300, 360), (0, 0, 0, 0))
    ImageDraw.Draw(im).arc((50, 152, 258, 358), 90, 250, fill=TIP, width=26)
    return im


def tail(bend, tip):
    im = Image.new("RGBA", (280, 280), (0, 0, 0, 0))
    d, x, y, a = ImageDraw.Draw(im), 240.0, 140.0, 180.0
    import math
    for i in range(10):
        nx, ny = x + 20 * math.cos(math.radians(a)), y - 20 * math.sin(math.radians(a))
        d.line((x, y, nx, ny), fill=TIP if i > 5 else INK, width=34)
        d.ellipse((nx - 17, ny - 17, nx + 17, ny + 17), fill=TIP if i > 5 else INK)
        x, y, a = nx, ny, a + (bend if i < 6 else bend + tip) / 5
    return im


def face(name):
    im = Image.new("RGBA", (120, 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    got = [int(v) for v in name.split("_")[1:]] + [0, 0]
    tint = {"놀람": (220, 40, 40, 255), "못마땅": (40, 40, 220, 255), "어질": (40, 180, 40, 255)}.get(name.split("_")[0], INK)
    high = 3 if name in ("감음", "반감음") else 14
    for x in (35, 85):
        x, y = x + got[0] * 6, 28 + got[1] * 7
        d.ellipse((x - 11, y - high, x + 11, y + high), fill=tint)
    return im


def ear():
    im = Image.new("RGBA", (50, 60), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((6, 4, 44, 56), fill=WHITE, outline=INK, width=6)
    return im


def paw():
    im = Image.new("RGBA", (44, 50), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((4, 2, 40, 46), fill=WHITE, outline=INK, width=6)
    return im


def poses():
    def p(body_, long, face_="보통", loop=False, kick=None, **vals):
        return {"몸": body_, "길이": long, "되풀이": loop, "툭": kick or {}, "줄": [[0, {"얼굴": face_, **vals}]]}
    return {
        "서기": p(SIT, 5, loop=True), "삐짐": p(SIT, 5, "못마땅", loop=True, 시선="딴 데"), "걷기": p(WALK, 1, loop=True),
        "머리": p(SIT, .8, "감음", kick={"눌림": 40}, 눌림=2.4), "볼": p(SIT, .8, "못마땅", 쏠림=-3), "발": p(SIT, .8, "놀람", 뜀=20),
        "배": p(SIT, .8, "놀람", 쏠림=-4, kick={"쏠림": -30}), "배 거듭": p(SIT, .8, "못마땅", 쏠림=[0, 3.5, .24, 0]),
        "꼬리": p(SIT, .8, "놀람", 꼬리각=110), "돌아섬": p(SIT, 1.2, "못마땅", 뒤집기=True),
        "잡힘": p(HANG, .4, "놀람"), "들림": p(HANG, 4, "못마땅", loop=True), "들림 어질": p(HANG, 4, "어질", loop=True),
        "꼬리 잡힘": {**p(HANG, 4, "놀람", loop=True, 돌림=180, 꼬리각=270), "잡는 점": [-10, 40]},
        "공중": p(HANG, 4, "놀람", loop=True), "내려놓음": p(SIT, .8, "못마땅"), "서서 어질": p(SIT, 4, "어질", loop=True),
        "등돌림": p(BACK, 2.4), "힐끔": p(SIT, .8, "못마땅"), "공 풀림": p(SIT, .8, "어질"), "제 몸 봄": p(SIT, .8, "보통"),
        "꾹": p(SIT, 4, "감음", loop=True, 눌림=2), "달램": {**p(BACK, 1.2, loop=True), "삐짐빼기": 1.6, "풀리면": "힐끔"},
        "부르르": {**p(SIT, .6, "질끈"), "다음": "다듬기"}, "다듬기": p(SIT, .8, "감음"),
        "사냥": {**p(SIT, 1, 눌림=.8), "다음": "덮침"}, "덮침": p(SIT, 1.2, "놀람", 옆=120, 뜀=60), "눈싸움": p(SIT, 2, "보통_0_0"),
        "한도풀림": p(SIT, 1.2, "흐뭇", 뜀=40),
        "맴돎": p(SIT, 1.2, "어질", loop=True), "지나감": p(SIT, .6, "놀람"), "잠결": p(SIT, .8, "반감음"),
        "참음": p(SIT, 4, "못마땅", loop=True), "풀림": p(SIT, 4, "흐뭇", loop=True), "거꾸로": {**p(SIT, 4, "못마땅", loop=True, 꼬리각=110), "다음": "부르르"}}


def acts():
    return {
        "누름": [{"자리": "배", "같은 자리": [3, 99], "인형": "배 거듭"}, *({"자리": z, "인형": z} for z in ("머리", "볼", "발", "배", "꼬리"))],
        "서기": [{"삐짐": [.01, 99], "인형": "삐짐"}, {"인형": "서기"}], "걷기": [{"인형": "걷기"}], "잡음": [{"인형": "잡힘"}],
        "끌림": [{"자리": "꼬리", "인형": "꼬리 잡힘"}, {"흔든 만큼": [2, 9], "인형": "들림 어질"}, {"인형": "들림"}],
        "어질": [{"들림": 1, "인형": "들림 어질"}, {"인형": "서서 어질"}], "헤롱": [{"들림": 1, "인형": "들림 어질"}, {"인형": "서서 어질"}],
        "기절": [{"들림": 1, "인형": "들림 어질"}, {"인형": "서서 어질"}],
        "사냥": [{"인형": "사냥"}], "눈싸움": [{"삐짐": 0, "인형": "눈싸움"}], "한도풀림": [{"인형": "한도풀림"}],
        "맴돎": [{"인형": "맴돎"}], "지나감": [{"인형": "지나감"}], "잠결": [{"인형": "잠결"}],
        "날아감": [{"인형": "공중"}], "허우적": [{"인형": "공중"}], "놓임": [{"인형": "내려놓음"}], "쳐다보기": [{"인형": "서기"}],
        "눌림": [{"인형": "꾹"}],
        "간지럼": [{"삐짐": [3, 9], "결": "결대로", "인형": "달램"}, {"결": "결대로", "초": [0, 1.5], "인형": "참음"}, {"결": "결대로", "인형": "풀림"}, {"인형": "거꾸로"}]}


def model():
    def cell(name, lean=0, low=False, hang=False):
        hx, hy = (90, -90) if low else (lean * 12, -250)
        c = {"이름": name, "엉덩이": [-60, -70], "얼굴": [1, 0, 0, 1, hx, hy + 20], "머리": [hx, hy, 75]}
        c["귀"] = [[hx + 45, hy - 55], [hx - 45, hy - 55]]
        if hang:
            c["발"] = [[-40, 0, -8, 0], [30, 0, 8, 0], [10, -90, 14, 1], [50, -90, 24, 1]]
        if low:
            c |= {"눌림": 0.1, "꼬리": [150, 140, 120, 100]}
        if name.startswith(BACK):
            c |= {"얼굴없음": True, "꼬리앞": True}
        return {**c, **({"잡는 점": [-20, -290]} if hang else {})}
    def tall(name, k):
        c = cell(name)
        up = -250 * (k - 1)
        c["머리"][1] += up
        c["얼굴"][5] += up
        c["귀"] = [[x, y + up] for x, y in c["귀"]]
        return {**c, "길이": k}
    cells = [cell(f"{SIT}{n:+d}", n) for n in range(-4, 5)] + [cell(f"{WALK}{i}", low=True) for i in range(4)] \
        + [cell(f"{HANG}{n:+d}", 0, hang=True) for n in range(-2, 3)] \
        + [cell(f"{LIFT}{n:+d}", n) for n in range(-1, 2)] \
        + [tall(f"긴몸+{i}", k) for i, k in enumerate(LONGS)] + [tall(f"납작+{i}", k) for i, k in enumerate(FLATS)] \
        + [{**cell("공+0"), "중심": [4, -92]}, cell("공꼬리+0")] + [cell(f"{BACK}{n:+d}", n) for n in range(-1, 2)] \
        + [cell(f"{PRONE}+0", low=True)]
    return {
        "서기높이": 340,
        "몸": {"파일": "몸.webp", "칸": [300, 700], "줄": 6, "원점": [150, 688], "칸들": cells},
        "꼬리": {"파일": "꼬리.webp", "칸": [280, 280], "줄": 5, "원점": [240, 140], "굽이": BENDS, "끝": TIPS, "기준각": 180, "마디": [60, 60, 50, 40],
               "칸들": [f"꼬리{i}" for i in range(len(BENDS) * len(TIPS))]},
        "얼굴": {"파일": "얼굴.webp", "칸": [120, 60], "줄": 6, "원점": [60, 30], "칸들": FACES, "기준": [1, 0, 0, 1, 0, 0]},
        "귀": {"파일": "귀.webp", "칸": [50, 60], "줄": 8, "원점": [25, 50]}, "발": {"파일": "발.webp", "칸": [44, 50], "줄": 2, "원점": [22, 5]}}


def build(root, name=CHAR):
    home = fp.build(root, name, detail=False)
    fine = os.path.join(home, "세부")
    os.makedirs(fine, exist_ok=True)
    sit = [body(n) for n in range(-1, 2)]
    sheet(os.path.join(fine, "몸.webp"), [on_floor(b) for b in [body(n) for n in range(-4, 5)] + [body(low=True)] * 4 + [body()] * 5 + sit
                                         + [longer(k) for k in LONGS + FLATS] + [round_body(), ball_tail()] + sit + [body(low=True)]], 300, 700, 6)
    sheet(os.path.join(fine, "귀.webp"), [ear()] * 72, 50, 60, 8)
    sheet(os.path.join(fine, "발.webp"), [paw()] * 2, 44, 50, 2)
    sheet(os.path.join(fine, "꼬리.webp"), [tail(b, t) for t in TIPS for b in BENDS], 280, 280, 5)
    sheet(os.path.join(fine, "얼굴.webp"), [face(n) for n in FACES], 120, 60, 6)
    for n, d in (("모델.json", model()), ("움직임.json", {"기준 높이": 360, "자리": PLACES, "자세": poses(), "반응": acts()})):
        with open(os.path.join(fine, n), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    return home


if __name__ == "__main__":
    print(build(sys.argv[1]))
