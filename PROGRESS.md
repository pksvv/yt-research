# Project progress

## 8 December 2026 · Day 1

**Status** Discovery and planning complete. Awaiting architecture approval. The project contains planning documents only.

- Located existing API, transcription, prompting, scheduling and durability components. Recorded working-copy differences and selected sources.
- Ran 30 transcript tests, eight job tests and 12 transfer/recovery tests successfully. Two unrelated media-download tests were excluded.
- Reproduced the one-page comment and flattened-caption limitations on synthetic inputs. Verified a cached local speech model without any channel content.
- Checked Mac storage, power, scheduler and Python environment details. Reviewed official API quotas, source permissions and data-lifetime rules.
- Prepared the architecture, dictionary, capacity model, persistent backlog and proposed recovery and operations procedures.

**At initial discovery** No API credential used, no channel selected, no paid call, no new scheduled job, no power change and no Git changes to source projects. Generated research reports and channel data do not exist.

## 8 December 2026 · Architecture revisions

The [architecture](ARCHITECTURE.md) now includes six diagrams. Added the Mac mini development and Toshiba execution profiles, a project-local model and code requirement, and a multi-method transcript workflow. The backlog now covers model isolation, candidate selection and drive enrolment. The Toshiba capacity was verified in the later pilot check. No models have been copied or downloaded.

## 8 December 2026 · Speech model confirmed

The installed launchd watcher and its last three model-load records agree on faster-whisper medium, CPU, int8_float32 and six threads. Its source sets beam size 5 and English. The revised plan keeps multiple caption sources and only this speech model. Correctness, multilingual input, cleanup and restart checks replace decoder comparisons. No existing service was changed.

**Next milestone** A01 approval, then R01, R02 and R03 in [the backlog](TASK_BACKLOG.md). Use synthetic data first. The Toshiba is needed for R07 and execution, with no dependency on it for development.

## Pilot verification

On 8 December 2026, a search of 1,713 source and configuration files found one YouTube key assignment in `/Users/admin/PycharmProjects/PythonProject/.env`. A single public channels.list lookup for the user-supplied [@casarthakahuja](https://www.youtube.com/@casarthakahuja) returned HTTP 200 and resolved the channel. Resolve the handle again at execution. The credential stayed in its original location. No inventory or comments were requested.

The external USB drive mounted at `/Volumes/TOSHIBA` is writable exFAT with 771.8 GB free (718.8 GiB). A volume UUID is available. Two temporary records passed file sync, full sync, replacement, directory sync and read-back. The probe removed its temporary directory. Enrolment and recovery after interruption remain pending.
