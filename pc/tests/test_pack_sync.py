"""폰팩 자동 보내기(`cooldown_pack_sync`) 시험. 가짜 깃허브(이 PC 안의 서버)와 가짜 토큰만 쓴다."""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]

import cooldown_pack as pack  # noqa: E402
import cooldown_pack_sync as sync  # noqa: E402

TOKEN = "fake-token-for-test"
REPO = "someone/box"


class Fake:
    """릴리스 하나를 가진 가짜 깃허브. `calls` 에 받은 요청을 차례로 적는다."""

    def __init__(self):
        self.repo = {"full_name": REPO, "private": True, "visibility": "private"}
        self.release, self.files, self.calls, self.auth = None, {}, [], []
        self.fail = {}          # {(메서드, 주소 끝): 상태 코드}
        self.on_upload = None   # 올리기가 끝난 직후에 할 일
        self.next_id = 10
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _say(self, code, body=None, **headers):
                raw = b"" if body is None else json.dumps(body).encode()
                self.send_response(code)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _do(self):
                u = urlparse(self.path)
                data = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                fake.calls.append((self.command, u.path))
                fake.auth.append(self.headers.get("Authorization"))
                for (m, tail), code in fake.fail.items():
                    if m == self.command and u.path.endswith(tail):
                        return self._say(code, {}, **({"Location": "/elsewhere"} if 300 <= code < 400 else {}))
                base = f"/repos/{REPO}"
                rel = fake.release
                if (self.command, u.path) == ("GET", base):
                    return self._say(200, fake.repo)
                if (self.command, u.path) == ("GET", base + "/releases/tags/pack"):
                    return self._say(200, rel) if rel else self._say(404, {})
                if (self.command, u.path) == ("POST", base + "/releases"):
                    fake.release = {"id": 1, "body": "", "assets": [], "draft": False}
                    return self._say(201, fake.release)
                if (self.command, u.path) == ("POST", base + "/releases/1/assets"):
                    name = parse_qs(u.query)["name"][0]
                    if any(a["name"] == name for a in rel["assets"]):
                        return self._say(422, {})
                    fake.next_id += 1
                    a = {"id": fake.next_id, "name": name, "state": "uploaded", "size": len(data)}
                    rel["assets"].append(a)
                    fake.files[a["id"]] = data
                    if fake.on_upload:
                        fake.on_upload(a)
                    return self._say(201, a)
                if (self.command, u.path) == ("PATCH", base + "/releases/1"):
                    rel["body"] = json.loads(data)["body"]
                    return self._say(200, rel)
                if self.command == "DELETE":
                    i = int(u.path.rsplit("/", 1)[1])
                    rel["assets"] = [a for a in rel["assets"] if a["id"] != i]
                    return self._say(204)
                self._say(404, {})

            do_GET = do_POST = do_PATCH = do_DELETE = _do

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, args=(0.05,), daemon=True).start()

    def hub(self, repo=REPO):
        return sync.Hub(repo, TOKEN, self.url, self.url)

    def names(self):
        return [a["name"] for a in self.release["assets"]] if self.release else []

    def did(self, method):
        return [p for m, p in self.calls if m == method]


@pytest.fixture
def gh():
    f = Fake()
    yield f
    f.server.shutdown()
    f.server.server_close()


@pytest.fixture
def zips(tmp_path):
    def make(text):
        p = tmp_path / f"{text}.zip"
        p.write_bytes(text.encode() * 1000)
        return str(p)
    return make


def test_new_pack_goes_up_then_mark_then_old_is_dropped(gh, zips):
    a, b = zips("a"), zips("b")
    assert sync.publish(gh.hub(), a) is True
    first = gh.names()
    assert sync.publish(gh.hub(), b) is True
    assert len(gh.names()) == 1 and gh.names() != first
    mark = sync.read_mark(gh.release)
    assert mark == {"형식": 1, "파일": gh.names()[0], "크기": 1000, "sha256": sync.file_sha(b)}
    order = [m for m, _ in gh.calls if m != "GET"]
    assert order == ["POST", "POST", "PATCH", "POST", "PATCH", "DELETE"]  # 릴리스·첨부·표시 · 첨부·표시·옛 첨부
    assert set(gh.auth) == {"Bearer " + TOKEN}


