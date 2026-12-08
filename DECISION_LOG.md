# Decision log

**8 December 2026** · Architecture approved. Day 2 uses a standard library client and one atomic JSON file per response page, combining payload, checksum and cursor to keep the recovery boundary simple.

| Decision | Status | Reason and consequence |
|---|---|---|
| Preserve every existing checkout and stop before implementation | Required by brief | Keep research documents here. No Git initialisation, copying, dependency install, extraction or new scheduler on day 1. |
| One channel, local files, no complete video or paid fallback | Required by brief | Exclude remote queues, databases, cloud services and video acquisition. |
| Keep every engine component under the yt-research root | User direction | Code, environments, models and their caches stay under the Mac mini project root. Keep large assets out of Git and preserve original source projects. |
| Develop internally and execute with Toshiba storage | User direction | Local development can proceed with the HDD absent. Measured 771.8 GB free on 8 December. Keep execution data on the enrolled drive with no internal fallback. |
| Keep multiple caption sources and one speech model | User direction | Use eligible captions and imports first. For authorised audio use only the verified launchd choice, faster-whisper medium. Remove alternate decoders and speed comparisons from scope. |
| Consolidate on astro-remedy transcript tests and processing | Proposed | Best direct validation. Port the live-link change and timed cue support. Record actual hashes because HEAD alone is insufficient. |
| Extract Model Vault sync, lock and guard behavior | Proposed | Existing recovery tests passed. Add page-level receipts and a mount-specific project marker. |
| Use official public Data API plus independently permitted inputs | Proposed | Some existing retrieval methods conflict with access boundaries. Keep provenance and eligibility checks explicit. |
| Restrict long-term API history and derived analytics by permission | Required external constraint | Record project approval scope before enabling expanded uses. Refresh or expire text and dependent exports. |
| Match the watcher’s CPU settings | Verified configuration | CPU, int8_float32, six threads and beam 5. Allow language detection for multilingual research while leaving the original English-only watcher untouched. |
| Manual pilot, then one user LaunchAgent | Proposed, installation deferred | Existing workers already schedule jobs. Avoid overlap. Login required. No power changes. |
| Pilot channel and public API access | Verified lookup | User supplied @casarthakahuja. PythonProject’s credential resolved the handle. Project quota and extended access remain unverified. |

Record future changes with date, owner, supporting evidence, affected schemas and migration or rollback steps.
