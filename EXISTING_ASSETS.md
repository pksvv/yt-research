# Existing assets and validation record

**8 December 2026 · Phase 0 · local working copies**  
The strongest reuse candidates are the tested transcript package in `astro-remedy`, the durability helpers in `model-vault`, the official API mapping in `PythonProject` and the existing launchd watcher’s faster-whisper medium model. No existing application combines these into a safe channel collector.

## Scope and evidence

Inspected the code trees under `/Users/admin/code/vipul` (abbreviated V), `/Users/admin/code/symphony-workspaces/astro-remedy` (S) and `/Users/admin/PycharmProjects/PythonProject` (P). Reviewed checkout names, branches, source and test paths, relevant prompt/config files, package metadata, known model caches and matching scheduler definitions. Searched source, notebooks, manifests and relevant documentation for YouTube, APIs, playlists, comments, captions, Shorts, audio, LLMs, sentiment, topic models, reporting, retries and state. Excluded personal folders, transcripts as content, recordings, browser profiles, backups, generated datasets and dependency trees from source review. No remote repositories or historic branch contents searched. Negative results mean absent in this scope.

The branch and HEAD below identify each checkout. **Working copy matters** where code is modified or untracked. Never reset, stage or vendor an entire source repository. The initial offline assessment preceded the [pilot verification](PROGRESS.md#pilot-verification). A successful fixture verifies only the exercised path.

## Components

| Location and branch | Component and actual behavior | Dependencies, gaps and validation | Decision |
|---|---|---|---|
| P · main · e6f809a | `app/services/youtube_service.py` calls videos.list for one ID and commentThreads.list for up to 100 top-level items. Maps snippet, status, thumbnails and statistics. | google-api-python-client, app settings and logger. Isolated mock below. No channel traversal, duration mapping, reply pages or history. Logs may contain request details. | Reuse with modification |
| P · same | `app/main.py`, `app/api/routes.py`, `app/models.py`, `app/config.py`, `requirements.txt` provide FastAPI, cache, persistence and legacy English-first transcript handling. | Redis, SQLAlchemy, database, transcript API 0.6.3. Main file modified locally. Empty tests directory. Duplicates newer acquisition logic. | Replace |
| V/astro-remedy · main · 4ba8c4d | `services/transcript_acquisition/{models,processing,service,orchestration}.py`, `adapters/manual_adapter.py`, `parsers/{txt,srt,vtt}_parser.py`, `tests/test_transcript_acquisition.py`, `tests/fixtures/sample.{srt,vtt,txt}`. Manual import, language, lineage, cleaning, deterministic chunks and tests. | Python, Pydantic 2, pytest. 30 tests passed. Parsers flatten times. Cleaning can discard numeric speech. Models and tests modified, orchestration and ingestion_runs untracked. | Reuse with modification |
| V/brain.p2p · main · 5001ea4 | `youtube_transcript/` mirrors that package, including processing, models, parsers, manual adapter and tests of its behavior via the sibling suite. `service.py` adds a live URL pattern. | Package untracked. Direct offline probes passed except cue fidelity limitations. Preserve the extra pattern and test it in the shared code. | Consolidate |
| Both transcript package roots | `jobs.py` and `ingestion_runs.py` define store interfaces and in-memory/JSON implementations. | Reload tested. Whole collections written with write_text, no commit protocol or cross-process protection. Retain interfaces as examples. | Replace |
| Both transcript package roots | `adapters/{youtube_transcript_api_adapter,ytdlp_adapter}.py` implement automated retrieval with manual fallback. `astro-remedy/services/youtube_download.py` implements media downloading. | youtube-transcript-api and yt-dlp. English-first preferences and flattened text. No network validation. Exclude download, cookie handling and unauthorised automated retrieval. | Replace |
| S/DEV-44 · main · 6c80e16 and S/DEV-39 · main · 69f64d1 | `transcript_acquisition/`, `tests/test_service.py`, `pyproject.toml` and `services/transcripts/{acquisition,acquisition.test,index}.js` respectively. Parallel transcript implementations. | Python and Node variants. Source inspection only. No reason to maintain a second runtime or base the engine on transient workspaces. | Consolidate |
| V/brain.p2p | `youtube_worker.py`, `setup_youtube_schema.py`, `docs/workers/youtube-transcript-worker.md`. Slack URL intake, video ID deduplication, yt-dlp metadata, stale-job handling, summary and notifications. | Supabase, Slack, requests, dotenv, Codex CLI. Untracked worker. poll_youtube_channel polls a Slack channel. Summary truncates long input. `test_youtube_worker.py` covers binary resolution. Never import the worker at startup. | Reuse with modification |
| V/brain.p2p | `worker_runtime.py`, `worker_registry.py`, `ops/{workers.json,manage_workers.py,run_youtube_worker.sh,com.vipul.brain.youtube-worker.plist}`, `ops_dashboard.py`, `ops_dashboard/{index.html,app.js,styles.css}`. Pause, run history, scheduler and health UI. | launchd and remote control plane, worker-specific paths. Adapt status concepts and plist shape only. Keep separate labels and local control. | Reuse with modification |
| V/brain.p2p | `extract_knowledge.py` extracts structured concepts, confidence, decisions and open questions. `youtube_worker.py` contains an untrusted-transcript prompt. | OpenAI, Anthropic, Supabase and Slack dependencies in existing workflow. Useful instructions and validation ideas only. No model execution tested. | Reuse with modification |
| V/transcribe_audio · main · 8bfac77 | `transcribe_audio2.py` contains the interactive predecessor to the watcher. | Historical reference only. The installed watcher is the source for the selected runtime settings. | Not relevant |
| V/transcribe_audio | `transcribe_audio.py` runs a fixed large-v3 job at module level. | Hard-coded input, no import safety or recovery. Superseded by the interactive utility. | Replace |
| V/brain.p2p | `transcribe_watch.py` is the loaded transcription worker. It converts audio and calls faster-whisper medium on the CPU. | Modified working source. Extract only local model loading, decoding and timed segments. Exclude folder monitoring, Slack, Supabase and remote control. | Reuse with modification |
| V/brain.p2p | `transcribe_whisperx.py` is a separate large-v2 implementation with optional alignment and diarisation. | Outside the selected launchd path. Do not include this stack in the project. | Not relevant |
| V/utilities · standalone | `transcribectl` and `transcribectl.v.0.9` manage an existing system transcription service. | Shell and launchctl, fixed service names and process cleanup. Do not run against this project. | Not relevant |
| V/model-vault · main · ae6c598 | `vault.py` provides sync_data, atomic, guard, reserve checks and offset checkpoints. `research.py` shows nonblocking flock. `test_vault.py` exercises interrupted transfers. | Python, macOS filesystem, requests imported by vault. 12 tests passed. Extract pure helpers, change fixed temporary filename and volume marker, guard every write. Working vault.py modified. | Reuse with modification |
| V/model-vault | `jobs.py`, `job_log.py`, `test_jobs.py`, `dashboard.py`, `batch_queue.py`, `queue_store.py`, `catalog.json`. Structured events, truncated-log handling, job health, model inventory and queue. | Eight job tests passed. Job and test files modified. Use event semantics only. Domain-specific server, SQLite queue and download manager are outside scope. Catalog does not prove model availability. | Reuse with modification |
| V/webex-batch-cdp-recorder · main · 5343fe9 | `webex_batch_cdp_recorder/{runner,state_store,models}.py` has batch retries, output validation and state restoration. | Recording-specific browser/audio dependencies. Direct JSON writes. Infer retry cases from runner, prefer Vault for durability. Exclude recording and download code. | Consolidate |
| V/video-factory · standalone | `prompts/brains/{research,hook,angle,thumbnail,viral-packaging,evaluation,cta,script,storyboard}.md` and `lib/ai/codexCli.ts`. Nine creative prompts and step assembly. | Markdown reusable independently. TypeScript runner invokes external CLI. Replace creator imitation and generic virality goals with evidence, uncertainty and original experiments. Source review only. | Reuse with modification |
| V/video-factory, V/openBB · main aaa6d86 for openBB | `remotion/compositions/{YouTubeShort,YouTubeLongForm}.tsx` and `openBB/components/YouTubeEmbed.tsx` render media or embeds. | React/Remotion. No Shorts classifier or inventory. | Not relevant |
| V/claude-productivity | `code-inventory.md` lists yt-transcript-gcp as an older Node project. | No corresponding checkout found in scoped project roots. No functionality inferred. | Requires validation |
| Local binaries and weights | `/opt/homebrew/bin/ffmpeg`, `ffprobe`, cached Systran faster-whisper-medium. | FFmpeg 7.1.1 and a local medium snapshot found. Verify the project copy before use. | Reuse as-is |

Other searches found social icons, unrelated app prose, SDK samples, editorial and Twitter tooling. No dedicated channel research notebook, channel resolver, complete playlist walker, public reply paginator, reliable Shorts classifier, audience topic/sentiment implementation or local YouTube analysis dashboard surfaced. Several other checkouts have non-main branches, including V/dev10x.blog on codex/editorial-os-main-retained and V/astroProject on codex/launch-career-remedy. Neither supplied a stronger collector.

## Local machine and configuration

| Check | Observed on 8 December |
|---|---|
| Hardware | Mac14,3, Apple M2, arm64, 8 physical/logical CPU cores, 8 GiB unified memory. macOS 14.4. |
| Storage | Data volume reports 228 GiB size, 18 GiB available. No external physical disk listed or external volume mounted. Model Vault has a configured but unmounted target. No weights verified there. |
| Python | pyenv selects system. Default/Homebrew 3.13.5, /usr/local 3.13.7, Apple 3.9.6. pyenv also has 3.10.12, 3.12.7 and openbb-env. Twelve project environments identified via pyvenv.cfg. |
| Relevant packages | P/.venv 3.9.6 has google-api-python-client 2.161.0, Pydantic 2.10.6. V/astro-remedy/.venv 3.13.5 has pytest 8.4.2, Pydantic 2.13.4, youtube-transcript-api 1.2.4, yt-dlp 2026.3.17. V/brain.p2p/venv 3.13.5 has WhisperX 3.8.1, faster-whisper 1.2.1, CTranslate2 4.7.1, torch 2.8.0, Jinja2 3.1.6, pandas 3.0.1, tenacity 9.1.4, yt-dlp 2026.6.9. |
| Speech environment | V/transcribe_audio/venv 3.13.5 has faster-whisper 1.2.0, CTranslate2 4.6.0, openai-whisper 20250625, torch 2.8.0. Machine yt-dlp reports 2025.06.25. Do not rely on PATH parity between projects. |
| Other environments | V/model-vault/.venv and V/webex-batch-cdp-recorder/.venv plus Ariba.Vertex, astroProject, dev10x.blog, gcp-cloud-run-example, symphony/elixir and vertexcodex. No package changes. |
| Models | ~/.cache/huggingface/hub totals 7.6 GiB with faster-whisper small, medium, large-v2 and large-v3 entries. ~/.cache/whisper totals 3.5 GiB with base, small and large-v3. Only faster-whisper small tested. No Ollama, LM Studio, llama.cpp CLI or MLX runtime found in checked paths/environments, no listeners on 11434 or 1234. No local generative model verified. |
| API configuration | P/.env has a YouTube API key setting. V/brain.p2p/.env has model-provider and worker settings. A later public channels.list request succeeded with the P/.env key. No values reproduced. Remaining quota, restrictions, approved use case and ownership unknown. No engine-specific credential provisioned. |
| Scheduling | System launchd reports com.vipul.brain.youtube-worker at 300 s, 12 runs and last exit 0. System transcribe-watch at minute 15, two runs and last exit 0. Both idle at inspection. User and system transcription plists coexist. A zero exit does not prove successful extraction. No user cron entries observed. |
| Power | pmset reports autorestart 0, system sleep 0 on current power settings. No changes made. A user agent needs login after restart. |

## Installed transcription job

The loaded system service `system/com.vipul.brain.transcribe-watch` uses `/Library/LaunchDaemons/com.vipul.brain.transcribe-watch.plist`. Its executable is `/Users/admin/code/vipul/brain.p2p/venv/bin/python3` with `/Users/admin/code/vipul/brain.p2p/transcribe_watch.py`. The similarly named user agent was not loaded at inspection. The separate YouTube worker handles links and transcripts.

- Lines 109–116 select **faster-whisper medium**, CPU, `int8_float32`, English and beam size 5. Lines 399–426 load one model with the CPU count minus two threads, six here. Lines 439–446 pass the beam and language to the decoder.
- The three most recent model-load entries in the watcher's log all recorded medium, CPU, `int8_float32` and six threads. The job environment contains faster-whisper 1.2.1 and CTranslate2 4.7.1. No recordings, transcript text or credentials were needed for this check.
- The available `Systran/faster-whisper-medium` snapshot is `08e178d48790749d25932bbc082711ddcfdfbc4f`. Its model, configuration, tokenizer and vocabulary total about 1,459.7 MiB. The watcher specifies a model name, so its logs do not establish a historical revision hash.
- Use medium alone and preserve the original job. The small-model probe below is historical discovery evidence, not the deployment choice. No new transcription or performance test was run for this decision.

## Non-destructive tests

1. In V/astro-remedy, ran the local environment's pytest with bytecode, plugin autoload and pytest cache disabled, targeting `tests/test_transcript_acquisition.py -k 'not youtube_download_service'`. **30 passed, 2 deselected**. Fake adapters, URL parsing, manual TXT/SRT/VTT, cleaning, deterministic chunks, failure states, lineage and JSON reload. Download-related tests excluded.
2. Compared 16 Python files after normalising package imports. **15 identical**. The only remaining difference was the /live/ pattern in brain.p2p. Its direct test parsed a synthetic live link, and two passes on bilingual text produced eight equal chunks. Both timed parsers lost cue timing, and a numbered VTT probe retained the numeric identifier in the text. Never treat flattened text as the original.
3. In P/.venv, built a channels.list request using static discovery and a dummy key, without sending it. Exercised the actual service class via AST isolation with a mock client, bypassing application config and startup. A response with nextPageToken and three replies led to one thread request, zero reply calls and the thread ID instead of the top-level comment ID. Zero views stayed a string, absent likes became a failure sentinel and duration was omitted.
4. In V/model-vault, ran `.venv/bin/python -B -m unittest -q test_jobs` and `test_vault`. **8 + 12 passed** using temporary files and a loopback-only synthetic transfer. Included abrupt child exit after 2 MiB, verified resume, uncommitted tail, corrupted output, disk reserve, missing drive and dead worker. The old fork test emitted a multithreaded-fork deprecation warning. Prefer a separate subprocess in new tests. Direct probes confirmed atomic replacement and a nonexistent mount rejected without directory creation.
5. V/transcribe_audio/venv loaded cached small offline on CPU int8 with two threads and beam 1. In-memory eSpeak English audio, 9.3865 s, yielded three timed segments with words matching the sentence apart from number formatting. Model load 0.96 s, decoding 2.58 s, peak process RSS about 960 MiB. CTranslate2 reported CPU int8, int8_float32 and float32, and rejected device metal. The initial macOS speech probe produced zero-duration audio and was discarded. No video or real recording used. Long-form accuracy, Hindi, Hinglish, sustained speed and cross-job contention remain untested.

**Total** 50 existing tests passed. Manual probes are separate. These are component observations, not an acceptance run of a channel engine.

## Deployment implications from the revised brief

The locations above describe original source assets only. All engine code and selected models will reside under the project root after consolidation. Rechecking model file sizes found faster-whisper small at 463.7 MiB, medium at 1,459.7 MiB, large-v2 at 2,946.5 MiB and large-v3 at 2,947.7 MiB. Local Whisper base, small and large-v3 were 138.5, 461.2 and 2,944.3 MiB respectively. These are logical file sizes, not a measure of model RAM use. Only faster-whisper small was exercised.

Preserve the third-party adapters’ track selection and timed response handling where applicable, with offline tests for both. The [revised reuse matrix](REUSE_MATRIX.md) distinguishes reusable parts from restricted live access. The planned Toshiba execution drive is separate from the model cache locations in this discovery snapshot.

## Provenance to preserve

SHA-256 prefixes of inspected files, including local edits. Record full file digests, source paths, branch, commit where tracked, license and adaptation history before copying anything.

| Working file | First 16 hex digits |
|---|---|
| V/brain.p2p/youtube_worker.py | c72f956822ab3fb2 |
| V/brain.p2p/transcribe_watch.py | c41c9e393c9b42ab |
| V/brain.p2p/youtube_transcript/service.py | 92d313b1d71fbda6 |
| V/astro-remedy/tests/test_transcript_acquisition.py | 472af3c377bd7446 |
| V/model-vault/vault.py | 6bca0d2e42b7bd72 |
| V/model-vault/jobs.py | 753002c31f5675da |
| V/transcribe_audio/transcribe_audio2.py | 984e94eb0e498ab9 |
| P/app/services/youtube_service.py | 183c5042e51f4569 |
