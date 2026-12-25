"""
클로드 쿨다운: 요금제가 바뀐 것 알아채기 (순수 로직)
====================================================
한도는 늘 퍼센트로 오므로, 요금제를 올리면 같은 60% 가 전보다 훨씬 많은 양이 된다.
여기서는 지금 요금제와 바뀌기 전 요금제, 바뀐 때를 알아내 **전 요금제 기준 퍼센트**로 바꿀
배수(`Plan.ratio`)를 준다. 안 올렸거나 요금제를 모르면 `Plan` 이 없고(None) 화면은 그대로다.

배수의 근거는 공식 안내의 주간 사용량이다 (2026-12-25 확인):
    맥스 = 프로의 5배      support.claude.com/en/articles/11049741-what-is-the-max-plan
    울트라 = 프로의 10배   support.claude.com/en/articles/17728952-what-is-the-ultra-plan

★ 울트라는 옛 `Max 20x` 의 새 이름이다(2026-10-30). 그래서 등급 이름 `default_claude_max_20x` 는
  낡은 값이 아니라 **울트라의 값**이고, `Max 20x` 에서 이름만 바뀐 사람은 올린 것이 아니다.

읽는 곳: `~/.claude.json` 의 `oauthAccount`(요금제 이름·등급), 없으면 자격 파일의 등급.
토큰·이메일은 읽지 않고, 계정이 바뀌었는지만 보려고 계정 번호의 짧은 해시를 적어 둔다.
"""

from __future__ import annotations

import glob
import hashlib
import json
import os
import time
from dataclasses import dataclass

from cooldown_core import claude_dir

WEEKLY = {"pro": 1, "max": 5, "ultra": 10}  # 주간 사용량 (프로 = 1)
NAMES = {"pro": "프로", "max": "맥스", "ultra": "울트라"}
TIERS = {"default_claude_max_5x": "max", "default_claude_max_20x": "ultra"}
SEEN_EVERY = 6 * 3600  # 마지막으로 본 때를 이 간격(초)으로만 새로 적는다
NEAR_ZERO = 5.0  # 요금제가 바뀌면 주간이 0% 부터 다시 센다. 다음 조회까지 조금 쓴 것은 봐준다


@dataclass(frozen=True)
class Plan:
    """올린 요금제 하나. 화면은 이 값이 있을 때만 전 요금제 기준을 함께 보여 준다."""

    now: str  # 지금 요금제 이름
    base: str  # 올리기 전 요금제 이름
    ratio: float  # 지금 한도 ÷ 전 한도 (늘 1 보다 크다)
    since: int  # 바뀐 때 (epoch 초)

    @property
    def cut(self) -> float:
        """전 요금제 한도가 지금 게이지의 몇 % 자리인가."""
        return 100 / self.ratio

    def text(self, pct: float | None) -> str:
        """`맥스 194%`. 값이 없으면 빈 문자열."""
        return "" if pct is None else f"{self.base} {pct * self.ratio:.0f}%"

    @property
    def longest(self) -> str:
        return self.text(100.0)


# ---------------------------------------------------------------- 읽기


def _key(name, kind, tier) -> str | None:
    """요금제 이름·종류·등급 → `pro`/`max`/`ultra`. 모르거나 팀 계정이면 None."""
    kind = str(kind or "").removeprefix("claude_")
    if kind not in ("pro", "max"):
        return None
    word = str(name or "").strip().lower()
    if word == "ultra":
        return "ultra"
    return "pro" if kind == "pro" else TIERS.get(str(tier or ""))


def _load(path: str) -> dict:
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _account(path: str) -> tuple[str | None, str | None]:
    """(요금제, 계정 해시)."""
    a = _load(path).get("oauthAccount")
    if not isinstance(a, dict):
        return None, None
    uid = a.get("accountUuid")
    who = hashlib.sha256(str(uid).encode()).hexdigest()[:12] if uid else None
    return _key(a.get("planDisplayName"), a.get("organizationType"),
                a.get("organizationRateLimitTier")), who


def _home() -> str:
    """`.claude.json` 이 있는 폴더. 로그인 폴더를 따로 정했으면 그 안이다."""
    folder = claude_dir()
    default = os.path.join(os.path.expanduser("~"), ".claude")
    return os.path.dirname(default) if os.path.normcase(folder) == os.path.normcase(default) else folder


def read(home: str | None = None, folder: str | None = None) -> tuple[str | None, str | None]:
    """지금 (요금제, 계정 해시). 못 읽으면 (None, None)."""
    key, who = _account(os.path.join(home or _home(), ".claude.json"))
    if key is None and who is None:
        o = _load(os.path.join(folder or claude_dir(), ".credentials.json")).get("claudeAiOauth")
        if isinstance(o, dict):
            key = _key(None, o.get("subscriptionType"), o.get("rateLimitTier"))
    return key, who


