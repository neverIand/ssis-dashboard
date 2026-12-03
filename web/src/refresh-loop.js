// Scheduling owns one timer; data requests belong to the mounted screen's owner.
//
// With a change stream (P5.3e) a frame asks for a refresh. Frames are counted. The owner reports a full read of its
// page explicitly: begin() when it starts and complete(mark) when it succeeds. That read serves the frames counted at
// its start and confirms the stream token taken then, so a partial, cancelled or failed read serves nothing. A frame
// not yet served makes the next refresh due at once, after the current one, unless a failure's backoff holds; nothing
// runs while paused, hidden, blocked or ineligible. While the stream covers the page and it shows no active row, the
// timed refresh waits the calibration interval.
//
// Every time here is the page's monotonic clock (`now`), so a change of the system clock moves no refresh.
export function createRefreshLoop({ refresh, publish, intervalMs = 30000, maxIntervalMs = 300000,
  calibrationMs = 300000, stream = null, paused = false, visible = true, now = () => performance.now() }) {
  let timer = null, nextAt = null, generation = 0;
  let busy = false, eligible = false, blocked = false, disposed = false, active = true, confirming = false;
  let failures = 0, started = null, lastCompleted = null, lastFull = null, elapsedMs = 0, delayMs = intervalMs;
  let requests = 0, served = 0;

  function snapshot() {
    const mode = disposed || !eligible ? 'idle' : paused ? 'paused' : !visible ? 'hidden'
      : busy ? 'updating' : blocked ? 'blocked' : nextAt !== null ? 'scheduled' : 'idle';
    return { mode, paused, visible, failures, delayMs, nextAt, stream: stream?.snapshot() ?? null };
  }

  function clear() {
    generation += 1;
    if (timer !== null) clearTimeout(timer);
    timer = nextAt = null;
  }

  const runnable = () => !disposed && eligible && !paused && visible && !blocked;
  const notify = () => publish(snapshot());

  const calibrating = () => !failures && !active && stream?.snapshot().covered === true;

  // The wait after a completed refresh: the interval, or the calibration while the stream covers a page with no active
  // row, stretched by a slow refresh. After a failure the backoff runs from the interval.
  function delay() {
    const base = calibrating() ? calibrationMs : intervalMs;
    return Math.min(Math.max(maxIntervalMs, base), Math.max(base, Math.ceil(elapsedMs * 5),
      failures ? intervalMs * 2 ** Math.min(failures - 1, 10) : 0));
  }

  function schedule(at) {
    clear();
    const current = generation;
    nextAt = at;
    timer = setTimeout(() => {
      if (disposed || current !== generation) return;
      timer = nextAt = null;
      if (runnable() && !busy) void refresh();
    }, Math.max(0, at - now()));
  }

  // The next refresh: at once while a frame is not yet served and no failure holds it back, otherwise at `regular`. A
  // timer already set for that time is kept.
  function plan(regular) {
    if (busy || !runnable()) {
      clear();
      return;
    }
    const at = requests > served && !failures ? now() : regular;
    if (timer === null || at !== nextAt) schedule(at);
  }

  // The regular time after the last completed read; the calibration counts from the last successful full read, so a
  // partial read (a timeline, a section) does not postpone it.
  const regularAt = () => (calibrating() && lastFull !== null ? lastFull : lastCompleted) + delayMs;

  return {
    snapshot,
    update({ busy: nextBusy, eligible: nextEligible, failed = false, retryable = true, active: nextActive = true }) {
      if (disposed) return snapshot();
      const finished = busy && !nextBusy;
      if (nextBusy && (!busy || started === null)) started = now();
      busy = nextBusy;
      eligible = nextEligible;
      active = nextActive;
      if (finished) {
        lastCompleted = now();
        elapsedMs = started === null ? 0 : Math.max(0, lastCompleted - started);
        started = null;
        failures = failed ? failures + 1 : 0;
        blocked = failed && !retryable;
        delayMs = delay();
        plan(regularAt());
      } else if (busy || !runnable()) clear();
      else if (timer === null) plan(now() + delayMs);
      return snapshot();
    },
    // A full read of the owner's page starts: it will serve the frames counted so far and confirm today's token.
    begin() {
      return { requests, token: stream?.token() ?? null };
    },
    // That read succeeded. Call it before the update that ends the read, which plans the next refresh.
    complete(mark) {
      if (disposed) return;
      served = Math.max(served, mark.requests);
      lastFull = now();
      if (mark.token === null) return;
      confirming = true;
      try {
        stream.confirm(mark.token);
      } finally {
        confirming = false;
      }
    },
    // A frame asks for a refresh: now if one could run, after the current one, or at the backoff's next retry.
    request() {
      if (disposed) return;
      requests += 1;
      if (!busy && runnable() && !failures) schedule(now());
    },
    // The stream's state changed: coverage sets how long the next timed refresh waits and which read it counts from.
    // A refresh already due (a frame, a resume) stays due. A change from complete() is left to the owner's next update.
    streamChanged() {
      if (disposed || confirming) return;
      delayMs = delay();
      if (!busy && runnable() && lastCompleted !== null && !(nextAt !== null && nextAt <= now())) {
        plan(Math.max(now(), regularAt()));
      }
      notify();
    },
    // The read in flight was abandoned (its section closed): its time does not stretch the next wait.
    abandon() {
      started = null;
    },
    // The failure behind a backoff is gone (a failed timeline was closed): the next refresh is due as after a success,
    // the calibration included.
    clearBackoff() {
      if (disposed || (!failures && !blocked)) return;
      failures = 0;
      blocked = false;
      delayMs = delay();
      if (!busy && runnable() && lastCompleted !== null) plan(Math.max(now(), regularAt()));
    },
    // A new scope: the timing starts again, but the last successful full read still dates the calibration until the
    // next one.
    reset() {
      clear();
      failures = 0;
      blocked = false;
      started = lastCompleted = null;
      elapsedMs = 0;
      delayMs = intervalMs;
    },
    setPaused(value) {
      if (disposed || paused === value) return;
      paused = value;
      clear();
      if (!paused) {
        blocked = false;
        failures = 0;
        if (runnable() && !busy) schedule(now());
      }
      notify();
    },
    togglePaused() { this.setPaused(!paused); },
    setVisible(value) {
      if (disposed || visible === value) return;
      visible = value;
      clear();
      if (runnable() && !busy) plan(lastCompleted === null ? now() : Math.max(now(), regularAt()));
      notify();
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      clear();
    },
  };
}
