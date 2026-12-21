"""쿨다운 자기 업데이트: zip 이 늦게 붙는 릴리스 · 다시 묻기 · 묻는 한도 (가짜 응답·가짜 시계)."""

import os
import sys
import threading
import queue
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "windows")]

import cooldown_app as app_mod  # noqa: E402
import cooldown_newver as nv  # noqa: E402
import cooldown_selfupdate as su  # noqa: E402

App = next(c for c in vars(app_mod).values() if isinstance(c, type) and hasattr(c, "_newver_turn"))


class Web:
    """가짜 GitHub. `zip` 이 참이면 exe zip 이 붙어 있다."""

    def __init__(self, zip_=False):
        self.zip, self.ver, self.up, self.asks = zip_, "9.9", True, []

    def get(self, url, **_):
        self.asks.append(self.clock.t)
        if not self.up:
            return types.SimpleNamespace(status_code=403)
        assets = [{"name": f"claude-cooldown-v{self.ver}.apk", "browser_download_url": "https://x/apk"}]
        if self.zip:
            assets.append({"name": f"claude-cooldown-v{self.ver}.zip", "browser_download_url": "https://x/zip", "size": 3})
        return types.SimpleNamespace(status_code=200, json=lambda: {"tag_name": "v" + self.ver, "assets": assets})


@pytest.fixture
def rig(monkeypatch, tmp_path):
    clock = types.SimpleNamespace(t=1_000_000.0)
    web = Web()
    web.clock = clock
    a = App.__new__(App)
    a.state = {"self_update": True}
    a.alive = True
    a.commands, a.newver_out = queue.Queue(), queue.Queue()
    a._selfupd_state = a._selfupd_why = ""
    a._selfupd_now, a._selfupd_now_at, a._selfupd_failed, a._selfupd_retry = False, 0.0, None, 0.0
    a._newver_ask, a._newver_ok_at, a._newver_wake = False, 0.0, threading.Event()
    a._newver_rel, a._newver_next, a._newver_limit = None, 0.0, nv.AskLimit()
    a._latest, a._latest_at, a._latest_fail, a._latest_pending, a._pending_since = None, 0.0, False, False, 0.0
    a.web, a.clock, a.log, a.fetched, a.why, a.disk = web, clock, [], [], "", set()

    def fetch(rel):
        a.fetched.append((clock.t, rel.url))
        if a.why:
            return None, a.why
        a.disk.add(rel.version)
        return str(tmp_path / "new" / "x.exe"), ""
    monkeypatch.setattr(app_mod.time, "time", lambda: clock.t)
    monkeypatch.setattr(app_mod, "applog", a.log.append)
    monkeypatch.setattr(nv.requests, "get", web.get)
    monkeypatch.setattr(nv, "current", lambda: "0.69")
    monkeypatch.setattr(su, "can_self_update", lambda: True)
    monkeypatch.setattr(su, "ready", lambda v: str(tmp_path / "new" / "x.exe") if v in a.disk else None)
    monkeypatch.setattr(su, "fetch", fetch)
    monkeypatch.setattr(app_mod.cooldown_update, "user_idle_min", lambda: 0.0)
    return a


def turn(a, sec=0.0):
    """`sec` 초 동안 감시를 돌린다 (앱의 `_newver_watch` 처럼 준 만큼 쉰다)."""
    end = a.clock.t + sec
    wait = a._newver_turn(a.clock.t, True)
    while a.clock.t + wait <= end:
        a.clock.t += wait
        wait = a._newver_turn(a.clock.t, True)
    a.clock.t = end
    last = "없음"
    while not a.newver_out.empty():
        last = a.newver_out.get()
    return last


def test_zip_comes_later_is_fetched_without_restart(rig):
    a = rig
    assert turn(a) is None                                       # 파일이 없으면 새 버전으로 안 친다
    assert a._latest == "9.9" and a._latest_pending and not a._selfupd_state and not a.fetched
    turn(a, 600)
    assert 2 <= len(a.web.asks) <= 4 and not a.fetched           # 몇 분에 한 번
    a.web.zip = True
    assert turn(a, nv.PENDING_EVERY + 30) == "9.9"
    assert [u for _, u in a.fetched] == ["https://x/zip"]
    assert a._selfupd_state == "받아 둠" and not a._latest_pending
    assert sum("준비 중" in m for m in a.log) == 1 and not any("실패" in m for m in a.log)
    n = len(a.web.asks)
    turn(a, 3600)
    assert len(a.web.asks) == n                                  # 붙은 뒤에는 평소 주기로


def test_button_while_preparing_then_swaps(rig):
    a = rig
    turn(a)
    a.clock.t += 5
    a.update_now()
    a.web.zip = True
    assert turn(a) == "없음" and len(a.web.asks) == 1             # 방금 물었다: 조금 미룬다
    turn(a, nv.ASK_FLOOR)
    assert len(a.web.asks) == 2 and len(a.fetched) == 1
    assert a.commands.qsize() >= 1                               # 자리 비기를 안 기다리고 바로 바꿔 켠다


