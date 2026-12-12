import assert from 'node:assert/strict';
import test from 'node:test';
import { CLOSE_GRACE_MS, createChangeStream, HANDSHAKE_MS, PROBE_BACKOFF_MS, readFrame } from '../src/change-stream.js';

const START = 1_000_000;
const GROUP = 'ssis-dashboard changes v2 /app/api/v1/changes';
const mark = tab => `${GROUP} leader ${tab}`;
const cursor = sequence => `0123456789abcdef:${sequence}`;
const flush = () => new Promise(resolve => setImmediate(resolve));
const aborted = () => new DOMException('Aborted.', 'AbortError');

// One browser profile: Web Locks and BroadcastChannel shared by its tabs, every EventSource and HEAD request recorded.
// Locks are granted and messages delivered on separate microtasks; `network.holdMessages` keeps messages back, so the
// lock can reach the next tab before the last leader's messages do.
function browser(t) {
  t.mock.timers.enable({ apis: ['setTimeout', 'Date'], now: START });
  const locks = new Map(), channels = new Set(), sources = [], heads = [], held = [], heldQueries = [], heldGrants = [];
  const errors = [];
  // lateAnswers: an answer already on its way when the request is aborted still arrives. holdQueries keeps lock checks
  // from answering; holdGrant(name) keeps a lock from being granted; skew moves every page's monotonic clock.
  const network = { lateAnswers: false, holdMessages: false, holdQueries: false, holdQueriesOf: null, holdGrant: null,
    skew: 0 };
  let clients = 0;

  function grant(entry) {
    if (entry.holder || !entry.queue.length) return;
    const waiter = entry.holder = entry.queue.shift();
    Promise.resolve().then(() => waiter.callback({ name: entry.name })).then(waiter.resolve, waiter.reject)
      .finally(() => {
        if (entry.holder !== waiter) return;
        entry.holder = null;
        grant(entry);
      });
  }

  class Locks {
    constructor(client) { this.client = client; }
    request(name, options, callback) {
      if (typeof options === 'function') [options, callback] = [{}, options];
      const { signal } = options;
      return new Promise((resolve, reject) => {
        if (signal?.aborted) return reject(aborted());
        const entry = locks.get(name) ?? { name, holder: null, queue: [] };
        locks.set(name, entry);
        const waiter = { client: this.client, callback, resolve, reject };
        signal?.addEventListener('abort', () => {
          const index = entry.queue.indexOf(waiter);
          if (index < 0) return;      // a granted lock is not released by its signal
          entry.queue.splice(index, 1);
          reject(aborted());
        });
        const enqueue = () => {
          entry.queue.push(waiter);
          queueMicrotask(() => grant(entry));
        };
        if (network.holdGrant?.(name)) heldGrants.push(enqueue); else enqueue();
      });
    }
    // A snapshot taken now, answered now or (holdQueries) later.
    query() {
      const snapshot = {
        held: [...locks.values()].filter(entry => entry.holder).map(entry => ({ name: entry.name, mode: 'exclusive' })),
        pending: [...locks.values()].flatMap(entry => entry.queue.map(() => ({ name: entry.name, mode: 'exclusive' }))),
      };
      if (!network.holdQueries && network.holdQueriesOf !== this.client) return Promise.resolve(snapshot);
      return new Promise(resolve => heldQueries.push(() => resolve(snapshot)));
    }
  }

  class Channel {
    constructor(name, client) {
      Object.assign(this, { name, client, listeners: [], closed: false });
      channels.add(this);
    }
    addEventListener(type, listener) { if (type === 'message') this.listeners.push(listener); }
    postMessage(data) {
      if (this.closed) throw new DOMException('Closed.', 'InvalidStateError');
      const copy = structuredClone(data);
      for (const other of channels) {
        if (other === this || other.name !== this.name) continue;
        const send = () => {
          if (!other.closed && !other.client.crashed) other.listeners.forEach(listener => listener({ data: structuredClone(copy) }));
        };
        if (network.holdMessages) held.push({ sender: this.client, send }); else queueMicrotask(send);
      }
    }
    close() {
      this.closed = true;
      channels.delete(this);
    }
  }

  class Source {
    constructor(url, client) {
      Object.assign(this, { url, client, readyState: 0, handlers: new Map(), created: Date.now() });
      sources.push(this);
    }
    addEventListener(type, handler) {
      if (!this.handlers.has(type)) this.handlers.set(type, []);
      this.handlers.get(type).push(handler);
    }
    close() { this.readyState = 2; }
    dispatch(type, event) { for (const handler of this.handlers.get(type) ?? []) handler(event); }
    send(type, data, id) {
      this.readyState = 1;
      this.dispatch(type, { data: typeof data === 'string' ? data : JSON.stringify(data), lastEventId: id });
    }
    resync(sequence = 1, reason = 'subscribe') { this.send('resync', { reason }, cursor(sequence)); }
    changes(ids, sequence = 2) { this.send('changes', { ids }, cursor(sequence)); }
    stale() { this.send('stale', { reason: 'detector' }, ''); }
    fail(readyState = 0) {
      this.readyState = readyState;
      this.dispatch('error', {});
    }
  }

  function tab({ visible = true, enabled = true, environment: overrides = {}, ...options } = {}) {
    const client = { id: ++clients, crashed: false };
    const listeners = new Set();
    const document = {
      visibilityState: visible ? 'visible' : 'hidden',
      addEventListener(type, listener) { if (type === 'visibilitychange') listeners.add(listener); },
      removeEventListener(type, listener) { listeners.delete(listener); },
    };
    const states = [], frames = [];
    const id = `00000000-0000-4000-8000-${String(999999 - client.id).padStart(12, '0')}`;
    const environment = {
      isSecureContext: true, location: { origin: 'https://dash.test' }, document,
      navigator: { locks: new Locks(client) },
      performance: { now: () => Date.now() - START + network.skew },
      reportError: error => errors.push(error),
      BroadcastChannel: class extends Channel { constructor(name) { super(name, client); } },
      EventSource: class extends Source { constructor(url) { super(url, client); } },
      // Later tabs get lower IDs, so nothing depends on the order of tab IDs.
      crypto: { randomUUID: () => id },
      fetch(url, init) {
        let settle;
        const promise = new Promise((resolve, reject) => { settle = { resolve, reject }; });
        const head = { url, init, client, at: Date.now(), settled: false,
          respond(status) { head.settled = true; settle.resolve({ status }); },
          reject() { head.settled = true; settle.reject(new TypeError('Failed to fetch')); } };
        init.signal.addEventListener('abort', () => {
          head.aborted = true;
          if (!head.settled && !network.lateAnswers) settle.reject(aborted());
        });
        heads.push(head);
        return promise;
      },
      ...overrides,
    };
    const stream = createChangeStream({ apiBase: '/app/api/v1/', enabled, environment,
      publish: state => states.push(state), deliver: frame => frames.push(frame), ...options });
    const setVisible = value => {
      document.visibilityState = value ? 'visible' : 'hidden';
      for (const listener of [...listeners]) listener();
    };
    const handle = {
      client, stream, states, frames, environment, id, listeners: () => listeners.size,
      get state() { return stream.snapshot(); },
      show: () => setVisible(true),
      hide: () => setVisible(false),
      // A tab the browser ended without pagehide: its locks return and it receives and sends nothing more.
      crash() {
        client.crashed = true;
        for (const entry of locks.values()) {
          entry.queue = entry.queue.filter(waiter => waiter.client !== client);
          if (entry.holder?.client === client) {
            entry.holder = null;
            grant(entry);
          }
        }
        for (const source of sources) if (source.client === client) source.close();
      },
    };
    t.after(() => stream.dispose());
    return handle;
  }

  return {
    tab, sources, heads, channels, network, errors,
    releaseQueries() {
      network.holdQueries = false;
      network.holdQueriesOf = null;
      heldQueries.splice(0).forEach(answer => answer());
    },
    grantHeld() {
      network.holdGrant = null;
      heldGrants.splice(0).forEach(enqueue => enqueue());
    },
    open: () => sources.filter(source => source.readyState !== 2),
    last: () => sources.at(-1),
    // A final non-200 response: EventSource closes for good, and the module fails it after the close grace.
    refuse() {
      sources.at(-1).fail(2);
      t.mock.timers.tick(CLOSE_GRACE_MS);
    },
    // Advances the clock, then lets the work it started finish.
    async tick(ms) {
      t.mock.timers.tick(ms);
      await flush();
    },
    holder: () => locks.get(GROUP)?.holder?.client,
    queued: () => [...locks.values()].filter(entry => entry.name === GROUP)
      .reduce((count, entry) => count + entry.queue.length + (entry.holder ? 1 : 0), 0),
    // Held messages, delivered in the order posted, or with the later sender first. One sender's messages always keep
    // their order, as BroadcastChannel guarantees.
    release(order = 'posted') {
      const messages = held.splice(0);
      const senders = [...new Set(messages.map(({ sender }) => sender))];
      if (order === 'reversed') senders.reverse();
      for (const sender of senders) for (const message of messages) if (message.sender === sender) message.send();
      network.holdMessages = false;
    },
    // Something else holds a lock (a leader that never answers, or a sender's leader lock).
    hold(name) {
      let release;
      const entry = locks.get(name) ?? { name, holder: null, queue: [] };
      locks.set(name, entry);
      entry.queue.unshift({ client: { id: 0 }, callback: () => new Promise(resolve => { release = resolve; }),
        resolve() {}, reject() {} });
      grant(entry);
      return () => release();
    },
    // A channel of the group that is no tab of this module, to post crafted messages.
    outsider(from = 'outsider') {
      const channel = new Channel(GROUP, { crashed: false });
      return { post: message => channel.postMessage({ v: 2, from, ...message }), close: () => channel.close() };
    },
  };
}

