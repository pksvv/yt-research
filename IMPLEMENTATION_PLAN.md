# Implementation and capacity plan

**8 December 2026 · implementation in progress**

The architecture is approved. The Day 4 pilot has completed comment pagination and tested offline text imports. Day 5 staged and tested the local medium speech worker. Day 6 delivered per-video evidence capture, manual labels and cache validation. The pilot still needs eligible inputs for storytelling analysis. Day 7 delivered a partial strategy report, manual controller and two supervised offline LaunchAgent runs. Day numbers identify milestones. See the backlog for current implementation status.

## Delivery sequence

| Day | Work and dependencies | Evidence required to exit |
|---|---|---|
| 1 | Scoped repository and machine discovery, offline validation, source policy review and design. | [Asset record](EXISTING_ASSETS.md), [reuse decisions](REUSE_MATRIX.md), architecture, dictionary and backlog available for approval. |
| 2 | After approval initialise the dedicated project, exclusions and provenance. Implement storage, quotas, checkpoint receipts, resolver and inventory with synthetic fixtures first. | Cold restart, ambiguous name, duplicate and changed playlist tests pass. Only then use an approved credential and confirmed channel for a small read on the verified execution drive. |
| 3 | Batch metadata, snapshot retention, reconciliation and first static HTML. | Missing and zero values differ, partial dashboard works, rerun reuses outputs, expired records disappear. Show reviewed basic statistics where permitted. |
| 4 | Thread and reply pagination, timed imports and per-method transcript selection. Select a balanced pilot of up to 12. | Deep replies, edits, disabled comments, cursor expiry, VTT/SRT and unverifiable text cases pass. Report source availability. |
| 5 | Stage only faster-whisper medium under the project root. Test speech fallback, cross-window timing, deletion, interruption and disk checks. | A valid caption skips audio. A missing model blocks speech only. Recovery preserves timed segments and removes temporary audio. |
| 6 | Adapt evidence prompts and title/thumbnail rubrics. Implement validated chunk, synthesis and cache contracts. | Repeated inputs hit cache. Untrusted text cannot issue commands. Unsupported claims fail validation. Use fixtures/manual labels until a suitable model and rights exist. |
| 7 | Channel synthesis, opportunity report and supervised launchd trial after operational tests. | Evidence links, limitations, coverage and originality reviewed. Agent tests require installation approval. No unattended mode until restart test passes. |
| 8 to N | Alternate new content, remaining historical work, report regeneration, refresh, retention and quality audits. | Re-estimate nightly. Finish the first pass when every in-scope stage is complete or has an explicit reason, with partial and blocked counts visible. Refresh remains ongoing. |

Each milestone maps to [task IDs](TASK_BACKLOG.md). Make separate commits for project safety, storage, discovery, metadata/reporting, conversations, speech, analysis and scheduling. Do not commit data. Offline development runs on the Mac mini without the Toshiba HDD. The first live execution waits for credentials and verified Toshiba storage.

## Resource controls for the pilot

| Control | Proposed initial setting |
|---|---|
| One run | At most 20 minutes, 10 videos for deeper work, 500 comment/reply items, one worker. Inventory and metadata use independent page/batch limits, 5 pages per source and 5 batches per run. |
| Daily API ledger | 1,000 shared-list units per Pacific day including a reserved 100 for refresh/recovery. At most five channel searches per day. Lower to actual available project quota. |
| Speech | One faster-whisper medium worker on CPU, `int8_float32`, six threads and beam size 5. Initially allow 30 audio minutes per local day. Start with five-minute windows and two seconds of overlap. |
| Storage | Development uses a 2 GiB data cap and 10 GiB internal free-space floor. Execution uses the verified Toshiba workspace with its own free-space check. Preserve the internal floor for models and code. No thumbnail binaries by default. |
| Inference | External spend USD 0, external tokens 0, local generative inference disabled until a model is verified. Cache model outputs when permitted. |
| Scheduling | Manual first. Proposed hourly at minute 40 after login, run at load, no overlap or catch-up burst. Recheck the existing transcription worker and memory before speech. |
| Failure | Heartbeat every 30 seconds, investigate after five minutes and exclusive ownership check. Four total attempts for transient errors, full jitter from 30 seconds doubling to a 30-minute ceiling, honour longer server delays. |

## Quota and elapsed time

Google's [quota table](https://developers.google.com/youtube/v3/determine_quota_cost) lists default buckets of **10,000 units/day for general methods**, **100 search.list calls/day** and **100 videos.insert calls/day**. Reset is midnight Pacific using America/Los_Angeles, including daylight saving changes. This read-only engine never inserts videos. The actual project's available quota takes precedence. Each additional page and failed request can consume quota.

| Operation | Planning charge |
|---|---|
| Channel lookup, playlists, playlist items, video details, comment threads, replies | One unit per list request. Budget requests even for empty responses. |
| Ambiguous name | One search call per result page, then confirm and look up ID. No search for a known handle or ID. |
| Authorised captions only | 50 units to list tracks plus 200 per download. Avoid speculative checks on third-party videos. |

