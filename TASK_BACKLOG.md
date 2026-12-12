# Persistent implementation backlog

**12 December 2026** · Day 7 partial channel strategy and the supervised offline launchd trial are verified. See PROGRESS.md for evidence.
Update status, date, commit and evidence at each milestone. Dependencies refer to the IDs below. Use planned, active, blocked, verified or deferred. A test in another repository cannot close an engine task.

| ID | Status and dependency | Deliverable | Acceptance test |
|---|---|---|---|
| D00 | Verified · none | Discovery, planning documents and offline probes | Reuse choices have evidence and gaps. No live extraction, settings edits or paid calls. |
| A01 | Verified · D00 | Architecture decision and first pilot scope | User approves direction. Record selected project root, source classes and controls. |
| R01 | Verified · A01 | Dedicated Git repo, project-local Python environment, ignores and provenance register | No sibling edits. Synthetic secrets, data, reports, audio and model files excluded. Reviewed source hashes and licenses recorded. |
| R02 | Active · R01 | Separate development and execution profiles | Development works with the HDD absent. Execution blocks wrong mounts, missing markers, unsafe paths and low space. No internal fallback. |
| R03 | Verified · R02 | Lock, atomic writer, checkpoint receipts and validator | Second invocation exits busy. Hard exit on each side of rename and receipt recovers. Corrupt payload rejected. |
| R04 | Active · R03 | Task scheduler, heartbeats, pause/stop, retry and budget ledger | Respect terminal states, backoff and Retry-After. Lost response does not restore quota. Pacific reset tested. No duplicate completed work. |
| R05 | Active · R03 | Provenance and expiry enforcement | Expired inputs, old observations, caches and HTML removed or rebuilt. Revocation blocks reads. No arbitrary raw API dumps. |
| R06 | Verified · R01, R02 | Root-contained code, dependencies and model staging | Verify offline startup from another working directory with empty home caches. Missing, corrupt or out-of-root models block that method. No sibling imports, global downloads or tracked weights. |
| R07 | Active · R02, R03 | Enrol the Toshiba execution directory | Mount, capacity and temporary sync/replace verified. Enrol identity and test interruption and safe reconnect on disposable files. No write to the unmounted path. |
| D01 | Verified · R04, R05 | Channel parser, resolver and confirmation | ID, handle, URL and name fixtures work. Ambiguity prevents unattended selection. |
| D02 | Verified · D01 | Upload and public-playlist inventory, edge table, CSV and discrepancy ledger | Multi-page replay is idempotent. Foreign uploads excluded from owned totals. Invalid cursor and changing feed recover. |
| M01 | Active · D02 | Metadata batches, timestamps and history | Terminate after batch write, resume without lost IDs. Missing values remain null, zero stays zero. Prior valid snapshots remain distinct. |
| M02 | Active · M01 | Static HTML and eligible basic analytics | Opens locally with zero, partial and complete fixtures. Coverage, source attribution, errors, freshness and budget shown. No executable injection. |
| L01 | Blocked · A01, M02, R07 | Small live pilot | Handle and public key lookup verified. Confirm API project restrictions, retention readiness and actual quota. Request bounded public pages only. Compare returned fields to fixtures. |
| S01 | Active · M02 | Deterministic representative sample and rotating backlog | No duplicate sample IDs. Missing strata disclosed. New work and oldest backlog both advance. |
| C01 | Active · S01 | Thread pagination and per-parent reply cursors | Recover mid-page and after parent receipt. Disabled, restricted, missing and quota cases isolated. Large test stream stays within memory limit. |
| C02 | Active · C01 | Revision merge, bounded compaction, incremental refresh | Replay and late replies do not duplicate. Edits supersede old content, partial absence never deletes. Profile identifiers excluded. |
| X01 | Verified · S01 | Manual caption import with timed cues and provenance | Original digest preserved. Numeric Hindi/English text, VTT cue IDs, overlaps, manual/auto and unknown timestamps verified. Missing text does not block reports. |
| X05 | Active · X01, R05 | Multi-method dispatcher, candidate store and selector | All eligible sources evaluated, reasons preserved, timed response and track-selection fixtures tested for both existing third-party adapters. No unauthorised network calls. Repeated inputs reuse results. One selected transcript drives analysis. |
| X02 | Blocked · X05, applicable rights | Optional authorised caption adapter | No download without edit rights and budget. Correct original-language track selected. Denial produces a reason without fallback scraping. |
| X03 | Verified · X05, R03, R06 | Single faster-whisper medium worker and temporary audio lifecycle | Valid text skips speech. Otherwise use the watcher’s CPU settings with permitted audio. Resume interrupted windows, reconcile overlap, remove owned temporary files and preserve the original. |
| X04 | Active · X03 | Transcript correctness and recovery checks | Verify English, Hindi and mixed-language fixtures, language override, ordered timestamps, restart and cache reuse. Missing medium weights block only speech. No alternate model or network download. |
| I01 | Verified · X05, R05 | Evidence schemas, prompt versions, cache and manual labels | Validate references and reject unsupported claims. Reuse identical chunks. Prompt, model, input or rights changes invalidate affected cache only. |
| I02 | Blocked · I01, model and rights checks | Optional local text/vision inference | No egress, prompt execution or hidden paid fallback. Quality and memory pilot passes before unattended use. |
| I03 | Planned · C02, I01, M02 | Eligible analytics, audience, packaging and per-video insights | Test formulas, cohorts, uncertainty and suppression on synthetic data. Real sources require appropriate permissions. No private Studio claims. |
| H01 | Verified (partial pilot report) · I03 | Channel synthesis and opportunity report | Support claims with evidence, distinguish observed and inferred. When sufficient, validate 30 distinct ideas with all required fields and 30 calendar days. Otherwise publish a candid partial report. |
| O01 | Verified (manual controller and templates) · R04, M02 | Operator CLI, runbooks and dry-run LaunchAgent template | All documented operations tested on fixtures. Stop, pause, resume, refresh, validation and retry are independent. No existing job affected. |
| O02 | Active · two on-demand launches verified, physical restart and reconnect outstanding | Controlled launchd trial | Test automatic reconciliation after a controlled restart and login, overlap, sleep gap, unmounted drive and disabled network. Never cut power or change power settings. |
| Q01 | Planned · C02, X04, H01, O01, R06 | End-to-end acceptance record | Fault matrix, credential scan, retention audit, no complete videos, no surviving owned temp audio and usable partial reports pass. Explicit exceptions for unavailable optional features. |
| O03 | Blocked · L01, Q01, O02 | Monitored progressive runs and refresh | Recalculate ETA, pressure, disk and quota from pilot. Enable only approved stages. Report stage gaps and maintain an audit log. |

**Next work** Day 8 progressive inventory and comment refresh, larger-scale tests and a monitored run. Schedule a physical reboot/login and drive reconnect acceptance test before persistent unattended rollout. Pilot strategy contains zero supported proposals until eligible editorial sources arrive. The controller handles known generated-file expiry. Crash-orphan and historical-source retention audits remain open.
