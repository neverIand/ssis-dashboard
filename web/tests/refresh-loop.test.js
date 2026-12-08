import assert from 'node:assert/strict';
import test from 'node:test';
import { createApi } from '../src/api.js';
import { createRefreshLoop } from '../src/refresh-loop.js';
import { envelope, jsonResponse } from './fixtures.js';

// A fake owner. A full read takes its mark when it starts from idle and completes it when it succeeds; a partial read
// (a summary retry, a section) takes none.
function setup(t, options = {}) {
  t.mock.timers.enable({ apis: ['setTimeout', 'Date'], now: 0 });
  let calls = 0, mark = null;
  const start = () => {
    mark ??= loop.begin();
    loop.update({ busy: true, eligible: true });
  };
  const refresh = () => {
    calls += 1;
    start();
  };
  const loop = createRefreshLoop({ publish: () => {}, now: () => Date.now(), ...options, refresh });
  t.after(() => loop.dispose());
  const partial = () => loop.update({ busy: true, eligible: true });
  const finish = ({ partial: part = false, ...changes } = {}) => {
    if (mark && !part && !changes.failed) loop.complete(mark);
    mark = null;
    return loop.update({ busy: false, eligible: true, ...changes });
  };
  // A response of the full read in flight.
  const observe = response => loop.observe(mark, response);
  return { loop, start, partial, finish, refresh, observe, get calls() { return calls; } };
}

test('one poll waits at least 30 seconds after completion and never overlaps slow work', t => {
  const run = setup(t);
  run.start();
  t.mock.timers.tick(20);
  run.finish();
  assert.equal(run.loop.snapshot().nextAt, 30020);
  t.mock.timers.tick(29999);
  assert.equal(run.calls, 0);
  t.mock.timers.tick(1);
  assert.equal(run.calls, 1);
  assert.equal(run.loop.snapshot().nextAt, null);
  t.mock.timers.tick(600000);
  assert.equal(run.calls, 1);
  run.finish();
  assert.equal(run.loop.snapshot().delayMs, 300000);
});

test('observed cycle cost extends the interval and unrelated state updates do not postpone it', t => {
  const run = setup(t);
  run.start();
  t.mock.timers.tick(8000);
  run.finish();
  assert.equal(run.loop.snapshot().delayMs, 40000);
  assert.equal(run.loop.snapshot().nextAt, 48000);
  t.mock.timers.tick(10000);
  run.finish();
  assert.equal(run.loop.snapshot().nextAt, 48000);
  run.loop.setVisible(false);
  t.mock.timers.tick(20000);
  run.loop.setVisible(true);
  assert.equal(run.loop.snapshot().nextAt, 48000);
  t.mock.timers.tick(9999);
  assert.equal(run.calls, 0);
  t.mock.timers.tick(1);
  assert.equal(run.calls, 1);
});

test('transient failures back off to five minutes and success resets the interval', t => {
  const run = setup(t);
  run.start();
  for (const delay of [30000, 60000, 120000, 240000, 300000, 300000]) {
    run.finish({ failed: true });
    assert.equal(run.loop.snapshot().delayMs, delay);
    t.mock.timers.tick(delay);
  }
  assert.equal(run.calls, 6);
  run.finish();
  assert.equal(run.loop.snapshot().failures, 0);
  assert.equal(run.loop.snapshot().delayMs, 30000);
});

test('nonretryable failures stop automatic work, including visibility return; manual success recovers', t => {
  const run = setup(t);
  run.start();
  run.finish({ failed: true, retryable: false });
  assert.equal(run.loop.snapshot().mode, 'blocked');
  run.loop.setVisible(false);
  run.loop.setVisible(true);
  assert.equal(run.loop.snapshot().nextAt, null);
  t.mock.timers.tick(600000);
  assert.equal(run.calls, 0);
  run.start();
  run.finish();
  assert.equal(run.loop.snapshot().mode, 'scheduled');
});

