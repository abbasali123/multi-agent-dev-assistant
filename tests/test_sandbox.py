import os
from pathlib import Path

from devteam.config import Settings
from devteam.sandbox import (
    DockerSandbox,
    SubprocessSandbox,
    build_docker_command,
    make_sandbox,
    parse_pytest_output,
)

S = Settings(_env_file=None, sandbox_timeout_s=10)
CALC = {"calc.py": "def add(a, b):\n    return a + b\n"}


def test_passing_and_failing_tests():
    ok = {
        **CALC,
        "tests/test_c.py": "from calc import add\ndef test_a():\n    assert add(1, 2) == 3\n",
    }
    r = SubprocessSandbox(S).run_tests(ok)
    assert r.passed and r.passed_count == 1 and r.failed_count == 0
    bad = {
        **CALC,
        "tests/test_c.py": "from calc import add\ndef test_a():\n    assert add(1, 1) == 3\n",
    }
    r = SubprocessSandbox(S).run_tests(bad)
    assert not r.passed and r.failed_count == 1 and "assert 2 == 3" in r.output


def test_no_tests():
    r = SubprocessSandbox(S).run_tests(CALC)
    assert not r.passed and "No tests" in r.output


def test_timeout_kills_runaway_tests():
    s = Settings(_env_file=None, sandbox_timeout_s=5)
    files = {"tests/test_h.py": "import time\ndef test_h():\n    time.sleep(60)\n"}
    r = SubprocessSandbox(s).run_tests(files)
    assert r.timed_out and not r.passed and r.duration_ms < 15_000


def test_secrets_are_not_inherited(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret")
    code = "import os\ndef test_e():\n    assert 'OPENAI_API_KEY' not in os.environ\n"
    assert SubprocessSandbox(S).run_tests({"tests/test_e.py": code}).passed


def test_runs_in_throwaway_directory(tmp_path):
    marker = Path(os.getcwd()) / "should_not_exist.txt"
    code = "def test_w():\n    open('x.txt', 'w').write('1')\n"
    SubprocessSandbox(S).run_tests({"tests/test_w.py": code})
    assert not marker.exists() and not Path("x.txt").exists()


def test_parse_summary_counts():
    r = parse_pytest_output("1 failed, 2 passed, 1 error in 0.1s", 1, 5, "x")
    assert (r.passed_count, r.failed_count, r.passed) == (2, 2, False)


def test_docker_command_is_locked_down(tmp_path):
    cmd = build_docker_command(tmp_path, Settings(_env_file=None, sandbox="docker"))
    joined = " ".join(cmd)
    for flag in ("--network none", "--read-only", "--cap-drop ALL", "--user 65534:65534",
                 "--pids-limit 128", "no-new-privileges", f"{tmp_path}:/work:ro"):  # fmt: skip
        assert flag in joined
    assert isinstance(make_sandbox(Settings(_env_file=None, sandbox="docker")), DockerSandbox)
