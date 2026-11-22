import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).parent


@pytest.mark.skipif(not shutil.which("php"), reason="php is not installed")
def test_shared_php_modules():
    r = subprocess.run(["php", str(HERE / "php" / "test-flexitools.php")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert " 0 failed" in r.stdout
