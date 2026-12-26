"""릴리스 워크플로의 공개 걸음(`release` 작업)을 가짜 gh 로 돌린다: APK 와 exe zip 이 둘 다 붙은 뒤에만 공개."""

import os
import re
import subprocess
import textwrap

import pytest

from test_release_retry import BASH, YML

TAG = "v9.9"
APK, ZIP = "claude-cooldown-v9.7.apk", f"claude-cooldown-{TAG}.zip"
GH = r'''#!/bin/bash
echo "$*" >> calls
cmd="$2"; shift 2
case "$cmd" in
  view) [ -f rel ] || { echo "release not found" >&2; exit 1; }
        case "$*" in *assets*) cat assets 2>/dev/null;; *) cat rel;; esac; exit 0;;
  create) [ -f rel ] && exit 1; echo draft > rel;;
  upload) [ -f fail_upload ] && { rm fail_upload; echo "${2#files/}" > assets; exit 1; }
          shift; : > assets; for f in "$@"; do case "$f" in files/*) [ -f lose_zip ] && [[ "$f" == *.zip ]] || echo "${f#files/}" >> assets;; esac; done;;
  edit) cp assets seen_at_publish; echo public > rel;;
esac
'''


def _script():
    text = open(YML, encoding="utf-8").read()
    step = text[text.index("- name: 둘 다 붙이고 공개"):]
    return textwrap.dedent(step[step.index("run: |") + len("run: |\n"):])


def _run(d):
    (d / "step.sh").write_text('gh() { bash ./gh "$@"; }\n' + _script(), encoding="utf-8", newline="\n")
    (d / "gh").write_text(GH, encoding="utf-8", newline="\n")
    got = subprocess.run([BASH, "-e", "step.sh"], cwd=d, env={**os.environ, "TAG": TAG, "APK": APK},
                         stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    return got.returncode


def _state(d):
    return (d / "rel").read_text().strip() if (d / "rel").exists() else ""


@pytest.fixture
def box(tmp_path):
    if BASH is None:
        pytest.skip("Git Bash 없음")
    (tmp_path / "files").mkdir()
    for n in (APK, ZIP):
        (tmp_path / "files" / n).write_text("x")
    return tmp_path


def test_publishes_after_both_are_attached(box):
    assert _run(box) == 0 and _state(box) == "public"
    assert (box / "seen_at_publish").read_text().split() == [APK, ZIP]
    calls = (box / "calls").read_text().splitlines()
    kinds = [c.split()[1] for c in calls]
    assert kinds == ["view", "create", "upload", "view", "edit"]
    assert "--draft" in calls[1] and calls[1].endswith("--notes ")          # 초안으로, 노트는 빈 채
    assert "notes" not in calls[-1] and "--draft=false" in calls[-1]


@pytest.mark.parametrize("gone", [APK, ZIP])
def test_missing_file_is_never_published(box, gone):
    (box / "files" / gone).unlink()
    assert _run(box) != 0 and _state(box) == ""


def test_upload_failure_stays_draft_and_rerun_continues(box):
    (box / "fail_upload").write_text("")
    assert _run(box) != 0 and _state(box) == "draft"
    assert _run(box) == 0 and _state(box) == "public"                       # 만들어 둔 초안에 이어 붙인다
    assert sum(" create " in f" {c} " for c in (box / "calls").read_text().splitlines()) == 1


def test_lost_asset_stays_draft(box):
    (box / "lose_zip").write_text("")
    assert _run(box) != 0 and _state(box) == "draft"


def test_only_the_last_job_touches_the_release():
    text = open(YML, encoding="utf-8").read()
    build, last = text.split("\n  release:\n")
    assert "contents: write" not in build and set(re.findall(r"gh release (\w+)", build)) == {"download"} and "action-gh-release" not in text
    assert re.search(r"needs: \[apk, exe\]", last) and "refs/tags/" in last
    assert "--generate-notes" not in _script()
