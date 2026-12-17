# Mac mini par channel research kaise chalayein

Yeh guide @casarthakahuja ke enrolled Toshiba workspace ke liye hai. Code, Python environment aur faster-whisper medium model Mac mini ke project root mein hain. Channel data aur live dashboard Toshiba par hain.

## Pehla manual run

Terminal mein yeh commands paste karein. Toshiba connected aur mounted hona chahiye.

```sh
cd /Users/admin/code/vipul/yt-research
./yci run --offline
./yci health
open "/Volumes/TOSHIBA/yt-research/workspace/channels/UCzHDKR4zchL8NbFWMKgR0BQ/reports/index.html"
```

Dashboard mein **Channel strategy and opportunities** section dekhein.

`status: complete` aur `stage: published` ka matlab hai ki is batch ki report ban gayi. `api_calls: 0` offline mode ki confirmation hai. `report` mein actual output path milega. 12 December ko verified snapshot mein 1,817 videos, 12 sampled videos, 442 top-level comments aur 80 replies the. Per-video research sources aur published calendar slots dono zero the.

## API ke saath bounded batch

```sh
./yci run --requests 8 --max-videos 10 --max-comments 500 --max-seconds 600
```

Yeh defaults bhi hain, isliye daily manual trigger sirf **`./yci run`** hai. Controller poore run mein request budget share karta hai. Comment collection ek invocation mein 10 tak videos ko service karti hai. Time limit har stage ke beech check hoti hai. In-progress stage ko finish hone ka waqt milta hai. Daily API budget aur speech budget alag hain. Existing credential runtime par load hota hai.

`partial` aaye to wahi command dobara chalayein. Saved pages aur batches reuse honge. A completed initial inventory stays fixed during ordinary runs. Dated observations aur fresh comment pass ke liye neeche refresh commands hain. New-upload discovery aur automatic backlog rotation agle phase mein hain.

## Orchestration ka order

```mermaid
flowchart TD
    M["Manual run or launchd"] --> L["Acquire exclusive writer lock"]
    L --> V["Verify enrolled Toshiba UUID and marker"]
    V --> H["Resume due expiry cleanup"]
    H --> P{"Paused, stopped or retry held?"}
    P -->|Yes| E["Record status and exit"]
    P -->|No| D["Resume initial discovery if needed"]
    D --> B["Complete bounded metadata batches"]
    B -->|Ready| S["Freeze or reuse sample"]
    S --> C["Page comments and replies"]
    C --> A["Analyze eligible local packets"]
    B -->|Partial| R["Validate available records"]
    A --> R
    R --> O["Build strategy, opportunities and dashboard"]
    O --> J["Atomically publish HTML and record run status"]
```

| Stage | Input aur output | Rerun mein kya hota hai |
|---|---|---|
| Preflight | Mac par single-writer lock; enrolled external drive ka UUID aur marker | Wrong ya missing drive par failure health mein milta hai |
| Retention | Deadline aur withdrawal check, due generated files ki deletion journal | Interrupted cleanup saved file list se continue hota hai, pause ke dauran bhi |
| Discovery aur metadata | Saved uploads, playlists aur matching uploader ke video records | Incomplete discovery next bounded run mein continue hoti hai. Partial metadata ke saath report ban sakti hai |
| Sample aur comments | Fixed sample, top-level pages aur har parent ki reply queue | Completed records reuse hote hain. Restricted videos apna reason rakhte hain |
| Analysis | Eligible title, selected transcript, thumbnail aur reviewer labels | Same evidence par cached findings reuse hote hain |
| Synthesis | Current evidence by video, matched sample pairs, eligible ideas | Report dobara banti hai. Har calendar proposal apne source findings se link karta hai |

Audio ke liye source path aur video ID operator deta hai. Normal orchestrated run research packet ya recording infer nahi karta. Speech aur imports ke commands neeche hain.

## Pause, stop, resume aur retry

Doosri Terminal window mein project directory se control commands chala sakte hain.

| Command | Asar |
|---|---|
| `./yci health` | Last run ID, stage, time, status, paused flag, writer lock aur date-stamped quota ledger |
| `./yci pause` | Current pipeline next stage boundary par rukti hai. Future pipeline runs paused rahengi |
| `./yci stop` | Sirf current pipeline ko next boundary par stop karta hai |
| `./yci resume` | Persistent pause clear karta hai. Run start karne ke liye phir `./yci run` |
| `./yci retry --offline` | Local validation/reporting retry. API work ke liye `./yci retry` |
| `./yci validate` | Stored receipts, scoped reviews aur editorial evidence check |
| `./yci report` | Dashboard regenerate. Output existing reports/index.html mein |
| `./yci status` | Initial discovery ka last summary. Pipeline monitoring ke liye health use karein |

