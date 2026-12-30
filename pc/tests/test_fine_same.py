"""세부 반응이 없는 팩의 동작은 v0.92 그대로다: 정해진 손길 모음(`buddy_trace.story`)의 자취를 떠 둔 것과 대조한다.

`buddy_same.txt` 는 v0.92(fa6b0c8) 코드로 떴다. 일부러 원래 동작을 바꿨을 때만 새로 뜬다:
    python tests/test_fine_same.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import buddy_trace as bt  # noqa: E402
import tkinter as tk  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from skins.base import set_palette  # noqa: E402

GOLD = os.path.join(HERE, "buddy_same.txt")
NAME = "네모"


def boxes(root):
    """크기가 딱 떨어지는 네모 그림 팩: 그리기 라이브러리가 바뀌어도 자취가 같다. 동작마다 폭과 장 수가 다르다."""
    import cooldown_pack as pack

    for i, m in enumerate(pack.MOTIONS):
        if m == "헤롱":         # 하나는 비워 빌리는 길도 지난다
            continue
        folder = os.path.join(root, NAME, m)
        os.makedirs(folder)
        w, n, frames = 92 + 4 * (i % 9), 3 + i % 5, []
        for k in range(n):
            im = Image.new("RGBA", (w, 92), (0, 0, 0, 0))
            ImageDraw.Draw(im).rectangle((0, 0, w - 1, 91), fill=(40 + 20 * k, 6 * i, 200, 255))
            frames.append(im)
        frames[0].save(os.path.join(folder, "1.webp"), save_all=True, append_images=frames[1:],
                       duration=70 + 10 * (i % 4), lossless=True)


def trace(root, patch):
    set_palette("dark")
    with tempfile.TemporaryDirectory() as d:
        boxes(d)
        lines = bt.story(bt.Hand(root, d, NAME, patch))
    out, last = [], None        # 같은 줄이 이어지면 수로 센다
    for line in lines:
        if line == last:
            out[-1][1] += 1
        else:
            out.append([line, 1])
        last = line
    return "\n".join(f"{n}*{line}" for line, n in out) + "\n"


def test_packs_without_detail_move_exactly_as_before(monkeypatch):
    root = tk.Tk()
    root.withdraw()
    try:
        got = trace(root, monkeypatch.setattr).splitlines()
    finally:
        root.destroy()
    with open(GOLD, encoding="utf-8") as f:
        want = f.read().splitlines()
    for i, (a, b) in enumerate(zip(got, want)):
        assert a == b, i
    assert len(got) == len(want)


if __name__ == "__main__":
    r = tk.Tk()
    r.withdraw()
    with open(GOLD, "w", encoding="utf-8", newline="\n") as f:
        f.write(trace(r, setattr))
    print(os.path.getsize(GOLD))
