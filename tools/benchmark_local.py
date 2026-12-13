"""Benchmark one isolated runtime per invocation using the same synthetic utterances."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import resource
import subprocess
import tempfile
import time

from smoke_speech import CASES, ROOT
from yci.platform.repository import local
from yci.platform.service import Transcription
from yci.speech import idle, decode, duration
from yci.storage import lock


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", choices=["faster-whisper", "whisper.cpp", "mlx"])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        for label, lang, phrase, hint in CASES:
            path = folder / (label + ".wav")
            subprocess.run(
                [
                    "/opt/homebrew/bin/espeak-ng",
                    "-v",
                    lang,
                    "-s",
                    "140",
                    "-w",
                    str(path),
                    phrase,
                ],
                check=True,
            )
            idle()
            start = time.monotonic()
            cpu = time.process_time()
            if args.engine == "faster-whisper":

                @contextmanager
                def repository():
                    with local(folder, lambda: None) as repo:
                        yield repo

                client = Transcription(repository)
                key = client.submit(path=path, language=hint)
                client.work(key=key)
                cues = client.transcript(key)["segments"]
            elif args.engine == "whisper.cpp":
                from pywhispercpp.model import Model

                with lock():
                    model = Model(
                        str(ROOT / "models/benchmark/cpp/ggml-base.bin"),
                        n_threads=6,
                        print_progress=False,
                        redirect_whispercpp_logs_to=None,
                    )
                    output = model.transcribe(
                        decode(path, 0, duration(path)),
                        language=hint if hint != "und" else "auto",
                    )
                    cues = [
                        dict(text=s.text, start_ms=s.t0 * 10, end_ms=s.t1 * 10)
                        for s in output
                    ]
                    del model
            else:
                import mlx_whisper

                with lock():
                    output = mlx_whisper.transcribe(
                        str(path),
                        path_or_hf_repo=str(ROOT / "models/benchmark/mlx"),
                        language=hint if hint != "und" else None,
                        verbose=None,
                    )
                    cues = [
                        dict(
                            text=s["text"],
                            start_ms=round(s["start"] * 1000),
                            end_ms=round(s["end"] * 1000),
                        )
                        for s in output["segments"]
                    ]
            print(
                json.dumps(
                    dict(
                        engine=args.engine,
                        case=label,
                        elapsed=round(time.monotonic() - start, 2),
                        cpu_seconds=round(time.process_time() - cpu, 2),
                        peak_mib=round(
                            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20
                        ),
                        cues=cues,
                    ),
                    ensure_ascii=False,
                ),
                flush=True,
            )


if __name__ == "__main__":
    main()