const live = { phase: 'live', reason: null, epoch: 'x.1', segment: 0, attempt: 0, nextProbeAt: null, stoppedAt: null,
  probing: false, cursor: '0123456789abcdef:1' };

test('readFrame accepts only the contract frames', () => {
  assert.deepEqual(readFrame('resync', { reason: 'cursor' }), { type: 'resync', reason: 'cursor' });
  assert.deepEqual(readFrame('changes', { ids: null }), { type: 'changes', ids: null });
  assert.deepEqual(readFrame('changes', { ids: [] }), { type: 'changes', ids: [] });
  assert.deepEqual(readFrame('changes', { ids: ['5', '9223372036854775807'] }), { type: 'changes', ids: ['5', '9223372036854775807'] });
  assert.deepEqual(readFrame('stale', { reason: 'detector' }), { type: 'stale' });
  for (const [type, data] of [
    ['resync', { reason: 'join' }], ['resync', { reason: 'subscribe', extra: 1 }], ['resync', null],
    ['changes', { ids: ['5', '5'] }], ['changes', { ids: ['05'] }], ['changes', { ids: [5] }],
    ['changes', { ids: ['9223372036854775808'] }], ['changes', { ids: Array.from({ length: 101 }, (_, i) => String(i + 1)) }],
    ['changes', {}], ['changes', { ids: 'all' }], ['stale', { reason: 'other' }], ['message', { reason: 'detector' }],
  ]) assert.equal(readFrame(type, data), null, `${type} ${JSON.stringify(data)}`);
});

test('with the flag off a tab takes no lock, opens nothing and reports off', async t => {
  const b = browser(t);
  const one = b.tab({ enabled: false });
  await flush();
  assert.equal(one.state.phase, 'off');
  assert.equal(one.state.reason, 'disabled');
  assert.equal(b.sources.length + b.channels.size + b.queued(), 0);
  await b.tick(PROBE_BACKOFF_MS.at(-1) * 3);
  assert.equal(b.sources.length + b.heads.length, 0);
});

test('without a secure context or one of the APIs each tab polls and never probes', async t => {
  const b = browser(t);
  for (const environment of [{ isSecureContext: false }, { navigator: {} }, { navigator: { locks: { request() {} } } },
    { BroadcastChannel: undefined }, { EventSource: undefined }, { crypto: {} }, { performance: undefined },
    // A channel or tab ID the page is refused (full-review R-04) is the same as none.
    { BroadcastChannel: class { constructor() { throw new DOMException('Unavailable', 'SecurityError'); } } },
    { crypto: { randomUUID() { throw new Error('Unavailable'); } } }]) {
    const one = b.tab({ environment });
    await flush();
    assert.deepEqual(one.state, { phase: 'polling', reason: 'unsupported', stopped: true, probing: false,
      nextProbeAt: null, covered: false, leader: false });
    assert.equal(one.stream.token(), null);
  }
  await b.tick(PROBE_BACKOFF_MS.at(-1) * 3);
  assert.equal(b.sources.length + b.channels.size + b.queued() + b.heads.length, 0);
});

test('a transport that fails while joining, at start or on return, polls and leaves nothing behind', async t => {
  // Full-review R-04: a lock request or the hello that throws at once rolls back the channel, listener and timers.
  const b = browser(t);
  const denied = { request() { throw new DOMException('Denied', 'SecurityError'); },
    query: async () => ({ held: [], pending: [] }) };
  const hidden = b.tab({ visible: false });          // only lends its channel class; it never joins
  const mute = class extends hidden.environment.BroadcastChannel {
    postMessage() { throw new DOMException('Unavailable', 'InvalidStateError'); } };
  hidden.stream.dispose();
  for (const environment of [{ navigator: { locks: denied } }, { BroadcastChannel: mute }]) {
    const one = b.tab({ environment });
    await flush();
    assert.deepEqual(one.state, { phase: 'polling', reason: 'unsupported', stopped: true, probing: false,
      nextProbeAt: null, covered: false, leader: false });
    assert.equal(one.listeners(), 0);
  }
  await b.tick(PROBE_BACKOFF_MS.at(-1) * 3);
  assert.equal(b.sources.length + b.channels.size + b.queued(), 0);

  const later = b.tab({ visible: false });
  await flush();
  later.environment.navigator.locks = denied;
  later.show();
  await flush();
  assert.equal(later.state.reason, 'unsupported');
  assert.equal(later.listeners(), 0);
  await b.tick(PROBE_BACKOFF_MS.at(-1) * 3);
  assert.equal(b.sources.length + b.channels.size + b.queued(), 0);
});

