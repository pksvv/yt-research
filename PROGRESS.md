# Project progress

## 8 December 2026 · Day 1

**Day 1 status** Discovery and planning complete.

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

The architecture was subsequently approved. See the Day 2 entry below.

## Pilot verification

On 8 December 2026, a search of 1,713 source and configuration files found one YouTube key assignment in `/Users/admin/PycharmProjects/PythonProject/.env`. A single public channels.list lookup for the user-supplied [@casarthakahuja](https://www.youtube.com/@casarthakahuja) returned HTTP 200 and resolved the channel. Resolve the handle again at execution. The credential stayed in its original location. No inventory or comments were requested.

The external USB drive mounted at `/Volumes/TOSHIBA` is writable exFAT with 771.8 GB free (718.8 GiB). A volume UUID is available. Two temporary records passed file sync, full sync, replacement, directory sync and read-back. The probe removed its temporary directory. Enrolment and recovery after interruption remain pending.

## 8 December 2026 · Day 2 inventory

Architecture approved. Initial repository commit 280ef5a and discovery implementation d441e39. The local CLI uses the enrolled Toshiba drive with an isolated Python environment and a project lock. The existing key is read at runtime.

The first scan covered 76 list pages. Seven public playlists plus the uploads feed yielded 3,519 video references, including 1,694 repeated references. The 1,825 distinct IDs include 1,817 with matching uploader, equal to the channel's reported public count. All eight remaining IDs appeared only in playlists. A single public videos.list check returned zero records for those eight. Their underlying status is unknown. The aggregate check is in playlist_check.json. No per-video enrichment has run for the 1,817 uploads.

The first scan used 77 list requests including channel resolution plus one reconciliation request. Validation independently reconstructed the inventory from receipts with zero API calls. Eleven offline tests passed covering interrupted writes, cursor restart, corrupt pages, repeated discovery, ownership, missing or changed volumes, lock contention and request limits. The tests use temporary files and simulated volume changes. Physical disconnect and restart tests remain pending.

The pilot data is under /Volumes/TOSHIBA/yt-research/workspace/channels/UCzHDKR4zchL8NbFWMKgR0BQ/. Its 21-day cutoff falls on 29 December 2026. Refresh or remove the pilot before then. Automatic expiry cleanup is pending. Next milestone is metadata snapshots and the initial static report.

## 8 December 2026 · Day 3 metadata and local report

All 1,817 owned video IDs returned a public record matching the target uploader in 37 paced videos.list requests. Metadata receipts live in snapshots/initial/. The static report was built offline at reports/index.html inside the channel folder. Channel counters use discovery time. Rankings use lifetime public views across mixed formats. Comment text and transcripts are not part of this snapshot.

Fourteen automated tests passed. The metadata tests check partial resume, zero versus null, separate snapshots and corruption detection. HTML tests cover zero and partial inputs and unsafe titles. Offline Chrome checks at 390 and 1280 pixels verified 1,817 table rows and no page overflow with the table expanded or collapsed. Scheduled runs and automatic expiry remain pending.

## 8 December 2026 · Day 4 sample and comments

The initial sample contains three recent releases, three pairs matched by publication month and duration group, and three additional format or period picks. It includes a broadcast. This is a coverage test, unsuitable for channel-wide audience estimates.

All 12 videos reached the end of pagination across 56 saved response pages. The 442 distinct top-level comments reported 80 replies in aggregate. The separate reply traversal returned 80 replies, including two identifiable creator replies. Offline validation checked reconstructed revisions against JSONL files. Repeating collection made zero API calls and kept counts unchanged. The report shows only aggregate counts and per-video coverage. The full inventory and sample rendered at 390 and 1280 pixels without page overflow.

None of 1,817 records had a positive caption flag. No authorised channel transcript or audio was supplied. Offline fixtures tested TXT, SRT, VTT and timed JSON exports, including Hindi and overlapping cues. The pilot has zero selected transcripts. No audio was downloaded or transcribed.

24 offline tests passed, including an abrupt subprocess exit after a comment receipt, recovery after a terminal cursor write, a 1,200-reply parent, edited comments and corrupted text. Next is Day 5 local faster-whisper medium integration and interrupted-window recovery. The 29 December pilot cutoff still applies.

## 9 December 2026 · Day 5 local speech and recovery

Verified the launchd worker and staged only its faster-whisper medium model in the project root. The installed speech runtime uses faster-whisper 1.2.1, CTranslate2 4.7.1, CPU int8_float32, six threads and beam size 5. No launchd job was installed or changed. Fresh input windows use local FFmpeg and RAM. The original audio remains untouched. No pilot video or audio was downloaded.

| Synthetic fixture | Audio duration | Wall time including model startup | Result |
|---|---:|---:|---|
| English, detect language | 4.68 s | 30.32 s | Detected English and reproduced the reference sentence. |
| Hindi, explicit Hindi hint | 4.07 s | 11.46 s | Wrote Devanagari but several words differed substantially. |
| Hindi and English, detect language | 4.25 s | 13.16 s | Detected English, preserved the English sentence and misheard the Hindi phrase. |

These are short synthetic quality checks. Peak process RSS across the three runs was 1,890 MiB. Replays decoded zero windows. A real two-window test with an empty temporary home exited after the first durable receipt. Restart decoded only the remaining window, preserved the first receipt byte-for-byte and left no worker-created audio file. The deliberately killed Python process emitted a resource-tracker warning for a semaphore during cleanup. This was a process-exit test, not a physical power-loss test.

33 automated tests passed. The speech tests include source changes, corrupt model and window checksums, a missing model, disk reserve, daily budget, watcher contention, caption priority, silence and word ownership across an overlap. The Toshiba pilot still has zero real transcripts. Day 6 can proceed with evidence-linked chunks and manual labels on fixtures.

## 11 December 2026 · Day 6 evidence and per-video research

Implemented local analysis, claim categories, reviewer tags, source and permission checks, chunk reuse and per-video synthesis. Each finding cites a text span or a verified thumbnail region. Results distinguish deterministic observations and human interpretations. Time links preserve the original cue start. Source selection changes, permission expiry, rubric changes and withdrawal suppress obsolete findings on the next report build.

The synthetic rainfall lesson yielded eight findings across three chunks. Replaying it reused all three. The Toshiba run checked all 12 sampled videos and found zero with eligible research inputs. Analyze, validate and report each completed with zero API calls. The pilot report continues to show 1,817 owned videos, 442 collected top-level comments and 80 replies.

41 tests passed. Day 6 tests exercise cross-chunk Hindi text, scoped cache reuse, evidence mismatches, hostile source text, corrupt receipts and images, interrupted publication, expiry, changed source selection and the full CLI withdrawal flow. The next scheduled milestone is channel synthesis and a supervised scheduler trial. Real transcript coverage, source retention cleanup and physical restart testing remain open.

Offline Chrome checks at 390 and 1280 pixels verified the eight demo findings, the thumbnail preview, the empty pilot findings section and page widths.

## 12 December 2026 · Day 7 channel strategy and manual orchestration

The Toshiba report now includes matched research pairs, distinct-video evidence counts and a proposed 30-day calendar. The live pilot has 1,817 owned videos, 12 sampled videos, 442 top-level comments and 80 replies. Zero sampled videos have supported findings, so the calendar has zero filled slots. A synthetic case demonstrates a cited opportunity and a test with 31 eligible topics fills 30 distinct days.

The manual controller shares one lock and one request budget across stages. Run state records stage, timestamps, completion, coverage and bounded retry status. Known expired pilot files and expired or withdrawn review outputs have previewable, journalled cleanup. The first live preview found zero files due. The cutoff is 29 December 2026 at 10:42 IST. Unit tests exercise cleanup after an interrupted delete and preserve unrelated files.

Two separate macOS launchd worker starts produced completed offline runs and the temporary trial label was unloaded. Both plist variants passed plutil validation. The persistent hourly service was not installed. Controlled hardware reboot/login, physical HDD reconnect and longer monitored operation remain open. See MANUAL_RUN.md for operator steps, troubleshooting, service lifecycle and the stage diagram.

Both the normal manual trigger and the offline trigger completed the live pilot with zero additional API calls. Browser checks at 390 and 1280 pixels verified all three matched pairs, working internal evidence links, an empty live calendar and the one-idea synthetic calendar. The suite passed 48 tests, including scheduled retry, resume after drive availability, retention replay, withdrawn editorial excerpts and distinct 30-day calendar slots.
