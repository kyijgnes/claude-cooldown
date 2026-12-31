"""바 캐릭터를 정해진 손길로 만지며 틱마다 무엇이 보였는지 적는다 (`test_fine_same.py` 가 쓴다).

세부 반응(`세부` 폴더)이 없는 팩의 동작이 그대로인지 앞 버전과 대조하는 데 쓴다. 가짜 시계·가짜 손·정한 씨앗이라
같은 코드면 늘 같은 줄이 나온다. 혼자 돌리면 그림 점까지 적어 파일로 남긴다(진짜 팩의 사본을 두 버전으로 대조할 때).

    python tests/buddy_trace.py <팩 폴더> <캐릭터> <나올 파일> [놀이]
"""
import math
import os
import random
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PC = os.path.dirname(HERE)
for p in (os.path.join(PC, "windows"), PC):
    if p not in sys.path:
        sys.path.insert(0, p)

import tkinter as tk  # noqa: E402

from skins import buddy as bd  # noqa: E402
from skins import carry, wins  # noqa: E402

W, H, OX, OY = 460, 48, -9100, 1000     # 바의 화면 자리: 켜진 화면에 아무것도 안 뜨게 멀리 둔다
BOX = (300, 0, 450, H)
SCREEN = (-10000.0, 0.0, -8080.0, 1048.0)
TITLE = (1, (OX, 700, OX + 600, 1000))      # 위에 앉을 창
DT = bd.TICK_MS / 1000


class Hand:
    """캐릭터 하나와 가짜 손. 틱마다 `lines` 에 한 줄씩 적는다."""

    def __init__(self, root, packdir, name, patch, play=False, seed=7):
        self.t, self.down, self.titles, self.at = 1000.0, False, None, (OX - 800, OY - 900)
        patch(carry, "button_down", lambda: self.down)
        patch(carry, "screen_of", lambda c, x, y: (OX + x, OY + y))
        patch(wins, "screen_box", lambda *_: SCREEN)
        patch(wins, "title_bar_at", lambda *_: self.titles)
        patch(wins, "rect_of", lambda *_: self.titles and self.titles[1])
        self.hidden = False
        if hasattr(wins, "covered"):
            patch(wins, "covered", lambda *_: self.hidden)
        random.seed(seed)
        self.canvas = tk.Canvas(root, width=W, height=H)
        self.ox = self.oy = 0
        self.b = b = bd.Buddy(self.canvas, BOX, name, root=packdir)
        b.now = lambda: self.t
        b._last = b._touched = self.t
        b.pointer = lambda: self.at
        b.home(340)
        if hasattr(b, "open_fine"):     # 앞 버전에도 이 파일을 그대로 얹어 돌린다
            b.open_fine(inline=True)
        if play:
            b.open_play(inline=True)
            b.fun.rng = random.Random(seed)
            b.fun.bar = lambda: ((OX, OY, OX + W, OY + H), SCREEN)
            b.fun.side = lambda bar: (OX - 420, OX - 8)
            b.fun.beside = lambda bar: None
        b._play("서기", 3.0)
        self.lines = []

    def run(self, sec):
        b = self.b
        for _ in range(max(1, round(sec / DT))):
            self.t += DT
            b.step()
            b._draw()
            c = b._carry
            img = b._img
            clip = "" if b.clip is None else os.path.basename(b.clip.key)
            self.lines.append("|".join(str(v) for v in (
                b.mode, b.motion, clip, b.fi, len(b.frames), b.dir, round(b.x, 3), round(b.y, 3),
                b.w, round(b._k, 3), b._stage, int(b.busy), int(b.held),
                "" if c is None else (round(c.at[0], 2), round(c.at[1], 2)),
                "" if img is None else (img.width(), img.height(), getattr(img, "crc", "")))))

    def spot(self, fx=0.0, fy=0.5):
        return self.b.x + fx * self.b.w, self.b.y1 + self.b.y - self.b.height * fy

    def press(self, fx=0.0, fy=0.5):
        x, y = self.spot(fx, fy)
        self.down = True
        self.b.catch(x, y)
        self.b.react(x, y)
        return x, y

    def release(self):
        self.down = False
        self.b.let_go()
        self.b.tap_up()

    def tap(self, fx=0.0, fy=0.5, held=0.08):
        self.press(fx, fy)
        self.run(held)
        self.release()

    def drag(self, path, drop=True):
        """`path(p)` (0~1) → 처음 자리에서 옮긴 만큼. 길이는 path.sec 초."""
        fn, sec = path
        x, y = self.press()
        n = max(1, round(sec / DT))
        for i in range(1, n + 1):
            dx, dy = fn(i / n)
            self.b.drag(x + dx, y + dy)
            self.run(DT)
        if drop:
            self.down = False
            self.b.put_down()


