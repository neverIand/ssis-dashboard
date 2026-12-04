# API validation

This document owns correctness coverage, workload protocols and dated results. [The contract](API_CONTRACT.md) defines behavior; [progress](PROGRESS.md#remaining-acceptance) owns completion status and open gates. Stage C acceptance remains incomplete.

- [Operation matrix](#operation-matrix) and [shared boundary checks](#shared-boundary-checks)
- [Workload protocol](#workload-protocol): cases, sampling, SQL diagnostics and evidence
- [Review replay](#review-replay-17-october-2026) and [post-remedy replay](#sql-remedies-replay-17-october-2026)
- [Milestone evidence](#retained-evidence), [current-catalog measurements](#c82b1-retained-baseline), [20,000-execution results](#c82b2a-retained-execution-cardinality-results) and [SQL remedies](#c82b3-execution-query-remedies)
- [G01 wildcard history and G02 labels](#g01g02-local-api-results-26-october-2026)

## Operation matrix

Every row requires no-store JSON, a server-generated request ID and the documented success/problem schema. [Shared acceptance tests](../tests/test_api_acceptance.py) check this inventory against the OpenAPI 200 responses and exercise shared validation, methods, failure mapping and capability guards on the production routes. Resource-specific tests remain responsible for full ordering, precision, cursor, redaction and synthetic edge cases.

| Operation | Accepted behavior and intended legacy difference | Combined native check | Local result |
| --- | --- | --- | --- |
| `GET /api/v1/meta` | Public limits/vocabularies/effective capabilities; no connection or server identity. Browser identity headers do not change SQL scope or capabilities. | Effective flags and all twelve execution sorts; zero queries. | PASS: WSGI/SQL |
| `GET /api/v1/server` | Explicit operational server label under the configured SQL identity, with no login/service/connection secrets; five-second maximum driver limits. | Same server label as legacy, safe isolated failure, one query. | PASS: local native HTTP/browser, schema and controlled failure; separate from original fourteen-operation Stage C evidence. |
| `GET /healthz` | Process health independent of SSISDB; no legacy page dependency. | Healthy during a database timeout; zero queries. | PASS: WSGI/SQL |
| `GET /readyz` | One zero-row catalog dependency query, with a one/two-second driver cap; no diagnostic exception text. | Ready, native timeout, recovery; one query per call. | PASS: WSGI/SQL |
| `GET /api/v1/folders` | Visible folder IDs/names with visible projects, unique aliases and bounded keyset paging. | Compare the full collection with independent catalog folders/projects. | PASS: WSGI/SQL |
| `GET /api/v1/projects` | Exact folder scope, literal wildcard characters and separate folder/project identity. | Compare projects for a visible folder; hidden/absent names are equivalent empty collections. | PASS: WSGI/SQL |
| `GET /api/v1/packages` | Exact folder and project scope; packages of the project's current version under the project list's visibility, with separate package/project/folder identity (F2, History suggestions). | Compare packages for a visible project with independent catalog packages/projects/folders; hidden/absent names are equivalent empty collections. | PASS: WSGI/SQL (`802b500`, 26 November 2026). All visible project chains matched at limit 1 in both sorts and directions for the configured identity and both readers (restricted: 3 of 5 packages). With 20,000 packages added to another project, that reader's fence in the shipped SQL used 427 logical reads / 11.6 ms. Per-row visibility in a 20,000-package project cost about 2 million reads per statement (shipped fence 8.6 s, page 10.1 s; the earlier record's 426 reads / 11 ms and 9.6 s / 10.2 s were the comparison join variant's, `scale-final-vs-join.json`). Fence and page together exceed the 15 s browser deadline. End-to-end timing is NOT RUN. [F2 run evidence](PROGRESS.md#next-actions). |
| `GET /api/v1/executions` | Creation-time `[from,to)` cohort including no-start rows; actual NULL timings, string BIGINTs and global orders before paging. Display settings do not replace explicit bounds. | Full ID traversal versus visible independent SQL; reuse returned bounds for metrics; detail IDs remain usable. | PASS: WSGI/SQL |
| `GET /api/v1/metrics/summary` | All statuses in the same folder/project/creation cohort, even when the list selects succeeded only. No current-status-at-a-past-time claim. | Counts and total versus the entire independent cohort; selected-status list count matches that status card. | PASS: WSGI/SQL |
| `GET /api/v1/metrics/timeline` | Zero-filled IANA calendar buckets over the selected creation cohort. Starts/successes/failures describe those created executions, not separate start/end-time throughput buckets. | Each bucket versus independently grouped creation timestamps and selected statuses; totals match the selected list. | PASS: WSGI/SQL |
| `GET /api/v1/executions/{id}` | Visible execution lookup independent of overview time range. Counts include recorded NULL-ID events and use one conditional aggregation. | Common fields versus list/history; all five event categories versus independent SQL. | PASS: WSGI/SQL |
| `GET /api/v1/executions/{id}/executables` | Observed statistics identity; nullable incomplete timings and result codes distinct from execution status. | Full statistics-ID traversal and execution identity versus the public statistics view. | PASS: WSGI/SQL |
| `GET /api/v1/executions/{id}/children` | Exact invocation/path observations; ambiguous/missing ends stay incomplete. Unidentified starts are explicit unknown coverage. | Identified start IDs and unidentified coverage versus independently selected raw start events. | PASS: WSGI/SQL |
| `GET /api/v1/executions/{id}/events` | Default capability denied before SQL. Once enabled: full-source literal Unicode search/category filtering, bounded text and explicit unknown coverage for NULL IDs. | Five category traversals/counts versus visible raw events and detail counters; hidden/absent IDs have identical 404. | PASS: WSGI/SQL |
| `GET /api/v1/executions/{id}/values` | Default capability denied; parameters/overrides are separate pages. Sensitive values always NULL; override display requires its additional policy flag. | Both ID inventories and sensitive/policy markers versus independent metadata, without reading sensitive source values. | PASS: WSGI/SQL |
| `GET /api/v1/history` | Exact names by default or explicit LIKE folder/project/package, no overview dates, bounded ID pages and separate estimates. Latest five prior visible successes of each row's exact package exclude self/future runs; actual ends are retained. | Exact and mixed-package traversal versus independent identity/status/estimate selection; common fields match detail/list. | PASS: WSGI/native SQL; LIKE growth/plan limits below. |

## G01/G02 local API results: 26 October 2026

Task 2 (`131fece`) added explicit History LIKE selectors and a separate server-label GET. Three native tests passed exact bidirectional paging, sampling edges and mixed-package LIKE/bracket patterns against an independent per-package estimate oracle. Exact history and cursor binding are retained. The server-label GET is outside the fourteen-operation Stage C replay. Native HTTP/browser replay matched the legacy label with one scalar query and five-second limits. Metadata remained zero-query and label failure stayed isolated without retry or polling. The configured local administrator ran these checks.

Across 2,000/20,000/100,000 connection-local executions (200 package identities), selecting 201 IDs before enrichment lets the page read the historical source once across its scopes. The 2,000-row descending page went from 2,592,402 to 2,402 source rows read. The fence reads 1–3 source rows and a 200-row response is about 115 KB. Work grows linearly with visible history. Some 20,000/100,000 descending sorts still spill and warn about memory grants. At 100,000 the descending first-page median was 731 ms (665–11,850). Independent reader, representative workload, browser lifecycle and hosting remain open. Evidence is in `.local/reports/backend/20261026-legacy-gaps/`.

### Task 3 scoped follow-up: 27 October 2026

`8b51ee2` kept the algorithm for its reduction in repeated reads. In 30 repeat samples the 100,000-row descending first page took a median of 570 ms (451–620). The 11.85-second outlier did not recur and its cause remains unverified (R-05 suggests plan eviction on this workstation). The sort still spilled through tempdb: 486 pages in the original plan and 477 in the repeat plan (`raw/sql-repeat/desc-first-5.sqlplan`), with query, statistics and catalog held fixed. The label now follows legacy's `@@SERVERNAME` and SQL Azure expression. Renamed-host and SQL Azure conditions are NOT RUN. [Progress](PROGRESS.md#task-3-review-submilestones) records the verdict. Evidence is in `.local/reports/backend/20261027-task3-review/`.

## Shared boundary checks

Run the [tracked test suite](installation.md#test-and-diagnose). Tracked tests cover every production GET's unknown/duplicate/empty/invalid input, request body rejection, safe 405/Allow, no-store/request IDs, driver-error mapping and zero-SQL capability guards. Resource tests cover typed data, sorting, NULL/tie precision, cursor binding, redaction and failure cleanup. Contract tests validate OpenAPI/references/examples and invalid instances. Every API bind marker must have an explicit SQL type declaration before optimized NULL binding can be used.

Database-free tests replace the query boundary or driver; they do not execute SQL semantics or prove native permissions/timeouts. Native replays independently compare public catalog navigation, cohorts, counts/buckets, observation/value identities and history estimates. Reader `EXECUTE AS LOGIN` checks SQL scope but do not prove actual Windows sign-in/TCP HTTP.

Expected query budgets: metadata/liveness zero; readiness/summary/timeline one; detail two; navigation/execution/history first pages at most two; observation/value first pages at most three. Continuations omit the initial fence. Hidden/absent execution-scoped operations stop after one lookup; denied capabilities and invalid inputs use zero queries.

## Workload protocol

Retained measurements keep their original dates, revisions, source sizes and identity scope. Local SQL and in-process WSGI timings do not pass the proposed full-page/test-network target.

### Current-catalog baseline

Use the existing private local validation configuration and public SSISDB views. Record interpreter, driver/server version, source counts, SQL role/visibility, effective capabilities, UTC window, code revision, sample order and start/end times in ignored evidence. Export only sanitized counts/timings to tracked documents. Preserve SQL settings, catalog data, permissions and shared caches. No package runs, TCP server, service changes or new dependencies are required.

Choose the successful execution with the most eligible child starts (`OnPreExecute`, exact `\Package` package path, a nested execution path), using execution ID as a descending tie-breaker. Its UTC creation day supplies explicit `[from,to)` bounds reused across execution list/metrics. Navigation/history use its exact folder/project/package; choose an existing populated override execution separately. Keep events/parameters enabled and override value display disabled within the benchmark application. Redaction remains enforced.

| Case | GET operation / selection | Maximum application queries |
| --- | --- | --- |
| meta | `/api/v1/meta` | 0 |
| live | `/healthz` | 0 |
| ready | `/readyz` | 1 |
| executions-id | `/api/v1/executions`, `limit=50`, ID descending, explicit window, all statuses | 2 |
| executions-created | Same cohort/limit, created-time descending | 2 |
| executions-duration | Same cohort/limit, calculated duration descending | 2 |
| executions-errors | Same cohort/limit, calculated error count descending | 2 |
| folders | `/api/v1/folders`, `limit=50`, name ascending | 2 |
| projects | `/api/v1/projects`, exact folder, `limit=50`, name ascending | 2 |
| summary | `/api/v1/metrics/summary`, same creation window, all statuses | 1 |
| timeline | `/api/v1/metrics/timeline`, same window, hourly buckets, all statuses | 1 |
| detail | `/api/v1/executions/{id}` | 2 |
| executables | `/api/v1/executions/{id}/executables`, `limit=50`, started-time ascending | 3 |
| children | `/api/v1/executions/{id}/children`, `limit=50`, started-time ascending | 3 |
| events-first | `/api/v1/executions/{id}/events`, `limit=50`, message-time ascending, all events | 3 |
| events-next | Same selection and a valid continuation from the first page | 2 |
| parameters | `/api/v1/executions/{id}/values`, parameters, `limit=50` | 3 |
| overrides | Same operation for a populated override execution, overrides, display policy disabled | 3 |
| history | `/api/v1/history`, exact names, default status scope, `limit=50` | 2 |
| empty-executions | ID page with explicit empty UTC day, all statuses | 1 |

If a required source example is unavailable, record `NOT RUN` for that case; do not relabel an empty result as a populated or full-page workload. Other sorts, larger data, selective filters, repeated child keys, 1,000 buckets, maximum text/pages and readers belong to C8.2b.2. Current-catalog row counts may be below 50 and do not pass the proposed full-page budget.

### Sampling and timing

- **Warm client / observed SQL cache:** one application process; each query still owns/closes its own connection and cursor. Run two untimed requests per case, then 100 serial round-robin rounds over the fixed case order. Record every observation, including failures/outliers. Report median, nearest-rank p95 (`sorted[ceil(0.95*n)-1]`) and maximum separately per case; do not pool unlike cases or extrapolate production throughput from serial latency. SQL data/plan caches retain their observed state, with recompiling statements identified separately.
- **Fresh client / observed SQL cache:** five new interpreter processes per unique operation, each making that operation's first request. Record client setup separately from the first handler duration and overall child-process wall time. Client setup includes Python/sampler imports, configuration, application construction and instrumentation; it is not production-server startup. Schema-tool imports and validation happen in the parent after the measured response. Only representative default cases enter this set. Report all five observations and range/median, without a cold p95. No OS/data/plan-cache coldness is implied.
- **Driver phases:** time connection acquisition, timeout/converter setup, cursor acquisition, execute, fetch and each close using a private proxy around the same native driver calls. Preserve arguments and connection ownership. Correlate with safe `query_completed` reports. Mapping/application/serialization/logging time remains a labeled residual; instrumentation/schema-validation overhead is not silently counted as database execution.
- **Request boundary:** measure `test_client.get` through response completion; parse/validate response JSON afterward. This includes WSGI/application serialization but excludes real TCP, proxy, browser and host scheduling costs. The network p95 target remains open until independent HTTP evidence exists.
- **Result/size checks:** validate the success schema, no-store/request ID, row/bucket limit, query budget and clean query outcomes. Compare data fingerprints across repeated requests, excluding only time-varying `elapsed_seconds`/`remaining_seconds`; their schema/type checks still apply. Preserve per-case response bytes and record catalog identity/status/time/count fingerprints before/after. Treat changed source data as drift, not a performance regression. Sensitive source values never enter an independent control or tracked output.

### SQL diagnostics

Use separate untimed native calls with the same captured SQL resource/parameters and explicit NULL binding. Capture actual plans, selected/materialized rows, persistent-source scans/actual rows read, regular and LOB logical reads, spills/warnings and `STATISTICS TIME`. The retained diagnostic pass changes only [`NOCOUNT` to OFF](https://learn.microsoft.com/en-us/sql/t-sql/statements/set-nocount-transact-sql?view=sql-server-ver17) to expose intermediate statement boundaries. Timed requests use the unmodified SQL resources. Diagnostic execute/fetch boundaries and cache entries can differ; their wall times are not workload latency samples.

Run repeated identical batches for compilation diagnostics. Record actual parse/compile CPU/elapsed messages for each execution, using [SQL Server's statement timing](https://learn.microsoft.com/en-us/sql/t-sql/statements/set-statistics-time-transact-sql?view=sql-server-ver17). Keep individual messages; their aggregate is a diagnostic message sum, not an assumed non-overlapping wall-clock partition. When a batch emits no compile message, record that absence rather than zero; inspect plan cache flags alongside it. An actual plan's `CompileTime` is its last compilation metadata and cannot be added as recurring cost on every cached execution. Record recompiling statements and [cache reuse](https://learn.microsoft.com/en-us/sql/relational-databases/query-processing-architecture-guide?view=sql-server-ver17#execution-plan-caching-and-reuse) evidence explicitly. Do not add/remove `RECOMPILE` based solely on one small-catalog handler time.

Current configured-identity plans do not prove reader plan behavior. C8.2b.2 may measure public-view IO under existing reader impersonation where allowed; missing SHOWPLAN stays `NOT RUN`. Actual Windows-reader sign-in/TCP HTTP remains C8.3.

### Evidence and exit criteria

Keep reusable native samplers, exact private manifests, raw bodies/selectors/plans/logs and machine/account details under ignored `.local/backend-validation/`. Persist sample progress so an interrupted run does not discard completed observations. The sanitized summary must reconcile sample counts, schema/status failures, query budgets, phases, payload ranges, source drift and cleanup outcomes.

Track the remaining workload, resource, reader and production gates in [progress](PROGRESS.md#remaining-acceptance).

### C8.2b.2a execution-cardinality protocol

This bounded slice uses 20,000 matching executions and two excluded creation-boundary records in connection-local temporary sources. Populate maximum-width Unicode names, NULL observation/environment/logging keys, tied timestamps, all nine selectable statuses, per-execution warning/error events and unrelated parameter rows. Only the execution ID has a source index; these temporary sources test cardinality and query shape, without reproducing SSISDB security/view joins or physical indexes. Keep actual source counts, fixture SQL/hash and native typed oracle rows privately.

Seventeen retained cases cover ID/created-time/duration/error-count orders with first 50, first 200 and rank-10,000 continuation 200, plus exact folder, exact project, status, narrower time and explicit pattern filters. A deep cursor is authenticated from independently ordered native source keys at rank 10,000; it is a direct seek check, not a claim of sequentially traversing fifty pages. Additional correctness requests cover all twelve sorts, both directions, first/deep 200-row pages. A separate check seeks into the NULL-key block at rank 19,000 for each nullable sort in both directions, then follows the actual server-issued cursor to rank 19,200. Native SQL collation orders the independent oracle; compare complete observed DTO values, timestamps, NULLs, counts, durations, elapsed time, ceilings and continuation flags.

Keep two timing channels separate. Three prepared-connection WSGI observations per case, after two warmups, check schema, payload bytes, query budgets and actual cursor/connection closure; native connection acquisition and fixture population happen before the handler timer. Included cleanup covers temporary fixture work as well as the query batch. Report their median/range, **no WSGI p95 from three observations**. A separate prepared native session runs 100 serial fixed round-robin SQL samples per case after two warmups. It times execute/fetch/native result collection/cursor close for the checked-in batches with only source-name substitution and the current declared-parameter binding. Reset query-owned temporary materializations and commit the sampler's reset transaction between requests outside timing. That session remains sampler-owned until its final close. Its nearest-rank SQL p95 excludes acquisition, fixture/reset, API mapping/serialization and transport; neither channel closes the proposed full-page/network target. Fresh temporary sources/cache behavior and cleanup differ between these channels; subtracting their medians would not measure API overhead.

Fresh-session diagnostics collect actual rows/materialization, regular/LOB IO and per-execution compile messages for each distinct retained resource/parameter set. Their diagnostic SQL changes only `NOCOUNT` to preserve statement messages. Temporary object identity/cache behavior differs from public catalog views, so synthetic compilation cannot establish recurring catalog cost. Existing reader comparisons use the actual catalog's public views with administrator-session impersonation, independent native controls and IO/TIME; missing reader SHOWPLAN remains `NOT RUN`. Check catalog fingerprints before/after each phase and release every sampler-owned connection.

### C8.2b.2b observation and text protocol

Use connection-local temporary sources for dense executable/event/value pages, repeated child identities and maximum valid Unicode fields. The retained source sizes are 2,000 and 20,000 observations/starts/value rows, with 250 executable definitions, paired/missing/ambiguous child events and separate maximum-path observations. Full-message search tokens occur beyond the 16,384-character display prefix. Include supplementary characters at UTF-16 clipping boundaries, nullable timings/results, unknown codes, sensitive values, policy-redacted overrides, NULL and empty text.

Compare complete DTOs with independently ordered source projections and Python pairing/redaction controls. Cover both observation orders/directions, 50/200 rows, a direct deep entry, NULL-time continuation, actual server-issued next cursors and truly empty sources. Each prepared WSGI query owns and closes a separate native connection; acquisition/fixture population precede the handler timer. These single-case handler observations establish bytes and correctness, not WSGI p95. The visibility query uses the common execution/logging sources; fence/page queries use the full family fixture.

Run three actual-plan/IO/TIME diagnostics for each selected page shape at both source sizes. Inspect candidate, metadata and pairing materializations, source rows read, scans, regular/LOB reads, spill warnings and per-execution compile messages. Diagnostic batches change only NOCOUNT; a sampler-owned prepared session retains sources between the three repeats, and query-owned temporary pages are reset outside statistics collection. Last-plan compile metadata is not recurring compilation cost. Temporary sources/indexes are not SSISDB public-view security or physical-plan replicas.

Keep warm latency separate: two untimed warmups followed by 100 fixed round-robin samples per selected case, through unmodified checked-in SQL with source-name substitution. Time execute/fetch/native result collection/cursor close; exclude acquisition, fixture/reset, hashing, schema checks, API serialization and transport. Preserve every sample and report per-case median, nearest-rank p95 and maximum. Existing normal/restricted reader sessions supply separate read-only public-view SQL IO and independent ordered IDs; administrator-session impersonation does not pass independent Windows sign-in/HTTP. Missing reader SHOWPLAN stays NOT RUN; no permission changes, package runs, cache flushes or server/service changes are part of this protocol.

### C8.2b.2b.R1 child-pairing protocol

Reuse the retained C8.2b.2b children fixture unchanged (four repeated identities, missing/consecutive/time-reversed ends, an unidentified post, wide events and the maximal-path execution) at 2,000 and 20,000 starts, and add **50,000** starts as the larger growth point; its generated IDs stay disjoint. Run the base SQL from a hashed copy of the pre-change tree and the candidate SQL from the working tree through the same harness and application code. Correctness repeats the complete independent DTO and Python pairing comparison for all eight child cases plus four actual-next continuations at every size. Plans run three actual-plan/IO/TIME diagnostics per page shape and size for both SQL trees. Split event-source rows read into selection/enrichment (`#child_page`, `@child_starts`) and pairing. Pairing bounds are expected to stay constant with repeated starts, except where proving a missing end must read every later event. Warm samples follow the C8.2b.2b warm procedure.

A native unittest (`tests.native.test_child_queries`) compares every cursor page of both orders/directions with an independent Python pairing over a fixture with neighbors beyond the search windows, scattered time orders, trailing-space/NULL-type identities, an unidentified post and start, ends above the fence and same-key events of another execution. Deliberately wrong SQL variants must fail it. On the real catalog, compare complete children DTOs from both SQL trees for every visible execution, both orders/directions and cursor chains at limits 2 and 200, and record existing-reader SQL IO.

### C8.2b.2c aggregate and history protocol

Use one connection-local synthetic catalog per size: **2,000, 20,000 and 100,000** executions over 1,000 UTC hours from 2026-09-26. One exact target package receives most rows, beside another package and folders; all statuses, NULL starts, running rows, zero, invalid (end before start), five-day and minute-tied end times are present. Run the base SQL from a hashed copy of the pre-change tree and the candidate SQL from the working tree, through the WSGI API with the same application code. The harness is `.local/backend-validation/tools/probe-aggregate-growth.py`.

- **History:** pages in both directions at 50/200 rows, a server-issued next cursor and a direct deep cursor. Every row's estimate must equal an independent Python oracle: the five latest visible successes of the exact package ending by the row's start, excluding the row itself, ordered by end time then ID.
- **Summaries:** broad, exact-folder selective and `*` pattern cohorts against Python status counts.
- **Timelines:** **1,000 hour buckets** in Europe/London and America/New_York (fall back) and Pacific/Auckland (spring forward), a selective status/folder hour timeline, and day buckets with 23- and 25-hour days. Every bucket count must equal Python bisection over the response bounds, and the bounds must cover the window contiguously.

Plans run three actual-plan/IO/TIME diagnostics per resource, case and size. Record source rows read, scans, logical reads, the rows materialized as prior successes, spills and compilation. Warm samples use 30 rounds after two warmups on one prepared session, with query-owned temporary tables reset between batches. Cohort scans that follow from the catalog having no creation-time or package index are reported as inherent, not hidden. A remedy may change only how much prior-success history is materialized, never which successes are sampled. A native unittest compares every history page of several status scopes and both directions with an independent estimate oracle, including ties on the sampling floor, a zero-duration self-success and fewer than six earlier successes. On the real catalog, compare base and candidate history, summary and timeline DTOs.

### C8.2c resource and concurrency protocol

Use the existing Python environment/configuration and at most **four concurrent clients**. The configured local catalog is read-only; do not grant permissions, start packages, change shared caches or deploy a service. Keep these observations separate:

| Layer | Bounded run | Required observations |
| --- | --- | --- |
| Fake driver / WSGI | Twelve four-request waves alternating mixed success/execute-timeout/fetch-failure/cancellation with successful retries. | Unique request/query correlation, exact per-request result, both close attempts, cursor-before-connection order, zero final logical owners. |
| Native in-process WSGI | Ten round-robin repetitions of the twenty current-catalog cases, four workers. | Stable typed data, schemas, query/row caps, payload bytes, request/query/connection/cursor active/high-water/final counts. |
| Native loopback HTTP | Repeat the same bounded workload with four independent clients. | Independent HTTP request IDs, response sizes, native owner cleanup and a released task-owned listener. This is not test-network or independent-reader evidence. |
| Native failure/recovery | Readiness waits longer than its one-second query cap; a deliberate SQL error; then normal readiness/liveness. | Safe 504/500, driver outcome, closed logical resources and successful recovery. Concurrent health remains database-free. |
| Native cancellation/disconnect | Cancel a driver cursor while a five-second local `WAITFOR` is observed; disconnect one HTTP client during a separate wait. | Observe the worker and server request before/after, distinguish explicit driver cancellation from browser/HTTP disconnect, and wait for cleanup before stopping the server. |
| Frontend owner/browser | Repeated rapid execution/tab replacement, continuation-page refresh, delayed replies, retry and disposal; a 200-row maximum-text Events fixture. | No stale result/denial crosses generations, one owner per screen, bounded active requests, no timers/requests after disposal, measured payload/DOM cost with the fixture boundary stated. |

Each query owns one connection and cursor; serial queries within one request must not overlap. With four native clients the application high-water ceiling is four connections/cursors. Baseline/final application owners and active requests must be zero. Diagnostic monitor connections/cursors are counted separately; retained pooled physical sessions are not leaked logical owners. Use finite HTTP waits (at most 15 seconds), SQL login/query limits (five/three seconds, readiness one second) and a five-second cancellation wait with an eight-second observation deadline. Preserve every failure, including pilot errors, outside acceptance counts.

Record revision/source hashes, interpreter/driver/catalog scope, timestamps, exact workload/sample counts, payload distributions and limits in ignored dated evidence. Register task-owned process identities/listener and stop them through their own lifecycle; verify thread/process exit and port release before removing `.active`. Missing native permissions, actual reader identity, representative sustained load, actual hidden/cache/corporate browsers, OBS-02 and hosting remain explicit separate gates. A browser abort alone cannot pass SQL cancellation.

### Stream latency run

`tools/stream_latency.py` measures ordinary API latency with and without open change streams, and decides budget 18. The user left budget 18 open after P5.3f ([receipt](#p53f-capacity-and-api-latency-3-december-2026)) and asked for an office run. In the office the dashboard runs on the user's PC and SQL Server on another machine, and the stream admits only loopback peers, so everything runs on the PC. It is one command from the repository root, in the dashboard's Python environment:

```
python -B tools/stream_latency.py --config path/to/dashboard.cfg
```

- **Server.** It starts its own development server on a free loopback port (5580 by default) with `runserver.py`'s application, stream request handler and change detector.
  - The budgets' settings are pinned whatever the configuration says: 5 s polls, four streams, a 15 s heartbeat, and a 3,600 s lifetime so that no stream ends inside a block. Trusted host is 127.0.0.1.
  - A per-run header confirms that this process answered, on every read and stream. The run waits until a stream opens with `resync`.
- **Reads.** All requests go straight to loopback, with no proxy and no redirect followed.
  - The Overview execution page (`limit=50`) and its summary use a window fixed for the run, ending when it starts: the last 30 days, or the configured maximum range if that is shorter. `--days N` sets the last N days, up to the configured maximum range (`API_MAX_RANGE_HOURS`, 744 hours or 31 days by default). For a longer window, raise that setting, for example to 4392 for about six months; a longer `--days` than it allows stops the run as invalid before any measurement, never a shorter window. Once the reads are chosen, `report.md` shows the window.
  - History (`limit=50`) uses the most frequent package among the window's newest 200 executions whose History has rows; all of them are tried in order.
- **Design, fixed.** 12 order-balanced quartets of blocks (no streams, four, four, none), 50 serial rounds of the three reads each. A separate reader process holds the four streams, as browser tabs would.
- **Validity.** The run stops as invalid on any of these:
  - a failed warm-up or timed read, or an answer without the run's header, whatever its status;
  - a read that a watchdog cuts off 120 s after it began, even one still receiving data;
  - a stream that does not open with `resync`, or that the server closed before the block ended. The server logs a request before sending its body, so after the block's last timed read has fully arrived, the run makes one untimed marker read. Each stream's `change_stream_closed` line must follow the marker's `request_completed` line in the server's own log order, with no clock involved;
  - anything other than exactly none or four client connections to the test port, reported by `netstat` within 15 s on the monotonic clock, before each block's reads (it needs Windows `netstat`).

  A report is valid only with every read answered and paired with the server's `request_completed` record, 1,200 per read and condition. The server and every reader process are stopped on every exit. Ctrl+C only records the request: the run stops at its next check between measuring steps, usually within seconds, then cleans up and writes both reports marked "interrupted". If the measurements finish before the run acts on a press, the reports stand. The children run in their own process group, so the press does not reach them. Console output is best effort: a closed console cannot skip the cleanup or the reports.
- **Decision.** Budget 18 is met when each read's p95 with four streams is at most 1.10 × its p95 without, on unrounded p95s, and the execution page's p95 stays under 1 s in both conditions. That page target still applies, and it is decided only on full pages: every timed execution-page read must return 50 rows. If one returns fewer, a run within the thresholds is "page target not exercised" (repeat it with a longer `--days`, raising `API_MAX_RANGE_HOURS` if needed, so that the window holds at least 50 executions), while a run over them is still "not met". Only the default design counts as a decision run. `report.json`'s `verdict` and `report.md` give the same verdict: met, not met, page target not exercised, invalid, or not a decision run.
- **Output.** A folder that must not exist yet (by default `.local/tmp/stream-latency-<UTC>/`) holds `report.md`, `report.json`, `run.json` and `server.log`. It is marked `.active` while the run and its server are alive. The marker stays if a child process is still alive or the test port is not refused afterwards.
  - `server.log` keeps only allowed fields of each completed request and closed stream, in the server's order.
  - The server's console output and any error are shown on the console only, never saved.
  - The saved files name no folder, project or package and hold no configuration path or connection details.
  - `report.md` and `report.json` are what to bring back.
- It reads the catalog only and runs no package. It takes about 20–45 minutes, depending on the reads; close other dashboard pages first.

The office runs of 4 December are [recorded below](#stream-latency-runs-in-the-office-4-december-2026).

## Recorded results

Each record keeps its date, candidate, method, decision-relevant figures, limits and evidence path. The full text of every record up to 15 November 2026, with all intermediate tables, is at `6180174:docs/API_ACCEPTANCE.md`. Timings are local observations, not p95 targets or capacity claims, unless a record says otherwise.

### Event-count SQL study: 4 December 2026

A study at `dfc8fec` for the office execution page ([Progress](PROGRESS.md#next-actions), Next action 47); no SQL changed. Earlier large-source runs used temporary tables with about 5 events per execution, so message volume through the real views had not been measured. The probes inserted synthetic executions, messages and per-operation grants into the local SSISDB inside a transaction that was always rolled back, then ran the shipped fence and page SQL as the administrator (actual plans) and as `dashboard_limited` (per-operation grants, IO/TIME only).

- **Cause:** the warning/error count of the bounded page merge-joins each page row's messages with an unseeked clustered scan of `internal.event_messages`, which starts at the table's first row. At 150 executions × 200 messages it ran 51 scans reading 1,644,291 rows (1,367 ms). No index covers `event_name` or `message_type` by operation.
- **Cost follows the whole message table, not the page.** With the same 51-row page and older off-window messages growing from 32,241 to 332,241, the shipped page's median went from 1,236 to 13,679 ms (administrator) and from 8,455 to 16,940 ms (per-grant reader).
- **Compilation:** each request also compiles the `RECOMPILE` count statement (110–235 ms) and the final SELECT (46–100 ms, because `SELECT INTO` recreates `#page_counts`).
- **Candidate:** a pre-created `#page_counts` and `OPTION (FORCE ORDER, LOOP JOIN)` without `RECOMPILE`. On the same fixtures it took 54–105 ms (administrator) and 296–442 ms (per-grant reader) with a constant 31,238 event-table reads, and compiled nothing on repeat. Every compared row and page was equal to the shipped SQL. History's count with the same change went from 1,707 to 142 ms (13 rows, 1,000 messages each) and from 542 to 121 ms (per-grant reader, 11 rows).
- **Rejected:** hash or merge-free hints (one full scan), `FORCESEEK` on the view (no plan), a per-execution message-ID range (still a merge scan) and `NO_PERFORMANCE_SPOOL` (per-grant reader 291 → 10,036 ms).

Codex gpt-6.2-sol accepted the plan with changes in round 2: measure the office first with a bounded, allowlisted probe; test plan reuse around the statistics thresholds; change the default page first and confirm its 50-row HTTP p95 in the office before widening to the other four count statements. NOT RUN covers office attribution, reader plans, SQL Server 2016, concurrent, interleaved and Scale Out logging, the cohort-wide warning/error sorts, pattern History and detail counts. Evidence is in `.local/reports/backend/20261204-sql-perf/`; reviews in `.local/reports/reviews/20261204-sql-perf-sol/`.

**Office run of the branch (4 December).** The user ran `tools/stream_latency.py --days 360` from branch `sql-perf-event-counts` at `6488aa5`, which applies the candidate to the five page-bounded count statements ([Progress](PROGRESS.md#next-actions), Next action 47). It was a valid decision run over the same 360-day window as the [second office run](#stream-latency-runs-in-the-office-4-december-2026): 136 executions, 7,200 reads, every execution page 50 rows, History 13 rows, no problems, verdict met.

| Read | p95, 0 / 4 streams, before | p95, 0 / 4 streams, branch | Median, 0 streams, before → branch | Database-call p95, 0 streams, branch |
| --- | --- | --- | --- | --- |
| Execution page | 1,363.9 / 1,354.0 ms | 165.8 / 167.0 ms | 1,321.8 → 143.7 ms | 137.0 ms |
| History | 113.4 / 114.0 ms | 84.3 / 84.3 ms | 106.3 → 73.4 ms | 60.3 ms |
| Summary | 36.3 / 36.1 ms | 37.0 / 36.8 ms | 26.1 → 26.5 ms | 9.5 ms |

The stream ratios were 1.007, 0.993 and 1.000. The execution page's slowest read was 422.3 ms (with streams). Screens, other sorts, continuation pages and pattern History were not part of this run. Evidence: `.local/reports/backend/20261204-sql-perf/office-branch-run/`.

### Stream latency runs in the office: 4 December 2026

The user ran `tools/stream_latency.py` ([protocol](#stream-latency-run)) twice at `b75f4fc` on the office PC, where the dashboard runs on the PC and SQL Server on another machine. The second run is the one recorded here: it used the office venv's Python and full 50-row pages. The first run is summarized after it.

Setup of the second run:
- Python 3.14.10 on Windows build 26200 with 10 CPUs, and the tool's own development server with the budgets' settings pinned.
- `--days 360`: the window from 9 December 2025 to 4 December 2026, which the office configuration allows (`API_MAX_RANGE_HOURS` at least 8,640). It held 136 executions, and every timed execution-page read returned 50 rows. History used the most frequent package among them and returned 13 rows.
- The default decision design: 12 order-balanced quartets of 50 rounds, 7,200 reads. Every read answered 200 and was paired with the server's request and database-call times. Every 4-stream block had its four streams open, each closed after the block's last read.
- The server closed two streams as `stale` before the startup check's successful handshake, as in the first run. That check retries until a stream opens with `resync`; the detector's poll times are not recorded.

| Read | Rows | Median, 0 / 4 streams | p95, 0 / 4 streams | p95 ratio | Database-call median, 0 / 4 streams | Max, 0 / 4 streams |
| --- | --- | --- | --- | --- | --- | --- |
| Execution page | 50 | 1,321.8 / 1,321.3 ms | 1,363.9 / 1,354.0 ms | 0.993 | 1,298.5 / 1,297.4 ms | 2,011.4 / 1,725.6 ms |
| Summary | — | 26.1 / 25.9 ms | 36.3 / 36.1 ms | 0.994 | 7.0 / 6.9 ms | 59.4 / 60.8 ms |
| History | 13 | 106.3 / 106.7 ms | 113.4 / 114.0 ms | 1.005 | 82.0 / 82.1 ms | 176.9 / 350.7 ms |

- Every p95 ratio is within 1.10, also in each half of the run (0.987–1.009). The server-side p95 ratios, from unrounded server times, are 0.988–1.007.
- p99, 0 / 4 streams: 1,411.4 / 1,382.1 ms (execution page), 38.8 / 38.5 ms (summary) and 121.9 / 129.6 ms (History).
- Two 4-stream reads passed their no-stream maxima, in different blocks. One History read took 350.7 ms, 341.8 ms of it in its database calls. One summary read took 60.8 ms against a maximum of 59.4 ms, only 11.8 ms of it in its database call. The execution page's three slowest reads (1.9–2.0 s, each in its database calls) came without streams. In the first run, seven execution-page and History reads above their no-stream maxima came in one 4-stream block; no such cluster occurred in the second run.
- The tool's verdict is "not met" through the page target alone: on full 50-row pages the execution page's p95 was 1,363.9 ms without streams and 1,354.0 ms with them. Almost all of its time is in its two database calls, with a median of 1,298.5 ms. That timer runs from opening the connection to cleanup, so it covers connection setup, driver and network work and fetching as well as the server's execution and compilation. Each read's time outside those calls (client, loopback and the application's own work) had a median of 19–25 ms.

First run, earlier that day: Python 3.11.2 and `--days 180` (7 June to 4 December 2026). It was also a valid decision run, with the same stream closes.
- Its window held 38 executions, so the 50-row page was not exercised. History's package returned 9 rows. The logs name no package, so whether History read the same package in both runs is not known.
- p95 ratios: 0.971 (execution page), 1.005 (summary) and 0.971 (History), within 0.90–1.02 in each half. The execution page's p95 was 1,121.0 ms without streams and 1,088.7 ms with them (database-call median 1,027 ms for 38 rows). History's p95 was 281.2 and 273.2 ms (database-call median 237 ms for 9 rows).
- All seven execution-page and History reads above their no-stream maxima came in one 4-stream block (the 15th of 48), each excess in the combined time of its two database calls (2,057–2,167 ms and 403–543 ms). That block's medians were typical.

**Decision (the user, 4 December): budget 18 counts as met.** The user decided after the first run and moved the 1 s page target to the performance pass. At their request, Progress lists what should be improved ([open items](PROGRESS.md#next-actions)). The second run then measured the full page: the streams' effect stayed within 1.10, and the page's p95 is over 1 s without streams too.

NOT RUN covers:
- browsers, concurrent ordinary clients, and a workload that delivers change frames during the timed reads (none was arranged);
- production servers and proxies.

Evidence is in `.local/reports/frontend/20261203-p53f2-capacity/`:
- `budget18-office-20261204-run2/` holds the second run;
- `budget18-office-20261204/` holds the first.

Each folder holds the user's reports, `run.json`, `server.log` and `breakdown.json`. `breakdown.json` has aggregates per read and stream count: client and database-call medians and p95s, the server median, and the median time outside the database calls. The second run's also has p99s and maxima. All are nearest rank, as the tool computes them. `report.json` has the server p95s.

### P5.3f budgets 1–2 on the native pages: 4 December 2026

Part f3, with product code unchanged since `5f1fbd0`, approved by the user.

Setup:
- Probe.dtsx ran 8 times in the local test catalog (`create_execution`, then `start_execution`). Each run waited 17–27 s after its terminal status before the next. Executions 136–143 all succeeded, in 3.4–5.2 s from `start_time` to `end_time` (including the pending time).
- Overview, History and a detail tab ran in the in-app browser (Chromium, visibility pinned) on `page_probe.py`, whose real detector polled the local SSISDB at the default 5 s.
- A tap recorded every batch the detector published, and a journal every SQL poll.

**Budget 1.** 53 polls, 5.004–5.420 s apart (median 5.009), none failed. Each poll's database call (wall time with connection, fetch and cleanup) took a median of 8.3 ms and at most 420 ms. The four calls over 100 ms were one during a run and three that began 1.3–2.2 s after a run ended. Budget 3's SQL time and logical reads, as P5.3c measured them, are not repeated here.

**Budget 2.** The catalog has no stamp for the moment an execution turns running: `start_time` is set while it is still queued. In four runs the next poll still saw status 5 after `start_time`. Each change's latency is therefore bounded from the start of the last poll that had not yet seen it, or from its catalog stamp, whichever is later.

| Change → frame (24 changes, 17 frames) | Median | p95 | Max |
| --- | --- | --- | --- |
| Poll bound | 3.58 s | 5.18 s | 5.43 s |
| From catalog stamps | 3.58 s | 6.83 s | 7.36 s |

- By the poll bound the budget (≤ 6 s at p95) is met. All of the catalog-stamp excess is in running changes timed from `start_time`.
- The bound rests on this run's evidence:
  - the tap read each of the 17 batches 0–0.4 ms after its poll returned;
  - it tightened only four running changes, each after a poll that had read status 5;
  - the 16 created and ended changes were each published by the first poll after their stamp.
- Five running states were never seen on their own. In each, the detector's batch recorded the terminal state and its frame (every frame was `changes {"ids":null}`) was followed by a successful read on Overview and History.
- Taking the latest page arrival for each frame, the p95 is 5.181 s.
- Frames reached all three pages within 18 ms.
- Change to completed refresh (poll bound, to the end of the last response it needs at the server): p95 5.67 s for Overview and 5.66 s for History. Each read once per frame (17).
- The two running executions' detail pages showed Live while they ran. Measured from each frame reaching the detail page to the end of the response at the server, the execution read finished at most about 49 ms later (49.1 ms) and the open section's read at most 474 ms later. They showed Ended within 32 ms of the server writing the ended frame.

NOT RUN covers:
- a long-running execution, whose new events still come from the 30 s timed refresh;
- failed or cancelled executions, and other packages;
- budget 3's SQL measures;
- reader identities;
- a busy catalog;
- the production server;
- repeated trials.

Evidence is in `.local/reports/frontend/20261204-p53f3-native/`.

### P5.3f capacity and API latency: 3 December 2026

Part f2, at `5f1fbd0`.

**Budget 17: 1, 6 and 7 tabs.** Setup:
- Overview tabs in the in-app browser (Chromium, HTTP/1.1, six connections per host) formed one sharing group, served by `page_probe.py` as in f1.
- A driver tab ran these phases:
  - five changes that each made every tab refresh at once, with the stream open;
  - three simultaneous reloads of every tab, so the stream opens beside the snapshot reads;
  - the same reloads with the stream refused (503), as a control;
  - then the stream opening after the snapshot reads, when the group's probe reopened it 32.1–32.7 s after the last no-stream load and every tab refreshed once for its `resync`.
- Resource Timing gave each read's wait before it was sent (`requestStart − fetchStart`): the wait for a connection, its setup (0.2–0.7 ms in the long waits) and browser scheduling.

| Tabs | Longest wait, stream open: refreshes / loads | Reads waiting > 50 ms | Stream opening after the reads | Longest wait, no stream |
| --- | --- | --- | --- | --- |
| 1 | 4.1 / 4.4 ms | 0 of 28 | 1.6 ms | 2.2 ms |
| 6 | 533 / 933 ms | 19 of 168 | 284 ms | 49.5 ms |
| 7 | 457 / 1,222 ms | 43 of 196 | 303 ms | 317 ms |

Findings:
- No long wait ended at a stream end the server recorded. The phases with the stream (refreshes, loads, and its reopening after the snapshot reads) had 65 reads that waited over 50 ms. Each was sent between 0.9 ms before and 0.6 ms after another read ended, and at least 43 ms from any recorded stream end. During reloads the leader's own stream closes and reopens, so the stream was not open at every moment of those phases. The timing is consistent with waiting for a connection a read released, but Resource Timing cannot name the connection or say when the browser released it. The hidden pane limits how far this carries to a visible window.
- In those phases the longest wait was 1.22 s and the longest read 2.47 s, well inside Overview's 30 s read deadline. Every read succeeded, including in the positive control, whose longest wait and read were 8.38 s and 8.71 s.
- The stream holds one of the six connections. With it open, the longest wait in a phase was 0.93 s (6 tabs) and 1.22 s (7 tabs); in the no-stream control it was 50 ms and 317 ms, and 3 reads with 7 tabs also waited over 50 ms.
- With live updates, each load reads the execution list and summary twice, because the opening or join `resync` arrives during the first read. A load made six `/api/v1/` reads with the stream and four without it, 50 % more requests; the no-stream loads also lacked that `resync` refresh, so the two load rows differ in both ways.
- One stream served the group at every count. The only 503s were the nine intended in the control.
- Threads peaked at 15. The detector's polls (131 in 11 minutes, one per 5 s) are counted apart from the 680 page reads and do not change with the tab count.
- A positive control held the five free connections for 10 s while the tabs refreshed. 15 reads then waited over 50 ms; each run's longest wait was 5.8–8.4 s.

**Budget 18: 0 and 4 streams. Not met for two of three reads.** Setup:
- `runserver.py` (the development server), with the real detector polling the local SSISDB every 5 s.
- Serial loopback requests, each on a new connection, to three ordinary reads: the Overview execution page (`limit=50`), its summary and History (`limit=50`). The catalog's pages hold 3 rows, so the 50-row full-page target is not exercised.
- Alternating blocks with no streams and with four open streams (the cap). Every 4-stream block had all four streams open, and no block started with a stream left over.

Three runs, all valid:
- 3 pairs of 100 rounds: p95 ratios with four streams against none were 1.29, 2.45 and 1.42.
- 10 pairs of 60 rounds: 0.97, 1.01 and 0.86 (History's p95 14 % lower with streams).
- The decision run: its design was fixed before it ran, after review, as 12 order-balanced quartets (0, 4, 4, 0) of 50 rounds, so 1,200 observations per read and condition. The budget counts as met only if every read's p95 ratio is at most 1.10.

| Read (decision run) | Median, 0 / 4 streams | p95, 0 / 4 streams | p95 ratio | Max, 0 / 4 streams |
| --- | --- | --- | --- | --- |
| Execution page | 251.9 / 255.7 ms | 352.1 / 372.4 ms | 1.06 | 676 / 752 ms |
| Summary | 14.1 / 14.1 ms | 34.9 / 45.1 ms | 1.29 | 181 / 198 ms |
| History | 41.9 / 42.2 ms | 90.8 / 122.1 ms | 1.34 | 324 / 272 ms |

- The execution page meets the budget; the summary and History reads do not.
- Medians and p75 are close (ratios 1.00–1.03); the conditions diverge between p90 and p97.5. The p95 rose 10.3 ms (summary) and 31.3 ms (History), 6.8 ms and 22.2 ms more than the 10 % allows. With streams, 6.2–7.5 % of reads exceed the no-stream p95, against 5 % without.
- Sensitivity, after the fact: split in time into two order-balanced halves, the ratios were 0.96, 0.80 and 0.85 in the first half and 1.20, 2.35 and 1.74 in the second. The effect is not stable across the run. The decision stands as defined.
- Every read stayed under 0.76 s on this 3-row workload; the 50-row page target is not run.
- Server threads were 7 without streams and 11 with them in the 10-pair and decision runs (7–8 and 11–12 in the 3-pair run).
- The cause is not established. One candidate is the four stream threads waking every second for the reader check; another is the harness, whose four stream readers ran as threads in the timing process. Two checks could test them without changing product code: readers in a separate process, with each timed request paired to the server's own request and SQL times through its request ID; and a test launcher that changes the check interval only in the test process, in another order-balanced run. P5.3f changes no product code, and how to proceed is the user's decision.

**Budget 18 follow-up checks (4 December, at the user's request).** Setup:
- One interleaved run of five conditions, 600 reads of each kind per condition, with the design and its reading fixed beforehand.
- Two development servers ran at once from a test launcher. Each used the same application, request handler and detector as `runserver.py`, with file logging added. They differed only in the reader-check interval set in that process: 1 s (the product's value) and 15 s.
- The conditions: no streams; four streams opened by a separate reader process; and, on the 1 s server only, four streams opened by reader threads inside the timing process, as in the decision run.
- Every read (9,000, all 200) was paired with its server's request and SQL times.
- History's workload differs from the decision run's: after f3's package runs it returned 11 rows (7,135 B) instead of 3 (2,076 B). The other two reads used the same window, which ends before those runs, and returned the same response sizes (1,893 B and 579 B).

| Read | 1 s server, separate readers | 1 s server, in-process readers | 15 s server, separate readers |
| --- | --- | --- | --- |
| Execution page | 0.94 | 0.98 | 1.00 |
| Summary | 1.02 | 0.98 | 0.65 |
| History | 1.01 | 1.31 | 1.01 |

The table gives p95 ratios against the same server with no streams.
- With separate readers no read's p95 rose by more than 10 % on either server, so the reader-check criterion was not triggered. The summary's server-side ratio on the 1 s server was 1.16, in SQL time, so a small effect inside the server is not excluded.
- By the fixed rule, check 1 (the harness) is positive: only the in-process readers gave History an excess.
  - The pairing puts that excess in History's query path: SQL p95 128 ms against 102 ms with no streams and 95 ms with separate readers.
  - The p95 of each request's end-to-end time minus its query time was 13.5 ms without streams and 13.6 ms with in-process readers.
  - The two stream conditions differ only on the client, though that could still change when requests reach the database.
  - SQL timing noise is one possible explanation, and the cause is undetermined.
- The decision run's excess was not reproduced with the streams opened from a separate process, though History's workload had grown in between. On the same server, History's p95 was 108.1 ms with separate readers and 140.6 ms with in-process readers (30.1 % apart).
- The user counted budget 18 as met on 4 December, after the first [office run](#stream-latency-runs-in-the-office-4-december-2026).

NOT RUN covers:
- real background tabs in a visible window and other browsers;
- HTTP/2 or a proxy (which change the connection limit);
- a full 50-row page, concurrent ordinary clients, and streams that carry frames during the latency runs;
- production servers.

Evidence is in `.local/reports/frontend/20261203-p53f2-capacity/`.

### P5.3f recovery and transport: 3 December 2026

Part f1, at `5f1fbd0`, in the in-app browser (Chromium):
- Overview (the group's leader) and History were open, reading the local SSISDB.
- Server: `page_probe.py`. It runs the application with the development server's request handler. Its detector read the fake catalog at the default settings: 5 s polls, 300 s lifetime, 15 s heartbeat, four streams and a 1,000-event log.
- An injected probe script pinned visibility (the pane was hidden) and logged each page's stream events and status words. From run 3 on it also logged what each tab received on the stream module's channel, so a follower's frames are seen as they arrive. The server logged every request and every chunk a stream wrote.
- A full read is Overview's executions read with a successful summary read, or History's history read. The fake catalog's changes are not in SSISDB; a refresh for a change is the first full read that starts after it and succeeds.

| Case | Result (reads Overview / History) |
| --- | --- |
| Cut before a frame's blank line | Reconnect 3.0 s later with the previous cursor; opening `changes {"ids":null}` replayed the change: 1 / 1, 7.4 / 7.2 s from the change |
| Cut after the blank line | Frame dispatched (1 / 1, 0.96 / 0.72 s); reconnect with the new cursor opened `changes {"ids":[]}`: no read |
| Generation change | Reconnect after the new detector's first poll: `resync {"reason":"cursor"}`, 1 / 1. A reconnect before that poll gets `stale` (the detector is not yet healthy), then the 30 s probe opens with a subscribe `resync`, 1 / 1 |
| Log overflow (1,100 events while disconnected) | `resync {"reason":"cursor"}`, 1 / 1 |
| `removed`, and the new execution before it | One frame each, 1 / 1 each |
| Reseed after a bad poll | The stream ended with `stale` 0.73 s after the change (0.03 s after the bad poll). The reseed followed 10 s later and the first good poll 5 s after that. The pages' 30 s timed reads succeeded 22.1 / 20.9 s after the change, and the probe 30.1 s after `stale` gave a subscribe `resync`, 1 / 1 |
| Frame during a first load (History reloaded, its first read held 8 s) | History's first read began 1 ms after it received the group's live state. The relayed change frame reached it during that read, and one more read followed at once. History had been leading, so Overview took the lead, and its new stream's `resync` arrived 7 ms into Overview's overdue 30 s read: one more read there too |
| Failed refresh (a 503) | Retrying, then the retry 31.0 s later succeeded |
| `stale` during a probe's refresh | Both refreshes completed and the pages showed Polling; the next probe 31.0 s later was Live. Overview's timed read had started 3 ms before the probe's `resync`, so one more read followed |
| Hidden-tab return | No stream while both tabs were hidden; Paused shown. On return, a new stream with a subscribe `resync`, and the other tab joined. Both tabs were hidden 12 s. When their last full reads were about 60 s old, the 30 s timer was overdue on return, so each page read twice. The `resync` came 3 ms into the return's read for History (measured); Overview's join time was not logged in that run. When they were 3 s old, each page read once, after its `resync` or the live state |
| Baseline, 20 changes | 20 frames, 20 reads per page; change to frame p95 4.76 s (max 4.80 s); change to completed refresh p95 5.06 s (Overview) and 4.82 s (History) |

Transport:
- The opening frame was written 0.2–0.6 ms after the request in nine opens; the two reconnects held on purpose took 2.0 and 5.5 s. It reached the page 5–13 ms after the page created its source (six new sources).
- Heartbeats came 15.001–15.017 s after the previous write (32). One more, the reader check's, came 20 ms after Overview hid and closed its source.
- A stream ended at 300.007 s, and the same source reconnected 1.011 s later with its cursor. It opened with `{"ids":[]}`, which triggered no read; the calibration reads that minute came from their own timers.
- Calibration reads came 5 min after each page's last full read.
- Extra reads all follow one rule: a read under way serves only frames that arrived before it began, so a `resync` arriving just after an overdue 30 s read starts (on a lead change, a probe or a return from hidden) costs one more read.
- Each stream's slot was released 0.01–0.25 s after its response closed (10 streams: lifetime, `stale`, a cut after a frame, the probe's socket shutdown, a page closing its source; samples every 250 ms). The stream cut before a blank line was logged without its close time; its slot was back 14 ms after the page saw the error.
- Reclaim after a reader stops is the P5.3c c2 measurement below.

NOT RUN covers:
- background-tab throttling in a visible window;
- SSISDB-backed polls and a running execution's detail page (f3);
- other browsers, a proxy and packet loss;
- systematic repetition (only the cases above were repeated, as noted).

Evidence is in `.local/reports/frontend/20261203-p53f1-recovery/`.

### P5.3d client stream: 3 December 2026

`web/src/change-stream.js` (the simplified client) in the in-app browser (Chromium 156), against the `runserver.py` request handler at `57fbaa0` on Windows loopback. The detector read the fake catalog: 1 s polls (so the 15 s freshness floor), 300 s lifetime, 15 s heartbeat, four streams.
- Probe pages load the module with `environment: window`, log with one clock and drive each other's visibility.
- The pane does not hide a background tab, so hides set `visibilityState` and dispatch `visibilitychange` in the page; locks, channel and streams stay the browser's own.
- Timers in the pane's background tabs sometimes fired up to 1 s late; the driver's own tab fired on time.
- "Source" is when the next leader created its `EventSource`, "frame" its first frame. Server stream counts were sampled about 300 ms after each handover.

| Budget | Result |
| --- | --- |
| 8, handshake 10 s | A stream the server never answered fell back to polling 10.011 s after its source opened when the leader was the driver's own tab, and 10.59–11.00 s in background tabs (the delay above). Followers showed polling 10.002–10.99 s after the source. HEAD answered 200 each time, and the probe 30.0–31.0 s later opened with `resync` |
| 15, probe backoff | Over six tabs the server saw one GET per probe and one HEAD per failure. Probes came 31.0 s and 61.0 s after their failures; the extra second is the background-tab delay. HEAD 200 kept the backoff, and HEAD 403 stopped probing in every tab, with no request in the next 33 s. After `stale` the leader polled at once with no HEAD and probed 31.0 s later. A page loaded after the stop probed once when it led |
| 16, leader handover | With six tabs, the next source opened 1–3 ms after each of 12 hides 1.3 s apart, with its frame within 10 ms and one server stream. After each of 10 hides 0.6 s apart it opened within 9 ms, with its frame within 52 ms and two server streams (one being reclaimed). Reloading the leader handed over 2 ms after its `pagehide` (frame 8 ms), and closing it with no `pagehide` 34 ms after the close began (frame 36 ms). Five leaders hid within 55 ms; the last one's `resync` came 36 ms after its source opened. There was no refusal or fallback, and no server stream within 2.5 s of every tab being hidden |

The first revisions found three problems: leaving a page makes its source fire `error` with `readyState` CLOSED just before `pagehide`; closed streams kept their server slots until the next heartbeat write (fixed in `57fbaa0`, superseding the 15.04 s release in budget 9 of the P5.3c receipt below); and a HEAD stop survived reloads.

Five review rounds on a revision that kept the fallback in an IndexedDB record ended without acceptance. The user then chose this simpler client with a stated limit: a handover can cost one extra probe, or one more HEAD. NOT RUN covers:
- real hidden-tab handovers in a visible window, and handovers across two windows;
- the browser's six-connection limit as the cause of a blocked handshake;
- budget 15's 120–300 s steps in a browser (Node tests cover them);
- BFCache restores;
- other browsers;
- the module in the real pages (P5.3e) and budgets 17–18 (P5.3f).

Evidence is in `.local/reports/frontend/20261203-p53d-client-stream/`.

### P5.3c detector SQL cost: 3 December 2026

Budgets 3 and 4 at `0044fa6`. The detector SQL is unchanged since P5.1b except one comment line, so that round's script was rerun unchanged against the local SSISDB. It used connection-local sources of 2,000, 20,000 and 100,000 executions, with 30 warm samples per case, and reproduced P5.1b's logical reads case for case. A follow-up on the same fixture kept every sample and added the heaviest poll the detector's state allows: 512 tracked IDs while a full 201-ID window of new executions arrives. Pages count `#ops` and `#det` only, and the time targets are compared with every sample.
- **Polls (budget 3):** an idle poll read no execution rows at any size. Every measured poll stayed under 100 ms; the slowest sample was 59 ms, and the medians were 4–22 ms. P5.1b's cases read at most 1,456 pages. The combined poll read 1,387 pages at 2,000 and 20,000 executions, but 2,059 at 100,000, 59 over the approved 2,000.
- **Seeds (budget 4):** at 100,000 a seed read 992 pages, slowest 88 ms. A seed carrying 256 unresolved gaps read 1,504 pages, 4 over the approved 1,500. Its slowest sample was 211 ms in the first run, which kept only the minimum, median and maximum, and 69 ms in the follow-up, where all 30 samples stayed under 200 ms. The budget draft had listed the same 1,504 pages as its basis.
- **Decision:** whether to raise the two page caps or to keep them and count these worst cases as over is the user's decision.
- **Soak:** the real detector ran 30 minutes against the local SSISDB (19 executions, no activity) with 5 s polls. It made one seed at start and none after, which is 2 per hour counting the start. That seed took 80 ms, and 359 polls ran with no error (median 10.7 ms, p95 20.8 ms, slowest 88.5 ms). These times cover the whole database call, including the connection, driver and cleanup. The detector was healthy from 6 s on.

NOT RUN covers a busy catalog or 100,000 real executions, reader identities, concurrent writers at volume, a longer soak or one with reseeds, and SQL timings on the real catalog. Evidence is in `.local/reports/backend/20261203-p53c3-detector-sql/`.

### P5.3c stream budgets: 3 December 2026

At `7161098` on the `runserver.py` entry (`app.run` with `StreamingRequestHandler`) over Windows loopback, with the fake detector catalog and default settings: 5 s polls, 15 s heartbeat, 300 s lifetime, four streams and a 1,000-event log. The reader cases used a 60 s lifetime. Each case ran once, and these are the server-side parts of the budgets.

| Budget | Result |
| --- | --- |
| 5, freshness 15 s | With polls failing, the first 50 ms sample that saw the detector unhealthy came 14.98 s later. An open stream got `retry: 30000` and `stale` at 15.003 s and its terminal chunk at 15.004 s |
| 6, heartbeat 15 s | Comments 15.003–15.010 s apart (no proxy) |
| 7, lifetime 300 s | A stream ended at 300.012 s with `retry: 1000` and the terminal chunk. A standalone `EventSource` in Chrome 156 reopened 1.02 s after its end and opened `changes {"ids":[]}` with its old id |
| 9, four streams | The fifth got 503 with `Retry-After: 5`, and HEAD answered 200 while all four were open. A client that closed was first seen released 15.04 s later, at the next heartbeat |
| 10, 1,000-event log | A cursor 1,100 events old opened with one `resync {"reason":"cursor"}`; that frame's id then opened `changes {"ids":[]}` |
| 12, progress 30 s | With the output cap raised so that writes block, stopped, slow (16 KiB/s) and trickling readers' writes failed 29.996–30.011 s after the handler's last completed write, by its own clock: at most 11 ms late, likely from the socket timer's granularity and thread scheduling |
| 13, reclaim 30 s | At the first sample after each teardown (samples about 0.4 s apart), slot, request thread and both connection entries were back: 0.03–0.28 s after the stream ended, and 5.08–5.17 s for a stream that completed while its reader stayed silent (the close wait, then the reset). These cases include ends by the lifetime, the output cap and `stale`. In one, a 64 KiB cap and a 16 KiB reader buffer left about 39.6 KB unsent when the terminal chunk was written, and the reset discarded them |

At every observed normal end (three, counting the c1 smoke), Chrome had closed its end before the close wait began. NOT RUN covers:
- proxy idle timeouts (budget 6), under the hosting hold;
- what other parts own: the P5.3d client in the app (budget 7); the browser's fall back to polling, and API latency with streams open (budgets 9 and 18, P5.3d and P5.3f); a page that refreshes exactly once after a `resync` (budget 10, P5.3e/f); hidden tabs and the leader;
- a reader blocked under the default output cap;
- `retry: 30000` in a browser that keeps a source open after `stale`;
- other browsers and platforms;
- SSISDB-backed polls (budgets 3–4 are c3);
- a network that drops packets;
- repeated trials.

Evidence is in `.local/reports/backend/20261203-p53c2-stream-budgets/`.

### P5.3a stream probes: 2 December 2026

These probes ran on the loopback prototype at `3c04414`: threaded Werkzeug 3.1.9 on Windows 10.0.22621, Python 3.14.10, with the fake detector catalog. For them the harness (`.local/tools/stream-prototype/`) gained a request log, a byte-counting request handler, a flood detector and an optional candidate write path. It passes its own request handler to `make_server`, so the `runserver.py` entry was not exercised.

**Browser.** The desktop Chromium pane (Chrome 156, document visible, one trial per case) ran with a 12 s lifetime and `retry: 1000`.
- Six normal ends each fired `error` with `readyState` 0, and the same `EventSource` reopened 1,005–1,019 ms later. The server log kept five of those reopens, each with `Last-Event-ID` set to the last dispatched `id` (the first two copied by hand from the console); the sixth was cleared before it was read, and its opening `changes {"ids":[]}` shows its cursor was accepted. A change injected 3 ms after an end arrived in the reopened stream's opening `changes {"ids":null}`.
- A 503 over the two-slot cap closed the source (`readyState` 2) after one request.
- With detector polls failing, the browser got 20 `stale` frames with an empty `id`: one on an open stream and 19 on reopens, 18 of them without `Last-Event-ID`. A source that had received `retry: 1000` reopened every 1.0 s, one that had not every 3.0 s (Chromium's default). Once the detector recovered, the next reopen opened with `resync`.

**Readers.** A blocking loopback writer to a reader that never read had 458,308–2,292,220 B accepted before it blocked in the retained runs: about 64 KiB in the send buffer, the rest in the reader's autotuned receive buffer. That is above the 256 KiB output cap. Unsent and queued byte figures are estimates from counters read at slightly different moments.
- With the prototype's write path, a stopped reader of 1 s heartbeats (639 B) never blocked and ended at its 20 s lifetime. A flood ended by the cap after 0.21 s without blocking. With the cap raised to 64 MiB, the blocked write kept the slot, request thread and connection 40 s past the lifetime, until the reader closed.
- After the reader closed or reset, Werkzeug did not call the response's `close()`, and the stream generator's finalization released the slot (at the next heartbeat for a closed reader).
- The candidate armed the send timeout before each chunk with what remained of 30 s since the previous chunk was written. Its request handler closed an accepted stream whose terminal chunk was not written with linger 0, before socketserver's shutdown. With continuous output it ended stopped, slow (16 KiB/s against a queue of about 3.4 MB) and trickling readers 30.01 s after their last write progress. The slot, thread and socket handle were back within 0.2 s, both connection entries were gone by the next 0.4 s sample, and the reader got a reset. A live reader still received `retry: 1000`, the terminal chunk and EOF. Per-chunk arming leaves each later write of a chunk a full remainder, so the plan arms before every write instead; these runs do not cover that difference.

**Orphans.** After a graceful close at a reader that neither read nor closed, the server's `FIN_WAIT_2` entry (nothing unsent) was first absent 114.7 s after polling began, a few seconds after its close. A `FIN_WAIT_1` entry with 65,588 B unsent against a zero window was present at every poll for 300 s. Linger 0 followed by `shutdown()` and close behaved the same; linger 0 and close without a shutdown removed both ends at once.

NOT RUN covers a write that blocks after an idle interval, a chunk whose later write blocks after an earlier one completed, a terminal chunk (written or failed) followed by the drain, a response never iterated or closed, a completed stream whose kernel still holds unsent bytes, a reader blocked under the default cap, the `runserver.py` entry, ordinary API latency with streams open, a path that drops packets, a hidden document, `retry:` before `stale` (not built), other browsers and platforms, native pages, Waitress, a proxy, HTTP/2, repeated browser trials, smaller client buffers and SSISDB-backed detector polls. Evidence is in `.local/reports/backend/20261202-p53a-probes/`.

### P5.2 stream prototype: 22 November 2026

The prototype was committed as `5a0a6a3`; its HTTP figures come from the run after the first review round (rounds 3 and 4 then corrected the send deadlines). It served `GET /api/v1/changes` on threaded Werkzeug at 127.0.0.1 over HTTP/1.1. The harness (`.local/tools/stream-prototype/`) used a synthetic detector catalog and real local SSISDB for data reads. A separate real-SSISDB detector check became healthy in 3.4 s after seed and first poll (2 s interval), opening `resync` and then `{"ids":[]}` on reconnect.

The HTTP rerun opened in p50 15 ms / p95 26 ms (60 opens). With a 2 s heartbeat and 12 s lifetime, comments arrived 2.00–2.01 s apart and the stream ended at 12.0 s with `retry: 1000`. Change to frame took p50 1,004 ms and max 1,012 ms (10 changes, 1 s polling). The Python client kept the earlier cursor across a cut before the blank line and replayed both changes. The newer cursor opened an empty batch. The ninth stream at the eight-slot cap got 503 `stream_capacity` with `Retry-After: 5`. A socket close freed a slot in 1–2 s. A client that stopped reading kept its slot until the 12 s lifetime. The HTTP evidence covers the 20-entry log overflow, removal, generation change, bad poll/reseed and admission. Unit tests cover every response-end case.

In the desktop Chromium pane (one trial per case), one tab could load a snapshot with a stream open. At six streams, a snapshot was aborted at 15 s and new-tab navigation failed. The seventh stream waited 31 s for a connection freed by a stream reaching its 120 s lifetime. Share or limit streams, or verify HTTP/2 before client integration. Automatic browser reconnection after a normal end was unobserved. NOT RUN covers Waitress, the proxy, HTTP/2, native pages, reader identities and production. Only slot counts were sampled for capacity and reclamation. Write stalls, buffered bytes, threads and sockets remain unmeasured. Evidence is in `.local/reports/backend/20261122-p52-prototype/`.

### Ordinary-sort logging lookup: 20 November 2026

For R-07, `8413d7e` aggregates system `LOGGING_LEVEL` with `COUNT_BIG(*)` and `MAX` inside the `OUTER APPLY` in `api-executions-page.sql` and `api-executions-ordered-page.sql`. This prevents duplicate execution rows. The API checks `logging_rows` for every sort, including the look-ahead. All 20 native fixture cases (ID and `created_at`, both directions, limits 1 and 2) returned the execution once with a count of two. Adapter replay gave 20 safe 500s, versus 16 pages and four 500s before.

Compared with `a700e4b`, ordered IDs matched in all 104 alternating cases across three real-catalog visibility contexts and 2,000/20,000 temporary rows. Source reads rose in 44 cases (16 real, 28 at 2,000), by up to 599 pages. At 2,000 the total rose from 18,705 to 34,071, and the folder-pattern `created_at` first page went from 41.6 to 57.7 ms. At 20,000, source reads, scans and work-table reads matched case by case. Five medians rose by more than 10 % plus 5 ms (up to 47 ms). A grouped join used more work-table reads and compile CPU and was slower overall, so it was rejected. No `RECOMPILE` was added. If reusing `.local/backend-validation/tools/measure-execution-query.py`, pin both inputs or compare common fields because its historical projection lacks `logging_rows`. NOT RUN covers actual plans and rows read (readers lack `SHOWPLAN`), 100,000 rows, an office catalog and a naturally occurring duplicate. Evidence is in `.local/reports/backend/20261120-r07-boundary/`.

### Parameter scope filter: 17 November 2026

Office F5 (`0c57c40`) binds `scope=project|package|system` to `@object_type` in the bounded key selection of `api-values-parameters-page.sql`. The ID fence, enrichment and masking are retained. Using the [scope-order walk](#parameter-scope-order-16-november-2026) at limit 5, unfiltered logical reads matched before and after. Filtered requests used at most 36 logical reads for the administrator and 330–407 against 473 for `dashboard_limited`. The native test walks each scope at limit 2 over interleaved rows and past the fence. NOT RUN covers plans and compile time, many parameters per execution and an office catalog. Evidence is in `.local/reports/backend/20261117-parameter-scope-filter/`; it holds three timing rounds for `project` and `package` but only one (`f-after-50.json`) for `system`.

### Parameter scope order: 16 November 2026

Office batch D (`e59b400`) keeps the ID fence and sensitive masking and selects the bounded keys by a two-part seek on `object_type, execution_parameter_id` before value conversion. In the local catalog (16 executions, 282 parameter rows, at most 18 per execution, already grouped in ID order), the administrator and the two reader contexts (`dashboard_reader` and `dashboard_limited` via `EXECUTE AS USER`) paged every execution to the end. Across alternating walks at limits 5 and 50, logical reads differed by at most six pages over 58 requests and timings overlapped.

All 26 native tests passed, including `test_value_queries` paging interleaved scopes at limits 2 and 3 across the scope boundary and fence. The savepoint rolls back the inserted rows but consumes their identity values. NOT RUN covers plans and compile time, a catalog with scopes interleaved by ID, hundreds of parameters per execution and an office catalog. Evidence is in `.local/reports/backend/20261116-parameter-order/`.

### Page-selection RECOMPILE removal: 15 November 2026

`6fd1b6f` removed the two page-selection `OPTION (RECOMPILE)` hints in `api-executions-ordered-page.sql` and `api-executions-sort.sql` by user decision. The [batch H receipt](#batch-h-execution-list-recompile-narrowing-14-november-2026) identifies the four remaining event-aggregation hints. The default `execution_id` path was unaffected.

With the corrected collector and the same 148-case workload as batch H, IDs, work-table reads and source scans matched in all 148. Source reads matched in 102 (10 read one page more and 36 read 8–36 fewer). On the real catalog all 30 sorted cases ran 64–166 ms faster for ordinary sorts and 98–239 ms faster for calculated sorts. Compile CPU per request fell from 199–343 to 125–265 ms. At 20,000 temporary rows the ordinary median fell from 100 to 91 ms and the calculated median rose from 157 to 171 ms. The largest slowdown was the unfiltered `package_name` second page (203 → 446 ms). Batch H's wider cached sort keys are a possible explanation. A 64-run reuse check for the fence and calculated sorts held IDs and reads.

NOT RUN covers new plans and operator rows read (readers lack `SHOWPLAN`), reuse for ordinary sorts, changes of sort on a cached batch and around the logging-level index, 100,000 rows, an office catalog and pooled connections over time. If a large catalog reproduces the slowdown, restoring the ordinary page's hint takes one line. Evidence is in `.local/reports/backend/20261115-select-hints/`.

### Calculated-sort logging lookup: 14 November 2026

`3648ad4` replaces the arbitrary duplicate pick in `api-executions-sort.sql` with grouped `MAX` and `COUNT_BIG(*)` for both system `LOGGING_LEVEL` lookups. The API rejects `logging_rows` outside 0 or 1. The logging-level sort uses a unique clustered cohort index on `execution_id`. All 51 ordered-ID comparisons with `7672278` matched for every tested shape (three real-catalog contexts and 20,000 temporary rows). The adopted shape kept source reads and scans equal and cut worktable plus temporary-table reads from 69,275 to 9,674 over 11 temporary logging-level cases. The index costs extra reads on small scopes (up to 937 → 3,093 in the fixture and 3–23 extra pages per real case).

The native duplicate test returned one row with a count of two and the larger value for all four sorts. NOT RUN covers 100,000 rows, an office catalog, plans under reader visibility and a naturally occurring duplicate. Figures use the corrected message collector. Evidence and the earlier `old-collector/` runs are in `.local/reports/backend/20261114-logging-rows/`.

### Reversed-duration sort key: 14 November 2026

`34bfe8e` makes end-before-start rows sort with the NULLs, matching their NULL `duration_seconds` and avoiding cursor-encoding failure. Compared with `a44ef35`, 30 alternating duration-sort comparisons covered both directions on real and 2,000/20,000-row temporary sources, with and without injected reversals in the fixture. Only the two unfiltered ascending pages changed IDs, as intended. Scans matched throughout and reads matched except for one case that read two pages fewer of 2,546. The old SQL failed with `Invalid database sort key` on the native fixture's two reversed rows. NOT RUN covers 100,000 rows and an office catalog. Corrected evidence is in `.local/reports/backend/20261114-reversed-duration/recount/`.

### Batch H execution-list RECOMPILE narrowing: 14 November 2026

`a44ef35` removed four of ten execution-list `RECOMPILE` hints for N-03: the upper-ID fence in `api-executions-fence.sql` and the cohort materialization and two logging-level lookups in `api-executions-sort.sql`. Batch H kept two page-selection hints after removing them increased the sort from 3 to 12 ordinary or 5 calculated `CASE` keys in the 20,000-row plans. In those single plans selection took 287–364 ms instead of 70–77 ms (ordinary) and 149 instead of 69 ms (calculated). The [15 November comparison](#page-selection-recompile-removal-15-november-2026) led to removal of those two. The four event-aggregation `RECOMPILE, FORCE ORDER` hints across all three page files remain and were not retested. This supersedes the C8.2b.3 fence note.

Compared with `c0d3dc0`, 36 real cases (19 executions, three visibility contexts) and 112 temporary cases (2,000/20,000 executions) gave equal IDs, work-table reads and source scans. Source reads matched in 141 of 148. For the administrator the real fence median fell from 115 to 3 ms and the calculated median from 578 to 466 ms. Fence compile CPU fell from 47–63 ms to 0 and calculated sorts used 19–156 ms less. At 20,000 temporary rows the calculated median went from 237 to 246 ms. The fence and calculated-sort reuse check at 20,000 held IDs and reads.

`edde28b` records the corrected-collector figures for both pinned SQL versions. The parent folder holds the first run, which double-counted some messages. NOT RUN covers reuse on real views with selective filters, pooled connections over time, 100,000 rows and an office catalog. Evidence is in `.local/reports/backend/20261114-batch-h-recompile/recount/`.

### C4 list-page estimate SQL work: 8 November 2026

UX O11 (`bf7c772`) adds opt-in list-row estimates (`API_ACTIVE_ESTIMATES_ENABLED`). One `api-executions-estimates.sql` call after page selection covers uncached active rows. It reads target IDs through the public view into a `SELECT INTO` temporary table to preserve catalog collation. The per-process cache keys by execution and start time. It avoids estimating the same running execution on every 30-second refresh. See the [contract](API_CONTRACT.md) for cache rules.

The C1/C3 fixture had 2,000/20,000/100,000 executions, the newest 200 active (110 identities), and 1/50/200 targets. Without a name or end-time index the batch reads the visible source once per estimate batch. At 100,000 it reads 100,002–100,201 source rows / 1,198–1,795 logical reads (216–624 ms warm median). The ranking sort spills once at 20,000 and 100,000 for 50 or 200 targets. At 100,000 the ranking statement dominates, with a hash join of about 95,000 successes to the page's identities and a window sort grant estimated for 3,150 rows. Every estimate matched the Python oracle. No `RECOMPILE` was added. On the 18-execution real catalog the read took a median of 32 ms. The finished list made no estimate query through Flask and a forced-active page made one, matching History, then none on the next request. Reader identity and representative volume NOT RUN. Evidence is in `.local/reports/backend/20261108-c4-list-estimates/`.

### C3 detail estimate SQL work: 8 November 2026

UX D3 (`9090b0c`) adds a detail estimate only after start and before end. `api-execution-estimate.sql` averages the exact identity's five latest visible successes ending by the target's start, as History does. On the C1 connection-local fixture at 2,000/20,000/100,000 executions, the TOP (5) reads the visible source once because no index covers names or end times. This is the only catalog-size read for detail. At 100,000 the query reads 100,001 rows / 1,203 logical reads, with warm medians of 51–69 ms and first compiles of 389–469 ms. No spill or `RECOMPILE`. Detail and list share the estimate cache. Every real-catalog estimate matched the Python oracle (12 with samples). Reader identity and representative volume NOT RUN. Evidence is in `.local/reports/backend/20261108-c3-detail-estimate/`.

### C1 package filter SQL work: 8 November 2026

UX O3 (`d4ffa47`) adds exact `package` to `/executions`, `/metrics/summary` and `/metrics/timeline`. Each of the six cohort batches gains `@package nvarchar(260)` and `(@package IS NULL OR e.package_name = @package)`, compared under the catalog collation. The 2,000/20,000/100,000-row fixture is clustered on ID, with no name or creation-time index, across 15 days and 50 packages (one on every second row, `Rare.dtsx` on 0.1 %).

| Selection | Fence rows read | ID page rows read (returned) | Summary and timeline |
| --- | --- | --- | --- |
| None | 2 | 51 | every row |
| Common package (50 %) | 3 | 101 | every row |
| Rare package (0.1 %), 100,000 | 994 | 50,001 (51) | every row |
| Absent package | every row (no page query) | — | every row |
| Rare package, narrow window, 100,000 | 994 | 99,007 (10) | every row |

The filter cannot seek, so a selective or absent package reads in descending ID order until the page fills, past the window if needed: the bound is the catalog, the same as summary and timeline already have. Ordered and calculated-sort pages read every row with or without the filter. Plans kept their shape; no `RECOMPILE` was added. On the real views list, summary and timeline agreed for every package; a changed package invalidates a cursor and a 261-unit name returns 400. Evidence: `.local/reports/backend/20261108-c1-package-filter/`. Reader identity and representative volume NOT RUN.

### P5.1b change-detection SQL work: 7 November 2026

`ecc5324` anchors the detector to operation IDs. `catalog.operations` gives the mark and each poll's window of at most 201 new IDs. The poll looks up executions per listed ID. A seed is bounded by its mark and reads committed IDs before active executions. Round 4 used connection-local sources of 2,000/20,000/100,000 executions, every third operation a deployment, the newest 256 executions active and 256 nearby gaps (fixture inputs asserted, one actual-plan diagnostic and 30 warm samples per case).

At 100,000, the seed reads 100,000 execution rows / 986 logical reads (47 ms median). Carrying 256 gaps adds 256 keyed operation lookups (54 ms median). An idle poll reads zero execution rows at every size. At 100,000, 50 tracked IDs read 50 rows / 150 logical reads, 512 tracked IDs read 256 rows / 1,454 logical reads (983 reads at 20,000), and the full 201-ID window reads 201 rows / 852 logical reads. After 10,000 deployments above the last execution, the bounded poll reads 201 operation rows / 2 logical reads and 50 execution rows / 753 logical reads.

No poll scans: the work is one keyed lookup per window or tracked ID. A plain join was cheaper on small catalogs (22 reads for 512 tracked IDs) but grew with the catalog, so the per-ID form was kept for a background poll. The seed reads every execution up to the mark once (no status index) and runs only at start, after a resync and while the state is incomplete. On the real views polls used only seeks; two concurrent-writer native tests pass, and a fixture run was reported within about a second of each change. Evidence: `.local/reports/backend/20261107-p51-change-detection/`. Reader-identity plans, representative volume and concurrent load NOT RUN.

### C8.2c local resource results: 26 October 2026

Application baseline `864ec53`, run revision `7617c84`, no source change; local administrator, sixteen executions, catalog fingerprint unchanged. Passed a scoped independent review on 26 October.

| Check | Observed result |
| --- | --- |
| Fake-driver concurrent recovery | Twelve four-request waves, 48 request IDs mixing success, timeouts, fetch failures and cancellation with retries; every cursor and connection closed, high-water 4/4, final 0/0. |
| Native WSGI and loopback HTTP | 200 schema-validated responses in each layer (twenty cases × ten, four workers), plus seven HTTP failure/recovery responses; 407 completed responses of 408 request lifetimes (one deliberate disconnect). |
| Native query ownership | 746 queries, connections and cursors opened and closed; high-water 4/4/4, final 0/0/0. |
| Timeout, error, recovery | A wait past readiness's one-second cap returns a safe 504, a deliberate SQL error a safe 500; readiness and liveness recover. |
| Driver cancellation | `cursor.cancel()` ends the server's `WAITFOR` with `HY008` and closes both owners. The application does not wire browser abort to it. |
| HTTP disconnect | SQL keeps running after the client disconnects until the query timeout ends it; then everything closes. |
| Frontend owners and packaged browser | In controlled owner tests, rapid replacement, continuation refresh, delayed replies, retry and disposal publish only the latest generation and add nothing after disposal; the packaged browser ran the same paths against explicitly synthetic responses. |
| Cleanup | Server thread, preview process and port released. |

The maximum-text Events fixture returns about 45 MB per 200-row page, 6,516 DOM elements and 21.6 million text units; switching tabs clears the text. Regression at the time: Node 415, Python 414 run / 401 pass / 13 native skipped. Evidence: `.local/backend-validation/runs/c82c-20261026-native/` and `.local/reports/backend/20261026-c82c/`. Independent reader HTTP, sustained representative load, reader SHOWPLAN, OBS-02, actual browser lifecycle, network p95 and hosting remain open.

### Review replay: 17 October 2026

At `9bd7a9c` (baseline `36b48f8`), the full suite (341 tests) and combined native replay pass (1,249 assertions, 118 schema responses, 171 queries over 14 operations). The responses were 82 successes, 12 capability denials, 3 cursor-policy failures, 20 hidden or absent results and one deliberate timeout, after which readiness recovered. Eight native logging-conversion cases pass and 51 retained plans keep ordinary pages at 51/201 candidates. In-process WSGI used SQL impersonation for the administrator, normal and restricted contexts. Evidence is in `.local/backend-validation/runs/c8-acceptance-20261017T010821473592Z/` and `.local/reports/reviews/20261017-stage-c/`.

### SQL remedies replay: 17 October 2026

After C8.2b.3 (`ce8d04e`), 341 database-free tests and three native SQL tests pass. The combined replay passed with the [earlier run's](#review-replay-17-october-2026) counts, status split and impersonation scope. Evidence is in `.local/backend-validation/runs/c8-acceptance-20261017T103153811074Z/` and `.local/reports/backend/20261017-sql-remedies/`.

### Retained evidence

Dated milestone results, not reruns. Raw records stay under `.local/backend-validation/`.

| Milestone | Evidence retained / design consequence |
| --- | --- |
| C1a | OpenAPI 3.1.1 / JSON Schema 2020-12, 14 operations, schemas, examples and invalid-instance checks |
| C1b | Native exact datetimeoffset conversion, including adjacent 100-ns instants and extreme offsets |
| C1c | Native readiness timeout/recovery and missing-driver handling |
| C2/C3 performance review | Event work 32,112 → 2,007 rows read; ordinary 20,000-row pages materialize at most 201 candidates |
| C3b/C3c | Independent summary and IANA/DST timeline comparisons; grouped output bounds do not bound cohort scans |
| C4a | One conditional event aggregation replaces repeated category queries |
| C4b/C4c | Native observation paging, repeated/parallel/ambiguous child fixtures; metadata selected after bounded candidates |
| C5 | Unicode search, NULL IDs, fixed SQL fragments and safe text prefixes; real Scale Out separate |
| C6 | Section IDs, canaries, SQL plus serializer redaction and typed display values |
| C7a/C7b | Exact identities, both directions, status scope, guarded logging conversion; prior-success oracle and exact estimates |
| C8.1 | 16 October combined replay: 1,249 assertions / 118 responses / 171 queries |
| C8.2a | Explicit NULL binding: 300 identical typed-result comparisons; query-only medians such as 3,967 → 523 ms (execution page), not an HTTP speedup claim |

### C8.2b.1 retained baseline

16 October 2026, revision `9bd7a9c`, CPython 3.14.8, pyodbc 5.3.0, ODBC Driver 17.10, SQL Server 16.0; configured administrator; 16 executions, 2,009 events, 242 parameters. After forty warmups, 2,000 schema-validated responses (100 per case, twenty cases, all fourteen operations) passed with stable data and closed resources. Handler milliseconds, median / p95:

| Case | Median / p95 ms | Case | Median / p95 ms |
| --- | --- | --- | --- |
| meta | 0.5 / 1.2 | detail | 20 / 638 |
| ready | 4 / 77 | executables | 41 / 371 |
| executions (four sorts) | 719–762 / 1,064–1,092 | children | 150 / 919 |
| folders / projects | 19 / 874, 12 / 851 | events first / next | 259 / 570, 254 / 605 |
| summary / timeline | 4 / 134, 21 / 231 | parameters / overrides | 50 / 395, 48 / 395 |
| history | 77 / 291 | empty executions | 126 / 240 |

The one-second full-page target is not passed: four execution p95s exceed it with only sixteen rows, almost all of it in SQL execute (683–699 ms median) rather than connection acquisition (1–4 ms). Plan diagnostics showed recurring compilation of the fence and page statements (hundreds of milliseconds per diagnostic), ordinary pages reading every parameter row for logging enrichment, and event pages reading 4,018 message rows for 50 returned; C8.2b.3 acted on these. Seventy fresh-client first requests (five for each of the 14 operations) passed; the five for ID executions took 717–909 ms. Evidence: `.local/backend-validation/runs/c82b1-*`.

### C8.2b.2a retained execution-cardinality results

17 October 2026, revision `9bd7a9c`: 20,000 matching temporary executions with 99,998 events and 38,182 parameters. 153 schema responses (all twelve sorts, both directions, first, deep and NULL-block pages) and 1,700 native SQL samples pass with oracle-equal DTOs. Native SQL p95: ordinary sorts 303–584 ms; calculated sorts 4,716–5,905 ms (maximum 10,815 ms). Bodies are about 104 KB at 50 rows and 410 KB at 200. Pages materialize at most 51/201 candidates; calculated sorts carry the whole cohort, and their temporary work (12,774 and 36,595 logical reads for duration and errors at 200 rows, against 4,142 for created time) must stay visible in comparisons. Several diagnostics spilled sorts. Through public views, a restricted reader seeing 2 rows read 16,557 pages with 3,436 scans against 368 pages and 21 scans for the 16-row administrator scope; both existing readers lack SHOWPLAN. C8.2b.3 addressed this. Evidence: `.local/backend-validation/runs/c82b2a-*`.

### C8.2b.3 execution query remedies

17 October 2026, compared with SQL at `36b48f8`; API shapes, cursor keys, visibility and limits unchanged.

- Calculated sorts materialize only IDs, exact numeric keys and reusable counts; public metadata is fetched after paging.
- ID pages use fixed ascending/descending ranges with cached selection; ordinary logging enrichment no longer recompiles and guards same-named non-system parameters.
- Isolated event aggregation uses `RECOMPILE, FORCE ORDER`, avoiding public-view permission expansion before the selected IDs. A fully cached aggregation and blanket hash or loop hints were measured and rejected; some made restricted-reader work much worse.

Eighty paired native cases (65 temporary-source, 15 real-catalog in three visibility contexts) matched rows and cursor keys exactly, and 254 page/count insert checks stayed at or below 201 rows. Actual plans cover the temporary sources and the administrator only; the readers have IO and TIME.

| Workload, 201 candidates | Total logical reads, before → after | Source logical reads |
| --- | ---: | ---: |
| 20,000 rows, duration | 12,766 → 5,193 | 4,229 → 4,688 |
| 20,000 rows, errors | 36,586 → 25,293 | 4,229 → 4,688 |
| Current catalog, administrator ID (16 rows) | 483 → 395 | 368 → 232 |
| Restricted reader, ID (2 rows) | 17,958 → 517 | 16,557 → 510 |
| Restricted reader, duration/errors (2 rows) | 18,042 / 18,041 → 767 | 16,633 → 752 |

Warm SQL medians on the temporary source: duration 648 → 273 ms, errors 1,259 → 622 ms; ID and created time did not improve (131 → 137 ms, 247 → 265 ms), and the explicit ID-page insert adds 234 bounded temporary reads at 201 rows (total 834 → 1,068), an accepted cost. On the real catalog the ID page and restricted reader improved (ID 490 → 291 ms administrator, 735 → 304 ms restricted), while small calculated pages became slower for the administrator (duration 448 → 727 ms) because of the extra metadata read and compilation; the large-cohort and reader reductions were kept over a second small-cohort implementation. Evidence: `.local/reports/backend/20261017-sql-remedies/`.

### C8.2b.2b observation and text results

18 October 2026, baseline `ac9663b`, no source change. 67 native WSGI responses passed complete DTO comparison across executables, children, events, parameters and overrides, including deep and NULL-time continuations, maximal paths, ambiguous child ends, full-source Unicode search and redaction (redacted values are NULL before the driver boundary). With maximal text a 200-row page can reach 43,238,902 bytes (events), 28.8 MB (executables) or 15.7 MB (children); the row cap does not bound transfer size.

Warm native SQL at 20,000 sources, median / p95 ms: executables first 200 422 / 596, children first 200 1,391 / 1,754, events first 50 12 / 83, events full-source search with maximal text 1,215 / 2,723, parameters 51 / 92. Children cost the same at 50 and 200 rows because pairing read the key's whole history: from 2,000 to 20,000 starts, event rows read grew from 20,648 to 121,810 for the same 201 candidates. That was fixed in C8.2b.2b.R1. The two existing readers were checked by session impersonation through public views (IO only, no SHOWPLAN) on their small visible pages; that is not independent sign-in or a populated reader workload. Evidence: `.local/reports/backend/20261018-c82b2b/` and the hash-checked archive `.local/backend-validation/archive/c82b2b-20261018.zip`.

### C8.2b.2b.R1 child-pairing results

24 October 2026, committed as `1699821` after Codex accepted it with native verification. Only the pairing in `api-children-page.sql` changed: each start reads its adjacent keyed start or post, with a bounded window at the edges of the page and one shared doubling walk for keys still unsettled. DTOs are identical for all 12 cases at 2,000, 20,000 and 50,000 starts and for 128 real-catalog cursor chains; six wrong SQL variants fail the new native test.

| Page, first 200 | Pairing rows read, base 2k / 20k / 50k | Candidate | Warm median ms at 50k, base → candidate |
| --- | ---: | ---: | ---: |
| ID ascending | 6,884 / 60,705 / 150,408 | 2,788 at every size | 3,803 → 210 |
| ID descending | 6,884 / 60,705 / 150,408 | 3,156 / 43,166 / 3,156 | 3,921 → 323 |
| Maximal path | 6,882 / 60,703 / 150,406 | 930 at every size | 926 → 572 |

The base samples at 50,000 overlapped other local probe work and are indicative only. Pairing work no longer depends on how often a key repeats. The exception is a start with no post, where proving no later end exists reads the execution's remaining events once (20,004 at 20,000 starts). Base plans spilled; the candidate's did not. Selection still scans the temporary heap at every size, which SSISDB's indexes may not; on the 16-execution catalog the busiest page reads 993 pages instead of 351, a fixed overhead. The selection plan on a representative catalog under reader visibility remains to be checked (reader SHOWPLAN NOT RUN). Evidence: `.local/reports/backend/20261024-c82b2b-r1/`.

### C8.2b.2c aggregate and history results

24 October 2026, committed as `1699821` after Codex accepted it with native verification. Only `api-history-page.sql` changed: before materializing prior successes it reads the end time of the sixth latest success ending by the page's earliest start, and materializes only successes ending at or after that floor. Every estimate equals the Python oracle at 2,000, 20,000 and 100,000 executions in all 14 cases; summaries and all 1,000 hour buckets in three time zones match; 44 real-catalog history chains are identical.

| History page at 100,000 | Source rows read, base → candidate | Prior successes materialized | Warm median ms |
| --- | ---: | ---: | ---: |
| Descending 200 | 104,202 → 204,202 | 62,674 → 2,509 | 365 → 252 |
| Descending 50 | 101,052 → 201,052 | 62,674 → 632 | 330 → 191 |
| Ascending 200 | 104,205 → 204,205 | 2,494 → 2,494 | 65 → 66 |

Materialization no longer grows with package history; the cost is a second pass over the cohort, so source rows read roughly double. Summaries and timelines read the cohort once (inherent without a creation-time index); a 1,000-hour timeline over 100,000 executions costs about 0.7 s of SQL, linear in the cohort, and stays an input to the render and network budget. Evidence: `.local/reports/backend/20261024-c82b2c/`. Reader SHOWPLAN, independent reader HTTP, sustained resources and real active or Scale Out data keep their gates.
