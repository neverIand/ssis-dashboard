---
name: local-tidy
description: Tidy the ignored .local folder. Inventory it, move evidence that tracked files still point to out of .local/tmp, archive the finished tmp runs into a verified ZIP with a SHA-256 manifest, delete them through organize-local.py, and write a receipt. Only when the user asks to clean up or tidy .local.
disable-model-invocation: true
---

# .local tidy

One run cleans `.local` from a reviewed inventory. Follow `AGENTS.md`, [local artifacts](../../../docs/installation.md#local-artifacts) and `.local/README.md`. The earlier receipts in `.local/reports/maintenance/` (22 October consolidation, 8 and 22 November tmp cleanups) are the model. Keep one plan step per stage below. Use `.local/venv314/Scripts/python.exe` with `-B` for every script, so no new `__pycache__` appears between preview and apply.

## What may and may not be removed

- **Removed in this run.** The user's request to tidy `.local` covers both of these:
  - finished `.local/tmp/<task>-<run>/` folders (no `.active` anywhere inside), after archiving and verification, because the archive keeps every byte and folder and the receipt says how to restore a run;
  - `__pycache__` folders under `.local`, which are regenerable bytecode and so the one exception to archiving. They pass `check-plan` only with `--allow-pycache`, after you have read the paths it lists.
- **Never removed or replaced:**
  - working environments and configuration: `venv314/`, `python-3.14.10/`, `backend-validation/*.cfg`, `ssis-fixture/`, `recovery/`;
  - the offline `npm-cache/`;
  - kept evidence: `reports/`, `backend-validation/runs/` and `archive/` (except tmp scratch archives, below);
  - another session's `.active` run;
  - anything outside `.local`.

  Report such items as candidates instead, with size and reason. Act on them only with the user's explicit word for each. Refreshing `npm-cache/` needs a download, which needs its own permission.
- **Tmp scratch archives expire once their work is pushed** (the user's rule, 2 December 2026). An archive is a `tmp-*.zip` in a `reports/maintenance/<date>-…/` folder. Step 6 deletes it only after asking the user, because a deleted archive cannot be restored. Evidence records under `reports/` stay even after their issue is fixed: receipts point to them, reviews compare against them, and decisions rest on them.
- Never delete anything else without a verified archive, and never follow links or junctions (the scripts refuse or skip them). The scripts guard against mistakes such as links, markers, wrong names and files changed since packing. They do not guard against another process swapping folders for junctions while they run, so run a tidy only when nothing else is writing to `.local`. If the scripts changed, run `python -B -I .claude/skills/local-tidy/selftest.py <tidy run>` first. Its cases create their own uniquely named throwaway runs and remove only those.

## 0. Start

- Require `.local/tools/organize-local.py`; if it is missing, stop and say so.
- Create `.local/tmp/local-tidy-<YYYYMMDD>-<NN>/` with `.active` (the run dir) and `.local/reports/maintenance/<YYYYMMDD>-local-tidy/` (the receipt dir).
- Check for running processes that may own a tmp run (another session, a server started from it). The `.active` markers only cover runs that set them.

## 1. Inventory

- Run `python -B -I .claude/skills/local-tidy/inventory.py <run>`. It writes `inventory.md` and `inventory.json`: sizes per top-level folder, each tmp run (size, newest change, `.active`, tracked files that name it) and the `__pycache__` folders.
- Also search the memory notes, if this client has them, for `.local/tmp/` paths of the runs you will archive. Note them for step 5.

## 2. Keep what is still referenced

For each tmp run that a tracked file names:

1. Copy the named files (and anything they need to be read) to the matching `.local/reports/<topic>/<YYYYMMDD>-<task>/` folder. Use `reviews/` for review rounds and briefs, and `backend/`, `frontend/` or `maintenance/` for evidence. Reuse an existing folder for that task when there is one.
2. Point the tracked file at the new path.

Then check the remaining runs for evidence a receipt would need but that is not yet under `reports/`, such as final review rounds, measurement outputs or the user's source documents. Copy it the same way. Run `.local/tools/check-docs.py`.

## 3. Show the plan

Tell the user, briefly:
- which runs will be archived, with their size;
- what was copied to `reports/` and which tracked paths changed;
- the candidates outside tmp (step "What may and may not be removed").

If the user asked only to tidy `.local`, go on with the tmp runs and caches. Wait for their word on any candidate.

## 4. Archive, verify, delete

If no tmp run is left to archive and only `__pycache__` folders remain, skip items 1 and 4. Instead, after the preview run `python -B -I .claude/skills/local-tidy/archive_tmp.py check-cache-plan <plan>`, which passes only for a plan that deletes nothing but `__pycache__` folders (all listed). Then apply.


1. `python -B -I .claude/skills/local-tidy/archive_tmp.py pack <receipt dir> tmp-<first date>-<last date>.zip <run> [<run> …]`. It refuses active runs and links, reads every member back against the manifest and rehashes the originals. Leave the tidy run itself out.
2. Close the tidy run's own work under `<run>`, so nothing changes after the preview.
3. `python -B .local/tools/organize-local.py --preview`. It plans to delete every tmp run without `.active` and every `__pycache__`; it skips this tidy run because of its marker.
4. `python -B -I .claude/skills/local-tidy/archive_tmp.py check-plan <zip> <manifest> <plan>`, adding `--allow-pycache` only after reading any `__pycache__` paths it lists. It re-verifies the ZIP. It also fails on any other deletion target, on `archive_runs` or `empty_runs`, and on a run that differs from the archive. It must PASS.
5. Immediately: `python -B .local/tools/organize-local.py --apply <plan>`. If apply refuses because something changed since the preview, preview again and run the same check (`check-plan`, or `check-cache-plan` for a cache-only tidy) on the new plan before applying it. Never edit a plan or reuse an old one.

## 5. Record

- Write `<receipt dir>/README.md` in the style of the earlier receipts:
  - the date and the user's request;
  - before and after sizes;
  - the archive name, size, SHA-256 and file count;
  - the plan and its PASS result;
  - what was copied to `reports/` and which references changed;
  - the candidates left for the user;
  - the restore command (`Expand-Archive <zip> -DestinationPath .local/tmp/restored`).
- If you keep memory notes and your own rules allow it, update those that pointed into archived runs. Update `.local/README.md` only if the folder layout changed.
- Copy the inventory into the receipt dir and remove the tidy run's `.active`. Leave the tidy run itself in `tmp/`; the next tidy archives it like any other run. Never delete it directly.
- Changes to tracked files (moved references) get the usual Codex gpt-6.2-sol review at max effort. Then commit them if the user has a standing rule to commit accepted work; otherwise ask. A run that changed only ignored files needs no commit.

## 6. Expire pushed scratch archives

1. Run `python -B -I .claude/skills/local-tidy/expire.py list`. It first verifies each `tmp-*.zip` against the manifest beside it, then sorts it into one of three groups:
   - **pushed:** the manifest records a clean tree (`clean: true`: every tracked file's content matches HEAD, with no untracked file and no stash, whatever the local git configuration hides), the ZIP's own SHA-256, and a `head` commit hash that the branch's remote-tracking upstream contains. Packing in step 4 records all three. The upstream is read locally, so fetch or push first if it may be stale.
   - **needs the user's confirmation:** an older archive without that record, or one packed with uncommitted work. The script cannot prove the work is pushed. It shows the newest commit at or before the packing second and the first commit strictly after it, and whether the upstream contains both, as evidence for the user.
   - **keep:** the branch has no remote-tracking upstream; the manifest is missing, unreadable or malformed; the ZIP does not match it or cannot be read; or the repository names the archive (in the index, HEAD, the upstream, the working tree or an untracked file that is not ignored).
2. Tell the user which archives are pushed and which need confirmation, with their sizes and the evidence, and that deletion cannot be undone. Wait for their yes; each archive in the second group needs it explicitly.
3. Run `python -B -I .claude/skills/local-tidy/expire.py delete --user-confirmed <archive> […]`, naming only archives the user said yes to, each written exactly as `list` prints it. It refuses to run without the flag, and it never deletes an archive that `list` would keep, so a wrong "pushed" can mislead a decision but never delete anything by itself. It re-checks each one and stops before changing anything if the ZIP or `README.md` is read-only or the README is not UTF-8. It renames the ZIP aside, writes the README with an "Expired" note (size, SHA-256, reason) added as a new file over the old one, then deletes the ZIP. If a step fails, it puts back the ZIP and the README's exact previous bytes, or says what it could not put back. Keep the manifest, which still lists what was inside.