test('a single tab leads, opens one stream and reports refresh requests with a token', async t => {
  const b = browser(t);
  const one = b.tab();
  await flush();
  assert.equal(b.open().length, 1);
  assert.equal(b.last().url, 'https://dash.test/app/api/v1/changes');
  assert.deepEqual(one.state, { phase: 'connecting', reason: null, stopped: false, probing: false, nextProbeAt: null,
    covered: false, leader: true });
  assert.equal(one.stream.token(), null);
  b.last().resync();
  assert.equal(one.state.phase, 'live');
  assert.equal(one.frames.length, 1);
  const [{ type, reason, token }] = one.frames;
  assert.deepEqual({ type, reason }, { type: 'resync', reason: 'subscribe' });
  assert.equal(token, one.stream.token());
  assert.equal(one.state.covered, false);
  assert.equal(one.stream.confirm('other'), false);
  assert.equal(one.stream.confirm(token), true);
  assert.equal(one.state.covered, true);
  b.last().changes(null, 2);
  b.last().changes(['7', '9'], 3);
  b.last().changes([], 3);
  assert.deepEqual(one.frames.slice(1).map(({ type: kind, ids }) => ({ kind, ids })),
    [{ kind: 'changes', ids: null }, { kind: 'changes', ids: ['7', '9'] }]);
  assert.equal(b.heads.length, 0);
});

test('budget 8: no opening frame within 10 s closes the stream, polls and checks admission with HEAD', async t => {
  const b = browser(t);
  const one = b.tab();
  await flush();
  const first = b.last();
  await b.tick(HANDSHAKE_MS - 1);
  assert.equal(first.readyState, 0);
  assert.equal(one.state.phase, 'connecting');
  await b.tick(1);
  assert.equal(first.readyState, 2);
  assert.deepEqual(one.state, { phase: 'polling', reason: 'timeout', stopped: false, probing: false,
    nextProbeAt: START + HANDSHAKE_MS + PROBE_BACKOFF_MS[0], covered: false, leader: true });
  assert.equal(b.heads.length, 1);
  const [head] = b.heads;
  assert.equal(head.url, 'https://dash.test/app/api/v1/changes');
  assert.deepEqual({ ...head.init, signal: undefined }, { method: 'HEAD', mode: 'same-origin', credentials: 'same-origin',
    cache: 'no-store', redirect: 'error', signal: undefined });
  head.respond(503);
  await flush();
  assert.equal(one.state.stopped, false);
  await b.tick(PROBE_BACKOFF_MS[0] - 1);
  assert.equal(b.sources.length, 1);
  await b.tick(1);
  assert.equal(b.sources.length, 2);
  assert.equal(one.state.phase, 'polling');
  assert.equal(one.state.probing, true);
});

test('budget 8: a refusal near the deadline does not extend the handshake, and ends the token at once', async t => {
  const b = browser(t);
  const one = b.tab();
  await flush();
  await b.tick(HANDSHAKE_MS - 10);
  b.last().fail(2);                       // refused 10 ms before the deadline
  await b.tick(9);
  assert.equal(one.state.phase, 'connecting');
  await b.tick(1);
  assert.deepEqual([one.state.phase, one.state.reason], ['polling', 'closed']);
  // A probe that opened with resync and is then refused: its token is gone before the grace ends.
  b.heads.at(-1).respond(200);
  await b.tick(PROBE_BACKOFF_MS[0]);
  b.last().resync();
  const token = one.frames.at(-1).token;
  b.last().fail(2);
  assert.equal(one.stream.token(), null);
  assert.equal(one.stream.confirm(token), false);
  assert.equal(one.state.phase, 'reconnecting');
  await b.tick(CLOSE_GRACE_MS);
  assert.equal(one.state.phase, 'polling');
});

test('budget 15: probes follow 30, 60, 120, 240 and 300 s, one at a time, and a live stream resets the backoff', async t => {
  const b = browser(t);
  b.tab();
  await flush();
  const step = async (gap) => {
    b.refuse();
    assert.equal(b.open().length, 0);
    b.heads.at(-1).respond(200);
    await flush();
    const count = b.sources.length;
    await b.tick(gap - 1);
    assert.equal(b.sources.length, count, `nothing before ${gap} ms`);
    await b.tick(1);
    assert.equal(b.sources.length, count + 1, `a probe at ${gap} ms`);
    assert.equal(b.open().length, 1);
  };
  for (const gap of [30000, 60000, 120000, 240000, 300000, 300000, 300000]) await step(gap);
  b.last().resync();
  await step(PROBE_BACKOFF_MS[0]);
  assert.equal(b.heads.filter(head => head.aborted).length, 0);
});

test('HEAD 401 or 403 stops probing; other results keep the backoff', async t => {
  for (const [status, stopped] of [[401, true], [403, true], [404, false], [500, false], [200, false], [null, false]]) {
    await t.test(String(status), async t => {
      const b = browser(t);
      const one = b.tab();
      await flush();
      b.refuse();
      if (status === null) b.heads[0].reject(); else b.heads[0].respond(status);
      await flush();
      assert.equal(one.state.stopped, stopped);
      assert.equal(one.state.reason, stopped ? 'forbidden' : 'closed');
      assert.equal(one.state.nextProbeAt, stopped ? null : START + CLOSE_GRACE_MS + PROBE_BACKOFF_MS[0]);
      await b.tick(PROBE_BACKOFF_MS.at(-1) * 4);
      assert.equal(b.sources.length, stopped ? 1 : 2);
    });
  }
});

test('a HEAD answer is ignored once a newer probe started or the tab was hidden', async t => {
  const b = browser(t);
  b.network.lateAnswers = true;
  const one = b.tab();
  await flush();
  b.refuse();
  const late = b.heads[0];
  await b.tick(PROBE_BACKOFF_MS[0]);
  assert.equal(late.aborted, true);
  late.respond(403);
  await flush();
  assert.equal(one.state.stopped, false);
  b.refuse();
  const hidden = b.heads[1];
  one.hide();
  assert.equal(hidden.aborted, true);
  hidden.respond(403);
  one.show();
  await flush();
  assert.equal(one.state.stopped, false);
  // A HEAD that never answers is abandoned after the handshake timeout.
  await b.tick(PROBE_BACKOFF_MS[1]);
  b.refuse();
  const silent = b.heads.at(-1);
  await b.tick(HANDSHAKE_MS);
  assert.equal(silent.aborted, true);
});