Pause/stop flags orchestrated runs par apply hote hain. Direct commands writer lock lete hain. `Writer busy` par health check karein. Drive absent ho to awaiting_drive status aata hai aur agla trigger mount dubara check karta hai. Quota pause daily Pacific reset tak valid hai. Scheduled failures mein retry eligibility 15, 30, phir 60 minutes hai. Teen consecutive failures ke baad manual retry chahiye. Actual retry next scheduled tick par hota hai. Disconnect ke baad wahi Toshiba reconnect karein aur `./yci retry --offline` chalayein. Missing drive par internal fallback directory create nahi hoti.

## Ek video, refresh aur source intake

```sh
./yci sample
./yci comments --video=HkITIdfdUpk --requests 8
./yci comments --new-pass --requests 8
./yci refresh --requests 5
```

Sample output se koi bhi owned ID select karein. `--new-pass` aaj ki UTC date ka full comment traversal start/resume karta hai. Metadata refresh ko pending zero tak repeat karein. Dated metadata dekhne ke liye `./yci report --snapshot YYYY-MM-DD` mein UTC date replace karein. Isse current dashboard us snapshot se rebuild hoga. Initial report dobara chahiye to `./yci report` chalayein.

Neeche VIDEO_ID aur file paths apne permitted local inputs se replace karein.

```sh
./yci import-text --video=VIDEO_ID --source /absolute/path/captions.vtt --language hi --origin manual
./yci transcribe --video=VIDEO_ID --source /absolute/path/recording.m4a
./yci analyze --video=VIDEO_ID --source /absolute/path/review.json
./yci report
```