test('starting manual work replaces the pending poll and schedules from its completion', t => {
  const run = setup(t);
  run.start();
  run.finish();
  t.mock.timers.tick(15000);
  run.start();
  t.mock.timers.tick(10000);
  assert.equal(run.calls, 0);
  run.finish();
  assert.equal(run.loop.snapshot().nextAt, 75000);
  t.mock.timers.tick(49999);
  assert.equal(run.calls, 0);
  t.mock.timers.tick(1);
  assert.equal(run.calls, 1);
});

for (const failed of [false, true]) {
  test(`short repeated hide/returns preserve the next time after ${failed ? 'failure' : 'success'}`, t => {
    const run = setup(t);
    run.start();
    t.mock.timers.tick(20);
    run.finish({ failed });
    const due = 30020;
    for (let switchCount = 0; switchCount < 3; switchCount += 1) {
      t.mock.timers.tick(1000);
      run.loop.setVisible(false);
      assert.equal(run.loop.snapshot().nextAt, null);
      t.mock.timers.tick(1000);
      run.loop.setVisible(true);
      assert.equal(run.loop.snapshot().nextAt, due);
      t.mock.timers.tick(0);
      assert.equal(run.calls, 0);
    }
    t.mock.timers.tick(23999);
    assert.equal(run.calls, 0);
    t.mock.timers.tick(1);
    assert.equal(run.calls, 1);
    assert.equal(run.loop.snapshot().nextAt, null);
    run.finish();
    assert.equal(run.loop.snapshot().nextAt, due + 30000);
    t.mock.timers.tick(0);
    assert.equal(run.calls, 1);
  });
}

for (const hiddenMs of [30000, 900000]) {
  test(`hidden tabs start no cycle and a due return after ${hiddenMs} ms starts exactly one`, t => {
    const run = setup(t);
    run.start();
    run.finish();
    run.loop.setVisible(false);
    assert.equal(run.loop.snapshot().mode, 'hidden');
    t.mock.timers.tick(hiddenMs);
    assert.equal(run.calls, 0);
    run.loop.setVisible(true);
    run.loop.setVisible(true);
    assert.equal(run.loop.snapshot().nextAt, hiddenMs);
    t.mock.timers.tick(0);
    assert.equal(run.calls, 1);
    run.finish();
    t.mock.timers.tick(0);
    assert.equal(run.calls, 1);
    assert.equal(run.loop.snapshot().nextAt, hiddenMs + 30000);
  });
}

for (const reset of [false, true]) {
  test(`an idle eligible return with no completed cycle starts immediately${reset ? ' after reset' : ''}`, t => {
    const run = setup(t);
    if (reset) {
      run.start();
      run.finish();
      run.loop.reset();
    }
    run.finish(); // Eligibility alone is not a completed cycle.
    run.loop.setVisible(false);
    t.mock.timers.tick(1000);
    run.loop.setVisible(true);
    assert.equal(run.loop.snapshot().nextAt, 1000);
    t.mock.timers.tick(0);
    assert.equal(run.calls, 1);
    run.finish();
    assert.equal(run.loop.snapshot().nextAt, 31000);
  });
}

test('a return timer honours the current backoff rather than the base interval', t => {
  const run = setup(t);
  run.start();
  run.finish({ failed: true });
  t.mock.timers.tick(30000);
  assert.equal(run.calls, 1);
  run.finish({ failed: true });
  assert.equal(run.loop.snapshot().delayMs, 60000);
  run.loop.setVisible(false);
  t.mock.timers.tick(30000);
  run.loop.setVisible(true);
  assert.equal(run.loop.snapshot().nextAt, 90000);
  t.mock.timers.tick(0);
  assert.equal(run.calls, 1);
  t.mock.timers.tick(29999);
  assert.equal(run.calls, 1);
  t.mock.timers.tick(1);
  assert.equal(run.calls, 2);
  run.finish();
  assert.equal(run.loop.snapshot().delayMs, 30000);
  assert.equal(run.loop.snapshot().nextAt, 120000);
});

test('return during an active cycle waits for its completion without an extra cycle', t => {
  const run = setup(t);
  run.start();
  run.loop.setVisible(false);
  t.mock.timers.tick(1000);
  run.loop.setVisible(true);
  run.loop.setVisible(true);
  t.mock.timers.tick(1000);
  assert.equal(run.calls, 0);
  run.finish();
  assert.equal(run.loop.snapshot().nextAt, 32000);
  t.mock.timers.tick(0);
  assert.equal(run.calls, 0);
  t.mock.timers.tick(29999);
  assert.equal(run.calls, 0);
  t.mock.timers.tick(1);
  assert.equal(run.calls, 1);
});

