# Implementation progress

Updated 7 December 2026. Development base: `dev-next`. [Roadmap](roadmap.md) owns scope and priorities; [architecture](ARCHITECTURE.md) owns design. This file owns current status, open work, user decisions and acceptance gates. Completed work keeps one index line; its full record is in Git: through 4 December 2026 at `718fb00` (`git show 718fb00:docs/PROGRESS.md`), through 1 December at `42ace55`, through 15 November at `6180174`, through 25 October at `864ec53`, and before the 17 October consolidation at `36b48f8`.

## Current status

| Area | Status |
| --- | --- |
| Backend and read-only API | 16 GET operations, 12 execution sorts, an exact package filter, opt-in active-run estimates and the change stream, implemented locally. Stage C stays open for reader and representative-environment acceptance. |
| Native screens | Overview, execution detail and History with legacy bookmark mapping (P4.1a–P4.7c, G01/G02/G05) and the later UX and office-feedback rounds, complete locally. This does not approve legacy retirement or a homepage switch. |
| Live updates (Phase 5) | Implemented and measured on the development server (P5.3a–f, 2–4 December). Open: the page caps of budgets 3 and 4 (the user's decision). Production streams stay under the hosting hold. |
| SQL performance | The page-bounded event counts were rewritten and merged on 4 December; the office execution page's p95 fell from 1,364 to 166 ms. Remaining steps are under [next actions](#next-actions). |
| Environment and hosting | Unavailable-environment acceptance stays parked (18 October instruction); hosting and production streams stay deferred (15 October instruction). Local checks do not close these gates. |

**Latest verification (7 December 2026):** the [live-update feedback](#next-actions) batch: build, 807 Node tests, 626 Python tests discovered (32 opt-in native skips) and Chrome 158 checks against the local SSISDB. Then the History return on the execution page: it now leads the breadcrumb row as `← History` (accessible name "Back to History"), set off from the execution's path by a rule, instead of sitting on its own row (the user's choice); build, the same suites and Chrome at 320/1,024/1,280 px in both themes; Codex gpt-6.2-sol accepted with changes, applied (`.local/reports/reviews/20261207-history-breadcrumb-sol/`).

**Previous verification (6 December 2026):** build, 802 Node tests, 623 Python tests discovered (32 opt-in native skips), 10 focused native SQL tests and the [local browser follow-ups](ACCEPTANCE.md#local-browser-follow-ups-6-december-2026) at `58ffb60`. The 4 December run at `6488aa5` included all 32 opt-in native SQL tests. Recorded packaged gzip-9 initial loads are 41,218 (Overview), 45,094 (execution detail) and 37,057 (History) of 65,536 bytes. This is local evidence, not reader, latency or production acceptance.

## Waiting on the user

| Decision | Context |
| --- | --- |
| Budget 3 and 4 page caps | The heaviest detector poll (512 tracked IDs plus a full window of new executions) reads 2,059 pages at 100,000 executions against a 2,000 cap; a seed carrying 256 gaps reads 1,504 pages against 1,500. Raise the caps, or keep them and count those worst cases as over ([receipt](ACCEPTANCE.md#p53c-detector-sql-cost-3-december-2026)). Phase 5 is complete on the development server once this is decided. |
| Full-project review | The user said on 2 December that it waits; `/full-review` runs only when the user asks ([process](PROJECT_REVIEW.md)). |
| Alpha entry | Entering alpha after Phase 5 and its checklist are the user's decision ([roadmap](roadmap.md#delivery-phases)). |
| Full-review leftovers | R-14 at cutover (the native event-kind tuple and two legacy links); R-15/D2 (one estimate SQL shape or four; the review recommends keeping four); R-05/D7 (local SQL Server stability and the plan-eviction hypothesis); Q9 (independence from memory notes); UX D5 (the meaning of a NULL executable result). Records: `.local/reports/reviews/20261109-full-review-claude-opus-5-5/decisions.md`, `.local/reports/reviews/20261110-full-review-claude-fable-5-2/decisions.md`. |
| Named stream frames | Frames stay anonymous; a comparison of anonymous and named frames comes later. Authorization expiry waits for the hosting policy. |
| Chart library (J5/L3) | On hold: a lightweight library with interactive legends. The user judged ECharts too heavy (7 December); small features such as interactive legends favour a specialised library, since adding them to in-house chart code adds maintenance. Axis design and selecting narrow bars on long ranges remain open. A candidate that needs a lazy chunk also needs its load/failure state and previous-build asset retention. |
| Accessibility batch (K8, N-10) | High contrast was tried in the office on 25 November and closed for now. Reduced motion and the forced-colors row marker passed local Chrome emulation. Screen-reader checks including the live status line and refresh-progress announcements remain open. Office checks with reduced motion on and off are low priority: Windows animations lag on the user's CPU-only VDI (7 December). |
| `.local` leftovers | Five Codex scratch folders this account cannot read, `npm-cache/`, the root `.venv`, the empty `collab-access/` and the stale `design-system-gallery` launch entry (the user, 2 December: later). |

## Next actions

- [ ] **48. Live-update feedback, 7 December.** From the user's office notes: the status label, Refresh and Pause share the title row at every width (they had sat on the breadcrumb row, and on their own row at 1,066 px or less); an empty connection state no longer adds a header gap, so the theme choice lines up with Pause; Polling is green when live updates are off and amber after a fallback, and Live's title says Live; Overview and History keep the label while a new selection's first page loads instead of clearing it; a failed read over rows still shown names the failure briefly (message and request ID in the title); with no rows shown, a page with zero rows included, the full text stays inline and wraps. The title keeps its longest word (a detail title at least 6rem) beside a long state, and phones fit the longest ordinary state, Reconnecting, whole at 320 px. `LIVE_UPDATES_ENABLED` replaces `CHANGE_DETECTION_ENABLED` and `CHANGE_STREAM_ENABLED` (either now fails at startup with a message naming it); `runserver.py` listens on `127.0.0.1:5000` (`SERVER_HOST`/`SERVER_PORT` override), reads `.env`/`.flaskenv` as `flask run` does, and `run.bat` and the README run it. The detector interval stays 5 s (the user's decision): its database call had a median of 8.3 ms in the [budget 1 run](ACCEPTANCE.md#p53f-budgets-12-on-the-native-pages-4-december-2026), which is not what delays an update. Fallback reasons now name a missing browser feature and a detector that is still starting. The detector keeps polling even when the only open tab is an ended execution's detail page; the user said to keep it for now. `EXECUTION_COUNT` stays at 1,000: it limits only the legacy lists, so it is grouped with the other legacy-only settings (`AZURE`, `GOOGLE_ANALYTICS`) in `config.py` and the [configuration table](installation.md#configure). Local: Python 626 tests (32 skipped), frontend 807; Chrome 158 against the local SSISDB at 375/1,000/1,280/1,400 px with live updates on and off. Authored +1,150 B; packaged gzip +219 B (initial loads +175 to +184 B).

  Codex gpt-6.2-sol accepted in round 5. Round 1 accepted with changes; R1-1 to R1-4 and R1-6 to R1-8 applied, R1-5 (a keyboard/touch way to open the request ID over shown rows) left as advisory, since the status label already keeps its details in the title; round 2 accepted with changes, both applied (the dotenv test no longer depends on a checkout `config.cfg`); round 3's narrow-title and size findings and round 4's detail-title minimum applied (Chrome at 320 and 360 px: no overlap, Reconnecting whole, a detail load error ellipsized beside a 6rem title) (`.local/reports/reviews/20261207-sse-feedback-sol/`). Still open: the office check of the title row and colours; office configurations must rename the flag.

- [ ] **47. SQL performance pass, started 4 December.** The page's warning/error count scanned `internal.event_messages` from its start once per page row, so the page's cost followed the catalog's whole message volume ([study](ACCEPTANCE.md#event-count-sql-study-4-december-2026)). The five page-bounded count statements (ID page, ordered page, calculated sorts' page counts, exact and pattern History) now use a pre-created count table and `OPTION (FORCE ORDER, LOOP JOIN)`, with `RECOMPILE` removed from the three execution statements (`6488aa5`, merged 4 December). Local A/B: every compared page equal; the ID page 3,794 → 77 ms (administrator) and 9,598 → 286 ms (per-grant reader). Office run: the 50-row execution page's p95 1,364 → 166 ms without streams and 1,354 → 167 ms with them, History 113 → 84 ms, ratios 0.993–1.007. Codex gpt-6.2-sol accepted the trial (`.local/reports/reviews/20261204-sql-perf-branch-sol/`); evidence `.local/reports/backend/20261204-sql-perf/branch/`.

  Still open:
  1. **Screen checks** in the office: default and other sorts, continuation pages, exact and multi-package pattern History. On 7 December the administrator saw noticeably faster loads (created 1 January to 7 December 2026, 50 rows); readers are unconfirmed. The corresponding [local browser run](ACCEPTANCE.md#local-browser-follow-ups-6-december-2026) passed on the small administrator catalog.
  2. **Office next page:** the roughly 1 s next page of 50 Overview rows over a roughly 10-month range (office feedback E) is still unmeasured; the 166 ms above covers the first page. Measure that continuation page's SQL reads and compilation before changing anything.
  3. **Plan reuse:** locally, compare a plan compiled on a small catalog with a fresh one as messages grow in steps around the statistics thresholds, for the administrator and the per-grant reader.
  4. **Other paths:** the cohort-wide warning/error sorts (unchanged). Detail counts, 5 December: their cost does not follow the catalog, but a per-grant reader paid the view's permission check once per message (28.5 s for 100,000 messages); `OPTION (FORCE ORDER, LOOP JOIN)` brought that to 3.6 s with equal counts ([record](ACCEPTANCE.md#detail-event-counts-5-december-2026); Codex accepted with changes, applied). Office check: the per-grant and a role-based reader on empty, denied and large executions. Legacy pages are not updated.
  5. **History database time:** the office runs gave History a p95 of 281 ms (9 rows) and 113 ms (13 rows) without streams, and one isolated 350.7 ms read with four streams; the logs name no package, so the runs may have read different packages. In the office, separate connection, driver and fetch time from SQL execution and compilation before changing anything.
  6. **A second read on page load with live updates:** Chrome reproduced an extra list/summary cycle when the first `resync` arrived during initial loading and when it arrived just after an overdue return read began ([receipt](ACCEPTANCE.md#local-browser-follow-ups-6-december-2026)). Avoid the extra read while preserving a change between the initial read and stream opening. Verify the joined-tab case and database cost. The user's 7 December notes list a resync issue for later, presumably this one.

- [ ] **46. Phase 5 on the development server (P5.3), 2–4 December.** Scope: the roadmap's Phase 5 row and [the live-update design](ARCHITECTURE.md#live-updates) with its approved budgets; frames stay anonymous; `wsgi.py` never serves the stream. Every part was accepted by Codex gpt-6.2-sol at max effort; reviews are under `.local/reports/reviews/2026120[2-4]-p53*-sol/`.

  | Part | Outcome |
  | --- | --- |
  | P5.3a browser probes | Chromium reconnects the same `EventSource` with its last ID after a normal end; a harness send timeout ended stopped and slow readers 30 s after their last progress. Findings went into the design (`retry:` before `stale`, the handler-owned write path). [Receipt](ACCEPTANCE.md#p53a-stream-probes-2-december-2026). |
  | P5.3b contract | `GET /api/v1/changes` in [the contract](API_CONTRACT.md#change-stream) and `openapi.yaml`; `/meta` reports `capabilities.change_stream`. |
  | P5.3c server | `StreamingRequestHandler` owns the write deadline, teardown and slot release; budgets 5–7, 9, 10, 12 and 13 met on loopback; detector SQL within budgets 3–4 except the worst cases above. [Budgets](ACCEPTANCE.md#p53c-stream-budgets-3-december-2026), [detector cost](ACCEPTANCE.md#p53c-detector-sql-cost-3-december-2026). |
  | P5.3d client module | `web/src/change-stream.js`: one leader tab per sharing group through `Web Locks` and `BroadcastChannel`; budgets 8, 15 and 16 met. Stated limit (the user's decision): the fallback passes to the next leader only as far as it heard it, which can cost one extra probe or `HEAD`. [Receipt](ACCEPTANCE.md#p53d-client-stream-3-december-2026). |
  | P5.3e pages | `createRefreshLoop` treats a frame as a refresh request on the monotonic clock; the 5-minute calibration (budget 14); each page's status label shows the connection state. |
  | P5.3f measurement | Recovery and transport, capacity with 1/6/7 tabs (budget 17), budgets 1–2 on the native pages (change-to-frame p95 5.18 s) and budget 18, which the user counted as met after the first office run (ratios 0.97–1.01 across both office runs; the second used full pages). The development-server decision run's excess for two reads was not reproduced with readers in a separate process and stays unexplained. Initial loads rose about 4 KB per page. [Receipts](ACCEPTANCE.md#recorded-results); `tools/stream_latency.py` runs the [office measurement](ACCEPTANCE.md#stream-latency-run). |

  Open: the budget 3 and 4 caps ([waiting on the user](#waiting-on-the-user)). The proxy's idle timeout (budget 6) stays NOT RUN under the hosting hold.

- [ ] **Office step 4:** confirm the current-page change highlight (O10), the live estimate, a status change during a read (N-01) and elapsed time on a later page (R-01) with a running execution. A local SSIS run advanced elapsed time on page two, showed both estimates, marked the changed row and transferred focus to Refresh when the detail reached Ended. The native O10 check failed: reduced motion suppressed the highlight animation, and its paging and read-count assertions did not run. N-01 passed with a controlled response. O10, the natural race and the office run remain open. [Browser results](ACCEPTANCE.md#local-browser-follow-ups-6-december-2026).
- [ ] **Browser follow-ups:** F003 fixed on 6 December: Status Done moves focus to the Status trigger (without scrolling) before its declarative hide, so after a lone Timeline click focus no longer returns to, or stays on, the Timeline point. The popover test double now restores focus to the element focused at show time, as Chromium does, and a hide button no longer takes focus on click; headless Chrome 158 passed the F003 check and the Overview, sort/Package, detail and History checks against the local SSISDB (`.local/reports/frontend/20261206-f003-fix/`; Codex gpt-6.2-sol accepted in round 2, `.local/reports/reviews/20261206-f003-sol/`). Both Tokyo calendar extremes reproduced in a controlled browser run. Advisory R1-F003 defers `dvh`/`svh` for the 70/50/60/75vh caps until real mobile Safari/Chrome checks with the address bar shown and hidden. [Browser results](ACCEPTANCE.md#local-browser-follow-ups-6-december-2026).
- [ ] **Before the next stage:** review all tests for redundant cases; remove tracked files that are no longer needed, then compact the docs; rename the repository and update its description, version number and favicon (the repository does not appear in GitHub search). From the user's 7 December notes.
- [ ] **Source-size follow-ups:** revisit the remaining table/popover CSS and reader/paging/lifecycle candidates when those areas change (C5–C7, J2–J14 and D2 in `.local/reports/frontend/20261117-size-survey/survey-report.md`).
- [ ] **R-20:** fold into the next change of the affected tests.
- [ ] **Phase 5 close-out:** remove the numbering of this file and the [completed index](#completed-work), keeping headings and Git history only.

## Acceptance gates

`Complete locally`, `Accepted`, `Deferred` and `NOT RUN` stay distinct; a written procedure or simulated environment is not a pass. [Acceptance procedures](ACCEPTANCE.md) define the checks.

### API and backend gates

| Gate | Status | Evidence or next action |
| --- | --- | --- |
| C8.1–C8.2c | Complete locally | Contract/native replay under the administrator and two impersonated readers; workload cardinality, observation, aggregate and history results; query remedies; resource and concurrency replay ([results](ACCEPTANCE.md#recorded-results)). Four-client acceptance does not establish sustained capacity. HTTP disconnect leaves SQL running until its timeout. Open (C8.2c.3): driver/server completion and cleanup after disconnect, cancellation and timeout under a reader identity and representative load. |
| C8.3 | Planned; identity unavailable | Actual Windows-reader API sign-in/HTTP, hidden/absent equivalence and network timings. Legacy reader replay or administrator impersonation does not substitute. |
| SQL changes at volume | NOT RUN | 100,000 executions (judged beyond expected use by the user, 14 November) and an office catalog for the November SQL changes; plan reuse across pooled connections over time, across sort changes on a cached batch, around the logging-level index and on real views with selective filters; the exact package filter and both opt-in estimate paths under reader identities at representative volume; naturally occurring duplicate `LOGGING_LEVEL` rows; parameter paging with scopes interleaved by ID or hundreds of parameters per execution; the server label on a renamed host or SQL Azure. |
| R-08 remainder | NOT RUN | A login without SSISDB access, an office Windows reader serving the API, and the offline/restoring-after-connect race through the API. |
| `pyodbc` 5.5.0 (R-23) | Office validation unreported | The office confirmed 5.3.0 with ODBC Driver 17 on 16 November. |
| OBS-02 | Partly unobserved | Native cleanup-failure observation; use the controlled procedure when the condition exists. |
| Reader SHOWPLAN | NOT RUN | The required permission is unavailable. Do not grant permissions merely to pass a check. |
| Real active / Scale Out | Incomplete | Observe representative live state; synthetic active responses and local static catalogs do not close this. |
| Transfer/render/network budgets | Open | In the office run the 50-row execution page's p95 was 166 ms (dashboard on the PC, SQL Server on another machine, loopback client); browser transfer, render and test-network p95 remain unmeasured. The extreme event response is 43,238,902 bytes at 200 rows. |
| Hosting (B5c, HOST-01/02/03, OBS-03 host part) and production streams | Deferred | No deployment or production stream acceptance. |

### Browser gates

Office runs (user reports, 16 November – 1 December) covered Windows 10 22H2 and Windows 11 Enterprise 25H2, Chrome 158 and Edge 157–158, SQL Server 2022 and 2016 (works; support not required), Python 3.11 and 3.14. Observed: sensitive values redacted; one popover at a time and their shortcuts; Clipboard API Copy; the full screen walkthrough with keyboard shortcuts, the native calendar popup and 125% browser zoom; 150% Windows scaling; real tab switches; pause kept across reload and across Back from History and from execution detail; status 6 as Ended unexpectedly; a running execution; the office Python suite (577 tests, 32 skipped) under Python 3.14. On 7 December the office tested with Windows 11 Enterprise 25H2, Python 3.14, Chrome and Edge 158, a server range from 1 January 2026 to today, SQL Server 2022 (reported as build 20348) and 2016, and the dependency versions in `requirements.txt`.

| Check | Status | Still needed |
| --- | --- | --- |
| Hidden-tab return (VIS-01–03) | Office Overview observed. Local trusted events passed Overview due-time and running-detail pause checks. Delayed reads and denial passed with controlled responses. | Live-update return in the office and the remaining running-detail delay/return cases. The controlled overdue live-update return reproduced the extra read above. |
| Cached-document return (CACHE-01) | Fresh-document return observed in the office and locally. Local Back preserved the pause state and detail fragment. Retained path NOT RUN. | `pageshow.persisted: true` followed by one reload at page one with the entry's pause. Chromium reported `no-store` and browsing-instance reasons for fresh returns. |
| Corporate/cross-browser (BROWSER-01) | Walkthrough on office Windows 10. Local Chrome and Edge layout checks, Firefox navigation and controlled failures passed. | Managed Windows 11 walkthrough, failure paths and lifecycle. Include Safari where used. |
| Running execution subcases | Native local R-01, estimates, changed-row marker and completion focus observed. N-01 controlled response passed. | Office step 4 and the naturally occurring race. |
| Large range and reversed rows | Last 180 days passed on 27 local rows. A controlled reversed row rendered both timestamps and an unknown duration. | A large native Last 180 days cohort and a native reversed row. |
| Accessibility | Office high contrast and local emulated reduced motion/forced colors checked. | Screen-reader status and progress announcements (N-10). |
| Reader matrix | Incomplete | Populated event/value cases, real policy/visibility changes and independent readers; the SQL identity of the office runs is unrecorded. |

## Completed work

| Phase | Delivered locally |
| --- | --- |
| 0–1 baseline and backend | Workflow/field inventory, app factory and configuration, owned query resources and timeouts, strict legacy inputs and safe errors, pinned runtime (CPython 3.14.10, pip 26.3), controlled SSIS fixture and Windows-reader legacy replay, correlated timing/error events. Backend checklist 25/30 full PASS. |
| 2 Stage C API | C1a–C7b: contract and OpenAPI, typed timestamps and BIGINT strings, creation-cohort cursor pages, 12 global sorts, navigation, summary, timeline, execution metadata, executable and child observations, events, parameters and overrides with redaction, history and estimates. |
| 3 first native screen | D1a–D3c.1: Vite build and prefix-safe assets, database-free shell, API client, selection and URL restore, server-sorted pages, in-place refresh with one polling owner. |
| 4 native workflows | P4.1a–P4.7c: execution detail and its sections, events, parameters, overrides, History, timeline and charts, the legacy inventory and supported bookmark mapping, local workflow integration. |
| Legacy replacement | G01 independent exact/LIKE History, G02 operational labels, G05 prefix-safe legacy links; legacy integration review accepted 27 October. |

Numbered work since 4 November (the numbering ends at Phase 5 close-out):

| # | Work | Commits |
| --- | --- | --- |
| 3 | P5.1 change detector and the P5.2 decision record | `ecc5324`, `55a1908`, `aec4339` |
| 4 | Package filter, detail and running-row estimates | `d4ffa47` through `72e673a` |
| 11, 20 | `RECOMPILE` narrowed, then the page-selection hints removed (the user's decision) | `a44ef35`, `6fd1b6f` |
| 12 | Reversed timings keep their rows (D4 option A) | `34bfe8e` |
| 18 | Deterministic calculated-sort logging lookup | `3648ad4` |
| 22 | First documentation compaction (D3 option A) | `4cf6211` |
| 25 | Baseline 2025 browser floor | `e73afa7`, `b463cb7`, `da6dd36`, `d2a1cf3` |
| 29, 30 | Codex full review of 19 November, batches A–K (J left as is, R-14 deferred) | `dc55f2b` through `d6ad172`, `69d2d33` |
| 31, 32 | P5.2 record revision and loopback stream prototype | `fcef650`, `5a0a6a3` |
| 33 | Status 6 shown as Ended unexpectedly and counted with Failed | `f498ddd` |
| 37 | Shared paging helper (D1/Q1) | `31f69fb` |
| 38 | History name suggestions and `GET /api/v1/packages` | `802b500` |
| 39 | Authored size reported only; packaged budget enforced (D6/Q3) | `ac854f0` |
| 42 | `/css-tidy` skill | `5a96abf` |
| 44 | Work before Phase 5: R-08 and Q7 (`c6cc559`), Q2 (`f2b4380`), code splitting (`42ace55`), load baseline, second documentation compaction | `539421d` through `d3b3d31` |
| 45 | Phase 5 decisions (one leader tab per browser, budgets, anonymous frames) and `/local-tidy` | — |

Styling, layout and office-feedback rounds are not indexed; they are in Git and in `718fb00:docs/PROGRESS.md`.

## Reviews

Backend, frontend, UX and the 27 October legacy integration reviews are accepted; the full-project reviews of 9 and 10 November (both of `72e673a`, no P1 or P2) and the Codex review of 19 November are fixed except the items [waiting on the user](#waiting-on-the-user), R-20 under [next actions](#next-actions) and R-24 (previously declined). Reports: `.local/reports/reviews/20261109-full-review-claude-opus-5-5/`, `.local/reports/reviews/20261110-full-review-claude-fable-5-2/`. The full disposition table is in `718fb00:docs/PROGRESS.md`. Reviews follow [the review process](PROJECT_REVIEW.md).

## Documentation maintenance

While a task is open its entry may hold submilestones and open checks. When it completes, reduce it to a line in the [completed index](#completed-work), or drop it if it was styling or layout. Measurements and procedures belong in [acceptance](ACCEPTANCE.md); behaviour belongs in the contract, architecture or installation guide. Link to sections by heading rather than by task number. Record candidate/commit, native versus synthetic conditions, measurement limits and cleanup. Each frontend milestone records its authored and packaged size deltas. Private evidence stays in the ignored `.local/reports/` folders.