test('stale closes the stream and polls without HEAD; the first probe follows 30 s later', async t => {
  const b = browser(t);
  const one = b.tab();
  await flush();
  b.last().resync();
  one.stream.confirm(one.frames[0].token);
  b.last().stale();
  assert.equal(b.open().length, 0);
  assert.deepEqual(one.state, { phase: 'polling', reason: 'stale', stopped: false, probing: false,
    nextProbeAt: START + PROBE_BACKOFF_MS[0], covered: false, leader: true });
  assert.equal(b.heads.length, 0);
  assert.equal(one.frames.length, 1);
  await b.tick(PROBE_BACKOFF_MS[0]);
  assert.equal(b.open().length, 1);
});

test('a frame outside the contract ends the stream without HEAD', async t => {
  for (const send of [
    source => source.send('resync', '{', cursor(1)),
    source => source.send('resync', { reason: 'subscribe' }, 'not-a-cursor'),
    source => source.send('changes', { ids: ['1', '1'] }, cursor(1)),
    source => source.send('changes', { ids: null, more: true }, cursor(1)),
    source => source.send('stale', { reason: 'detector' }, cursor(1)),
    source => source.send('message', { reason: 'subscribe' }, cursor(1)),
  ]) {
    await t.test(String(send), async t => {
      const b = browser(t);
      const one = b.tab();
      await flush();
      send(b.last());
      assert.equal(b.open().length, 0);
      assert.equal(one.state.reason, 'invalid');
      assert.equal(one.frames.length, 0);
      assert.equal(b.heads.length, 0);
    });
  }
});

test('a normal end reconnects the same source; coverage survives it and a new token is needed to confirm', async t => {
  const b = browser(t);
  const one = b.tab();
  await flush();
  const source = b.last();
  source.resync();
  const first = one.frames[0].token;
  one.stream.confirm(first);
  source.fail(0);
  assert.equal(one.state.phase, 'reconnecting');
  assert.equal(one.state.covered, true);
  assert.equal(one.stream.token(), null);
  await b.tick(1000);
  source.changes([], 5);
  assert.equal(one.state.phase, 'live');
  assert.equal(one.frames.length, 1);
  assert.equal(one.state.covered, true);
  assert.notEqual(one.stream.token(), first);
  assert.equal(one.stream.confirm(first), false, 'the old token no longer confirms');
  assert.equal(one.state.covered, true);
  assert.equal(b.sources.length, 1);
  // A reconnection that brings no frame within 10 s falls back to polling.
  source.fail(0);
  await b.tick(HANDSHAKE_MS - 1);
  assert.equal(one.state.phase, 'reconnecting');
  source.fail(0);
  await b.tick(1);
  assert.equal(one.state.phase, 'polling');
  assert.equal(one.state.reason, 'timeout');
  assert.equal(one.state.covered, false);
  assert.equal(source.readyState, 2);
  assert.equal(b.heads.length, 1);
});

test('polling ends only after a refresh that started with the probe and saw no later error', async t => {
  const b = browser(t);
  const one = b.tab();
  await flush();
  b.last().stale();
  await b.tick(PROBE_BACKOFF_MS[0]);
  const probe = b.last();
  assert.equal(one.state.probing, true);
  probe.resync(1);
  assert.equal(one.state.phase, 'live');
  const token = one.frames.at(-1).token;
  probe.fail(0);
  assert.equal(one.stream.confirm(token), false);
  probe.changes([], 1);
  assert.equal(one.stream.confirm(token), false);
  assert.equal(one.state.covered, false);
  assert.equal(one.stream.confirm(one.stream.token()), true);
  probe.stale();
  assert.equal(one.state.covered, false);
  assert.equal(one.stream.token(), null);
});

test('budget 16: two tabs share one stream; the follower joins with a resync and takes over at once', async t => {
  const b = browser(t);
  const a = b.tab();
  await flush();
  const follower = b.tab();
  assert.equal(follower.state.phase, 'connecting');
  await flush();
  assert.equal(b.open().length, 1);
  assert.equal(a.state.leader, true);
  assert.equal(follower.state.leader, false);
  b.last().resync();
  await flush();
  assert.equal(follower.state.phase, 'live');
  assert.deepEqual(follower.frames.map(({ type, reason }) => [type, reason]), [['resync', 'subscribe']]);
  assert.equal(follower.stream.confirm(follower.frames[0].token), true);
  b.last().changes(null);
  await flush();
  assert.deepEqual(follower.frames.map(({ type }) => type), ['resync', 'changes']);
  assert.equal(follower.frames[1].token, follower.stream.token());
  // Each frame carries the stream position after it, the leader's and the relayed alike.
  assert.deepEqual([...a.frames, ...follower.frames].map(frame => frame.cursor), [cursor(1), cursor(2), cursor(1), cursor(2)]);

  const first = b.last();
  a.hide();
  assert.equal(first.readyState, 2);
  assert.equal(a.state.phase, 'hidden');
  await flush();
  assert.equal(Date.now(), START, 'the handover needs no timer');
  assert.equal(b.open().length, 1);
  assert.equal(b.last().client, follower.client);
  assert.equal(follower.state.leader, true);
  assert.equal(follower.state.phase, 'connecting');
  assert.equal(follower.state.covered, false);
  b.last().resync(1);
  await flush();
  assert.equal(follower.frames.at(-1).type, 'resync');
  assert.equal(a.frames.length, 2, 'a hidden tab gets no frames');
  b.last().changes(null, 4);
  await flush();
  assert.equal(follower.frames.at(-1).cursor, cursor(4));
  const frames = follower.frames.length;
  b.last().fail();                         // the connection drops; the same source reconnects with id 4
  await flush();
  assert.equal(follower.state.phase, 'reconnecting');
  b.last().changes([], 4);                 // nothing new: no refresh, and the position stays
  await flush();
  assert.equal(follower.state.phase, 'live');
  assert.equal(follower.frames.length, frames);

  a.show();
  assert.equal(a.state.phase, 'connecting');
  await flush();
  assert.equal(a.state.phase, 'live');
  assert.deepEqual(a.frames.slice(2).map(({ type, reason, cursor }) => [type, reason, cursor]), [['resync', 'join', cursor(4)]]);
  assert.equal(a.stream.confirm(a.frames.at(-1).token), true);
  assert.equal(b.open().length, 1);
});

test('a tab that returns to the same live stream gets a new token, so a refresh begun before it hid cannot confirm', async t => {
  const b = browser(t);
  b.tab();
  const follower = b.tab();
  await flush();
  b.last().resync();
  await flush();
  const before = follower.stream.token();
  assert.ok(before);
  follower.hide();
  follower.show();
  await flush();
  assert.equal(follower.frames.at(-1).reason, 'join');
  assert.notEqual(follower.stream.token(), before);
  assert.equal(follower.stream.confirm(before), false);
  assert.equal(follower.state.covered, false);
  assert.equal(follower.stream.confirm(follower.frames.at(-1).token), true);
});