Let P(n,b) = max(1, ceil(n/b)) for a collection that must be queried. Let U be upload rows, L public playlists, Mᵢ the rows of each additional playlist and V unique IDs for enrichment. Initial shared units are approximately **1 + P(U,50) + P(L,50) + sum P(Mᵢ,50) + ceil(V/50)**. Exclude repeat uploads playlist traversal. Add extra calls for sparse pages, retries and verification. For each in-scope video budget P(top-level threads,100), then ceil(replies/100) per parent with replies. A single total comment count cannot predict these costs.

**Illustration, not a channel estimate.** A confirmed handle, 1,000 uploads, ten other playlists of 50 rows each and no extra unique videos cost about **52 general units** before comments. At one request every two seconds, the dispatch budget is about 104 seconds plus latency and any scheduled gaps. With five metadata batches per run, 20 batches require at least four runs. Example comments across 1,000 videos with 120 threads each and ten parents per video each having two replies require about 2,000 thread calls and 10,000 reply calls. At 900 normal units/day the 12,052-unit initial workload needs **at least 14 active quota days**. At 500 comments/run the 140,000 items also need **at least 280 runs**. Actual pagination and the ten-video cap can add runs. No promised finish date.

For a measured channel, compute the lower bound as the maximum of remaining requests / usable daily quota by bucket, items / observed daily throughput, speech minutes / enabled daily minutes, and eligible model tokens / measured daily capacity. Round each positive term up. Add offline time, retries, competing jobs and dependency delays. Report blocked stages separately with unknown ETA when capacity is zero. Re-estimate from successful runs using median and slower recent rates. Reserve refresh capacity even during backfill.

**Speech.** Count only recordings without usable text that have permitted audio. Under the proposed 30-minute daily budget, 100 eligible ten-minute recordings would require at least 34 active days. This is a budget calculation. The plan has no model comparison or speed target.

## Disk and cost model

**Development on the Mac mini.** About 18 GiB was available internally. Leave 10 GiB free after estimated writes. Within the remaining space, budget up to 2 GiB for development data and preflight the project environment, models, staging files and caches separately. This limit applies to disk usage. The 8 GiB of unified memory constrains concurrent processing.

**Project-local speech model.** Stage only the watcher’s faster-whisper medium snapshot in `<root>/models/faster-whisper/medium/<revision>/`. Budget about 1,459.7 MiB (1.43 GiB) for the four model files plus environment and temporary staging space. Preserve original caches and verify the project copy offline. No alternate weights or automatic downloads.

**Execution on the Toshiba HDD.** The USB exFAT volume at `/Volumes/TOSHIBA` had 771.8 GB (718.8 GiB) free on 8 December. A disposable sync and replace probe passed. Verify the volume identity and dedicated workspace, run filesystem and interruption tests and set the drive reserve before the first collection. The development cap does not carry over. Keep code, environments and models under the original project root on the Mac mini. Never assume the previous Model Vault target identifies this drive.

| Illustrative quantity | Assumption | Approximate payload |
|---|---|---|
| 1,000 video records | 20 KiB each including selected metadata and provenance | 19.5 MiB |
| 30 daily observations | 1 KiB per video per observation, subject to expiry | 29.3 MiB |
| 140,000 comments and replies | 1 KiB each including IDs and minimal fields | 136.7 MiB |
| 1,000 timed transcripts | 100 KiB each if eligible | 97.7 MiB |
| Combined core | About 283 MiB before page shards, indexes, revisions, intelligence, exports and filesystem overhead | Allow roughly 0.83 GiB at 3× core as a starting estimate, then measure actual disk blocks. |
| Temporary PCM window | 16 kHz mono signed 16-bit, five minutes | 9.2 MiB plus overlap and decoder overhead |

The table assumes one transcript candidate per video. Each additional full set of 1,000 comparable candidates adds about 97.7 MiB before overhead. The 3× factor is a planning assumption. Many tiny receipt files can dominate. Measure allocated blocks after the pilot and project by video, reply density and retention. Exclude optional thumbnails, new models and environment installation from the core illustration.

**External spend.** Plan USD 0 in new paid API/model charges, with no paid fallback. Verify the existing project's quota and billing before enabling it. Existing hardware, electricity, network and any new disk are excluded. For a future explicitly approved provider, reserve worst-case input and output tokens at the approved price per million, plus audio minutes or image fees if applicable. Reject work that would breach either budget. No price or access assumed.

## Main risks and responses

Third-party caption rights can make deep coverage sparse. Offer permitted imports and display the coverage gap. High reply fan-out can dominate quota. Measure parent counts early. Expiry can overtake collection, so use a rolling sample and refresh before expanding. New uploads shift page boundaries, requiring overlap and reconciliation. Existing workers compete for 8 GiB of memory, so use one heavy process and defer under pressure. An absent mount, disabled restart, delayed login and lost internet can extend N. Untracked source changes can disappear, so fingerprint and preserve approved extracts promptly after sign-off.
