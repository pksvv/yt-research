"""Run local synthetic samples through the production worker. Never opens a channel."""

import json
import os
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from yci.speech import run  # noqa: E402
from yci.storage import lock  # noqa: E402
from yci.transcripts import selected  # noqa: E402

CASES = [
    ("english", "en", "The river is quiet today. We will meet at the market tomorrow.", "und"),
    ("hindi", "hi", "आज मौसम अच्छा है। हम कल बाजार जाएंगे।", "hi"),
    ("mixed", "hi", "आज हम market जाएंगे। The shop opens at ten.", "und"),
]


def main():
    os.umask(0o077)
    parent = ROOT / "workspace/dev"
    parent.mkdir(parents=True, exist_ok=True)
    with lock(), tempfile.TemporaryDirectory(dir=parent) as tmp:
        base = Path(tmp)
        for name, voice, phrase, hint in CASES:
            wav = base / (name + ".wav")
            subprocess.run(
                ["/opt/homebrew/bin/espeak-ng", "-v", voice, "-s", "140", "-w", str(wav), phrase],
                check=True,
            )
            t = time.monotonic()
            result = run(base / name, wav, hint, lambda: None)
            elapsed = time.monotonic() - t
            doc = selected(base / name)
            repeat = run(base / name, wav, hint, lambda: None)
            assert result["decoded_now"] == 1 and repeat["decoded_now"] == 0 and doc
            print(
                json.dumps(
                    dict(
                        fixture=name,
                        reference=phrase,
                        text=" ".join(s["text"] for s in doc["segments"]),
                        language=doc["language"],
                        seconds=round(elapsed, 2),
                        duration_ms=result["duration_ms"],
                        peak_rss_mib=round(
                            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2
                        ),
                        replay_windows=repeat["decoded_now"],
                    ),
                    ensure_ascii=False,
                ),
                flush=True,
            )


if __name__ == "__main__":
    main()
