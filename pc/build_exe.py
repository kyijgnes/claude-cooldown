r"""
배포용 exe 만들기
==================
    pip install pyinstaller
    python build_exe.py

결과: dist/클로드 쿨다운 v<버전>/클로드 쿨다운.exe  (파이썬이 없는 PC 에서도 더블클릭으로 실행)
      dist/claude-cooldown-v<버전>.zip            (릴리스에 올리는 것 — 위 폴더를 통째로 담은 것)

★ **onedir 다 — onefile 로 되돌리지 말 것**(2026-09-08). onefile 은 켤 때마다 `%TEMP%\_MEIxxxx` 에
자기 속을 풀어 놓고 거기서 도는데, 윈도우 **저장소 센스**(임시 파일 정리)가 **돌고 있는** exe 의
그 폴더를 비워 버린다. 그러면 인증서(`certifi\cacert.pem`)가 사라져 HTTPS 가 전부 막히고 위젯에
`Could not find a suitable TLS CA certificate bundle` 이 흐른다(마지막 값만 남고 조회가 안 된다).
onedir 은 exe 옆 `_internal\` 에서 그대로 돌아 임시 폴더가 없고, 켜는 것도 빠르다.

폴더 이름에 버전 번호가 붙는 까닭: 돌고 있는 버전의 `_internal\` 은 잠겨 있어 같은 폴더에 다시
못 짓는다. 버전마다 새 폴더에 지으면 옛 버전을 끄지 않고도 빌드가 되고, 새 exe 를 한 번 띄우면
자동 실행 바로가기가 새 폴더로 옮겨 앉는다(`repair_autostart`). 그 뒤 옛 폴더를 지운다.

받는 사람 조건은 하나 — **그 PC 에 Claude Code 가 깔려 있고 로그인돼 있어야 한다.**
앱은 그 PC 의 ~/.claude/.credentials.json 을 읽어 자기 사용량을 조회한다.
토큰은 밖으로 나가지 않는다.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cooldown_env  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
WIN = os.path.join(ROOT, "windows")
BUILTIN = os.path.join(ROOT, "builtin")  # 기본 캐릭터 그림 (builtin_pack.py 가 만들어 저장소에 넣어 둔 것)
TERMS = os.path.join(os.path.dirname(ROOT), "그림 이용 조건.md")  # 그 그림의 이용 조건. exe 옆에 같이 나간다
ICON = os.path.join(WIN, "앱아이콘.ico")
NAME = "클로드 쿨다운"
# ★★ **PC 버전은 한 곳에서만 적는다: `pc/version.txt`.** 릴리스 태그(v0.11)와 이 exe·zip 이름이 그걸 따른다.
#   폰 앱 버전은 `android/app/build.gradle.kts` 에 따로 있고 폰 앱이 바뀐 릴리스에서만 올린다(2026-12-27 에 나눔.
#   그 전에는 하나라서 PC 만 바뀐 릴리스에도 폰에 업데이트가 떴다). 빠뜨림 검사는 `cooldown_phonever.py`.
VERSION = os.path.join(ROOT, "version.txt")


def version() -> str:
    """`version.txt` 에 적힌 PC 버전 번호. 못 읽으면 이름에 번호를 안 붙인다(빌드는 계속)."""
    try:
        with open(VERSION, encoding="utf-8") as f:
            ver = f.read().strip()
        return ver if re.fullmatch(r"\d+(\.\d+)*", ver) else ""
    except OSError:
        return ""

# skins/__init__.py 가 importlib 로 불러오므로 PyInstaller 가 스스로 못 찾는다.
# 빼먹으면 exe 에 디자인이 하나도 안 들어가고 "쓸 수 있는 스킨이 없습니다" 로 죽는다.
HIDDEN = [
    "skins.base",
    "skins.card",
    "skins.arc",
    "skins.table",
    "skins.slim",
    "cooldown_core",  # 루트 모듈 (--paths 로 찾지만 명시해 확실히)
    "cooldown_env",  # 자식에게 줄 환경변수 (내 PyInstaller 자국 걷어내기)
    "cooldown_ping",  # 자동 핑(모닝 스타터) 로직
    "cooldown_login",  # 로그인 상태 확인·잇기
    "cooldown_remote",  # 클로드 코드 원격 대기 (claude rc 상주)
    "cooldown_cli",  # 클로드 코드(npm) 새 버전 받기
    "cooldown_api",  # API 키로 부른 것의 비용(다른 프로그램이 남긴 기록)
    "cooldown_stats",  # 사용량 기록·통계
    "cooldown_plan",  # 요금제가 바뀐 것 알아채기
    "cooldown_update",  # [업데이트 대기] 클로드 업데이트 감시
    "cooldown_leftover",  # [남은 식구] 강제 업데이트 뒤 안 켜지는 클로드 풀기
    "cooldown_reboot",  # 윈도우 업데이트 재시작 대기 감시
    "cooldown_newver",  # 쿨다운 자기 새 버전 알림
    "cooldown_selfupdate",  # 쿨다운 자기 새 버전 받아 옆에 풀고 바꿔 켜기
    "cooldown_job",  # 세션에서 띄워지면 클로드 데스크톱 job 밖으로 다시 뜨기
    "cooldown_pack_export",  # 폰팩 굽기 (쓸 때 import 하므로 명시)
    "cooldown_pack_sync",  # 폰팩을 내 비공개 저장소에 자동으로 올리기
    "cooldown_dino",  # 공룡 점프 규칙·그림표 (클로디를 아주 오래 꾹)
    "cooldown_dino_view",  # 공룡 점프 판 그리기
    "cooldown_main",  # 메인 화면(사용량 세부 + 모든 설정). 앱이 import 하지만 명시해 확실히
    "pystray._win32",
    "win32com.client",
]


def make_icon() -> None:
    """앱 아이콘. 위젯과 같은 모양 — 어두운 판에 초록·노랑 게이지 두 줄."""
    from PIL import Image, ImageDraw

    sizes = (16, 24, 32, 48, 64, 128, 256)
    base = 256
    img = Image.new("RGBA", (base, base), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, base - 8, base - 8), radius=52, fill="#15171c")

    left, right = 44, base - 44
    for y, ratio, color in ((96, 0.30, "#3fb950"), (160, 0.72, "#e3b341")):
        d.rounded_rectangle((left, y, right, y + 22), radius=11, fill="#2a3038")
        end = left + (right - left) * ratio
        d.rounded_rectangle((left, y, end, y + 22), radius=11, fill=color)

    img.save(ICON, sizes=[(s, s) for s in sizes])
    print(f"아이콘: {ICON}")


def build() -> int:
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onedir",             # ★ onefile 금지 — 맨 위 설명 참고 (저장소 센스가 임시 폴더를 비운다)
        "--windowed",           # 검은 콘솔 창 없이
        "--clean", "--noconfirm",
        "--name", NAME,
        "--icon", ICON,
        "--paths", ROOT,        # cooldown_core.py
        "--paths", WIN,         # skins 패키지
        os.path.join(WIN, "cooldown_app.py"),
    ]
    for mod in HIDDEN:
        cmd += ["--hidden-import", mod]
    cmd += ["--add-data", BUILTIN + os.pathsep + "builtin"]

    print("빌드 중… (처음이면 1~2분 걸린다)")
    # ★ 환경을 걷어내고 부른다. 오염된 셸에서 빌드하면(다른 PyInstaller 앱이 물려준
    #   `TCL_LIBRARY`) PyInstaller 가 `tkinter is not installed` 로 멈춘다(`cooldown_env`).
    return subprocess.call(cmd, cwd=ROOT, env=cooldown_env.clean_env())


def zip_dir(folder: str, out: str) -> None:
    """폴더를 통째로 zip 에 담는다(맨 위에 폴더 이름이 그대로 남게). 이름은 UTF-8 로 적어
    윈도우 탐색기가 한글 그대로 푼다."""
    top = os.path.basename(folder)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _dirs, files in os.walk(folder):
            for name in files:
                full = os.path.join(base, name)
                z.write(full, os.path.join(top, os.path.relpath(full, folder)))


def _names(got):
    """json 안의 글자 전부 (이름표까지)."""
    if isinstance(got, dict):
        for k, v in got.items():
            yield k
            yield from _names(v)
    elif isinstance(got, list):
        for v in got:
            yield from _names(v)
    elif isinstance(got, str):
        yield got


def data_wrong() -> list[str]:
    """기본 캐릭터 자료와 이용 조건에서 빠지거나 깨진 것. 하나라도 있으면 짓지 않는다
    (그대로 내보내면 팩이 없는 사람에게 클로디가 선다)."""
    import cooldown_fine
    import cooldown_pack as pack
    from PIL import Image

    root = BUILTIN
    bad = [] if os.path.isfile(TERMS) and os.path.getsize(TERMS) else [os.path.basename(TERMS)]
    home = os.path.join(root, pack.DEFAULT)
    if not os.path.isdir(home):
        return bad + [home]
    bad += [f"{m} 그림" for m in pack.MOTIONS if not pack.own(pack.DEFAULT, m, root)]
    for base, _dirs, names in os.walk(home):
        for name in names:
            path = os.path.join(base, name)
            try:
                if name.endswith(".json"):
                    with open(path, encoding="utf-8-sig") as f:
                        got = json.load(f)
                    # 적힌 그림이 옆에 다 있나
                    bad += [os.path.relpath(os.path.join(base, n), root) for n in set(_names(got))
                            if n.lower().endswith(pack.EXTS) and n not in names]
                else:
                    with Image.open(path) as im:
                        im.load()
            except (OSError, ValueError):
                bad.append(os.path.relpath(path, root))
    try:
        fine = cooldown_fine.load(pack.DEFAULT, root)
    except Exception:  # noqa: BLE001  깨진 자료는 무엇이든 '못 씀' 이다
        fine = None
    if fine is None or fine.model is None:
        bad.append(f"{pack.DETAIL} 모델")
    return bad


def zip_lacks(path: str) -> list[str]:
    """다 만든 zip 에 안 실린 자료 (크기까지 같아야 실린 것)."""
    with zipfile.ZipFile(path) as z:
        got = {i.filename.split("/", 1)[-1]: i.file_size for i in z.infolist()}
    want = {os.path.basename(TERMS): TERMS}
    for base, _dirs, names in os.walk(BUILTIN):
        for name in names:
            full = os.path.join(base, name)
            want["_internal/builtin/" + os.path.relpath(full, BUILTIN).replace(os.sep, "/")] = full
    return [k for k, full in want.items() if got.get(k) != os.path.getsize(full)]


def main() -> int:
    bad = data_wrong()
    if bad:
        print("빌드 안 함: 기본 캐릭터 자료나 이용 조건이 모자람: " + ", ".join(bad))
        print("  pc/builtin 은 builtin_pack.py 로 만들고, 이용 조건은 저장소 맨 위에 둔다.")
        return 1
    make_icon()
    code = build()
    if code != 0:
        print("빌드 실패")
        return code

    built = os.path.join(ROOT, "dist", NAME)  # PyInstaller 가 지은 폴더 (버전 번호 없음)
    ver = version()
    if not ver:
        print("! 버전 번호를 못 읽었다 (pc/version.txt)")
        print(f"완성: {built}  (버전 번호 없는 채로 둔다)")
        shutil.rmtree(os.path.join(ROOT, "build"), ignore_errors=True)
        return 0

    # **버전 번호 붙은 폴더**로 옮긴다 — 돌고 있는 옛 버전의 폴더와 안 겹치게(맨 위 설명).
    final = os.path.join(ROOT, "dist", f"{NAME} v{ver}")
    if os.path.isdir(final):
        try:
            shutil.rmtree(final)
        except PermissionError:
            print(f"! {os.path.basename(final)} 을 못 바꿨다: 지금 그 버전이 돌고 있다.")
            print("  트레이에서 끝내고 다시 돌릴 것.")
            shutil.rmtree(built, ignore_errors=True)
            return 1
    os.rename(built, final)
    # 새 버전 알림이 내 버전을 여기서 읽는다(`cooldown_newver.current`)
    with open(os.path.join(final, "version.txt"), "w", encoding="utf-8") as f:
        f.write(ver)
    shutil.copyfile(TERMS, os.path.join(final, os.path.basename(TERMS)))
    exe = os.path.join(final, f"{NAME}.exe")
    total = sum(
        os.path.getsize(os.path.join(b, f)) for b, _d, fs in os.walk(final) for f in fs
    ) / 1024 / 1024
    print(f"\n완성: {exe}  (폴더 {total:.1f} MB)")

    # 릴리스에 올리는 것은 이 zip 이다(이름이 곧 버전 번호). 폴더째 담는다.
    named = os.path.join(ROOT, "dist", f"claude-cooldown-v{ver}.zip")
    zip_dir(final, named)
    print(f"릴리스용: {named}  ({os.path.getsize(named) / 1024 / 1024:.1f} MB)")
    lacks = zip_lacks(named)
    if lacks:
        os.remove(named)
        print("빌드 실패: zip 에 안 실린 것: " + ", ".join(lacks))
        return 1
    print("받는 사람은 zip 을 풀고 안의 exe 를 더블클릭한다. 파이썬은 필요 없다.")
    print("★ 새 exe 를 한 번 띄워야 자동 실행 바로가기가 이 폴더로 옮겨 앉는다.")
    shutil.rmtree(os.path.join(ROOT, "build"), ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
