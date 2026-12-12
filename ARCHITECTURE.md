# YouTube Channel Intelligence Engine

**Architecture proposal · 8 December 2026 · approved**

Start with one Python process, one channel, one writer and ordinary files. The first useful result is a verified inventory with a partial HTML report. A video without usable text still contributes eligible metadata. An interrupted run loses at most its uncommitted unit under normal filesystem behavior. Storage failure still requires backups.

**Day 5 implementation.** The manual CLI now covers discovery, metadata, a frozen sample, comment and reply pagination, authorised local transcript imports and HTML publication. The [pilot dictionary](DATA_DICTIONARY.md) identifies implemented files. The diagrams include planned stages. The speech worker runs manually on an authorised local file. It checks the watcher before inference, decodes bounded PCM windows in RAM and writes checksummed text receipts to the enrolled drive. Live caption providers remain inactive. The controller and on-demand launchd trial are implemented.

## Day 7 orchestration

Manual runs and the launchd worker use the same project launcher. Control state and service logs live under .runtime on the Mac. The engine validates channel receipts on the Toshiba before publishing one atomic report containing channel strategy and the opportunity calendar.

```mermaid
flowchart LR
    T["Terminal or launchd"] --> W["Single writer and enrolled drive"]
    W --> X["Retention and pause check"]
    X --> C["Shared API and time budget"]
    C --> S["Discovery, metadata and sample comments"]
    S --> A["Per-video evidence"]
    A --> R["Channel strategy, calendar and HTML"]
    W --> H["Run status on Mac"]
    R --> H
```

The [manual guide](MANUAL_RUN.md) describes the exact stage order, controls, retry policy and physical restart acceptance procedure.

## Per-video research

The Day 6 CLI validates independently supplied review material and publishes cited observations and reviewer interpretations. Each result binds the input, scope, prompt, engine and schema to the chunks used for that video.

```mermaid
flowchart LR
    A["Review packet and permission"] --> B{"Current and eligible?"}
    S["Selected cues, supplied title or local image"] --> B
    B -->|Yes| C["Validate quotes, cue offsets and image regions"]
    C --> D["Read or write per-chunk findings"]
    D --> E["Deduplicate findings and commit video result"]
    E --> F["Recheck scope and sources on report build"]
    B -->|Source gap| G["Record coverage in the report"]
    F --> H["Display quotations, timestamps and image references"]
```

## System overview

![A manual command or scheduled job starts one Python process. It checks storage and budgets, accepts permitted inputs, processes them locally and builds reports from validated files.](docs/diagrams/system.png)

**Figure 1.** Manual and scheduled runs share the same controller and lock. The dashed line connects the controller to its local controls, which remain available even if the data drive is disconnected. [Open the editable SVG](docs/diagrams/system.svg)

## Mac mini development and Toshiba execution

![The Mac mini holds the project, all engine code, environments and model files. Development uses its internal disk. Execution writes channel work only to a verified Toshiba HDD.](docs/diagrams/placement.png)

**Figure 1B.** Changing the data location leaves the code and models in place. The engine runs on the Mac mini in both profiles. [Open the editable SVG](docs/diagrams/placement.svg)

**Project root** is `/Users/admin/code/vipul/yt-research`. Keep all engine code, adapted helpers, prompts, project dependencies, model files, tokenizers and model caches under this directory. Only the channel workspace changes location. The 8 GiB of unified memory is for processing. Persistent development files use the internal disk.

| Location | Development | Execution |
|---|---|---|
| Project code and environments | `<root>/src`, `scripts`, `tests`, `prompts`, `config` and `.venv` | Same project root on the Mac mini |
| Model files | `<root>/models/faster-whisper/medium/<revision>/` and `<root>/models/cache/` | Same verified files on the Mac mini |
| Local controls | `<root>/.runtime/` for the shared lock, pause flag, budget ledger and content-free diagnostics | Same location, even when the drive is absent |
| Channel workspace | `<root>/workspace/dev/` for fixtures and bounded development runs | `<verified Toshiba mount>/yt-research/workspace/` for channel records, receipts, reports, logs and temporary audio |
| Capacity | About 18 GiB free at discovery. Proposed 10 GiB internal reserve and 2 GiB development data cap. | Measured 771.8 GB free on the exFAT Toshiba. Recheck identity and free bytes on each run. The development cap does not apply here. |