Google captions, TXT/SRT/VTT aur existing authorised adapter exports ke details [operations guide](OPERATIONS.md#transcript-methods) mein hain. Speech existing selected caption ko priority deta hai. Automatic language detection default hai. Hindi/Hinglish output ko source audio ke saath review karein. Review packet ka example banane ke liye `./yci analyze-demo` chalayein.

## Strategy aur 30-day calendar

Dashboard mein matched high-view aur typical-view videos se shuru karein. Selected videos ke observations aur reviewer interpretations alag labelled hain. Ek theme ki count distinct reviewed videos par based hai. Cited findings se category kholkar actual quote, timestamp ya image region inspect karein.

Automatic drafts ke liye ek reviewed video mein short main_topic aur problem label chahiye. Har distinct eligible topic se ek worked-comparison proposal banta hai, maximum 30. Drafts ko publish karne se pehle relevance, originality aur production effort editorially review karein. Research stop ho ya permission expire ho, rebuild mein unsupported proposal hat jaata hai.

Ek full working example local development folder mein generate karein:

```sh
./yci strategy-demo
open "/Users/admin/code/vipul/yt-research/workspace/dev/day7/index.html"
```

Is example ke review.json aur ideas.json copyable schemas hain. Apni editorial list supply karne ke liye pehle current video findings ke IDs dekhein:

```sh
./yci report --list-evidence
./yci report --ideas /absolute/path/ideas.json
```

ideas.json ek array hai. Har entry mein day (1–30), topic, audience_problem, relevance, format, title, hook, outline (list), differentiation, effort aur sources (current evidence IDs ki list) chahiye. Imported list automatic drafts ki jagah current editorial selection ban jaati hai. Unsupported citations ya duplicate day/topic/title par import reject hota hai. Day numbers proposed sequence hain. Publishing manually hoti hai.

## Expiry kaise check karein

```sh
./yci retention
```

Yeh preview hai. files_due aur cutoff inspect karein. `./yci retention --apply` due generated files remove karta hai. `run` bhi start mein due cleanup apply karta hai. Current pilot ka cutoff **29 December 2026, 10:42 IST** hai. Report aur data tab tak refresh/remove karne hain. Dated metadata refresh initial pilot deadline extend nahi karta. Expired pilot cleanup ke baad aage ki fresh discovery ke liye network-enabled run chahiye.

Cleanup enrolled channel ke known public inventory, comment receipts, metadata, samples aur generated report par apply hota hai. Expired review packet ke known derived objects aur unshared thumbnail copy bhi scope mein hain. Operator ke supplied original files, speech model aur unrelated drive files apni jagah rehte hain. Static HTML ko refresh/remove karne ke liye Mac aur drive online hone chahiye.

## launchd ko manually test karna

Logged-in Mac desktop mein yeh ek command supervised trial karti hai:

```sh
./yci scheduler-trial
```

Trial dedicated on-demand service temporarily load karta hai, zero-API worker do baar start karta hai, dono terminal results check karta hai, phir trial label unload karta hai. Expected JSON mein do distinct run IDs aur `unloaded: true` hain. Agar trial unexpectedly interrupt ho, `launchctl print "gui/$(id -u)/com.vipul.yt-research.trial"` se inspect karein. Apne stale trial ko unload karne ka command:

```sh
launchctl bootout "gui/$(id -u)/com.vipul.yt-research.trial"
```

## Hourly operation enable karna

Day 7 delivery manual mode mein hai. Hourly mode enable karne se pehle planned Mac restart/login aur physical drive reconnect ke baad upar wala offline run verify karein. Machine ko normal macOS controls se apni maintenance window mein restart karein. Pehle health, phir offline run mein same enrolled report path aur successful coverage check karein.

Jab hourly processing enable karni ho, yeh commands **ek baar** chalayein. Fresh installation ke liye copy command existing plist overwrite karne se pehle prompt karega.

```sh
./yci agent-plist
plutil -lint .runtime/com.vipul.yt-research.plist
mkdir -p "$HOME/Library/LaunchAgents"
cp -i .runtime/com.vipul.yt-research.plist "$HOME/Library/LaunchAgents/com.vipul.yt-research.plist"
launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/com.vipul.yt-research.plist"
launchctl print "gui/$(id -u)/com.vipul.yt-research"
```

Bootstrap par pehla bounded run start hota hai, phir har ghante local minute 40 par. Login session aur enrolled drive zaroori hain. Missed ticks par next invocation current receipts se resume karti hai. Schedule temporarily pause karne ke liye `./yci pause`. Loaded service ko abhi manually trigger karne ke liye:

```sh
launchctl kickstart "gui/$(id -u)/com.vipul.yt-research"
./yci health
```

Permanent schedule disable karne ke liye pehle `./yci pause`, health mein writer free hone ka wait, phir service unload aur installed plist ko LaunchAgents ke bahar move karein:

```sh
launchctl bootout "gui/$(id -u)/com.vipul.yt-research"
mv -i "$HOME/Library/LaunchAgents/com.vipul.yt-research.plist" .runtime/disabled-hourly.plist
./yci resume
```

Detailed service logs project ki .runtime directory mein com.vipul.yt-research.out.log aur com.vipul.yt-research.err.log hain. Trial logs mein .trial suffix hai. Repeated errors par pehle health dekhein, cause correct karein, phir manual retry karein.

## Unified platform

Start in the project directory. Use the installation commands in README.md. The existing enrollment and model files on this Mac are sufficient. The YouTube key can be exported or supplied in this project's private .env. For other configuration, export the variables in .env.example into the launching process. Keep secrets out of shell history and Git.

### Process a channel

1. Run `./yci discover @handle`. A channel URL or channel ID also works. A display name returns candidates for confirmation. Selecting another channel preserves the previous channel directory and changes the active selection.
2. Run `./yci run --requests 8` repeatedly until the initial metadata snapshot completes. The frozen initial sample defaults to 12. Set YCI_INITIAL_SAMPLE_SIZE before creating a new sample to change its size.
3. Run `./yci platform queue-channel --scope sample --limit 8` for a pilot. The command prints job IDs. Use `--scope recent` or `--scope views` to prioritize a larger inventory. Queuing spends no AI budget.
4. Run `./yci platform work --limit 8` or `./yci platform work --id JOB_ID`. Repeating work resumes eligible jobs and skips completed requests. Check `./yci platform status JOB_ID`. An unavailable job records its reason. After correcting that condition use `./yci platform retry JOB_ID` and run the worker.
5. For permitted external AI analysis, set YCI_ALLOW_AI=1, the selected API key and model, price per million input and output tokens, and a positive YCI_AI_BUDGET_USD. Set LLM_PRIMARY_PROVIDER to anthropic or openai. Set LLM_FALLBACK_PROVIDER only when both providers may receive the same input. Run `./yci platform analyze JOB_ID` for a standalone result, or `./yci platform analyze-channel --limit 5` to include stored comments and title evidence in the channel report.
6. Run `./yci report` and open the active channel's reports/index.html on Toshiba. Search the inventory, transcripts and cited findings. `./yci platform stats` shows provider outcomes, usage and reserved costs.

For a measured, approved full-channel run, `./yci run --progressive --requests 8 --max-videos 5` advances discovery, metadata, comments, transcript jobs, eligible AI and reporting in bounded batches. Repeat this same command from the scheduler to continue. Automatic scheduling remains an operator choice. The Day 7 launchd plist uses the ordinary run unless explicitly configured for progressive mode. `./yci new-uploads` checks one new uploads page per invocation, stopping at the saved anchor. `./yci comments --all-videos --max-videos 5 --requests 8` progresses comments independently.

### Transcribe without a channel

```sh
./yci platform submit 'https://www.youtube.com/watch?v=VIDEO_ID'
./yci platform submit --file /absolute/path/captions.vtt --language hi
./yci platform submit --file /absolute/path/recording.m4a --providers faster-whisper
./yci platform submit VIDEO_ID --file /absolute/path/authorized.m4a --providers official-captions,faster-whisper
./yci platform work --limit 5
./yci platform status JOB_ID
./yci platform export JOB_ID --format segments
./yci platform export JOB_ID --format cleaned_text
```

Replace VIDEO_ID with the actual 11-character ID. For a batch, submit each source then call work with the desired limit. File imports accept TXT, SRT, VTT and arrays of JSON snippets in seconds. The record export includes the original text, cleaned cues, language, provider, version, content hash and quality indicators. Use a registered media alias to avoid putting private paths in client requests. Set YCI_MEDIA_MANIFEST to an absolute path to private JSON of this form:

```json
{"meeting":{"path":"/absolute/path/authorized.wav","sha256":"FULL_64_CHARACTER_SHA256"}}
```

An authorized remote audio registration uses url, format and sha256 instead of path. The operator controls the exact HTTPS URL. The worker stages up to 128 MiB on Toshiba, verifies the hash and deletes the staged file after the attempt. Submit with `./yci platform submit --media meeting --providers faster-whisper`. Choose `openai-audio` explicitly for cloud transcription, enable TRANSCRIPTION_CLOUD_ENABLED, set the OpenAI key, per-minute price and budget. Larger than 25 MB requires local speech or externally prepared authorized chunks. Local and Slack audio stay local by default.

Use YCI_CAPTION_ORDER to set the online caption sequence. Set YCI_CAPTIONS_PERMITTED=1 only for a workload where the chosen automated method is permitted. For an owned or managed channel, official-captions takes an editor-authorized YCI_CAPTIONS_OAUTH_TOKEN. An API key alone does not grant download rights. Retry after credentials or permissions change. Local imports and speech run offline.

### Python SDK and REST API

```python
from yci.platform.service import Transcription

client = Transcription()
job = client.submit(path="/absolute/path/captions.srt", language="hi")
client.work(key=job)
print(client.status(job)["state"])
record = client.transcript(job)
print(record["segments"][0])
```

Set a random YCI_API_TOKEN of at least 32 ASCII characters in the server and authorized client environments. `./yci platform serve` listens on 127.0.0.1:8765. Run the worker separately, so HTTP submission returns immediately and inference can resume after a service restart. This is a single-trust-domain local API. Anyone with the token can read its jobs. Use distinct scoped identities before a multiuser or network deployment.

| Method | Route | Result |
|---|---|---|
| POST | /jobs | 202 and job ID. JSON accepts source (YouTube URL or ID), registered media alias, language and ordered providers. |
| GET | /jobs/{id} | State, retries, eligibility time, result ID and sanitized reason. |
| POST | /jobs/{id}/retry | Reset an eligible failed or unavailable job. |
| GET | /jobs/{id}/transcript?form=record | Full normalized transcript. Other forms are segments, raw and clean. |
| GET | /providers | Supported caption and local providers and permission setting. |

Send Authorization: Bearer followed by the token on every request. POST /jobs accepts at most 4 KiB. Clients cannot supply arbitrary host URLs or local paths. A busy retry returns 409. The worker can keep operating with the API stopped.

### Validate and publish changes

`./yci platform migration-check` validates local rows and foreign keys in memory and prints counts and hashes. Add `--export` to materialize a restartable local export on Toshiba. Run the offline test suite, stage intended source files, run `.venv/bin/python tools/scan_secrets.py`, then commit and push the feature branch. Do not stage the private environment, models, runtime directory or bulk data.


### Manually work backward through a channel, 200 videos at a time

Connect Toshiba. From the project directory, you can inspect the next batch without starting any jobs.

```sh
./yci platform backfill @casarthakahuja --batch-size 200 --preview
```

The first run below freezes the order of the active channel's locally discovered videos with metadata, using publication time up to the moment you start. To include uploads missing from the local inventory, run `./yci new-uploads` and `./yci metadata` before that first run. Complete pending discovery and metadata pages first if the inventory is behind. These refresh commands require YouTube API quota and the configured disk reserve.

```sh
./yci platform backfill @casarthakahuja --batch-size 200
```

Run the same command manually for each batch. It processes positions 1–200, then 201–400, through the oldest saved video. Uploads discovered later do not shift these positions. Each video uses the existing transcript providers and cache, followed by AI analysis of eligible transcripts with the title and any stored comment evidence. Configure permitted inputs, the AI provider and spending limit as described above. Comment collection and refreshing the dashboard (`./yci report`) are separate commands.

The cursor is saved on Toshiba after each terminal outcome. After Ctrl-C, a budget stop, or a temporary failure, repeat the command to finish the same page. For a provider cooldown, allow its retry delay before repeating. The summary reports cumulative outcomes and remaining positions. Unavailable transcripts and exhausted failures count as visited. Only `ai_complete` counts videos with completed analysis. At zero remaining, repeating the command processes zero videos. The plan and cursor follow the existing channel retention deadline.
