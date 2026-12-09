"""Interrupt a real synthetic ASR job immediately after its first durable window."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from yci.speech import run, SETTINGS, audit  # noqa: E402
from yci.storage import lock  # noqa: E402


def child(base, crash):
    def committed():
        if crash:
            os._exit(75)

    with lock():
        summary = run(
            base / "fixture",
            base / "input.wav",
            "en",
            lambda: None,
            settings=dict(SETTINGS, window_ms=3500),
            after=committed,
        )
        audit(base / "fixture")
        print(json.dumps(summary), flush=True)


def main():
    if len(sys.argv) == 3:
        child(Path(sys.argv[1]), sys.argv[2] == "interrupt")
        return
    parent = ROOT / "workspace/dev"
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as folder:
        base = Path(folder)
        subprocess.run(
            [
                "/opt/homebrew/bin/espeak-ng",
                "-v",
                "en",
                "-s",
                "130",
                "-w",
                str(base / "input.wav"),
                "Rain is falling. The river is quiet today. We will meet at the market tomorrow.",
            ],
            check=True,
        )
        home = base / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), HF_HOME=str(home / "empty-hf"), PYTHONNOUSERSITE="1")
        args = [sys.executable, "-I", str(Path(__file__).resolve()), folder]
        first = subprocess.run(args + ["interrupt"], cwd="/private/tmp", env=env)
        if first.returncode != 75:
            raise RuntimeError("Failed to reach first durable ASR window")
        receipt = next((base / "fixture").rglob("00000000.json"))
        before = (receipt.read_bytes(), receipt.stat().st_mtime_ns)
        second = subprocess.run(
            args + ["resume"],
            cwd="/private/tmp",
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )
        summary = json.loads(second.stdout)
        assert summary["windows"] >= 2 and summary["decoded_now"] == summary["windows"] - 1
        assert before == (receipt.read_bytes(), receipt.stat().st_mtime_ns)
        assert not (home / "empty-hf").exists()
        assert list(base.rglob("*.wav")) == [base / "input.wav"]
        print(
            json.dumps(
                {k: summary[k] for k in ("windows", "decoded_now", "duration_ms", "segments")}
            )
        )


if __name__ == "__main__":
    main()
