# Operations contract

## Day 6 commands available now

Run from the project root. Python 3.13 is required. For a new checkout create the interpreter with `python3 -m venv .venv`. Inventory and collection use the standard library. Speech uses the pinned optional runtime. Run offline fixtures with `.venv/bin/python -m unittest discover -s tests`.

| Command | Behavior |
|---|---|
| `./yci enrol` | Bind the confirmed Toshiba UUID and create the matching marker. Already completed on this Mac. |
| `./yci discover @casarthakahuja --requests 8` | Start or resume the pilot. On a fresh workspace a handle, channel link, ID or name is accepted. A name returns candidates for confirmation by ID. |
| `./yci discover` | Resume with up to eight requests, at most five new pages per stream. The request limit is configurable from 1 to 30. After a complete pass the same command rebuilds from receipts. It does not start a fresh scan. |
| `./yci status` | Read the last published summary. It may lag a stopped run. |
| `./yci validate` | Rebuild the expected summary and exports in memory and compare against disk, with zero API requests. |
| `./yci metadata` | Complete up to five initial batches of 50 owned IDs each. Repeat until pending is zero. Completed batches are reused. |
| `./yci refresh` | Create or resume a dated UTC snapshot of video metadata. Repeat until pending is zero. Channel counters and inventory remain at discovery time. |
| `./yci report` | Generate reports/index.html offline from the initial snapshot. Add --snapshot YYYY-MM-DD for a dated snapshot. |
| `./yci validate --snapshot YYYY-MM-DD` | Verify the selected snapshot against its checksums and report coverage. Without the option validate the initial snapshot. |
| `./yci sample` | Freeze up to 12 picks for the selected snapshot, then print their IDs and coverage. Run after metadata is complete. |
| `./yci comments --requests 8 --max-comments 500` | Resume up to ten sample videos per run, prioritising the fewest completed pages. Repeat until all are complete or have a recorded gap or restriction. |
| `./yci comments --video VIDEO_ID` | Target one owned video. Totals in the response still cover the frozen sample. |
| `./yci comments --new-pass` | Start or resume a fresh UTC-dated full traversal. Repeat with the flag for the whole sample. Earlier passes remain separate until expiry. |
| `./yci import-text --video VIDEO_ID --source /path/to/file.vtt --language hi --origin manual` | Import an authorised file offline and indicate whether this candidate was selected. |

Use the ID from `./yci sample` in place of VIDEO_ID. For IDs beginning with a hyphen use `--video=VIDEO_ID`. The sample and snapshot are fixed, while comment and transcript coverage reflects the latest local work. Regenerate the HTML with `./yci report` after collecting or importing. The status command shows discovery only. For research coverage use `./yci validate`.

The key comes from YOUTUBE_API_KEY or the original PythonProject dotenv assignment. Only the matching variable is read into the client. The API ledger covers this engine alone. Quota errors pause the daily ledger. Other failures exit with the last valid page retained. Use Ctrl-C to interrupt and rerun discovery. The launcher serialises access, including status and validation. The lock and quota ledger are under .runtime.

The enrolled drive holds `yt-research/workspace/channels/<id>/`. The JSONL inventory includes membership edges. The CSV contains one row per ID. The reconciliation.json file lists unmatched IDs and incomplete streams. The initial pilot also includes a separate one-time playlist_check.json summary. Ownership is based on videoOwnerChannelId from playlist entries, pending metadata verification. A scanned status indicates pagination ended. It does not certify that every reference is public or that counts match.

## Future interfaces

The following commands are design targets only.

| Operator action | Proposed command | Expected outcome |
|---|---|---|
| Add subject | `yci add <handle-or-name-or-url-or-id>` | Show identity and require confirmation when ambiguous. Save one active ID. |
| Start or run a batch | `yci run --max-videos 10` | Preflight, reconcile, process a bounded batch and publish eligible progress. |
| One video | `yci run --video <id> --stage metadata` | Validate ownership and run only selected work and required prerequisites. |
| Monitor | `yci status` | Show lock, next work, backlog by stage, blocked causes, quota, disk, last success and latest valid report path. |
| Pause | `yci pause` | Persist pause across launches. Finish current safe unit. Continue mandatory expiry housekeeping. |
| Stop gracefully | `yci stop` | Drain current unit and exit. Next scheduled run may start. Use pause for a lasting stop. |
| Resume | `yci resume` | Clear pause, reconcile receipts and continue under the same lock. |
| Retry | `yci retry --failed --stage comments` | Requeue only eligible failures. Never bypass access denials or quota windows. |
| Refresh | `yci refresh channel`, `yci refresh metadata`, `yci refresh comments` | Recheck identity and new inventory, append eligible observations, or reconcile comments. |
| Validate | `yci validate` | Check schemas, receipt chains, hashes, timing, expiry, duplicates, free space and audio cleanup. |
| Regenerate | `yci report` | Rebuild HTML from eligible local data only. Open the path shown by status in a browser. |

