"""PC 버전과 폰 버전 나누기: 폰 버전 빠뜨림 검사(가짜 저장소) · 앞 릴리스 APK 다시 쓰기(가짜 gh) · PC 새 버전 찾기(가짜 응답)."""

import os
import re
import subprocess
import sys
import textwrap
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import build_exe  # noqa: E402
import cooldown_newver as nv  # noqa: E402
import cooldown_phonever as pv  # noqa: E402
from test_release_retry import BASH, YML  # noqa: E402

APP = "android/app/src/main/java/A.kt"
GRADLE = """dependencies {{
    // {note}
    versionCode = {code}
    versionName = "{name}"
    implementation("work:{lib}")
    testImplementation("junit:{junit}")
}}
"""


class Repo:
    def __init__(self, root):
        self.root = str(root)
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.put(APP, "one")
        self.phone(83, "0.83")
        self.release("v0.83")

    def git(self, *args):
        subprocess.run(["git", "-c", "commit.gpgsign=false", *args], cwd=self.root, check=True,
                       stdin=subprocess.DEVNULL, capture_output=True)

    def put(self, path, text):
        p = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def phone(self, code, name, note="n", lib="1", junit="1"):
        self.put(pv.GRADLE, GRADLE.format(code=code, name=name, note=note, lib=lib, junit=junit))

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "x")

    def release(self, tag):
        self.commit()
        self.git("tag", "-a", tag, "-m", "")

    def bad(self):
        return pv.check(self.root)[1]


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path)


def test_pc_only_release_keeps_phone_version(repo):
    repo.put("pc/version.txt", "0.84")
    repo.release("v0.84")
    assert pv.check(repo.root) == ("0.83", "")


def test_app_change_needs_new_version(repo):
    repo.put(APP, "two")
    assert "그대로다" in repo.bad() and APP in repo.bad()                    # 커밋 전에도 잡는다
    repo.release("v0.84")
    assert "그대로다" in repo.bad()                                          # 태그를 민 뒤(워크플로)
    repo.release("v0.85")
    assert "v0.83 뒤로" in repo.bad()                                        # 다음 태그로 넘어가도 못 빠져나간다
    repo.phone(86, "0.86")
    assert pv.check(repo.root) == ("0.86", "")
    repo.release("v0.86")
    assert repo.bad() == ""
    repo.release("v0.87")
    assert repo.bad() == ""


@pytest.mark.parametrize("path", ["android/app/src/test/java/ATest.kt", "android/build.ps1", "android/art/x.py"])
def test_tests_and_tools_do_not_count(repo, path):
    repo.put(path, "x")
    repo.commit()
    assert repo.bad() == ""


def test_new_and_deleted_and_korean_files_count(repo):
    repo.put("android/app/src/main/res/그림.xml", "x")
    repo.commit()
    assert "그림.xml" in repo.bad()
    repo.git("rm", "-q", APP)
    repo.commit()
    assert APP in repo.bad()


def test_gradle_lines(repo):
    repo.phone(83, "0.83", note="other", junit="2")
    assert repo.bad() == ""                                                  # 주석·시험 부품
    repo.phone(83, "0.83", lib="2")
    assert pv.GRADLE in repo.bad()                                           # 앱에 드는 부품


@pytest.mark.parametrize("code, name", [(84, "0.83"), (83, "0.84"), (82, "0.84"), (84, "0.9")])
def test_both_numbers_must_rise(repo, code, name):
    repo.phone(code, name)
    assert "높지 않다" in repo.bad()                                         # 0.9 는 0.83 보다 낮다


def test_no_tags_or_shallow_copy_is_an_error(repo, tmp_path_factory):
    repo.release("v0.84")
    copy = tmp_path_factory.mktemp("shallow") / "c"
    repo.git("clone", "-q", "--depth", "1", "file://" + repo.root.replace("\\", "/"), str(copy))
    assert "태그가 없다" in pv.check(str(copy))[1]
    repo.git("tag", "-d", "v0.83", "v0.84")
    assert "태그가 없다" in repo.bad()


def _step(name, end):
    text = open(YML, encoding="utf-8").read()
    step = text[text.index(f"- name: {name}"):]
    step = step[:step.index(end)]
    return textwrap.dedent(step[step.index("run: |") + len("run: |\n"):])


@pytest.mark.skipif(BASH is None, reason="Git Bash 없음")
@pytest.mark.parametrize("has, found", [("full", True), ("none", False), ("empty", False)])
def test_same_phone_version_reuses_last_apk(tmp_path, has, found):
    apk = "claude-cooldown-v0.84.apk"
    gh = {"full": f"echo apk > {apk}", "none": "echo 'no assets match' >&2; return 1", "empty": f": > {apk}"}[has]
    script = f'gh() {{ echo "$*" > calls; {gh}; }}\n' + _step("앞 릴리스의 APK 찾기", "\n      - uses:")
    (tmp_path / "s.sh").write_text(script, encoding="utf-8", newline="\n")
    (tmp_path / "out").write_text("")
    r = subprocess.run([BASH, "-e", "s.sh"], cwd=tmp_path, env={**os.environ, "APK": apk, "GITHUB_OUTPUT": "out"},
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    assert r.returncode == 0
    assert ((tmp_path / "out").read_text().strip() == "found=true") is found and (tmp_path / apk).exists() is found
    assert (tmp_path / "calls").read_text().split() == ["release", "download", "--pattern", apk, "--dir", ".", "--clobber"]


def test_workflow_builds_only_when_not_reused():
    text = open(YML, encoding="utf-8").read()
    apk = text[:text.index("\n  exe:")]
    skip = "if: steps.prev.outputs.found != 'true'"
    assert apk.count(skip) == 4                                              # java · gradle · 빌드 · 이름 붙이기
    for step in ("서명 키 확인", "서명 지문 남기기"):                           # 다시 쓰는 APK 도 서명은 본다
        assert skip not in apk[apk.index(f"- name: {step}"):].split("\n      - ")[0]
    assert "fetch-depth: 0" in apk and "GITHUB_REF_NAME" not in apk


def test_check_output_names_the_apk(repo, tmp_path, monkeypatch, capsys):
    out = tmp_path / "gh_out"
    monkeypatch.setattr(pv, "check", lambda: ("0.84", ""))
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    assert pv.main() == 0 and out.read_text() == "name=claude-cooldown-v0.84.apk\n"
    monkeypatch.setattr(pv, "check", lambda: ("0.84", "틀림"))
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert pv.main() == 1 and "::error::틀림" in capsys.readouterr().out


def test_pc_version_has_one_place():
    ver = open(os.path.join(os.path.dirname(HERE), "version.txt"), encoding="utf-8").read().strip()
    assert re.fullmatch(r"\d+(\.\d+)+", ver) and nv.current() == build_exe.version() == ver


@pytest.mark.parametrize("phone", ["0.84", "0.86"])                          # PC 만 바뀜 · 폰도 바뀜
def test_pc_widget_follows_the_tag(monkeypatch, phone):
    names = [f"claude-cooldown-v{phone}.apk", "claude-cooldown-v0.86.zip"]
    body = {"tag_name": "v0.86", "assets": [{"name": n, "browser_download_url": "https://x/" + n} for n in names]}
    monkeypatch.setattr(nv.requests, "get", lambda *_a, **_k: types.SimpleNamespace(status_code=200, json=lambda: body))
    monkeypatch.setattr(nv, "current", lambda: "0.85")
    assert nv.check() == "0.86" and nv.release().url == "https://x/claude-cooldown-v0.86.zip"
    monkeypatch.setattr(nv, "current", lambda: "0.86")
    assert nv.check() is None
