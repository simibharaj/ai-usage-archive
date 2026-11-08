# Reconciling archive counts

Use this guide when a Dashboard total does not match a platform page, export, Session rows, or a Run Log. The archive is a private record; do the reconciliation there. This public repository contains no conversation data or real usage totals.

## Compare like with like

Before changing a total, write down its **unit**, **source**, **time window**, **status**, and **deduplication rule**. The template fields describe different things:

| Metric | Unit to compare | Where it comes from |
|---|---|---|
| Chats found | Source conversations surfaced by one platform during the run's window | Per-platform Run Log |
| Chats archived | Eligible source conversations retained from that platform | Per-platform Run Log |
| Sessions | Distinct project work episodes after cross-platform merging | Sessions tab |
| Prompts counted | Items that meet the archive's stated prompt-counting rule | Dashboard and Run Log |
| Platforms | Sources actually read successfully for the reporting window | Run status by platform |

A Session is a work episode, not a raw conversation or a prompt. One episode may involve multiple platforms, so a per-platform conversation total is not expected to equal the number of merged Sessions. Keep per-platform Run Log counts separate from cross-platform Session counts.

For `prompts counted`, use the same written definition each time. If the source exposes them, a useful default is visible user-authored prompts; do not silently include assistant replies, system messages, or hidden activity. If the source cannot support that definition, mark the count as unavailable or explain the narrower basis rather than estimating.

## Reconciliation steps

1. **Fix the window.** Compare the same start and end timestamps, timezone, and date field (such as created versus updated). A platform's saved last-success timestamp may differ from another's; note that before comparing totals.
2. **Check source status.** Distinguish `no new activity` (the source was read successfully but yielded no eligible new work) from `failed` or `not read` (the source could not be inspected). A personal-only result is not a read failure. Unavailable is not zero, and an old count is not a current count.
3. **Match the unit.** Compare raw chats with raw chats, prompts with prompts, and merged work episodes with Sessions. Do not add platform totals and call the sum unique Sessions.
4. **Apply the same eligibility and deduplication rules.** Exclude personal chats as documented. Use existing Session links to avoid adding a source conversation twice, and merge cross-platform copies into one episode only at the Session level.
5. **Recount from the source rows.** Recheck only the platform/window that could explain the mismatch. Keep the source's failure or quiet status visible; do not backfill an unreadable platform with a guess.
6. **Record the explanation privately.** Note the metric definition, window, source status, and why the totals differ. Change the Dashboard only when the underlying rows support it; never copy private totals or conversation details into this public repository.

## Example

A project episode appears in both ChatGPT and Claude. The Run Log can retain one source-conversation count under each platform, while the Sessions tab keeps a single merged work episode. Those values differ because their units differ, not necessarily because a row is missing. If Gemini could not be read during the same window, report its status as unavailable/not read; do not treat its prior total as current or count it as zero.

## When the mismatch remains

If the source rows, time window, status, and counting rule are aligned but the totals still disagree, leave the Dashboard value unchanged until the discrepancy is explained. Check the export or activity page once more, preserve the last successful timestamp for any unreadable source, and record the unresolved reason in the private Run Log. Keep this public repository limited to the method and fictional examples.
