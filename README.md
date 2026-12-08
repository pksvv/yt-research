# YouTube Channel Intelligence Engine

**Decision brief · 8 December 2026 · discovery complete, implementation in progress**

Build a local, restartable Python tool in this workspace. Start with one confirmed channel and return a usable inventory and static report before attempting expensive work. The first pilot can run without a paid model, video downloads, a database or a new cloud deployment.

## Storage and transcription

All engine code, dependencies, model weights and model caches belong under `/Users/admin/code/vipul/yt-research`. Development uses internal storage. Execution targets the Toshiba HDD. On 8 December the mounted exFAT volume had 771.8 GB free and passed a temporary write, sync and replace test.

The [storage diagram](docs/diagrams/placement.png) shows the two profiles. The [transcription diagram](docs/diagrams/transcription.png) shows how permitted captions and manual imports take priority. If usable text is missing, faster-whisper medium can transcribe authorised audio.

## What the investigation changes

- **Reuse the tested parts.** Thirty transcript tests and twenty job/storage tests passed. The two transcript packages differ by one live-link pattern after normalising imports. Keep a single package with timing fixes. Extract Model Vault's durable write and drive checks.
- **Repair the API collector.** The existing Google client maps a video's metadata. A fixture proved that it skips subsequent comment pages and all replies. Channel discovery, reliable ownership checks, reply reconciliation and durable stage orchestration need new work.
- **Reuse the scheduled transcription setup.** The loaded launchd job and its logs confirm faster-whisper medium on CPU. Only this speech model is in scope. Its project-local copy requires about 1.43 GiB. [Verification details](EXISTING_ASSETS.md#installed-transcription-job)
- **Separate public inventory from deeper analysis.** A public API key does not grant caption download rights. Keep time-limited public data, check eligibility before analytics and accept independently supplied material with appropriate rights. See [source conditions](ARCHITECTURE.md).
- **Preserve the originals.** Local changes and untracked modules matter. No source was moved, no existing project or schedule was edited and no channel was collected.

## Decisions

1. Approve the [architecture](ARCHITECTURE.md) and use this existing yt-research directory as the dedicated Git repository after approval. First milestone is an offline storage and recovery test.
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

There is no executable engine yet. The report, 30 original ideas and 30-day calendar require eligible channel evidence after approval.
