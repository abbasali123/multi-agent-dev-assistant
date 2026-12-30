"""Run the generated tests in a controlled environment.

SubprocessSandbox (default): temp directory, secret-free environment, hard timeout (process group
is killed), CPU / file-size / (Linux) memory limits. It is NOT a security boundary against
malicious code: generated code can still use the network and read files the OS user can read.

DockerSandbox: the same, inside a throw-away container with no network, a read-only root
filesystem, memory/CPU/PID limits and an unprivileged user. Use it for anything untrusted:
SANDBOX=docker (build the image with `docker build -f Dockerfile.sandbox -t devteam-sandbox .`).
"""

from __future__ import annotations

import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Protocol

from devteam.config import Settings
from devteam.schemas import TestRun
from devteam.workspace import write_tree

MAX_OUTPUT = 8000
PYTEST_INI = "[pytest]\npythonpath = . src\ntestpaths = tests\naddopts = -q -p no:cacheprovider\n"

# Applies resource limits, then hands over to pytest. Runs as `python -I -c LAUNCHER ...`
# (a launcher instead of preexec_fn, which is unsafe in multi-threaded programs).
LAUNCHER = """
import sys
try:
    import resource
    cpu, mem = int(sys.argv[1]), int(sys.argv[2])
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
    resource.setrlimit(resource.RLIMIT_FSIZE, (10 << 20, 10 << 20))
    if mem and sys.platform.startswith('linux'):
        resource.setrlimit(resource.RLIMIT_AS, (mem << 20, mem << 20))
except Exception:
    pass
import pytest
raise SystemExit(pytest.main(['--tb=short', '--no-header'] + sys.argv[3:]))
"""

_COUNT = {
    "passed": re.compile(r"(\d+) passed"),
    "failed": re.compile(r"(\d+) failed"),
    "error": re.compile(r"(\d+) error"),
}


class Sandbox(Protocol):
    name: str

    def run_tests(self, files: dict[str, str]) -> TestRun: ...


def has_tests(files: dict[str, str]) -> bool:
    return any(p.startswith("tests/") and p.endswith(".py") for p in files)


def parse_pytest_output(output: str, exit_code: int, duration_ms: int, sandbox: str) -> TestRun:
    def count(key: str) -> int:
        m = _COUNT[key].search(output)
        return int(m.group(1)) if m else 0

    failed = count("failed") + count("error")
    text = output if len(output) <= MAX_OUTPUT else "…(truncated)…\n" + output[-MAX_OUTPUT:]
    return TestRun(
        passed=exit_code == 0,
        exit_code=exit_code,
        passed_count=count("passed"),
        failed_count=failed,
        output=text.strip(),
        duration_ms=duration_ms,
        sandbox=sandbox,
    )


def _run(cmd: list[str], cwd: Path, env: dict[str, str], timeout: int) -> tuple[int, str, bool]:
    proc = subprocess.Popen(  # noqa: S603 - fixed argv, no shell
        cmd,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=True,
    )
    try:
        out, _ = proc.communicate(timeout=timeout)
        return proc.returncode, out or "", False
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, _ = proc.communicate()
        return 124, (out or "") + f"\nTIMEOUT: tests exceeded {timeout}s and were killed.", True


class SubprocessSandbox:
    name = "subprocess"

    def __init__(self, settings: Settings) -> None:
        self._s = settings

    def run_tests(self, files: dict[str, str]) -> TestRun:
        if not has_tests(files):
            return TestRun(passed=False, exit_code=5, output="No tests found under tests/.")
        started = time.perf_counter()
        with tempfile.TemporaryDirectory(prefix="devteam-") as tmp:
            root = Path(tmp)
            write_tree(root, files)
            (root / "pytest.ini").write_text(PYTEST_INI)
            env = {"PATH": "/usr/bin:/bin", "HOME": tmp, "LANG": "C.UTF-8",
                   "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"}  # fmt: skip
            cmd = [
                sys.executable, "-I", "-c", LAUNCHER,
                str(self._s.sandbox_timeout_s + 5), str(self._s.sandbox_memory_mb * 2),
            ]  # fmt: skip
            code, out, timed_out = _run(cmd, root, env, self._s.sandbox_timeout_s)
        run = parse_pytest_output(out, code, int((time.perf_counter() - started) * 1000), self.name)
        run.timed_out = timed_out
        return run


def build_docker_command(workdir: Path, settings: Settings) -> list[str]:
    mem = f"{settings.sandbox_memory_mb}m"
    return [
        "docker", "run", "--rm",
        "--network", "none",
        "--memory", mem, "--memory-swap", mem,
        "--cpus", "1", "--pids-limit", "128",
        "--read-only", "--tmpfs", "/tmp:rw,size=64m",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--user", "65534:65534",
        "-v", f"{workdir}:/work:ro", "-w", "/work",
        "-e", "PYTHONDONTWRITEBYTECODE=1",
        settings.sandbox_image,
        "python", "-m", "pytest", "--tb=short", "--no-header",
    ]  # fmt: skip


class DockerSandbox:
    name = "docker"

    def __init__(self, settings: Settings) -> None:
        self._s = settings

    def run_tests(self, files: dict[str, str]) -> TestRun:
        if not has_tests(files):
            return TestRun(passed=False, exit_code=5, output="No tests found under tests/.")
        started = time.perf_counter()
        with tempfile.TemporaryDirectory(prefix="devteam-") as tmp:
            root = Path(tmp)
            write_tree(root, files)
            (root / "pytest.ini").write_text(PYTEST_INI)
            try:
                code, out, timed_out = _run(
                    build_docker_command(root, self._s),
                    root,
                    {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tmp},
                    self._s.sandbox_timeout_s,
                )
            except FileNotFoundError:
                return TestRun(
                    passed=False, exit_code=127, sandbox=self.name,
                    output="Docker is not installed or not on PATH (SANDBOX=docker).",
                )  # fmt: skip
        run = parse_pytest_output(out, code, int((time.perf_counter() - started) * 1000), self.name)
        run.timed_out = timed_out
        return run


def make_sandbox(settings: Settings) -> Sandbox:
    return DockerSandbox(settings) if settings.sandbox == "docker" else SubprocessSandbox(settings)