for (const failed of [false, true]) {
  test(`a cycle completing while hidden records its ${failed ? 'failure' : 'success'} time for return`, t => {
    const run = setup(t);
    run.start();
    run.loop.setVisible(false);
    t.mock.timers.tick(1000);
    run.finish({ failed });
    assert.equal(run.loop.snapshot().nextAt, null);
    t.mock.timers.tick(10000);
    run.loop.setVisible(true);
    assert.equal(run.loop.snapshot().nextAt, 31000);
    t.mock.timers.tick(19999);
    assert.equal(run.calls, 0);
    t.mock.timers.tick(1);
    assert.equal(run.calls, 1);
  });
}

test('manual refresh immediately replaces a pending return timer and schedules from its completion', t => {
  const run = setup(t);
  run.start();
  run.finish();
  t.mock.timers.tick(5000);
  run.loop.setVisible(false);
  t.mock.timers.tick(5000);
  run.loop.setVisible(true);
  assert.equal(run.loop.snapshot().nextAt, 30000);
  t.mock.timers.tick(5000);
  run.refresh();
  assert.equal(run.calls, 1);
  assert.equal(run.loop.snapshot().nextAt, null);
  t.mock.timers.tick(10);
  run.finish();
  assert.equal(run.loop.snapshot().nextAt, 45010);
  t.mock.timers.tick(14990);
  assert.equal(run.calls, 1);
  t.mock.timers.tick(15009);
  assert.equal(run.calls, 1);
  t.mock.timers.tick(1);
  assert.equal(run.calls, 2);
});

test('user pause survives hidden return and manual cycles; resume coalesces with active work', t => {
  const run = setup(t);
  run.start();
  run.loop.setPaused(true);
  run.finish();
  run.loop.setVisible(false);
  run.loop.setVisible(true);
  assert.equal(run.loop.snapshot().nextAt, null);
  t.mock.timers.tick(900000);
  assert.equal(run.calls, 0);
  assert.equal(run.loop.snapshot().mode, 'paused');
  run.start();
  run.loop.setPaused(false);
  t.mock.timers.tick(0);
  assert.equal(run.calls, 0);
  run.finish();
  assert.equal(run.loop.snapshot().nextAt, 930000);
});

test('reset retains user pause, invalid selection cancels work, and disposal prevents future callbacks', t => {
  const run = setup(t);
  run.start();
  run.finish();
  run.loop.setPaused(true);
  run.loop.reset();
  assert.equal(run.loop.snapshot().paused, true);
  run.loop.setPaused(false);
  run.loop.update({ busy: false, eligible: false });
  run.loop.setVisible(false);
  run.loop.setVisible(true);
  assert.equal(run.loop.snapshot().nextAt, null);
  t.mock.timers.tick(60000);
  assert.equal(run.calls, 0);
  run.start();
  run.finish();
  run.loop.dispose();
  run.loop.dispose();
  run.loop.setVisible(false);
  run.loop.setVisible(true);
  run.loop.setPaused(true);
  run.loop.setPaused(false);
  t.mock.timers.tick(900000);
  assert.equal(run.calls, 0);
});

// A change stream as the loop sees it (P5.3e): its state, its current token and confirm(). Confirming publishes,
// which the page passes back to the loop as streamChanged().
function fakeStream() {
  return {
    phase: 'live', current: 'c.1/0/1', covered: false, confirmed: [], loop: null,
    snapshot() { return { phase: this.phase, covered: this.covered }; },
    token() { return this.phase === 'live' ? this.current : null; },
    confirm(value) {
      this.confirmed.push(value);
      if (value === null || value !== this.token()) return false;
      this.covered = true;
      this.loop.streamChanged();
      return true;
    },
    drop() {
      this.phase = 'polling';
      this.covered = false;
      this.loop.streamChanged();
    },
    regain() {
      this.phase = 'live';
      this.covered = true;
      this.loop.streamChanged();
    },
  };
}

