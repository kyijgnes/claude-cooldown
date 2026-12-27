"""
놀이가 켜진 캐릭터의 그림 창고. 창(Tk)에 올린 그림과 풀어 둔 그림을 따로 세고 둘 다 상한을 둔다.

- 팩 그림 하나를 풀고 바 높이로 줄이는 데 수십 ms ~ 1초가 든다. 그래서 일꾼 스레드가 미리 풀고(`ask`),
  줄인 장면은 눌러서(zlib) 쥔다(`Reel`). 다시 꺼내는 데는 장면 하나에 0.1ms 도 안 든다.
- Tk 그림은 그 장면이 **처음 보일 때** 주 스레드에서 한 장씩 만든다(`Cel`). 오래 안 보인 것부터 버린다.
- 상한을 넘으면 오래 안 쓴 벌부터 버린다. 지금 트는 벌(`using`)은 안 버린다(되감을 때 다시 풀지 않게).
- ★ Tk 그림은 만든 스레드에서만 지워야 한다. 일꾼은 `Reel` 을 만들기만 하고, 넣고 버리는 것은 주 스레드가 한다.
놀이 자료가 없는 팩은 이 창고를 안 쓴다(전과 같은 길, `buddy._raw_for`).
"""

from __future__ import annotations

import heapq
import itertools
import threading
import time
import zlib
from collections import OrderedDict, deque

PACKED_MAX = 8 * 1024 * 1024   # 눌러 쥔 장면
PHOTO_MAX = 8 * 1024 * 1024     # Tk 에 올린 장면 (폭×높이×4 의 두 배로 센다, 실측)
REST = 0.12                     # 급하지 않은 것 사이에 일꾼이 쉬는 초
IDLE_END = 20.0                 # 일이 없으면 이만큼 뒤 일꾼이 끝난다


class Cel:
    """장면 하나: `[0]` 은 Tk 그림(그때 만든다), `[1]` 은 길이(ms). `(그림, ms)` 짝과 같은 모양으로 쓴다."""

    __slots__ = ("reel", "i", "flip", "solid", "ms", "photo", "shelf")

    def __init__(self, shelf: "Reels", reel: "Reel", i: int, flip: bool, solid: bool):
        self.shelf, self.reel, self.i, self.flip, self.solid = shelf, reel, i, flip, solid
        self.ms, self.photo = reel.ms[i], None

    @property
    def w(self) -> int:
        return self.reel.sizes[self.i][0]

    def __getitem__(self, k: int):
        if k == 1:
            return self.ms
        if k == 0:
            return self.shelf.photo(self)
        raise IndexError(k)

    def __iter__(self):
        yield self[0]
        yield self.ms


class Reel:
    """바 높이에 맞춘 그림 한 벌 (눌러 둔 RGBA 장면들)."""

    def __init__(self, frames, loop: int):
        self.sizes = [im.size for im, _ in frames]
        self.data = [zlib.compress(im.tobytes(), 1) for im, _ in frames]
        self.ms = [ms for _, ms in frames]
        self.loop = loop
        self.bytes = sum(map(len, self.data))
        self.cels: dict = {}

    def __len__(self) -> int:
        return len(self.ms)

    def image(self, i: int, flip: bool = False):
        from PIL import Image

        im = Image.frombytes("RGBA", self.sizes[i], zlib.decompress(self.data[i]))
        return im.transpose(Image.FLIP_LEFT_RIGHT) if flip else im


class Raw:
    """`Reel` 을 [(PIL, ms)] 목록처럼 (한 장씩 그때 푼다)."""

    def __init__(self, reel: Reel, flip: bool):
        self.reel, self.flip = reel, flip

    def __len__(self) -> int:
        return len(self.reel)

    def __getitem__(self, i: int):
        i = range(len(self.reel))[i]
        return self.reel.image(i, self.flip), self.reel.ms[i]


