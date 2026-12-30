r"""
기본 캐릭터 자료 만들기: 그림 작업 폴더의 팩에서 위젯이 읽는 것만 뽑아 `builtin/<이름>/` 에 둔다.
==================
    python builtin_pack.py "<…\캐릭터팩\인테그팩_1231>" [--out 폴더] [--name 인테그] [--quality 82]

- 담는 것: 동작 폴더의 그림과 움직임.json · 설정.json · 세부/(그림·움직임.json·모델.json) · 놀이/.
  평가 화면·소스·보관·js 는 안 담는다.
- 그림의 **픽셀 크기는 그대로** 둔다. 움직임.json 과 모델.json 의 자리가 그림 픽셀로 적혀 있어서다.
  움직이는 그림만 살짝 눌러 담는다(손실 webp). 알파는 그대로라 잘리는 테두리도 같다.
- 설정.json 에 「글자와 따로」 를 붙인다(`cooldown_pack.own_room`). 원본에 적혀 있으면 그 값을 따른다.
- 새로 만든 것으로 갈아 끼울 때 옛 폴더는 만든 것이 다 된 뒤에 지운다.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

import cooldown_fine
import cooldown_pack as pack


def squeeze(src: str, dest: str, quality: int) -> None:
    """움직이는 그림을 손실 webp 로. 더 커지면 원본을 그대로 둔다."""
    from PIL import Image

    with Image.open(src) as im:
        n = getattr(im, "n_frames", 1)
        if n < 2:
            shutil.copyfile(src, dest)
            return
        shots, ms = [], []
        for i in range(n):
            im.seek(i)
            shots.append(im.convert("RGBA"))
            ms.append(im.info.get("duration", 100))
        loop = im.info.get("loop", 0)
    shots[0].save(dest, "WEBP", save_all=True, append_images=shots[1:], duration=ms, loop=loop,
                  quality=quality, alpha_quality=100, method=4)
    with Image.open(dest) as im:
        same = getattr(im, "n_frames", 1) == n
    if not same or os.path.getsize(dest) >= os.path.getsize(src):  # 같은 장을 합쳐 장수가 달라져도 원본
        shutil.copyfile(src, dest)


def files_of(src: str) -> list[str]:
    """담을 파일 (팩 폴더에서의 자리)."""
    out = ["설정.json"] if os.path.isfile(os.path.join(src, "설정.json")) else []
    for m in pack.MOTIONS:
        out += [os.path.join(m, os.path.basename(p)) for p in pack.clips("", m, src)]
        if os.path.isfile(os.path.join(src, m, pack.META)):
            out.append(os.path.join(m, pack.META))
    for name in (pack.META, pack.MODEL):
        if os.path.isfile(os.path.join(src, pack.DETAIL, name)):
            out.append(os.path.join(pack.DETAIL, name))
    out += [os.path.join(pack.DETAIL, os.path.basename(p)) for p in pack.clips("", pack.DETAIL, src)]
    play = os.path.join(src, pack.PLAY)
    if os.path.isfile(os.path.join(play, pack.PLAY_JSON)):
        for base, _dirs, names in os.walk(play):
            out += [os.path.relpath(os.path.join(base, n), src) for n in names
                    if n == pack.PLAY_JSON or n.lower().endswith(pack.EXTS)]
    return sorted(set(out))


def make(src: str, out: str, name: str, quality: int) -> str:
    rows = files_of(src)
    if not pack.any_clip("", src):
        raise SystemExit(f"그림이 없음: {src}")
    tmp, final = os.path.join(out, f"_{name} 만드는 중"), os.path.join(out, name)
    if os.path.isdir(tmp):
        shutil.rmtree(tmp)
    jobs = []
    for rel in rows:
        a, b = os.path.join(src, rel), os.path.join(tmp, rel)
        os.makedirs(os.path.dirname(b), exist_ok=True)
        if rel.endswith(".json"):
            with open(a, encoding="utf-8-sig") as f:
                got = json.load(f)
            if rel == "설정.json":
                got.setdefault("글자와 따로", True)
            with open(b, "w", encoding="utf-8", newline="\n") as f:
                json.dump(got, f, ensure_ascii=False, separators=(",", ":"))
                f.write("\n")
        elif rel.split(os.sep)[0] in pack.MOTIONS:
            jobs.append((a, b, quality))
        else:
            shutil.copyfile(a, b)
    # 장마다 누르는 데 오래 걸려 나눠서 한다 (webp 누르기는 GIL 을 놓는다)
    with ThreadPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
        list(pool.map(lambda j: squeeze(*j), jobs))
    one, two = (cooldown_fine.load("", p) for p in (src, tmp))
    if (one is None) != (two is None) or one is not None and len(one.poses) != len(two.poses):
        raise SystemExit("옮긴 세부 자료가 원본과 다름")
    if os.path.isdir(final):
        shutil.rmtree(final)
    os.rename(tmp, final)
    size = sum(os.path.getsize(os.path.join(final, r)) for r in rows)
    was = sum(os.path.getsize(os.path.join(src, r)) for r in rows)
    print(f"{final}: {len(rows)}개, {was / 1e6:.1f}MB → {size / 1e6:.1f}MB")
    return final


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--out", default=pack.BUILTIN_DIR)
    ap.add_argument("--name", default=pack.DEFAULT)
    ap.add_argument("--quality", type=int, default=82)
    a = ap.parse_args()
    make(os.path.abspath(a.src), a.out, a.name, a.quality)
    return 0


if __name__ == "__main__":
    sys.exit(main())
