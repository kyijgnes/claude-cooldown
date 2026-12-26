"""
폰 앱 버전 빠뜨림 검사 (릴리스하기 전에 한 번, 워크플로가 또 한 번)
================================================================
PC 버전(`pc/version.txt`)은 릴리스마다 올리고, 폰 앱 버전(`android/app/build.gradle.kts`)은
**폰 앱이 바뀐 릴리스에서만** 올린다. 폰은 릴리스에 붙은 APK 이름의 버전으로 새 버전인지 안다.
그래서 폰 앱을 고치고 버전을 안 올리면 폰에 아무 알림도 안 뜬다. 그것을 여기서 막는다.

    python pc/cooldown_phonever.py

- 대조하는 앞 버전은 바로 앞 태그가 아니라 **지금 폰 버전이 처음 실린 태그**다. 검사에 걸린 태그를
  건너뛰고 다음 태그를 밀어도 빠져나가지 못한다.
- 안 치는 것: 버전 두 줄 · 주석 · 시험(`src/test`, testImplementation) · 그림 만드는 도구 · 빌드 도구.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRADLE = "android/app/build.gradle.kts"
# APK 속이 안 바뀌는 자리. 여기 없는 `android/` 파일은 모두 폰 앱으로 친다(새 폴더를 놓치지 않게).
NOT_APP = ("android/app/src/test/", "android/art/", "android/build.ps1", "android/gradlew", "android/gradle/wrapper/")


def _git(root: str, *args: str) -> str | None:
    r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=root, stdin=subprocess.DEVNULL, capture_output=True)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def _key(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v))


def read(gradle: str) -> tuple[int, str] | None:
    """gradle 본문 → (versionCode, versionName)."""
    code = re.search(r"^\s*versionCode\s*=\s*(\d+)", gradle, re.M)
    name = re.search(r'^\s*versionName\s*=\s*"(\d+(?:\.\d+)*)"', gradle, re.M)
    return (int(code[1]), name[1]) if code and name else None


def _build_lines(gradle: str) -> list[str]:
    """APK 에 영향을 줄 수 있는 줄만."""
    out = []
    for line in gradle.splitlines():
        s = line.strip()
        if s and not s.startswith(("//", "testImplementation")) and not re.match(r"version(Code|Name)\s*=", s):
            out.append(s)
    return out


def changed(root: str, base: str) -> list[str] | None:
    """`base` 뒤로 바뀐 폰 앱 파일. git 이 답을 안 주면 None."""
    names = _git(root, "diff", "--name-only", "--no-renames", base, "--", "android")
    if names is None:
        return None
    out = []
    for f in names.splitlines():
        if f.startswith(NOT_APP):
            continue
        if f == GRADLE:
            with open(os.path.join(root, GRADLE), encoding="utf-8") as now:
                if _build_lines(now.read()) == _build_lines(_git(root, "show", f"{base}:{GRADLE}") or ""):
                    continue
        out.append(f)
    return out


def check(root: str = ROOT) -> tuple[str, str]:
    """(폰 앱 버전, 잘못된 것). 괜찮으면 둘째가 빈 문자열."""
    with open(os.path.join(root, GRADLE), encoding="utf-8") as f:
        now = read(f.read())
    if now is None:
        return "", f"{GRADLE} 에서 versionCode · versionName 을 못 읽었다."
    code, name = now
    tags = (_git(root, "tag", "--merged", "HEAD", "--list", "v*", "--sort=-version:refname") or "").split()
    if not tags or (_git(root, "rev-parse", "--is-shallow-repository") or "").strip() == "true":
        return name, "앞 릴리스 태그가 없다. git fetch --tags 뒤에 다시 돌린다."
    base = ""
    for t in tags:                                                           # 새 것부터
        was = read(_git(root, "show", f"{t}:{GRADLE}") or "")
        if was is None:
            continue
        if was == now:
            base = t
        elif was[0] >= code or _key(was[1]) >= _key(name):
            return name, (f"폰 앱 버전 {name}({code}) 이 {t} 의 {was[1]}({was[0]}) 보다 높지 않다. "
                          "versionCode 와 versionName 을 둘 다 올린다.")
        else:
            break
    if not base:
        return name, ""                                                      # 이번에 올린 버전
    files = changed(root, base)
    if files is None:
        return name, f"{base} 와 대조하지 못했다."
    if files:
        more = f" 외 {len(files) - 5}개" if len(files) > 5 else ""
        return name, (f"폰 앱이 {base} 뒤로 바뀌었는데 폰 버전이 {name}({code}) 그대로다. "
                      f"{GRADLE} 의 versionCode · versionName 을 올린다. 바뀐 파일: {', '.join(files[:5])}{more}")
    return name, ""


def main() -> int:
    name, bad = check()
    if bad:
        print(("::error::" if os.environ.get("GITHUB_ACTIONS") else "! ") + bad)
        return 1
    print(f"폰 앱 버전 {name}: 이상 없음")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"name=claude-cooldown-v{name}.apk\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