test('budget 16: six tabs hold exactly one stream through handovers and none while all are hidden', async t => {
  const b = browser(t);
  const tabs = [];
  for (let index = 0; index < 6; index++) {
    tabs.push(b.tab());
    await flush();
    assert.equal(b.open().length, 1);
  }
  b.last().resync();
  await flush();
  assert.ok(tabs.every(one => one.state.phase === 'live'));
  assert.deepEqual(tabs.map(one => one.state.leader), [true, false, false, false, false, false]);
  for (let index = 0; index < 5; index++) {
    const leader = tabs.find(one => one.state.leader);
    leader.stream.dispose();
    await flush();
    assert.equal(b.open().length, 1, `after handover ${index + 1}`);
    assert.equal(tabs.filter(one => one.state.leader).length, 1);
    b.last().resync();
    await flush();
  }
  const last = tabs.find(one => one.state.leader);
  last.hide();
  await flush();
  assert.equal(b.open().length, 0);
  assert.equal(b.queued(), 0);
  await b.tick(PROBE_BACKOFF_MS.at(-1) * 2);
  assert.equal(b.open().length, 0);
  last.show();
  await flush();
  assert.equal(b.open().length, 1);
});

test('hidden tabs never wait for the lock, so the last visible leader leaves no stream behind', async t => {
  const b = browser(t);
  const a = b.tab();
  await flush();
  const hidden = b.tab({ visible: false });
  const later = b.tab();
  await flush();
  later.hide();
  await flush();
  assert.equal(b.queued(), 1);
  a.hide();
  await flush();
  assert.equal(b.open().length, 0);
  assert.equal(hidden.state.phase, 'hidden');
  hidden.show();
  await flush();
  assert.equal(hidden.state.leader, true);
  assert.equal(b.open().length, 1);
});

test('a source closed by leaving the page is not a failure: the next leader reconnects at once', async t => {
  const b = browser(t);
  const a = b.tab();
  const next = b.tab();
  await flush();
  b.last().resync();
  await flush();
  // Chromium 156 fires error with readyState CLOSED just before pagehide when the page navigates or reloads.
  b.last().fail(2);
  await b.tick(CLOSE_GRACE_MS - 1);
  assert.equal(a.state.phase, 'reconnecting');
  a.stream.dispose();
  await flush();
  assert.equal(next.state.leader, true);
  assert.equal(next.state.phase, 'connecting');
  assert.equal(b.open().length, 1);
  assert.equal(b.last().client, next.client);
  assert.equal(b.heads.length, 0);
  await b.tick(1);
  assert.equal(next.state.phase, 'connecting');
  // Without pagehide the closed source fails once the grace has passed.
  b.last().fail(2);
  await b.tick(CLOSE_GRACE_MS - 1);
  assert.equal(next.state.phase, 'connecting');
  await b.tick(1);
  assert.equal(next.state.phase, 'polling');
  assert.equal(next.state.reason, 'closed');
  assert.equal(b.heads.length, 1);
});

test('a tab that ends without pagehide hands the lock on', async t => {
  const b = browser(t);
  const a = b.tab();
  const next = b.tab();
  await flush();
  b.last().resync();
  await flush();
  a.crash();
  await flush();
  assert.equal(next.state.leader, true);
  assert.equal(b.open().length, 1);
  assert.equal(b.last().client, next.client);
});

test('a new leader keeps the fallback it heard: the next probe time, an abandoned probe and a stop', async t => {
  const b = browser(t);
  const a = b.tab();
  const next = b.tab();
  await flush();
  b.last().stale();
  await flush();
  assert.equal(next.state.nextProbeAt, START + PROBE_BACKOFF_MS[0]);
  await b.tick(10000);
  a.hide();
  await flush();
  assert.equal(next.state.leader, true);
  assert.equal(next.state.phase, 'polling');
  assert.equal(b.open().length, 0);
  await b.tick(PROBE_BACKOFF_MS[0] - 10000 - 1);
  assert.equal(b.open().length, 0);
  await b.tick(1);
  assert.equal(b.open().length, 1);
  assert.equal(b.last().client, next.client);

  // A probe abandoned by hiding is repeated by the next leader after the same step, not at once.
  a.show();
  await flush();
  const abandonedAt = Date.now();
  next.hide();
  await flush();
  assert.equal(a.state.leader, true);
  assert.equal(b.open().length, 0);
  assert.equal(a.state.nextProbeAt, abandonedAt + PROBE_BACKOFF_MS[0]);

  // Stopped by HEAD: no leader that saw it happen probes again.
  await b.tick(PROBE_BACKOFF_MS[0]);
  b.refuse();
  b.heads.at(-1).respond(403);
  await flush();
  next.show();
  await flush();
  a.hide();
  await flush();
  assert.equal(next.state.leader, true);
  assert.equal(next.state.stopped, true);
  await b.tick(PROBE_BACKOFF_MS.at(-1) * 3);
  assert.equal(b.open().length, 0);
});

test('stated limit: a leader that ends before relaying its fallback costs one extra probe or one more HEAD', async t => {
  const b = browser(t);
  const a = b.tab();
  const next = b.tab();
  await flush();
  b.last().resync();
  await flush();
  // The stream fails, then the tab ends before its state reaches anyone.
  b.network.holdMessages = true;
  b.last().stale();
  a.crash();
  b.release();
  await flush();
  assert.equal(next.state.leader, true);
  assert.equal(b.open().length, 1, 'the next leader connects at once: one probe ahead of the backoff');
  // A stop the leader made just before it ended: the next one finds it again with one more HEAD.
  b.refuse();
  b.network.holdMessages = true;
  b.heads.at(-1).respond(403);
  await flush();
  const third = b.tab();
  await flush();
  next.crash();
  b.release();
  await flush();
  assert.equal(third.state.leader, true);
  assert.equal(third.state.stopped, false);
  assert.equal(b.open().length, 1);
  b.refuse();
  b.heads.at(-1).respond(403);
  await flush();
  assert.equal(third.state.stopped, true);
});

test('a late message from a leader that has left is never followed', async t => {
  const b = browser(t);
  const a = b.tab();
  const second = b.tab();
  const third = b.tab();
  await flush();
  b.last().resync();
  await flush();
  b.network.holdMessages = true;
  b.last().changes(null);                 // posted by the first leader, delivered late
  a.hide();
  await flush();
  assert.equal(second.state.leader, true);
  b.last().resync(1);                     // the second leader's new stream
  await flush();
  b.release('reversed');                  // the third tab hears the second leader first
  await flush();
  assert.equal(third.state.phase, 'live');
  assert.deepEqual(third.frames.map(({ type, reason }) => [type, reason ?? null]), [['resync', 'subscribe'], ['resync', 'subscribe']]);
  assert.equal(third.stream.confirm(third.frames.at(-1).token), true, 'it follows the second leader');
});

