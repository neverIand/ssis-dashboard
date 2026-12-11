# Acceptance

Procedures and recorded results for the API, the browser screens, the legacy backend and the environment gates. [Progress](PROGRESS.md#acceptance-gates) owns the status of each gate; [the contract](API_CONTRACT.md) and [architecture](ARCHITECTURE.md) define expected behaviour. The full text of this material before the 4 December 2026 compaction is in Git: `718fb00:docs/API_ACCEPTANCE.md`, `718fb00:docs/FRONTEND_ACCEPTANCE.md` and `718fb00:docs/BACKEND_CHECKLIST.md`.

Use `PASS` only for the exact condition observed, `FAIL` for a behaviour mismatch and `NOT RUN` when the required browser, identity, fixture or condition is unavailable. A simulated event, a synthetic fixture or administrator impersonation is useful evidence of its own kind; it does not stand in for a real hidden tab, a restored cache entry, an actual reader sign-in or a production host. Keep private evidence in ignored dated runs under the [local-artifact rules](installation.md#local-artifacts) and publish only sanitized outcomes.

## Environment gates

| Gate | Required condition | Procedure |
| --- | --- | --- |
| C8.3 reader API HTTP | An actual approved Windows-reader session and the intended SQL connection. Repeat visibility, hidden-versus-absent and timing checks under that process identity. A browser login alone does not change SQL identity. Keep credentials out of chat and tracked files. | [Reader reference](SSIS_FIXTURE_PROJECT_GUIDE.md#reader-permissions-and-sign-in-reference), [shared checks](#shared-boundary-checks) |
| Reader SHOWPLAN | The permission already exists for the tested scope; never add grants to pass the check. | [SQL diagnostics](#sql-diagnostics) |
| Real active / Scale Out | Representative catalog data with the required identities and coverage. | [Fixture guide](SSIS_FIXTURE_PROJECT_GUIDE.md) |
| OBS-02 | An isolated, attributable native cleanup failure whose correlated `query_completed` event carries the failure stage and the cleanup flag. | [Legacy and backend checks](#legacy-and-backend-checks) |
| R-08 remainder | A login without SSISDB access, an offline or restoring database after connect, an office reader serving the API, in an isolated test environment. Compare API errors and the rendered recovery. | [Failure mapping](#legacy-and-backend-checks) |
| Hosting, production streams, cutover | Hosting must first be resumed; then the actual identity, proxy, HTTPS and capacity environment. | [Hosting checks](#legacy-and-backend-checks), [production streams](ARCHITECTURE.md#production) |

No browser procedure closes the SQL/WSGI/network distinction; the [workload protocol](#workload-protocol) governs those measurements.

## Next office run

Previously reported office environment (9 December 2026): Windows 11 Enterprise 25H2, Python 3.14, Chrome 158 and Edge 158, SQL Server 2022 (Windows build 20348) and SQL Server 2016 (works; support not required), a catalog with executions from 1 January 2026 to the current day, and the backend versions pinned in `constraints.txt` (applied by `requirements.txt`). Observed results are listed under [browser gates](PROGRESS.md#browser-gates). On 11 December the configured connection reached SQL Server 2016 (`13.0.6500.1`, compatibility level 130). The office test server will be upgraded to match the local instance (SQL Server 2022, compatibility level 160), so the SQL changes get no separate compatibility-level-130 check (the user, 11 December 2026).

The [10 December office run](#office-browser-run-10-december-2026) and [11 December follow-up](#office-follow-up-11-december-2026) record the observed subcases. Repeat the open subcases when their required conditions are available.

These checks follow the Phase 5 close-out and do not block it (the user, 11 December 2026).

1. **Before starting a preview:** use `LIVE_UPDATES_ENABLED` in the office configuration. Either old name (`CHANGE_DETECTION_ENABLED` or `CHANGE_STREAM_ENABLED`) stops startup. Record the serving backend revision, the SQL visibility scope, and the Python executable path, architecture, pip and `pyodbc` versions. If the browser or build changes, record the full Edge version (`edge://version`; the office policy requires the latest Edge), Windows version, profile management, application prefix and API capabilities again. Choose a creation range with at least two pages.
2. **Windows 11 walkthrough follow-ups:** repeat the managed-browser failures when the browser or candidate changes. The [11 December follow-up](#office-follow-up-11-december-2026) covers prefix startup and deep links, green Polling with live updates disabled, a controlled denial and native cursor expiry. The 10 December run covered the title row, Live and fallback colours, narrow dropdown, summary layout and focus through a History poll. Use [BROWSER-01](#browser-01-target-environment) and the [screen checks](#screen-checks).
3. **Real tab switches:** finish [VIS-01](#vis-01-idle-hide-and-return) with manual Refresh against a pending return timer. With live updates enabled, check a `resync` before an overdue cycle, a newer position and the calibration deadline. For [VIS-02](#vis-02-hide-and-return-during-work), the switch during initial startup remains open. The running-detail branch of [VIS-03](#vis-03-pause-and-nonretryable-stopping) remains open. Each normal detail cycle is the base read, then the active section.
4. **A long-running execution:** current-page change highlight (O10), elapsed/typical duration and expected end with estimates enabled, a later Overview page (R-01), and a natural status change during a read (N-01, NOT RUN unless observed). When it ends, check the open detail's refresh and focus: a focused Pause hands focus to Refresh. Do not start a shared package to obtain it.
5. **Retained-document return:** [CACHE-01](#cache-01-retained-document-return).
6. **Accessibility:** check reduced motion on the VDI when practical and hear the N-10 status and refresh-progress announcements on a real screen reader. High contrast was previously tried in the office.
7. **SQL performance pass screens** ([status](PROGRESS.md#current-status)):
   - first-page and 50-row continuation timings, SQL reads and compilation under real reader identities, starting with the [office administrator sample](#office-administrator-sql-sample-11-december-2026) for comparison;
   - first and continuation pages of the warning and error sorts over a narrow, a wide and a months-old range, with the per-grant and a role-based reader, cold and warm;
   - detail counts for both readers on an empty, a denied and a large execution;
   - exact and multi-package pattern History under real reader identities, including a continuation where available. Keep the driver phases and the SQL execution and compilation diagnostics used in the administrator sample.
   - on a later visit to the upgraded server, the hinted page counts' plans and reads as the catalog grows ([plan reuse](#plan-reuse-as-messages-grow-10-december-2026)).

     The [11 December follow-up](#office-follow-up-11-december-2026) records the compatibility level and synchronous automatic statistics settings used by the [plan reuse study](#plan-reuse-as-messages-grow-10-december-2026). Refresh those settings if the source or configuration changes. Record first-page latency and reads for a real reader.

## Browser procedures

### Prepare a run

1. Use the packaged build served by Flask at `/app/`, not the Vite harness ([run locally](installation.md#run-locally)). Reuse an attributed healthy preview or start one owned loopback process and record its PID, port and shutdown.
2. Use an ordinary browser that can really hide and restore a tab. The floor is Chrome/Edge 143, Firefox 146, Safari 26.2; an older version is unsupported, not a failure. For corporate acceptance use the real managed profile. An in-app browser run does not establish other environments.
3. Use a visible cohort with at least two pages; record bounds, order and size privately. Keep native SSISDB and synthetic results apart.
4. Capture API request order, times, statuses and request IDs. A normal Overview cycle is one execution page, then one summary with the returned bounds, then the timeline only when open.
5. Prepare isolated fixtures for a delayed list, delayed summary, summary-only retry, transient failure, denial and expired cursor; a missing fixture leaves its subcase NOT RUN. Never revoke real permissions or disturb a shared service.
6. Record each case with the [evidence template](#evidence-template).

An optional console observer records real lifecycle events without changing state:

```javascript
(() => {
  const record = (event) => console.info('frontend-acceptance', JSON.stringify({
    at: new Date().toISOString(),
    timeOrigin: performance.timeOrigin,
    event: event.type,
    visibility: document.visibilityState,
    persisted: 'persisted' in event ? event.persisted : null,
  }));
  document.addEventListener('visibilitychange', record);
  window.addEventListener('pagehide', record);
  window.addEventListener('pageshow', record);
})();
```

Inspection itself can affect cache eligibility; record how evidence was collected and never remove cache or access policies to obtain a pass.

### VIS-01: idle hide and return

With production scheduling and auto refresh on: wait for a cycle, hide and return several times before the displayed next refresh, then stay hidden past it and return; also press Refresh while a return timer is pending.

**Pass:** no cycle starts while hidden; an early return makes no request and keeps `lastCompleted + delayMs` (including backoff); a late return starts exactly one cycle for the current page; manual Refresh is immediate and replaces the timer. With live updates on, early and overdue are judged against `lastCompleted + delayMs` as recomputed when hiding ends the stream's coverage: the interval instead of the 5-minute calibration, still stretched by a slow read and by a failure's backoff. After a fast covered read (a 30 s delay) a return 45 s later is overdue; after a 10 s read (a 50 s delay) it is early. The return's new or joined stream also sends a `resync`. An early return then makes no read when the page's last full read reflects the `resync` position and exactly one otherwise; an overdue return makes its one regular list/summary cycle: a `resync` that arrives before that cycle begins adds nothing (one regular read, no extra read), and one that arrives while it runs adds none when the cycle reflects it and exactly one more cycle when the position is after it or cannot be compared (a response or the frame without a position, another detector run, an Overview first page with an open-ended window whose end the browser fixed); check reflected, after and not comparable, and the order of the `resync` and the cycle. Run the case with live updates off as well. Without real hidden/visible events the case is NOT RUN.

### VIS-02: hide and return during work

With delayed list and delayed summary fixtures: hide during the pending read and return before and after it completes; repeat rapid switches, a delayed summary retry and an initial or selection load.

**Pass:** one resource request at a time; work active on return finishes without an extra resync and schedules normally (with live updates on, a fresh or join `resync` arriving during that read queues exactly one follow-up read when its position is after that read's position or cannot be compared with it, and none when that read reflects it); work finished while hidden follows VIS-01's rule; an old response cannot affect a new selection.

### VIS-03: pause and nonretryable stopping

Pause, hide and return past the interval, refresh manually, resume. On a genuinely running execution detail, also pause and keep the tab visible past the interval before the manual refresh and resume (a controlled running fixture is labelled separately; without a native running execution that case stays NOT RUN). Then let an isolated denial stop automation, hide and return, and recover through the explicit action.

**Pass:** pause survives hide/return and manual refresh; resume starts one refresh or joins active work; denial clears protected data and does not restart on return.

### CACHE-01: retained-document return

Open a deeper Overview page, pause, follow an execution link and go Back; repeat with auto refresh on and from execution detail (with a section fragment).

**Pass:** `pageshow.persisted: true` is followed by one reload; the new document loads the URL selection at page one with the history entry's pause (and the fragment's tab on detail). An ordinary fresh Back is recorded separately and does not pass this case. The shells are `no-store`, so the retained path may never occur.

### BROWSER-01: target environment

Run in the actual corporate Edge/Chrome and each other browser in use.

| Area | Expected |
| --- | --- |
| Startup and links | Packaged assets load directly and under a prefix; deep selections reload; generated links keep the prefix. |
| Selection and paging | Canonical names survive unchanged closes; folder changes clear project; the exact Package item applies with Enter/Apply and survives other changes; server order and cursors are used; CR/LF, Unicode and markup render literally. With estimates on, a running row reads "Elapsed: … · typical …" with the sample count and expected end in its title. |
| Keyboard and refresh | Tab order works; busy actions send nothing; completion does not take focus the user moved. |
| Layout | 1280/768/360 px and zoom: readable labels, reachable controls, table overflow inside its own region. |
| Failure and recovery | Transient failures label retained data; denial clears it; retries keep the scope without loops; request IDs wrap. |
| Lifecycle | VIS-01–03 and CACHE-01. |

### Screen checks

Regression checks for each screen, at root and under a prefix, about 1280/800/375 px, with keyboard and pointer. Record native and fixture results separately.

**Overview**
- Created presets (24h, 7d, 30d, Today; 180d only when `API_MAX_RANGE_HOURS` ≥ 4320) apply in one click with a relative URL token; refreshes re-anchor on server time. Custom range: date-only includes both dates, timed ends are exclusive, repeated wall times need an occurrence, skipped ones fail locally. While a read is pending, Custom prefills from the page on view, else from the bounds the pending or failed read sent, else blank.
- Status is a draft until Done, outside click or Tab out; Escape discards it and refocuses the trigger. A click on a card, scope link or header while a draft is open applies one merged change. Reset keeps scope, order and size.
- Summary cards keep the all-status cohort and keep focus while loading; Other shows the remainder and disappears (focus to Total) when it reaches zero.
- Headers sort on the server with correct `aria-sort` (IDs, times, durations, counts start descending; names and status ascending); the Sort select offers the other keys. Page sizes 25/50/100/200 plus a URL limit such as 37.
- ID and package links open the same detail with the applied selection as context, also with an open Status draft; folder/project links apply exact scope.
- Timeline: starts closed and adds no read until opened; Day/Hour buckets and stacks match the table alternative; Hour is disabled when the range exceeds `API_MAX_TIMELINE_BUCKETS`; keyboard moves between buckets; Enter or Show this bucket applies a clamped custom range; refresh keeps the selected bucket, focus and scroll; DST days, partial edges and the 1,000-bucket maximum render correctly.

**Execution detail**
- One base read plus the active tab's read per cycle; without a fragment a failed execution opens Events/Errors when events and the errors kind are available, otherwise Executables; valid fragments win, invalid ones fall back without disabled requests.
- Tabs: one panel at a time, arrow/Home/End keys skip disabled tabs, fragment changes replace history. Count links select Events with their category, clear search and focus the tab.
- An ended execution: no automatic reads for at least 70 s, the status shows Ended and Pause is hidden, and manual Refresh and section actions still work. A real hide and return makes no automatic read, while a reload refetches once. A running-to-ended transition stops scheduling after that cycle, and a focused Pause hands focus to Refresh.
- Disclosures keep column widths and their open state, node and focus through refresh; long content scrolls inside `min(18rem, 50vh)`.
- Executables and Package calls: separate Started/Ended columns, exact IDs and paths, distinct result vocabulary, pairing shown as recorded/unconfirmed, unidentified coverage visible on every page.
- Events: category applies at once with the applied search; Enter/Search applies the literal search; full-source matches beyond the truncated prefix appear; Reset keeps sort and size. With events disabled, zero `/events` requests.
- Parameters: ordered by object type then parameter ID, with `scope` bound to its cursor; inline true-flag chips; sensitive, redacted, NULL, empty and truncated values distinct; a value that becomes redacted leaves no plaintext in the DOM. With values disabled, zero `/values` requests.
- Overrides: ordered by property ID; with `override_values` off, nonsensitive values are policy-redacted while metadata stays.
- History tab: requests every known status; current row marked; presets, Custom draft, direction, size and paging; estimates and actual timing kept apart; a global 404 leaves the base detail. The chart plots the loaded page in creation order, adds no requests and keeps a selected or focused point across refresh.
- With estimates on, a running execution's summary shows Typical run with mean, expected end and sample count, never a percentage.

**Standalone History**
- `/app/history` without scope makes no history request until Load history; one server-label read whose failure does not block or retry.
- Exact names and LIKE patterns (`%`, `_`, brackets, `*`); each mixed-package row shows its package and its own estimate. URLs hold only validated selections.
- Retry returns focus to the section toggle or table region.
- Legacy history bookmarks convert to LIKE history with explicit 2/7; separator names use the strict query aliases.

**Live updates**
- Each page's status label shows Live, Connecting, Reconnecting, Polling, Paused, Retrying, Stopped (and Ended or Failed on detail); several tabs share one stream; a change refreshes Overview and History within the budget; a stale detector turns pages to Polling and back to Live after the probe.

**Layout stability:** `.local/tools/layout-shift-probe.js` with a 400 ms delay on same-origin API fetches: refreshes move no anchor; section reloads keep their area; painted initial-load CLS stays near the recorded 0.0023.

### Computed-style comparison

For a `web/src/styles.css` change meant to look the same (the `/css-tidy` skill automates this):

1. Build the baseline and keep its stylesheet outside the build folder; build the candidate; copy the baseline sheet into the ignored `dashboard/static/app/` and reload.
2. On each page and state, fetch the baseline sheet first, then in one synchronous step record `getComputedStyle` for every element and its `::before`/`::after`, disable the page's stylesheet, adopt the baseline (`CSSStyleSheet.replaceSync`, `document.adoptedStyleSheets`), record again and restore.
3. Prove the method with a positive control rule appended to the baseline.
4. Cover Overview (timeline, disclosures, a picker open), every detail tab with disclosures open, and History (chart and suggestions open), at about 420, 700, 790, 1067 and 1400 px in both themes (`data-theme`).
5. Repeat Overview with `prefers-reduced-motion: reduce`, `forced-colors: active`, during a slowed refresh, and with a coarse pointer.
6. Expect zero differences or name each accepted one. Remove the baseline copy before measuring size, and rebuild before shipping.

### Page load baseline

Tools in the ignored `.local/tools/load-baseline/` drive headless Chrome or Edge against the packaged build at `/app/` with the local SSISDB: per page cold and warm, 5 runs each (median), locally and throttled (20/10 Mbit/s, 40 ms), with requests, bytes, DOMContentLoaded, load and first data; the Overview → execution → History → Back navigation; and executed-JS coverage. Re-run after any change to the build shape. On 1 December 2026 the per-page split (`42ace55`) cut packaged initial loads from 58,264 B to 37,220 / 40,988 / 33,081 B and cold asset bytes by 32–46 %. Evidence: `.local/reports/frontend/20261201-load-baseline/`.

### Evidence template

```text
Case ID / subcase:
Result: PASS | FAIL | NOT RUN
Date/time (UTC), tested revision and asset hashes:
OS, browser version/profile, application mount:
Data source: native | synthetic; approved visibility scope:
Setup and actions:
Actual visibility events / pageshow.persisted (when applicable):
Request sequence, timing, statuses and request IDs:
Observed selection/page/pause/focus/scroll before and after:
Evidence file paths:
Difference from expectation or missing environment/fixture:
Owned tabs/processes/ports and verified cleanup:
```

Close owned tabs and previews, verify process exit and port release, then remove the run's `.active` marker.

## API

### Operation matrix

Every row requires no-store JSON, a server-generated request ID and the documented schema. [Shared acceptance tests](../tests/test_api_acceptance.py) check this inventory against OpenAPI and exercise shared validation, methods, failure mapping and capability guards; resource tests own ordering, precision, cursors and redaction. All rows passed WSGI and native SQL checks locally.

| Operation | Accepted behaviour | Native check |
| --- | --- | --- |
| `GET /api/v1/meta` | Limits, vocabularies and effective capabilities; no connection or server identity | Flags and the twelve sorts; zero queries |
| `GET /api/v1/server` | Server label under the configured identity; no secrets; 5 s driver limits | Same label as legacy; isolated failure; one query |
| `GET /healthz` | Process health independent of SSISDB | Healthy during a database timeout; zero queries |
| `GET /readyz` | One zero-row catalog query with a 1–2 s cap; no diagnostic text | Ready, timeout, recovery |
| `GET /api/v1/folders` | Visible folders with visible projects, keyset pages | Full collection against the catalog |
| `GET /api/v1/projects` | Exact folder scope, literal wildcard characters | Hidden and absent names give equal empty collections |
| `GET /api/v1/packages` | Current-version packages of an exact visible project | All visible project chains matched for the administrator and both readers. For the restricted reader, per-row visibility in a 20,000-package project costs about 2 million reads per statement (fence 8.6 s, page 10.1 s), beyond the browser deadline; end-to-end timing NOT RUN |
| `GET /api/v1/executions` | Creation-time `[from,to)` cohort including unstarted rows; NULL timings; global orders before paging | Full ID traversal against independent SQL |
| `GET /api/v1/metrics/summary` | All statuses in the same cohort | Counts against the independent cohort |
| `GET /api/v1/metrics/timeline` | Zero-filled IANA calendar buckets over the creation cohort | Each bucket against grouped timestamps |
| `GET /api/v1/executions/{id}` | Lookup independent of the overview range; one conditional event-count aggregation | Five event categories against independent SQL |
| `GET /api/v1/executions/{id}/executables` | Statistics identity; nullable timings; separate result codes | Full traversal against the statistics view |
| `GET /api/v1/executions/{id}/children` | Exact invocation observations; ambiguous ends stay incomplete; unidentified starts are unknown coverage | Start IDs and coverage against raw start events |
| `GET /api/v1/executions/{id}/events` | Off by default; literal full-source search, categories, bounded text | Category traversals against raw events; hidden/absent give equal 404 |
| `GET /api/v1/executions/{id}/values` | Off by default; separate parameter and override pages; sensitive always NULL | ID inventories and markers without reading sensitive values |
| `GET /api/v1/history` | Exact or explicit LIKE scope, bounded ID pages, estimates from the five latest prior visible successes of each row's exact package | Exact and mixed-package traversal against an independent estimate oracle |

### Shared boundary checks

The [tracked tests](installation.md#test-and-diagnose) cover every GET's invalid, duplicate and empty inputs, body rejection, 405/Allow, no-store and request IDs, driver-error mapping and zero-SQL capability guards; contract tests validate OpenAPI and its examples. Every bind marker needs an explicit SQL type declaration before optimized NULL binding. Database-free tests do not prove SQL semantics, permissions or timeouts; reader `EXECUTE AS` checks prove SQL scope, not Windows sign-in or TCP HTTP.

Query budgets: metadata and liveness zero; readiness, summary and timeline one; detail two; navigation, execution and history first pages at most two; observation and value first pages at most three. With `API_ACTIVE_ESTIMATES_ENABLED`, detail and an execution page add one estimate read when they hold uncached active rows. Hidden or absent execution-scoped requests stop after one lookup.

### Workload protocol

Measure on the existing private validation configuration and public SSISDB views. Record interpreter, driver, server, source counts, SQL identity and visibility, capabilities, UTC window, revision and sample order in ignored evidence; publish sanitized counts and timings only. Change no SQL settings, data, permissions or shared caches.

- **Cases:** meta, live, ready; the execution page (`limit=50`) by ID, created time, duration and error count; folders; projects; summary; hourly timeline; detail; executables; children; events first and next page; parameters; overrides; history; an empty window. Pick the successful execution with the most child starts and reuse its creation day as the window. A missing source example is NOT RUN, never an empty pass.
- **Warm sampling:** one process, two untimed requests per case, then 100 serial round-robin rounds; report median, nearest-rank p95 and maximum per case.
- **Fresh client:** five new processes per operation; report each first request and client setup separately; no cold-cache claim.
- **Driver phases:** time acquisition, setup, execute, fetch and each close; the rest is a labeled residual.
- **Request boundary:** `test_client.get` through response completion excludes TCP, proxy, browser and host costs; the network target needs separate HTTP evidence.
- **Checks:** schema, no-store, request ID, row limit, query budget, response bytes and data fingerprints; changed source data is drift, not regression.

#### SQL diagnostics

Separate untimed calls with the same SQL and parameters capture actual plans, rows read, scans, logical and LOB reads, spills and `STATISTICS TIME`; the diagnostic copy changes only `NOCOUNT`. Record per-execution compile messages from repeated identical batches; an absent message is not zero, and a plan's `CompileTime` is not recurring cost. Do not add or remove `RECOMPILE` on one small-catalog timing. Configured-identity plans do not prove reader plans; missing reader SHOWPLAN stays NOT RUN.

Larger-scale fixtures (20,000–100,000 executions, child pairing, aggregates and history) used connection-local temporary sources and the harnesses under `.local/backend-validation/tools/`; the C8.2c resource and concurrency replay used fake-driver waves and native WSGI and loopback HTTP against the local SSISDB; their full protocols are at `718fb00:docs/API_ACCEPTANCE.md`.

### Stream latency run

`tools/stream_latency.py` measures ordinary API latency with and without open change streams (budget 18). Everything runs on the machine that serves the dashboard, because the stream admits only loopback peers:

```
python -B tools/stream_latency.py --config path/to/dashboard.cfg [--days N]
```

- It starts its own development server on a free loopback port (5580 by default) with `runserver.py`'s application, stream handler and detector, pinning 5 s polls, four streams, a 15 s heartbeat and a 3,600 s lifetime.
- Reads: the execution page (`limit=50`) and its summary over the last 30 days, or the configured maximum range if shorter (`--days N` sets N days up to `API_MAX_RANGE_HOURS`; a longer value stops the run as invalid), and History (`limit=50`) for the most frequent package with rows among the window's newest 200 executions.
- Design: 12 order-balanced quartets (none, four, four, none streams) of 50 serial rounds; a separate process holds the streams.
- Validity: every read answered by this server and paired with its `request_completed` record (1,200 per read and condition); streams open with `resync` and close only after the block's last read, judged by the server's log order; exactly none or four client connections before each block (Windows `netstat`); a 120 s watchdog per read. Ctrl+C stops at the next check and still writes both reports.
- Decision: met when each read's p95 with streams is at most 1.10 × without and the execution page's p95 stays under 1 s in both conditions on full 50-row pages; otherwise not met, page target not exercised, invalid, or not a decision run.
- Output: a new folder (default `.local/tmp/stream-latency-<UTC>/`) with `report.md`, `report.json`, `run.json` and `server.log`, naming no folder, project, package or configuration. It takes about 20–45 minutes and reads the catalog only.

## Recorded results

Each record keeps its date, candidate, key figures, limits and evidence path. Timings are local observations, not targets, unless a record says otherwise.

### Office browser run, 10 December 2026

The user opened the packaged Flask dashboard v0.6.8 at `/app/` over VDI loopback, with native office SSISDB. Windows 11 25H2 build `26200.9974`, managed Edge `158.0.4370.33` x64 and Chrome `158.0.8127.108` x64 (incognito). Edge reported that the organisation manages it. The VDI workspace's `dev-next` HEAD was `53280de`. The served `overview-DxtS20dj.js`, `history-gWG0Qlx1.js` and `styles-DiOldOiO.css` asset names match the local packaged build. The server header reported Werkzeug 3.1.9 and Python 3.14.10. The exact running backend revision remains unverified. Both the dashboard and the legacy link loaded. Metadata reported `events`, `values`, `override_values`, `active_estimates` and `change_stream` enabled. The Jan–Dec explicit range held 136 executions, with none running in the observed summary. Network observations come from real browser visibility events, Resource Timing and DevTools, with Disable cache unchecked for the Back check.

| Case | Office result |
| --- | --- |
| VIS-01, Chrome, Live, Overview page two | The early return after 7.852 s hidden reconnected without another list or summary request. The overdue return after 54.518 s hidden started one list request 3 ms after becoming visible, then one summary request. Both were HTTP 200 and page two stayed selected. No list or summary request started while hidden in either trial. The overdue list took 119 ms and transferred 26,788 B, and the summary took 20 ms and transferred 884 B as reported by Resource Timing. These durations include the browser/loopback path. |
| VIS-01, second visible Chrome window | Both windows showed Live. The second was in the same incognito session and made one list and one summary request (177 and 16 ms in DevTools) with zero `changes` requests. The first window's HTTP 200 EventSource remained open and had an opening `resync` frame. |
| VIS-02, managed Edge, delayed list and summary | DevTools applied the 3G profile to one endpoint at a time. Page two remained in Live with the same selection and one successful list/summary cycle in each of four trials. The delayed list took 2,548 and 2,532 ms for a return before completion (325 ms hidden) and after completion (10.044 s hidden), respectively. The corresponding delayed summaries took 2,023 and 2,034 ms (315 ms and 7.511 s hidden). Two rapid Refresh actions during the first trial did not add a cycle. |
| VIS-02, managed Edge, delayed summary retry | Blocking only summary left page two and its previous counts visible with Retrying and “Summary unavailable. Previous counts shown.” The manual retry started with only summary (HTTP 200, 2,022 ms). After a 315 ms tab switch during the retry, the reopened stream brought one subsequent full list/summary cycle (116 and 2,047 ms, both HTTP 200). The earlier failed full read left no comparable position, so the stream's opening resync caused the follow-up. Page two and its counts recovered. |
| VIS-03, Chrome, Overview pause | After 194.648 s hidden there was no automatic list or summary request. Manual Refresh made one HTTP 200 list and one HTTP 200 summary request (119 and 14 ms) and kept Paused and page two. The explicit Resume control returned the page to Live. |
| CACHE-01, Chrome | Ordinary Back from a detail tab made one new Overview document request (HTTP 200) and restored the selection at page one with Paused. Navigation Timing reported `back_forward`, with `response-cache-control-no-store` and `response-cache-control-no-store-with-js-network-request` among the reasons. The retained-document branch remains NOT RUN. |
| Managed Edge, Overview and layout | The icon, title and version fit the header at normal and narrow widths. Live was green beside Refresh and Pause. Wide cards occupied one row and narrow cards used two columns. At normal zoom, 125% and the narrow layout reached with page zoom, controls remained reachable. In dark and light, the dropdown overlaid content and aligned with the Menu button's right edge. Escape closed it and restored focus to Menu, an outside click dismissed it, and Tab from the theme select closed it and focused the first scope control. |
| Managed Edge, selection and detail | The native calendar applied a date-only range including both dates. Folder and project links, exact Package via Enter, Failed, and Rows 25 combined with the selected error sort. The list showed 8 filtered rows while the cards still counted all 10. The managed browser loaded all six detail tabs, with arrow-key focus across the tab strip. A failed execution opened Events/Errors (8 rows, 2 after a literal search), Executables showed 50 rows, Package calls 27, Parameters 50 and Overrides an empty state. History showed the current row and a 10-run chart. Back restored the applied Overview filters and Live. Forward and a direct execution URL with `#history` opened the History tab. |
| Managed Edge, ended details | The direct History fragment loaded the base and active section once. At 142 s there were no more API reads after startup. The page showed Ended with only manual Refresh available. Manual Refresh added one base read and one History read. |
| Managed Edge, standalone History | Exact names returned 10 runs. LIKE returned 50 on page one and 16 on page two, with six packages on each page and row-level package and estimate text. The chart followed the page. Resource Timing reported HTTP 200 on all three History reads, at 111, 379 and 78 ms with 6,831, 33,140 and 10,119 B transferred, respectively. These are individual browser/loopback samples. |
| Managed Edge, controlled transient failure and fallback | DevTools Offline on the History tab made a manual refresh fail. The existing 16-row LIKE page two and chart stayed visible with a Retrying label and error notice. Restoring No throttling and using Retry recovered the same scope and page in Live. Separately, blocking only `/api/v1/changes` and actually switching tabs closed and failed the stream on return. History kept its rows and displayed amber Polling with Refresh and Pause available. Scheduled History requests returned 200, and Chart kept keyboard focus across a poll. A later automatic probe returned to green Live after the block was removed. The live status had `role="status"`. |
| Office sort screens | Default ID and descending Duration, Warnings and Errors loaded first and continuation pages at 50 rows over the 136-execution range. Both count sorts loaded for the 10-execution historical window, where there was no continuation. The [connection check](#office-follow-up-11-december-2026) classified this scope as administrator. |

The managed Edge delay trials used the packaged office app with real catalog reads. The endpoint-specific rules were cleared and global throttling was returned to No throttling. The [follow-up](#office-follow-up-11-december-2026) exercised a selection change during a delayed read. Newer natural `resync` positions, a frame before an overdue cycle and switching during initial startup remain open. No running execution was visible.

### Office follow-up, 11 December 2026

- **Serving runtime.** Process Explorer identified the Python process that listens on VDI loopback and connects to SQL Server. It runs the VDI's own Python 3.14 x64 installation with `runserver.py` and loads the native `pyodbc` extension from that installation. The user's read-only check with the same interpreter and dashboard connection reported CPython 3.14.10, pip 26.3, pyodbc 5.5.0 and `msodbcsql17.dll` (`SQL_DRIVER_VER` `17.10.0006`). The installed DLL's product version was `17.10.6.1`.
- **SQL visibility and statistics.** The configured connection reported SQL Server `13.0.6500.1`, SSISDB compatibility level 130, effective `sysadmin` and `db_owner` membership and SHOWPLAN. It reported neither `ssis_admin` nor `ssis_logreader` membership. Automatic statistics updates were on and asynchronous updates were off. Each of `internal.event_messages` and `internal.operation_messages` had seven visible statistics, all with `no_recompute = 0`. The [administrator SQL sample](#office-administrator-sql-sample-11-december-2026) used this connection.
- **Ended detail.** On returning to the managed Edge tab at 652 s document age, Resource Timing still showed only startup's four HTTP 200 reads (metadata, server, base execution and History). Edge's standard reload kept the `#history` fragment, selected History and showed Ended. Navigation Timing reported `reload`, and there were exactly the same four successful startup reads.
- **Native cursor expiry.** The real service issued a fresh Overview cursor at 17:04 UTC. Page two held the cursor in Paused until after the reported 1,800 s lifetime. One manual Refresh received HTTP 400 with `cursor_expired`, then made one successful first-page list request (154 ms) and one summary request (15 ms). Edge showed the expiry notice and page one with the same range, status, order, page size and Paused state. There were no additional application reads in the capture.
- **VIS-02 selection change.** With the managed Edge test tab on 3G, keyboard selection changed Duration descending to ID descending and then ID ascending while the descending read was in flight. After a real tab switch and return, the final page was ID ascending, with 50 rows and Live. The obsolete descending request ended after 1.35 s without a completed response. Ascending took 2.55 s and its summary took 2.02 s, both HTTP 200. The new selection stayed visible and No throttling was restored.

The user started a separate loopback preview from checkout `53280de507af` with `LIVE_UPDATES_ENABLED=False`, using the same configured catalog and a temporary WSGI mount. In the managed Edge profile:

| Case | Office preview result |
| --- | --- |
| Prefix startup and links | Under `/office-check`, the packaged Overview loaded 136 total executions and page two loaded 50 rows. A generated execution link stayed under the prefix, and the selected History fragment survived a browser reload with 11 runs. The Legacy detail link opened the same execution under the prefix. Standalone exact History showed 11 rows and its chart. The selected scope remained in the URL and on reload. |
| VIS-01 with live updates disabled | Overview showed green Polling and made zero stream requests. After a 5.214 s hidden interval, the in-flight manual cycle had completed and returning started no cycle. After a 76.090 s hidden interval, returning started exactly one list request 2 ms after becoming visible, then one summary. Both returned HTTP 200 and page two remained selected. The next scheduled cycle started 30.020 s after the summary finished. |
| VIS-03 with a controlled denial | A second mount returned HTTP 403 only for Overview continuation requests. After Next page, the visible rows and summary counts cleared and the page showed “Access is denied” and Retry. A real switch away and back produced no new API read. At 149 s after the 403, it was still the last API response. Explicit Retry restored the original range, page one, all four totals and green Polling. The mock was confined to the isolated preview. |

The confirmation message in PowerShell and a loopback connection refusal verified the preview's automatic shutdown. The original office service continued answering.

### Office administrator SQL sample, 11 December 2026

The user ran a read-only probe in a fresh Python process on the VDI with the configured administrator connection. Overview used the same explicit 1 January to 11 December UTC range and a page size of 50. The probe took a normal cursor from the first response. Exact History used the first Overview row's package, and pattern History used a wildcard package within the same folder and project. All four requests returned HTTP 200. Each request has one Flask test-client sample through response completion. The timings exclude browser and HTTP transport.

Durations are in ms. Setup sums the measured converter registration and cursor creation calls. The residual is the WSGI time left after the measured ODBC phases, including other driver setup, application work and instrumentation. The first fence spent 118.026 ms acquiring the first connection in the probe process.

| Request | Rows | Body bytes | WSGI | Connect | Setup | Execute | Fetch | Cursor close | Connection close | Residual |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Overview first page | 50 | 26,681 | 279.119 | 118.989 | 0.051 | 132.457 | 2.458 | 2.472 | 4.740 | 17.952 |
| Overview continuation | 50 | 26,488 | 100.331 | 1.083 | 0.021 | 86.398 | 3.121 | 1.062 | 2.863 | 5.783 |
| Exact History | 10 | 6,531 | 104.811 | 2.393 | 0.054 | 61.347 | 0.614 | 1.698 | 5.260 | 33.445 |
| Pattern History | 50 | 32,688 | 401.234 | 2.468 | 0.048 | 343.868 | 2.895 | 1.899 | 7.277 | 42.779 |

The two SQL diagnostic replays used the same bound parameters, `NOCOUNT OFF` to retain statement messages, and session-level `STATISTICS IO`, `TIME` and `XML`. Both ran against the existing shared SQL cache. Rows read and logical reads were identical across the two replays of each statement. Each recorded `event_messages` access was a clustered index seek. The time columns sum the emitted SQL Server elapsed messages in the first and second replays, in ms. A dash marks an unreported entry.

| Statement | Event rows read | Event logical reads | Operation-message logical reads | Other logical reads | Compile elapsed | Execution elapsed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Overview continuation page | 16,788 | 51,422 | 249 | 32,019 | 97 / 0 | 113 / 99 |
| Exact History fence | — | — | — | 34 | 30 / 0 | 4 / 3 |
| Exact History page | 11,730 | 35,932 | 72 | 5,168 | 209 / 0 | 89 / 75 |
| Pattern History fence | — | — | — | 723 | 31 / 0 | 3 / 3 |
| Pattern History page | 20,867 | 63,914 | 260 | 20,865 | 170 / 0 | 162 / 166 |

The pattern page statement accounted for 310.338 ms of the 343.868 ms spent in ODBC execution for that request. The replays executed it in 162 and 166 ms, and the first replay also compiled it for 170 ms. The request's 310 ms is close to compile plus execution, so it probably included a compile that a warm request would skip. The probe did not record compilation for the request itself, so take one more warm sample before tuning. It returned 50 rows in the wildcard scope, while the exact case returned 10 rows for one package. These observations cover the configured administrator and one catalog sample. Real Windows readers, a History continuation with SQL diagnostics and representative sampling remain open. The sanitized receipt is in `.local/reports/backend/20261211-office-admin/probe.json`.

### Live updates across real tabs: 10 December 2026

Headless Chrome 158 against the local SSISDB at `49959c5`, with live updates on. The server was the packaged Flask app serving the stream, its request handler and the detector as `runserver.py` does. Overview covered 1 November to 11 December 2026: 15 rows, and the explicit end keeps the first page positioned. The catalog did not change during the run. Each hidden period was a real tab switch, recorded as a pair of trusted `visibilitychange` events, and was sampled every 250 ms. Times are measured from those events. The deadline is the last read's completion plus the 30 s interval. Every list and summary request was counted, and each `resync` was matched to its own stream request.

| Case | Result |
| --- | --- |
| First load | One list and one summary read, both at position `:1`. One stream, whose opening `resync` at `:1` made no read. Live. |
| Early return (VIS-01), hidden 12.0 s, 14.9 s before the deadline | No read and no open stream while hidden. On return a new stream's `resync` (`:1`) arrived 17 ms after the visible event. No read followed, through 5.0 s past the deadline. Live. |
| Overdue return (VIS-01), hidden 45.0 s, 50.1 s after the deadline | No read and no open stream while hidden. One list/summary cycle started 8 ms after the visible event. The new stream's `resync` (`:1`) arrived 8 ms into the cycle, 61 ms before it finished. The cycle reflected it, so there was no further read. Live. |
| Join: a second window, both visible | The new window opened no stream. It heard the group's live state at `:1` 3 ms after its list read began. It made one list and one summary read, both at `:1`. It showed Live. The first window made no read, opened no new stream, and its stream stayed open. |

Under reduced motion, a changed row has a steady soft background instead of the 2 s highlight. Chrome on this machine reports reduced motion, which is why the native O10 check failed on 6 December. The check now accepts either cue, provided the soft colour is opaque and the row's cells paint over neither. Normal motion needs a running 2 s `sd-row-change` animation; reduced motion needs no animation and the soft background. It records paging and read counts before it asserts. The native O10 rerun passed in headless Chrome with one user-approved local `Probe.dtsx` run (execution 65410, 60 s, Succeeded, live updates off). The row already on page two went from Running to Succeeded with the steady highlight after one list read, and Previous stayed enabled. The same run passed R-01, the running detail with VIS-03 and the focus handover (`chrome-active-final.json`). The live-updates run checked the assertion with emulated `reduce` and `no-preference`:
- a marked row passed in both;
- an unmarked row failed in both;
- 2.3 s later, only the reduced-motion cue remained.

NOT RUN:
- a `resync` after the read's position or not comparable with it (a catalog change while hidden; [8 December](#resync-reads-89-december-2026) covered one with a dispatched return);
- a `resync` before an overdue cycle;
- a join heard before the joining window's read began, or after it completed;
- the calibration deadline after an early return, returns after a slow read, and manual Refresh and backoff with live updates on;
- the office return checks.

VIS-01 with live updates off is the 6 December run. Evidence: `.local/reports/frontend/20261210-live-tabs/`. Codex accepted with changes in two rounds, applied.

### Cohort-wide warning/error sorts: 10 December 2026

At `af42a98`, with the rolled-back synthetic method of the [event-count study](#event-count-sql-study-4-december-2026). Each fixture is a cohort of window executions plus older executions outside the window, all granted to the per-grant reader. The first page of `sort=warning_count` (and `error_count` ascending) was compared across HEAD and candidates, under both identities, with rows required equal.

- **Cost followed the catalog:** with the cohort fixed at 150 executions × 200 messages, adding 300,000 older messages raised the single scan's `event_messages` reads from 1,823 to 18,538. The administrator went from 401 to 1,344 ms and the reader from 718 to 2,157 ms.
- **The optimizer's choice was unstable on small cohorts:** it sometimes scanned the messages once per cohort row. That took 4.4–6.4 s (administrator) for 15 executions in a 300,000-message catalog, and 21–31 s (reader) for 60. A 10% window took the reader 38–55 s in three runs and 2.9 s in a fourth; in the final A/B HEAD read the same 94,003 message pages there as the lookups, with no scans, and the time went to the reader's permission check (105,104 `sysowners` reads against 14,879 with the change). The 2.9 s run used one scan.
- **Key lookups** (`FORCE ORDER, LOOP JOIN`) cost about three reads per cohort message. With uniform message density they beat the scan up to a 25% cohort share and lost from 50%: 5.5 s against 2.1 s (administrator) and 13.1 s against 2.6 s (reader) when the cohort was the whole catalog. `HASH JOIN` alone has no plan; `HASH JOIN, LOOP JOIN` still scanned per row.
- **Change:** lookups run while the cohort holds at most a third of the visible executions, counted up to three cohorts' worth. The count ignores the window and the fence (the cohort's own highest ID), as the scan does, so a historical or filtered cohort is measured against newer executions too. Larger cohorts keep the shipped `SELECT INTO … OPTION (RECOMPILE, FORCE ORDER)`, which chose a single scan in these runs; its hints guarantee neither. The one-third threshold is provisional, between the measured 25% and 50% points. Inserting into a pre-created table there moved the reader's permission check onto every message row: 372 s at 50%.

  | Fixture | Administrator: HEAD / new | Reader: HEAD / new |
  | --- | --- | --- |
  | 15 executions + 300,000 older messages | 4,780 / 318 ms | 6,167 / 1,147 ms |
  | 60 executions + 300,000 older messages | 1,143 / 157 ms | 28,240 / 805 ms |
  | 10% of a uniform 300,000-message catalog | 1,169 / 350 ms | 38,098 / 1,612 ms |
  | 50% of the same catalog | 1,211 / 1,291 ms | 2,943 / 3,469 ms |
  | The whole catalog (150 × 2,000) | 1,158 / 1,157 ms | 1,259 / 1,291 ms |

  These runs had the fence in the count. Rerunning without it, three fixtures gave equal rows and the same branches. The reader's 60-execution and 10% cases took 0.65 and 1.6 s, and the 50% penalty was 308 ms. The final A/B used `warning_count` descending; `error_count` ascending was compared once per fixture against an earlier form of the change, with equal rows.

- **Cost of the rule:** the reader pays the view's permission check for each counted execution, about 0.3 ms each (451 ms for 1,537). That is the +0.5 s (+18%) at 50% (+0.3 s in the rerun), with identical message reads. Execution share stands in for message share, so uneven density can choose the slower of the two plans. For example, 38% of executions holding 9% of the messages took the fallback (about 1.2 s, against 0.37 s with lookups); sparse grants can do the same for a small cohort. If the wide-range cost shows in the office, benchmark skipping the count above a measured cohort size.

Native execution-query tests cover both branches against an independent control, including a one-third boundary case over two pages in both directions that asserts which branch ran. NOT RUN: the office catalog (first and continuation pages under per-grant and role-based readers, cold and warm, with reads and compilation, and a historical window with many newer executions), reader operator plans and rows read, sparse grants, SQL Server 2016–2019, many principals, other densities between 25% and 50%, catalogs with very many lightly logged executions, and concurrent writes. Codex accepted with changes, applied. Evidence: `.local/reports/backend/20261210-cohort-sorts/`.

### Plan reuse as messages grow: 10 December 2026

At `1f6932b`, with the rolled-back synthetic method of the [event-count study](#event-count-sql-study-4-december-2026) on the local SQL Server 2022 (compatibility level 160; automatic statistics update on and synchronous). Seven cases were each compiled on a small catalog (2,315 messages and 150 added executions), once by the administrator and once by the per-grant reader: the ID page, the ordered page by `created_at`, and the `duration_seconds` and `logging_level` page counts (51 rows each); exact History (13 rows) and three-package pattern History (37 rows); and detail counts. Messages were then added in steps to 0.5, 0.95 and 1.05 of the automatic statistics threshold of `operation_messages`, then 0.95 of the next one, then 20,000 and 100,000 more. At each step the cached entries ran beside fresh entries compiled by each identity. Messages went either to every added execution or only to executions outside the measured page. The reader sees only granted executions, so its ordered and `logging_level` pages differed from the administrator's; both pages were kept free of added messages.

- **Below a threshold** cached and fresh page and History entries used the same access methods on the message tables and returned the same rows within each identity, with small differences in reads (at most 96 `event_messages` pages) and spools. Detail counts kept their cached seeks (3 reads for an execution without messages), while fresh entries scanned `operation_messages` (96–116 reads, warm medians up to 6 ms) until the statistics update.
- **Past each threshold** each cached entry was observed to recompile its count statement once, on its next run, then took the fresh access methods and was reused. That run reported 156–806 ms (administrator) or 97–322 ms (reader) of parse-and-compile time. The recompile cause was not captured. No cached entry was evicted during the runs.
- **The small-catalog page plans read every message:** the list cases tested and pattern History, but not exact History. For the ID page: up to 3,229 messages it scanned the operation-message index once and sought `event_messages` per message. Cached administrator reads went from 7,098 to 9,888 with no messages on the page (medians 21–54 ms administrator, 156–359 ms reader). Between 3,229 and 3,327 messages, at the first recompile, it switched to seeking per page row. With messages only outside the page it then read no `event_messages` pages up to 124,434 messages (administrator 7–28 ms, reader 115–277 ms). The other cases' off-page `event_messages` reads also stayed flat from their switch; the ordered and `logging_level` pages kept constant reads for their real executions' messages.
- **Shared across identities:** an entry compiled by one identity ran for the other without compiling. For each running identity, reads did not depend on the compiling identity. The administrator ran first at each step, so a statistics update triggered by the reader is untested.

No SQL change for these seven cases. Synchronous automatic statistics update bound reuse to one threshold of growth, so the [next office run](#next-office-run) records those settings. A new or purged catalog can start from other statistics. The rolled-back rows remain in the local message-table statistics until a compile that uses them updates them. NOT RUN: the office catalog, SQL Server 2016–2019, asynchronous or disabled automatic statistics update, recompile causes, and writes during a recompile. Also not run: other ordinary sorts, ascending orders and continuation pages. Evidence: `.local/reports/backend/20261210-plan-reuse/`.

### Resync reads: 8–9 December 2026

Frames are served by the page's read position ([client](ARCHITECTURE.md#client); `a64b694`). A build of the working tree in Chrome against the local SSISDB with live updates on: the stream opened inside the first list read, and the page made one list and one summary read and showed Live. Before the change, the same ordering made two of each in a controlled HTTP/SSE run (6 December). The avoided cycle is estimated at one list and one summary read, 0.6–0.7 s on the local catalog. The response header adds one in-process lock per request and no SQL. A visibility flip reopened the stream with `resync` and made no read. Authored +5,441 B.

On 8 December, at `a64b694`, a user-approved local `Probe.dtsx` run (execution 21175) raced the stream. The default Overview read at position 1 while hidden, and the run's creation reached position 3. On a dispatched return, the `resync` at 3 brought one read that showed the run. The regular 30 s read followed while the row was active; the run's end brought one more read and Succeeded, then the calibration held further reads. In the office on 9 December, the first Overview load read the list and the summary once each (the user's check). Receipt: `.local/tmp/resync-20261208-01/browser-receipt.md`; reviews: `.local/reports/reviews/20261208-resync-sol/`.

### Local browser follow-ups, 6 December 2026

Packaged build of `58ffb60`, Windows 11 22H2 (22621.3593), Chrome 158.0.8127.108, Python 3.14.10, SQL Server 2022 and ODBC Driver 17. The loopback Flask preview served root and `/dashboard`. Native checks used the local administrator with events, values, override values and active estimates enabled. Live updates were off for the native checks. Controlled HTTP and SSE responses exercised timing and error cases in the same packaged frontend. The run covered headed Chrome navigation and headless browser automation. Tab switches used the browser's tab activation with trusted `visibilitychange` events.

| Check | Result |
| --- | --- |
| Overview and SQL-pass screens | Last 180 days returned 25 rows then 2 in default ID order. Next sent the returned cursor and reused the page bounds. Previous restored the first page. Creation time, package, warning count and error count rendered in the server's returned order in both directions under `/dashboard`. Exact Package applied with Enter. |
| Detail and History | All six permitted sections loaded under the prefix. Home selected Events from History. The History chart added zero requests. Light and Dark applied, and the prefix-aware Legacy detail link returned 200. Standalone History made zero reads before scope submission. Exact History returned 11 rows. LIKE returned 27 rows across three packages. |
| Desktop browsers and width | Chrome 158 and Edge 152.0.4191.66 kept horizontal overflow inside focusable table regions on all three screens at 1280, 768 and 360 px. The Created popover fit at 360 px. Firefox 153.8.0 loaded the prefixed Overview, advanced to five rows on page two, opened detail, and loaded History. This was after the fixture runs added three records. |
| VIS-01, native Overview | Three early round trips made zero extra reads. The original timer fired after 30,003 ms. With the tab hidden for 31.5 s, zero reads started. It requested the same cursor 12 ms after return and ran one list/summary cycle. Manual Refresh after an early return started its read in 7 ms. |
| VIS-02, controlled delay | A held list completed after return, a held summary completed while hidden, and each case had one serial list/summary cycle. With rapid real switches, the summary-only retry made one request. A late initial read did not replace the new sort selection. |
| VIS-03 and Browser-01 failures | Running native detail preserved pause through a tab switch and a separate 31 s visible wait with zero automatic detail reads. Manual refresh preserved pause and resume made one base read. With controlled responses, a 503 kept the prior page and retried the cursor. A 403 cleared rows and made zero requests on return after 31.5 s hidden. Retry kept the selection and opened page one. An expired cursor made one 400 response and one successful first-page read. |
| CACHE-01 | Three fresh documents on Back. Paused and unpaused Overview returned to page one with the saved setting, and detail reopened its Parameters fragment. Each return fetched one document. Chromium reported `no-store` on the shell and API requests and `BrowsingInstanceNotSwapped`. The retained-document path stays NOT RUN. |
| R-01, estimate and completion | Three bounded runs of the existing local `Probe.dtsx` all succeeded. The first browser pass reached the run while pending and the second had desktop visibility interference. The last pass observed 3.18 → 5.96 s of elapsed time on page two with the same cursor and `as_of`. Overview and detail displayed the estimate from five successful runs. When detail reached Succeeded, it showed Ended and moved focus from Pause to Refresh. On Overview page two the same row went from Running to Succeeded and received `data-changed`. The O10 check still failed: the local Chrome requested reduced motion, so the row had no highlight animation, and the check stopped before confirming that Previous stayed enabled and that only one read was made. The native O10 highlight stays open. |
| N-01 and reversed timing, controlled rows | A warning-count page requested Running and rendered a Succeeded row, with polling still on. The reversed row stayed in Overview and detail. Detail showed both timestamps and an unknown duration. A native status transition within one read and a native reversed row stay NOT RUN. |
| Reduced motion and forced colors, emulated | Reduced motion removed the refresh spinner animation and the changed-row animation while leaving a background highlight. Forced colors displayed the failed row's 3 px solid edge marker. Screen-reader announcements stay open. |
| F003 and Tokyo boundary | After one click on a Timeline point, Status stayed open and Done left focus on the Timeline SVG group. In `Asia/Tokyo`, the list rejected a 200 response whose start timestamp was valid on the wire but projected to local year 10000. A date-only end of 31 December 9999 made zero requests and prompted for an earlier date even though the exclusive UTC bound `9999-12-31T15:00:00Z` fits. |
| Extra live-update reads, controlled SSE | A `resync` arriving during the initial list produced two lists and two summaries. A `resync` arriving just after an overdue return read started produced the same counts. Each added one full cycle. The extra cycle took 3–4 ms on the controlled loopback server. The joined-tab variant and the database cost of the extra cycle remain unmeasured. |

The production build and all 802 Node tests passed. Python discovered 623 tests with 32 opt-in native skips. A focused SQL Server run of `tests.native.test_execution_queries` and `tests.native.test_history_queries` passed all 10 tests using connection-local fixtures. Private receipts are under `.local/reports/frontend/20261206-browser-acceptance/`. The managed office profile, representative reader and production workload, mobile Safari and Chrome with the address bar shown and hidden, and screen-reader checks remain open.

### Event-count SQL study: 4 December 2026

At `dfc8fec`, with synthetic executions, messages and per-operation grants inserted into the local SSISDB inside an always-rolled-back transaction; shipped SQL run as the administrator (actual plans) and as `dashboard_limited` (IO/TIME).

- **Cause:** the page's warning/error count merge-joined each page row's messages with an unseeked clustered scan of `internal.event_messages` from its first row (150 executions × 200 messages: 51 scans, 1,644,291 rows, 1,367 ms). No index covers `event_name` or `message_type` by operation.
- **Cost follows the whole table:** with the same 51-row page and older messages growing from 32,241 to 332,241, the page went from 1,236 to 13,679 ms (administrator) and 8,455 to 16,940 ms (per-grant reader). Each request also compiled 160–330 ms.
- **Change:** a pre-created `#page_counts` and `OPTION (FORCE ORDER, LOOP JOIN)` without `RECOMPILE`: 54–105 ms and 296–442 ms, a constant 31,238 event reads, no recompilation, equal results. History's count went from 1,707 to 142 ms.
- **Rejected:** hash or merge-free hints, `FORCESEEK` on the view, a per-execution message-ID range and `NO_PERFORMANCE_SPOOL`.
- **Office run of the change (`6488aa5`, `--days 360`, 136 executions, 50-row pages):**

  | Read | p95 0 / 4 streams, before | p95 0 / 4 streams, after | Database-call p95 after, 0 streams |
  | --- | --- | --- | --- |
  | Execution page | 1,363.9 / 1,354.0 ms | 165.8 / 167.0 ms | 137.0 ms |
  | History, exact package (13 rows) | 113.4 / 114.0 ms | 84.3 / 84.3 ms | 60.3 ms |
  | Summary | 36.3 / 36.1 ms | 37.0 / 36.8 ms | 9.5 ms |

NOT RUN: office attribution by statement, reader plans, SQL Server 2016, concurrent, interleaved and Scale Out logging, pattern History in the office, and the screens. The cohort-wide warning/error sorts: [later record](#cohort-wide-warningerror-sorts-10-december-2026). Detail counts: [next record](#detail-event-counts-5-december-2026). Evidence: `.local/reports/backend/20261204-sql-perf/`; reviews `.local/reports/reviews/20261204-sql-perf-sol/` and `20261204-sql-perf-branch-sol/`.

### Detail event counts: 5 December 2026

At `0c14d5c`, the detail page's five counts (`api-execution-event-counts.sql`) were measured with the same rolled-back synthetic method as the [event-count study](#event-count-sql-study-4-december-2026).

- **Catalog size does not matter:** a 200-message execution read 612 `event_messages` pages at 32,241, 92,241 and 332,241 total messages (seek by operation, then per-key seeks).
- **The per-grant reader paid once per message:** for `dashboard_limited` (operation grants, no `ssis_logreader`) the view's permission branch ran for every message row (`sysowners` 4 reads per row): 5.9 s for 20,000 messages and 28.5 s for 100,000, against the default 30 s query timeout. The administrator and `ssis_logreader` took 0.4–0.6 s and 2.3–2.5 s.
- **Change:** `OPTION (FORCE ORDER, LOOP JOIN)`. In the SQL Server 2022 plan the permission check still runs per message, but reuses the reader's principal rows from a lazy spool: `sysowners` reads were 7 for every non-empty target (4 without messages), also when the reader compiled the plan first.

  | Identity | 200 / 20,000 / 100,000 messages, before | after |
  | --- | --- | --- |
  | Administrator | 37 / 436 / 2,526 ms | 35 / 542 / 2,462 ms |
  | `ssis_logreader` | 48 / 552 / 2,325 ms | 39 / 529 / 2,274 ms |
  | Per-grant reader | 56 / 5,885 / 28,520 ms | 28 / 613 / 3,562 ms |

  Counts were equal for every identity and target, including an execution without messages and matching duplicate and memory heuristics. From 32,241 to 332,241 total messages the 200-message target kept the same plan shape and 612 `event_messages` reads; plan reuse across statistics changes was not established.
- **Rejected:** `RECOMPILE` (still per-row lookups, and full scans of both message tables for the large execution), grouping by operation, `LOOP JOIN` alone, `HASH JOIN` (no plan), the legacy cardinality estimator and a warning/error-only filter (all still looked up principals for every row).

NOT RUN: the office, SQL Server 2016–2019, many principals or permission rows and Scale Out messages. The legacy KPI query (`package-kpi.sql`) is out of scope: no legacy updates are planned. Evidence: `.local/reports/backend/20261205-detail-counts/`; review `.local/reports/reviews/20261205-detail-counts-sol/`.

### Stream latency runs in the office: 4 December 2026

Two valid decision runs at `b75f4fc` on the office PC (SQL Server on another machine), 7,200 reads each, all paired.

| Run | Execution page p95, 0 / 4 streams | p95 ratios (page, summary, History) |
| --- | --- | --- |
| Python 3.11.2, `--days 180`, 38-row pages | 1,121.0 / 1,088.7 ms | 0.971, 1.005, 0.971 |
| Python 3.14.10, `--days 360`, 50-row pages | 1,363.9 / 1,354.0 ms | 0.993, 0.994, 1.005 |

Almost all of the page's time was in its two database calls (median 1,298.5 ms in the second run). The first run had seven slow reads in one 4-stream block; the second had no such cluster, but one isolated 350.7 ms History read with streams. **The user counted budget 18 as met** after the first run and moved the 1 s page target to the SQL performance pass. NOT RUN: browsers, concurrent clients, frames during timed reads, production servers. Evidence: `.local/reports/frontend/20261203-p53f2-capacity/budget18-office-20261204/` and `-run2/`.

### P5.3f budgets 1–2 on the native pages: 4 December 2026

At `5f1fbd0`, Probe.dtsx ran 8 times in the local catalog while Overview, History and a detail page ran on `page_probe.py` with the real detector polling every 5 s.

- Budget 1: 53 polls 5.004–5.420 s apart, none failed; database call median 8.3 ms, maximum 420 ms.
- Budget 2: 24 changes gave 17 frames. Change to frame p95 5.18 s (max 5.43 s), timed from the later of the catalog stamp and the start of the last poll that had not seen the change; from catalog stamps alone 6.83 s, all of the excess in running changes timed from `start_time`, which is stamped while still queued.
- Frames reached all three pages within 18 ms; change to completed refresh p95 5.67 s (Overview) and 5.66 s (History), one read per frame; detail pages showed Ended within 32 ms of the ended frame.

NOT RUN: long-running, failed or cancelled executions, other packages, reader identities, a busy catalog, production. Evidence: `.local/reports/frontend/20261204-p53f3-native/`.

### P5.3f capacity and API latency: 3 December 2026

**Budget 17**, Overview tabs in one group (Chromium, HTTP/1.1, six connections per host):

| Tabs | Longest wait with the stream: refreshes / loads | Reads waiting > 50 ms | Stream opening after the reads | Longest wait, no stream |
| --- | --- | --- | --- | --- |
| 1 | 4.1 / 4.4 ms | 0 of 28 | 1.6 ms | 2.2 ms |
| 6 | 533 / 933 ms | 19 of 168 | 284 ms | 49.5 ms |
| 7 | 457 / 1,222 ms | 43 of 196 | 303 ms | 317 ms |

Phases: changes refreshing every tab with the stream open; reloads of every tab, so the stream opened beside the snapshot reads; the same reloads with the stream refused (503) as a control; then the stream opening after the snapshot reads, when the probe reopened it 32.1–32.7 s after the last no-stream load. One stream served every count and the only 503s were the nine intended in the control; threads peaked at 15, and the detector's polls (131 in 11 minutes) were counted apart from the 680 page reads. Each long wait was consistent with waiting for a connection another read released (not proven); the longest read took 2.47 s, inside the 30 s deadline. With live updates a load reads the list and summary twice, because the opening `resync` arrives during the first read.

**Budget 18** on the development server with 3-row pages: the decision run (12 quartets) gave p95 ratios of 1.06, 1.29 and 1.34 (execution page, summary, History), unstable between halves. Follow-up checks on a server with the product's 1 s reader check and the streams in a separate process gave 0.94–1.02 (History now returned 11 rows instead of 3); a 15 s reader-check server gave 0.65–1.01; only in-process reader threads reproduced History's excess (1.31). The cause is undetermined. The user counted the budget as met after the first [office run](#stream-latency-runs-in-the-office-4-december-2026); the second, on full 50-row pages, added evidence. NOT RUN: visible-window background tabs, browsers other than Chromium, HTTP/2 or a proxy, production. Evidence: `.local/reports/frontend/20261203-p53f2-capacity/`.

### P5.3f recovery and transport: 3 December 2026

At `5f1fbd0`, Overview and History on `page_probe.py` with a 5 s fake-catalog detector.

- A cut before a frame's blank line reconnected with the previous cursor and replayed the change; after it, reopened with `{"ids":[]}` and no read. A generation change or a 1,100-event log overflow gave one `resync`. `removed` gave one frame.
- A detector restart or bad poll made the stream end with `stale`; pages polled and recovered on the 30 s probe. A `stale` arriving after a probe's opening `resync`, while its refresh was in flight, left both pages on Polling once that read completed; the next probe and its refresh made them Live. A failed refresh retried after 31 s.
- Extra reads (one each) came when a frame arrived during a read already under way: a `resync` just after an overdue 30 s read began, or a change frame during History's first load.
- 20 changes: 20 frames and 20 reads per page; change to frame p95 4.76 s; change to refresh p95 5.06 s (Overview) and 4.82 s (History).
- Transport: opening frame 5–13 ms after the source; heartbeats 15.001–15.017 s; normal end at 300.007 s and reconnect 1.011 s later; calibration 5 min after the last full read; slot released 0.01–0.25 s after the response closed for the ten streams with a logged close (lifetime, `stale`, a cut after a frame, a probe's shutdown, a page closing its source); after the cut before a blank line it was back 14 ms after the page saw the error.

- Initial loads: P5.3f left them at 41,156 / 45,031 / 36,995 B. That is +3,936 / +4,043 / +3,914 B over the [1 December figures](#page-load-baseline), within 65,536 B.

Evidence: `.local/reports/frontend/20261203-p53f1-recovery/`.

### P5.3d client stream: 3 December 2026

`web/src/change-stream.js` in Chromium 156 against the `runserver.py` handler at `57fbaa0`:

- Budget 8: an unanswered stream fell back to polling 10.011 s after its source opened (up to 11.0 s in background tabs, whose timers ran late).
- Budget 15: one GET per probe and one HEAD per failed probe (a timeout or a closed source; `stale` goes straight to polling without one) across six tabs; probes at 31 and 61 s; a HEAD 403 stopped probing in every tab.
- Budget 16: the next source opened 1–3 ms after each of 12 hides 1.3 s apart (one server stream) and within 9 ms after each of 10 hides 0.6 s apart (two while one was reclaimed), handover 2 ms after a reload's `pagehide`, no stream within 2.5 s of every tab hiding, no refusal in a burst of five handovers.

The probe found that leaving a page fires `error` just before `pagehide`, and that closed streams kept their slots until the next heartbeat (fixed in `57fbaa0`). Visibility was scripted (the pane does not hide a background tab): hides set `visibilityState` and dispatched `visibilitychange`; locks, channel and streams were the browser's own. NOT RUN: real hidden tabs in a visible window, two windows, other browsers, BFCache restores, budget 15's 120–300 s steps in a browser (Node tests cover them), the browser's six-connection limit as the cause of a blocked handshake (the budget 8 case used a stream the server never answered). Evidence: `.local/reports/frontend/20261203-p53d-client-stream/`.

### P5.3c detector SQL cost: 3 December 2026

At `0044fa6` on connection-local sources of 2,000, 20,000 and 100,000 executions, 30 samples per case:

- Polls (budget 3): idle polls read no execution rows; every sample under 100 ms (slowest 59 ms). The heaviest state (512 tracked IDs plus a full window of new executions) read 1,387 pages at 20,000 and 2,059 at 100,000.
- Seeds (budget 4): 992 pages at 100,000 (slowest 88 ms); with 256 carried gaps 1,504 pages. Its slowest sample was 211 ms against the 200 ms target in the first run (which kept only minimum, median and maximum) and 69 ms in the follow-up, where all 30 samples stayed under 200 ms.
- Soak: 30 minutes against the local SSISDB, one seed (80 ms) and 359 polls without error (p95 20.8 ms).

Both worst cases exceeded the first page caps (2,000 and 1,500). The poll case met its 100 ms target. The seed case exceeded 200 ms at least once in the first run (211 ms) and met it in all 30 samples of the follow-up. On 7 December the user raised the caps to 2,200 and 1,600 and kept the time targets. NOT RUN: a busy or 100,000-execution real catalog, reader identities, concurrent writers at volume, a longer soak or one with reseeds, and SQL timings on the real catalog. Evidence: `.local/reports/backend/20261203-p53c3-detector-sql/`.

### P5.3c stream budgets: 3 December 2026

At `7161098` on the `runserver.py` entry over Windows loopback, fake detector catalog, default settings except where noted; the reader cases used a 60 s lifetime:

| Budget | Result |
| --- | --- |
| 5, freshness 15 s | Unhealthy 14.98 s after polls began failing; `retry: 30000` and `stale` at 15.003 s |
| 6, heartbeat 15 s | 15.003–15.010 s apart (no proxy) |
| 7, lifetime 300 s | Ended at 300.012 s with `retry`; Chrome reopened 1.02 s later with its old ID |
| 9, four streams | The fifth got 503 with `Retry-After: 5` |
| 10, 1,000-event log | A 1,100-event-old cursor got one `resync` |
| 12, progress 30 s | With the output cap raised so that writes block: stopped, slow and trickling readers' writes ended 29.996–30.011 s after the last completed write |
| 13, reclaim 30 s | Slot, thread and connection entries back 0.03–0.28 s after the end, or 5.08–5.17 s with the close wait; with a 64 KiB cap and a 16 KiB reader buffer, a stream left about 39.6 KB unsent, which the reset discarded |

NOT RUN: proxy idle timeouts (budget 6, hosting hold), a reader blocked under the default output cap, a browser that keeps its source open after `stale` (`retry: 30000`), other platforms, packet loss. Evidence: `.local/reports/backend/20261203-p53c2-stream-budgets/`.

### P5.3a stream probes: 2 December 2026

On the loopback prototype (`3c04414`, Werkzeug 3.1.9, Windows):

- Chromium reopened the same `EventSource` 1,005–1,019 ms after each normal end with its last event ID, and a change made in the gap arrived in the opening frame. A 503 closed the source for good. After `stale` (empty ID) it kept reopening without a cursor.
- A reader that never read accepted 0.46–2.3 MB before a write blocked, more than the 256 KiB output cap, and Werkzeug sets no send timeout: at the default cap a flood ended without blocking, but with the cap raised to 64 MiB one blocked stream outlived its lifetime by 40 s. A send timeout armed before each chunk with what remained of the 30 s progress deadline, and a handler-owned abortive close, ended stopped, slow and trickling readers 30.01 s after their last progress; slot, thread and socket handle were back within 0.2 s and both connection entries gone by the next 0.4 s sample. The development-server write path arms it before every write instead, which these runs do not cover.
- A graceful close at a silent reader left a `FIN_WAIT_2` entry for about two minutes, and unsent bytes in `FIN_WAIT_1` for 300 s; resetting every ended stream removes both.

Evidence: `.local/reports/backend/20261202-p53a-probes/`.

### Earlier results

One line per record; the full records are at `718fb00:docs/API_ACCEPTANCE.md`, and those up to 15 November with all intermediate tables at `6180174`.

| Date | Record | Outcome |
| --- | --- | --- |
| 22 Nov | P5.2 stream prototype (`5a0a6a3`) | Loopback SSE on threaded Werkzeug; six streams in one browser starved other requests to the origin, which led to one stream per browser |
| 20 Nov | Ordinary-sort logging lookup (`8413d7e`) | Grouped system `LOGGING_LEVEL` lookup; no duplicate execution rows in 20 fixture cases. NOT RUN: actual plans and operator rows read, a naturally occurring duplicate, 100,000 rows, an office catalog |
| 16–17 Nov | Parameter scope order and filter (`e59b400`, `0c57c40`) | Two-part seek on `object_type, execution_parameter_id`; `scope` filter bound to the cursor; reads unchanged unfiltered. NOT RUN: plans and compile time, a real catalog with scopes interleaved by ID, hundreds of parameters per execution, an office catalog |
| 15 Nov | Page-selection `RECOMPILE` removal (`6fd1b6f`) | The user's decision; all 30 sorted cases 64–239 ms faster on the small catalog |
| 14 Nov | Calculated-sort logging lookup (`3648ad4`) | Deterministic grouped lookup; 51 ordered-ID comparisons equal |
| 14 Nov | Reversed-duration sort key (`34bfe8e`) | End-before-start rows sort with the NULLs; only the intended pages changed |
| 14 Nov | Batch H `RECOMPILE` narrowing (`a44ef35`) | Four of ten hints removed from the execution list |
| 8 Nov | C1 package filter, C3 detail and C4 list-page estimates (`d4ffa47`, `9090b0c`, `bf7c772`) | Exact package predicate in six cohort batches; estimates read the visible source once (no index covers names or end times); per-process estimate cache |
| 7 Nov | P5.1b change-detection SQL (`ecc5324`) | Poll and seed bounded by operation IDs, measured at 2,000–100,000 executions |
| 26–27 Oct | G01/G02 and the legacy integration review follow-up (`131fece`, `8b51ee2`) | History selects 201 IDs before enrichment (2,592,402 → 2,402 source rows at 2,000); 100,000-row descending first page median 570 ms with tempdb spills; an 11.85 s outlier unexplained (R-05). The server label follows legacy's `@@SERVERNAME`/SQL Azure expression; a renamed host and SQL Azure are NOT RUN |
| 26 Oct | C8.2c local resources (`864ec53`) | Four-client fake-driver, WSGI and loopback HTTP replay with zero leaked owners; HTTP disconnect leaves SQL running until its timeout |
| 24 Oct | C8.2b.2b.R1 child pairing and C8.2b.2c aggregates/history (`1699821`) | Pairing work bounded from 2,000 to 50,000 repeated starts; history materializes only successes after the sampling floor; oracle-equal at 2,000–100,000 |
| 18 Oct | C8.2b.2b observations and text | Oracle-equal DTOs; a 200-row maximal-text Events page reaches 43,238,902 bytes |
| 17 Oct | C8.2b.2a cardinality (`9bd7a9c`) and C8.2b.3 remedies (`ce8d04e`) | 20,000 executions: ordinary-sort SQL p95 303–584 ms, calculated sorts 4.7–5.9 s before narrow cohorts, cached ID selection and event join order |
| 16–17 Oct | C8.2b.1 baseline and review replay (`9bd7a9c`) | 2,000 schema-validated responses over all fourteen operations; 1,249 native assertions |

## Legacy and backend checks

The Stage B checklist for the retained legacy pages: 25 of 30 cases passed on 15 October 2026 (Windows x64, CPython 3.14.8, ODBC Driver 17.10, SQL Server 2022, deployed fixtures and both actual Windows readers; evidence `.local/backend-validation/runs/2026-10-15/`).

| Cases | Status |
| --- | --- |
| ENV-01/02, CFG-01/02 (runtime, driver, configuration) | PASS; ENV-01 repeated on CPython 3.14.10 on 20 November |
| DB-01/02/03 (identity, reader visibility, values) | PASS |
| UI-01–07 (pages and SQL parity; 6/7/4/5/2 queries for overview/details/events/values/history) | PASS |
| HTTP-01–06 (invalid input, absent/hidden rows, missing driver, login failure, timeout, recovery) | PASS |
| OBS-01, OBS-04, OBS-05, RES-01, RES-02 (events, timing, overlap, cleanup) | PASS |
| OBS-02 (native cleanup-failure event: `query_completed` with failure stage and cleanup flag) | NOT RUN |
| OBS-03 host part, HOST-01/02/03 | NOT RUN; deferred with hosting |

**Repeating a case:** use standard CPython 3.14 from `.local/venv314`, the private `.local/backend-validation/dashboard.cfg` selected by an absolute `DASHBOARD_CONFIG`, `DEBUG=False` and positive timeouts. Record versions, driver, server, authentication and commit; keep raw evidence under `.local/backend-validation/runs/`. The native connection and timeout probe is `.local/backend-validation/tools/native-probe.py` (`connect` or `timeout`, the latter a one-second timeout on `WAITFOR DELAY '00:00:05'` that must report HYT00/HYT01).

**Failure mapping:** SQLSTATE class `08`, `28000` and a missing or unloadable driver (`IM002`/`IM003`) give 503, `HYT00`/`HYT01` give 504, other database states a safe 500. On API routes the driver states and query-time `42000` (500) carry the nonretryable `database_configuration` code, and class `08` and `28000` stay retryable; legacy routes return the safe HTML error page with the same status. Hidden and absent executions return the same 404 after one zero-row lookup. Never make repeated bad-password attempts against a real account or create an outage to obtain a case.

**Hosting (deferred since 15 October 2026):** HOST-01 reproducible startup under the chosen server, runtime and service identity; HOST-02 restart, outage, shutdown and cleanup on that host; HOST-03 access, authentication, proxy, log redaction and transport; OBS-03 host, proxy, access and startup log redaction. The legacy Ubuntu/Python container is not current evidence.

Legacy semantics stay as they were: status cards use a `start_time` cohort while the list uses `created_time`; History's status path segment does not change its SQL scope; `*` and `all` become `%`.
