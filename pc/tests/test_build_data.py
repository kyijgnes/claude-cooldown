"""배포 빌드: 기본 캐릭터 자료나 이용 조건이 빠지면 짓지 않고, 다 지은 zip 에도 실렸는지 본다."""
import os
import re
import shutil
import zipfile

import pytest

import build_exe
import cooldown_pack as pack

HOME = os.path.join("builtin", pack.DEFAULT)


@pytest.fixture
def data(tmp_path, monkeypatch):
    """진짜 자료의 사본. 여기서 하나씩 빼 본다."""
    root = str(tmp_path / "builtin")
    shutil.copytree(build_exe.BUILTIN, root)
    terms = str(tmp_path / os.path.basename(build_exe.TERMS))
    shutil.copyfile(build_exe.TERMS, terms)
    monkeypatch.setattr(build_exe, "BUILTIN", root)
    monkeypatch.setattr(build_exe, "TERMS", terms)
    return tmp_path


def test_repo_has_everything():
    assert build_exe.data_wrong() == []


@pytest.mark.parametrize("gone", ["builtin", HOME, os.path.join(HOME, "서기"), os.path.join(HOME, "잠", "잠.webp"),
                                  os.path.join(HOME, "세부", "모델.json"), os.path.join(HOME, "세부", "움직임.json"),
                                  os.path.join(HOME, "세부", "꼬리.webp"), os.path.basename(build_exe.TERMS)])
def test_missing_part_is_told(data, gone):
    path = data / gone
    shutil.rmtree(path) if path.is_dir() else path.unlink()
    assert build_exe.data_wrong()


@pytest.mark.parametrize("name", ["세부/모델.json", "세부/몸.webp", "잠/움직임.json", "걷기/걷기.webp"])
def test_cut_file_is_told(data, name):
    path = data / HOME / name
    path.write_bytes(path.read_bytes()[:path.stat().st_size // 2])
    assert build_exe.data_wrong()


def test_no_build_without_data(data, monkeypatch, capsys):
    """자료가 없으면 PyInstaller 를 부르지도 않고 실패로 끝난다 (태그 빌드도 여기서 멈춘다)."""
    shutil.rmtree(data / "builtin")
    monkeypatch.setattr(build_exe, "build", lambda: pytest.fail("지으면 안 됨"))
    monkeypatch.setattr(build_exe, "make_icon", lambda: pytest.fail("지으면 안 됨"))
    assert build_exe.main() == 1 and pack.DEFAULT in capsys.readouterr().out


def _built(data):
    top = data / "나온 것" / "클로드 쿨다운 v9.9"
    shutil.copytree(build_exe.BUILTIN, top / "_internal" / "builtin")
    shutil.copy(build_exe.TERMS, top)
    return top


def test_zip_is_checked(data):
    top, out = _built(data), str(data / "a.zip")
    build_exe.zip_dir(str(top), out)
    assert build_exe.zip_lacks(out) == []
    os.remove(top / os.path.basename(build_exe.TERMS))
    os.remove(top / "_internal" / HOME / "세부" / "몸.webp")
    build_exe.zip_dir(str(top), out)
    assert sorted(build_exe.zip_lacks(out)) == sorted([os.path.basename(build_exe.TERMS), f"_internal/builtin/{pack.DEFAULT}/세부/몸.webp"])


def test_whole_build_step(data, monkeypatch):
    """PyInstaller 자리만 가짜로 두고 끝까지: 조건이 exe 옆에 놓이고, 자료가 안 실린 zip 은 안 남는다."""
    monkeypatch.setattr(build_exe, "ROOT", str(data))
    monkeypatch.setattr(build_exe, "make_icon", lambda: None)
    monkeypatch.setattr(build_exe, "version", lambda: "9.9")
    with_data = True

    def fake():
        inside = data / "dist" / build_exe.NAME / "_internal"
        inside.mkdir(parents=True)
        if with_data:
            shutil.copytree(build_exe.BUILTIN, inside / "builtin")
        return 0
    monkeypatch.setattr(build_exe, "build", fake)
    named = data / "dist" / "claude-cooldown-v9.9.zip"
    assert build_exe.main() == 0
    with zipfile.ZipFile(named) as z:
        assert f"{build_exe.NAME} v9.9/{os.path.basename(build_exe.TERMS)}" in z.namelist()
    with_data = False
    assert build_exe.main() == 1 and not named.exists()


def test_terms_say_what_was_agreed():
    text = open(build_exe.TERMS, encoding="utf-8").read()
    assert text.count("m4thmetry") == 4 and "____" not in text
    assert "출처를 밝히고 돈을 받지 않는 범위에서" in text and "fan art" in text
    assert not re.search(r"[\w.]+@[\w]+\.\w+|[—–]", text)
