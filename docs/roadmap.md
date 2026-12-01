# Roadmap

Scope authority for modernization on `dev-next`. [Progress](PROGRESS.md) owns completion status and the task queue; [the plan](MODERNIZATION_PLAN.md) owns architecture; [the documentation index](README.md) identifies the other canonical documents.

## Current product

The retained Flask/Jinja dashboard and native `/app/` screens coexist over public `SSISDB.catalog.*` views. The native read-only API/UI provides exact scope/date/status filters, bounded server-sorted pages, in-place refresh, execution detail tabs, searchable events, redacted values, independent exact/LIKE package history with catalog name suggestions and timeline/duration charts. Supported legacy bookmarks can opt into native destinations. Operational labels and prefix-safe legacy coexistence have local coverage and accepted scoped integration review; environment acceptance remains gated.

Current scope is project deployment and monitoring. Legacy `msdb` storage, package start/stop/rerun, SQL Agent administration and unrelated automation are excluded.

## Modernization

1. Preserve deterministic configuration, owned database resources, timeouts and safe errors.
2. Maintain a documented read-only `/api/v1` contract with typed data, access/redaction policy, global sorting and bounded pagination.
3. Use vanilla ES modules and authored CSS, targeting APIs that reached Baseline by the end of 2025 without older-browser polyfills (user decision, 15 November 2026). The native pages require Baseline 2025 browsers: Chrome/Edge 143, Firefox 146, Safari 26.2 or later (user decision, 16 November 2026). Vite is allowed for development/builds; ship prebuilt assets. Chart/table libraries are allowed only when their complexity is justified by accessibility, maintenance, size and lifecycle benefits, with licensing reviewed.
4. Preserve execution filters, detail/observations, searchable events, parameters/overrides, history and charts, recording intentional differences from legacy behavior.
5. Update data in place without reloading the page, preserving selection, order, paging, scroll, focus and chart state.
6. Deliver production live updates through shared SSISDB change detection and SSE initially; use WebSockets only for a concrete bidirectional requirement. Include reconnect/resync, heartbeats, bounded queues, visible connection state and polling fallback.
7. Validate parity, permissions, builds, database work, resources, stream/proxy capacity and rollback before retiring legacy.

Hosting remains on hold under the 15 October 2026 instruction: B5c, HOST-01/02/03, production identity/proxy/HTTPS/logging and stream capacity are deferred. Unavailable-environment acceptance remains parked under the 18 October instruction. Local application/SQL/fixture work may continue, but these holds do not turn unobserved conditions into passes or authorize shared deployment. Vite HMR and data-only polling do not satisfy production streaming.

## Next priorities

