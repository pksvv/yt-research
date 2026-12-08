# Reuse matrix

**Proposed selections · 8 December 2026**  
See [existing assets](EXISTING_ASSETS.md) for roots, dependencies, branches, validation and file fingerprints. Selection is per capability. Working code remains in its original location.

| Capability | Preferred source | Decision | Change and proof required |
|---|---|---|---|
| API client and metadata | PythonProject/app/services/youtube_service.py | Reuse with modification | Isolate Google client, split comments, batch IDs, type missing values, preserve duration and snapshots. Replay missing and zero fields. |
| Channel identity and playlists | No full implementation found | New | Resolve candidates, verify channel ID, page uploads and public playlists, reconcile ownership and totals. |
| Comment threads | PythonProject service request shape | Reuse with modification | Use nested ID, remove profile fields, page all threads and replies. Detect disabled, partial and updated records. |
| Comment indexing, revisions and audience evidence | No complete implementation found | New | Bounded partitions, deletion checks and source permissions. No individual profiling. |
| Transcript package | astro-remedy/services/transcript_acquisition with brain.p2p live-link variant | Consolidate | One implementation. Port offline tests, keep raw bytes and timed cues, verify Hindi numerals and overlapping VTT. |
| Transcript sources | Manual adapter plus official authorised caption API | Reuse with modification | Rights checked before retrieval. Prefer original-language manual then generated tracks. Missing rights produce a reason. |
| Additional caption sources | youtube-transcript-api and yt-dlp adapters in both transcript packages | Reuse with modification | Keep timed response mapping and track selection. Test with fixtures. Only enable live retrieval where that method is expressly permitted. |
| Automated scraping, media extraction, legacy Redis app | Older PythonProject main and downloader | Replace | No cookies, video or stripped YouTube audio. |
| Speech and tools | Systran/faster-whisper-medium and FFmpeg | Reuse as-is | Stage the medium snapshot under the root. Require validated files and offline loading. |
| Speech orchestration | brain.p2p/transcribe_watch.py | Reuse with modification | Preserve the loaded launchd job’s CPU settings, model reuse and timed output. Adapt language selection, window recovery and cleanup. Exclude its external integrations. |
| Safe writes and mount checks | model-vault/vault.py | Reuse with modification | Isolate sync and guard, use private same-directory temporary files, test volume replacement and low space. |
| State and retries | Vault jobs, brain worker lock and stale logic, Webex validation | Consolidate | Single local writer, per-unit receipts and bounded retries. Replace whole-store rewrites and remote queues. |
| Operations | brain.p2p/ops and ops_dashboard | Reuse with modification | Dedicated user agent, separate label, static HTML and local control flags. Never operate existing jobs. |
| Creative research and synthesis | video-factory/prompts/brains, brain.p2p prompts | Reuse with modification | Extract questions only, version and cite evidence, validate output and originality. |
| General LLM, vision, OCR | No suitable running local inference verified | Requires validation | Allow reviewed manual labels first. Benchmark a permitted local model before enabling it. |
| Analytics, static research report, idea calendar | No end-to-end implementation found | New | Source eligibility, coverage, age and format cohorts, traceable outputs and insufficient-data states. |
| Model-download queue, recording UI and rendering | model-vault/queue_store.py, Webex, Remotion | Not relevant | No database, media capture or video rendering in Phase 1. |

## Consolidation rule

Keep the engine, adapted helpers, installed project packages and all model files under the project root. Extract only reviewed pure helpers with their tests. Do not add sibling source trees to sys.path, symlink their environments or copy credentials. Create a provenance entry for each imported file and track differences against the recorded source hash. Run fixtures before and after adaptation. Record each coherent milestone in the new repository only.
