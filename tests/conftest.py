import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def host_tools():
    """Compile le code embarqué pour PC (même source que le firmware)."""
    subprocess.run(["make", "build/host_runner", "build/stream_runner"], cwd=ROOT, check=True, capture_output=True)
    return ROOT / "build" / "host_runner", ROOT / "build" / "stream_runner"