def test_same_pack_is_not_sent_again(gh, zips):
    a = zips("a")
    sync.publish(gh.hub(), a)
    gh.calls.clear()
    assert sync.publish(gh.hub(), a) is False
    assert not [m for m, _ in gh.calls if m != "GET"]


def test_cut_off_upload_keeps_old_mark_and_next_time_recovers(gh, zips):
    a, b = zips("a"), zips("b")
    sync.publish(gh.hub(), a)
    before, name = gh.release["body"], gh.names()[0]
    gh.on_upload = lambda x: x.update(state="starter", size=3)
    with pytest.raises(sync.SyncError):
        sync.publish(gh.hub(), b)
    assert gh.release["body"] == before and name in gh.names()
    gh.on_upload = None
    gh.release["assets"].append({"id": 99, "name": f"pack-{sync.file_sha(b)[:16]}.zip", "state": "starter", "size": 0})
    assert sync.publish(gh.hub(), b) is True   # 같은 이름의 반쪽을 치우고 다시 올린다
    assert 99 not in [x["id"] for x in gh.release["assets"]] and len(gh.names()) == 1


def test_failed_mark_leaves_old_pack_whole(gh, zips):
    a, b = zips("a"), zips("b")
    sync.publish(gh.hub(), a)
    before, name = gh.release["body"], gh.names()[0]
    gh.fail[("PATCH", "/releases/1")] = 500
    with pytest.raises(sync.SyncError, match="500"):
        sync.publish(gh.hub(), b)
    assert gh.release["body"] == before and name in gh.names()
    gh.fail.clear()
    gh.calls.clear()
    assert sync.publish(gh.hub(), b) is True
    assert not gh.did("POST") and len(gh.names()) == 1  # 올라간 것은 다시 안 올리고 표시만


@pytest.mark.parametrize("change", [
    {"private": False, "visibility": "public"}, {"private": True, "visibility": "internal"},
    {"private": None}, {"visibility": None}, {"full_name": "someone/other"}])
def test_not_private_never_uploads(gh, zips, change):
    gh.repo.update(change)
    with pytest.raises(sync.SyncError):
        sync.publish(gh.hub(), zips("a"))
    assert gh.calls == [("GET", f"/repos/{REPO}")]


@pytest.mark.parametrize("code", [301, 401, 403, 404, 500])
def test_unsure_never_uploads(gh, zips, code):
    gh.fail[("GET", f"/repos/{REPO}")] = code
    with pytest.raises(sync.SyncError) as e:
        sync.publish(gh.hub(), zips("a"))
    assert len(gh.calls) == 1 and TOKEN not in str(e.value)  # 다른 주소로도 안 따라간다


def test_turned_public_while_uploading_is_taken_back(gh, zips):
    gh.on_upload = lambda a: gh.repo.update(private=False, visibility="public")
    with pytest.raises(sync.SyncError, match="비공개"):
        sync.publish(gh.hub(), zips("a"))
    assert gh.names() == [] and gh.release["body"] == ""


def test_other_files_in_the_release_stay(gh, zips):
    sync.publish(gh.hub(), zips("a"))
    gh.release["assets"].append({"id": 5, "name": "내 파일.txt", "state": "uploaded", "size": 1})
    sync.publish(gh.hub(), zips("b"))
    assert "내 파일.txt" in gh.names() and len(gh.names()) == 2


@pytest.mark.parametrize("text, want", [
    ("a/b", "a/b"), (" https://github.com/a/b.git ", "a/b"), ("github.com/a/b/", "a/b"), ("", ""), ("a", ""),
    ("a/b/c", ""), ("a/..", ""), ("a b/c", ""), ("https://evil.test/a/b", ""), (None, "")])
def test_clean_repo(text, want):
    assert sync.clean_repo(text) == want


# ---------------------------------------------------------------- 언제 굽고 올리나
@pytest.fixture
def root(tmp_path):
    r = tmp_path / "팩"
    for name in ("떡", "구름"):
        (r / name / "서기").mkdir(parents=True)
        Image.new("RGBA", (20, 24), (200, 80, 80, 255)).save(r / name / "서기" / "a.png")
    pack.set_active("떡", str(r))
    return str(r)


def _sync(gh, root, tmp_path, repo=REPO, bakes=None):
    def bake(dest, alive):
        if bakes is not None:
            bakes.append(dest)
        sync.bake_here(dest, root)
    return sync.Sync(lambda: repo, root, str(tmp_path / "s.json"), bake, gh.hub)


