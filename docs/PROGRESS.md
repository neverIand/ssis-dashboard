# Implementation progress

Updated 12 December 2026. Development base: `dev-next`. [Roadmap](roadmap.md) owns scope and priorities; [architecture](ARCHITECTURE.md) owns design. This file owns current status, open work, user decisions and acceptance gates. Completed work keeps one index line; its full record is in Git: through 4 December 2026 at `718fb00` (`git show 718fb00:docs/PROGRESS.md`), through 1 December at `42ace55`, through 15 November at `6180174`, through 25 October at `864ec53`, and before the 17 October consolidation at `36b48f8`.

## Current status

| Area | Status |
| --- | --- |
| Backend and read-only API | 16 GET operations, 12 execution sorts, an exact package filter, opt-in active-run estimates and the change stream, implemented locally. Stage C stays open for reader and representative-environment acceptance. |
| Native screens | Overview, execution detail and History with legacy bookmark mapping (P4.1a–P4.7c, G01/G02/G05) and the later UX and office-feedback rounds, complete locally. This does not approve legacy retirement or a homepage switch. |
| Live updates (Phase 5) | Complete on the development server (P5.3a–f, 2–4 December); on 7 December the user raised the detector page caps (budgets 3 and 4) to 2,200 and 1,600 ([summary](ACCEPTANCE.md#earlier-results)). The proxy idle timeout (budget 6) stays NOT RUN and production streams stay under the hosting hold. |
| SQL performance | Complete locally: the page-bounded event counts (4 December; the office execution page's p95 fell from 1,364 to 166 ms over loopback without streams), detail event counts (5 December) and cohort-wide warning/error sorts (10 December); plan reuse studied with no change. Reader timings, pattern History and plan behaviour as the office catalog grows are on the [next office run](ACCEPTANCE.md#next-office-run), after the office server's upgrade; they follow the close-out (the user, 11 December). |
| Environment and hosting | Unavailable-environment acceptance stays parked (18 October instruction); hosting and production streams stay deferred (15 October instruction). Local checks do not close these gates. |

**Latest verification (10–11 December 2026).** Managed Edge and Chrome on the office VDI passed the [office browser subcases](ACCEPTANCE.md#office-browser-run-10-december-2026) and the [follow-up](ACCEPTANCE.md#office-follow-up-11-december-2026), and the [administrator SQL sample](ACCEPTANCE.md#office-administrator-sql-sample-11-december-2026) measured Overview and History in the office. Locally, live updates passed across real Chrome tabs and the cohort-wide warning/error sorts passed with the native tests against the local SSISDB ([records](ACCEPTANCE.md#earlier-results)). On 11 December the test review left Python at 628 tests (33 opt-in skips; 627 after the container files were removed) and Node at 845.

## Waiting on the user

| Decision | Context |
| --- | --- |
| Full-project review fixes | The 12 December review ([reviews](#reviews)) proposed batches A–L. A–E are done (in [next actions](#next-actions)), with follow-ups for A, B and D; F–L and decisions D1–D4 wait (`.local/reports/reviews/20261212-full-review-gpt-6.3-astra/decisions.md`). |
| Alpha entry | Entering alpha after Phase 5 and its checklist are the user's decision ([roadmap](roadmap.md#delivery-phases)). |
| Full-review leftovers | R-14 at cutover (the native event-kind tuple and two legacy links); R-15/D2 (one estimate SQL shape or four; the review recommends keeping four); R-05/D7 (local SQL Server stability and the plan-eviction hypothesis); Q9 (independence from memory notes); UX D5 (the meaning of a NULL executable result). Records: `.local/reports/reviews/20261109-full-review-claude-opus-5-5/decisions.md`, `.local/reports/reviews/20261110-full-review-claude-fable-5-2/decisions.md`. |
| Named stream frames | Frames stay anonymous; a comparison of anonymous and named frames comes later. Authorization expiry waits for the hosting policy. |
| Chart library (J5/L3) | On hold: a lightweight library with interactive legends. The user judged ECharts too heavy (7 December); small features such as interactive legends favour a specialised library, since adding them to in-house chart code adds maintenance. Axis design and selecting narrow bars on long ranges remain open. A candidate that needs a lazy chunk also needs its load/failure state and previous-build asset retention. |
| Accessibility batch (K8, N-10) | High contrast was tried in the office on 25 November and closed for now. Reduced motion and the forced-colors row marker passed local Chrome emulation. Screen-reader checks including the live status line and refresh-progress announcements remain open. Office checks with reduced motion on and off are low priority: Windows animations lag on the user's CPU-only VDI (7 December). |
| `.local` leftovers | Five Codex scratch folders this account cannot read, `npm-cache/`, the root `.venv`, the empty `collab-access/` and the stale `design-system-gallery` launch entry (the user, 2 December: later). |

## Next actions

- [ ] **Full-review fixes A–E (12 December):**
  - [x] A · page retry (R-01): a page move that fails temporarily keeps its target, so Retry and refresh read the requested page in detail sections and standalone History; Latest, a new selection, a reset or a lasting failure drops it. In detail the move belongs to its read until that read fails temporarily, so a cancelled move is not replayed, and switching or closing a section drops a kept move; Next needs the following cursor in the current path, and the rows of a path reset to page one are not kept through an outage. Node 849/849, with four tests that fail without the fix; the host's Events check now reaches page 3 after a stopped server. Authored +1,273 B, packaged +196 B. Accepted by Codex gpt-6.2-sol in six rounds (the sixth on the user's word). Left for a follow-up (also before this change): after a failed refresh, Latest or a new order shows the old rows as page one while the execution read waits.
  - [x] B · detector time (R-02): a seed or poll page starts the gap and blind windows it opens from when its read ended, and ends gaps from when its read began, so a slow seed, a slow page or a later page of a cycle no longer shortens the 60 s window. A reseed also looks up a gap due its final read and keeps a carried gap's own window, looking for new gaps only above the replaced state's mark unless that mark moved down (so a gap that had its final read is not reopened); a rejected poll page changes no state, and an outage is measured from the last poll page's start or a seed's end, so a long cycle or a seed slower than the window no longer starts another seed. Python tests for each case fail without the fix; the native change queries pass against the local SSISDB. Accepted by Codex gpt-6.2-sol in five rounds. Left for a follow-up (all also before this change, the user's choice on 12 December): a reseed at the gap limit can drop an open carried gap for a new one; a mark that moves down drops a carried gap above it and can reopen one that had its final read (both need a record of examined IDs); and while the state stays incomplete, seeds slower than the window can run back to back, as the reseed timer starts at a seed's start.
  - [x] C · estimate freshness (R-03): an older estimate read cannot overwrite a newer cached result. Each read takes a stamp (a clock reading and a counter) before its query; its value expires a lifetime after that reading (a read slower than the lifetime is not cached) and, while cached, is never replaced by a read stamped earlier, even on a shared clock tick. After an eviction an earlier read can refill the entry, still within its own lifetime. No lock is held during SQL and the cache keeps no extra records. Tests for detail-first and list-first reads around a removed sample, both completion orders on one clock tick, cached absence, expiration, eviction and unrelated keys fail without the fix. Accepted by Codex gpt-6.2-sol in two rounds.
  - [x] D · optional transport (R-04): a page refused any part of the change transport (a channel or tab ID, or a lock request or hello that throws at once, at start, on a return to the tab or on a timed retry) polls, as without the API, and leaves no channel, listener, timer or lock request behind. History's whole mount is inside its cleanup boundary and records each suggestion widget as it mounts, so a stream or widget that fails to start leaves no listener behind, even across settings retries. Left for a follow-up: a component that throws partway through its own mount because served markup is missing (the History chart toggle, section-table nodes) still strands its own listeners; no trigger with valid markup is known. Also left (fault injection only; spec-conforming APIs do not throw there): a channel send that throws after the tab leads, a new EventSource whose listener registration throws, and a HEAD fetch that throws instead of rejecting. Node tests for each case fail without the fixes; in Chrome with live updates on, History with a refused channel shows Polling after one History read (HEAD: a settings error and no read), and a normal page is Live. Sizes: authored 352,843 B (+180), packaged 68,195 B (+4). Accepted by Codex gpt-6.2-sol in three rounds.
  - [x] E · catalog recovery (R-05): a denied (401/403) catalog page clears the search position with its choices, so Retry rescans the same scope and text from the first page instead of showing a later page as the whole catalog; a 503, timeout or expired cursor behaves as before. After a denial, History's suggestions show five names again, and Overview's Retry keeps keyboard focus on the search box while it reads. Node tests for the search owner and both pickers (Overview's folder filter, History's suggestions) fail without the fix; in Chrome on a synthetic preview of twelve folders whose second page is denied once, History's Retry rereads from the first page (cursors: none, o5 denied, none, o5, o10), lists Folder 01–05 and Load more reaches all twelve (HEAD: Folder 06–12, marked complete). Sizes: authored 353,070 B (+227), packaged 68,240 B (+45). Accepted by Codex gpt-6.2-sol in two rounds.
- [ ] **Mobile viewport units:** the 70/50/60/75vh caps keep `vh`; `dvh`/`svh` wait for real mobile Safari and Chrome checks with the address bar shown and hidden (advisory R1-F003).
- [ ] **Alpha:** the [roadmap](roadmap.md#next) step, including the repository rename, description and favicon (the user's 7 December notes: the repository does not appear in GitHub search).
- [ ] **Source-size follow-ups:** revisit the remaining table/popover CSS and reader/paging/lifecycle candidates when those areas change (C5–C7, J2–J14 and D2 in `.local/reports/frontend/20261117-size-survey/survey-report.md`).

## Acceptance gates

`Complete locally`, `Accepted`, `Deferred` and `NOT RUN` stay distinct; a written procedure or simulated environment is not a pass. [Acceptance procedures](ACCEPTANCE.md) define the checks.

### API and backend gates

| Gate | Status | Evidence or next action |
| --- | --- | --- |
| C8.1–C8.2c | Complete locally | Contract/native replay under the administrator and two impersonated readers; workload cardinality, observation, aggregate and history results; query remedies; resource and concurrency replay ([results](ACCEPTANCE.md#recorded-results)). Four-client acceptance does not establish sustained capacity. HTTP disconnect leaves SQL running until its timeout. Open (C8.2c.3): driver/server completion and cleanup after disconnect, cancellation and timeout under a reader identity and representative load. |
| C8.3 | Planned; identity unavailable | Actual Windows-reader API sign-in/HTTP, hidden/absent equivalence and network timings. Legacy reader replay or administrator impersonation does not substitute. |
| SQL changes at volume | NOT RUN | 100,000 executions (judged beyond expected use by the user, 14 November) and an office catalog for the November SQL changes; plan reuse across pooled connections over time, across sort changes on a cached batch, around the logging-level index and on real views with selective filters; the exact package filter and both opt-in estimate paths under reader identities at representative volume; naturally occurring duplicate `LOGGING_LEVEL` rows; parameter paging with scopes interleaved by ID or hundreds of parameters per execution; the server label on a renamed host or SQL Azure. |
| R-08 remainder | NOT RUN | A login without SSISDB access, an office Windows reader serving the API, and the offline/restoring-after-connect race through the API. |
| `pyodbc` 5.5.0 (R-23) | Confirmed in the serving office runtime | CPython 3.14.10 x64, pip 26.3, pyodbc 5.5.0 and Microsoft ODBC Driver 17 (`SQL_DRIVER_VER` `17.10.0006`). The configured connection reached SQL Server `13.0.6500.1`. [Office follow-up](ACCEPTANCE.md#office-follow-up-11-december-2026). |
| OBS-02 | Partly unobserved | Native cleanup-failure observation; use the controlled procedure when the condition exists. |
| Reader SHOWPLAN | NOT RUN | The required permission is unavailable. Do not grant permissions merely to pass a check. |
| Real active / Scale Out | Incomplete | Observe representative live state; synthetic active responses and local static catalogs do not close this. |
| Transfer/render/network budgets | Open | In the office run the 50-row execution page's p95 was 166 ms (dashboard on the PC, SQL Server on another machine, loopback client). Individual 10 December loopback browser transfer sizes and times are recorded. The browser render and test-network budgets remain open. The extreme event response is 43,238,902 bytes at 200 rows. [Office results](ACCEPTANCE.md#office-browser-run-10-december-2026). |
| Hosting (B5c, HOST-01/02/03, OBS-03 host part) and production streams | Deferred | No deployment or production stream acceptance. |

### Browser gates

Office runs (user reports, 16 November – 7 December) covered Windows 10 22H2 and Windows 11 Enterprise 25H2, Chrome 158 and Edge 157–158, SQL Server 2022 and 2016 (works; support not required), Python 3.11 and 3.14. Observed: sensitive values redacted; one popover at a time and their shortcuts; Clipboard API Copy; the full screen walkthrough with keyboard shortcuts, the native calendar popup and 125% browser zoom; 150% Windows scaling; real tab switches; pause kept across reload and across Back from History and from execution detail; status 6 as Ended unexpectedly; a running execution; the office Python suite (577 tests, 32 skipped) under Python 3.14. The 10–11 December environment is in the [next office run](ACCEPTANCE.md#next-office-run).

| Check | Status | Still needed |
| --- | --- | --- |
| Hidden-tab return (VIS-01–03) | Office Chrome Live early/overdue returns, second visible window and Overview pause/manual refresh passed. Managed Edge passed delayed list and summary returns on both sides of completion and the delayed summary retry. In the office preview, Edge also passed early and overdue returns with live updates disabled, plus controlled denial and explicit recovery. Local trusted events passed the running-detail pause check. | Initial startup, remaining timer and `resync` ordering, and running details. |
| Cached-document return (CACHE-01) | Office Chrome confirmed a fresh Back with page one and Paused. Managed Edge preserved the selection and detail fragment across Back/Forward. Retained path NOT RUN. | `pageshow.persisted: true` followed by one reload at page one with the entry's pause. Chrome's office diagnostic reported `no-store` and `no-store-with-js-network-request`. |
| Corporate/cross-browser (BROWSER-01) | Managed Windows 11 Edge root-mount walkthrough, native calendar, responsive header and summary, keyboard navigation, scheduled-poll focus, Ended reload and controlled History recovery observed. The managed Edge loopback prefix, deep links and controlled denial passed. A naturally expired cursor recovered to page one. The office Windows 10 walkthrough and local browser checks also passed as recorded. | The open lifecycle and accessibility cases. Include Safari where used. |
| Running execution subcases | Native local R-01, estimates, the changed-row marker (O10, under reduced motion) and completion focus passed with one local `Probe.dtsx` run on 10 December ([summary](ACCEPTANCE.md#earlier-results)). N-01 controlled response passed. No execution in the observed office cohort was running on 10 December. | A running execution in the office (O10, R-01, the live estimate) and N-01's natural race. |
| Large range and reversed rows | Last 180 days passed on 27 local rows. A controlled reversed row rendered both timestamps and an unknown duration. | A large native Last 180 days cohort and a native reversed row. |
| Accessibility | Office high contrast, the managed Edge History status element's `role="status"` and keyboard focus through a poll, and local emulated reduced motion/forced colors checked. | Screen-reader status and progress announcements (N-10). |
| Reader matrix | Incomplete | Managed Edge loaded populated events and parameters under the configured office administrator connection. Populated Overrides, policy and visibility changes, and real Windows readers remain open. [Office follow-up](ACCEPTANCE.md#office-follow-up-11-december-2026). |

## Completed work

| Phase | Delivered locally |
| --- | --- |
| 0–1 baseline and backend | Workflow/field inventory, app factory and configuration, owned query resources and timeouts, strict legacy inputs and safe errors, pinned runtime (CPython 3.14.10, pip 26.3), controlled SSIS fixture and Windows-reader legacy replay, correlated timing/error events. Backend checklist 25/30 full PASS. |
| 2 Stage C API | C1a–C7b: contract and OpenAPI, typed timestamps and BIGINT strings, creation-cohort cursor pages, 12 global sorts, navigation, summary, timeline, execution metadata, executable and child observations, events, parameters and overrides with redaction, history and estimates. |
| 3 first native screen | D1a–D3c.1: Vite build and prefix-safe assets, database-free shell, API client, selection and URL restore, server-sorted pages, in-place refresh with one polling owner. |
| 4 native workflows | P4.1a–P4.7c: execution detail and its sections, events, parameters, overrides, History, timeline and charts, the legacy inventory and supported bookmark mapping, local workflow integration. |
| Legacy replacement | G01 independent exact/LIKE History, G02 operational labels, G05 prefix-safe legacy links; legacy integration review accepted 27 October. |

Since 4 November:

| Work | Commits |
| --- | --- |
| Phase 5 live updates: the change detector (P5.1), the decision record, its revision and the loopback stream prototype (P5.2), the decisions on one leader tab per browser, budgets and anonymous frames, and the development-server delivery (P5.3a–f; each part accepted by Codex gpt-6.2-sol, `.local/reports/reviews/2026120[2-4]-p53*-sol/`) | `ecc5324`, `55a1908`, `aec4339`, `fcef650`, `5a0a6a3`, `eac3e6e`, `797bf81`, `3c04414` through `2b8b7fb` |
| Stream frames served by the page's read position, so an opening, join or return `resync` the read reflects costs no read ([results](ACCEPTANCE.md#earlier-results)) | `a64b694` |
| SQL performance pass: page-bounded event counts, detail event counts and cohort-wide warning/error sorts; plan reuse studied with no change ([summaries](ACCEPTANCE.md#earlier-results)) | `6488aa5`, `7bc957e`, `49959c5`; plan reuse `cdd5efc`, `af42a98` |
| Package filter, detail and running-row estimates | `d4ffa47` through `72e673a` |
| `RECOMPILE` narrowed, then the page-selection hints removed (the user's decision) | `a44ef35`, `6fd1b6f` |
| Reversed timings keep their rows (D4 option A) | `34bfe8e` |
| Deterministic calculated-sort logging lookup | `3648ad4` |
| First documentation compaction (D3 option A) | `4cf6211` |
| Baseline 2025 browser floor | `e73afa7`, `b463cb7`, `da6dd36`, `d2a1cf3` |
| Codex full review of 19 November, batches A–K (J left as is, R-14 deferred) | `dc55f2b` through `d6ad172`, `69d2d33` |
| Status 6 shown as Ended unexpectedly and counted with Failed | `f498ddd` |
| Status Done returns focus to the Status trigger after a Timeline click (F003; Codex accepted in round 2) | `f54062b` |
| Shared paging helper (D1/Q1) | `31f69fb` |
| History name suggestions and `GET /api/v1/packages` | `802b500` |
| Authored size reported only; packaged budget enforced (D6/Q3) | `ac854f0` |
| `/css-tidy` and `/local-tidy` skills | `5a96abf`, `14e6764` |
| Test review before alpha: a similarity scan of all 1,355 test bodies found no duplicated case; the 12 tests the children, events and executables routes repeated now share one base, and test names lost their review IDs (R-20, begun in `244861a`). Python 628 and Node 845 unchanged; five source mutations caught; Codex gpt-6.2-sol accepted with changes, applied (`.local/reports/reviews/20261211-test-tidy-sol/`), 11 December | — |
| Documentation compaction before alpha: closed acceptance records reduced to one line each (full text at `6197a34`), status paragraphs shortened | — |
| Upstream hosting and IDE files removed (the user's choice, 11 December): the Ubuntu 16.04/Python 3.6 container files and their compose test, the IIS `web.config`, `.codeclimate.yml` and the Visual Studio project; hosting will add its own. Unused legacy assets stay | — |
| Work before Phase 5: R-08 and Q7 (`c6cc559`), Q2 (`f2b4380`), code splitting (`42ace55`), load baseline, second documentation compaction | `539421d` through `d3b3d31` |

Styling, layout and office-feedback rounds are not indexed; they are in Git and in `718fb00:docs/PROGRESS.md`.

## Reviews

Backend, frontend, UX and the 27 October legacy integration reviews are accepted; the full-project reviews of 9 and 10 November (both of `72e673a`, no P1 or P2) and the Codex review of 19 November are fixed except the items [waiting on the user](#waiting-on-the-user) and R-24 (previously declined). Reports: `.local/reports/reviews/20261109-full-review-claude-opus-5-5/`, `.local/reports/reviews/20261110-full-review-claude-fable-5-2/`. The full disposition table is in `718fb00:docs/PROGRESS.md`. Reviews follow [the review process](PROJECT_REVIEW.md).

The full-project review of 12 December (Codex gpt-6.3-astra at max effort, of `864b3aa`) found 15 findings: P1 0, P2 1, P3 11, P4 3; 13 NEW, 2 REGRESSION; 14 VERIFIED, 1 PLAUSIBLE; 5 of 20 hypotheses REFUTED; earlier reviews missed 10 of the 13 NEW mechanisms. Batches A–E are done ([next actions](#next-actions)); F–L wait. Report: `.local/reports/reviews/20261212-full-review-gpt-6.3-astra/`.

## Documentation maintenance

While a task is open its entry may hold submilestones and open checks. When it completes, reduce it to a line in the [completed index](#completed-work), or drop it if it was styling or layout. Measurements and procedures belong in [acceptance](ACCEPTANCE.md); once a record's checks are closed or carried by the [next office run](ACCEPTANCE.md#next-office-run) or a [gate](#acceptance-gates), it becomes one line under [earlier results](ACCEPTANCE.md#earlier-results) with its full text left in Git; behaviour belongs in the contract, architecture or installation guide. Link to sections by heading rather than by task number. Record candidate/commit, native versus synthetic conditions, measurement limits and cleanup. Each frontend milestone records its authored and packaged size deltas. Private evidence stays in the ignored `.local/reports/` folders.