class Reels:
    def __init__(self, master, packed: int = PACKED_MAX, photos: int = PHOTO_MAX, inline: bool = False):
        self.master = master
        self.packed_max, self.photo_max = packed, photos
        self.inline = inline        # 참이면 일꾼 없이 그 자리에서 푼다 (시험)
        self.reels: OrderedDict = OrderedDict()
        self.shown: OrderedDict = OrderedDict()   # Cel → 바이트, 오래 안 본 것부터
        self.packed = self.photos = 0
        self.using: Reel | None = None      # 지금 트는 벌 (안 버린다)
        self.asked: set = set()
        self._lock = threading.Condition()
        self._jobs: list = []
        self._done: deque = deque()
        self._n = itertools.count()
        self._worker: threading.Thread | None = None
        self.closed = False

    # ------------------------------------------------ 주 스레드
    def get(self, key, make) -> Reel:
        """그 그림 한 벌. 아직 안 풀렸으면 이 자리에서 푼다."""
        self.drain()
        reel = self.reels.get(key)
        if reel is None:
            reel = self._make(make)
            self._keep(key, reel)
        else:
            self.reels.move_to_end(key)
        return reel

    def ready(self, key, make) -> bool:
        """바로 틀 수 있나. 아니면 일꾼에게 급히 맡긴다."""
        self.drain()
        if key in self.reels:
            return True
        self.ask(key, make, now=True)
        return key in self.reels

    def ask(self, key, make, now: bool = False) -> None:
        """미리 풀어 달라. `now` 면 줄 맨 앞."""
        if key in self.reels or (key in self.asked and not now):
            return
        if self.inline:
            self._keep(key, self._make(make))
            return
        with self._lock:
            if self.closed:
                return
            if key in self.asked:  # 이미 줄에 있으면 앞으로 당긴다
                for i, job in enumerate(self._jobs):
                    if job[2] == key and job[0]:
                        self._jobs[i] = (0, *job[1:])
                        heapq.heapify(self._jobs)
                return
            self.asked.add(key)
            heapq.heappush(self._jobs, (0 if now else 1, next(self._n), key, make))
            if self._worker is None:
                self._worker = threading.Thread(target=self._work, daemon=True, name="play-reels")
                self._worker.start()
            self._lock.notify()

    def drain(self) -> None:
        while self._done:
            key, reel = self._done.popleft()
            self.asked.discard(key)
            if key not in self.reels:
                self._keep(key, reel)

    def cels(self, reel: Reel, flip: bool, solid: bool) -> list:
        self.using = reel
        got = reel.cels.get((flip, solid))
        if got is None:
            got = reel.cels[(flip, solid)] = [Cel(self, reel, i, flip, solid) for i in range(len(reel))]
        return got

    def photo(self, cel: Cel):
        if cel.photo is not None:
            if cel in self.shown:
                self.shown.move_to_end(cel)
            return cel.photo
        from PIL import ImageTk

        from . import carry

        im = cel.reel.image(cel.i, cel.flip)
        cel.photo = ImageTk.PhotoImage(carry.solid(im) if cel.solid else im, master=self.master)
        size = im.width * im.height * 8
        self.shown[cel] = size
        self.photos += size
        while self.photos > self.photo_max and len(self.shown) > 2:
            old, n = self.shown.popitem(last=False)
            old.photo = None
            self.photos -= n
        return cel.photo

    def close(self) -> None:
        with self._lock:
            self.closed = True
            self._jobs.clear()
            self._lock.notify_all()
        for cel in self.shown:
            cel.photo = None
        self.reels.clear()
        self.shown.clear()
        self.using = None
        self.packed = self.photos = 0

    def _keep(self, key, reel: Reel) -> None:
        self.reels[key] = reel
        self.packed += reel.bytes
        while self.packed > self.packed_max:
            old_key = next(k for k, r in self.reels.items() if r is not self.using or r is reel)
            if old_key == key:
                break
            old = self.reels.pop(old_key)
            self.packed -= old.bytes
            for cel in [c for got in old.cels.values() for c in got]:  # 고리를 끊는다 (일꾼이 Tk 그림을 지우지 않게)
                self.photos -= self.shown.pop(cel, 0)
                cel.photo = None
            old.cels = {}

    @staticmethod
    def _make(make) -> Reel:
        try:
            return Reel(*make())
        except Exception:  # noqa: BLE001  깨진 그림 하나 때문에 위젯이 죽으면 안 된다
            return Reel([], 0)

    # ------------------------------------------------ 일꾼
    def _work(self) -> None:
        while True:
            with self._lock:
                if not self._jobs:
                    self._lock.wait(IDLE_END)
                if self.closed or not self._jobs:
                    self._worker = None
                    return
                late, _, key, make = heapq.heappop(self._jobs)
            self._done.append((key, self._make(make)))
            if late:
                time.sleep(REST)
