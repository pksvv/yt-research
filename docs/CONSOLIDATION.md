# Consolidation audit, 12 December 2026

The clean Day 7 tree was d70767a on main with eight local commits, no configured remote and no advertised refs at pksvv/yt-research. All 48 baseline tests passed. The initial scan covered filenames and implementation signatures under /Users/admin/code/vipul, then source, dependency and schema reads in the matching checkouts. The earlier file-by-file provenance and offline probes are in EXISTING_ASSETS.md. These observations describe working copies, not the production database.

On the enrolled Toshiba, the checksummed initial metadata snapshot contained 1,817 owned videos, all available. The frozen sample contains 12. Replaying the comment receipts and reconciling materialized records yielded 442 top-level comments and 80 replies. There were zero transcript pointers and zero current review pointers. The M2's project-local medium model passed all four published file digests. Separate source inputs and models are intentionally outside Git.

| Repository | Component and purpose | Condition and reuse | Integration / readiness |
|---|---|---|---|
| yt-research | Discovery, checkpoints, comments, dashboard, timed imports, local ASR | 48 passing tests. Speech decodes bounded windows. Import preserves originals. API fallback reads a sibling secret and speech currently assumes a legacy daemon exists. | Keep file formats, receipt validation and volume guard. Remove both mandatory external lookups. |
| astro-remedy (ARIP) | Transcript API list/fetch, yt-dlp subtitle track selection, TXT/SRT/VTT and chunks | Actual adapters inspected. Raw exception strings, flattened timings and English-first preference need changing. | Adapt track selection and preserve segments. Keep ARIP clients running until parity. |
| brain.p2p | youtube_transcript duplicate, youtube_worker.py, transcribe_watch.py, transcribe_whisperx.py | Same caption providers plus /live/ links. Worker polls Slack, deduplicates video IDs, posts queued/duplicate/completed/manual/failure replies to the original thread. Watcher handles separate audio intake. WhisperX has a heavier dependency tree. | Keep Slack polling, token, notification formatting, Supabase queue and production lifecycle in place. Call authenticated loopback service from co-located worker after shadow replay and approval. |
| brain.p2p | extract_knowledge.py and setup_schema.py | Claude messages client and structured extraction, GPT embedding and service-role DB writes are coupled to meeting processing. youtube_worker summary uses Codex CLI. | Reuse untrusted-input instruction and source lineage. Separate generation, validation and persistence. |
| brain.viewer and its copy | Supabase read clients and transcript display | Existing consumer of meeting/session models. Worker guide defers YouTube portal support. | Reconcile viewer dependencies before any schema removal. |
| transcribe_audio | Two interactive / fixed-file speech scripts | Duplicate local ASR, one has module-level side effects. | Project-local medium worker supersedes inference only. Inventory recordings and compare bilingual timings before archival. |
| model-vault | Verified atomic replacement, disk reserve, locking | Already adapted with attribution and local tests. | Keep local helpers. No vault service needed. |
| webex-batch-cdp-recorder, utilities | Recording checkpoints and launchd wrappers | Independent producers and service controls. | Keep source recording workflows. No runtime imports. |
| video-factory | Research and editorial prompts, Codex CLI | Creative outputs lack evidence constraints. | Retain ideas only where tied to evidence and original work. |
| dev10x.blog, share | transcripts_db.session.sql | Inspection queries only, no transcript schema. | Do not use as schema baseline. |
| claude-productivity | Index reference to yt-transcript-gcp | No matching source checkout or vtt2txt.py found in the scoped source tree. | No functional claim or dependency. |

## Supabase schema comparison

| Existing entity | Current use | Local equivalent / adaptation | Migration consideration |
|---|---|---|---|
| brain.p2p youtube_transcript_jobs | UUID job, required URL/video, unique normalized_video_id, raw chunks, summary and retries | Split source, job, transcript version, segment, analysis and attempts. Keep status/updated index concept. | Keep old UUID in lineage. Keying solely by video loses language and version. Reconcile counts and hashes before cutover. |
| youtube_slack_messages | Unique (channel_id, ts), nullable job FK, raw Slack payload | Leave routing in Slack client. Store opaque external job reference if needed. | Exclude raw payloads, usernames and full messages from research migration. |
| sources, concepts, concept_links, entities, glossary | Meeting knowledge graph, English FTS GIN and vector index | Retain reference-to-source design. Link findings to transcript segment or comment. | English stemming and embeddings are poor defaults for Hinglish. No vector extension needed. |
| sessions, meeting_minutes, decision_log, open_questions | Audio/meeting consumer and derived artifacts | Generic source and analysis versions | Require explicit intake rights, preserve source UUID in lineage. |
| worker_runs, worker_controls, worker_commands | Shared control plane, RLS enabled, status/time indexes | Local queue and processing attempts | Do not migrate operator controls. YouTube setup DDL itself contains no RLS statements. Verify actual remote grants at a future approved audit. |
| jobs, resume_versions, generated_files | Employment workflow | Outside transcription schema | Similar queue fields do not justify migrating recruitment data. |

Use the YouTube job schema as a mapping source and the generic sources design for non-YouTube inputs. No legacy table covers channel ownership, playlist memberships, stable timed segments, per-model usage and evidence together. No verified transcript bucket policy or trigger supplies those guarantees. None of the database setup modules was executed.

## Cutover gates

1. Inventory permitted exports, formats, language, original identifiers, content hashes, retention deadlines and live consumers. No automatic import of private Slack messages or recordings.
2. Replay sanitized legacy inputs through the common engine and compare raw bytes, cue times, selected language, job status and output shape. Compare summary and error UX in an isolated thread fixture.
3. Run a read-only migration dry run. Reconcile source IDs, parent references, segment order, record counts and raw hashes. Archive the reconciliation manifest separately.
4. Obtain approval for a specific consumer cutover. The current launchd worker can call loopback on this Mac. A remote deployment needs separately approved private connectivity and scoped credentials. Roll back by selecting the prior client route.
5. Obtain separate approval for a database cutover. Use staging tables and deterministic upserts in dependency order, then validate before selecting the authoritative backend. Retain a restorable pre-cutover snapshot.
6. Archive a predecessor only after every consumer and scheduled job has been checked, parity demonstrated and the owner approves. No legacy system is ready for automatic decommissioning.

The two actual ARIP cache files (cache/transcript_acquisition_jobs.json and .cache/transcript_acquisition_jobs.json) contain eight and one entries respectively. Checking identifiers against all 1,817 pilot metadata records found zero matches. Neither legacy cache was copied. A read-only launchd inspection showed the Slack YouTube worker loaded, idle, 30 runs and last exit code zero. No test message was sent to Slack. This check cannot establish end-to-end production delivery.