def story(h):
    """손길 모음: 누르기·연타·꾹·끌기 여럿·던지기·앉기·먹기·휠·가운데·커서·잠·자리비움."""
    b = h.b
    h.run(9)
    for fx, fy in ((0, .5), (.4, .5), (-.4, .2)):
        h.tap(fx, fy)
        h.run(2.2)
    h.tap(); h.run(.12); h.tap(); h.run(3)
    for i in range(14):
        h.tap((i % 3 - 1) * .3)
        h.run(.14)
    h.run(8)
    h.press(); h.run(.34); b.hold(*h.spot()); h.run(1.5); h.release(); h.run(3)
    moves = {
        "살살": (lambda p: (-150 * p, -200 * p), 1.6),
        "휘익": (lambda p: (-90 * math.sin(p * math.tau * 3), -260), 1.2),
        "마구": (lambda p: (130 * math.sin(p * math.tau * 14), -260), 2.2),
        "위아래": (lambda p: (0, -260 - 110 * math.sin(p * math.tau * 5)), 1.6),
        "던짐": (lambda p: (-60 - 500 * p ** 4, -200 - 200 * p ** 3), .5),
        "높이": (lambda p: (-200 * p, -900 * p), 1.0),
        "막대": (lambda p: (-150 * p, 0), .6),
        "바 안": (lambda p: (60 * p, 0), .5),
    }
    for name, move in moves.items():
        h.drag(move)
        h.run(6.5)
    h.titles = TITLE
    h.drag(moves["살살"]); h.run(4)
    b._pad_down(*b._carry.at) if b._carry else None
    b._pad_up(0, 0); h.run(5)
    h.titles = None
    for i in range(12):
        b.wheel(*h.spot(), 120 if i % 2 else -120)
        h.run(.2)
    h.run(4)
    b.middle(*h.spot()); h.run(4)

    def near(dx, dy=0.0):
        cx, cy = b.c.winfo_rootx() + b.x, b.c.winfo_rooty() + b.y1 - b.height / 2
        h.at = cx + dx, cy + dy
    far = h.at
    near(40); h.run(3)
    near(0); h.run(6)
    for i in range(20):
        near(12 if i % 2 else -12)
        h.run(.08)
    h.run(2)
    h.at = far
    h.run(3)
    for mood in ("보통", "허둥", "여유"):
        b.set_mood(mood); h.run(8)
    b.set_mood("잠"); h.run(5); h.tap(); h.run(5)
    b.set_mood("여유"); b.celebrate(); h.run(4)
    b.set_away(True); h.run(5); h.tap(); h.run(4)
    b.set_away(True); h.run(3); b.set_away(False); h.run(6)
    return h.lines


def main(packdir, name, out, *more):
    from PIL import ImageTk

    real = ImageTk.PhotoImage

    class Photo(real):
        def __init__(self, image=None, **kw):
            super().__init__(image, **kw)
            self.crc = zlib.crc32(image.tobytes())
    ImageTk.PhotoImage = Photo
    root = tk.Tk()
    root.withdraw()
    lines = story(Hand(root, packdir, name, setattr, play="놀이" in more))
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(len(lines), zlib.crc32("\n".join(lines).encode()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:])
