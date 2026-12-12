"""Live, opt-in cost and evidence probe on a synthetic bilingual fixture."""

from contextlib import contextmanager
import json
from pathlib import Path
import tempfile
import time

from yci.platform.analysis import analyze
from yci.platform.repository import local
from yci.platform.service import Transcription


def main():
    fixture = (
        Path(__file__).resolve().parents[1] / "tests/fixtures/research_sample.json"
    )
    with tempfile.TemporaryDirectory() as tmp:

        @contextmanager
        def repository():
            with local(Path(tmp).resolve(), lambda: None) as repo:
                yield repo

        sdk = Transcription(repository)
        key = sdk.submit(path=fixture)
        sdk.work(key=key)
        with repository() as repo:
            started = time.monotonic()
            answer = analyze(repo, key)
            replay = analyze(repo, key)
            assert replay == answer
            rows = [
                dict(r)
                for r in repo.db.execute(
                    "select provider,model,cost,inputs,outputs from usage"
                )
            ]
            print(
                json.dumps(
                    dict(
                        seconds=round(time.monotonic() - started, 2),
                        usage=rows,
                        findings=answer["findings"],
                    ),
                    ensure_ascii=False,
                )
            )


if __name__ == "__main__":
    main()