function live(t, options = {}) {
  const stream = fakeStream();
  const run = setup(t, { stream, ...options });
  stream.loop = run.loop;
  return { ...run, stream, get calls() { return run.calls; } };
}

test('a frame refreshes at once, and frames during a refresh bring exactly one more afterwards', t => {
  const run = setup(t);
  run.start();
  run.finish();
  run.loop.request();
  t.mock.timers.tick(0);
  assert.equal(run.calls, 1);
  run.loop.request();
  run.loop.request();
  run.loop.request();
  t.mock.timers.tick(1000);
  assert.equal(run.calls, 1, 'nothing overlaps the refresh in flight');
  run.finish();
  t.mock.timers.tick(0);
  assert.equal(run.calls, 2, 'one coalesced refresh');
  run.finish();
  t.mock.timers.tick(0);
  assert.equal(run.calls, 2);
  assert.equal(run.loop.snapshot().nextAt, 31000);
});

test('a frame during the first load brings one refresh after it', t => {
  const run = setup(t);
  run.start();
  run.loop.request();
  run.finish();
  t.mock.timers.tick(0);
  assert.equal(run.calls, 1);
  run.finish();
  t.mock.timers.tick(0);
  assert.equal(run.calls, 1);
});

test('a partial or abandoned read serves no frame, so a full refresh follows it at once', t => {
  const run = setup(t);
  run.start();
  run.finish();
  t.mock.timers.tick(1000);
  run.partial();                           // a summary retry or a section read
  run.loop.request();
  run.finish({ partial: true });
  t.mock.timers.tick(0);
  assert.equal(run.calls, 1, 'the frame still asks for a full refresh');
  run.finish();
  t.mock.timers.tick(0);
  assert.equal(run.calls, 1);
  run.partial();
  run.loop.request();
  run.loop.update({ busy: false, eligible: false });   // a read abandoned as its scope was cleared
  run.loop.update({ busy: false, eligible: true });
  t.mock.timers.tick(0);
  assert.equal(run.calls, 2);
});

test('a failed refresh keeps the frame pending, and frames never bypass the backoff', t => {
  const run = setup(t);
  run.start();
  run.finish();
  run.loop.request();
  t.mock.timers.tick(0);
  run.loop.request();                      // during the refresh, which then fails
  run.finish({ failed: true });
  t.mock.timers.tick(0);
  assert.equal(run.calls, 1, 'no refresh before the backoff');
  run.loop.request();
  t.mock.timers.tick(29999);
  assert.equal(run.calls, 1);
  t.mock.timers.tick(1);
  assert.equal(run.calls, 2, 'the retry serves the frames');
  run.finish();
  t.mock.timers.tick(0);
  assert.equal(run.calls, 2, 'the retry started after every frame, so none is pending');
});

test('frames start nothing while paused, hidden, blocked or ineligible', t => {
  const run = setup(t);
  run.loop.request();                      // before the first load, which serves it
  run.start();
  run.finish();
  run.loop.setPaused(true);
  run.loop.request();
  assert.equal(run.loop.snapshot().nextAt, null, 'a paused page shows no refresh due');
  run.loop.setVisible(false);
  run.loop.request();
  assert.equal(run.loop.snapshot().nextAt, null);
  t.mock.timers.tick(60000);
  assert.equal(run.calls, 0);
  run.loop.setVisible(true);
  run.loop.setPaused(false);
  t.mock.timers.tick(0);
  assert.equal(run.calls, 1, 'resuming refreshes once');
  run.finish({ failed: true, retryable: false });
  run.loop.request();
  t.mock.timers.tick(600000);
  assert.equal(run.calls, 1, 'blocked');
  run.loop.update({ busy: false, eligible: false });
  run.loop.request();
  t.mock.timers.tick(600000);
  assert.equal(run.calls, 1, 'ineligible');
});

test('reset keeps a frame that arrived during a refresh', t => {
  const run = setup(t);
  run.start();
  run.finish();
  run.loop.request();
  t.mock.timers.tick(0);
  run.loop.request();
  run.loop.reset();                        // a section changed meanwhile
  run.finish();
  t.mock.timers.tick(0);
  assert.equal(run.calls, 2);
});

