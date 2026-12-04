# Implementation progress

Updated 4 December 2026. Development base: `dev-next`. [Roadmap](roadmap.md) owns scope and priorities; [the plan](MODERNIZATION_PLAN.md) owns architecture. This file owns current status, the work queue and open acceptance gates. Completed work is kept as short receipts. The full implementation journals are in Git: through 1 December 2026 at `42ace55` (`git show 42ace55:docs/PROGRESS.md`), through 15 November 2026 at `6180174` (`git show 6180174:docs/PROGRESS.md`), through 25 October at `864ec53`, and before the 17 October consolidation at `36b48f8`.

## Current status

| Area | Status |
| --- | --- |
| Backend foundation and read-only API | Implemented locally: 14 Stage C GET operations plus the G02 server-label GET and the F2 package list (16 total), 12 execution sorts, an exact package filter and opt-in active-run estimates. Stage C remains open for reader and representative-environment acceptance. |
| Native overview and execution workflows | P4.1a–P4.7c complete locally, with the later UX review batches. This does not approve legacy retirement or a homepage switch. |
| Reviews | Backend, frontend and UX reviews are accepted ([accepted reviews](#accepted-reviews)). Most findings of the two full-project reviews of `72e673a` are fixed and committed; the open ones are in [their disposition table](#full-project-reviews). |
| Legacy replacement | G01 independent exact/LIKE history, G02 operational labels and G05 prefix-safe legacy links are complete locally; the task 3 scoped integration review is accepted. [Scope and limits](FRONTEND_PARITY.md#task-3-scoped-integration-review-27-october-2026). |
| Live updates | The P5.1 local change detector was committed on 7 November with a native integration run. The [P5.2 decision record](MODERNIZATION_PLAN.md#production-live-updates) was revised on 20 November. The user-approved, default-off loopback stream prototype was measured on the development server on 22 November (Next action 32). The user decided tab sharing, anonymous frames and the stream budgets on 2 December. Native client integration (Next action 46, P5.3) is implemented and measured on the development server: the browser and reader probes (P5.3a) on 2 December, the contract, server, client stream module (P5.3b–d) and the three screens (P5.3e) on 3 December, and the budgets (P5.3f) on 3–4 December. The user counted budget 18 as met after an office run on 4 December; the page caps of budgets 3 and 4 await the user's decision. Production hosting remains pending. |
| Environment and hosting | Unavailable-environment acceptance stays parked under the 18 October instruction; hosting and production streams stay deferred under the 15 October instruction. Local checks do not close these gates. |

**Verification at `42ace55` (committed 1 December, native run 2 December 2026):** the production build passes; 679 Node tests pass; Python discovery runs 582 tests, including the 32 opt-in native SQL tests, all passing against the local SSISDB (`.local/reports/tests/20261202-native-42ace55/python-native.txt`). Packaged gzip-9 initial loads are 37,220 (Overview), 40,988 (execution detail) and 33,081 (History) of 65,536 bytes; all files 61,704 and authored JS+CSS 316,236 bytes are reported only ([roadmap budgets](roadmap.md#acceptance-budgets)). This is local evidence, not reader, latency or production acceptance.

## Next actions

- [ ] **47. SQL performance pass, started 4 December (open items 1–2 below).** The study is done locally and Codex gpt-6.2-sol accepted its plan with changes ([record](API_ACCEPTANCE.md#event-count-sql-study-4-december-2026)). The warning/error count scans `internal.event_messages` from its start once per page row, so the page's cost follows the catalog's whole message volume; each request also compiles about 160–330 ms. A pre-created count table and `FORCE ORDER, LOOP JOIN` without `RECOMPILE` held a fixed 51-row page at 54–442 ms where the shipped SQL took 1.2–16.9 s.

  | Step | Done when |
  | --- | --- |
  | 1. Office probe | A read-only tool under `tools/` replays the default Overview page and one History scope with the dashboard's configuration: connection, execute, fetch and cleanup per call; per-statement compile, CPU, elapsed and reads; the identity's role flags, engine and compatibility level, and the page's message-count distribution. It pilots five paced A/B pairs against the candidate files before any longer run, checks row equality, and its output names no package, folder, project or server. Plans only as allowlisted operator metrics where SHOWPLAN is allowed. |
  | 2. Plan reuse | Locally, a plan compiled on a small catalog is compared with a fresh one as messages grow in steps around the statistics thresholds, for the administrator and the per-grant reader. |
  | 3. Default page | If the office confirms the count statement, `api-executions-page.sql` changes first, with native tests, the local A/B and the office 50-row HTTP p95 under 1 s. |
  | 4. Other paths | The ordered page, calculated-sort page counts and exact and pattern History, each on its own reads, timing and cursor results; then the cohort-wide warning/error sorts; detail counts as a regression check. |

  **Branch trial instead of the probe (the user, 4 December).** The user asked for a branch with the fix rather than a dedicated tool, to merge if the office run goes well and to drop otherwise. Branch `sql-perf-event-counts` (from `d77a744`, not merged) changes the five page-bounded count statements (the ID page, the ordered page, the calculated sorts' page counts, exact and pattern History): a pre-created count table and `OPTION (FORCE ORDER, LOOP JOIN)`, with `RECOMPILE` removed from the three execution statements. The cohort-wide warning/error count is unchanged.
  - Validation: Python 623 tests including the 32 native SQL tests against the local SSISDB; the real-catalog API diagnostic passed.
  - Local A/B against the `dev-next` SQL on a rolled-back fixture (300 older executions and 150 in the window, 200 messages each): every compared page equal. Medians: ID page 3,794 → 77 ms (administrator) and 9,598 → 286 ms (per-grant reader); the four other execution sorts 2.0–3.8 s → 81–121 ms and 8.3–9.4 s → 198–535 ms; History 101 → 67 ms and 594 → 424 ms, pattern History 163 → 69 ms and 693 → 340 ms. History's candidate read more event pages on this fixture (18,987 against 5,164) yet ran faster.
  - Codex gpt-6.2-sol accepted it for the office trial with changes (`.local/reports/reviews/20261204-sql-perf-branch-sol/`); the Progress note and qualified SQL comments are applied. Evidence: `.local/reports/backend/20261204-sql-perf/branch/`.
  - **Office check:** `python -B tools/stream_latency.py --config <office config> --days 360` from the branch, with `API_MAX_RANGE_HOURS` at least 8,640, compared with the second office run (execution page p95 1,364 / 1,354 ms). Merge when a valid run returns 50 rows every time, the execution page's p95 is under 1 s in both conditions and every ratio is at most 1.10, and the screens agree (default and other sorts, continuation pages, exact and multi-package pattern History). If only History regresses, drop its two files and rerun.
  - **Office run, 4 December: met.** At `6488aa5` with `--days 360` (same window and 136 executions as the second office run), the 50-row execution page's p95 fell from 1,364 to 166 ms without streams and from 1,354 to 167 ms with them, and History's from 113 to 84 ms; ratios 0.993–1.007 ([record](API_ACCEPTANCE.md#event-count-sql-study-4-december-2026)). The user merged the branch into `dev-next` the same day (fast-forward to `9eceb74`). Still open: the screen checks above, then steps 2 and 4 (plan reuse around the statistics thresholds; the cohort-wide warning/error sorts and detail counts).

- [ ] **46. Phase 5: live updates on the development server (P5.3), planned 2 December.** Scope:
  - the roadmap's Phase 5 row and [the P5.2 record](MODERNIZATION_PLAN.md#production-live-updates), with the approved budgets (numbered as in that table);
  - frames stay anonymous;
  - production streams, the proxy and capacity stay under the hosting hold, and `wsgi.py` never serves the stream.

  Work through the parts in order. Each one records its evidence, validation counts and review here before the next one widens the scope.

  | Part | Done when |
  | --- | --- |
  | P5.3a — browser probes | Before the client design, on the loopback prototype:<br>• a 200 stream that ends at its lifetime makes the same `EventSource` reconnect with its last event ID (plan item 7);<br>• slow and stopped readers produce back-pressure, end by the 30 s progress deadline, and are back at baseline within 30 s (slot, thread, socket and buffered bytes; budgets 12–13).<br>Findings that change the lifetime and `retry` design or the server's write path go back into the plan first. |
  | P5.3b — contract | Before implementation (plan item 4):<br>• [the API contract](API_CONTRACT.md) and `openapi.yaml` describe `GET /api/v1/changes`: frames, errors before any frame, a separate 503 capacity code, `Cache-Control` and the request ID, admission;<br>• `/meta` reports the stream flag, which changes the capabilities schema;<br>• the contract tests are updated. |
  | P5.3c — server | The prototype meets plan items 1–6:<br>• detector health, with the 15 s freshness bound published under the condition lock;<br>• `stop()` wakes readers;<br>• exactly one slot release for each way a response ends, including a response whose `close()` Werkzeug skips;<br>• item 3's development-server write path in the request handler: a per-write send timeout from the progress deadline, no post-response drain for the stream, a bounded close wait after a complete stream and then a reset of every ended stream, and the slot held until that teardown, with the tests item 3 lists;<br>• `retry:` 30 s before `stale`;<br>• the stream refuses `Sec-Fetch-Site: none`;<br>• the flag requires `CHANGE_DETECTION_ENABLED`.<br>Validation: Python tests, including native tests against local SSISDB, and measurements against budgets 3–7, 9, 10, 12 and 13. |
  | P5.3d — client stream module | One stream per sharing group (browser, origin, application base):<br>• a `Web Locks` leader and a `BroadcastChannel` relay, with connection state reaching every tab;<br>• the 10 s handshake timeout, then fallback polling;<br>• at most one probe per group on the 30–300 s backoff, and the `HEAD` 401/403 stop;<br>• no stream while every tab is hidden, and a fresh `resync` on handover and on a tab's return;<br>• without a secure context, each tab polls.<br>Validation: Node tests, and budgets 8, 15 and 16. |
  | P5.3e — refresh owners | Overview, detail and History treat a frame as a request for their existing in-place refresh (plan item 7):<br>• one pending flag and at most one coalesced refetch, with success reported explicitly;<br>• the pause, visibility and terminal-detail rules still apply;<br>• the 5-minute calibration (budget 14), while active rows keep today's timed refresh;<br>• visible connection state on each page.<br>Validation: Node tests and in-app browser checks. |
  | P5.3f — measurement and acceptance | The plan's recovery, capacity (1, 6 and 7 tabs; streams opening before and after the snapshot reads) and transport cases, measured against budgets 1–2 and 17–18.<br>Each page stays within its 64 KiB packaged initial load (now 37,220 / 40,988 / 33,081 B), and the increase is recorded.<br>Evidence goes under `.local/reports/`, followed by a review. |

  Progress:
  - **P5.3a, 2 December: measured locally.**
    - Chromium 156 reconnected the same `EventSource` about 1 s after each normal end, with its last event ID. A 503 closed the source for good. After `stale` the source kept reopening every 1–3 s, mostly without a cursor.
    - On threaded Werkzeug a stopped reader of 1 s heartbeats never blocked a write and held its slot until the lifetime. A blocked write (a flood with the cap raised) outlived the lifetime by 40 s. After a reader closed or reset, Werkzeug skipped the response's `close()`, and the generator's finalization released the slot.
    - A harness candidate (a per-chunk send timeout from the progress deadline, and the request handler's abortive close of an accepted stream without its terminal chunk) ended stopped, slow and trickling readers with continuous output 30.01 s after their last write progress. Slot, thread and socket handle were back within 0.2 s and both connection entries gone by the next sample. After review the plan arms the timeout before every write instead; budgets 12 and 13 are accepted only with P5.3c's tests of the edge cases item 3 lists.
    - These findings went back into [the plan](MODERNIZATION_PLAN.md#production-live-updates) as `retry:` before `stale` (item 1) and the development-server write path (item 3), and into the P5.3c row.
    - Asked of the user: which resources budget 13 counts. Either the process's slot, thread, socket handle and unsent bytes, or also kernel entries with nothing unsent: the `FIN_WAIT_2` entry (first absent 114.7 s after polling began) that a completed response leaves when its reader stops without closing, and ordinary `TIME_WAIT`. Unsent bytes, such as those a `FIN_WAIT_1` entry kept for 300 s, count either way. P5.3c resets every ended stream after a bounded close wait, and c2 found no such entry left, so the question no longer arises for the server.
    - No tracked code changed; docs check passes. [Receipt](API_ACCEPTANCE.md#p53a-stream-probes-2-december-2026), evidence `.local/reports/backend/20261202-p53a-probes/`.
    - Codex gpt-6.2-sol at max effort accepted in round 4 (`.local/reports/reviews/20261202-p53a-sol/`). Round 1 asked for per-write deadlines, handler-owned teardown, a probe wrapper that did not mask the release path, tighter sampling and corrected counts. Round 2 asked for one absolute deadline, a bounded drain, a fallback release and unsent bytes in budget 13. Round 3 asked for no drain after a written terminal chunk.

  - **P5.3b, 3 December: contract.**
    - [The API contract](API_CONTRACT.md#change-stream) and `openapi.yaml` now describe `GET /api/v1/changes`: availability, admission, the errors sent before any frame (including 503 `stream_capacity` with `Retry-After`), the 200 headers, the frame table, `retry` before an end and before `stale`, cursors and slow readers. `x-events` on the operation maps the frames to `ChangeStreamResync`, `ChangeStreamChanges` and `ChangeStreamStale`; `ChangeCursor` describes frame IDs. The operation stays `planned` until P5.3c.
    - `/meta` reports `capabilities.change_stream`, true only where the process serves the stream (`enable_stream()` on the development entry point), and the capabilities schema requires it. Installation's setting row points to the contract.
    - Contract tests parse the three stream examples and check each one's exact block order, frames, cursors and final blank line. The frame schemas reject IDs, reasons, cursors and shapes outside the contract. Tests check the flag with the stream off, configured but not served, served, and under the real `dashboard/wsgi.py` entry. `enable_stream()` now registers the route before it sets the flag. The browser examples copy was regenerated.
    - Validation: Python 585 (32 native skipped; no SQL changed), Node 679, docs check.
    - Codex gpt-6.2-sol at max effort accepted in round 3 (`.local/reports/reviews/20261203-p53b-sol/`). Round 1 asked for the full opening-frame rule, the client handoff, the admission order, exact example order, cursor schema fixes and a WSGI-entry check. Round 2 asked for the same corrections inside OpenAPI, `stale` after a detector restart and a check against repeated `data:` lines.

  - **P5.3c, 3 December: server, in three submilestones.**
    - **c1, server code (this entry):** `dashboard/stream.py` sends `retry: 30000` before `stale` (counted in the output reserve). `StreamingRequestHandler`, which `runserver.py` passes to `app.run` when the stream is enabled, owns an accepted stream's write path:
      - The view attaches the stream only once its 200 response exists.
      - Every write gets what remains of 30 s since the last completed write, and a spent deadline ends the stream unwritten; the heartbeat must now be 1–29 s.
      - Werkzeug's post-response drain reads as ended, and a stream request ends the connection's request loop.
      - A complete stream gives the reader up to 5 s, within 30 s of the stream's end, to close its end. Every ended stream is then reset (linger 0, before socketserver's shutdown).
      - The handler holds the slot until that teardown and releases it.

      Plan items 1–2 (health with the 15 s freshness bound under the condition lock, `stop()` waking readers), the refusal of `Sec-Fetch-Site: none` and the flag's dependency were already in place and tested.
      - Tests (`tests/test_stream.py`):
        - the deadline arithmetic with a fake clock: a write after an idle interval, a chunk whose second write blocks, a spent deadline, a failed terminal chunk;
        - the drain and the heartbeat bound;
        - teardown on stand-ins: no terminal chunk or never iterated, a reader that closes, stays silent or resets, and the reclaim bound on the close wait;
        - a loopback server with a 1 s deadline, 16 KiB buffers and teardown observed at `shutdown_request()`: a flooded reader that stops is reset with no close wait; a reader that closes after a complete stream is seen closing and the one that does not is reset after the wait; the cap counts a connection in its close wait; a failing opening read reaches the client as a 500; a stream dropped before its first write still ends its request loop.

        Removing any of those behaviours fails the tests.
      - Validation: Python 598, including the 32 native tests against the local SSISDB, all passing; docs check.
      - Codex gpt-6.2-sol at max effort accepted in round 2 (`.local/reports/reviews/20261203-p53c1-sol/`). Round 1 found a half-closed reader leaving unsent bytes after a graceful close, a failing opening read turned into a reset, a spent deadline that a write could renew, a request loop left waiting, a close wait that could pass the reclaim deadline and a cap that did not count it. A Chromium 156 smoke on the first revision saw the browser close its end at both normal ends before the wait began.
    - **c2, stream measurements:** the server-side parts of budgets 5–7, 9, 10, 12 and 13 met on the `runserver.py` entry over Windows loopback ([receipt](API_ACCEPTANCE.md#p53c-stream-budgets-3-december-2026)):
      - freshness 14.98 s; heartbeats 15.0 s apart;
      - the 300 s end with `retry: 1000`, and a standalone Chrome `EventSource` reconnecting with its old id after 1.02 s;
      - 503 for a fifth stream; one `resync` for a cursor past the 1,000-event log;
      - blocked writes ending 29.996–30.011 s after the handler's last completed write;
      - slot, thread and connection entries back 0.03–0.28 s after a stream's end, or 5.08–5.17 s with the close wait, including a stream that completed with unsent bytes.

      The parts owned by the client and the pages stay with P5.3d–f; the proxy's idle timeout (budget 6) stays NOT RUN under the hosting hold. Codex gpt-6.2-sol at max effort accepted in round 3 (`.local/reports/reviews/20261203-p53c2-sol/`). Round 1 asked for the case of a terminal chunk written with unsent bytes, for reclaim timed from all resources at once, and for the budgets' scope. Round 2 asked to leave the proxy check under the hosting hold. `config.py`'s comment now gives the 1–29 s heartbeat. Evidence: `.local/reports/backend/20261203-p53c2-stream-budgets/`.
    - **c3, detector SQL cost:** the detector SQL is unchanged since P5.1b, and its measurement rerun at `0044fa6` against the local SSISDB reproduced that round's logical reads ([receipt](API_ACCEPTANCE.md#p53c-detector-sql-cost-3-december-2026)).
      - Every poll sample stayed under 100 ms, and an idle poll reads no execution rows. Budget 3's pages hold except at the heaviest poll the state allows (512 tracked IDs plus a full window of new executions), which reads 2,059 pages at 100,000 executions (1,387 at 20,000).
      - A plain seed at 100,000 is within budget 4 (992 pages). A seed carrying 256 gaps reads 1,504 pages; its slowest sample was 211 ms in one run and 69 ms in a follow-up that kept all 30 samples.
      - A 30-minute soak made one seed at start and 359 polls with no error.
      - Open for the user: raise the page caps of budgets 3 (2,000) and 4 (1,500), or keep them and count those worst cases as over. The draft had set budget 4's cap below the 1,504 pages it listed for the carried-gap seed.

      Evidence: `.local/reports/backend/20261203-p53c3-detector-sql/`. Codex gpt-6.2-sol at max effort accepted in round 2 (`.local/reports/reviews/20261203-p53c3-sol/`); round 1 asked for the combined poll and a per-sample reading of the time targets. With c3 recorded, P5.3c is complete apart from those decisions.

  - **P5.3d, 3 December: server part, committed apart from the client.**
    - `dashboard/stream.py` ([plan](MODERNIZATION_PLAN.md#production-live-updates) item 3 and the server cap; [the API contract](API_CONTRACT.md#change-stream)):
      - a waiting stream waits at most 1 s at a time and peeks its socket between waits, without blocking or consuming;
      - a reset ends it with no further write, terminal chunk included, so the handler resets at once with no close wait;
      - an end of file gets one heartbeat and a re-check 0.1 s later: a closed reader answers with a reset, and a half-closed one reads on (a later close is found at the next heartbeat);
      - on the development server a GET over the cap waits up to 2 s for a slot, holding its thread.

      The P5.3d browser probe found the gap: a closed stream kept its slot until the next heartbeat write (up to 15 s), so a fifth leader handover within 15 s got 503 from the cap of 4. With the check, a burst of five handovers within 32 ms waited 358 ms for a slot and none was refused.
    - Tests (`tests/test_stream.py`, 43):
      - sliced waits and the end-of-file heartbeat in the frame table;
      - the port's non-blocking peek, which restores the writer's timeout;
      - the slot wait;
      - on loopback: a reader that closes (no terminal chunk, no close wait), a reader that half-closes and keeps its stream, and six handovers within the cap of four.
    - Validation: Python 605, including the 32 native tests against the local SSISDB, all passing; docs check.
    - Codex gpt-6.2-sol at max effort reviewed it with the client in P5.3d rounds 1–5 (`.local/reports/reviews/20261203-p53d-sol/`). Round 1 asked for the non-blocking peek, the half-close handling, no terminal chunk after a reset and the slot wait. Rounds 2–5 found nothing further in the server part. The user approved committing it apart from the client, whose review continues.

  - **P5.3d, 3 December: client stream module.**
    - `web/src/change-stream.js` keeps one stream per sharing group (browser, origin, application base). The [plan](MODERNIZATION_PLAN.md#production-live-updates) records the design under tab sharing:
      - the visible tab that holds the group's `Web Lock` leads and alone opens the `EventSource`, runs the 10 s handshake timeout, probes on the 30–300 s backoff and sends `HEAD`;
      - it relays its state and each refresh frame over a `BroadcastChannel`;
      - each term as leader holds a second lock named for that term, and the other tabs follow a message only if that lock is still held when their check answers, unless they took the group lock or their visibility changed meanwhile;
      - a source that cannot be created counts as a closed connection, and a takeover that fails anyway releases both locks and retries after 30 s;
      - hidden tabs withdraw from the lock, so no stream runs while every tab is hidden, and a tab that joins a live group or returns to it gets its own `resync`;
      - each frame carries a token (connection, errors, join), and a tab leaves polling only after confirming a successful refresh begun with it;
      - a new leader keeps the backoff and a stop it heard, and a page loaded after a stop probes once;
      - without a secure context each tab polls.

      Pages do not use it yet (P5.3e). The `/meta` check now requires `capabilities.change_stream`.
    - Stated limit, decided by the user: the fallback passes to the next leader only as far as it heard it. A leader that ends before relaying its state can cost one extra probe, and a stop it had not relayed one more `HEAD`. An earlier revision made this exact with an IndexedDB record; five Codex rounds kept finding races in it.
    - Findings from the in-app browser probe that shaped the design:
      - leaving a page fires `error` on its source just before `pagehide`, so a closed source fails only after 1 s;
      - closed streams kept their server slots, fixed by the server part;
      - a `HEAD` stop survived reloads.
    - Measured in Chromium 156 with six tabs ([receipt](API_ACCEPTANCE.md#p53d-client-stream-3-december-2026)):
      - budget 8: polling 10.011 s after an unanswered stream request in the driver's own tab; background tabs of the pane fired up to 1 s late;
      - budget 15: one probe per group at 30 and 60 s, and a 403 stop that held;
      - budget 16: the next stream within 3 ms of a hide, one server stream (two while one is reclaimed), none while every tab was hidden, and a burst of five handovers with no refusal.
    - Tests: `web/tests/change-stream.test.js`, 54 tests with in-memory Web Locks (including `query()` and held checks or grants), channel, `EventSource`, fetch and page clock. They cover budgets 8, 15 and 16, handover, leader-lock checks against late messages, page callback errors, failed takeovers, fallback, coverage and the stated limit. Removing any of 49 behaviours fails the run.
    - Validation: Node 735; Python 605, including the 32 native tests against the local SSISDB (at `57fbaa0`); build; docs check. Evidence: `.local/reports/frontend/20261203-p53d-client-stream/`.
    - Codex gpt-6.2-sol at max effort (`.local/reports/reviews/20261203-p53d-sol/`):
      - rounds 1–5 reviewed the IndexedDB revisions, and round 5 still requested changes;
      - the user then approved committing the server part (`57fbaa0`), the simpler client with the stated limit, and up to 3 more rounds;
      - simplified round 1 requested changes: a lock check answering after the tab's own role changed, a page callback error, the same tab leading again (P2); a tab hidden while its term lock was granted, a first frame after the deadline, the connecting label's timer (P3). Each is fixed and tested;
      - simplified round 2 requested changes: the group lock holder still followed and was covered by the last leader until its term lock arrived, and an `EventSource` that cannot be created stalled recovery (P2); a refused term lock kept the group lock, and a callback that disposed the stream let the old term go on (P3). Each is fixed and tested;
      - simplified round 3 confirmed those fixes and requested changes once more. P3: a page loaded after a stop loses its one probe if it takes the group lock but does not lead, because the state it shows while claiming counts as having seen the group unstopped. P4: a tab shown again shows connecting rather than the state it inherited while it waits for its term lock. The user asked for both to be fixed and one more round: the stop record now changes only on a state a leader relayed or made, and a claiming tab shows the fallback it inherits. Both are tested;
      - simplified round 4 accepted it, so the client is committed (`a9afa12`). Its one P4 is fixed at the user's request: after a 403 stop, a tab whose term lock was refused and that later led relayed reason `closed` instead of `forbidden`. A failed takeover now keeps the reason of the fallback it inherited. Test: "a refused takeover keeps the reason of the fallback it inherited, a stop included"; 54 tests, 49 behaviours; Node 735;
      - Codex accepted that fix with no further finding (`review-s5.md`).

  - **P5.3e, 3 December: refresh owners, complete (e1 and e2 committed).**
    - **e1, the refresh loop and its owners (committed).** `createRefreshLoop` takes a frame as a refresh request, and the owners report their full reads explicitly (`begin()` when one starts, `complete(mark)` when it succeeds):
      - a successful full read serves the frames counted when it began and confirms the stream token taken then; a partial, replaced, abandoned or failed read serves nothing (a summary retry, a timeline read, a detail section, History's `clear()`);
      - a frame not yet served makes the next refresh due at once, after the one in flight, unless a failure's backoff holds it; nothing runs while paused, hidden, blocked or ineligible;
      - while the stream covers the page and it shows no row that has not ended, the wait after a successful refresh is the 5-minute calibration (budget 14); losing coverage brings the 30 s interval back at once, and a failure retries on the 30 s backoff;
      - Overview and History ask for a refresh on every frame; a detail page on a `resync`, or on a `changes` frame that is anonymous or names its execution, and an ended execution is not eligible.

      Validation: Node tests and mutations.

      Review: Codex gpt-6.2-sol at max effort (`.local/reports/reviews/20261203-p53e1-sol/`); evidence in `.local/reports/frontend/20261203-p53e1-refresh-loop/`.
      - Rounds 1–5 each found timing or bookkeeping gaps, all fixed and tested. The main redesign came in round 2: owners report full reads explicitly.
      - Round 5 still requested changes. The user asked for its three findings to be fixed and for one more round: a cancelled read no longer stretches the wait (`abandon()`), a stream change always re-plans a refresh not yet due, and lifting a block is tested.
      - Round 6 confirmed those and found one more P3: re-planning rebuilt a timer even when its due time was unchanged, so a wall-clock jump could stretch a backoff. `plan()` now keeps such a timer, and a test checks it.
      - The user asked for one more round. Round 7 confirmed that fix and found that the loop times everything with the wall clock (`Date.now()`), as it did before e1. A system clock jump therefore moves a refresh: one due at 30 s ran at 300 s or 150 s in the probes, and a resume could slip too. In-page durations and deadlines should use the monotonic clock, as the stream already does.
      - The user chose the monotonic clock and one more round: the loop now takes `now` (the page's `performance.now()`), the owners pass `monotonicNow`, and tests on Node's mocked timers inject that clock.
      - Round 8 accepted e1. Its one P4 asked for a test of the default clock, which was added (a stubbed `performance.now()`).
      - Node 776 pass; 68 mutations, each caught. Real browser timer throttling is not measured here; e2's browser checks and P5.3f cover the pages.
    - **e2, the pages (committed).** Each document opens one stream (`createChangeStream`) when `/meta` reports `change_stream`, passes it to its owner and disposes of it with the page. Each status line shows the connection state (connecting, live, reconnecting, polling with its reason).
      - `web/src/live-updates.js` opens the stream (none with the flag off) and hands frames and state changes to the screen's owner. `mountOverview` and `mountDetail` take the stream, and the History screen gives it to its loader.
      - Status line, as the user chose on 3 December: a dot and one word (Live, Connecting, Reconnecting, Polling, Paused, Retrying, Stopped, Ended, Failed), with the observation time and the detail in the title ([plan, connection state](MODERNIZATION_PLAN.md#production-live-updates)). Without live updates the word is Polling.
      - In-app browser, on the probe server with the local SSISDB's pages and a fake detector catalog (no package run):
        - Overview and History were Live, and an ended detail showed Ended. Three tabs shared one stream.
        - A catalog change refreshed Overview 0.7 s later.
        - With no active row, the next refresh came 5 min after the last full read (17:11:03 → 17:16:03).
        - A stale detector turned both pages to Polling with its reason, and they were Live again after the 30 s probe.
        - A paused Overview showed Paused and ignored a frame that History refreshed on.

        The pane was hidden, so tab visibility was pinned by script.
      - Initial loads after e1 and e2: +3.8–3.9 KB each, within the 64 KiB budget.
      - Validation: Node 801; 65 e2 mutations, each caught; entry tests per screen from an enabled `/meta` to disposal; build; size tests. Evidence: `.local/reports/frontend/20261203-p53e2-pages/`. Codex rounds 1–4 asked for mount-failure cleanup, the details the old status text gave (failed part, error, refresh rule) in the titles, Failed only for a failed full read (each section error now records where it failed), and entry tests (done); round 5 accepted e2 (its P4: a section's `failedIn` is cleared with its error on success, done).

      Validation: Node DOM tests, the size budget, and in-app browser checks on `runserver.py` with the detector against the local SSISDB.
    - Left to P5.3f: budgets 1–2 and 17–18, the 1/6/7-tab capacity cases and the transport cases.

  - **P5.3f, 3–4 December: measurement and acceptance, complete; budget 18 met by the user's decision after the first office run.** Three parts, each with its own evidence and review:
    - **f1, recovery and transport on the real pages.** The probe server runs the application, its pages (reading the local SSISDB) and the development server's request handler. Its detector reads the fake catalog at the default 5 s interval. Controls make each case on demand: a cut before or after a frame's blank line, a generation change, log overflow, `removed`, a reseed after a bad poll, a frame during the first load, a failed refresh, `stale` while a probe's refresh runs, and a hidden tab's return. For each case, the server's request and frame log counts refreshes (extra ones included) and the time from a change to a successful page refresh. The transport cases are the time to the opening frame, heartbeat spacing, reconnecting after a normal end, and slot release and reclaim. P5.3a/c/d receipts are reused where they already measured the same thing.
    - **f2, capacity and budgets 17–18.** 1, 6 and 7 tabs of the real pages (visibility pinned in the hidden Browser pane), with streams opening before and after the snapshot reads. Measured: browser queueing (Resource Timing, with a control that holds the browser's connections), API latency, 503 counts and threads in use, with detector reads counted apart from page refetches. Budget 18 compares paired runs of ordinary reads (the `limit=50` execution page among them) with 0 and 4 streams on `runserver.py`, with the real detector polling the local SSISDB.
    - **f3, budgets 1–2 on the native pages.** The real detector polls the local SSISDB every 5 s. 20+ changes come from package runs in the local test catalog, and their catalog times are compared with frame arrival and the page's refresh. This needs the user's approval before any package run.

    The size increase is recorded with f1 (no page code is expected to change).

    - **f1, measured 3 December** ([receipt](API_ACCEPTANCE.md#p53f-recovery-and-transport-3-december-2026)). Overview and History ran in the in-app browser against `page_probe.py` (the probe server with the pages and a 5 s fake-catalog detector).
      - Every covered change led to a successful refresh or a `resync`, and every `resync` to one refresh.
      - A cut before a frame's blank line reconnected with the previous cursor and replayed the change. A cut after it reopened with `{"ids":[]}` and no refresh. A generation change and a log overflow each gave one `resync {"reason":"cursor"}`.
      - Two cases make the detector unhealthy, so they fall back first and recover on the 30 s probe: a restart under an open stream, and a bad poll (the 30 s timed reads succeeded 21–22 s after the change).
      - A frame during a first load cost the one more read it needs. A failed refresh retried after 31 s.
      - Extra reads, one each, came only when a `resync` arrived just after an overdue 30 s read began: on a lead change, after a probe, and on a return from hidden when the last full read was over 30 s old (a return 3 s after it read once).
      - Baseline, 20 changes: 20 frames and exactly 20 reads per page; change to frame p95 4.76 s, change to refresh p95 5.06 s (Overview) and 4.82 s (History).
      - Transport: opening frame at the page 5–13 ms after the source; heartbeats 15.001–15.017 s; normal end at 300.007 s, reconnect 1.011 s later with the cursor and no refresh; calibration 5 min after the last full read; slot released 0.01–0.25 s after every kind of end.
      - Initial loads are unchanged by P5.3f: 41,156 / 45,031 / 36,995 B. Since the plan's figures that is +3,936 / +4,043 / +3,914 B, all within 65,536.

      Evidence: `.local/reports/frontend/20261203-p53f1-recovery/`. Codex review round 1 (`.local/reports/reviews/20261203-p53f1-sol/`) found no product defect and asked for evidence and wording fixes. Changes made:
      - follower frames are now logged as they arrive on the channel, and the first-load and hidden-return cases were repeated;
      - the release of the stream cut before its blank line is added;
      - the transport figures give their sample counts;
      - Overview reads count only with a successful summary read.

      Round 2 accepted f1. Its P4 wording points (what was inferred in the hidden-return case, the bad-poll wording, the limits of repetition) are applied.
    - **f2, measured 3 December** ([receipt](API_ACCEPTANCE.md#p53f-capacity-and-api-latency-3-december-2026)).
      - Budget 17, with 1, 6 and 7 Overview tabs in one group:
        - one stream served each count, with no 503 outside the control;
        - no long wait ended at a stream end the server recorded: each of the 65 reads that waited over 50 ms with the stream (refreshes, loads, its reopening after the reads) was sent within 1 ms of another read ending and at least 43 ms from any recorded stream end, consistent with waiting for a connection a read released;
        - with the stream open the longest wait in a phase was 0.93 s (6 tabs) and 1.22 s (7 tabs), against 50 ms and 317 ms in the no-stream control (where 3 reads with 7 tabs also waited over 50 ms); the stream holds one of six connections; the longest read took 2.47 s, inside the 30 s deadline;
        - when the probe reopened the stream after the snapshot reads, each tab's `resync` refresh waited at most 1.6 / 284 / 303 ms (1 / 6 / 7 tabs);
        - with live updates a load reads the execution list and summary twice, since the opening `resync` arrives during the first read: six reads instead of four, recorded for the user as a cost of the current rule;
        - detector polls (one per 5 s) are counted apart from page reads.
      - Budget 18, with `runserver.py` and the real detector, serial reads of the execution page (`limit=50`), its summary and History (`limit=50`). The catalog's pages hold 3 rows, not 50.
        - 10 alternating pairs (600 reads each): p95 ratios with 4 streams against none were 0.97, 1.01 and 0.86, with medians close and every read under 0.66 s.
        - A shorter 3-pair run gave 1.29, 2.45 and 1.42. Pooled over both runs the ratios are 1.04, 1.37 and 1.02, so a decision run of fixed size and balanced order followed.
        - **Decision run: not met for two of three reads.** 12 quartets (0, 4, 4, 0) of 50 rounds, 1,200 reads each. p95 ratios: 1.06 (execution page), 1.29 (summary) and 1.34 (History). Medians and p75 are close; p95 rose 10.3 ms (summary) and 31.3 ms (History), 6.8 and 22.2 ms over the 10 % allowance, and with streams 6.2–7.5 % of reads passed the no-stream p95 against 5 %. Split in time, the first half's ratios were 0.96, 0.80 and 0.85 and the second half's 1.20, 2.35 and 1.74, so the effect is not stable. Every read stayed under 0.76 s on this 3-row workload; the 50-row page target is not run.
        - The cause is not established. One candidate is the four stream threads waking every second for the reader check; another is the harness, whose four stream readers ran as threads in the timing process. Two checks could test them without changing product code: readers in a separate process, with each timed request paired to the server's own request and SQL times through its request ID; and a test launcher that changes the check interval only in the test process, in another order-balanced run. How to proceed is the user's decision: accept the gap on the development server, restate the budget (for example with an absolute floor), or run those checks.

      Evidence: `.local/reports/frontend/20261203-p53f2-capacity/`. Codex reviews (`.local/reports/reviews/20261203-p53f1-sol/`, rounds 2–6):
      - f2's round 1 asked for the queue attribution to be stated as consistent rather than proven, for the case where the stream opens after the snapshot reads, and for a decision run;
      - rounds 2–4 narrowed wording and numbers;
      - round 5 accepted the record (its two P4 wording points applied). At that point budget 18 stayed not met for two reads, pending the user's decision (made on 4 December after the first office run, below).
    - **Budget 18 follow-up checks, 4 December** (the user chose to run them; [receipt](API_ACCEPTANCE.md#p53f-capacity-and-api-latency-3-december-2026)).
      - One interleaved run of five conditions, with its design and reading fixed beforehand: two development servers (a test launcher with `runserver.py`'s application, handler and detector) differing only in the reader-check interval (1 s and 15 s), each without streams and with four streams from a separate reader process, plus the decision run's in-process readers on the 1 s server. Every read was paired with its server's request and SQL times.
      - With separate readers no p95 rose by more than 10 % on either server (ratios 0.94–1.02 and 0.65–1.01), so the reader-check criterion was not triggered. The summary's server-side ratio was 1.16, in SQL time.
      - The in-process readers gave History 1.31, so check 1 (the harness) is positive by the fixed rule. The pairing puts that excess in the query path. The p95 of each request's time outside SQL was 13.5 ms without streams against 13.6 ms with in-process readers. SQL timing noise is one possible explanation; the cause is undetermined.
      - The decision run's excess was not reproduced with the streams opened from a separate process, though History had grown from 3 to 11 rows in between (f3's runs). On the same server, History's p95 was 108.1 ms with separate readers and 140.6 ms with in-process readers. The user counted budget 18 as met after the first office run (below).

      Evidence: `.local/reports/frontend/20261203-p53f2-capacity/budget18-checks/` and the README's follow-up section. Codex gpt-6.2-sol (`.local/reports/reviews/20261204-p53f-checks-label-sol/`): round 1 asked to keep check 1 positive with the cause undetermined; round 2 found the History workload change; round 3 accepted the record (its two P4 wording points applied).
    - **f3, measured 4 December** ([receipt](API_ACCEPTANCE.md#p53f-budgets-12-on-the-native-pages-4-december-2026)). The user approved the package runs.
      - Setup: Probe.dtsx ran 8 times in the local test catalog (executions 136–143, all succeeded) while Overview, History and a detail tab ran on the probe server, whose real detector polled the local SSISDB every 5 s.
      - Budget 1: 53 polls, 5.00–5.42 s apart, none failed. Each poll's database call took a median of 8 ms and at most 420 ms; the four calls over 100 ms fell during or just after a run.
      - Budget 2: 24 changes (created, running, ended) gave 17 frames. Change to frame had a median of 3.58 s and a p95 of **5.18 s** (max 5.43 s). Each change is timed from the later of its catalog stamp and the start of the last poll that had not seen it; from that poll's start alone the p95 is 5.43 s. Measured from catalog stamps the p95 is 6.83 s, all of the excess in running changes timed from `start_time`, which is stamped while the execution is still queued (pending). The bound tightened only those four running changes, each after a poll that had read status 5, and the tap read every batch within 0.4 ms of its poll returning.
      - Pages: each frame reached all three pages within 18 ms. Change to completed refresh (the end, at the server, of the last response it needs) had a p95 of 5.67 s (Overview) and 5.66 s (History). Overview and History read exactly once per frame (17 each), and a running execution's detail page finished its execution read at most about 49 ms after each frame reached it (its open section within 474 ms) and showed Ended within 32 ms of the server writing the ended frame.

      Evidence: `.local/reports/frontend/20261204-p53f3-native/`. Codex review (`.local/reports/reviews/20261204-p53f3-sol/`): round 1 confirmed the poll bound for this run and asked for its evidence, the slow-poll timing, the detail page's section read and setup wording; round 2 asked for the bound's start and timing endpoints in the summary; round 3 accepted f3 (its two P4 wording points applied).

  - **Stream latency tool, 4 December (user request).** The user left budget 18 open and asked for a run in the office, where the dashboard runs on the PC and SQL Server elsewhere. They also asked for a general name. `tools/stream_latency.py` is the repository's first tracked tool, so the office checkout has it, and it runs the measurement in one command ([protocol](API_ACCEPTANCE.md#stream-latency-run)):
    - its own development server on loopback, with the budgets' settings pinned;
    - three ordinary reads chosen from the catalog;
    - the fixed decision design of 12 order-balanced quartets of 50 rounds, with streams from a separate reader process and each read paired with the server's SQL time;
    - strict validity (it stops as invalid on any failed read, refused or ended stream, or unaccounted connection);
    - a report that names no folder, project, package or configuration.

    Validation:
    - 17 unit tests at first (`tests/test_stream_latency.py`), including:
      - the server log's order deciding whether a stream closed after the block's last read;
      - a stream ended by its last chunk while still connected;
      - a trickling answer cut off at the limit;
      - a connection count reached after the deadline;
      - Ctrl+C only setting a flag, even with a closed console;
      - an answer from another process;
      - stopping a child process;
      - missing or unpaired reads;
      - the page target;
      - the unrounded verdict, and the one verdict both reports give;
    - Python 622 (32 native skipped);
    - local runs against the local SSISDB:
      - a short design: all reads 200 and paired, `.active` removed, port released;
      - a broken configuration: stopped as invalid, error on the console only, no configuration or connection text saved;
      - a reused output folder: refused.

    Codex reviews (`.local/reports/reviews/20261204-budget18-office-kit-sol/`) asked for fixes in rounds 1–8, all made, and accepted round 9:
    - round 1: validity, process cleanup, no proxy, privacy of saved output, pinned configuration;
    - round 2: the total read limit, ending a stream at its last chunk, exact connection counts, registering children before their handshakes, one verdict, every History candidate, an hourly window, atomic output folders, no redirects and the run header on every read;
    - round 3: a watchdog that cuts a read off at 120 s, every reader process registered before it starts, counts only within the deadline, and the run header on error answers too;
    - round 4: stream ends decided by the server's log order instead of reader timing, Ctrl+C held back while children start and during the final cleanup and reports, monotonic deadlines, and the execution page's 1 s target in the verdict;
    - round 5 (the last of the default five): streams must outlive an untimed marker read made after the last timed read has fully arrived, and "met" needs full 50-row execution pages;
    - round 6, which the user asked for: Ctrl+C now only sets a flag that the run checks between steps, so no interrupt can fall between statements, and the children run in their own process group. Every timed execution-page read must hold 50 rows for "met";
    - round 7, also asked for by the user: the Ctrl+C handler is a single flag assignment, so it cannot fail or block wherever it lands, even a second press. Only a press that cuts the measurements short marks the run "interrupted"; if they finish first, the reports stand;
    - round 8, also asked for by the user: console output is best effort, and the cleanup and both reports run in a `finally`, so a closed console cannot skip them;
    - round 9 accepted the tool as ready for the office run. Its one P4 is applied: a console stream that fails once becomes None, so a closed stdout no longer turns the exit status into 120 at the final flush.

    - Longer windows, 4 December (user request): the office catalog may have fewer than 50 executions in the last 31 days. `--days` now goes up to the configured `API_MAX_RANGE_HOURS` instead of stopping at 31. A value longer than that range stops the run as invalid instead of quietly shortening the window, and `report.md` shows the window used. 18 unit tests. Local runs: `--days 32` against the default 744-hour range stopped as invalid with that message; a copy of the local configuration with `API_MAX_RANGE_HOURS = 4392` and `--days 60` read 27 execution rows instead of 11, all reads paired, and the reports and server logs name nothing private (`.local/tmp/stream-days-20261204-01/`; the copied configuration was deleted after the runs). Codex accepted in round 1 (`.local/reports/reviews/20261204-stream-days-sol/`); its three P4 wording points are applied.

    - **Office runs, 4 December** ([record](API_ACCEPTANCE.md#stream-latency-runs-in-the-office-4-december-2026)). The user ran the tool twice at `b75f4fc` on the office PC (SQL Server on another machine). Both were valid decision runs: 7,200 reads each, all paired, no problems.
      - First run, Python 3.11.2 and `--days 180`: p95 ratios with four streams against none of 0.971 (execution page), 1.005 (summary) and 0.971 (History), all within 1.10. The verdict was "not met" through the page target alone. The execution page's p95 was 1,121 ms without streams, almost all of it in its two database calls (median 1,027 ms; the timer covers connection setup, execution, fetching and cleanup). Its 38-row reads did not exercise the 50-row page.
      - **The user counted budget 18 as met (4 December).** They agreed to move the 1 s page to the performance pass and asked for a list of what should be improved ("Yes, count as met but list the things that should be improved"); the list is under open items below.
      - Second run, from the office venv's Python 3.14.10 with `--days 360` and full 50-row pages: ratios of 0.993, 0.994 and 1.005, within 0.987–1.009 in each half. The page target failed without streams too: the execution page's p95 was 1,363.9 ms without streams and 1,354.0 ms with them (database-call median 1,298.5 ms). The first run's cluster of seven slow reads in one 4-stream block did not recur: only one History and one summary read passed their no-stream maxima, in different blocks. The record leads with this run.
      - Codex gpt-6.2-sol: the first run's record was accepted in round 3 (`.local/reports/reviews/20261204-budget18-office-sol/`). Its points were the measured ratios instead of "no latency", the 50-row page as not measured, database-call rather than SQL time, the browser read cost as an estimate, the slow-read cluster and the interpreter scope. The two-run record was accepted in round 2 (`.local/reports/reviews/20261204-budget18-office2-sol/`). Round 1 asked to update the roadmap's live-update status, label the comparison figures and keep History's isolated slow read. Two of round 2's three P4 wording points are applied; the budget table keeps the wording the user approved.
  - **Status label, 4 December (user request).** The status beside the Refresh button is now a label: the button's height (2.2rem) and small radius, a thin border, and its tone's soft background with tone-coloured text, as status badges have it.
    - The dot takes the same tone (`--sd-tone`): Live green, Connecting, Reconnecting and Retrying amber, Stopped red, the rest grey. Loading and error text before any data stays plain.
    - In-app browser on all three pages (light and dark): the label matches the buttons' height and top, sits 6 px from them, and its text contrast is 5.15–6.77:1.
    - Node 802 (the dot test now checks the tone variables, and a new test checks the label, its `max-width`, the line height inside its border and the grid without a Pause button); build; asset tests. Initial loads 41,218 / 45,094 / 37,057 B (+62–63 B).
    - Codex gpt-6.2-sol accepted it (`.local/reports/reviews/20261204-p53f-checks-label-sol/`); its P4 test points are added.

  P5.3f is complete: every part is measured, and the user counted budget 18 as met on 4 December after the first office run; a second run on full 50-row pages kept every ratio within 1.10. On the development server its decision run had failed two reads, which the follow-up checks did not reproduce with the streams opened from a separate process; that excess stays unexplained. Phase 5 is complete on the development server once the user decides the page caps of budgets 3 and 4 (P5.3c). Entering alpha is the user's decision ([roadmap](roadmap.md#delivery-phases)).

- [ ] **45. Phase 5 preparation, 2 December.** The six commits of Next action 44 are pushed to `origin/dev-next` (`322c2ee..d3b3d31`, at the user's request). The user decided three P5.2 questions ([the plan](MODERNIZATION_PLAN.md#production-live-updates)):

  | Question | Decision or status |
  | --- | --- |
  | How tabs share browser connections | **One leader tab per browser** holds the stream and shares it with the other tabs. The mechanism (`Web Locks`, `BroadcastChannel`, handover, shared connection state) and the item 7 points it must settle are a proposal in the plan |
  | Budgets (plan items 3 and 7, roadmap stream budgets) | **Approved** later on 2 December as working targets, final once measured on the client integration ([the table](MODERNIZATION_PLAN.md#production-live-updates); draft and basis: `.local/reports/reviews/20261202-p52-decisions/budget-draft.md`) |
  | Naming execution IDs in frames | **Anonymous for now**. An in-depth comparison of anonymous and named frames comes later |

  The user's answers, 2 December:
  - the hosting hold stays as it is and is not to be considered now (streams only on the loopback development server, default off, never from `wsgi.py`);
  - the full-project review waits;
  - L1 and L2 were small items already confirmed and need no further office check;
  - keeping the pause tested fine again that day.

  `.local` tidy, at the user's request:
  - **The skill:** `/local-tidy` (`.claude/skills/local-tidy/`) inventories `.local`, moves evidence that tracked files still point to, archives finished tmp runs with a verified manifest and deletes them through `organize-local.py`.
  - **First run:** 11 tmp runs (957 files, 54.7 MB) were archived and deleted.
  - **Expiry:** under the user's new rule (keep a tmp scratch archive until its tasks are pushed), `expire.py` removed two older archives (75.4 MB), each with the user's yes. `.local` went from 675 MB to 579 MB.
  - **Validation:** self-test 88/88. Codex gpt-6.2-sol rounds 1–9 each asked for changes, and all were fixed. OpenAI's filter blocked both round 10 runs before any verdict, and the user chose to proceed without it.
  - **Records:** receipt at `.local/reports/maintenance/20261202-local-tidy/README.md`, reviews at `.local/reports/reviews/20261202-local-tidy-sol/`.
  - **Left for the user:** five Codex scratch folders this account cannot read, `npm-cache/`, the root `.venv`, the empty `collab-access/` and the stale `design-system-gallery` launch entry. The user will deal with the folders later (2 December).

  With the budgets approved, the P5.2 decisions that Phase 5 needs to start are all made. The user asked whether Phase 5 can begin, had its parts recorded as Next action 46, and will start it in a new session.

- [x] **44. Work before the SSE phase, 1–2 December.** The user chose the recommended options in the 1 December handover ([roadmap order](roadmap.md#next-priorities)). Decision brief and review: `.local/reports/reviews/20261201-pre-sse-decisions/`.

  | Item | Outcome and validation |
  | --- | --- |
  | Office run | `539421d` records pause on Back from execution detail, a running execution and the expected Custom range dates (L2). The four step 4 subcases remain unconfirmed; L1 needs no further check (the user, 2 December). [Office receipt and gates](#remaining-browser-acceptance). Source: `.local/reports/reviews/20261201-office-record-sol/office-report-20261201.webp`. Codex gpt-6.2-sol accepted in round 2 (`.local/reports/reviews/20261201-office-record-sol/review-2.md`). |
  | R-08 | `c6cc559` maps query-time SQLSTATE `42000` to 500 `database_configuration`, which clears prior data and stops automatic retry. Connect-time `28000` stays a retryable 503 for the tested missing, offline and restoring databases. Reverting the mapping fails 16 checks. Evidence: `.local/reports/backend/20261201-r08-sqlstate/`. NOT RUN: a login without SSISDB access, an office Windows reader serving the API, and the offline/restoring-after-connect race through the API. |
  | Q7, N-11 | `c6cc559` allows `Sec-Fetch-Site` `same-origin`, `none` or an omitted header on API and health routes. Other values give 403 even on navigation. The loopback stream has stricter admission. Joint R-08/Q7 validation: Node 689, Python 578 including 32 native tests against local SSISDB, build and docs check. Reverting Q7 fails 323 checks, and the Overview and API/shell policy smoke passed. Packaged gzip 58,273 B. Codex gpt-6.2-sol accepted both in round 2 (`.local/reports/reviews/20261201-r08-q7-sol/`). |
  | Q2 | `f2b4380` removes retained-document checkpoints. `pagehide` disposes the screen and info tips, and a persisted `pageshow` reloads at page one from the URL and the history entry's pause. Node 679, Python 578 (32 native skipped), build and docs check. Packaged gzip 56,064 B, authored 316,057 B. In-app fresh Back restored 16 rows and kept the pause. Evidence and review: `.local/reports/reviews/20261201-q2-sol/`. Codex gpt-6.2-sol accepted in round 2. Real CACHE-01 remains NOT RUN. CACHE-02 no longer applies. |
  | Load baseline | Recorded per-screen cold/warm loads, navigation, module sizes, import graph and coverage for the packaged build. Evidence: `.local/reports/frontend/20261201-load-baseline/run-1/`. Tools: `.local/tools/load-baseline/`. [Procedure](FRONTEND_ACCEPTANCE.md#page-load-baseline). |
  | Code splitting | `42ace55` gives each native shell its own Vite entry, shared static chunks and one shared stylesheet. The packaged gzip-9 ceilings are 64 KiB per initial load and 32 KiB for the files added by one lazy import. Lazy-chunk failure handling and previous-build asset retention wait for the first lazy chunk. Node 679, Python 582 (32 native skipped in this build check), build and docs check. Initial loads 37,220 / 40,988 / 33,081 B (Overview / detail / History), all files 61,704 B, authored 316,236 B. Reverting to one entry for every shell fails 7 tests and skipping lazy-chunk checks fails 18. In-app checks loaded all three screens and all six detail tabs. Codex gpt-6.2-sol accepted in round 3 (`.local/reports/reviews/20261201-split-sol/`). [Budget rule](roadmap.md#acceptance-budgets). |
  | Load baseline after splitting | Cold asset transfers fell 32–46% with 2–3 additional parallel requests on the uncompressed local server. A blocked shared chunk left startup and reload guidance visible in the 4-second snapshot. The timings include server and SQL work. Evidence: `.local/reports/frontend/20261201-load-baseline/README.md` and `.local/reports/frontend/20261201-load-baseline/run-2-split/`. [Comparison](FRONTEND_ACCEPTANCE.md#page-load-baseline). |
  | Documentation compaction | Handover section 5. Progress: Next actions 23–43 reduced to receipts, the header and verification refreshed; 128,962 B to about 69 KB, full text at `42ace55`. Usage guide: the user approved the cut list (2 December, "Yes, apply it"). It now keeps only behaviour the screens do not show: 23,308 B to about 13 KB. Implementation detail moved to or was already in the contract, plan and acceptance documents: the server-label and detail deadlines are now in the plan, and the Custom-range prefill rule (L2) is in FRONTEND_ACCEPTANCE's Overview workflow step 4. README and installation hold no screen usage beyond links. A read-only survey of FRONTEND_ACCEPTANCE, API_ACCEPTANCE and MODERNIZATION_PLAN estimates 10–16 KB more (`.local/reports/reviews/20261202-docs-compaction-sol/docs-survey.md`). Codex gpt-6.2-sol at max effort accepted the Progress and usage changes in round 3 (`38730db`). Round 1 had six P3s: the native evidence, the refresh stops, the detail rules, Back versus the Overview link, History's apply rules, and details with no home. Round 2 had one P3, the Hour timeline stop. Reviews: `.local/reports/reviews/20261202-docs-compaction-sol/`. |
  | Other large documents | Dated journals in API_ACCEPTANCE (70,381 → 62,119 B), FRONTEND_ACCEPTANCE (85,595 → 84,359 B) and MODERNIZATION_PLAN (59,004 → 58,251 B) became receipts that keep the decisions, headline figures and NOT RUN limits and point to confirmed evidence folders. The review also corrected the F2 package-list figures: the earlier 426 reads / 11 ms and 9.6 s / 10.2 s were the comparison join variant's, while the shipped SQL measured 427 reads / 11.6 ms and 8.6 s / 10.1 s. Codex gpt-6.2-sol implemented it from the survey, Claude checked it, and Codex gpt-6.2-sol at max effort accepted in round 2 after six attribution fixes (`.local/reports/reviews/20261202-docs3-compaction-sol/`). |

  Next, for the user (handover section 6): an optional full-project review (`/full-review`), then the Phase 5 entry conditions: sections 1–3 are done, the split budget rule is in place, the open P5.2 record questions in [the plan](MODERNIZATION_PLAN.md#production-live-updates) need review, and the hosting hold remains (production streams deferred; `wsgi.py` never serves the stream).

Open items and decisions:

- **Office feedback E (Next action 24):** investigating the roughly 1 s next page of 50 Overview rows over a roughly 10-month range stays deferred to the later performance pass. Measure statement work, reads and compilation before changing it. The second office latency run of 4 December timed the first page of 50 rows over 360 days at a p95 of 1,364 ms (item 1 of the next list).
- **Improvements after budget 18 (the user, 4 December).** From the office latency runs ([record](API_ACCEPTANCE.md#stream-latency-runs-in-the-office-4-december-2026)) and P5.3f:
  1. **Execution page database time.** In the office the Overview execution page spent a median of 1,298.5 ms (p95 1,340.4 ms) in its two database calls for 50 rows over 360 days, so its p95 was 1,364 ms even without streams. Over 180 days it took 1,027 ms for 38 rows. Before changing anything, separate connection setup, driver, network and fetch time from the server's execution and compilation (the timer covers all of them). Then find which statement holds the time and why (scans, rows and logical reads, compilation) under the office reader's catalog visibility. Locally the cost followed the catalog's whole message volume and the reader's visibility; on branch `sql-perf-event-counts` the office page's p95 fell to 166 ms (Next action 47).
  2. **History database time.** In the office, without streams, History had a p95 of 281 ms for 9 rows in the first run (database calls 260 ms) and 113 ms for 13 rows in the second (86.5 ms). The logs name no package, so the two runs may have read different packages. The second run also had one isolated History read of 350.7 ms with four streams, 341.8 ms of it in its database calls; its cause is not known. Locally, without streams, it was 90.8 ms for 3 rows (the decision run) and 107.4 ms for 11 rows (the follow-up checks, 1 s server). Measure it with item 1.
  3. **A second read on page load with live updates.** In the f2 browser probe, loads read the execution list and summary twice when the opening or join `resync` arrived during the first read. In f1, one more read followed a `resync` that arrived just after an overdue 30 s read began. From the office figures, such a second execution-list read would cost about another 1.0–1.3 s of database time per Overview load; that is an estimate, to verify in a browser. Avoid the extra read without losing a change that lands between the first read and the stream's opening.
- **Office step 4:** confirm the current-page change highlight (O10), live estimate, status change during a read (N-01) and elapsed time on a later page (R-01) in the office. L1 and L2 need no further check (the user, 2 December). The [office receipts and gate table](#remaining-browser-acceptance) record what was observed.
- **Charts (J5/L3):** a lightweight library with interactive legends is on hold. Axis design and selecting narrow bars on long ranges remain open. Any candidate that needs a lazy chunk also needs its load/failure behavior and previous-build asset retention.
- **Accessibility (K8, N-10):** high-contrast colours, reduced motion and screen-reader checks, including a live status line and refresh-progress announcements, wait for the accessibility batch. N-10 needs a screen reader.
- **Full-review decisions:** R-14 waits for cutover (native event-kind tuple and two legacy links). D2/R-15 leaves the choice between one estimate SQL shape and four open. D7/R-05 leaves local SQL Server stability and the plan-eviction hypothesis open. Q9 covers independence from memory notes, and UX D5 covers the meaning of a NULL executable result. Decision records: `.local/reports/reviews/20261109-full-review-claude-opus-5-5/decisions.md` and `.local/reports/reviews/20261110-full-review-claude-fable-5-2/decisions.md`.
- **SSE follow-ups (P5.2):** the Overview, detail and History integration is implemented and measured on the development server (Next action 46, P5.3a–f; one leader tab per sharing group, Next action 45). Still open: the page caps of budgets 3 and 4 (the user's decision), authorization expiry (hosting policy), and whether frames may name IDs (anonymous for now, a comparison later). Waitress, proxy and production checks stay under the hosting gate. [Design](MODERNIZATION_PLAN.md#production-live-updates).
- **Browser follow-ups:** native-popover advisory F003 (Done after a lone timeline click can focus `<body>` instead of the Status trigger). At the wire calendar's extremes, a Tokyo timestamp in local year 10000 can invalidate a valid list response, and an inclusive Tokyo end date of 31 December 9999 is rejected even when its UTC bound fits (Next action 30). Baseline advisory R1-F003 defers `dvh`/`svh` for the 70/50/60/75vh caps until real mobile Safari/Chrome checks with the address bar shown and hidden.
- **Source-size survey follow-ups:** revisit the remaining table/popover CSS and reader/paging/lifecycle candidates when those areas change (C5–C7, J2–J14 and D2 in the 17 November survey, with later CSS passes and helper changes already covering some candidates). Evidence: `.local/reports/frontend/20261117-size-survey/survey-report.md`.
- **Needs the office environment:** the R-08 Windows reader serving the API, office validation of pinned pyodbc 5.5.0, and the volume/reader checks under [remaining acceptance](#remaining-acceptance).

- [x] **22. Documentation compaction: complete locally, 15 November.** User decision D3 option A, with R-21 and R-22. Documents 535 KB → 410 KB (Progress 95 → 40 KB, API acceptance 124 → 60 KB). The full text stays at `6180174`.

  | Step | Scope | Status |
  | --- | --- | --- |
  | D3.1 | Progress receipts and current status; plan, review-process, roadmap and index drift (R-21) | Complete locally; Codex accepted in round 3 |
  | D3.2 | [API acceptance](API_ACCEPTANCE.md) recorded results reduced to dated receipts with their decisions, key figures, limits and evidence paths | Complete locally; Codex accepted in round 2 |
  | D3.3 | Survey the other documents for journals and stale statements; compact or correct them | Complete locally; Codex accepted in round 4. Frontend acceptance, the backend checklist, installation, the contract and the fixture guide are procedures or references and stay, with stale statements corrected: Started/Ended columns, ranges for the 15 October local executions, the closed G01/G02/G05 gaps in installation, and the validation interpreter path. The parity inventory's three dated receipts were compacted; review history was removed from the plan's P5.1 and P5.2 headings |

### Completed, 16 November – 1 December 2026

Dates are commit dates. Validation counts describe the recorded runs. Item 23 was committed on 15 November and is included here with the later queue for this handover. The full journal is at `42ace55:docs/PROGRESS.md`.

- [x] **23. Native popovers** — `abf99fa`, 15 November. Overview pickers and History Custom use native auto popovers, and info tips use manual popovers. The office confirmed mutual dismissal and shortcuts on 16 November. Node 534, frontend/asset Python 22. Evidence: `.local/reports/frontend/20261115-native-popovers/round-002/`. Claude Opus 5.5 accepted in round 2 (`../collab-contract/runs/20261115-native-popovers/rounds/002/`).
- [x] **24. Office feedback of 16 November** — `31a4727`, `92ffc8e`, `153fc79`, `e59b400`, 16 November. Batches A–D compacted text and controls, tightened run tables and paging, made visible return refresh only when due, and grouped Parameters by scope with colour and type cues. Final build, Node 589, Python 504 including 26 native tests and both then-current budgets passed. Claude reviewed the batches in the browser (review record in the full text at `42ace55`). Evidence: [office receipts](#remaining-browser-acceptance), `.local/reports/frontend/20261116-office-batch-d/` and [parameter SQL record](API_ACCEPTANCE.md#parameter-scope-order-16-november-2026) (`.local/reports/backend/20261116-parameter-order/`). Batch B local light-theme layout NOT RUN. Office paging time (E) remains deferred above.
- [x] **25. Baseline 2025 browser floor** — `e73afa7`, `b463cb7`, `da6dd36`, `d2a1cf3`, 16 November. The build targets Chrome/Edge 143, Firefox 146 and Safari/iOS 26.2, with an invoker-based notice, `light-dark()` theme tokens and `toSorted()` for the two order projections (R1-F002). The user declined R1-F005 (`scrollbar-color`), and R1-F004 shipped in item 40. Node 591, Python 504 (26 native skipped), packaged gzip-9 55,376 B and authored 324,557 B. Codex accepted in round 3 (configured gpt-6.1-sol, serving model unconfirmed). Evidence and review: `../collab-contract/runs/20261116-baseline-2025/`. Live Firefox/Safari checks NOT RUN.
- [x] **26. Office feedback of 17 November** — `0c57c40`, 17 November. Batch F aligned badges and run columns, shortened hover text and added a server-side Parameters scope filter bound to its pagination cursor. Build, Node 599, Python 509 including 26 native tests, and both then-current budgets passed (authored 326,058 B). Claude reviewed the browser changes and ran the native checks (review record in the full text at `42ace55`). Evidence: [office receipts](#remaining-browser-acceptance), [scope-filter SQL record](API_ACCEPTANCE.md#parameter-scope-filter-17-november-2026) and `.local/reports/backend/20261117-parameter-scope-filter/`.
- [x] **27. Authored size accounting and low-risk trim** — `ca887de`, `5549b8d`, 17 November. The authored counter excludes ordinary comments, cross-checked by oxc on all 43 JS files. The low-risk pass consolidated CSS, removed unused code and minified `theme-init.js` to 306 B. Node 600, authored 310,750 B, packaged gzip-9 55,129 B. Claude's computed-style comparison found zero differences with a positive control (review record in the full text at `42ace55`). Evidence: `.local/reports/frontend/20261117-size-survey/`.
- [x] **28. Office feedback of 18 November and pyodbc** — `4de0622`, `27f0aa2`, 18 November. Batches G/H centred info tips, disabled selection of button labels, refined picker controls and kept refresh pause in the history entry across Back/reload. The project pinned pyodbc 5.5.0 (R-23). Build, Node 612, focused Python 34, full Python 520 including 26 native tests for the driver update, clean offline install and native API diagnostic passed. Claude reviewed the browser changes and ran the driver checks. Evidence: [office receipts](#remaining-browser-acceptance) and `4de0622:docs/PROGRESS.md`. Live pause on running execution detail NOT RUN locally.
- [x] **29. Full review of 19 November, batches A/B** — `dc55f2b`, `7dfd580`, 20 November. R-01 validates stylesheet presence and asset types before serving a native shell. R-02 sends malformed or scope-less History links to an empty form, and saved named LIKE scopes still work. Python 521 (26 native skipped), Node 625 and local History browser smoke passed; authored 313,270 B, packaged gzip 55,473 B. Codex gpt-6.2-sol accepted both in round 2 (`.local/reports/reviews/20261120-batches-ab-codex/`). Full review: `.local/reports/reviews/20261119-full-review-gpt-6.2-astra/`.
- [x] **30. Full review of 19 November, follow-up batches** — `a700e4b` (C), `3242a7b` (D), `073c856` (E), `8413d7e` (F), `f2a044a` (G), `69d2d33` (H), `55fc3d2` (I), `d6ad172` (K), 20 November. The batches bound the error excerpt and hide it on partial coverage, resolve whole dates and Today at the first real instant, isolate detector replay, reject duplicate system logging rows and unusable window settings, update Vite and the validated Python runtime, and correct the operator guides. The user kept existing transition-day formatting after measuring its overhead (J). Node 634, final Python 523 including 26 native tests, 20/20 native R-07 boundary cases, offline build verification and docs check passed. Partial error coverage was exercised in Node. Actual plans and rows read, an office catalog, 100,000 executions and a naturally occurring duplicate logging row remain outside the ordinary-sort run ([SQL record](API_ACCEPTANCE.md#ordinary-sort-logging-lookup-20-november-2026)).
  Evidence: `.local/reports/frontend/20261120-r05-calendar/`, `.local/reports/frontend/20261120-r11-transition/`, `.local/reports/backend/20261120-r07-boundary/` and `.local/reports/maintenance/20261120-python-3.14.10/`. Codex gpt-6.2-sol accepted C in round 2, D in 3, E/F/G in 1, H in 4 and I/K in 3. Review folders under `.local/reports/reviews/`: `20261120-batch-c-codex/`, `20261120-batch-d-codex/`, `20261120-batch-e-codex/`, `20261120-batch-f-codex/`, `20261120-batch-g-codex/`, `20261120-batch-h-codex/` and `20261120-batches-ik-codex/`.
- [x] **31. P5.2 decision record revision** — `fcef650`, 21 November (revised 20 November). The design now specifies SSE frames, detector health, anonymous notifications, endpoint admission, recovery and the bounds inherited from P5.1. The review passed three synthetic query orderings. Native SQL and real-browser replays were NOT RUN for this revision. Evidence: [production live updates](MODERNIZATION_PLAN.md#production-live-updates) and `.local/reports/reviews/20261121-p52-record-astra/`. Codex gpt-6.2-astra accepted in round 6.
- [x] **32. P5.2 loopback stream prototype** — `5a0a6a3`, 22 November. The opt-in development-server stream uses detector health and bounded anonymous SSE frames. The local HTTP/1.1 browser test found that six streams starved other requests to the origin. Python 551 (26 native skipped). Evidence: [prototype measurements](API_ACCEPTANCE.md#p52-stream-prototype-22-november-2026), `.local/reports/backend/20261122-p52-prototype/` and `.local/tools/stream-prototype/`. Codex gpt-6.2-sol accepted in round 4 (`.local/reports/reviews/20261122-p52-prototype-sol/`). HTTP/2 and reader identities NOT RUN. Client and hosting follow-ups are above.
- [x] **33. Ended unexpectedly** — `f498ddd`, 22 November. The native pages label status 6 “Ended unexpectedly” and count it with Failed. The timeline reports it in `halted_count` for the combined Failed display. Node 640, Python 551 (26 native skipped), authored 315,641 B and packaged gzip-9 55,934 B. The synthetic browser check and the local SQL comparison passed (328 logical reads and 35 scans in both versions). Actual rows read, compilation cost and reader identities NOT RUN. Evidence: `.local/reports/frontend/20261122-ended-unexpectedly/`. Codex gpt-6.2-sol accepted in round 4 (`.local/reports/reviews/20261122-ended-unexpectedly-sol/`).
- [x] **34. Office feedback of 24 November** — `3d5c34a`, 24 November. Edited exact package names gain `.dtsx`, the unexpected-end note names the relevant logs, and charts keep selection on hover and reuse current data on reopen. Timeline bars are capped and zero markers stop beyond 31 buckets (J5). Node 649, authored 316,832 B and packaged gzip 56,116 B. Evidence: [office receipts](#remaining-browser-acceptance) and `.local/reports/reviews/20261124-office-j-sol/`. Codex gpt-6.2-sol accepted in round 4.
- [x] **35. Web tests grouped by module** — `244861a`, 24 November. Moved 138 tests from 16 batch files, plus the chart-axis test, to their module test files and verified the inventory and bindings against `3d5c34a`. Node 649/649, Python 551 (26 native skipped). Evidence: `.local/reports/tests/20261124-test-consolidation/`. Codex gpt-6.2-sol accepted the diff in round 2 (`.local/reports/tests/20261124-test-consolidation/codex-review-r2.md`).
- [x] **36. Office feedback of 25 November** — `a5c6f42`, `432e24d`, 25 November, and `10df3b0` (R1), 26 November. K-a/K-b refined layout, disclosure arrows, refresh progress and briefly carried Overview counts within a scope. R1 reorganized installation/README and explained `requirements-dev.txt`. Node 653, Python 551 (26 native skipped). The 30 November office suite (577, 32 native skipped) closed T1 (`781b763`). Evidence: [office receipts](#remaining-browser-acceptance), `.local/reports/reviews/20261125-office-k-sol/` and `.local/reports/reviews/20261126-docs-r1-sol/`. Codex gpt-6.2-sol accepted K-a in round 5, K-b in round 4 and R1 in round 2.
- [x] **37. Shared paging helper (D1/Q1)** — `31f69fb`, 25 November. Seven coordinators share fenced paging and config-bound query execution, with resource-specific SQL and seeks. Whole-cohort predicate checks and the R-13 import-cycle fix also shipped. Python 564 with native SQL, 16 detail diagnostics, 143 cursor chains (74 multipage), and the 233-case/484-page parity comparison passed; no plan or timing measurement was taken. Evidence: `.local/reports/backend/20261125-paging-helper/`. Codex gpt-6.2-sol accepted in round 5 (`.local/reports/reviews/20261125-paging-helper-sol/`).
- [x] **38. History name suggestions (F2)** — `802b500`, 26 November. Exact History fields offer bounded folder/project/package suggestions, and `GET /api/v1/packages` lists the visible project's current packages with fenced paging. Node 675, Python 577 including 32 native tests, catalog chains under the configured identity and two readers, and local browser checks passed. Authored 327,673 B and packaged gzip 58,111 B. Evidence: `.local/backend-validation/runs/f2-packages-20261126T1000Z/` and `.local/backend-validation/runs/f2-packages-20261126T0300Z/`, with `.local/backend-validation/tools/probe-package-navigation.py`. Codex gpt-6.2-sol accepted in round 8 (`.local/reports/reviews/20261126-history-suggestions-sol/`). End-to-end deadline NOT RUN for the restricted-reader 20,000-package fixture, whose measured SQL statements together exceeded 15 s.
- [x] **39. Authored-size trim and budget decision (D6/Q3)** — `ac854f0`, 26 November. Shared response validation removed duplicate frontend code, and the user moved authored size to reporting while retaining an enforced packaged budget. Node 675, Python 577 (32 native skipped), build, authored 327,264 B and packaged gzip 58,042 B. Codex gpt-6.2-sol accepted in round 1 (`.local/reports/reviews/20261126-size-budget-sol/`). [Budget history and current rule](roadmap.md#acceptance-budgets).
- [x] **40. CSS improvement pass** — `a67644f`, 26 November. Reorganized stylesheet areas, reused tokens and nested chart rules with parsed-rule tests. The computed-style comparison found one accepted difference, an inert `fill` colour on two HTML legend spans. Node 679, Python 577 (32 native skipped), build, 45 failing mutations plus a passing control, authored 326,767 B, packaged gzip 58,023 B. Browser emulation for reduced motion, forced colours and coarse pointers, plus hover, focus and fractional widths, was outside that comparison. Evidence: `.local/reports/frontend/20261126-css-survey/survey.md` and `.local/reports/reviews/20261126-css-pass-sol/mutate_tests.py`. Codex gpt-6.2-sol accepted in round 7 (`.local/reports/reviews/20261126-css-pass-sol/`).
- [x] **41. Office feedback of 30 November (L1/L2)** — `781b763`, 30 November. History name fields and exact timestamps gained a shared clear-button helper, and Custom range uses the bounds of a pending or failed relative-window read while preserving an intentionally blank custom bound. Node 686, Python 577 (32 native skipped), build, authored 328,528 B and packaged gzip 58,299 B. The in-app repro prefilled 3 June–30 November. Load more with real keys NOT RUN. Evidence: [office receipts](#remaining-browser-acceptance) and `.local/reports/reviews/20261130-office-l-sol/`. Codex gpt-6.2-sol accepted in round 7. L3 is held above. L4 shipped in item 44.
- [x] **42. `/css-tidy` skill** — `5a96abf`, 30 November. Added the on-request stylesheet survey and computed-style comparison workflow with helpers in `.claude/skills/css-tidy/`. In-app self-comparison at 1024 px found zero differences in both themes, and the renamed-selector control found 449. Evidence: `5a96abf:docs/PROGRESS.md`. Codex gpt-6.2-sol accepted the first use in round 1 (item 43).
- [x] **43. CSS tidy** — `7a9b4ac`, 30 November. Removed two restated declarations, regrouped rules and nested table column styles. Parsed-rule checks guard the cell padding that proved distinct. Node 689, Python 577 (32 native skipped), build and docs check, 30 failing mutations and three passing controls. The browser comparison found zero differences in both themes at five tested widths. Authored 328,013 B, packaged gzip 58,264 B. Reduced motion, forced colours, coarse pointers, hover, focus, fractional widths and populated Overrides NOT RUN. Evidence: `.local/reports/frontend/20261130-css-tidy/survey.md` and `.local/reports/reviews/20261130-css-tidy-sol/ab-results.md`. Codex gpt-6.2-sol accepted in round 1 (`.local/reports/reviews/20261130-css-tidy-sol/`).

### Completed, 4–15 November 2026

Dates are commit dates; validation counts are those at the time. Where a review is named, a read-only Codex review accepted the change before commit. Rounds and findings are in the journal at `6180174` for tasks 2–14, and in `.local/reports/reviews/20261115-codex-receipts/` for tasks 15–21.

- [x] **1. Budget and queue** — `6611cb0`, 4 November. Authored ceiling raised from 280 to 320 KiB; packaged gzip stays 64 KiB per page; one shared bundle, because a split probe did not justify splitting. [Budget rule](roadmap.md#acceptance-budgets).
- [x] **2. Recorded observations** — `e79082b`, `a5a84cd`, 4 November. O-1 timeline refresh shift fixed (at most 2 px); FE-4 lazy disclosure population not adopted, per-character text scans replaced (200-row maximum-text validation 5–9× faster); P4.5 focus move attributed to a pointer click on `main`. Node 434, Python 427/413/14 skipped. Evidence: `.local/reports/frontend/20261104-observations/`. Codex review.
- [x] **2a. UX review batch A** — `035343b`, 5 November. Styling and copy (O1, O2, O8, O9, G5, G6, D6); no SQL or API change. Node 438. Evidence: `.local/reports/frontend/20261105-ux-review/ux-review-20261105/`.
- [x] **2b. UX review batch B** — 5–7 November: B1 failure path `21006f6`, B2 History `afe1f63`, B3 overview `76493e6`, B4 shell and density `4edfefc`, each with Codex review; integration pass `7e8a26f` (packaged build, local SSISDB, 1440/853/390 px, both themes, request counts per screen). Not done: History Folder/Project pickers and a larger default row count (B2); an ISO preview beside the date inputs and proportional duration bars (B4). Node 476. Evidence: `.local/reports/frontend/20261105-ux-review/ux-batch-b1-01/` to `ux-batch-b-integration-01/`.
- [x] **3. P5.1 change detection** — `ecc5324`, integration run `55a1908`, 7 November; P5.2 decision record `aec4339`, 8 November. A bounded seed and poll and one owned in-process detector, disabled by default; four Codex rounds for P5.1, three for P5.2. Poll work is bounded by the window and the tracked lists, not the catalog ([SQL work](API_ACCEPTANCE.md#p51b-change-detection-sql-work-7-november-2026)); design and documented limits in [the plan](MODERNIZATION_PLAN.md#production-live-updates). Reader identity and representative volume NOT RUN. Evidence: `.local/reports/backend/20261107-p51-change-detection/`.
- [x] **4. UX review batch C** — 8 November: C1 package filter API `d4ffa47`, C2 overview package filter `963a752`, C3 detail estimate `9090b0c`, C4 running-row estimates `bf7c772`, each with Codex review; C5 integration pass `72e673a`, a local check without a separate review. Active-run estimates are opt-in (`API_ACTIVE_ESTIMATES_ENABLED`) with a per-process cache, by the user's choice after measurement. SQL work: [C1](API_ACCEPTANCE.md#c1-package-filter-sql-work-8-november-2026), [C3](API_ACCEPTANCE.md#c3-detail-estimate-sql-work-8-november-2026), [C4](API_ACCEPTANCE.md#c4-list-page-estimate-sql-work-8-november-2026). One live fixture run confirmed detail and list estimates through the API; their rendering during a run is NOT RUN. Python 481/457/24 skipped, native 24, Node 487. Evidence: `.local/reports/frontend/20261108-c5-integration/`. `9b16c7c` closed the queue.
- [x] **5. Field-test range adjustments** — `063e4fb`, 11 November, from office testing. `HOUR_SPAN` defaults to 24 hours; a Last 180 days preset appears only when `API_MAX_RANGE_HOURS` is at least 4320; the Hour timeline is disabled when the range has more hours than `API_MAX_TIMELINE_BUCKETS`. Node 489. A 180-day range on a large catalog is NOT RUN.
- [x] **6. Review batch G, browser reader tolerance** — `2c6fe68`, 11 November (N-01, N-02). The readers accept a row whose status changed during the read and names matched under the catalog collation. Node 490. A live race is NOT RUN. Codex review.
- [x] **7. Review batch A, backend correctness** — `f56df01`, 12 November (R-01, part of R-07). Elapsed time on later pages follows the request clock; a page that repeats an execution ID fails safely. Python 482/458/24 skipped. A running execution on a later page is NOT RUN. Codex review.
- [x] **8. Review batch B, skip link and fragments** — `3771a1c`, 14 November (R-02). The skip link and fragment-only history entries no longer reload a screen. Node 494. Codex review.
- [x] **9. Review batch C, configuration and error mapping** — `3edda46`, 14 November (R-09, part of R-08). Startup validates `CONNECTION_STRING` and `DEBUG`; a missing driver or catalog object maps to `database_configuration`, which the browser does not retry; readiness answers 503 outside SSISDB. Python 485/461/24 skipped, Node 498. A permission-denied login, an offline or restoring database and the rendered message against a misconfigured server are NOT RUN. Codex review.
- [x] **10. Review batch D, cleanups and detector hardening** — `c0d3dc0`, 14 November (R-12, R-16, R-17, N-05, N-06, N-12). Unused code removed; the detector reseeds and backs off on malformed poll rows; seed and poll bindings have one owner; the WSGI module has a test. Python 490/466/24 skipped, native change suite 7, Node 491. Codex review.
- [x] **11. Review batch H, narrower recompilation** — `a44ef35`, 14 November (N-03, R-04). Four of ten `OPTION (RECOMPILE)` hints removed from the execution-list SQL. [Record](API_ACCEPTANCE.md#batch-h-execution-list-recompile-narrowing-14-november-2026), re-measured in 19. Codex review.
- [x] **12. Reversed timings keep their rows** — `34bfe8e`, 14 November (R-03, decision D4 option A). A row whose end precedes its start gets a NULL duration and sort key and a warning log instead of failing the page. [Record](API_ACCEPTANCE.md#reversed-duration-sort-key-14-november-2026). Python 495/471/24 skipped, Node 493. A browser check of such a row is NOT RUN (none on the local catalog). Codex review.
- [x] **13. OpenAPI examples through the browser readers** — `2581a9c`, 14 November (R-10). The new test found that OpenAPI allowed zero to seven fractional digits in output timestamps; it now requires seven, as the contract and server do. Node 508. Native API responses were not validated against the tightened schema. Codex review.
- [x] **14. Document drift and ignore rules** — `7caf427`, 14 November (N-08, R-18). Five statements corrected; `.gitignore` replaced by a short project file with the same ignored set. Codex review. `a740f17` recorded both reviews below.
- [x] **15. Composition root and detail screen** — `b717d50`, 14 November (R-19, part of R-11). `app.js` holds the start logic and `detail-screen.js` the detail assembly; six tests. Node 514. Codex review.
- [x] **16. `tzdata` 2026.6** — `7672278`, 14 November (part of R-23). Only Cuba's offsets differ; one timeline test moved to a date valid in both versions. [Installation](installation.md#configure) names the server's and the browser's zone sources. A clean offline install from the wheelhouse was not repeated. Evidence: `.local/reports/backend/20261114-tzdata/`. Codex review.
- [x] **17. Overview screen wiring tests** — `4deacd5`, 15 November (part of R-11). Eight tests on the two DOM doubles combined; 22 of 22 mutants of `overview-screen.js` fail them. Node 522. Wiring evidence only: the double proves no browser focus or layout, the filter controls keep their own document object and events do not bubble. Codex review.
- [x] **18. Calculated-sort logging lookup** — `3648ad4`, 15 November (rest of R-07). Two system `LOGGING_LEVEL` rows give a deterministic key and a safe 500 instead of an arbitrary pick. [Record](API_ACCEPTANCE.md#calculated-sort-logging-lookup-14-november-2026). Python 498/473/25 skipped, native 25. Codex review.
- [x] **19. Batch H and reversed-duration figures re-measured** — `edde28b`, 15 November. The first measurement script counted some pyodbc message lists twice; with a corrected collector every conclusion held and the quoted page counts and compile times were replaced. The re-measurement also showed the two kept page-selection hints cost more on a small catalog than they saved. Codex review.
- [x] **20. Page-selection `RECOMPILE` removed** — `6fd1b6f`, 15 November, the user's decision. [Record](API_ACCEPTANCE.md#page-selection-recompile-removal-15-november-2026): on the 19-execution catalog all 30 sorted cases were 64–239 ms faster; some unfiltered pages over 20,000 temporary executions were up to 243 ms slower. If an office catalog shows that, restoring the ordinary page's hint is a one-line change. Codex review.
- [x] **21. History screen wiring tests** — `6180174`, 15 November (rest of R-11). Nine tests; 52 of 52 mutants of `history-screen.js` fail them, against 12 of 43 before. Node 531. Wiring evidence only, not browser focus or layout; not asserted: an immediate refresh on returning to a hidden tab, and `preventDefault` on form submit. Codex review.
### Previous queue

Completed in priority order, 26 October to 3 November.

- [x] **1. C8.2c resource and concurrency acceptance** — `d350af8`, independently reviewed 26 October. [Results and limits](API_ACCEPTANCE.md#c82c-local-resource-results-26-october-2026); HTTP disconnect leaves SQL running until its timeout. This does not close Stage C or approve production capacity.
- [x] **2. Legacy-replacement gaps** — `131fece`, 27 October. G01, G02 and G05 below; [replay](FRONTEND_PARITY.md#g01g02g05-local-integration-26-october-2026).
- [x] **3. Scoped integration review** — `8b51ee2`, independently accepted 27 October. Evidence: `.local/reports/backend/20261027-task3-review/`.
- [x] **4. Standalone History waits for a scope** — `37eae94`, 3 November. Unscoped `/app/history` makes no history request until Load history.

### Legacy-replacement submilestones

On 26 October the user chose full preservation of wildcard history filtering; exact-only replacement is not an accepted workflow change.

| Step | Delivered | Status |
| --- | --- | --- |
| G01 — independent history | `/app/history` with explicit exact/LIKE scope, bounded ID pages and per-package estimates; legacy conversion without a proxy execution | Complete locally |
| G02 — operational labels | Version and authorized SQL server label with independent safe failure | Complete locally |
| G05 — legacy prefix | Prefix-safe legacy links and assets; strict separator-selector aliases decoded once | Complete locally |
| Integration | Parity, contracts and affected BM/WF replay at 1280/768/375 px | Complete locally; accepted under task 3. Evidence: `.local/reports/backend/20261026-legacy-gaps/` |

Sort spills, compilation and the unexplained 11.85-second History sample remain disclosed in [API validation](API_ACCEPTANCE.md#task-3-scoped-follow-up-27-october-2026); R-05 has a candidate cause (plan eviction on this workstation), not proven.

### Task 3 review submilestones

| Step | Scope | Status |
| --- | --- | --- |
| R3.1 — bind and review | Commits `d350af8` and `131fece` with their evidence | Complete |
| R3.2 — reproduce and resolve | Findings, advisories and broad-pattern SQL measurements without changing catalog data, permissions or caches | Complete locally; Retry/terminal focus and legacy-label compatibility fixed |
| R3.3 — verify and close | Regression, native and browser checks, independent re-review, cleanup | Accepted with no required changes. Evidence: `.local/reports/backend/20261027-task3-review/` |

### C8.2c submilestones

| Step | Scope | Status |
| --- | --- | --- |
| C8.2c.1 — define the run | Workload and failure matrix, limits, ownership counts, cleanup | [Run protocol](API_ACCEPTANCE.md#c82c-resource-and-concurrency-protocol) |
| C8.2c.2 — repeated and concurrent replay | Fake-driver, in-process and HTTP replay with ownership counts | Complete locally |
| C8.2c.3 — timeout and cancellation | Driver/server completion and logical cleanup after disconnect, cancel and timeout | Complete for the local administrator; reader and representative-load cases open |
| C8.2c.4 — integration and review | Results, regression and cleanup; scoped independent review | Accepted |

## Baseline and backend foundation

| ID | Status | Delivered scope / remaining condition |
| --- | --- | --- |
| P0a | Complete locally | Workflow/field inventory and local replacement replay; G01/G02/G05 implemented with accepted task 3 review. Environment/cutover gates remain separate. |
| P0b | Awaiting integration | Real SQL 2022 fixtures and legacy Windows-reader HTTP pass; native cleanup-failure observation remains open. |
| B1–B4 | Complete locally | App factory/config isolation, bound query ownership/timeouts, strict legacy inputs/safe errors and legacy query budgets of 6/7/4/5/2. |
| B5a1/B5a2 | Complete locally | Pinned dependencies, native imports and offline installation checked on Windows x64 (originally CPython 3.14.8). The current validated environment is CPython 3.14.10 with pip 26.3 (Next action 30). |
| B5a3a/B5a3b1/B5a3b2 | Complete locally | Native baseline, controlled SSIS fixture deployment and actual Windows-reader legacy replay. |
| B5a/B5a3/B5a3b | Awaiting integration | OBS-02 native cleanup-failure assertion remains `NOT RUN`; successful cleanup and synthetic failures do not close it. |
| B5b/B5b1 | Complete locally | Correlated safe timing/error events, cleanup observation and explicit local exception propagation. |
| B5c | Deferred | Hosting/service/container, production identity/proxy/transport/logs and stream capacity. |

[Backend checklist](BACKEND_CHECKLIST.md): 25/30 full PASS. OBS-02 is partly unobserved; OBS-03's host portion and HOST-01/02/03 remain deferred. These are separate from Stage C acceptance.

## Stage C / read-only API (delivery phase 2)

| ID | Status | Delivered scope |
| --- | --- | --- |
| C1a | Complete locally | Contract, OpenAPI, policy and contract tests. |
| C1b | Complete locally | Native-verified exact datetimeoffset/100-ns timestamps, BIGINT strings and typed serialization. |
| C1c | Complete locally | Shared input/errors/capabilities, metadata and bounded health checks. |
| C2a | Complete locally | Creation-cohort execution pages with authenticated cursors and an upper-ID fence. |
| C2b | Complete locally | All 12 global sorts; ordinary pages selected before enrichment. |
| C3a | Complete locally | Visible folder/project navigation with exact names and IDs. |
| C3b | Complete locally | All-status summary over the selected creation cohort. |
| C3c | Complete locally | Selected-status timeline with IANA/DST buckets and zero filling. |
| C4a | Complete locally | Visible execution metadata and isolated conditional event counts. |
| C4b | Complete locally | Paged executable observations and separate result vocabulary. |
| C4c | Complete locally | Paged child starts, conservative pairing and unknown unidentified-start coverage. |
| C5 | Complete locally | Paged event categories, literal full-source search and bounded returned text. |
| C6 | Complete locally | Independent parameter/override pages and SQL/serializer redaction. |
| C7a | Complete locally | Exact-package history, status scope and bounded ID pages. |
| C7b | Complete locally | Separate estimates from up to five eligible prior visible successes. |
| C8 | In progress | Combined correctness passes; resource, reader and environment gates remain below. |

### Remaining acceptance

| ID / condition | Status | Evidence or next action |
| --- | --- | --- |
| C8.1 | Complete locally | Combined 14-operation contract/native replay under administrator and two impersonated SQL readers. This is not C8.3 sign-in/HTTP evidence. |
| C8.2a | Complete locally | Explicit SQL NULL binding removes measured type-discovery overhead, with typed result/plan comparisons. |
| C8.2b.1 | Complete locally | [Current-catalog baseline](API_ACCEPTANCE.md#c82b1-retained-baseline): 20 cases × 100 WSGI samples, 70 fresh-client requests and 25 SQL diagnostics. |
| C8.2b.2a | Complete locally | [Execution cardinality](API_ACCEPTANCE.md#c82b2a-retained-execution-cardinality-results): 20,000 matches, full/deep/NULL pages, all sorts/directions and existing-reader SQL IO. |
| C8.2b.2b / .2b.R1 | Complete locally; independently accepted 24 October | [Observation/text results](API_ACCEPTANCE.md#c82b2b-observation-and-text-results) and [child pairing](API_ACCEPTANCE.md#c82b2br1-child-pairing-results). Pairing source work stays bounded from 2,000 to 50,000 repeated starts; missing-end scans and heap-fixture candidate selection remain documented limits. |
| C8.2b.2c | Complete locally; independently accepted 24 October | [Summary/timeline/history results](API_ACCEPTANCE.md#c82b2c-aggregate-and-history-results): exact oracles at 2,000/20,000/100,000 executions; bounded prior-success materialization. |
| C8.2b.3 | Complete locally | [Query remedies](API_ACCEPTANCE.md#c82b3-execution-query-remedies): narrow calculated cohorts, cached ID selection/logging and measured event join order; small-catalog tradeoffs retained. |
| C8.2c | Complete locally; independently reviewed 26 October | [Resource/concurrency submilestones](#c82c-submilestones) and [26 October results](API_ACCEPTANCE.md#c82c-local-resource-results-26-october-2026). Four-client acceptance does not establish representative sustained capacity. |
| C8.3 | Planned; required identity/session unavailable | Actual Windows-reader API sign-in/HTTP, hidden/absent equivalence and network timings. Legacy reader replay or administrator impersonation does not substitute. |
| November SQL changes at volume | NOT RUN | 100,000 executions (judged beyond expected use by the user, 14 November) and an office catalog for batch H, the reversed-duration key, the logging lookup and the page-selection hints; also plan reuse across pooled connections over time. |
| OBS-02 | Partly unobserved | Native cleanup-failure observation; use the existing controlled procedure when the condition exists. |
| Reader SHOWPLAN | NOT RUN | Required existing permission is unavailable. Do not grant permissions merely to pass a check. |
| Real active / Scale Out | Incomplete | Observe representative live state/recording behavior; synthetic active responses and local static catalogs do not close this. |
| Transfer/render/network budgets | Open | The 50-row test-network p95 target is not passed. Keep SQL, WSGI, loopback/browser and network measurements distinct. |
| Hosting/streams | Deferred | Existing B5c/HOST gates; no deployment or production stream acceptance. |

The C8.2b.2 parent is complete locally; it does not close the remaining rows. Retain the measured extreme event response of 43,238,902 bytes at 200 rows and the roughly 0.7 s SQL cost of a 1,000-hour timeline over 100,000 executions. Row limits and improved query plans do not establish transfer/render or sustained-resource capacity.

### Review of Stage C — 17 October 2026

The reviewed SQL remedies preserve results and reduce measured work. [API validation](API_ACCEPTANCE.md#sql-remedies-replay-17-october-2026) owns plans, distributions, tradeoffs and selected evidence; the later cardinality/pairing/history records supersede their earlier pending status. No synthetic or impersonated-reader result establishes independent-reader HTTP or production acceptance.

## Phase 3 / first native screen preparation

| Task | Local result |
| --- | --- |
| D1a | Vite source/locked build and prefix-safe packaged assets; deployment requires prebuilt ignored output. |
| D1b | Database-free Flask shell with safe missing/invalid-build behavior. |
| D2a | Same-origin validated API client and metadata bootstrap/teardown. |
| D2b | Exact selection, URL restore, drafts and bounded catalog navigation. |
| D2c | Typed execution list and same-window all-status summary. |
| D2d | Global server order, bounded cursor pages and retained in-memory page paths. |
| D3a | Coalesced in-place manual refresh, safe stale-data handling and preserved view state. |
| D3b | One polling owner, backoff/pause/visibility rules and disposal; controlled lifecycle checks pass. |
| D3c.1 | Available in-app browser workflow, keyboard and responsive checks pass. |
| D3c.2/.3 / parent D3 | Open pending the actual browser conditions below. |

Original design and filter results: `.local/reports/frontend/20261018-stage-d-review/` and `20261022-filter-ux/`.

### Remaining browser acceptance

Unavailable-environment checks remain parked under the 18 October instruction. Start with [the next office run](FRONTEND_ACCEPTANCE.md#next-office-run) for the remaining steps. Frontend acceptance owns the procedures; this table owns status.

**Office receipt, 16 November 2026 (user report):** sensitive parameter values were redacted; native popovers opened one at a time and their keyboard shortcuts worked; Copy succeeded through the Clipboard API; the pinned `pyodbc` 5.3.0 worked with ODBC Driver 17. These subcases are complete for the reported run and removed from the next-office worksheet.

**Office receipt, 17 November 2026 (user report):** steps 1–3 of the [next office run](FRONTEND_ACCEPTANCE.md#next-office-run) were completed on Windows 10 22H2. Step 1: the environment was recorded; Windows 11 is to be tested later. Step 2: the whole screen walkthrough, including the keyboard shortcuts, real interaction with the native date/time calendar popup and 125% browser zoom. Step 3: real tab switches; the refresh behaviour works as intended after batch C (`153fc79`). The report does not say which VIS-02/VIS-03 delay or denial fixtures were available, so those subcases are not claimed. Browser zoom does not establish 150% system scaling.

**Office receipt, 18 November 2026 (user report):** steps 1–3 completed; the report does not say whether Windows 11 was included. Step 5, CACHE-01: after the browser's Back button the Overview refreshed, with auto refresh enabled or disabled, and auto refresh paused before opening an execution was on again after Back. The browser therefore built a fresh document; the retained-document path was not obtained. Step 6: 150% Windows display scaling with 100% browser zoom works. The office policy requires the latest Edge, but the full tested browser version, OS/profile, deployed revision and SQL identity were not recorded. The broader browser/reader matrix and office validation of `pyodbc` 5.5.0 (R-23) remain open.

**Office receipt, 24 November 2026 (user report):** environment Windows 10 Enterprise 22H2, Python 3.11, Chrome 158, server creation range 2026-01-01 to today. Auto refresh stays paused across the browser's reload button (the first page load still shows its own refresh, as intended). Steps 1–3 completed. The step 5 note repeated the 18 November text by mistake (the user, 24 November); that run confirmed pause across reload. Back with a paused page was confirmed in the later 30 November and 1 December runs. Step 6: 150% Windows scaling works. Status 6 shows as Ended unexpectedly under the Failed card, in the timeline chart and its bucket table, and with the note on the detail page (Next action 33). That run used Python 3.11. Its installed `pyodbc` version was unrecorded.

**Office receipt, 25 November 2026 (user report):** environment Windows 10 Enterprise 22H2, Python 3.14 in the office venv, Chrome 158 and Edge 157, server creation range 2026-01-01 to today, SQL Server 2022 (Windows build 20348) and SQL Server 2016 (works, but support is not required). Confirmed: auto refresh stays paused across reload; Ended unexpectedly in the Failed card, timeline chart, bucket table and detail note; `.dtsx` added automatically; chart hover keeps the clicked selection; showing and hiding a chart does not reload it. Windows high contrast: everything still works, but some elements (status labels) lose their distinct colours and much text shares one colour (e.g. Parameters). The user closed this check for now; any fixes, and the other complicated accessibility checks, wait for one accessibility batch. One Python test failed in the office (T1 in Next action 36).

**Office receipt, 30 November 2026 (user report):** environment unchanged from 25 November (Windows 10 Enterprise 22H2, Python 3.14, Chrome 158 and Edge 157, creation range 2026-01-01 to today, SQL Server 2022 on Windows build 20348, and SQL Server 2016). Confirmed: with Python 3.14 enforced, the office Python suite passes, 577 tests with 32 skipped (closes T1); a paused Overview stays paused after opening History and going Back, the page reloading on Back as expected. New requests and one bug are in [Next action 41](#next-actions).

**Office receipt, 1 December 2026 (user report):** environment Windows 11 Enterprise 25H2, Python 3.14, Chrome 158 and Edge 158, server creation range 2026-01-01 to today, SQL Server 2022 (Windows build 20348) and SQL Server 2016 (works, but support is not required). Confirmed: a paused Overview stays paused after opening an execution detail and going Back (the report does not say whether the page reloaded); a running execution was observed in the browser (the report marks this line "(L1/L2)"); after Last 180 days, an execution and Back, Custom range shows the expected default dates (L2). The report does not list the step 4 subcases (the current-page change highlight O10, the live estimate, a status change during a read N-01, elapsed time on a later page R-01) or the History × buttons (L1) one by one, so those are not claimed. On 2 December the user added that L1 and L2 had been confirmed earlier and need no further check, and that keeping the pause tested fine again that day.

| Check | Status | Required evidence |
| --- | --- | --- |
| Actual hidden-tab return | Observed in office, 17 November (user report); fixture subcases unconfirmed | VIS-01–03 after batch C: real hidden/visible events; no new hidden polling; an early return preserves the existing due time without a request; an overdue idle return starts exactly one cycle; active work finishes without an extra resync. Preserve pause/denial and one timer; manual Refresh remains immediate. Dispatched visibility events do not count. |
| Cached-document return | Fresh-document return observed in office, 18 November (pause not kept then); Back keeps the pause, from History on 30 November (the page reloaded) and from an execution detail on 1 December (user reports); retained path NOT RUN | CACHE-01: observe `pageshow.persisted: true` followed by one reload, then the new document loading the URL selection at page one with the entry's pause (Q2, Next action 44). Ordinary Back is insufficient. The shells are served `no-store`, and the in-app browser rebuilt the page on Back. CACHE-02 no longer applies |
| Corporate/cross-browser | Office walkthrough complete on Windows 10 22H2, 17 November (user report); the 1 December checks ran on Windows 11 Enterprise 25H2 with Chrome 158 and Edge 158, but the full walkthrough there and the failure paths are NOT RUN | Record the full tested Edge version and environment, then finish BROWSER-01 navigation/selection/paging, remaining keyboard/layout/failure and actual lifecycle checks. Popover mutual dismissal/shortcuts and Clipboard API Copy are already in the office receipt. Include Firefox/Safari only when used. |
| Accessibility and zoom | 150% system scaling and 125% browser zoom observed (17–18 November); Windows high contrast tried on 25 November and closed by the user for now; the rest held for a later accessibility batch | Real 150% system zoom (observed), Windows high contrast, screen readers (also needed for N-10) and reduced motion. |
| A running execution in the browser | Observed in office, 1 December (user report); the four subcases below were not reported one by one and stay unconfirmed | The current-page change highlight (O10), live estimate rendering, a status change during a read (N-01) and elapsed time on a later page (R-01). The local fixture runs end within seconds. |
| Native calendar popup | Observed in office, 17 November (user report) | Real popup interaction in the office browser, with date/time entry and timezone conversion already observed. |
| Complete enabled-resource/reader matrix | Incomplete | Finish the remaining populated event/value cases, real policy/visibility changes and independent-reader matrix. Sensitive-parameter redaction is already in the office receipt for its reported scope; the SQL identity and other matrix cases remain unrecorded. |

## Phase 4 / native execution workflows

P4.1a–P4.7c are complete locally. Current behavior belongs in [the plan](MODERNIZATION_PLAN.md#native-execution-detail-and-section-ownership), [usage](usage.md), [API semantics](API_CONTRACT.md) and the [parity inventory](FRONTEND_PARITY.md); the dated receipts below keep evidence provenance. Later accepted UX changes supersede earlier presentation.

### P4.1a / native execution detail foundation — 18 October 2026

Validated ID/metadata/base-detail shell, explicit empty/denied/failure states and legacy access. Evidence: `.local/reports/frontend/20261018-p4-1a/`.

### P4.1b / detail refresh and overview return — 18 October 2026

Shared refresh ownership, ID replacement, late-result rejection and retained return. Evidence: `.local/reports/frontend/20261018-p4-1b/`. Q2 later replaced retained return with a reload on persisted `pageshow` (Next action 44). Actual hidden/cache behavior remains in the browser gate table.

### P4.1c / overview-to-native-detail integration — 18 October 2026

Overview links, native detail and validated page-one return at root and prefix. Evidence: `.local/reports/frontend/20261018-p4-1c/`. Simulated retention does not establish cached-document acceptance.

### P4.2a / executable observations — 22 October 2026

Lazy, independently paged executable observations with separate invocation, result and timing semantics. Evidence: `.local/reports/frontend/20261022-p4-2a/`; workload evidence belongs to C8.2b.2b.

### P4.2b / child observations — 23 October 2026

Lazy child observations with exact identity, independent paging, conservative recording state and unknown coverage. Evidence: `.local/reports/frontend/20261023-p4-2b/` and `20261024-package-calls/`. The original package-call native replay was unavailable (`503 / SQLSTATE 08001`).

### P4.3 — searchable events — 24 October 2026

Category and literal search, independent paging, truncation/coverage and shared cancellation. Evidence: `.local/reports/frontend/20261024-p4-3/`. The full enabled/reader/environment matrix remains open.

### P4.4a — parameters — 24 October 2026

Lazy parameters with type, flag, value, sensitive, policy, NULL and empty distinctions. Evidence: `.local/reports/frontend/20261024-p4-4a/`; real policy/reader coverage remains separate.

### P4.4b — property overrides — 24 October 2026

Independent override pages with exact paths, sensitivity, policy clearing and cursor resets. Evidence: `.local/reports/frontend/20261024-p4-4b/`; the real policy/reader matrix remains open.

### P4.5 — package history — 24 October 2026

Exact authorized package history, independent status/ID pages, actual versus estimated timing and execution navigation. Evidence: `.local/reports/frontend/20261024-p4-5/`. The unattributed focus move was later attributed to a pointer click inside `main` ([follow-up observations](#follow-up-observations)).

### P4.6a — overview timeline — 24 October 2026

Lazy creation-cohort timeline with calendar/DST, zero/maximum, keyboard and error/race checks. The 1,000-bucket fixture response is 163,264 bytes; 361 ms to idle locally is not render time or network p95. Evidence: `.local/reports/frontend/20261024-p4-6a/`.

### P4.6b — history visualization — 24 October 2026

Loaded-page actual/estimate charts add no requests or timers; all 200 loaded rows stay keyboard-selectable. Evidence: `.local/reports/frontend/20261024-p4-6b/`.

### P4.7 submilestones

#### P4.7a — workflow and bookmark inventory — 25 October 2026

`fb684ea`: eight legacy route families, fields, actions, intentional differences and BM/WF cases in [the inventory](FRONTEND_PARITY.md). It establishes the inventory, not runtime parity.

#### P4.7b — supported bookmark mapping — 25 October 2026

`1f32f4f`: bounded opt-in conversion, explicit unsupported choices and prefix-safe destinations. Evidence: `.local/reports/frontend/20261025-p47b/`; [mapping rules](FRONTEND_PARITY.md#p47b-translation-contract) are authoritative.

#### P4.7c — local workflow integration — 25 October 2026

`ef133e3`: SQL-blocked packaged WF-01–07 and bookmark round trips, request budgets, 21 page/viewport combinations and keyboard checks. P0a closes with G03 fixed and G01/G02/G05 retained. Evidence: `.local/reports/frontend/20261025-p47c/`; [local replay](FRONTEND_PARITY.md#p47c-local-integration). This is not native reader/workload or cutover acceptance.

## Accepted reviews

Acceptance applies to the named candidate and scope, not to every environment gate.

### Backend review fixes

The 20 October patch (`f7a9cb7`) addressed Host validation, guarded API logging conversion, cursor secrets and HTTP-status classification. The 23 October follow-up was accepted in round 003 on `5c6b024`.

| Follow-up batch | Commit | Accepted result |
| --- | --- | --- |
| 1 | `91dce8a` | Legacy system-only guarded logging conversion and safe unknown levels; zero-safe running-history estimates. |
| 2 | `58311d2` | Fetch Metadata isolation/response headers and loopback compose publication. |
| 3 | `5c6b024` | Listed-first event/logging reads, one created-date aggregation and removal of the external font stylesheet. |

Evidence: `.local/reports/backend/20261023-review-fixes-r001/` to `r003/`. Large real catalogs with reader joins, sustained concurrency, other browser engines and Docker/hosting remain outside that acceptance.

### Frontend reviews and UX

| Task / batch | Final status / commit | Accepted scope |
| --- | --- | --- |
| UX A | Round 002 accepted; `22036ab` | Display-zone formats, durations and concise copy. |
| UX B | Round 003 accepted; `e5f31d3` | Rolling presets, applied filters, linked summaries and server-sort controls. |
| UX C | Round 002 accepted; `986a0fb` | One active detail tab and failure-triage links. |
| UX D | Round 001 accepted; `ee9c7d2` | Stable detail tables, disclosures and compact Events. |
| UX E | Round 001 accepted; `1a1d4f9` | All-known-status history and readable history/timeline charts. |
| UX F1 | Round 001 accepted; `b7148e8` | Refresh/reload geometry and initial reservation; G supersedes feedback-slot presentation. |
| UX F2 | Round 002 accepted; `f972455` | Soft grey light/dark/System themes, pre-paint preference, wide layout and picker keys. Codex audited candidate-bound native evidence; reviewer native replay was not run. |
| UX G | Round 002 accepted; `2e43815` | Layout density, stable gutter, accessible tips and compact status. |
| UX H | Round 002 accepted; `0b3af7f` | Remount options, Retry, one-line timing cells and narrow-screen details. |
| Frontend security/performance batch 1 | Round 001 accepted; `65a43ef` | Strict native CSP, bounded max-limit catalog search and immutable hashed assets. Native CSP/theme/chart checks pass. |
| Frontend security/performance batch 2 | Round 001 accepted; `029201e` | Stop ended-execution polling; preserve manual/section actions; enforce measured size budgets. Native ended execution produced zero automatic reads over 95 s. Running/visibility simulation does not establish genuinely running or actual hidden-tab acceptance. |
| FE-6 section-table refactor | Round 002 accepted; `864ec53` | Shared table lifetime and generic section actions; normal formatting/140-character guard. 413 Node tests, build, 26 focused Python checks and scoped local SSISDB overview/detail evidence pass. |
| Task 3 frontend/API/SQL integration | Accepted 27 October; `d350af8`/`131fece` plus follow-up | History/cursor/estimates, label lifetime/compatibility, prefix/aliases and resource evidence; two reproduced focus issues resolved. Read-only reviewer ran 38 Node/54 Python checks and audited retained local native/browser evidence; reviewer live replay was not run. Receipt: `.local/reports/backend/20261027-task3-review/`. |
| UX review of 5 November, batches B1–B4 and C1–C4 | Codex accepted per batch; `21006f6` to `bf7c772` | See Next actions 2b and 4. Batch A and the B and C integration passes have no separate review receipt. |

Private receipts for the October rounds live in the sibling `collab-contract/runs/` checkout (`rounds/<round>/`); they are not installation prerequisites. Detailed refactor receipts: `.local/reports/frontend/20261025-fe-review/`.

### Follow-up observations

| Observation | Disposition |
| --- | --- |
| FE-4: full hidden event/value/path text is populated in closed disclosures | Measured 4 November: within noise, so no lazy population; per-character text scans replaced (5–9× faster isolated validation and preview). |
| Batch 2 R1-F001: focused Pause/Resume becomes natively disabled at execution end | Closed by task 3: Refresh takes the focus. Actual cached-document/live-execution acceptance remains separate. |
| Refactor O-1: timeline status shifts by about 254 px on refresh | Fixed 4 November for rolling-preset refreshes (at most 2 px); the exact 254 px case did not reproduce. |
| P4.5 focus observation | A pointer click inside the `tabindex="-1"` `main` region; app paths keep focus. No change. |

### Full-project reviews

Layered reviews under [the review process](PROJECT_REVIEW.md), both of `72e673a`; nothing changed in the repository between them. Neither found a P1 or P2.

| Date | Model | P3 | P4 | Tags | Refuted | Report |
| --- | --- | ---: | ---: | --- | --- | --- |
| 9 November 2026 | Claude Opus 5.5 | 6 | 18 | 20 NEW, 2 KNOWN, 1 REGRESSION, 1 PREVIOUSLY-DECLINED | 2 of 33 suspicions | `.local/reports/reviews/20261109-full-review-claude-opus-5-5/` |
| 10 November 2026 | Claude Fable 5.2 | 4 | 8 | 10 NEW, 2 KNOWN | 8 of 53 observations | `.local/reports/reviews/20261110-full-review-claude-fable-5-2/` |

The second review missed 12 of the first review's 24 findings and added 10 of its own, two of them P3 behaviour bugs at the API/browser boundary. Four of its items had been seen in a memory note opened before the process was read; they are counted as KNOWN.

Disposition as of 1 December 2026 (R = 9 November, N = 10 November). [Next actions](#next-actions) holds the fix receipts and the separate 19 November review follow-ups (29–30).

| Findings | Disposition |
| --- | --- |
| N-01, N-02 | Fixed, `2c6fe68` |
| R-01 | Fixed, `f56df01` |
| R-07 | Fixed, `f56df01` (a repeated execution ID fails safely), `3648ad4` (calculated-sort logging lookup) and `8413d7e` (ID and ordinary-sort logging lookup) |
| R-02 | Fixed, `3771a1c` |
| R-09 | Fixed, `3edda46` |
| R-08 | Fixed, `3edda46` (missing driver or object: IM002, IM003, 42S02) and `c6cc559` (query-time `42000` stops automatic retry). Tested connect-time failures remain retryable 503s. A login without SSISDB access, an office reader serving the API and the offline/restoring-after-connect race remain NOT RUN (Next action 44). |
| R-12, R-16, R-17, N-05, N-06, N-12 | Fixed, `c0d3dc0` |
| R-04, N-03 | Fixed, `a44ef35` (four hints) and `6fd1b6f` (the two page-selection hints, the user's decision): the six hints the review proposed are removed; the four event-aggregation hints remain |
| R-03, N-04 | Fixed, `34bfe8e` (decision D4, option A) |
| R-10 | Fixed, `2581a9c`; it also tightened the OpenAPI output timestamp to seven fractional digits |
| R-18, N-08 | Fixed, `7caf427` |
| R-19 | Fixed, `b717d50` |
| R-11 | Fixed, `b717d50`, `4deacd5` and `6180174` (composition root and detail, overview and History screens) |
| R-23 | Fixed locally: `tzdata` 2026.6 (`7672278`) and `pyodbc` 5.5.0 (`4de0622`, Next action 28). The office confirmed 5.3.0 with ODBC Driver 17 on 16 November. Office validation of 5.5.0 remains unreported. |
| R-21, R-22 | Fixed with Next action 22 (decision D3, option A, 15 November) |
| N-10 | Deferred on the user's instruction: the fix needs a screen reader to verify |
| R-06, R-13 | Fixed with Next action 37 (decision D1/Q1, option A, 25 November) |
| R-14 | Open: at cutover (the native event-kind tuple and the two legacy links); Next action 37 left it out |
| R-15 | Open: four estimate SQL implementations (D2); the review recommends keeping them for now |
| N-11 | Fixed with Next action 44 (decision Q7, option A, 1 December) |
| R-05 | Open: plan eviction on the local instance, an environment question first (D7) |
| R-20 | No dedicated task: fold into the next change of the affected tests |
| N-07, N-09 | Fixed with Next action 40 (parsed stylesheet lookups; duplicates merged) |
| R-24 | Previously declined (5 November UX review O8); no action |

## Evidence and documentation maintenance

Documentation was consolidated on 25 October (journals replaced by status and evidence summaries) and again on 15 November (Next action 22): completed tasks became receipts. Full earlier text is in Git. `42ace55:docs/PROGRESS.md` holds the journal through 1 December 2026. `6180174:docs/PROGRESS.md` holds every journal through 15 November 2026, with the review rounds of tasks 2–14 (those of 15–21 are in `.local/reports/reviews/20261115-codex-receipts/`); `864ec53` holds the record through 25 October; `36b48f8` holds the logs from before the 17 October consolidation. Private evidence stays in the ignored reports and sibling review records; none was moved or deleted.

While a task is open its entry may hold submilestones and open checks. When it completes, reduce it to a receipt: commit, outcome in one or two sentences, final validation counts, evidence path, the review, and anything still NOT RUN that no gate table holds. Measurements belong in [API](API_ACCEPTANCE.md) or [frontend](FRONTEND_ACCEPTANCE.md) acceptance and behaviour in the contract, plan or installation guide; link them instead of copying. Record candidate/commit, native versus synthetic conditions, measurement limits and resource cleanup. `Complete locally`, `Accepted`, `Deferred` and `NOT RUN` stay distinct; a written procedure or simulated environment is not a pass.
