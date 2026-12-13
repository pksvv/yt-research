# YouTube Channel Intelligence Engine

## Unified transcription and research

The feature branch adds a persistent caption and speech queue, a Python SDK, CLI and authenticated local REST service. A bounded progressive run can discover new uploads, process comments beyond the initial sample, acquire permitted transcripts and analyze evidence with a configured Claude or GPT model.

Install from this checkout with Python 3.13 and run the offline suite:

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -e '.[api,captions,test]'
.venv/bin/python -m unittest discover -s tests -v
./yci platform --help
```

On the enrolled Mac, `./yci attach` verifies the existing Toshiba marker from a fresh checkout. Use `./yci enrol` only for a new volume. For offline speech install `requirements-speech.txt`, provide Homebrew FFmpeg and stage the verified medium snapshot with `./yci stage-model`. The core needs no sibling project. See the [operator instructions](MANUAL_RUN.md#unified-platform), [audit](docs/CONSOLIDATION.md), [schema and migration contract](docs/PLATFORM.md), and [benchmarks and limitations](docs/BENCHMARKS.md).

The sections below describe the original Day 7 pilot and its existing commands.

**Day 7 · 12 December 2026.** Run the pipeline manually on the enrolled Toshiba and open its channel strategy report. The [manual trigger and orchestration guide](MANUAL_RUN.md) includes copyable commands, a stage diagram, expected output, recovery and the supervised launchd trial.

```sh
cd /Users/admin/code/vipul/yt-research
./yci run --offline
./yci health
```

Use `./yci run` for a bounded online batch. The strategy section includes matched video pairs, cited findings and an evidence-dependent 30-day calendar.

## Per-video research

Run `./yci analyze-demo` for a local example with eight cited findings from a synthetic rainfall lesson. Run `./yci analyze` to check the pilot sample. The 11 December check found all 12 videos awaiting eligible research material. The [operations guide](OPERATIONS.md#per-video-research) covers packets, reviewer labels and withdrawal.

## First inventory

The 8 December scan found 1,817 owned videos and eight additional playlist references without public video records. All seven public playlists were scanned. See [Day 2 results](PROGRESS.md) for coverage and remaining checks.

## Storage and transcription

All engine code, dependencies, model weights and model caches belong under `/Users/admin/code/vipul/yt-research`. Development uses internal storage. Execution targets the Toshiba HDD. On 8 December the mounted exFAT volume had 771.8 GB free and passed a temporary write, sync and replace test.

The [storage diagram](docs/diagrams/placement.png) shows the two profiles. The [transcription diagram](docs/diagrams/transcription.png) shows how permitted captions and manual imports take priority. If usable text is missing, faster-whisper medium can transcribe authorised audio.

## What the investigation changes

- **Reuse the tested parts.** Thirty transcript tests and twenty job/storage tests passed. The two transcript packages differ by one live-link pattern after normalising imports. Keep a single package with timing fixes. Extract Model Vault's durable write and drive checks.
- **Comment pilot complete.** The 12 sampled videos yielded 442 top-level comments and 80 replies. Only counts appear in the report.
- **Reuse the scheduled transcription setup.** The loaded launchd job and its logs confirm faster-whisper medium on CPU. Only this speech model is in scope. Its project-local copy requires about 1.43 GiB. [Verification details](EXISTING_ASSETS.md#installed-transcription-job)
- **Separate public inventory from deeper analysis.** A public API key does not grant caption download rights. Keep time-limited public data, check eligibility before analytics and accept independently supplied material with appropriate rights. See [source conditions](ARCHITECTURE.md).
- **Preserve the originals.** The collector reads the existing key at runtime and keeps generated files out of Git.

## Decisions

1. Architecture approved. Git repository and isolated Python environment created here.
2. The pilot is [@casarthakahuja](https://www.youtube.com/@casarthakahuja). The existing PythonProject credential passed a public channel lookup. Treat the channel as third-party unless management rights are confirmed. See [verification notes](PROGRESS.md#pilot-verification).
3. Use the Toshiba workspace for execution. The proposed 2 GiB data cap applies only to development. Leave 10 GiB free internally, use one worker, start manually and keep paid calls off.

## Reading order

| Document | Use |
|---|---|
| [Existing assets](EXISTING_ASSETS.md) and [reuse matrix](REUSE_MATRIX.md) | Sources, branches, local modifications, dependencies, probes and gaps |
| [Architecture](ARCHITECTURE.md) and [data dictionary](DATA_DICTIONARY.md) | File layout, API boundaries, stages, evidence and metrics |
| [Implementation plan](IMPLEMENTATION_PLAN.md) and [task backlog](TASK_BACKLOG.md) | Day-by-day milestones, quotas, estimates, dependencies and acceptance |
| [Operations](OPERATIONS.md) and [recovery](RECOVERY_GUIDE.md) | Proposed commands, schedules, fault handling and restart verification |
| [Decision log](DECISION_LOG.md), [known limitations](KNOWN_LIMITATIONS.md) and [progress](PROGRESS.md) | Approval gates, open risks and current status |

Run `./yci report` to regenerate the static HTML. The [pilot report](/Volumes/TOSHIBA/yt-research/workspace/channels/UCzHDKR4zchL8NbFWMKgR0BQ/reports/index.html) includes comment coverage and transcript gaps. Authorised transcript imports work offline. No channel transcripts have been collected. The project-local speech worker is ready for independently supplied audio. See [speech commands and recovery](OPERATIONS.md#local-speech-worker). The manual controller and supervised launchd trial are available. Progressive refresh remains a Day 8 task.