test('a due frame stays due when coverage changes, the tab returns or the owner resets while idle', t => {
  const run = live(t);
  run.start();
  run.finish({ active: false });
  t.mock.timers.tick(1000);
  run.stream.drop();
  run.loop.request();
  assert.equal(run.loop.snapshot().nextAt, 1000);
  run.stream.regain();                     // the calibration applies again, but the frame is due now
  assert.equal(run.loop.snapshot().nextAt, 1000);
  run.loop.setVisible(false);
  run.loop.setVisible(true);
  assert.equal(run.loop.snapshot().nextAt, 1000);
  run.loop.reset();
  run.loop.update({ busy: false, eligible: true });
  assert.equal(run.loop.snapshot().nextAt, 1000);
  t.mock.timers.tick(0);
  assert.equal(run.calls, 1);
});

test('a full read confirms the token taken when it began; a failed read confirms nothing', t => {
  const run = live(t);
  run.start();
  run.stream.current = 'c.1/1/1';         // an error on the connection while the read runs
  run.finish();
  assert.deepEqual(run.stream.confirmed, ['c.1/0/1']);
  assert.equal(run.stream.covered, false);
  run.loop.request();
  t.mock.timers.tick(0);
  run.finish({ failed: true });
  assert.equal(run.stream.confirmed.length, 1, 'a failed read confirms nothing');
  t.mock.timers.tick(30000);
  run.finish();
  assert.deepEqual(run.stream.confirmed, ['c.1/0/1', 'c.1/1/1']);
  assert.equal(run.stream.covered, true);
  run.partial();
  run.finish({ partial: true });
  assert.equal(run.stream.confirmed.length, 2, 'a partial read confirms nothing');
});

test('confirming publishes nothing by itself; the owner publishes the update it makes next', t => {
  let published = 0;
  const run = live(t, { publish: () => { published += 1; } });
  run.start();
  run.finish({ active: false });
  assert.equal(run.stream.covered, true);
  assert.equal(published, 0);
  assert.equal(run.loop.snapshot().nextAt, 300000);
  run.stream.drop();
  assert.equal(published, 1, 'a change of the stream itself is published');
});

test('while covered, a page with no active row waits the calibration; active rows keep the interval', t => {
  const run = live(t);
  run.start();
  run.finish({ active: false });
  assert.equal(run.stream.covered, true);
  assert.equal(run.loop.snapshot().delayMs, 300000);
  assert.equal(run.loop.snapshot().nextAt, 300000);
  t.mock.timers.tick(299999);
  assert.equal(run.calls, 0);
  t.mock.timers.tick(1);
  assert.equal(run.calls, 1, 'one calibration per 5 minutes');
  run.finish({ active: true });
  assert.equal(run.loop.snapshot().delayMs, 30000);
  assert.equal(run.loop.snapshot().nextAt, 330000);
});

test('losing coverage brings the interval back at once', t => {
  const run = live(t);
  run.start();
  run.finish({ active: false });
  t.mock.timers.tick(10000);
  run.stream.drop();
  assert.equal(run.loop.snapshot().delayMs, 30000);
  assert.equal(run.loop.snapshot().nextAt, 30000);
  t.mock.timers.tick(20000);
  assert.equal(run.calls, 1);
  run.finish({ active: false });
  assert.equal(run.loop.snapshot().nextAt, 60000, 'not covered: polling every 30 s');
  t.mock.timers.tick(100000);
  run.stream.drop();
  assert.equal(run.loop.snapshot().nextAt, null, 'busy: the refresh in flight schedules the next');
});

test('a slow refresh stretches the calibration no further; a failure retries on the backoff', t => {
  const run = live(t);
  run.start();
  t.mock.timers.tick(80000);
  run.finish({ active: false });
  assert.equal(run.loop.snapshot().delayMs, 300000, 'not five times the slow refresh');
  t.mock.timers.tick(300000);
  assert.equal(run.calls, 1);
  run.finish({ active: false, failed: true });
  assert.equal(run.loop.snapshot().delayMs, 30000, 'the backoff, not the calibration');
  t.mock.timers.tick(30000);
  assert.equal(run.calls, 2);
  run.finish({ active: false });
  assert.equal(run.loop.snapshot().delayMs, 300000);
});