Resolve the root from the installation, independent of the launch directory. Copy only selected assets after approval, materialising any model-cache symlinks as regular files. Record provenance and verify hashes. Route library caches into the project before importing model packages. Load explicit local paths offline. Reject missing files, links escaping the project, global model-cache fallback and implicit downloads. Keep local environments and weights out of Git. System Python, macOS and installed system tools remain host prerequisites.

Select the profile explicitly. Development works with the HDD unplugged. Execution requires the enrolled Toshiba volume, independently of Model Vault. Check volume identity, mount, marker, free space and write safety before creating any data path. Hold a verified directory handle and stop on disconnect. Never substitute the internal disk for a missing execution drive. Keep payloads, temporary writes and their checkpoint receipts on the same volume. See [drive setup](OPERATIONS.md#storage-profiles).

## Acquisition and analysis boundaries

The [YouTube Developer Policies](https://developers.google.com/youtube/terms/developer-policies) govern API access, aggregation, scraping, audiovisual content, storage and derived data. Design around source permissions before acquiring content. The following are proposed conservative defaults for this project.

| Source | Allowed path in this design | Storage and downstream use |
|---|---|---|
| Public Data API v3 | Key scoped to this project and API. Request limited public fields. Show attributed source values, links, target inventory and operational coverage. | Refresh or delete limited non-authorised data within 30 days. Expire each old statistical observation within 30 days even when a new value is fetched. No perpetual public archive. |
| Basic arithmetic | Google's [compliance guide](https://developers.google.com/youtube/terms/developer-policies-guide) gives examples including totals, averages, sorting and raw trends. | Enable only reviewed examples within the applicable aggregation rules. Default to direct public fields and operational counts where scope is unclear. No proprietary scores or unsupported proxies. |
| Accepted analytics use case | Only enable covered ratios, tagging, comment sentiment and longer history after confirming the project's applicable permissions and amendment. | The [additional policies](https://developers.google.com/youtube/terms/derived-metrics-policy) allow eligible statistical and derived records up to 36 calendar months for accepted use cases. Titles, descriptions and comment text remain on the 30-day cycle. No sensitive profiling. |
| Authorised captions | Use OAuth only with applicable rights. [captions.list](https://developers.google.com/youtube/v3/docs/captions/list) is a track listing. [captions.download](https://developers.google.com/youtube/v3/docs/captions/download) requires permission to edit captions. | Record grant, scope, expiry and revocation. Public playback and a caption flag do not grant programmatic download access. Do not try other endpoints to bypass denial. |
| Independently supplied materials | Rights-cleared transcript, caption file, image, audio or separately licensed research data, with documented permitted use. | Apply that source's own retention, analysis and export conditions. Keep provenance separate. Do not reclassify API data through export or use scraped inputs. |

No scraping, browser cookies, video downloads, YouTube audio isolation or attempts to bypass denied access. Existing third-party caption adapters are inventoried below. Their YouTube network paths stay disabled unless the specific access method is expressly permitted. No paid provider, external model call, model training or background service by default. Before a live pilot, verify the project's credentials, applicable YouTube notices, attribution, consent and deletion process. User approval of this plan cannot grant platform permissions.

Use a small policy check at collection, read, analysis and export. Every artefact inherits source restrictions and earliest expiry unless explicitly entitled to a different lifetime. Cover raw pages, state containing API IDs, generated HTML, CSV, caches, logs, temporary files and copies. Keep logs operational. Plan refresh at day 21 and removal before expiry with a safety margin. If prolonged downtime would leave expiring data unattended, avoid persisting it until timely cleanup is assured. Sweep before resume and refuse expired inputs. Remove or rebuild dependent outputs on deletion. An offline machine cannot guarantee a timed purge.

## Storage and video identity

![A channel has playlists and a video inventory. Membership records link multiple playlist items to one video ID, which owns its metadata, conversations, transcripts and findings.](docs/diagrams/storage.png)

**Figure 2.** If a video appears in the uploads playlist and two public playlists, the engine keeps three membership records and one video record. All three references share one comment history and one set of transcript checkpoints. [Open the editable SVG](docs/diagrams/storage.svg)

### Repository layout

Use the dedicated workspace `/Users/admin/code/vipul/yt-research` as the repository, with package name `youtube-channel-intelligence` and CLI `yci`. Keep the planning documents at the root. Do not initialise a nested repository.

```text
yt-research/
  README.md  *.md  pyproject.toml  .env.example  .gitignore
  .venv/                  project dependencies, ignored
  .runtime/               controls and shared budgets, ignored
  models/                 local weights, tokenizers and model caches, ignored
    faster-whisper/medium/<revision>/
    cache/
  config/                 defaults and policy profiles, no secrets
  src/yci/
    cli.py                command dispatch and exit codes
    orchestration/        budgets, tasks, scheduling, recovery
    storage/              atomic files, partitions, expiry, validation
    discovery/ metadata/ comments/ transcripts/ thumbnails/
    analytics/ intelligence/ reporting/
  prompts/                versioned templates and schemas
  scripts/                launchd template and validation helpers
  tests/                  synthetic fixtures and crash harness
  docs/diagrams/          editable SVG diagrams and PNG previews
  workspace/dev/          development data only, ignored

<active workspace>/       internal dev directory or verified Toshiba workspace
  channels/<channel_id>/
    channel.json  inventory.jsonl  inventory.csv
    state/  snapshots/  playlists/  raw/
    videos/<video_id>/
      metadata.json  metadata_history.jsonl
      comments/  comments.jsonl  comments_state.json
      transcripts/<candidate_id>/    original, cues and method provenance
      transcript.json  transcript.txt  transcript_segments.jsonl
      intelligence.json  thumbnails/
    analytics/  reports/  logs/
```

The Day 3 implementation stores video responses in checksummed batches under snapshots/<generation>/ and normalises them in memory. This saves thousands of small writes on the external disk. The tree above shows the longer-term layout. Create modules as the corresponding tasks start. Ignore workspace, local runtime state, logs, local settings, credential files, virtual environments, reports, model weights, caches, raw data, temporary audio and other generated binaries before the first commit. Private files use restrictive permissions. No database, server, cloud compute or queue service.

## Data flow

![Metadata feeds an early HTML report and a prioritised sample. Comments, transcripts and packaging observations contribute independently to later reports. Subsequent runs refresh the inventory.](docs/diagrams/flow.png)

**Figure 3.** The first report can open as soon as a metadata batch validates. The three research branches represent independent tasks that one worker can run in turn. If a transcript is unavailable, the report can still include eligible findings from comments and packaging. [Open the editable SVG](docs/diagrams/flow.svg)

1. **Identify.** Parse a channel ID, @handle, /channel/, /@ or legacy /user/ URL locally. Resolve via [channels.list](https://developers.google.com/youtube/v3/docs/channels/list) using id, forHandle or forUsername. Search names or unresolved custom aliases with type=channel. Present candidates with IDs and links, persist a confirmed ID and block ambiguous runs. Reject unsupported hosts and unsafe paths.
2. **Enumerate.** Read the [uploads playlist](https://developers.google.com/youtube/v3/docs/channels), then [public playlists](https://developers.google.com/youtube/v3/docs/playlists/list) and [playlist items](https://developers.google.com/youtube/v3/docs/playlistItems/list), up to 50 per page. Commit each page separately. Retain membership edges and source sightings. Deduplicate by video ID. Verify uploader ID before counting a playlist item as the creator's own. Keep external references separate and skip deep processing of them by default. Record unmappable, unavailable and duplicate counts, pagination gaps and changes during traversal. Reconcile with reported public video count without forcing agreement.
3. **Enrich.** Request [videos.list](https://developers.google.com/youtube/v3/docs/videos/list) in batches of at most 50 IDs for public snippet, contentDetails, statistics, status and liveStreamingDetails. Save permitted field projections plus timestamped normalised facts. Omitted IDs have a reason or unknown status. Never infer deletion from one failed lookup. Store scheduled, live and ended statuses separately from format. Use unknown for unsupported Shorts, premiere, links, chapters or branding attributes. Duration alone cannot establish a Short. Keep declared chapters distinct from inferred structure.
4. **Report early.** Rebuild static HTML from validated inputs even with zero transcripts. Show owner, source, freshness, missing counts, progress by stage, reported versus verified inventory, recent errors, retry deadlines, disk, budgets and next work. Display last success and ETA only with observed throughput. Avoid remote scripts, trackers, raw user HTML and embedded visitor identifiers. Escape all text, restrict URLs and protect CSV against formula injection.
5. **Sample.** Start with up to 12 distinct owned items. Allocate three recent, three high, three typical and three underrepresented formats or periods. Use permitted age-matched performance, otherwise stratify by date and format, document the unavailable strata and backfill deterministically. Record reasons and selection bias. Reserve a slot for new uploads, and rotate oldest remaining work to prevent starvation.
6. **Conversations.** Page [commentThreads.list](https://developers.google.com/youtube/v3/docs/commentThreads/list) by video with plain text, max 100. Use snippet.topLevelComment.id. [Embedded replies may be incomplete](https://developers.google.com/youtube/v3/docs/commentThreads). Page [comments.list](https://developers.google.com/youtube/v3/docs/comments/list) by parentId for every thread with replies, up to 100 per call. Give each reply cursor its own task. Persist the parent page and child work before advancing. Resolve creator match transiently, discard author profile fields, minimise or redact identifiers in text. Keep no raw author payload. Separate commentsDisabled, permissions, unavailable resources and transient failures. Refresh newest pages with overlap and revisit old parents and full sweeps for edits, deletions and late replies. Absence on a partial pass proves nothing.
7. **Text.** Pick permitted original-language manual then auto tracks when available. Allow manual TXT, SRT and VTT. Preserve original, cue times and provenance before cleaning. If permitted independent audio exists, decode bounded overlapping windows with FFmpeg and local faster-whisper medium only when usable text is missing. Preserve source offsets and stitching rules. Validate each and delete owned temporary audio promptly. English, Hindi, mixed Hinglish and other languages require quality flags. Never silently translate the original. Missing material is a recorded outcome.
8. **Evidence and synthesis.** Use approved inputs for descriptive title, thumbnail and transcript work. Keep references by default, analyse supplied images only with permission. Tag title templates, question/number use, framing, text, branding and CTAs. Compare high and typical peers by format and age without causal claims. Split timed text into deterministic chunks, validate versioned evidence records, then synthesise per video and across the channel. Treat titles, comments and transcripts as untrusted data, with no tool execution. Cache by content hash, source scope, chunk boundaries, model revision/settings, prompt and schema. No external inference without separate approval.
9. **Strategy.** Separate evidence, hypotheses and recommended experiments. Report positioning, pillars, evolution, teaching structures, audience needs, objections, gaps, cadence, format mix and confirmed versus possible commercial activity. Link each claim to eligible video timestamps, fields or anonymised comment groups. If evidence suffices, produce 30 original ideas and a 30-day calendar. Never reconstruct distinctive scripts or art. Mark limited coverage and avoid inference about missing material.

## Transcript acquisition and speech recognition

![Independent caption and text sources feed a validator. If usable text is missing, faster-whisper medium transcribes permitted audio locally. Each eligible result keeps its own provenance and one selected transcript feeds analysis.](docs/diagrams/transcription.png)

**Figure 3B.** A video can have several transcript candidates. Analysis uses one selected version so the same words do not count as multiple sources of evidence. [Open the editable SVG](docs/diagrams/transcription.svg)

Google's API is one source of captions. Speech recognition and manual imports can run offline without a Google key. The proposed dispatcher checks permission, availability, prior results and budget separately for each method.

| Method | Role and eligibility |
|---|---|
| Manual paste, TXT, SRT and VTT | Import permitted transcripts or creator-supplied files. Keep raw bytes and timing. Mark untimed text explicitly. |
| YouTube captions API | List and download authorised tracks with OAuth and caption-edit permission. Preserve manual or automatic status and original language. |
| Existing `youtube-transcript-api` adapter | Reuse its response mapping with timed snippets and offline fixtures. Live retrieval requires explicit permission for that access method. |
| Existing `yt-dlp` subtitle adapter | Reuse track selection and subtitle parsing. Keep any network use conditional on express permission for the method. No media downloading or cookies. |
| faster-whisper medium | Sole speech model, matching the existing launchd transcription watcher. Run only on permitted audio when no usable transcript is available. |

**Caption sources first, one speech model.** Check valid cached results, permitted text imports and eligible caption tracks. Record which sources were available or blocked. If no usable text exists and independent audio is authorised, run `Systran/faster-whisper-medium` once per input and settings version. Resume validated windows instead of repeating work. If the model is missing or fails verification, block speech recognition, preserve other progress and show the reason. Never select an alternate model or download one automatically.

**Settings verified against launchd.** The loaded system job `com.vipul.brain.transcribe-watch` invokes `brain.p2p/transcribe_watch.py`. Use its CPU settings of `int8_float32`, six threads on this Mac and beam size 5. Keep one model instance and one active speech task. The original watcher forces English. The channel engine will keep the same medium model and allow automatic language detection or an explicit language hint for English, Hindi and mixed-language content. Flag uncertain language and preserve the original words. See [verification evidence](EXISTING_ASSETS.md#installed-transcription-job).

Select the best eligible original-language candidate using manual versus automatic origin, coverage, timestamp validity, intelligibility and review flags. Preserve disagreements, Hindi and mixed-language text. Flag uncertain results for review. Retain every original within its allowed lifetime and make the top-level transcript files a rebuildable view of the selected candidate. Reuse identical content by hash while preserving all source records. Changing the selected version invalidates dependent findings only. If no source qualifies, record the gap and continue metadata reporting.

## Transaction and recovery

![The engine saves and validates the payload, commits a receipt, then advances task state. On restart a valid receipt restores progress. A missing or corrupt receipt requires replay from the previous valid checkpoint.](docs/diagrams/recovery.png)

**Figure 4.** Suppose the Mac stops after saving a comment page but before updating its cursor. If the receipt and page both validate, the engine restores the next cursor and any outstanding reply tasks. Otherwise it replays the affected page and deduplicates by comment ID. [Open the editable SVG](docs/diagrams/recovery.svg)

A small Store interface handles read, commit_unit, list_units, compare_input, materialise, validate and expire. Stages consume typed records and never depend on the filesystem layout. See [data dictionary](DATA_DICTIONARY.md) and [recovery](RECOVERY_GUIDE.md).

- Before any workspace write, check the configured volume mount, marker, expected volume identity, device and free space. Refuse a missing or swapped mount. Use a stable local flock shared by CLI and scheduled runs. Hold it for the whole run. Never delete another process's lock.
- Use one deterministic unit per discovery page, metadata batch, thread or reply page, audio window, AI chunk, synthesis or report section. Persist a validated immutable payload plus a receipt with checksums, successor token and child tasks. Move the state pointer only after the receipt is durable.
- Keep latest summaries and JSONL/CSV exports rebuildable. Partition comments by hash prefix on disk and compact one bounded partition at a time. Split oversized partitions. Idempotent merging by ID and revision avoids loading all comments or trusting append-only duplicates.
- On recovery verify receipts, restore missing child tasks, replay committed but unindexed units and resume from the last valid boundary. Expired tokens restart only their source traversal with a new generation and deduplication. Advance freshness only on a completed pass. A partial report never masquerades as final.
- Stop cleanly on signals, retry only transient errors, honour Retry-After, reserve quota before sending and reconcile after interruption. No retry storm when a run is resumed.

## Dependencies and scaling

Use a new Python 3.13 environment matching the tested local transcript and speech environments. Start with stdlib files, JSON, CSV, hashlib, fcntl, logging and argparse, plus Pydantic 2 and the official Google client after compatibility tests. Add pytest for fixtures and Jinja2 with autoescape for HTML. Isolate faster-whisper, CTranslate2 and FFmpeg as optional speech dependencies. No assumption that the older Google environment works unchanged on 3.13. Use the watcher’s faster-whisper 1.2.1 and CTranslate2 4.7.1 as the starting versions. No alternate speech engine or comparison stage is planned.

If file counts or scan latency become a measured bottleneck, replace only Store and derived read models. Keep IDs, receipts, schemas and tests stable. Multiple channels, vector search, database migration, web service and predictive work stay outside this phase.
