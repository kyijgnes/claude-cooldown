"""시험은 사용자 PC 의 진짜 팩을 안 읽는다: `cooldown_pack` 을 부르기 전에 빈 임시 폴더를 가리킨다."""
import atexit
import os
import shutil
import tempfile

_EMPTY = tempfile.mkdtemp(prefix="cooldown_pack_test_")
os.environ["CLAUDE_COOLDOWN_PACK"] = _EMPTY
atexit.register(shutil.rmtree, _EMPTY, ignore_errors=True)