test('a partial read does not postpone the calibration, which counts from the last full read', t => {
  const run = live(t);
  run.start();
  run.finish({ active: false });
  t.mock.timers.tick(290000);
  run.partial();
  t.mock.timers.tick(1000);
  run.finish({ partial: true, active: false });
  assert.equal(run.loop.snapshot().nextAt, 300000);
  run.stream.drop();
  assert.equal(run.loop.snapshot().nextAt, 321000, 'the interval still counts from the last read of any kind');
});

test('reset keeps the last full read, so clearing a backoff does not postpone the calibration', t => {
  const run = live(t);
  run.start();
  run.finish({ active: false });
  t.mock.timers.tick(290000);
  run.partial();                           // a timeline read that fails
  run.finish({ partial: true, active: false, failed: true });
  run.loop.reset();                        // closing the timeline clears its backoff
  run.loop.update({ busy: false, eligible: true, active: false });
  run.partial();
  t.mock.timers.tick(1000);
  run.finish({ partial: true, active: false });
  assert.equal(run.loop.snapshot().nextAt, 300000);
});

test('clearing a backoff plans the next refresh as after a success, the calibration included', t => {
  for (const at of [5000, 290000]) {
    const run = live(t);
    run.start();
    run.finish({ active: false });
    t.mock.timers.tick(2000);
    run.partial();                         // a timeline read that fails
    run.finish({ partial: true, active: false, failed: true });
    assert.equal(run.loop.snapshot().nextAt, Date.now() + 30000, 'the backoff');
    t.mock.timers.tick(at - Date.now());
    run.loop.clearBackoff();               // the failed timeline was closed
    run.loop.update({ busy: false, eligible: true, active: false });
    assert.equal(run.loop.snapshot().nextAt, 300000, `closed at ${at} ms`);
    assert.equal(run.loop.snapshot().failures, 0);
    run.loop.dispose();
    t.mock.timers.reset();
  }
});

test('an abandoned read does not stretch the next wait', t => {
  const run = setup(t);
  run.start();
  run.finish();
  t.mock.timers.tick(1000);
  run.partial();                           // a slow timeline read, closed after 20 s
  t.mock.timers.tick(20000);
  run.loop.abandon();
  run.finish({ partial: true });
  assert.equal(run.loop.snapshot().nextAt, 51000, 'not five times the abandoned read');
});

test('a stream change re-plans when the wait counts from another read, but never postpones a due refresh', t => {
  const run = live(t);
  run.start();
  run.finish({ active: false });           // the last full read, at 0
  t.mock.timers.tick(16000);
  run.partial();                           // a slow read that fails at 76 s
  t.mock.timers.tick(60000);
  run.finish({ partial: true, active: false, failed: true });
  run.loop.clearBackoff();
  assert.equal(run.loop.snapshot().nextAt, 300000, 'the calibration, from the full read');
  run.stream.drop();                       // both waits are 300 s, from different reads
  assert.equal(run.loop.snapshot().nextAt, 376000);
  run.loop.setPaused(true);
  run.loop.setPaused(false);
  assert.equal(run.loop.snapshot().nextAt, 76000, 'resuming refreshes now');
  run.stream.regain();
  assert.equal(run.loop.snapshot().nextAt, 76000, 'and a stream change does not postpone it');
});

test('clearing a backoff lifts a block, so a pending frame refreshes at once', t => {
  const run = setup(t);
  run.start();
  run.finish();
  run.partial();
  run.finish({ partial: true, failed: true, retryable: false });
  assert.equal(run.loop.snapshot().mode, 'blocked');
  run.loop.request();
  t.mock.timers.tick(0);
  assert.equal(run.calls, 0);
  run.loop.clearBackoff();
  t.mock.timers.tick(0);
  assert.equal(run.calls, 1);
});