def test_off_does_nothing(gh, root, tmp_path):
    bakes = []
    s = _sync(gh, root, tmp_path, repo="", bakes=bakes)
    assert not s.step(0) and not s.step(1e9)
    assert not bakes and not gh.calls


def test_waits_until_quiet_and_sends_once(gh, root, tmp_path):
    bakes = []
    s = _sync(gh, root, tmp_path, bakes=bakes)
    assert not s.step(1000) and not s.step(1000 + sync.QUIET - 1) and not bakes
    Image.new("RGBA", (9, 9), (1, 2, 3, 255)).save(os.path.join(root, "떡", "서기", "b.png"))
    assert not s.step(1000 + sync.QUIET) and not bakes          # 방금 고쳤다. 다시 기다린다
    assert s.step(1000 + 2 * sync.QUIET) and len(bakes) == 1
    assert not s.step(1e9) and len(bakes) == 1
    again = _sync(gh, root, tmp_path, bakes=bakes)              # 앱을 다시 켜도 안 굽는다
    assert not again.step(2e9) and not again.step(3e9) and len(bakes) == 1
    assert not again.status()[1] and "올림" in again.status()[0]
    assert os.path.exists(os.path.dirname(bakes[0])) is False   # 구운 것은 치운다


def test_choosing_bar_character_is_not_a_change(gh, root, tmp_path):
    before = sync.folder_sig(root)
    one, two = str(tmp_path / "1.zip"), str(tmp_path / "2.zip")
    sync.bake_here(one, root)
    pack.set_active("구름", root)
    sync.bake_here(two, root)
    assert sync.folder_sig(root) == before and sync.file_sha(one) == sync.file_sha(two)


def test_turning_on_checks_right_away_even_if_same(gh, root, tmp_path):
    bakes = []
    s = _sync(gh, root, tmp_path, bakes=bakes)
    s.now()
    assert s.step(5) and len(bakes) == 1
    gh.release = None            # 저장소에서 지워졌다
    assert not s.step(6)
    s.now()
    assert s.step(7) and len(bakes) == 2 and gh.names()


def test_public_repo_is_refused_before_baking(gh, root, tmp_path):
    gh.repo["private"] = False
    bakes = []
    s = _sync(gh, root, tmp_path, bakes=bakes)
    s.now()
    assert not s.step(5) and not bakes and s.status() == ("올리지 못함: 비공개 저장소가 아님", True)
    assert not s.step(6) and len(gh.calls) == 1        # 곧바로 다시 두드리지 않는다
    gh.repo["private"] = True
    assert s.step(5 + sync.QUIET + sync.RETRY[0]) and not s.status()[1]


def test_edited_while_baking_is_not_sent(gh, root, tmp_path):
    s = _sync(gh, root, tmp_path)

    def bake(dest, alive):
        sync.bake_here(dest, root)
        Image.new("RGBA", (9, 9), (1, 2, 3, 255)).save(os.path.join(root, "떡", "서기", "b.png"))
    s._bake = bake
    s.now()
    assert not s.step(5) and not gh.did("POST") and not s.error


def test_state_file_and_log_have_no_token(gh, root, tmp_path):
    said = []
    s = _sync(gh, root, tmp_path)
    s._log = said.append
    s.now()
    s.step(5)
    gh.fail[("GET", f"/repos/{REPO}")] = 401
    s.now()
    s.step(6)
    text = (tmp_path / "s.json").read_text(encoding="utf-8") + " ".join(said) + s.status()[0]
    assert TOKEN not in text and s.error == "gh 로그인 필요"


def test_bakes_in_another_process(root, tmp_path, monkeypatch):
    """진짜로 딴 프로세스가 굽고, 이 프로세스가 구운 것과 바이트까지 같다."""
    monkeypatch.setenv("CLAUDE_COOLDOWN_PACK", root)
    out, here = str(tmp_path / "out.zip"), str(tmp_path / "here.zip")
    sync.bake(out)
    sync.bake_here(here, root)
    assert sync.file_sha(out) == sync.file_sha(here)
    with pytest.raises(sync.SyncError):
        sync.bake(str(tmp_path / "x.zip"), alive=lambda: False)


def test_child_main_only_with_its_word():
    assert sync.child_main(["app.exe"]) is None
    assert sync.child_main(["app.exe", sync.ARG]) == 1
