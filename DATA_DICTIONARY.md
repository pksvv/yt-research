# Data dictionary

## Implemented pilot files through Day 6

The channel directory contains inventory.jsonl, inventory.csv, channel.json and snapshots/<generation>/ metadata receipts. The static report uses UTC. Pilot expiry comes from channel.json. The following paths are relative to that directory.

| Path | Pilot contents |
|---|---|
| samples/<snapshot>.json | Immutable selection with video ID, reason, band, cohort month when matched, publication date, caption flag and item checksum. |
| videos/<id>/comments/<pass>/pages/ | Normalised page, error, previous cursor digest, successor state and checksum. Pass is initial or a UTC date. |
| videos/<id>/comments/<pass>/cursor.json | Thread token, pending parent IDs, reply token, pages, resets, reply gaps, observation time and status, with checksum. |
| videos/<id>/comments/<pass>/parts/*.jsonl | Latest observed revision per comment_id in the pass. Fields include video_id, parent_id, text, published_at, updated_at, likes, reply_count, collected_at and nullable creator flag. Each reply uses the top-level comment ID as parent. |
| videos/<id>/comments_state.json | Current pass, status, pages, pending parents, reply gaps, thread and reply totals. creator_replies is a subset of replies. Complete means pagination ended. |
| videos/<id>/transcripts/<hash>/ | Original file and candidate.json with digest, method, format, source, language, creation time and segments. Each segment has text and millisecond bounds or null for untimed input. Timed subtitle cues preserve optional IDs. |
| videos/<id>/speech/<job>/ | job.json identifies the authorised input by SHA-256, duration, language hint, model revision and settings. windows/ holds checksummed segments with absolute offsets, core and context bounds, processing time and window language. complete.json records the number of finished windows and optional candidate ID. |
| videos/<id>/intelligence/inputs/ | Content-addressed review packets with source bindings, permission, scope, expiry and optional manual labels. |
| videos/<id>/intelligence/images/ | Supplied thumbnail bytes stored under their SHA-256. Regions are normalised coordinates. |
| videos/<id>/intelligence/chunks/ | Checksummed findings and source spans. Each cache key includes input, affected labels, permission scope, rubric, engine and settings. |
| videos/<id>/intelligence/results/ | Verified per-video findings, chunk references, input digest, source quality flags and expiry. |
| videos/<id>/intelligence/current.json | Active packet and result digests, or a withdrawal marker. |
| videos/<id>/transcript.json | Selected candidate ID, number of segments, preferred language and ranking policy. A missing file means no selection yet. Imported text takes priority over a speech result. Machine transcripts reference their job, audio hash, timing settings and quality flags. |

## Target schema v1

The rest of this document describes the intended schema as stages mature. Current files above implement a subset.

All persisted records have a schema version and source lineage. JSON uses UTF-8. JSONL has one complete object per line. CSV is an escaped, rebuildable export. Use opaque string identifiers, RFC 3339 UTC timestamps with Z, integer counts and milliseconds for cue offsets. Preserve the source duration and parsed seconds. Missing or suppressed values are null with a reason such as hidden, omitted, inaccessible, unsupported, pending or parse_error. Zero is an observed number. Days for display use the configured timezone, initially Asia/Kolkata. Quota days use America/Los_Angeles.

## Common envelope

| Fields | Type and meaning |
|---|---|
| schema_version, record_id, generation_id | Version integer, deterministic key and immutable collection or processing generation. A retry reuses the generation for the same unit. |
| source_kind, source_ref, collected_at, verified_at | Source enum, safe field or artefact pointer, acquisition and last verification times. No credential-bearing URLs. |
| rights_profile, allowed_uses, expires_at, policy_version | Source-specific permitted operations and deadline. Unknown entitlement blocks restricted work. Never extend historical snapshots by relabelling. |
| input_hash, output_hash, dependencies | SHA-256 over canonical inputs and validated persisted bytes, plus parent IDs and versions. Avoid self-referential digests by placing output hashes in receipts. |
| coverage, limitations, missing_reasons | Counts with denominators, known omissions and field-level absence reasons. Distinguish incomplete processing from unavailable source. |

## Stored entities

| Entity and grain | Primary key | Required content and interpretation |
|---|---|---|
| Channel, one canonical subject | channel_id | confirmed_input_type, name, handle if verified, description, created_at, country, branding, links where provided, uploads_playlist_id, reported_video_count, reported_view_count, subscriber_count, subscribers_hidden, as_of. Public subscribers may be rounded. |
| Channel observation | channel_id + snapshot_id | collected_at, available public counters, visibility and precision. Preserve within applicable lifetime. |
| Playlist and membership | playlist_id, then playlist_id + playlist_item_id | title, channel_id, description, published_at, reported_item_count. Edge includes video_id if known, position, discovery_source, seen_at and availability. Distinct edges can refer to one video. |
| Inventory | channel_id + video_id | canonical_url, uploader_id, ownership (owned, external, unknown), sources, playlist_ids, first_seen_at, verified_at, availability, content_type, classification_evidence, confidence, live_status, premiere_status. Unresolvable items kept in a discrepancy ledger without invented video IDs. |
| Reconciliation | channel_id + scan_id | reported_count, distinct_owned, external_refs, duplicates, unavailable_items, incomplete_sources, discrepancy, explanations and unresolved_gap. Compare like scopes with as-of times. |
| Video metadata | video_id + snapshot_id | title, description, published_at, duration_iso, duration_s, tags[], category_id, default_language, audio_language, thumbnail_refs[], caption_flag, hashtags[], chapters[], status, scheduled_start, actual_start, actual_end, collected_at, field provenance. Store latest validated projection separately. |
| Video statistics | video_id + snapshot_id | views, likes, comments as nullable integers, observed_at and expiry. A refresh appends one observation. Replaying that unit cannot append another. Decreases are possible. |
| Comment or reply | video_id + comment_id, revision by updated_at and content hash | parent_id null for root, thread_id, text_plain, published_at, updated_at, likes, reported_reply_count, is_creator nullable, observed_at, last_seen_generation, availability. Use nested comment ID. Drop names, avatars, handles and author IDs after comparison. No inferred heart or private interaction. |
| Comment cursor | video_id + traversal + parent_id if applicable | order, parameters_hash, generation, next_token, pages_committed, last_receipt, watermark, overlap, completion and reason. Tokens are opaque, sensitive operational data, excluded from logs. |
| Method attempt | video_id + method + input_hash + settings_hash + attempt_number | profile, source permission, eligibility, status, skip or failure reason, started_at, completed_at, audio_seconds_charged, checkpoint and candidate_id if successful. Retain no secret URLs. |
| Model manifest | engine + model_id + revision | project-relative directory, weights, tokenizer and required auxiliary files with byte sizes and SHA-256 hashes, origin, license, verification time and supported tasks. Reject paths resolving outside the project. |
| Transcript candidate | video_id + method + source_hash + model_revision + settings_hash + version | source (manual_caption, auto_caption, supplied_text, supplied_audio_asr, unknown), original_ref, original_language, detected_language, mixed_language flag, model and revision, processed_at, processing_seconds, quality_flags, permissions and reason. Distinct cleaned and translated references. |
| Transcript selection | video_id + selection_version | selected_candidate_id, eligible_candidate_ids, selection_reason, quality_flags, review_status, selected_at and selected_content_hash. One active selection. Null ID with reason when no source qualifies. |
| Cue or speech window | candidate_id + window_index + segment_index | start_ms, end_ms, original_text, source_cue_id, offset, quality and optional confidence. Times nullable for untimed text. Window receipt binds source, parameters, overlap and stitch policy. Never fabricate timestamps. |
| Image and packaging observation | video_id + asset_version | reference, size if supplied, optional permitted image digest, OCR text, composition, branding, title length, numbers, question, framing, description template, hashtags, CTA, method, reviewer and confidence. Unsupported visual fields stay null. |
| Analysis chunk | source_hash + bounds + analysis_key | segment_ids, start_ms, end_ms, model_id, model_revision, settings_hash, prompt_version, schema_version, rights_scope, result_ref, evidence_refs[], token_usage, cost and validation. Hash the composite for lookup. |
| Video intelligence | video_id + analysis_key | topics, format, problem, audience hypothesis, value, hook, first 30–60 seconds, intro, narrative beats, teaching style, examples, evidence, tone, phrases, depth, CTA, close, commercial markers and distinctive features. Each finding has observation/inference, confidence and evidence. |
| Audience theme | channel_id + period + theme_id | questions, pain points, objections, praise, requests, unanswered candidates, eligible counts, examples as paraphrases and anonymised evidence references. Unanswered means no observed creator response within a sufficiently reviewed thread. |
| Strategy | channel_id + report_generation | positioning, pillars, recurring formats, change over time, cadence, competition for topics, packaging and storytelling patterns, audience gaps, differentiation, experiments and monetisation evidence status. Separate sponsorship evidence from speculation. |
| Original idea | report_generation + idea_id | proposed_topic, audience_problem, relevance, supporting_evidence[], format, possible_title, opening_hook, outline[], differentiation_angle, production_effort with rationale. Require 30 unique ideas only for a supported full assessment. |
| Calendar | report_generation + day_index from 1 to 30 | date if anchored, activity, idea_ids[], format, research, effort, dependency, experiment and review signal. Research and review days need no publication. |
| Report | channel_id + generation_id | input_manifest, sections, generated_at, coverage by source/stage, freshness, exclusions, status, errors, budgets, estimated_remaining, next_refresh_at and earliest expiry. HTML includes source links and attribution. |

For speech recognition, record faster-whisper medium, its revision, the requested language or automatic mode, and the detected language separately. Imported captions have no local speech model revision.

## Tasks and receipts

A task holds storage_profile, workspace_id, method when applicable, task_id, channel_id, nullable video_id, stage, subkey, status, attempt_count, run_id, started_at, last_heartbeat_at, completed_at, last_checkpoint, error_code, redacted_error, next_retry_at, output_ref, input_hash, validation_status and validated_at. A stable task key combines scope, stage, unit and input version. Page identity includes source, generation and a digest of request parameters and cursor. A receipt adds previous_receipt, produced_files with sizes and hashes, next_cursor, child_tasks, committed_at and expiry.

Stages are discovery, metadata, comments, transcript, transcription, thumbnail, intelligence, analytics and reporting. Tasks move from pending to running to completed only after validation. Partial means progress exists. Retry_scheduled has a future deadline. Blocked awaits a prerequisite. Unavailable records a missing or denied source. Skipped records an explicit exclusion. Failed represents exhausted attempts or an invalid input requiring attention. A completed task with a changed input creates a new generation. Do not silently reopen completed work.

The budget ledger keys entries by resource, reset window, run and unit. Track reserved and consumed requests, units, audio seconds, tokens, USD, disk estimates and elapsed time. Store no API keys or full request URLs.

## Metric contract for eligible data

These definitions do not grant permission to derive new metrics. Follow the [source boundaries](ARCHITECTURE.md). Use synthetic fixtures to test all formulas. For live data, report population, denominator, source, as-of, sample size, missing count and applicable disclosure.

| Measure | Definition and caveat |
|---|---|
| Coverage | Validated eligible items / eligible discovered items, plus blocked, unavailable and skipped separately. Empty denominator yields unknown. Distinguish observed reply counts from expected counts. |
| Reach | Sum, arithmetic mean, median and percentiles of non-null latest views for unique owned videos. Keep the channel's reported total separate. No summing snapshots. |
| Observable interactions | Per video, 1,000 × likes / views and 1,000 × comments / views. Observable engagement percent = 100 × (likes + comments) / views. Require all referenced counts and views above zero for division. Counts may individually be zero. Cohort ratios use sums over rows with the same eligible inputs. |
| Age and growth | Lifetime views / elapsed days for videos at least 24 hours old, a lifetime pace proxy. Mark newer videos early. Snapshot change = later minus earlier within one entity, optionally divided by exact interval days. Include negative corrections and subscriber rounding. |
| Cadence | Count unique owned publications by week, month and year, including zero weeks with complete coverage. Show median and spread of inter-publication days, active weeks / covered weeks and duration distribution. Flag partial periods. |
| Cohorts | Separate confirmed Shorts, standard, live/replay and unknown. Premiere is an additional flag. Compare 1–7, 8–30, 31–90 and 91+ day cohorts, preferably equal post-publication windows when observed. Show missingness and selection bias. |
| Topic and format | Report sample counts and medians by permitted tags. A multi-tag video can enter several topic groups. Never sum groups as if exclusive. |
| Extremes | Within comparable cohorts of at least ten, show top and bottom deciles, typical middle range and exploratory outliers beyond 1.5 interquartile ranges from the quartiles. Flag small groups and ties. Top 10% share = views of highest ceil(0.1 × n) items / total eligible views, deterministic ID tie-break. |
| Interpretation | Public interactions are proxies. No actual retention, watch time, impressions, CTR, unique viewers, demographics, per-video subscriber conversion, traffic sources or actual revenue. No causal attribution to packaging. |

Store evidence references as source ID, field or cue range, collection time, permitted-use class and an observation/inference label. A missing or expired dependency suppresses the dependent claim until it is refreshed or independently supported.

## Day 7 runtime and reporting records

| File | Contents |
|---|---|
| Mac .runtime/run.json | Run ID, current stage, completed stages, start and update times, last success, run status, shared API call count, retention result, coverage and report path. Failed runs include error and retry state. |
| Mac .runtime/paused.json and stop.json | Persistent pause and the run ID targeted for a graceful stop. |
| Mac .runtime/com.vipul.yt-research*.plist | Generated hourly or trial LaunchAgent configuration. Each label uses its own output and error logs. |
| Channel state/retention-pending.json | Relative paths of due generated files in a cleanup transaction. Replayed before pipeline processing. |
| Channel editorial.json | Optional checksummed editorial proposal list. Each source ID combines video ID and finding digest. The report checks current support on each build. |
| Channel reports/index.html#strategy | Source coverage, matched review pairs, distinct-video synthesis and up to 30 proposed calendar days. |