test('followers follow only a sender that holds its leader lock, and ignore messages outside the protocol', async t => {
  const b = browser(t);
  b.tab();
  const follower = b.tab();
  await flush();
  b.last().resync();
  await flush();
  const before = follower.state;
  const outsider = b.outsider();
  const state = { ...live, phase: 'polling', reason: 'stale', attempt: 1, stoppedAt: START };
  const changes = { type: 'changes', data: { ids: null } };
  outsider.post({ kind: 'state', state });                                        // no leader lock
  await flush();
  assert.deepEqual(follower.state, before);
  // With its leader lock, a sender is still not followed outside the protocol.
  b.hold(mark('outsider'));
  for (const message of [
    { kind: 'state', state: { ...state, phase: 'gone' } },
    { kind: 'state', state: { ...live, epoch: null } },                         // live without a connection
    { kind: 'frame', state: live, frame: { type: 'stale', data: { reason: 'detector' } } },
    { kind: 'frame', state: live, frame: { type: 'changes', data: { ids: [1] } } },
    { kind: 'frame', state, frame: changes },                                     // a frame while not live
    { kind: 'state', state: { ...state, stoppedAt: true } },
    { kind: 'state', state: { ...state, cursor: 'not-a-cursor' } },
    { kind: 'state', state: { ...state, cursor: undefined } },                  // a state from protocol 1
  ]) outsider.post(message);
  outsider.post({ kind: 'state', state, v: 1 });
  await flush();
  assert.deepEqual(follower.state, before);
  assert.equal(follower.frames.length, 1);
  outsider.post({ kind: 'state', state });
  await flush();
  assert.equal(follower.state.phase, 'polling');
  outsider.close();
});

test('a lock check that answers after this tab led, resigned or hid is void', async t => {
  const b = browser(t);
  const a = b.tab();
  const second = b.tab();
  const third = b.tab();
  await flush();
  b.last().resync();
  await flush();
  b.network.holdQueriesOf = second.client;
  b.last().changes(null);                  // the second tab's check of the first leader is held
  await flush();
  a.hide();
  await flush();
  assert.equal(second.state.leader, true);
  b.refuse();
  b.heads.at(-1).respond(403);
  await flush();
  assert.equal(second.state.stopped, true);
  second.hide();
  await flush();
  assert.equal(third.state.leader, true);
  assert.equal(third.state.stopped, true);
  second.show();
  await flush();
  const states = second.states.length;
  b.releaseQueries();
  await flush();
  assert.ok(second.states.slice(states).every(state => state.phase !== 'live'),
    'the held check of a departed leader never makes the tab live again');
  assert.equal(second.state.stopped, true);
});

test('a term ends with its lock, so frames from an earlier term of the same tab are never followed', async t => {
  const b = browser(t);
  const a = b.tab();
  const second = b.tab();
  const third = b.tab();
  await flush();
  b.last().resync();
  await flush();
  const firstConnection = a.frames.at(-1).token.split('/')[0];
  b.network.holdMessages = true;
  b.last().changes(null);                  // from the first leader's first term, delivered late
  third.hide();                            // out of the lock queue while the first tab leads again
  a.hide();
  await flush();
  assert.equal(second.state.leader, true);
  a.show();
  second.hide();
  await flush();
  assert.equal(a.state.leader, true, 'the first tab leads again, in a new term');
  b.last().resync(1);
  await flush();
  third.show();
  await flush();
  b.release('posted');
  await flush();
  assert.equal(third.state.phase, 'live');
  assert.equal(third.frames.filter(frame => frame.type === 'changes').length, 0);
  assert.ok(third.frames.slice(1).every(frame => !frame.token.startsWith(`${firstConnection}/`)),
    'nothing from the first term is followed after the hide');
  assert.equal(third.stream.confirm(third.frames.at(-1).token), true);
});

test('a tab hidden while its term lock is being granted lets the group lock go at once', async t => {
  const b = browser(t);
  const a = b.tab();
  const next = b.tab();
  await flush();
  b.last().resync();
  await flush();
  b.network.holdGrant = name => name.startsWith(`${GROUP} leader ${next.id}`);
  a.hide();
  await flush();
  assert.equal(b.holder(), next.client, 'it holds the group lock, waiting for its term lock');
  a.show();
  next.hide();
  await flush();
  assert.equal(a.state.leader, true, 'the group lock moved on');
  assert.equal(b.open().length, 1);
  b.grantHeld();
  await flush();
  assert.equal(next.state.leader, false);
  assert.equal(b.open().length, 1);
});

test('an error from a page callback is reported and leaves the stream as it was', async t => {
  const b = browser(t);
  let thrown = false;
  const a = b.tab({ publish: state => {
    if (state.leader && !thrown) {
      thrown = true;
      throw new Error('page error');
    }
  } });
  await flush();
  assert.equal(b.errors.length, 1);
  assert.equal(a.state.leader, true);
  assert.equal(b.open().length, 1);
  b.last().resync();
  assert.equal(a.state.phase, 'live');
});

test('a page that disposes the stream from its own callback ends the term there and then', async t => {
  const b = browser(t);
  let first = null;
  first = b.tab({ publish: state => {
    if (state.phase === 'polling' && state.reason === 'closed') first.stream.dispose();
  } });
  const second = b.tab();
  await flush();
  b.last().resync();
  await flush();
  b.refuse();
  await flush();
  assert.equal(first.state.reason, 'disposed');
  assert.equal(b.heads.length, 0, 'no HEAD for the term that ended');
  assert.equal(second.state.leader, true);
  // Disposed while it hides with a probe under way: the hide completes and the next tab leads.
  let owner = null;
  second.hide();
  owner = b.tab({ publish: state => {
    if (state.phase === 'hidden') owner.stream.dispose();
  } });
  const peer = b.tab();
  await flush();
  assert.equal(owner.state.leader, true);
  b.last().stale();
  await b.tick(PROBE_BACKOFF_MS[0]);
  assert.equal(owner.state.probing, true);
  owner.hide();
  await flush();
  assert.equal(owner.state.reason, 'disposed');
  assert.equal(peer.state.leader, true);
  assert.equal(b.errors.length, 0);
});

test('a tab that takes the group lock stops following the last leader before its own term begins', async t => {
  const b = browser(t);
  const a = b.tab();
  const next = b.tab();
  await flush();
  b.last().resync();
  await flush();
  const token = next.frames.at(-1).token;
  b.network.holdQueriesOf = next.client;
  b.last().changes(null);                  // its check of this frame is held
  await flush();
  b.network.holdGrant = name => name.startsWith(`${GROUP} leader ${next.id}`);
  b.hold(mark('outsider'));                // a term lock that outlives its leader
  a.hide();
  await flush();
  assert.equal(b.holder(), next.client, 'it holds the group lock, waiting for its term lock');
  assert.equal(next.stream.confirm(token), false, 'the last leader no longer covers it');
  assert.equal(next.state.phase, 'connecting');
  const outsider = b.outsider();
  outsider.post({ kind: 'state', state: live });
  b.releaseQueries();
  await flush();
  assert.equal(next.frames.filter(frame => frame.type === 'changes').length, 0);
  assert.equal(next.state.phase, 'connecting');
  await b.tick(HANDSHAKE_MS);
  assert.deepEqual([next.state.phase, next.state.reason], ['polling', 'timeout']);
  b.grantHeld();
  await flush();
  assert.equal(next.state.leader, true);
  b.last().resync();
  assert.equal(next.state.phase, 'live');
  outsider.close();
});

