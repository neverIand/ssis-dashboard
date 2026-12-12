import { record } from './api.js';

// One change stream per sharing group: browser, origin, application base and PROTOCOL (docs/ARCHITECTURE.md, Live updates, and the
// tab-sharing decision). The visible tab that holds the group's Web Lock leads: only it opens the EventSource, runs the handshake
// timeout, the probe backoff and the HEAD check, and it relays frames and connection state to the group's other tabs
// over a BroadcastChannel. Each tab keeps its own visibility: a hidden tab neither leads nor waits to lead, so no stream
// runs while every tab is hidden, and a tab that returns to view gets a resync before its frames count again.
//
// For each term as leader a tab also holds a lock named for that term, and sends its messages under the same name.
// Before following a message, a tab checks that the term's lock is still held, so a term that has ended is never
// followed, whatever of its messages arrives late. The backoff and a HEAD stop pass to the next leader in the relayed
// state, as far as it heard them: a handover can cost one extra probe, and a stop that a leader had not yet relayed can
// cost one more HEAD (the stated limit in ARCHITECTURE.md). Every new connection opens without a cursor, so with a
// resync (or stale, then polling), and a tab that briefly followed a leader on its way out loses no change.
const PROTOCOL = 2;
export const HANDSHAKE_MS = 10000; // budget 8: the first frame of a connection or reconnection
export const PROBE_BACKOFF_MS = Object.freeze([30000, 60000, 120000, 240000, 300000]); // budget 15
export const CLOSE_GRACE_MS = 1000;
const CLOSED = 2;
const cursorPattern = /^[0-9a-f]{16}:[0-9]{1,18}$/;
const idPattern = /^[1-9][0-9]{0,18}$/;
const phases = ['connecting', 'live', 'reconnecting', 'polling'];
const reasons = [null, 'stale', 'timeout', 'closed', 'invalid', 'forbidden'];
const resyncReasons = ['subscribe', 'cursor', 'detector'];
const waitingPhases = ['connecting', 'reconnecting'];

const only = (value, key) => record(value) && Object.keys(value).length === 1 && Object.hasOwn(value, key);
const isId = value => typeof value === 'string' && idPattern.test(value) && BigInt(value) <= 9223372036854775807n;
const isCount = value => Number.isSafeInteger(value) && value >= 0;
const isTime = value => value === null || Number.isFinite(value);

// A frame's data as the contract allows it (openapi x-events), or null.
export function readFrame(type, data) {
  if (type === 'resync') return only(data, 'reason') && resyncReasons.includes(data.reason) ? { type, reason: data.reason } : null;
  if (type === 'stale') return only(data, 'reason') && data.reason === 'detector' ? { type } : null;
  if (type !== 'changes' || !only(data, 'ids')) return null;
  const { ids } = data;
  if (ids === null) return { type, ids };
  return Array.isArray(ids) && ids.length <= 100 && ids.every(isId) && new Set(ids).size === ids.length
    ? { type, ids: [...ids] } : null;
}

function readState(value) {
  if (!record(value) || !phases.includes(value.phase) || !reasons.includes(value.reason)
      || !(value.epoch === null || (typeof value.epoch === 'string' && value.epoch.length <= 80))
      || (['live', 'reconnecting'].includes(value.phase) && value.epoch === null)
      || ![value.segment, value.attempt].every(isCount) || ![value.nextProbeAt, value.stoppedAt].every(isTime)
      || typeof value.probing !== 'boolean'
      || !(value.cursor === null || (typeof value.cursor === 'string' && cursorPattern.test(value.cursor)))) return null;
  const { phase, reason, epoch, segment, attempt, nextProbeAt, stoppedAt, probing, cursor } = value;
  return { phase, reason, epoch, segment, attempt, nextProbeAt, stoppedAt, probing, cursor };
}

