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
