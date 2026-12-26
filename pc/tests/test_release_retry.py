"""릴리스 워크플로의 「빌드」 걸음(`.github/workflows/android.yml`)을 가짜 gradlew 로 돌린다.

부품 내려받기 실패(429 등)일 때만 60·120·240초 사이를 두고 다시 하고, 컴파일·lint 오류는 바로 실패한다.
`sleep` 은 가짜라 기다리지 않는다. Git Bash 가 없으면 건너뛴다."""

import os
import re
import shutil
import subprocess
import textwrap

import pytest

YML = os.path.join(os.path.dirname(__file__), "..", "..", ".github", "workflows", "android.yml")
NET = ("> Could not resolve all files for configuration ':app:x'.\n"
       "   > Could not GET 'https://repo.maven.apache.org/maven2/a.jar'. "
       "Received status code 429 from server: Too Many Requests\nBUILD FAILED in 2m 11s")
TIMEOUT = "> Could not GET 'https://dl.google.com/a.pom'.\n  > Read timed out\nBUILD FAILED"
WRAPPER = 'Exception in thread "main" java.io.IOException: Server returned HTTP response code: 503 for URL: https://x'
COMPILE = ("> Task :app:compileReleaseKotlin FAILED\ne: file:///a/B.kt:3:1 Unresolved reference 'x'.\n"
           "> Compilation error. See log for more details\nBUILD FAILED")
LINT = "> Task :app:lintRelease FAILED\nLint found errors in the project; aborting build.\nBUILD FAILED"
MISSING = "> Could not find org.x:y:9.9.\nBUILD FAILED"          # 없는 부품: 다시 해도 안 된다
OK = "BUILD SUCCESSFUL in 2m"


def _bash():
    git = shutil.which("git")
    if os.name != "nt":
        return shutil.which("bash")
    here = os.path.dirname(os.path.dirname(git)) if git else ""   # WSL 의 bash 말고 Git Bash
    for d in (here, os.path.dirname(here)):
        p = os.path.join(d, "bin", "bash.exe")
        if os.path.isfile(p):
            return p
    return None


BASH = _bash()


def _script():
    text = open(YML, encoding="utf-8").read()
    step = text[text.index("- name: 빌드"):text.index("- name: 이름 붙이기")]
    return textwrap.dedent(step[step.index("run: |") + len("run: |\n"):]).rstrip() + "\n"


@pytest.mark.skipif(BASH is None, reason="Git Bash 없음")
@pytest.mark.parametrize("outs, code, waits", [
    ([OK], 0, []),
    ([NET, OK], 0, [60]),
    ([TIMEOUT, WRAPPER, NET, OK], 0, [60, 120, 240]),
    ([NET] * 4, 1, [60, 120, 240]),
    ([COMPILE], 1, []),
    ([LINT], 1, []),
    ([MISSING], 1, []),
    ([NET, COMPILE], 1, [60]),
    ([NET + "\n" + COMPILE], 1, []),                               # 둘 다 났으면 코드부터 고친다
])
def test_build_step_retries_only_downloads(tmp_path, outs, code, waits):
    for i, o in enumerate(outs):
        (tmp_path / f"out{i}").write_text(o + "\n", encoding="utf-8", newline="\n")
    (tmp_path / "gradlew").write_text(
        "#!/bin/bash\nn=$(cat n 2>/dev/null || echo 0)\necho $((n+1)) > n\n"
        'echo "$@" > args\ncat "out$n" >&2\ngrep -q "BUILD SUCCESSFUL" "out$n"\n', encoding="utf-8", newline="\n")
    script = 'sleep() { echo "$1" >> slept; }\n' + _script()
    (tmp_path / "step.sh").write_text(script, encoding="utf-8", newline="\n")
    env = {**os.environ, "RUNNER_TEMP": ".", "COOLDOWN_KEYSTORE_PASSWORD": "hush-hush"}
    got = subprocess.run([BASH, "-e", "step.sh"], cwd=tmp_path, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    log = got.stdout.decode("utf-8", "replace") + got.stderr.decode("utf-8", "replace")
    assert got.returncode == code, log
    slept = tmp_path / "slept"
    assert ([int(v) for v in slept.read_text().split()] if slept.exists() else []) == waits
    assert int((tmp_path / "n").read_text()) == len(outs)
    assert (tmp_path / "args").read_text().split() == ["assembleRelease", "lintRelease", "--console=plain"]
    assert "hush-hush" not in log


def test_other_steps_untouched():
    text = open(YML, encoding="utf-8").read()
    names = re.findall(r"- name: (.+)", text[:text.index("  exe:")])
    assert names == ["폰 버전 확인", "서명 키 확인", "앞 릴리스의 APK 찾기", "빌드", "이름 붙이기", "서명 지문 남기기"]
    assert "set -x" not in text and "secrets." not in _script()