The [task queue](PROGRESS.md#next-actions) owns checkbox status, bounded submilestones and evidence. Phases 0–4 are delivered locally, with the office feedback rounds of 16–30 November; their environment gates stay open. P5.1 change detection is committed, and the P5.2 decision record is revised (20 November). A loopback-only, default-off stream prototype on the development server is measured (22 November); the native pages do not use it yet. The shared paging helper (D1) and the packaged-only size budget (D6) were decided on 25–26 November.

On 1 December 2026 the user set the work before Phase 5:

1. **Open items:** the rest of R-08 (permission errors were retried), the retained-document checkpoint code (Q2) and Fetch Metadata for API routes (Q7, N-11). The user chose the recommended options on 1 December; progress is in [Next action 44](PROGRESS.md#next-actions).
2. **Load baseline:** measure per-screen load (bytes, requests, timings; cold and warm cache) on a local machine before splitting, so the same run can be repeated after it.
3. **Code splitting:** split the bundle and set the split budget rule ([acceptance budgets](#acceptance-budgets)) before live-update client code lands.
4. **Documentation compaction:** reduce completed Progress entries to receipts again, fix stale statements, and shorten the usage guide to what the screens do not already show.
5. **Optional review:** a full-project review, when the user asks for one.

Then Phase 5. A chart library stays on hold (Progress Next action 34, J5); any candidate except a very small one needs a lazy chunk, so it follows code splitting.

Environment-blocked gates (C8.3, reader SHOWPLAN, real active/Scale Out, actual browser conditions, hosting) keep their holds. The later feature ideas below still need their own priority decision.

## Delivery phases

| Phase | Deliverable and exit condition |
| --- | --- |
| 0 — baseline | Workflow/field parity, intentional differences and real query/identity baseline. |
| 1 — backend | Factory/configuration, pinned runtime, owned resources, safe failures and legacy adapter. |
| 2 — Stage C API | Read-only operations, typed SQL/JSON, bounded pages, access/redaction and workload/resource/reader acceptance. |
| 3 — first native screen | Overview/filter/list/navigation, in-place refresh and actual lifecycle acceptance; [D1a–D3c status](PROGRESS.md#phase-3--first-native-screen-preparation). |
| 4 — parity | Detail/sections/charts, keyboard/responsive behavior and supported URL mapping. [Local delivery](PROGRESS.md#phase-4--native-execution-workflows) and [replacement gaps](FRONTEND_PARITY.md#remaining-gaps-and-documentation-work) are distinct from independent environment acceptance. |
| 5 — live updates (next) | SSE from the shared change detector to Overview, execution detail and History, with reconnect/resync, heartbeats, bounded queues, visible connection state and polling fallback, per [the P5.2 record](MODERNIZATION_PLAN.md#production-live-updates). Implemented and measured on the development server first; production stream acceptance and capacity stay under the hosting hold until the user lifts it. |
| Alpha | The project formally enters alpha when Phase 5 is complete. Alpha does not change the default homepage, retire legacy pages, lift the hosting hold or close environment gates. Its entry checklist is the user's decision. |
| 6 — tree view | A tree view, its scope to be decided by the user before work starts. It must respect observation/paging limits rather than infer missing execution relationships. |
| 7 — cutover | Prebuilt install, resolved parity/load/host gates, bookmark decisions, rollback rehearsal and explicit default-route switch, then obsolete UI/assets removal. |

## Acceptance budgets

The 50-row execution-page test-network p95 below one second remains a measurement target; list pages are capped at 200 rows. Measure calculated sorts separately. The loopback prototype is measured ([receipt](API_ACCEPTANCE.md#p52-stream-prototype-22-november-2026)); set detector load/latency, queues/replay and concurrent stream/API budgets during Phase 5. Keep SQL, in-process WSGI, TCP/browser and production measurements distinct.

The user-facing budget is what one native page loads. The enforced ceiling is **64 KiB (65,536 bytes)** packaged gzip: under `dashboard/static/app/`, sum per-file deterministic gzip-9 bytes (`mtime=0`) of all recursive `.js`/`.css` files, including `theme-init.js`, chunks and selected libraries. After `npm --prefix web run build`, `python -m unittest tests.test_frontend_assets` checks the ceiling and the above-ceiling failure boundary. Authored size is reported, not enforced: the user dropped the authored JS+CSS ceiling (last 320 KiB) on 26 November 2026, because the build strips comments and whitespace and gzip absorbs repetition, so authored bytes are not what users download. `python -m tests.source_size` prints both totals; the authored figure counts UTF-8 bytes of all `.js`/`.css` under `web/src`, including whitespace, blank lines and legal comments, without ordinary comments. The 140-character JS line guard preserves normal source formatting. Each frontend milestone records its authored and packaged deltas, so sudden source growth stays visible. [Progress](PROGRESS.md#accepted-reviews) owns measured totals and review receipts; the ceiling does not establish network latency.

The build is one entry bundle shared by overview, detail and History; hashed assets are cached as immutable, so moving between screens downloads nothing further. A 4 November probe split per screen: initial gzip loads became about 32 KB (overview), 36 KB (detail) and 26 KB (History), versus 49 KB unsplit, at the cost of more requests and about 4 KB more across all three. On 30 November the packaged total was 58,264 of 65,536 bytes, so splitting is now scheduled before Phase 5 ([next priorities](#next-priorities)); the split shape and the ceiling for lazy chunks are decisions for the user. When splitting, change the packaged check to each screen's initial closure (entry, static imports, CSS and `theme-init.js`) with lazy chunks counted separately.

## Later

- Improve duration forecasting after reliable history and basic estimates; advanced models remain optional.
- Revisit richer table/chart interactions and clearer package-call navigation when measured use justifies them. The tree view is Phase 6.
- Package reruns remain a possible separate product discussion, requiring a new write/identity scope; they are outside the current read-only roadmap.
