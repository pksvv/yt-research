# Platform architecture and storage

The independent entry point is yci.platform.service.Transcription. The CLI, authenticated FastAPI routes, Slack compatibility client and channel processing code use the same job and transcript contract. File inputs use a content hash. Video inputs use a normalized YouTube ID. The speech worker runs one model at a time under the existing writer lock. The legacy daemon is observed for contention when present. No code, credential file or script in a sibling repository is required.

```mermaid
flowchart LR
  Slack --> API
  API --> SDK
  CLI --> SDK
  Channel --> Worker
  SDK --> Queue
  Queue --> Worker
  Worker --> Cache
  Worker --> Captions
  Worker --> Audio
  Captions --> Store
  Audio --> Store
  Cache --> Store
  Store --> Analysis
  Analysis --> Dashboard
  Store --> Export
  Export -. future approved import .-> Postgres
```

## Acquisition and quality

The worker verifies raw artifact hashes before cache reuse. Timed imports, public-caption libraries, authorized official caption downloads and the local medium worker all feed the same original/candidate format. Standalone speech can run without a channel. Default preference codes are hi, en-IN and en. An explicit language narrows selection. Offline file imports preserve the original bytes and unknown timestamps. UTF-8 with or without BOM and BOM-marked UTF-16 are supported. Duplicate cues, rolling-caption overlap and whitespace are normalized deterministically in a separate representation. The segment identifier preserves the original cue index. Raw bytes and the versioned cleaned view remain distinguishable.

The completeness heuristic measures covered time and whether timed text ends before 65% of the known video duration. This is a screening heuristic. Silence, music, multiple languages, hallucinated speech and bad recognition still need review. The program never manufactures alignment for TXT. Machine language detection can misclassify Hinglish.

An unsuccessful provider records a classified reason, elapsed time and retry eligibility. Bounded retries survive restarts. HTTP blocks stop further network fallback for the request. A completed import or speech candidate can survive interruption before its job status write. A new worker obtains the writer lock, checks receipts and reuses the result. Providers share persistent cooldowns. Configure an individual caption timeout or attempt ceiling with YCI_YT_DLP_TIMEOUT or YCI_YT_DLP_ATTEMPTS, for example. One worker is the supported deployment on the 8 GB machine.

## Local repository and relational contract

Bulk originals and Day 7 channel folders remain on the enrolled external volume. The SQLite index under workspace/platform owns jobs, source locations, attempts, cooldowns, AI packet checkpoints, channel membership and usage reservations. It uses foreign keys, transactions and synchronous FULL. SQLite is limited to this new index, where a unique submission, a durable state transition and an atomic spend reservation are needed. It does not replace inventory, comment pages, metadata snapshots or ASR window receipts. Drive UUID, marker, safe-path checks and the 10 GiB reserve protect writes. Keep the local service account and its mounted volume private. Filesystem modes have limited effect on exFAT.

The engine's repository contract includes submit/read/update job, fetch eligible jobs, read verified candidates, store an artifact, retrieve raw data, register attempts, manage cooldowns, retrieve cached analysis and reserve/settle cost. A future PostgreSQL implementation must enforce the same transaction semantics. The channel bridge, migration reader and local reporting queries currently know the local schema and require their own database-backed implementations at cutover. Only local mode is implemented. Supabase is not an operating dependency.

```mermaid
erDiagram
    CHANNELS ||--o{ VIDEOS : owns
    CHANNELS ||--o{ PLAYLISTS : publishes
    PLAYLISTS ||--o{ MEMBERSHIPS : contains
    VIDEOS ||--o{ MEMBERSHIPS : appears_in
    VIDEOS ||--o{ SNAPSHOTS : observed
    VIDEOS ||--o{ COMMENTS : receives
    COMMENTS ||--o{ COMMENTS : replies
    SOURCES ||--o{ TRANSCRIPTS : versions
    TRANSCRIPTS ||--o{ SEGMENTS : contains
    SOURCES ||--o{ JOBS : queues
    JOBS ||--o{ ATTEMPTS : records
    TRANSCRIPTS ||--o{ ANALYSES : supports
    ANALYSES ||--o{ FINDINGS : contains
    FINDINGS ||--o{ EVIDENCE_REFS : cites
```

The initial PostgreSQL DDL is in database/migrations/001_research.sql. It uses a dedicated schema with public grants revoked, stable text identities, JSONB provenance, ordered segments, unique membership and version identities, and foreign keys for comment parents and evidence. Deployments must explicitly define roles, grants and row policies before making the schema accessible through Supabase APIs. Raw originals belong in private object storage keyed by SHA-256. Normalized segments, searchable text, job and cost metadata, packet history and evidence references belong in PostgreSQL.

## Dry run, cutover and recovery

The migration-check command parses and validates local records, verifies candidate file hashes, transforms data into relational rows, loads matching tables in memory and checks foreign keys. PostgreSQL syntax is checked in the test suite. The optional local export writes one record per entity and stable identifier, verifies existing outputs on replay and publishes the reconciliation manifest last. Object references identify original bytes. Copying originals to an object bucket is future work. Record counts and per-table SHA-256 hashes allow independent comparison. Day 7 human review packets remain in their original format and need an additional mapping before a future full cutover.

For an approved migration, freeze a local snapshot, take a database backup, stage rows in dependency order, verify original-object digests, validate counts and foreign keys, and reconcile a second export. Upsert on preserved IDs inside transactions. Commit and checkpoint each verified table batch. Mark exactly one backend authoritative after consumer parity. If reconciliation fails, keep local reads active, roll back the staging transaction or restore the database snapshot, and resume from the manifest. No live writer, bidirectional synchronization, cloud bucket or production migration is configured.

## AI and dashboard

OpenAI uses Chat Completions with a strict JSON schema. Claude uses a forced structured tool response. Source packets contain data only. Allowed categories, citations, source attribution and timestamps are validated independently of the model. The application binds cited IDs to original source text. A creator claim remains a creator claim. Per-packet caching includes prompt, evidence and provider/model configuration. A failed or interrupted request retains its estimated reservation when actual usage is uncertain. Charges are estimates based on operator-supplied rates. A budget covers the platform ledger across invocations.

The local HTML has a searchable inventory, searchable completed transcripts, provider and queue counts, comment coverage, observed costs, topic counts and cited findings. A topic cohort reports mean views per day by publication month and duration band. Opportunity findings retain links to the cited video, segment or comment. Semantic clustering, representative sentiment, independent verification, and reliable Shorts classification are outside the present implementation. Comment AI context is bounded to 40 collected records per video. The existing editorial report and frozen sample remain available.

## Operational boundaries

The current API is for one trusted local client domain. A Slack production cutover needs a shadow comparison of the real response formatting, permissions and operations, followed by owner approval. Private manifest aliases let a co-located client submit authorized media without filesystem access. API authentication provides no per-user isolation. Keep Slack tokens in its existing client. Platform and legacy job IDs must be mapped at the client boundary.

Model weights are intentionally excluded from Git. A clean machine needs the documented project-local medium model before offline ASR. Community posts and polls are outside discovery. Incremental upload head scans discover additions and retain the initial playlist memberships. They do not mirror playlist deletions or edits. Real caption-editor OAuth download, real Slack delivery, paid cloud audio, actual remote-media transport, and cloud database cutover require separate live validation.

The initial platform release still needs broader coverage for long remote audio, cloud chunk stitching, production Slack shadow traffic, advanced topic clustering, full retention handling of new AI/export artifacts and a production Supabase adapter. Treat generated exports as private copies with a separate lifecycle. Owners must review and remove expired exported or AI-derived data before running sensitive long-lived collections.
