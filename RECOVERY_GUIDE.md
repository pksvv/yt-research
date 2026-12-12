# Recovery design and acceptance procedure

**Day 2 recovery.** Reconnect the enrolled Toshiba and use `./yci validate`. If outputs are missing or a page fails validation, run `./yci discover` again. Each page and its successor cursor share one checksummed JSON receipt, so the index can be rebuilt after a crash. An invalid page token starts a new generation for that stream on the next run. If validation still fails, preserve the affected files for diagnosis. The broader recovery procedures below remain design targets.

**Day 4 recovery.** Rerun `./yci comments` with the original video or sample and snapshot. A saved page is replayed before fetching a successor. If only the summary is stale, resume republishes it without another request. An invalid token restarts the affected thread or reply traversal with ID deduplication, up to three resets per video pass. For a quota pause wait for the daily reset. Use a new dated pass for a later full recheck. A new pass cannot repair a corrupt historical receipt. Preserve damaged files and investigate failed validation. Repeat an interrupted transcript import with the same file and options, then run `./yci validate` and `./yci report`.

**Day 5 speech recovery.** Rerun the same transcribe command with the same local source and language. It verifies the input hash and reuses valid windows without reloading the model for completed work. A changed input or language has a separate job. If the process stops during a window, only that window can require decoding again. Audio windows never reach disk. Validation detects corrupt committed windows and missing windows in a completed job, without opening the original audio. Preserve damaged receipts for diagnosis. No live watcher configuration was changed.

## Choose the correct workspace

Development uses the internal project workspace. Execution requires the enrolled Toshiba HDD even if a development workspace exists. After a disconnect, stop new work and keep the last valid receipt on the HDD authoritative. Reconnect the same volume, verify its identity and marker, reacquire the lock and scan receipts before reopening tasks. Never create a substitute folder under an unmounted path. Keep the control lock and all model files under the Mac mini project root.

## Durable boundary

1. Acquire one nonblocking project lock at a stable local path. Check configured storage identity, free reserve and permission before creating any workspace path, and recheck before each publication. For external storage keep a directory handle on the verified volume, reject symlinks and never create a missing mount point. Stop on device change or I/O error.
2. Set the task running with run ID, attempt, heartbeat and previous receipt. Reserve estimated API and model spend durably before dispatch. Uncertain requests count against the budget.
3. Write a unique temporary payload beside its destination, flush and sync file data, using macOS full sync where supported. Check schema, identifiers, record counts, offsets and digest. Atomically rename within the filesystem and sync the directory. Reopen and verify. A multi-file output uses a generation directory and a manifest listing each hash.
4. Atomically publish a receipt containing unit ID, generation, input and output hashes, previous receipt, successor cursor, derived child tasks and expiry. This is the commitment point. Then publish the task state pointer. Set completed only after the last required unit and dependencies validate. Update derived views atomically. Keep a previous valid generation within retention limits.
5. Report weaker filesystem guarantees when full sync is unsupported. Reject volumes that fail the rename, locking or durability pilot. Atomic rename cannot recover a physically lost disk.

## Restart decisions

| Observed condition | Automatic action | Operator check |
|---|---|---|
| Live process holds lock | Exit busy without modifying work. | Inspect status. Never remove lock by hand. |
| Fresh running marker with no owner | Reconcile run identity after exclusive lock, observe heartbeat grace and mark abandoned work partial. | Compare last heartbeat and boot/run identity. |
| Process ended before receipt | Ignore incomplete files, verify previous checkpoint and repeat only the missing unit. | Check that no incomplete output is published. |
| Receipt exists but state lags | Verify digest chain, restore tasks from receipt and advance the pointer without another fetch. | Check output IDs, costs and cursor. |
| Hash, schema or JSONL boundary invalid | Isolate damaged eligible data, roll back pointer to last valid unit, rebuild affected views. Never blindly truncate valid history. | Inspect sanitised error and validation summary. |
| Cursor expired | Restart the affected playlist, thread feed or reply parent from its first page in a new generation. | Confirm deduplication and prior progress on other streams. |
| API quota or throttling | Pause affected resource until reset or Retry-After. Persist retry time. Continue independent local work. | Check budget ledger and project quota. |
| Permission denied, disabled comments, unavailable caption | Mark blocked or unavailable with a reason and review date. Avoid immediate retries. | Review permissions if applicable. Do not bypass. |
| Missing or changed volume, low disk | Block before workspace writes, record a content-free local health event. No local data fallback. | Reconnect intended volume or free capacity. Validate before resuming. |
| Model missing or modified | Block only that method. Never fetch a substitute or silently read a home-directory cache. | Restore verified project-local files. A changed revision gets separate checkpoints. |
| One transcript method interrupted | Keep other verified candidates and the previous valid selection. Reconcile attempts by method, input and model version. | Check coverage and selection before rebuilding dependent analysis. |
| Audio window interrupted | Verify source fingerprint and prior segment times. Recreate only outstanding windows from authorised original, reconcile overlap. | Inspect continuity and owned temporary-file cleanup. |
| Inputs expired or rights withdrawn | Deny reads, remove expired material and dependent exports, invalidate affected tasks. | Confirm removal before rebuilding eligible outputs. |
| Report interrupted | Keep previous unexpired report available and complete the missing sections from committed data. | Check coverage, freshness and generation timestamp. |

## Operator sequence after an outage

Once the engine is installed, ensure the Mac has booted, the correct user is logged in and storage is mounted. Check proposed `yci status`, then `yci validate` before forcing retries. A scheduled or manual `yci resume` must use the same reconciliation pass. Use targeted retry for remaining recoverable failures. Never delete state to make a run start, and never restore expired data from a backup. If neither receipt nor source is available, mark the gap and retain the diagnostic.

## Required fault tests

Use synthetic data in a temporary root and terminate a child process at controlled boundaries before and after sync, rename, receipt, state, materialisation and audio cleanup. Compare final IDs, histories, hashes and calls with an uninterrupted run. Repeat with invalid tokens, corrupted tails, an already running worker, missing and replaced volumes, a simulated full disk, expired data, midnight Pacific quota reset and delayed replies. Exercise SIGTERM and abrupt exit separately. Validate scheduled relaunch after a controlled restart with the user's agreement. Never cut power. The existing Model Vault tests establish a useful starting point only.

## Day 7 controller

Use the [manual guide](MANUAL_RUN.md) for pipeline controls. A new run holding the exclusive lock reconciles work against storage receipts. Health records the previous interrupted run when the writer lock is free. A run that sees an unfinished retention journal resumes file removal before opening channel inputs. Use retention for a preview and retention --apply for manual recovery. The project-specific trial registers and unloads its own on-demand launchd label. A full system reboot/login and physical Toshiba reconnect remain field checks.
