"""
폰팩 자동 보내기: 바 캐릭터 그림이 바뀌면 폰팩을 구워 **내 비공개 저장소**의 릴리스 첨부로 올린다. Tk 없음.

폰 앱(`android/.../update/PackSync.kt`)은 하루 한 번 표시만 읽고, 바뀌었을 때만 와이파이에서 받는다.
기본은 꺼짐이다. 저장소 이름(`phone_pack_repo`)을 정해 켠 PC 만 올린다. 저장소 이름은 코드에 안 적는다.

저장소에는 태그 `pack` 릴리스 하나뿐이고, git 커밋으로는 아무것도 안 쌓는다.

    첨부   pack-<sha256 앞 16자>.zip
    본문   {"형식": 1, "파일": "pack-….zip", "크기": n, "sha256": "…"}     ← 폰이 보는 표시

- ★ 차례를 바꾸지 말 것: 비공개 확인 → 새 첨부 → 다 올라갔는지 확인 → 비공개 다시 확인 → 표시 → 옛 첨부 지우기.
  어디서 끊겨도 표시는 늘 다 올라간 첨부를 가리킨다.
- ★ 비공개가 확인 안 되면(공개·답 없음·다른 주소로 넘김) 한 바이트도 안 올린다.
- 굽기는 1분 넘게 CPU 를 쓴다. 위젯이 끊기지 않게 **우선순위를 낮춘 딴 프로세스**가 굽는다(`bake`).
- 인증은 이 PC 의 `gh` 로그인을 그때그때 읽어 쓴다. 파일·로그·예외 글자에 안 적고, 깃허브 두 주소에만 보낸다.
- 바뀌었는지는 두 겹으로 본다: 폴더 지문이 그대로면 굽지도 않고, 구운 파일의 해시가 표시와 같으면 안 올린다.
  세울 캐릭터를 바꾼 것(폴더 맨 위 `설정.json`)은 바뀐 것으로 안 친다. 폰은 폰에서 고른다.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime

import requests

import cooldown_env
import cooldown_newver
import cooldown_pack as pack

API = "https://api.github.com"
UPLOADS = "https://uploads.github.com"
TAG = "pack"
FORMAT = 1
STATE_PATH = os.path.join(os.path.expanduser("~"), ".claude_cooldown_packsync.json")
ARG = "--bake-phone-pack"      # exe 가 이 인자로 뜨면 굽기만 하고 끝난다 (`cooldown_app` 맨 위)
QUIET = 10 * 60                # 팩을 고치는 중이면 이만큼 잠잠해진 뒤 (초)
LOOK_EVERY = 60                # 폴더 지문을 재는 간격
RETRY = (5 * 60, 15 * 60, 3600)  # 못 올렸을 때 다시 해 보는 간격. 끝 값에서 머문다
BAKE_LIMIT = 30 * 60
_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}")
_FILE = re.compile(r"pack-[0-9a-f]{16}\.zip")
_NO_WINDOW = 0x08000000
_LOW = 0x00004000              # BELOW_NORMAL_PRIORITY_CLASS


class SyncError(Exception):
    """못 올린 까닭 (화면에 그대로 보이는 짧은 명사형). 토큰·주소를 안 담는다."""


def clean_repo(text: str) -> str:
    """`계정/저장소`. 주소째 붙여 넣어도 알아듣는다. 아니면 빈 문자열."""
    s = re.sub(r"^(https?://)?(www\.)?github\.com/", "", str(text or "").strip())
    s = re.sub(r"(\.git)?/*$", "", s)
    return s if _NAME.fullmatch(s) and s.split("/")[1] not in (".", "..") else ""


# ---------------------------------------------------------------- 인증
def _gh() -> str | None:
    found = shutil.which("gh")
    if found:
        return found
    for base in (os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        for tail in (("GitHub CLI", "gh.exe"), ("Programs", "GitHub CLI", "gh.exe")):
            p = os.path.join(base, *tail) if base else ""
            if p and os.path.isfile(p):
                return p
    return None


def gh_token() -> str:
    exe = _gh()
    if not exe:
        raise SyncError("gh 안 깔림")
    try:
        r = subprocess.run([exe, "auth", "token", "--hostname", "github.com"], capture_output=True, text=True,
                           timeout=30, stdin=subprocess.DEVNULL, env=cooldown_env.clean_env(),
                           creationflags=_NO_WINDOW if os.name == "nt" else 0)
    except (OSError, subprocess.SubprocessError):
        raise SyncError("gh 로그인 확인 못 함") from None
    token = r.stdout.strip()
    if r.returncode or not token:
        raise SyncError("gh 로그인 필요")
    return token


# ---------------------------------------------------------------- 깃허브
class Hub:
    """저장소 하나와 말한다. 다른 주소로 넘기는 답은 안 따라간다(토큰이 딴 데로 안 간다)."""

    def __init__(self, repo: str, token: str, api: str = API, uploads: str = UPLOADS):
        self.repo, self._token, self.api, self.uploads = repo, token, api, uploads

    def _auth(self, req):  # 함수로 줘야 requests 가 .netrc 의 딴 계정으로 바꾸지 않는다
        req.headers["Authorization"] = "Bearer " + self._token
        return req

    def _ask(self, method: str, url: str, ok=(200,), timeout=(15, 60), **kw):
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "claude-cooldown",
                   "X-GitHub-Api-Version": "2022-11-28", **kw.pop("headers", {})}
        try:
            r = requests.request(method, url, auth=self._auth, headers=headers, timeout=timeout,
                                 allow_redirects=False, **kw)
        except requests.RequestException:
            raise SyncError("깃허브에 안 닿음") from None
        if r.status_code in ok:
            return r
        if r.status_code == 401:
            raise SyncError("gh 로그인 필요")
        raise SyncError(f"깃허브 오류 {r.status_code}")

    def _json(self, *a, **kw) -> dict:
        try:
            got = self._ask(*a, **kw).json()
        except ValueError:
            got = None
        if not isinstance(got, dict):
            raise SyncError("깃허브 답을 못 읽음")
        return got

    def _at(self, tail: str = "") -> str:
        return f"{self.api}/repos/{self.repo}{tail}"

    def must_be_private(self) -> None:
        got = self._json("GET", self._at())
        if got.get("private") is not True or got.get("visibility") != "private":
            raise SyncError("비공개 저장소가 아님")
        if str(got.get("full_name") or "").lower() != self.repo.lower():
            raise SyncError("저장소 이름이 다름")

    def release(self, make: bool = False) -> dict | None:
        r = self._ask("GET", self._at(f"/releases/tags/{TAG}"), ok=(200, 404))
        if r.status_code == 200:
            return r.json()
        if not make:
            return None
        return self._json("POST", self._at("/releases"), ok=(201,), json={"tag_name": TAG, "name": TAG, "body": ""})

    def upload(self, release_id: int, name: str, path: str) -> dict:
        with open(path, "rb") as f:
            return self._json("POST", f"{self.uploads}/repos/{self.repo}/releases/{int(release_id)}/assets",
                              ok=(201,), params={"name": name}, data=f, timeout=(15, 600),
                              headers={"Content-Type": "application/zip"})

    def drop(self, asset_id: int) -> None:
        self._ask("DELETE", self._at(f"/releases/assets/{int(asset_id)}"), ok=(204, 404))

    def mark(self, release_id: int, body: str) -> None:
        self._json("PATCH", self._at(f"/releases/{int(release_id)}"), json={"body": body})


def read_mark(release: dict | None) -> dict:
    try:
        got = json.loads((release or {}).get("body") or "{}")
        return got if isinstance(got, dict) else {}
    except (ValueError, TypeError):
        return {}


def _whole(asset: dict, size: int, sha: str) -> bool:
    """다 올라간 그 파일인가."""
    digest = asset.get("digest")
    return asset.get("state") == "uploaded" and asset.get("size") == size and digest in (None, "", "sha256:" + sha)


def file_sha(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def publish(hub: Hub, path: str) -> bool:
    """구운 팩을 올린다. 올렸으면 True, 이미 같은 것이 올라가 있으면 False. 못 올리면 `SyncError`."""
    hub.must_be_private()
    size, sha = os.path.getsize(path), file_sha(path)
    name = f"pack-{sha[:16]}.zip"
    rel = hub.release(make=True)
    assets = [a for a in rel.get("assets") or () if isinstance(a, dict)]
    ready = next((a for a in assets if a.get("name") == name and _whole(a, size, sha)), None)
    new = read_mark(rel).get("sha256") != sha or ready is None
    if new:
        if ready is None:
            for a in assets:  # 올리다 끊긴 반쪽이 같은 이름으로 남아 있으면 못 올린다
                if a.get("name") == name:
                    hub.drop(a["id"])
            ready = hub.upload(rel["id"], name, path)
            if not _whole(ready, size, sha):
                hub.drop(ready["id"])
                raise SyncError("올린 파일이 다름")
        try:
            hub.must_be_private()  # 올리는 몇 분 사이에 공개로 바뀌었으면 거둔다
        except SyncError:
            hub.drop(ready["id"])
            raise
        hub.mark(rel["id"], json.dumps({"형식": FORMAT, "파일": name, "크기": size, "sha256": sha}, ensure_ascii=False))
    for a in assets:
        if a.get("name") != name and _FILE.fullmatch(str(a.get("name"))):
            try:
                hub.drop(a["id"])
            except SyncError:
                pass  # 다음에 올릴 때 다시 치운다
    return new


# ---------------------------------------------------------------- 굽기
def bake_here(dest: str, root: str = pack.PACK_DIR) -> None:
    """이 프로세스에서 굽는다. 세울 캐릭터는 안 적는다(그것만 바꿔도 해시가 달라진다)."""
    import cooldown_pack_export as ex

    chars = pack.characters(root)
    if not chars:
        raise ex.ExportError("넣어 둔 캐릭터 없음")
    manifest, files = ex.build(chars, root)
    ex.write_zip(dest, dict(manifest, **{"바 캐릭터": None}), files)


def child_main(argv: list[str]) -> int | None:
    """굽기 프로세스로 떴으면 굽고 끝낼 코드, 아니면 None."""
    if ARG not in argv[1:]:
        return None
    try:
        bake_here(argv[argv.index(ARG) + 1])
        return 0
    except Exception:  # noqa: BLE001  까닭은 부른 쪽이 「굽지 못함」 으로 보인다
        return 1


def bake(dest: str, alive=lambda: True) -> None:
    """우선순위를 낮춘 딴 프로세스에서 굽는다. `alive()` 가 거짓이 되면 거둔다."""
    cmd = [sys.executable, ARG, dest] if getattr(sys, "frozen", False) else [
        sys.executable, os.path.abspath(__file__), ARG, dest]
    proc = subprocess.Popen(cmd, env=cooldown_env.clean_env(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, creationflags=_NO_WINDOW | _LOW if os.name == "nt" else 0)
    end = time.monotonic() + BAKE_LIMIT
    while proc.poll() is None:
        if not alive() or time.monotonic() > end:
            proc.kill()
            proc.wait()
            break
        time.sleep(0.5)
    if proc.returncode or not os.path.isfile(dest):
        raise SyncError("팩을 굽지 못함")


# ---------------------------------------------------------------- 지켜보기
def folder_sig(root: str = pack.PACK_DIR) -> str:
    """팩 폴더 지문 + 굽는 프로그램 버전. 폴더 맨 위 파일(세울 캐릭터)은 뺀다."""
    rows = [(os.path.relpath(p, root), size, at) for p, size, at in pack.signature(root)]
    rows = [r for r in rows if os.path.dirname(r[0])]
    if not rows:
        return ""
    return hashlib.sha256(repr((cooldown_newver.current(), rows)).encode("utf-8")).hexdigest()


class Sync:
    """언제 굽고 올릴지. 앱이 제 스레드에서 `step` 을 이따금 부른다."""

    def __init__(self, repo=lambda: "", root: str = pack.PACK_DIR, state_path: str = STATE_PATH, bake=bake,
                 hub=lambda repo: Hub(repo, gh_token()), log=lambda text: None, alive=lambda: True):
        self.repo, self.root, self.state_path = repo, root, state_path
        self._bake, self._hub, self._log, self._alive = bake, hub, log, alive
        self.state = pack._read_json(state_path)
        self.busy = ""         # 「굽는 중」「올리는 중」
        self.error = ""        # 마지막으로 못 올린 까닭
        self._seen, self._since = None, 0.0  # 마지막으로 본 폴더 지문과 그것을 처음 본 때
        self._fails, self._again, self._now = 0, 0.0, False

    def now(self) -> None:
        """켰거나 다시 해 보라고 눌렀다. 잠잠해지길 안 기다린다."""
        self._fails, self._again, self._now, self.error = 0, 0.0, True, ""

    def status(self) -> tuple[str, bool]:
        """(화면에 보일 한 줄, 잘못된 것인가)."""
        if self.busy:
            return self.busy, False
        if self.error:
            return f"올리지 못함: {self.error}", True
        at = self.state.get("at") if self.state.get("repo") == self.repo() else None
        if not isinstance(at, (int, float)):
            return "아직 안 올림", False
        return datetime.fromtimestamp(at).strftime("%m-%d %H:%M 올림"), False

    def step(self, t: float | None = None) -> bool:
        """할 일이 있으면 굽고 올린다. 이번에 새로 올렸으면 True."""
        t = time.time() if t is None else t
        repo = self.repo()
        if not repo:
            self._seen, self.error, self._now = None, "", False
            return False
        sig = folder_sig(self.root)
        if sig != self._seen:
            first, self._seen, self._since = self._seen is None, sig, t
            if not first:
                self._fails, self._again = 0, 0.0
        same = (self.state.get("repo"), self.state.get("sig")) == (repo, sig)
        if not sig or same and not self._now:  # 켤 때는 같아 보여도 저장소까지 확인한다
            self._now = False
            return False
        if not self._now and (t - self._since < QUIET or t < self._again):
            return False
        self._now = False
        return self._send(repo, sig, t)

    def _send(self, repo: str, sig: str, t: float) -> bool:
        work = tempfile.mkdtemp(prefix="cooldown_phone_pack_")
        try:
            hub = self._hub(repo)
            hub.must_be_private()  # 1분 넘게 굽기 전에 먼저 본다
            self.busy = "굽는 중"
            path = os.path.join(work, "pack.zip")
            self._bake(path, self._alive)
            if folder_sig(self.root) != sig:  # 굽는 사이에 팩을 고쳤다. 잠잠해지면 다시
                return False
            self.busy = "올리는 중"
            sent = publish(hub, path)
            old = self.state if self.state.get("repo") == repo else {}
            self.state = {"repo": repo, "sig": sig, "at": t if sent else old.get("at") or t}
            pack._write_json(self.state_path, self.state)
            self.error, self._fails = "", 0
            self._log("폰팩 올림" if sent else "폰팩 그대로, 안 올림")
            return sent
        except Exception as e:  # noqa: BLE001  올리기 하나 때문에 지켜보기가 멈추면 안 된다
            self.error = str(e) if isinstance(e, SyncError) else type(e).__name__
            self._again = t + RETRY[min(self._fails, len(RETRY) - 1)]
            self._fails += 1
            self._log(f"폰팩 못 올림: {self.error}")
            return False
        finally:
            self.busy = ""
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    code = child_main(sys.argv)
    if code is not None:
        sys.exit(code)
    print("쓰는 법: python cooldown_pack_sync.py", ARG, "<저장할 zip>")
