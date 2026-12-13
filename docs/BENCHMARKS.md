# Pilot validation and scaling estimate

## Channel evidence

The checked initial @casarthakahuja snapshot contains 1,817 owned, metadata-complete videos, 77.75 hours of media and a median duration of 67 seconds. The uploads and public playlist union also contains eight IDs with unknown ownership. They do not enter the research inventory. The frozen sample has 12 videos, 442 top-level comments and 80 replies. Replaying the initial metadata and comment receipts verified those counts.

For an eight-video pilot, the queue used three recent videos and five high/typical selections from the frozen sample. All eight had negative metadata caption flags. Official captions.list returned an English ASR track on **8/8** videos. List latency averaged 2.47 seconds including the client's inter-request delay. The independent retry on HkITIdfdUpk confirmed one track and returned **HTTP 401 UNAUTHENTICATED** for captions.download with the existing API key. No editor OAuth token was configured. Track discovery measures availability of track metadata, not authority to acquire text or spoken language.

The cache and permission preflight produced eight terminal unavailable jobs, zero acquired channel transcripts and zero channel videos with AI findings. The 16 local provider decisions were permission checks, not network failures. A paid full-channel analysis was never initiated. The migration dry run checked one channel, eight playlists including uploads, 1,825 source/video IDs, 3,519 membership edges, 1,817 snapshots, 522 comments/replies, 12 comment cursors, eight jobs and 16 attempts.

## Mac mini M2, 8 GB

The same eSpeak NG English, Hindi and mixed-language sentences were used for each engine. Durations were 4.683, 4.070 and 4.247 seconds. The English and mixed cases used automatic detection. Hindi used a Hindi hint. Faster Whisper passed through the actual standalone SDK. Timings include setup. MLX reused its internal model cache after the first clip. Peak RSS is for the process and may exclude GPU allocation. CPU seconds exclude child processes. The models differ in size, so the table cannot isolate backend speed.

| Engine and multilingual model | English / Hindi / mixed wall seconds | CPU seconds | Peak process RSS | Observed result |
|---|---|---|---:|---|
| Faster Whisper 1.2.1 medium CPU, about 1,460 MiB | 13.60 / 12.70 / 12.83 | 52.58 / 51.98 / 52.48 | 1,996 MiB | English matched. Hindi had major word errors. The English half of the mixed sentence matched. Final timestamps stayed inside each clip. |
| whisper.cpp via pywhispercpp 1.5.1, Metal, base, about 150 MiB | 1.61 / 0.44 / 0.42 | 0.23 / 0.20 / 0.17 | 391 MiB | English matched. Hindi used the wrong script, and mixed speech had major word errors. |
| MLX Whisper 0.4.3, Metal, base, about 150 MiB | 18.54 / 4.69 / 0.19 | 1.67 / 3.06 / 0.06 | 440 MiB | English matched. The Hindi cue ended at 15.64 seconds on a 4.07-second clip. Mixed speech had major errors. |

The project retained Faster Whisper medium for production. Both alternatives were exercised offline after staging weights into ignored benchmark folders. The alternate runtimes are isolated in .runtime, and neither is needed by the production engine. Compare human-spoken matched-size clips with human word/timestamp annotations before selecting a replacement. The separate production speech smoke test also replayed all three samples with zero redecoded windows. Run tools/smoke_speech.py with the project interpreter, or tools/benchmark_local.py ENGINE with the corresponding isolated runtime on PYTHONPATH.

## Scenarios for 1,817 videos

| Scenario | Assumptions and estimate |
|---|---|
| Caption first | At two seconds of pacing per single-provider attempt, 1,817 attempts require roughly one hour plus network and parsing. Multiple providers, rate limits and unavailable rights can dominate. No acquisition success percentage is supportable from the track list. |
| All authorized audio processed locally | Cold short-clip medium measurements total 39.13 seconds for 13.0 seconds of audio. Applying that ratio gives roughly 234 processing hours. This is an illustrative extrapolation with substantial cold-start bias. The 30-minute daily audio guard would require at least 156 processing days for 77.75 hours. |
| All authorized audio processed in the cloud | At USD 0.006 per minute the audio duration suggests USD 27.99. The implementation conservatively reserves per-file whole minutes. This inventory would reserve USD 32.58. Network latency and transcription success were not measured for paid audio. |
| GPT analysis | At 2,000 input and 800 output tokens per video and example rates of USD 0.15 and 0.60 per million, USD 1.42 total. |
| Claude analysis | At the same token counts and USD 1 and 5 per million, USD 10.90 total. |
| Mixed | With 80% GPT and 20% Claude at those rates, approximately USD 3.32. If 20% of audio minutes also needed cloud speech, add roughly USD 5.60 before reservation rounding. |
| Disk | Baseline Toshiba directory occupied about 56 MiB. At an assumed 25–100 KiB per video for raw/clean text, evidence and analysis, allow another 44–177 MiB of logical payload. exFAT allocation, receipt count, SQLite, comments and additional versions increase actual disk usage. Media staging is separate. |

Costs above are scenarios, not provider quotes or spending approval. More than one chunk, retries, rich comments or more detailed findings can multiply token use. Budget reservations include schema and prompt bytes and a maximum output allowance. Review stats after a representative authorized real-channel sample before increasing limits.

Provider interfaces and rates were checked against the [YouTube captions list](https://developers.google.com/youtube/v3/docs/captions/list), [caption download](https://developers.google.com/youtube/v3/docs/captions/download), [Python transcript API](https://pypi.org/project/youtube-transcript-api/), [yt-dlp](https://pypi.org/project/yt-dlp/), [OpenAI transcription](https://developers.openai.com/api/docs/guides/speech-to-text), [GPT model rates](https://developers.openai.com/api/docs/models/gpt-4o-mini), [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing), [whisper.cpp](https://github.com/ggml-org/whisper.cpp) and [MLX Whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper). Installed caption versions were 1.2.6 and 2026.12.6. The optional timed cloud adapter uses whisper-1; its announced retirement requires another evaluated model before continued use.

## Live AI evaluation on synthetic evidence

Both APIs processed the same three timestamped English/Hindi segments in tests/fixtures/research_sample.json. The final prompt required separate cited summaries and primary topics. The application attached original evidence text for each selected ID. Repeating the analysis reused the saved result. These are the costs of the final successful calls only.

| Model | Wall time | Input / output tokens | Estimated USD | Findings |
|---|---:|---:|---:|---:|
| gpt-4o-mini | 3.83 s | 718 / 152 | 0.0001989 | 5 |
| claude-haiku-4-5 | 4.42 s | 1,552 / 457 | 0.003837 | 7 |

Manual inspection found the plan-cost topic and four-delivery arithmetic grounded in the fixture. GPT's summary cited the arithmetic example, which only partially supports the broader comparison. Claude's summary included context from more than its single cited segment. Earlier runs omitted required categories or had invalid evidence and were rejected. Structural validity and exact source binding do not prove entailment. These short fixtures establish connectivity and reproducibility, with no measured claim about relative quality on real videos. The offline suite also exercises an audience comment, missing permissions, invalid citations, cache replay and an exhausted budget.