def past(home: str | None = None, folder: str | None = None) -> list[tuple[float, str, str]]:
    """클로드 코드가 남긴 옛 `.claude.json` 사본들의 (때, 요금제, 계정 해시). 오래된 것이 앞.
    위젯이 요금제를 적기 시작하기 전에 올린 사람의 전 요금제는 여기서만 알 수 있다."""
    out = []
    for path in (glob.glob(os.path.join(glob.escape(home or _home()), ".claude.json.*"))
                 + glob.glob(os.path.join(glob.escape(folder or claude_dir()), "backups", ".claude.json*"))):
        key, who = _account(path)
        if key and who:
            try:
                out.append((os.path.getmtime(path), key, who))
            except OSError:
                pass
    return sorted(out)


# ---------------------------------------------------------------- 판정


def changed_at(samples, lo: float, hi: float) -> int:
    """`lo` 와 `hi` 사이에서 요금제가 바뀐 때. `samples` 는 `cooldown_stats.read_samples` 의 기록.

    요금제를 올리면 초기화 시각은 그대로인데 주간이 0% 로 떨어진다(2026-12-20 실측).
    ★ 같은 모양이 올리지 않아도 생긴다(12-25 실측). 그래서 5시간 한도가 사라진 때(울트라 확인)가
      있으면 그 앞만 보고, 그 가운데 마지막 것을 고른다. 흔적이 없으면 한도가 사라진 때, 그것도
      없으면 `hi`(처음 알아챈 때)다.
    """
    prev, drop = None, None
    for s in samples:
        at = s.at.timestamp()
        if at > hi:
            break
        if prev is not None and at > lo:
            if prev.five is not None and s.five is None and s.week is not None:
                return int(drop or at)
            if (s.week is not None and prev.week is not None and s.week_reset is not None
                    and s.week_reset == prev.week_reset and s.week <= NEAR_ZERO < prev.week):
                drop = at
        if s.week is not None:
            prev = s
    return int(drop or hi)


def update(saved, key: str | None, who: str | None, old=(), samples=lambda: (), now: float | None = None):
    """적어 둔 것(`saved`)에 지금 읽은 요금제를 잇는다. 설정 파일에 그대로 넣을 dict 를 돌려준다.

    못 읽었으면 적어 둔 것을 그대로 둔다. 계정이 바뀌었으면 처음부터 다시 본다.
    `old` 는 `past()`, `samples` 는 기록을 읽는 함수(바뀐 때를 셈할 때만 부른다).
    """
    now = time.time() if now is None else now
    saved = saved if isinstance(saved, dict) and saved.get("now") in WEEKLY else None
    if key is None:
        return saved
    if saved is not None and who and saved.get("who") and who != saved["who"]:
        saved = None
    if saved is None:
        # 처음 적는다: 옛 사본에 다른 요금제가 있었나 (가장 나중 것)
        was = [(at, k) for at, k, w in old if w == who and at < now and k != key]
        saved = {"now": was[-1][1], "seen": was[-1][0]} if was else {"now": key}
    if key == saved["now"] and saved.get("who") and now - float(saved.get("seen") or 0) < SEEN_EVERY:
        return saved  # 달라진 것이 없다. 설정 파일을 5분마다 다시 쓰지 않게 그대로 둔다
    out = {**saved, "now": key, "seen": int(now), "who": who or saved.get("who")}
    if key != saved["now"]:
        for k in ("base", "since"):
            out.pop(k, None)
        if WEEKLY[key] > WEEKLY[saved["now"]]:
            out["base"] = saved["now"]
            out["since"] = changed_at(samples(), float(saved.get("seen") or 0), now)
    return out


def plan(saved) -> Plan | None:
    """적어 둔 것 → 화면이 쓸 값. 올린 적이 없으면 None."""
    if not isinstance(saved, dict):
        return None
    now, base, since = saved.get("now"), saved.get("base"), saved.get("since")
    if now not in WEEKLY or base not in WEEKLY or not isinstance(since, (int, float)):
        return None
    ratio = WEEKLY[now] / WEEKLY[base]
    return Plan(NAMES[now], NAMES[base], ratio, int(since)) if ratio > 1 else None


if __name__ == "__main__":
    import cooldown_stats

    _s = update(None, *read(), old=past(), samples=cooldown_stats.read_samples)
    _p = plan(_s)
    if _p is None:
        print(f"지금 요금제 {NAMES.get((_s or {}).get('now'), '모름')} · 올린 기록 없음")
    else:
        print(f"{_p.base} → {_p.now} · {time.strftime('%Y-%m-%d %H:%M', time.localtime(_p.since))} · "
              f"주간 {_p.ratio:g}배")