## Storage profiles

1. **Develop locally.** Resolve the project root as `/Users/admin/code/vipul/yt-research`. Use its `.venv/`, `models/`, `.runtime/` and `workspace/dev/`. Reserve 10 GiB of internal disk and cap development data at 2 GiB. The Toshiba drive can stay disconnected.
2. **Provision faster-whisper medium.** Run `./yci stage-model` to stage or verify the four files of the [verified local snapshot](EXISTING_ASSETS.md#installed-transcription-job). Only local speech requires the weights.
3. **Enrol the Toshiba at execution time.** Identify the mounted disk and measure available space. The initial check found 771.8 GB free at `/Volumes/TOSHIBA` on exFAT. Check the filesystem, write permissions and available reserve. Record a stable volume identifier and a unique marker in a dedicated `yt-research/` directory on the confirmed disk. Never use the volume name alone. Test sync, atomic rename and recovery on disposable files. No formatting or modification of unrelated contents.
4. **Select execution explicitly.** Set the data workspace to `<verified Toshiba mount>/yt-research/workspace/`. Use it for all channel data, task receipts, API pages, audio windows, logs and reports. The launcher and models stay on the Mac mini. Run the same checks for manual and scheduled execution. Abort on mismatch or removal. Only content-free health information and control state stay in the local runtime directory.
5. **Keep development separate.** Start with a clean execution workspace. Never import synthetic records. If eligible real pilot data needs transfer later, pause writers, copy to staging, verify hashes, expiry and receipts, then activate the verified copy. Do not erase the original automatically.

## Transcript methods

Day 4 accepts UTF-8 files up to 16 MiB. Save pasted text as TXT. SRT and VTT carry timed cues. Use `--method yt-dlp` for existing authorised SRT/VTT exports or `--method youtube-transcript-api` for a JSON array of text, start and duration in seconds. These options describe locally supplied files and never start a downloader. The default method is file. Set origin to manual, automatic or unknown. The default language is und. The selector favours a metadata language match, manual origin, timed coverage and then newer candidates. Inspect language and coverage before using a transcript for analysis.

The remaining acquisition design follows the architecture. Keep each original, timing, method and input hash. Use faster-whisper medium only if usable text is missing and permitted audio exists. Preserve prior validated work on restart. File import and local speech recognition can run without a Google key. See [transcript sources](ARCHITECTURE.md#transcript-acquisition-and-speech-recognition).

## Local speech worker

On this Mac the runtime and weights are already installed. To reproduce the setup in a fresh project environment, use Python 3.13 on Apple Silicon, install the pinned dependencies below and stage the cached model. Staging uses APFS copy-on-write clones with independent inodes, dereferences the source files, checks SHA-256 and enforces the 10 GiB internal reserve. The original cache and launchd job stay intact.

```sh
.venv/bin/python -m pip install --only-binary=:all: -r requirements-speech.txt
./yci stage-model
./yci transcribe --video=VIDEO_ID --source /absolute/path/recording.m4a
./yci validate
./yci report
```

Replace VIDEO_ID with the matching owned video and supply audio you have permission to process. The command rejects video tracks and never fetches media. Use `--language hi` or `--language en` to supply a hint. The default is automatic detection. Existing selected captions skip speech. No background task is installed.

The worker checks the configured system transcription watcher before each new window and between returned segments. A busy watcher, exhausted daily budget, or missing drive pauses progress. Repeat the same command to resume. The budget counts attempted audio including overlap, up to 30 minutes per Asia/Kolkata day. A completed window is free to replay. FFmpeg decodes mono 16 kHz samples into RAM. Five-minute cores include one second of context on each available side. A word belongs to the core containing its midpoint. Source files are never deleted.

Use `.venv/bin/python -I tools/smoke_speech.py` for the three synthetic language samples and `.venv/bin/python -I tools/smoke_resume.py` for a short real-decoder interruption test. Both use temporary project development folders and the same daily speech budget. No test writes to the channel folder. Inspect the original audio before relying on Hindi or mixed-language output.

## Per-video research

`./yci analyze-demo` builds a synthetic example under `workspace/dev/day6/`. Open index.html for the findings, review.json for a complete input example, and chart.png for the reference image. Its fixture expiry applies only to that original synthetic material.

To review an owned video, prepare a UTF-8 JSON file with its video_id, scope set to independent-local-research, a permission reference or description covering local analysis and report excerpts, and an expires_at timestamp with a timezone. Supply at least one of the following fields.

| Field | Input |
|---|---|
| title | An independently supplied title. |
| transcript_id | The currently selected candidate ID. The import-text response returns candidate. For an existing selection, see videos/<id>/transcript.json. |
| thumbnail_sha256 | SHA-256 of the independently supplied PNG or JPEG. Pass the file with --thumbnail on the first import. |

Labels are optional. The [rubric](prompts/video-review-v1.json) lists categories, allowed tags and reviewer questions. A text label contains code, a zero-based cue index (zero for a title), a zero-based Unicode character offset within the cue, and the exact quote, up to 240 characters. A thumbnail label contains code and region as [left, top, right, bottom] from 0 to 1. Use tag for a supported classification. The report displays cue numbers starting at one. Transcript links use the start of the cited cue.

```sh
./yci analyze --video=VIDEO_ID --source /absolute/path/review.json --thumbnail /absolute/path/image.png
./yci analyze --video=VIDEO_ID
./yci validate
./yci report
```

Omit --thumbnail for a text-only packet. Running analyze without flags checks the frozen sample. Each completed video result is published with one atomic pointer update. Rerunning the same packet reuses its chunks. A changed selected transcript needs a packet bound to the new candidate ID. Use `./yci withdraw-review --video=VIDEO_ID` to disable the active review and rebuild the dashboard. If the rebuild is interrupted, repeat the command. Rebuild or remove static reports by the earliest displayed expiry. Historical cache deletion remains part of the retention backlog.

The default extraction identifies numeric title text, question marks, and the first and last supplied transcript passages. Reviewers assign semantic tags. The validator checks exact textual anchors and image identity and geometry. Assessing whether a cited passage or image region supports a human interpretation remains a reviewer task.

## Future scheduled deployment

Keep the API credential outside version control in a dedicated restricted secret store. Never reuse another application's dotenv file wholesale or paste secrets in chat. Configure storage path, volume identity, free reserve, enabled sources, permissions, per-run budgets, retries, model paths and schedules in local overrides. See [proposed limits](IMPLEMENTATION_PLAN.md). Validate with network and paid providers disabled first. No secrets in process arguments, plists, logs, errors or reports.

Use a separate user LaunchAgent with absolute interpreter, working directory and config paths. Proposed calendar is hourly at minute 40 with RunAtLoad. Change the schedule through the project's reviewed plist template and validate it before reloading only the new label. Check the agent after login and a controlled restart. A user agent cannot run before login. A sleeping or powered-off machine does no work. Reconcile overdue work on the next available launch without replaying every missed tick. See Apple's [scheduling guidance](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/ScheduledJobs.html) and [agent lifecycle](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/CreatingLaunchdJobs.html).

Automatic restart after power failure currently reads off. If unattended boot is desired, the owner can review **System Settings → Energy Saver / Energy → Start up automatically after a power failure** if offered on this Mac. See [Apple's desktop energy settings](https://support.apple.com/en-za/guide/mac-help/-mchlp1168/mac). Boot, disk unlock, login and external-drive availability are separate prerequisites. No changes made. See the [recovery procedure](RECOVERY_GUIDE.md).

Use CPU, `int8_float32`, six threads and beam size 5. The existing watcher forces English. For channel research use automatic language detection unless a language hint is supplied. Keep one speech job active and defer when the existing watcher is transcribing. Keep text and vision inference disabled pending separate validation. External inference requires approval and a hard spending ceiling.

To add analysis, define permitted inputs, evidence schema, version, deterministic cache key, validation fixtures, stage dependencies, budget and report disclosure. Test with absent, expired and adversarial input. Update the dictionary, provenance, limitations and progress with each release.
