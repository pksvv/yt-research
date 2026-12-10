# Day 2 sources

The sync_data helper and the file replacement and mount guard designs in src/yci/storage.py come from /Users/admin/code/vipul/model-vault/vault.py, main at ae6c598 with local edits. Source SHA-256 was 6bca0d2e42b7bd72a68babaa1d3a04ab9f63860430dcc7648fbcf536f5b9f854. See [MIT license](model-vault-LICENSE). Adaptations include unique temporary files, project marker, volume UUID and read-back verification.

Discovery uses the public API request tested during pilot verification. It uses the Python standard library to keep the credential in the request header and exclude application startup, logging and database dependencies from the older PythonProject service.

## Day 4 transcript sources

The new offline importer adapts text cleanup, tag removal and snippet mapping from astro-remedy at 4ba8c4d under services/transcript_acquisition. It preserves raw bytes and millisecond offsets and replaces fixed language preferences with metadata-aware ranking. No provider networking or application dependencies were copied. Source SHA-256 values at inspection follow.

| Source | SHA-256 |
|---|---|
| parsers/txt_parser.py | a70cf1241993fe288dfe1388e0c5d3000ceed20a5b6ccc7af7309edc88e0443f |
| parsers/vtt_parser.py | feee47fb6e7b3e6c196b01b15655f45f214e226679af494c65473ef48e88e3e8 |
| adapters/youtube_transcript_api_adapter.py | 962801382eda3a071d252793d90cfcae1a72ed2b43d7ec297f5047ec7c3c9426 |
| adapters/ytdlp_adapter.py | 31cad6d7d086a7209d2f5ffeac2fc3fdee86f545cb127450f1380543264448c2 |

## Day 5 local speech

The worker uses the model and CPU settings from brain.p2p/transcribe_watch.py, working file SHA-256 c41c9e393c9b42abc6f5e803a712194d328f645550f38c870d5bb166a4922956. The model is Systran/faster-whisper-medium revision 08e178d48790749d25932bbc082711ddcfdfbc4f. The four pinned SHA-256 values are in src/yci/speech_model.py. Staged files are ordinary local files under models/. Packages and bundled licenses are installed from the versions in requirements-speech.txt into .venv/. Homebrew Python, FFmpeg, ffprobe and macOS launchctl are host executables. The development smoke scripts additionally use the installed eSpeak NG. No sibling code is imported at runtime.

## Day 6 analysis

The versioned local rubric adapts review questions from video-factory/prompts/brains/research.md, hook.md, thumbnail.md and cta.md. The local chunker uses the 1,200-character target from astro-remedy/services/transcript_acquisition/processing.py and preserves indices into original cues. The design follows the untrusted-source treatment from brain.p2p/youtube_worker.py. The CLI uses deterministic extractors and local human labels. All implementation files and the rubric reside under the project root.
