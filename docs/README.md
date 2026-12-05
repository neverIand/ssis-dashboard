# Documentation

Start with [progress](PROGRESS.md) for current status, open work and decisions waiting on the user.

| Task | Document |
| --- | --- |
| Scope, principles, phases and what comes next | [Roadmap](roadmap.md) |
| Modules, design decisions, live updates, budgets, hosting and rollback | [Architecture](ARCHITECTURE.md) |
| Status, open work, acceptance gates and the completed index | [Progress](PROGRESS.md) |
| Install, configure, build, run, test and manage local artifacts | [Installation](installation.md) |
| Use the native screens | [Using the dashboard](usage.md) |
| Build an API client | [API contract](API_CONTRACT.md), [OpenAPI](openapi.yaml) |
| Run browser, API, SQL, legacy and office checks; read recorded results | [Acceptance](ACCEPTANCE.md) |
| Legacy pages, native replacement and bookmark mapping | [Legacy reference](legacy.md) |
| Build controlled SSIS packages and reader fixtures | [Fixture guide](SSIS_FIXTURE_PROJECT_GUIDE.md) |
| Review the whole project with a newly released model | [Full-project review](PROJECT_REVIEW.md) |

The [opt-in native SQL suite](../tests/native/README.md) supplies query regressions, not reader or production acceptance.

Keep status in progress only, and link to the owning document instead of copying it. Link by heading, not by task number. Earlier full texts are in Git: the documents before the 4 December 2026 compaction at `718fb00`, and older journals at `42ace55`, `6180174`, `864ec53` and `36b48f8`. Private evidence stays in the ignored `.local/` folders.