test('an EventSource that cannot be created counts as a closed connection, on taking over and on a probe', async t => {
  const b = browser(t);
  const a = b.tab();
  const next = b.tab();
  await flush();
  b.last().resync();
  await flush();
  assert.equal(next.stream.confirm(next.frames.at(-1).token), true);
  const Native = next.environment.EventSource;
  let refusals = 2;
  next.environment.EventSource = class extends Native {
    constructor(url) {
      if (refusals-- > 0) throw new Error('blocked');
      super(url);
    }
  };
  a.hide();
  await flush();
  assert.equal(next.state.leader, true);
  assert.deepEqual([next.state.phase, next.state.reason, next.state.covered], ['polling', 'closed', false]);
  assert.equal(b.errors.length, 1);
  assert.equal(b.open().length, 0);
  await b.tick(PROBE_BACKOFF_MS[0]);
  assert.equal(b.errors.length, 2, 'the probe failed the same way');
  assert.equal(next.state.nextProbeAt, Date.now() + PROBE_BACKOFF_MS[1]);
  await b.tick(PROBE_BACKOFF_MS[1]);
  assert.equal(b.open().length, 1, 'the next probe opens a stream');
  b.last().resync();
  assert.equal(next.state.phase, 'live');
});

test('a refused term lock lets the group lock go; the tab polls and asks again after the first backoff step', async t => {
  const b = browser(t);
  const a = b.tab();
  const candidate = b.tab();
  const third = b.tab();
  await flush();
  b.last().resync();
  await flush();
  const { locks } = candidate.environment.navigator;
  const request = locks.request.bind(locks);
  let refusals = 1;
  locks.request = (lock, ...rest) => (lock.startsWith(`${GROUP} leader `) && refusals-- > 0
    ? Promise.reject(new DOMException('Refused.', 'SecurityError')) : request(lock, ...rest));
  a.hide();
  await flush();
  assert.equal(third.state.leader, true);
  assert.equal(candidate.state.leader, false);
  assert.equal(b.errors.length, 1);
  assert.equal(b.queued(), 1, 'the candidate waits for no lock until it retries');
  b.last().resync();
  await flush();
  assert.equal(candidate.state.phase, 'live', 'it follows the new leader');
  candidate.hide();
  candidate.show();
  await flush();
  assert.equal(b.queued(), 2, 'shown again, it asks for the lock at once');
  await b.tick(PROBE_BACKOFF_MS[0]);
  assert.equal(b.queued(), 2);
  third.hide();
  await flush();
  assert.equal(candidate.state.leader, true);
});

test('a lock request that throws at once on the timed retry falls back to polling and leaves nothing behind', async t => {
  const b = browser(t);
  const hidden = b.tab({ visible: false });
  const { locks } = hidden.environment.navigator;
  const request = locks.request.bind(locks);
  locks.request = (lock, ...rest) => (lock.startsWith(`${GROUP} leader `)
    ? Promise.reject(new DOMException('Refused.', 'SecurityError')) : request(lock, ...rest));
  hidden.show();
  await flush();
  assert.equal(b.errors.length, 1, 'its term was refused; a retry is due');
  locks.request = () => { throw new DOMException('Denied', 'SecurityError'); };
  await b.tick(PROBE_BACKOFF_MS[0]);
  assert.equal(hidden.state.reason, 'unsupported');
  assert.equal(hidden.listeners(), 0);
  assert.equal(b.sources.length + b.channels.size + b.queued(), 0);
});

test('a refused takeover keeps the reason of the fallback it inherited, a stop included', async t => {
  const b = browser(t);
  const a = b.tab();
  const candidate = b.tab();
  await flush();
  b.last().resync();
  await flush();
  b.refuse();
  b.heads[0].respond(403);
  await flush();
  const { locks } = candidate.environment.navigator;
  const request = locks.request.bind(locks);
  let refusals = 1;
  locks.request = (lock, ...rest) => (lock.startsWith(mark(candidate.id)) && refusals-- > 0
    ? Promise.reject(new DOMException('Refused.', 'SecurityError')) : request(lock, ...rest));
  a.hide();
  await flush();
  assert.equal(b.errors.length, 1);
  const shown = one => [one.state.phase, one.state.reason, one.state.stopped];
  assert.deepEqual(shown(candidate), ['polling', 'forbidden', true]);
  await b.tick(PROBE_BACKOFF_MS[0]);
  assert.equal(candidate.state.leader, true);
  const follower = b.tab();
  await flush();
  assert.deepEqual(shown(candidate), ['polling', 'forbidden', true]);
  assert.deepEqual(shown(follower), ['polling', 'forbidden', true], 'the relayed stop keeps its reason');
  assert.equal(b.sources.length, 1);
  assert.equal(b.heads.length, 1);
});

test('a takeover that throws anyway releases both locks; the tab polls and asks again later', async t => {
  const b = browser(t);
  const a = b.tab();
  const next = b.tab();
  await flush();
  b.last().resync();
  await flush();
  const channel = [...b.channels].find(one => one.client === next.client);
  const post = channel.postMessage.bind(channel);
  let refusals = 1;
  channel.postMessage = data => {
    if (data.kind === 'state' && refusals-- > 0) throw new DOMException('Cannot clone.', 'DataCloneError');
    post(data);
  };
  a.hide();
  await flush();
  assert.equal(b.errors.length, 1);
  assert.equal(next.state.leader, false);
  assert.deepEqual([next.state.phase, next.state.reason], ['polling', 'closed']);
  assert.equal(b.open().length, 0);
  assert.deepEqual((await next.environment.navigator.locks.query()).held, [], 'both locks were released');
  await b.tick(PROBE_BACKOFF_MS[0]);
  assert.equal(next.state.leader, true);
  assert.equal(b.open().length, 1);
});

test('budget 8: a first frame after the deadline is a timeout, even when the timer runs late', async t => {
  const b = browser(t);
  const one = b.tab();
  await flush();
  await b.tick(HANDSHAKE_MS - 100);
  b.network.skew = 600;                    // the page's clock is past the deadline; the timer has not run yet
  b.last().resync();
  assert.deepEqual([one.state.phase, one.state.reason], ['polling', 'timeout']);
  assert.equal(one.frames.length, 0);
  assert.equal(b.open().length, 0);
});

test('the 10 s wait counts from when the tab began waiting, not from the first state it heard', async t => {
  const b = browser(t);
  b.hold(GROUP);
  b.hold(mark('outsider'));
  const one = b.tab();
  await flush();
  await b.tick(9900);
  const outsider = b.outsider();
  outsider.post({ kind: 'state', state: { ...live, phase: 'connecting', epoch: null } });
  await flush();
  assert.equal(one.state.phase, 'connecting');
  await b.tick(100);
  assert.deepEqual([one.state.phase, one.state.reason], ['polling', 'timeout']);
  outsider.close();
});

