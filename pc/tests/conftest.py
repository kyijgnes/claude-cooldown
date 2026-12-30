"""시험은 사용자 PC 의 진짜 팩을 안 읽는다: `cooldown_pack` 을 부르기 전에 빈 임시 폴더를 가리킨다."""
import atexit
import os
import shutil
import tempfile

_EMPTY = tempfile.mkdtemp(prefix="cooldown_pack_test_")
os.environ["CLAUDE_COOLDOWN_PACK"] = _EMPTY
# 프로그램에 든 기본 캐릭터도 없는 것으로 둔다. 그것을 보는 시험(test_builtin)만 `cooldown_pack.BUILTIN_DIR` 을 바꾼다
os.environ["CLAUDE_COOLDOWN_BUILTIN"] = os.path.join(_EMPTY, "_기본 없음")
atexit.register(shutil.rmtree, _EMPTY, ignore_errors=True)