test('a stream change keeps a timer whose due time is unchanged, so a clock change cannot stretch it', t => {
  const run = live(t);
  run.start();
  run.finish({ failed: true });            // a backoff: the retry is due at 30 s
  t.mock.timers.tick(10000);
  const mocked = globalThis.setTimeout;
  let created = 0;
  globalThis.setTimeout = (...args) => {
    created += 1;
    return mocked(...args);
  };
  try {
    run.stream.drop();                     // nothing about the retry changes
    run.stream.regain();
  } finally {
    globalThis.setTimeout = mocked;
  }
  assert.equal(created, 0, 'the retry timer was kept');
  assert.equal(run.loop.snapshot().nextAt, 30000);
  t.mock.timers.tick(20000);
  assert.equal(run.calls, 1);
});

for (const jump of [360000, -120000]) {
  test(`a system clock moved by ${jump} ms moves no refresh: the loop reads only its monotonic clock`, t => {
    let monotonic = 0;
    const run = live(t, { now: () => monotonic });
    run.start();
    run.finish({ active: false });         // covered: the calibration, due at 300 s
    monotonic += 10000;
    t.mock.timers.tick(10000);
    const wall = Date.now;
    Date.now = () => wall() + jump;        // the system clock moves; the page's monotonic clock does not
    try {
      run.stream.drop();                   // polling from the last read: due at 30 s
      assert.equal(run.loop.snapshot().nextAt, 30000);
      t.mock.timers.tick(0);
      assert.equal(run.calls, 0);
      run.loop.setPaused(true);
      run.loop.setPaused(false);           // a resume is due now
      run.stream.regain();
      assert.equal(run.loop.snapshot().nextAt, 10000, 'and stays due');
      t.mock.timers.tick(0);
      assert.equal(run.calls, 1);
      run.finish({ active: false });
      assert.equal(run.loop.snapshot().nextAt, 310000);
    } finally {
      Date.now = wall;
    }
  });
}

test('by default the loop reads performance.now(), not the wall clock', t => {
  t.mock.timers.enable({ apis: ['setTimeout', 'Date'], now: 0 });
  const descriptor = Object.getOwnPropertyDescriptor(performance, 'now');
  Object.defineProperty(performance, 'now', { configurable: true, writable: true, value: () => 5000 });
  try {
    const loop = createRefreshLoop({ publish() {}, refresh() {} });
    loop.update({ busy: true, eligible: true });
    loop.update({ busy: false, eligible: true });
    assert.equal(loop.snapshot().nextAt, 35000, 'performance.now() plus the interval, while Date.now() is 0');
    loop.dispose();
  } finally {
    if (descriptor) Object.defineProperty(performance, 'now', descriptor);
    else delete performance.now;
  }
});

// A response whose data reflects the change log at `cursor` (X-Change-Cursor), or one without a position.
const RUN = '0123456789abcdef', OTHER = 'fedcba9876543210';
function positioned(cursor) {
  const api = createApi('/api/', { origin: 'https://example.test',
    fetchImpl: async () => jsonResponse(envelope(), { headers: cursor ? { 'X-Change-Cursor': cursor } : {} }) });
  return api.get('executions');
}
const frame = (sequence, token = 'c.1/0/1', run = RUN) => ({ type: 'resync', reason: 'subscribe', cursor: `${run}:${sequence}`,
  token });

test('an opening resync during the first read is served by it when its responses reflect the resync position', async t => {
  const [five, six] = await Promise.all([positioned(`${RUN}:5`), positioned(`${RUN}:6`)]);
  for (const order of [[five, six], [six, five]]) {
    await t.test(order[0] === five ? 'older response first' : 'older response last', async t => {
      const run = live(t);
      run.stream.phase = 'connecting';     // the first read begins before the stream is live: no token
      run.start();
      order.forEach(run.observe);          // the oldest position among the read's responses counts
      run.stream.phase = 'live';
      run.loop.request(frame(5));
      run.finish({ active: false });
      t.mock.timers.tick(0);
      assert.equal(run.calls, 0, 'no second read');
      assert.deepEqual(run.stream.confirmed, ['c.1/0/1'], "the frame's token confirms coverage");
      assert.equal(run.loop.snapshot().nextAt, 300000, 'the calibration interval applies');
    });
  }
});