def test_button_after_failed_download_asks_again(rig):
    a = rig
    a.web.zip, a.why = True, "HTTP 404"
    turn(a)
    assert a._selfupd_state == "받기 실패" and a._selfupd_why == "HTTP 404" and len(a.fetched) == 1
    turn(a, 1200)
    assert len(a.fetched) == 1 and len(a.web.asks) == 1          # 알아서는 되풀이해 받지 않는다
    a.why = ""
    a.update_now()
    assert a._selfupd_state == "" and a._newver_ask
    turn(a)
    assert len(a.web.asks) == 2 and len(a.fetched) == 2 and a._selfupd_state == "받아 둠"


def test_ask_failure_still_tries_known_address(rig):
    a = rig
    a.web.zip, a.why = True, "HTTP 500"
    turn(a)
    a.web.up, a.why = False, ""
    a.clock.t += 100
    a.update_now()
    turn(a)
    assert a._latest_fail and a._selfupd_state == "받아 둠"


@pytest.mark.parametrize("press", ["update_now", "check_now"])
def test_mashing_stays_under_hourly_limit(rig, press):
    a = rig
    for _ in range(2 * 3600 // 2):                               # 두 시간 동안 2초마다 누른다
        getattr(a, press)()
        a._newver_turn(a.clock.t, True)
        a.clock.t += 2
    asks = a.web.asks
    assert max(sum(t <= s < t + 3600 for s in asks) for t in asks) <= nv.HOUR_CAP < 60
    assert min(q - p for p, q in zip(asks, asks[1:])) >= nv.ASK_FLOOR
    assert len(asks) >= nv.HOUR_CAP                              # 막히기만 하지 않고 때가 되면 다시 묻는다


def test_check_button_is_delayed_not_dropped(rig):
    a = rig
    turn(a)
    a.clock.t += 3
    a.check_now()
    turn(a)
    assert a._newver_ask and len(a.web.asks) == 1
    turn(a, nv.ASK_FLOOR)
    assert not a._newver_ask and len(a.web.asks) == 2


def test_waiting_button_expires_and_asks_get_rare(rig):
    a = rig
    turn(a)
    a.update_now()
    turn(a, su.NOW_KEEP + 60)
    assert not a._selfupd_now                                    # 한참 뒤에 눈앞에서 갑자기 바꿔 켜지 않는다
    turn(a, nv.PENDING_LONG)
    n = len(a.web.asks)
    turn(a, 3600)
    assert len(a.web.asks) - n <= 3


def test_check_says_nothing_without_zip(rig):
    assert nv.check() is None
    rig.web.zip = True
    assert nv.check() == "9.9"


# ---- 켠 직후: 저절로 하는 첫 확인만 `FIRST_WAIT` 를 기다리고, 사람이 누른 것은 바로 한다
def watch(a, monkeypatch, until, *plan):
    """진짜 `_newver_watch` 를 가짜 시계로 `until` 초까지 돌린다. `plan` 은 (켠 뒤 초, 할 일)."""
    t0, plan, cleaned = a.clock.t, sorted(plan, key=lambda p: p[0]), []

    def go(sec, wake=None):
        end = a.clock.t + sec
        while not (wake and wake.on):
            if plan and t0 + plan[0][0] <= end:
                at, do = plan.pop(0)
                a.clock.t = max(a.clock.t, t0 + at)
                do()
                continue
            a.clock.t = min(end, t0 + until)
            if a.clock.t >= t0 + until:
                a.alive = False
            return False
        return True

    class Wake:
        on = False

        def set(self):
            self.on = True

        def clear(self):
            self.on = False

        def wait(self, sec):
            return go(sec, self)

    a._newver_wake = Wake()
    monkeypatch.setattr(app_mod.time, "monotonic", lambda: a.clock.t)
    monkeypatch.setattr(app_mod.time, "sleep", go)
    monkeypatch.setattr(su, "cleanup", lambda: (cleaned.append(a.clock.t - t0), ([], []))[1])
    a._newver_watch()
    return [t - t0 for t in a.web.asks], cleaned


@pytest.mark.parametrize("press", ["update_now", "check_now"])
def test_press_right_after_start_asks_at_once(rig, monkeypatch, press):
    a, seen = rig, []
    a.web.ver = "0.69"                                           # 이미 최신
    asks, cleaned = watch(a, monkeypatch, 3600, (3, getattr(a, press)),
                          (4, lambda: seen.append((a._newver_ask, a._latest, a._latest_at))))
    assert asks == [3]                                           # 바로 묻고, 90초에 또 묻지 않는다
    assert seen == [(False, "0.69", 1_000_003.0)]                # 「확인 중」이 풀리고 결과가 있다
    assert cleaned == [nv.FIRST_WAIT]                            # 옛 폴더 정리는 그대로 90초 뒤 한 번


def test_first_ask_waits_when_nobody_presses(rig, monkeypatch):
    a = rig
    a.web.ver = "0.69"
    # 스위치를 켠 것은 확인을 누른 것이 아니다
    monkeypatch.setattr(app_mod, "save_state", lambda _s: None)
    asks, cleaned = watch(a, monkeypatch, 3600, (10, a.toggle_self_update), (20, a.toggle_self_update))
    assert asks == cleaned == [nv.FIRST_WAIT]


def test_mashing_right_after_start_keeps_floor(rig, monkeypatch):
    a = rig
    a.web.ver = "0.69"
    asks, _ = watch(a, monkeypatch, 3600, *((t, a.check_now) for t in range(1, 61)))
    assert asks[0] == 1 and len(asks) <= 4
    assert min(q - p for p, q in zip(asks, asks[1:])) >= nv.ASK_FLOOR