test('a page loaded after a HEAD stop tries once when it leads; pages open at the stop stay stopped', async t => {
  const b = browser(t);
  const a = b.tab();
  const open = b.tab();
  await flush();
  b.refuse();
  b.heads[0].respond(403);
  await flush();
  assert.equal(a.state.stopped, true);
  assert.equal(open.state.stopped, true);
  const reloaded = b.tab();
  await flush();
  assert.equal(reloaded.state.stopped, true, 'it shows the group as stopped');
  a.hide();
  await flush();
  assert.equal(open.state.leader, true);
  assert.equal(open.state.stopped, true, 'a page that saw the stop happen keeps it');
  assert.equal(b.sources.length, 1);
  open.hide();
  await flush();
  assert.equal(reloaded.state.leader, true);
  assert.equal(b.sources.length, 2, 'the page loaded after the stop probes at once');
  assert.equal(reloaded.state.stopped, false);
  b.refuse();
  b.heads.at(-1).respond(403);
  await flush();
  assert.equal(reloaded.state.stopped, true);
  a.show();
  reloaded.hide();
  await flush();
  assert.equal(a.state.leader, true);
  assert.equal(a.state.stopped, true);
  await b.tick(PROBE_BACKOFF_MS.at(-1) * 3);
  assert.equal(b.sources.length, 2);
});

test('a page loaded after a stop keeps its one probe when it claims the lead but does not take it', async t => {
  for (const cancel of ['hide', 'refuse']) {
    await t.test(cancel, async t => {
      const b = browser(t);
      const a = b.tab();
      const witness = b.tab({ visible: false });
      await flush();
      b.last().resync();
      await flush();
      b.refuse();
      b.heads[0].respond(403);
      await flush();
      const reloaded = b.tab();
      await flush();
      witness.show();
      await flush();
      assert.equal(reloaded.state.stopped, true);
      const { locks } = reloaded.environment.navigator;
      const request = locks.request.bind(locks);
      let refusals = cancel === 'refuse' ? 1 : 0;
      locks.request = (lock, ...rest) => (lock.startsWith(mark(reloaded.id)) && refusals-- > 0
        ? Promise.reject(new DOMException('Refused.', 'SecurityError')) : request(lock, ...rest));
      if (cancel === 'hide') b.network.holdGrant = name => name.startsWith(mark(reloaded.id));
      a.hide();
      await flush();
      if (cancel === 'hide') {
        assert.equal(b.holder(), reloaded.client, 'it claims the lead');
        reloaded.hide();
        await flush();
        b.grantHeld();
        await flush();
        reloaded.show();
        await flush();
      }
      assert.equal(witness.state.leader, true, 'the page that saw the stop leads instead');
      assert.equal(reloaded.state.stopped, true);
      assert.equal(b.sources.length, 1);
      witness.hide();
      await flush();
      if (cancel === 'refuse') await b.tick(PROBE_BACKOFF_MS[0]);   // it asks again after a refusal
      assert.equal(reloaded.state.leader, true);
      assert.equal(b.sources.length, 2, 'it still probes once');
    });
  }
});

test('a tab shown again shows the fallback it inherits while it waits for its term lock', async t => {
  const b = browser(t);
  const a = b.tab();
  const returning = b.tab({ visible: false });
  await flush();
  b.last().resync();
  await flush();
  b.last().stale();
  await flush();
  const due = START + PROBE_BACKOFF_MS[0];
  a.hide();
  await flush();
  b.network.holdGrant = name => name.startsWith(mark(returning.id));
  returning.show();
  await flush();
  assert.equal(b.holder(), returning.client);
  const shown = () => [returning.state.phase, returning.state.reason, returning.state.nextProbeAt];
  assert.deepEqual(shown(), ['polling', 'stale', due]);
  await b.tick(HANDSHAKE_MS);
  assert.deepEqual(shown(), ['polling', 'stale', due], 'no wait runs while it shows polling');
  b.grantHeld();
  await flush();
  assert.equal(returning.state.leader, true);
  await b.tick(due - Date.now());
  assert.equal(b.sources.length, 2);
});

test('a carried wait is never longer than the last backoff step', async t => {
  const b = browser(t);
  const release = b.hold(GROUP);
  b.hold(mark('outsider'));
  const one = b.tab();
  await flush();
  const outsider = b.outsider();
  outsider.post({ kind: 'state', state: { ...live, phase: 'polling', reason: 'closed', epoch: null, attempt: 3,
    nextProbeAt: START + 3600000 } });
  await flush();
  release();
  await flush();
  assert.equal(one.state.leader, true);
  assert.equal(one.state.nextProbeAt, START + PROBE_BACKOFF_MS.at(-1));
  await b.tick(PROBE_BACKOFF_MS.at(-1));
  assert.equal(b.open().length, 1);
  outsider.close();
});

test('a follower that hears no leader within 10 s reports polling until state arrives', async t => {
  const b = browser(t);
  const release = b.hold(GROUP);
  await flush();
  const one = b.tab();
  await flush();
  assert.equal(one.state.phase, 'connecting');
  await b.tick(HANDSHAKE_MS);
  assert.equal(one.state.phase, 'polling');
  assert.equal(one.state.reason, 'timeout');
  assert.equal(one.stream.token(), null);
  release();
  await flush();
  assert.equal(one.state.leader, true);
  assert.equal(one.state.phase, 'polling', 'it has waited longer than 10 s, so it shows polling until live');
  b.last().resync();
  assert.equal(one.state.phase, 'live');
});

test('a tab that has shown connecting or reconnecting for 10 s shows polling, whatever the leader does', async t => {
  const b = browser(t);
  b.hold(GROUP);                          // a leader that is stuck
  b.hold(mark('outsider'));
  const one = b.tab();
  await flush();
  const outsider = b.outsider();
  outsider.post({ kind: 'state', state: { ...live, phase: 'reconnecting', segment: 1 } });
  await flush();
  assert.equal(one.state.phase, 'reconnecting');
  await b.tick(HANDSHAKE_MS - 1);
  assert.equal(one.state.phase, 'reconnecting');
  await b.tick(1);
  assert.deepEqual([one.state.phase, one.state.reason, one.state.covered], ['polling', 'timeout', false]);
  outsider.post({ kind: 'state', state: live });
  await flush();
  assert.equal(one.state.phase, 'live');
  outsider.close();
});

test('dispose closes the stream, releases the locks and ignores later events', async t => {
  const b = browser(t);
  const one = b.tab();
  const other = b.tab();
  await flush();
  const source = b.last();
  source.resync();
  one.stream.dispose();
  one.stream.dispose();
  assert.equal(source.readyState, 2);
  assert.equal(one.state.phase, 'off');
  assert.equal(one.state.reason, 'disposed');
  source.changes(null);
  assert.equal(one.frames.length, 1);
  await flush();
  assert.equal(other.state.leader, true);
  other.stream.dispose();
  await flush();
  assert.equal(b.queued(), 0);
  assert.equal(b.channels.size, 0);
});