test('a frame past the read position, or a read without one, still brings exactly one more read', async t => {
  const cases = [
    [[`${RUN}:5`], [frame(6)]],                                 // the detector saw a change after the read's position
    [[`${RUN}:5`, `${RUN}:6`], [frame(6)]],                     // the oldest response counts, in either order
    [[`${RUN}:6`, `${RUN}:5`], [frame(6)]],
    [[`${RUN}:5`, null], [frame(5)]],                           // a response without a position
    [[`${RUN}:5`, `${OTHER}:9`], [frame(5)]],                   // responses from two detector runs
    [[`${OTHER}:9`], [frame(5)]],                               // a frame from another run
    [[`${RUN}:5`], [{ type: 'resync', token: 'c.1/0/1' }, frame(5)]],   // an earlier frame without a position
    [[`${RUN}:5`], [frame(3, 'c.1/0/1', OTHER), frame(5)]],             // an earlier frame from another run
  ];
  for (const [cursors, frames] of cases) {
    await t.test(`${cursors.join(' ')} / ${frames.map(value => value.cursor ?? 'none').join(' ')}`, async t => {
      const responses = await Promise.all(cursors.map(positioned));
      const run = live(t);
      run.start();
      responses.forEach(run.observe);
      frames.forEach(value => run.loop.request(value));
      run.finish();
      t.mock.timers.tick(0);
      assert.equal(run.calls, 1);
      run.finish();
      t.mock.timers.tick(0);
      assert.equal(run.calls, 1);
    });
  }
});

test('a frame that the last full read already reflects asks for no read; a later one does at once', async t => {
  const [five, seven] = await Promise.all([positioned(`${RUN}:5`), positioned(`${RUN}:7`)]);
  const run = live(t);
  run.stream.phase = 'connecting';
  run.start();
  run.observe(five);
  run.finish({ active: false });
  assert.deepEqual(run.stream.confirmed, [], 'no token yet');
  t.mock.timers.tick(1000);
  run.stream.phase = 'live';               // the opening resync (or a join) arrives after the first read
  run.loop.request(frame(5));
  t.mock.timers.tick(0);
  assert.equal(run.calls, 0);
  assert.deepEqual(run.stream.confirmed, ['c.1/0/1']);
  assert.equal(run.stream.covered, true);
  assert.equal(run.loop.snapshot().nextAt, 300000, 'the calibration counts from that read');
  run.loop.request(frame(7));
  t.mock.timers.tick(0);
  assert.equal(run.calls, 1, 'a change after the read');
  run.observe(seven);
  run.finish({ active: false });
  run.loop.request(frame(7));
  t.mock.timers.tick(0);
  assert.equal(run.calls, 1, 'the new read reflects it');
  run.loop.reset();                        // a new scope: the last read no longer describes the page
  run.loop.update({ busy: false, eligible: true, active: false });
  run.loop.request(frame(7));
  t.mock.timers.tick(0);
  assert.equal(run.calls, 2);
});

test('the last read serves no frame once another full read has begun or a read has failed', async t => {
  const [five] = await Promise.all([positioned(`${RUN}:5`)]);
  for (const [name, interrupt] of [
    ['a full read in flight', run => run.refresh()],
    ['a failed partial read', run => { run.partial(); run.finish({ partial: true, failed: true }); }],
  ]) {
    await t.test(name, async t => {
      const run = live(t);
      run.start();
      run.observe(five);
      run.finish({ active: false });
      run.stream.current = 'c.1/0/2';       // the stream joins again after that read: its token cannot confirm
      run.stream.covered = false;
      interrupt(run);
      const confirmed = run.stream.confirmed.length;
      run.loop.request(frame(5, 'c.1/0/2'));
      assert.equal(run.stream.confirmed.length, confirmed, 'not served by the earlier read');
      assert.equal(run.stream.covered, false);
    });
  }
});

test('a frame dropped from the pending list leaves a hole that no position bridges', async t => {
  const [nine] = await Promise.all([positioned(`${RUN}:99`)]);
  const run = live(t);
  run.start();
  run.observe(nine);
  for (let sequence = 1; sequence <= 65; sequence += 1) run.loop.request(frame(sequence));
  run.finish();
  t.mock.timers.tick(0);
  assert.equal(run.calls, 1, 'the 65th frame waits for a read begun after it');
});