// publish(snapshot) reports this tab's connection state; deliver(frame) asks the page for a refresh. A frame is
// { type: 'resync', reason } or { type: 'changes', ids } with the token to pass to confirm() once a refresh that started
// at or after it has succeeded, and its cursor: the stream's position after it, so a read whose data already reflects
// that position (X-Change-Cursor) needs no other. reason 'join' is this tab's own resync: it joined a group whose
// stream was already live, at the cursor the leader last relayed.
export function createChangeStream({ apiBase, enabled, publish = () => {}, deliver = () => {},
  environment = globalThis, handshakeMs = HANDSHAKE_MS, backoffMs = PROBE_BACKOFF_MS }) {
  const { document, navigator, performance } = environment;
  const url = new URL('changes', new URL(apiBase, environment.location.origin));
  let supported = environment.isSecureContext === true && typeof navigator?.locks?.request === 'function'
    && typeof navigator.locks.query === 'function' && typeof environment.BroadcastChannel === 'function'
    && typeof environment.EventSource === 'function' && typeof environment.crypto?.randomUUID === 'function'
    && typeof performance?.now === 'function';
  const clock = () => performance.now();   // deadlines in this page; relayed times are wall-clock times
  const name = `ssis-dashboard changes v${PROTOCOL} ${url.pathname}`;
  const mark = term => `${name} leader ${term}`;
  let tab = '';
  let disposed = false, visible = document.visibilityState === 'visible';
  let channel = null, request = null, claiming = null, leading = null, terms = 0, retry = null;
  let inbox = Promise.resolve();
  // Bumped when this tab takes the group lock or its visibility changes: a lock check that began before is void. While
  // it claims or leads it checks nothing.
  let generation = 0;
  let source = null, handshake = null, handshakeAt = null, probe = null, check = null, connections = 0;
  let heard = false, waiting = null, waitExpired = false;
  let syncedEpoch = null, joins = 0, coveredEpoch = null, published = '';
  // Whether this tab saw the group unstopped before a stop, or made the stop itself: a page loaded after a stop only
  // ever saw it stopped, and probes once when it leads (the user trying again). Only states a leader relayed or made
  // count, not the view a tab shows while it claims the lead.
  let knewUnstopped = false, stopWitnessed = false;
  // `cursor`: the stream's position after the last frame the leader read on this connection.
  let group = { phase: 'connecting', reason: null, epoch: null, segment: 0, attempt: 0, nextProbeAt: null,
    stoppedAt: null, probing: false, cursor: null };

  // A page callback that throws is reported, never left to break the stream's own state.
  function notify(callback, value) {
    try {
      callback(value);
    } catch (error) {
      environment.reportError?.(error);
    }
  }

  function snapshot() {
    const base = { phase: 'off', reason: null, stopped: false, probing: false, nextProbeAt: null, covered: false,
      leader: false };
    if (!enabled) return { ...base, reason: 'disabled' };
    if (!supported) return { ...base, phase: 'polling', reason: 'unsupported', stopped: true };
    if (disposed) return { ...base, reason: 'disposed' };
    if (!visible) return { ...base, phase: 'hidden' };
    const late = { phase: 'polling', reason: 'timeout' };
    if (!leading && !heard) return { ...base, ...(waitExpired ? late : { phase: 'connecting' }) };
    const { phase, reason, probing, nextProbeAt, epoch } = group;
    // Waiting (to join, connecting or reconnecting) for longer than the handshake timeout is polling, whatever holds
    // up the leader.
    const expired = waitExpired && waitingPhases.includes(phase);
    return { ...(expired ? late : { phase, reason }), stopped: group.stoppedAt !== null, probing, nextProbeAt,
      leader: leading !== null,
      covered: !expired && coveredEpoch !== null && coveredEpoch === epoch && syncedEpoch === epoch
        && (phase === 'live' || phase === 'reconnecting') };
  }

  function report() {
    const state = snapshot();
    const text = JSON.stringify(state);
    if (text !== published) {
      published = text;
      notify(publish, state);
    }
  }

  // The connection, the errors seen on it, and this tab's join, so a refresh begun before any of them changed (or
  // before the tab was hidden) cannot confirm.
  function token() {
    return visible && !disposed && group.phase === 'live' && syncedEpoch !== null && syncedEpoch === group.epoch
      ? `${group.epoch}/${group.segment}/${joins}` : null;
  }

  // One wait per visible stretch without a live or polling state, counted from when it began: joining, then
  // connecting or reconnecting, until the handshake timeout.
  function startWaiting() {
    if (waiting !== null || waitExpired) return;
    waiting = setTimeout(() => {
      waiting = null;
      waitExpired = true;
      report();
    }, handshakeMs);
  }

  function stopWaiting() {
    clearTimeout(waiting);
    waiting = null;
    waitExpired = false;
  }

  function noteStop() {
    if (group.stoppedAt === null) {
      knewUnstopped = true;
      stopWitnessed = false;
    } else if (knewUnstopped) {
      stopWitnessed = true;
    }
  }

  // This tab's view of the group after a change: frames reach the page only while it is visible and synced.
  function apply(frame) {
    if (visible && (leading || heard) && group.phase === 'live' && syncedEpoch !== group.epoch) {
      syncedEpoch = group.epoch;
      joins += 1;
      notify(deliver, { ...(frame?.type === 'resync' ? frame : { type: 'resync', reason: 'join' }), cursor: group.cursor,
        token: token() });
    } else if (frame && visible && syncedEpoch === group.epoch && group.phase === 'live') {
      notify(deliver, { ...frame, cursor: group.cursor, token: token() });
    }
    if (disposed) return;                  // a page callback disposed the stream
    if (coveredEpoch !== null && (coveredEpoch !== group.epoch || !['live', 'reconnecting'].includes(group.phase))) {
      coveredEpoch = null;
    }
    if (!visible) stopWaiting();
    else if (waitingPhases.includes(group.phase)) startWaiting();
    else if (leading || heard) stopWaiting();
    report();
  }

  function post(kind, wire = null) {
    channel.postMessage({ v: PROTOCOL, kind, from: leading?.term ?? tab, ...(kind !== 'hello' && { state: group }),
      ...(wire && { frame: wire }) });
  }

  // The leader's own change: relay it (a frame as the stream sent it), then apply it here.
  function set(changes, frame = null, wire = null) {
    group = { ...group, ...changes };
    noteStop();
    post(wire ? 'frame' : 'state', wire);
    apply(frame);
  }

  // Messages are handled in order. A state or frame is followed only if its sender's term lock is held when the
  // message is handled, and this tab's role and visibility did not change while it checked.
  function receive({ data }) {
    inbox = inbox.then(() => handle(data)).catch(error => environment.reportError?.(error));
  }

  async function handle(data) {
    if (disposed || !record(data) || data.v !== PROTOCOL || typeof data.from !== 'string' || data.from.length > 80
        || data.from === tab || data.from.startsWith(`${tab}.`)) return;
    if (data.kind === 'hello') {
      if (leading) post('state');
      return;
    }
    if (leading || claiming || !['state', 'frame'].includes(data.kind)) return;
    const next = readState(data.state);
    const frame = data.kind === 'frame' && record(data.frame) ? readFrame(data.frame.type, data.frame.data) : null;
    if (!next || (data.kind === 'frame' && (!frame || frame.type === 'stale' || next.phase !== 'live'))) return;
    const began = generation;
    const { held } = await navigator.locks.query();
    if (disposed || leading || generation !== began || !held.some(lock => lock.name === mark(data.from))) return;
    group = next;
    noteStop();
    heard ||= visible;
    apply(frame);
  }

  function stopConnection() {
    source?.close();
    source = null;
    clearTimeout(handshake);
    clearTimeout(probe);
    handshake = handshakeAt = probe = null;
    check?.abort();
    check = null;
  }

  const delay = attempt => backoffMs[Math.min(Math.max(attempt, 0), backoffMs.length - 1)];

  function arm(current) {
    clearTimeout(handshake);
    handshakeAt = clock() + handshakeMs;
    handshake = setTimeout(() => {
      if (source === current) fail('timeout');
    }, handshakeMs);
  }

  function connect() {
    stopConnection();
    const probing = group.phase === 'polling';
    let current;
    try {
      current = source = new environment.EventSource(url.href);
    } catch (error) {
      // A source that cannot be created counts as a closed connection.
      environment.reportError?.(error);
      fail('closed');
      return;
    }
    // `message` is an event without a name, which the stream never sends.
    for (const type of ['resync', 'changes', 'stale', 'message']) {
      current.addEventListener(type, event => onFrame(current, type, event));
    }
    current.addEventListener('error', () => onError(current));
    arm(current);
    set({ phase: probing ? 'polling' : 'connecting', epoch: `${tab}.${++connections}`, segment: 0, probing,
      nextProbeAt: null, cursor: null });
  }

  function onFrame(current, type, event) {
    if (current !== source) return;
    // A first frame after the deadline is a timeout, even when the browser ran the timer late.
    if (handshakeAt !== null && clock() > handshakeAt) {
      fail('timeout');
      return;
    }
    let data = null;
    try { data = JSON.parse(event.data); } catch { /* invalid below */ }
    const frame = readFrame(type, data);
    if (!frame || (type === 'stale' ? event.lastEventId !== '' : !cursorPattern.test(event.lastEventId))) {
      fail('invalid');
    } else if (type === 'stale') {
      fail('stale');
    } else {
      clearTimeout(handshake);
      handshake = handshakeAt = null;
      const refresh = type === 'resync' || frame.ids === null || frame.ids.length > 0;
      set({ phase: 'live', reason: null, attempt: 0, nextProbeAt: null, stoppedAt: null, probing: false,
        cursor: event.lastEventId }, refresh ? frame : null, refresh ? { type, data } : null);
    }
  }

  function onError(current) {
    if (current !== source) return;
    if (current.readyState === CLOSED) {
      // Leaving the page also closes the source: Chromium 156 fires this error just before pagehide. The failure
      // waits, never past the handshake deadline, so a page that is going away disposes the stream instead and the
      // next leader reconnects at once. The connection's token ends now.
      const due = Math.min(CLOSE_GRACE_MS, handshakeAt === null ? Infinity : Math.max(0, handshakeAt - clock()));
      clearTimeout(handshake);
      handshake = setTimeout(() => {
        if (source === current) fail('closed');
      }, due);
      if (group.phase === 'live') set({ phase: 'reconnecting', segment: group.segment + 1 });
    } else if (group.phase === 'live') {
      // A normal end or a lost connection: the same source reconnects with its last event ID.
      arm(current);
      set({ phase: 'reconnecting', segment: group.segment + 1 });
    }
  }

  // Closes the source and polls until the next probe on the backoff; a refusal that EventSource cannot show is told
  // apart by HEAD, whose 401 or 403 stops probing.
  function fail(reason) {
    const term = leading;
    stopConnection();
    set({ phase: 'polling', reason, probing: false, attempt: group.attempt + 1,
      nextProbeAt: group.stoppedAt !== null ? null : Date.now() + delay(group.attempt) });
    if (leading !== term) return;          // a page callback ended the term
    schedule();
    if (reason === 'timeout' || reason === 'closed') checkAdmission();
  }

  function schedule() {
    clearTimeout(probe);
    probe = null;
    if (!leading || group.stoppedAt !== null || group.nextProbeAt === null) return;
    probe = setTimeout(() => {
      probe = null;
      if (leading && group.stoppedAt === null) connect();
    }, Math.max(0, group.nextProbeAt - Date.now()));
  }

  function checkAdmission() {
    const controller = check = new AbortController();
    const timer = setTimeout(() => controller.abort(), handshakeMs);
    environment.fetch(url.href, { method: 'HEAD', mode: 'same-origin', credentials: 'same-origin', cache: 'no-store',
      redirect: 'error', signal: controller.signal })
      .then(response => {
        if (check !== controller || controller.signal.aborted || !leading) return;
        if (response.status === 401 || response.status === 403) {
          set({ reason: 'forbidden', stoppedAt: Date.now(), nextProbeAt: null });
          schedule();
        }
      }, () => {})
      .finally(() => {
        clearTimeout(timer);
        if (check === controller) check = null;
      });
  }

  // The fallback this tab last heard carries over: the next probe time (never further off than the backoff's last step)
  // and a stop it saw happen. A stop it only ever saw in place it tries once.
  function inherit() {
    const now = Date.now();
    const stopped = group.stoppedAt !== null && stopWitnessed;
    const nextProbeAt = stopped || group.nextProbeAt === null ? null
      : Math.min(group.nextProbeAt, now + backoffMs.at(-1));
    const fallback = group.phase === 'polling' && (group.attempt > 0 || stopped);
    group = { ...group, phase: fallback ? 'polling' : 'connecting', reason: fallback ? group.reason : null,
      epoch: null, segment: 0, nextProbeAt, stoppedAt: stopped ? group.stoppedAt : null, probing: false,
      attempt: fallback ? group.attempt : 0, cursor: null };
  }

  function lead() {
    inherit();
    if (group.stoppedAt !== null || (group.nextProbeAt !== null && group.nextProbeAt > Date.now())) {
      set({});
      schedule();
    } else {
      connect();
    }
  }

  // Hidden or disposed: the stream closes and an unfinished probe is abandoned. The state relayed last tells the next
  // leader to repeat that probe after the same step, if it hears it before it leads.
  function resign() {
    const term = leading;                  // the relay below can reach a page callback that disposes the stream
    const abandoned = group.phase === 'polling' && group.probing;
    stopConnection();
    if (abandoned) set({ probing: false, nextProbeAt: Date.now() + delay(group.attempt - 1) });
    leading = null;
    term.release();
  }

  // A takeover that failed: both locks are released, the tab shows polling (with the reason of a fallback it inherited,
  // a stop's included), and it asks for the lock again after the first backoff step.
  function retryLater(error) {
    environment.reportError?.(error);
    if (disposed || !visible) return;
    heard = true;
    group = { ...group, phase: 'polling', reason: group.phase === 'polling' ? group.reason : 'closed', epoch: null,
      probing: false };
    apply(null);
    if (disposed || !visible) return;
    retry = setTimeout(() => {
      retry = null;
      try {
        seek();
      } catch {
        fallBack();                          // a lock request that throws at once, as at start
      }
    }, backoffMs[0]);
  }

  function seek() {
    if (disposed || !visible || leading || request || claiming || retry) return;
    const controller = request = new AbortController();
    navigator.locks.request(name, { signal: controller.signal }, async () => {
      if (request === controller) request = null;
      if (disposed || !visible || controller.signal.aborted) return undefined;
      // The last leader has gone: nothing it sent is followed or covers this tab from now on, and the tab shows the
      // fallback it inherits until its term begins.
      generation += 1;
      heard = true;
      inherit();
      apply(null);
      if (disposed || !visible) return undefined;
      // This term's own lock, held for as long as it leads. Hiding or disposal while it is being granted releases the
      // group lock at once, and the term lock as soon as it arrives; so does a refused request.
      const term = `${tab}.${++terms}`;
      let unmark = null, abandoned = false;
      const marked = new Promise((granted, refused) => {
        navigator.locks.request(mark(term), () => {
          if (abandoned) return undefined;
          granted();
          return new Promise(resolve => { unmark = resolve; });
        }).catch(refused);
      });
      const outcome = await Promise.race([marked.then(() => ({ marked: true }), error => ({ error })),
        new Promise(resolve => { claiming = () => resolve({}); })]);
      claiming = null;
      if (!outcome.marked || disposed || !visible) {
        abandoned = true;
        unmark?.();
        if ('error' in outcome) retryLater(outcome.error);
        return undefined;
      }
      return new Promise(release => {
        leading = { term, release: () => {
          unmark();
          release();
        } };
        try {
          lead();
        } catch (error) {
          // Whatever failed, no stream or lock is left behind.
          stopConnection();
          leading = null;
          unmark();
          release();
          retryLater(error);
        }
      });
    }).catch(() => {
      if (request === controller) request = null;
    });
  }

  function join() {
    seek();
    post('hello');
  }

  function onVisibility() {
    const next = document.visibilityState === 'visible';
    if (disposed || next === visible) return;
    visible = next;
    generation += 1;
    if (visible) {
      try {
        startWaiting();
        join();
      } catch {
        fallBack();
        return;
      }
    } else {
      heard = false;
      syncedEpoch = coveredEpoch = null;
      stopWaiting();
      clearTimeout(retry);
      retry = null;
      request?.abort();
      request = null;
      claiming?.();
      if (leading) resign();
    }
    report();
  }

  // Releases every transport resource: listeners, timers, lock requests, a term and the channel. Runs once: from
  // dispose() or fallBack(), each of which sets `disposed`.
  function shutdown() {
    if (!channel) return;
    document.removeEventListener('visibilitychange', onVisibility);
    stopWaiting();
    clearTimeout(retry);
    retry = null;
    request?.abort();
    request = null;
    claiming?.();
    if (leading) resign();
    syncedEpoch = coveredEpoch = null;
    channel.close();
  }

  // A page refused any part of the transport (a policy or sandbox, a throwing API) polls, as without the API. Nothing
  // it started is left behind, and later callbacks see it as disposed.
  function fallBack() {
    shutdown();
    supported = false;
    disposed = true;
    report();
  }

  if (enabled && supported) {
    try {
      tab = environment.crypto.randomUUID();
      channel = new environment.BroadcastChannel(name);
      channel.addEventListener('message', receive);
      document.addEventListener('visibilitychange', onVisibility);
      if (visible) {
        startWaiting();
        join();
      }
    } catch {
      fallBack();
    }
  }
  report();

  return {
    snapshot,
    token,
    // After a refresh that started with this token has succeeded: true when the token is current, and the stream
    // then covers this tab until its connection changes or falls back to polling.
    confirm(value) {
      if (value === null || value !== token()) return false;
      coveredEpoch = group.epoch;
      report();
      return true;
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      shutdown();
      report();
    },
  };
}
