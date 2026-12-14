import assert from 'node:assert/strict';
import test from 'node:test';

import { startApp } from '../src/app.js';
import { mountDetailScreen } from '../src/detail-screen.js';
import { detailDOM, detailResponse } from './detail-fixture.js';
import { envelope, jsonResponse, metadata } from './fixtures.js';

const settle = () => new Promise(resolve => setImmediate(resolve));
const startupError = 'The dashboard could not start. Reload the page or use the legacy dashboard.';

function harness(...named) {
  const screen = named.length ? named[0] : 'overview';
  const status = { textContent: '', hidden: true }, log = [];
  const root = { dataset: { screen }, querySelector: selector => { assert.equal(selector, '[data-app-status]'); return status; } };
  const window = new EventTarget();
  window.location = { reload: () => log.push(['reload']) };
  const make = name => (target, ...args) => {
    log.push(['mount', name]);
    assert.equal(target, root);
    assert.deepEqual(args, []);
    return { dispose: () => log.push(['dispose', name]) };
  };
  const options = { window, screens: { overview: make('overview'), execution: make('execution'), history: make('history') },
    mountTips: () => { log.push(['tips']); return () => log.push(['tips off']); } };
  const page = (type, persisted) => window.dispatchEvent(Object.assign(new Event(type), { persisted }));
  return { root, status, log, options, page };
}

test('the screen named by the document is mounted once', () => {
  for (const screen of ['overview', 'execution', 'history']) {
    const app = harness(screen);
    startApp(app.root, app.options);
    assert.deepEqual(app.log, [['tips'], ['mount', screen]]);
    assert.equal(app.root.dataset.startup, undefined);
    assert.equal(app.status.hidden, true);
  }
});

test('an unknown or inherited screen name reports a startup error and mounts nothing', () => {
  for (const screen of ['settings', '', undefined, 'constructor', 'toString']) {
    const app = harness(screen);
    startApp(app.root, app.options);
    assert.deepEqual(app.log, [['tips']]);
    assert.equal(app.root.dataset.startup, 'error');
    assert.equal(app.status.hidden, false);
    assert.equal(app.status.textContent, startupError);
    // Leaving the page after a failed start has nothing to dispose except the tips.
    app.page('pagehide', false);
    assert.deepEqual(app.log, [['tips'], ['tips off']]);
  }
});

test('a screen that throws while mounting reports the same startup error', () => {
  const app = harness();
  app.options.screens.overview = () => { throw new Error('private-detail'); };
  startApp(app.root, app.options);
  assert.equal(app.root.dataset.startup, 'error');
  assert.equal(app.status.hidden, false);
  assert.equal(app.status.textContent, startupError);
});

test('info tips that throw while mounting report the startup error and mount no screen', () => {
  const app = harness();
  app.options.mountTips = () => { app.log.push(['tips']); throw new TypeError('Missing info tip markup.'); };
  startApp(app.root, app.options);
  assert.equal(app.root.dataset.startup, 'error');
  assert.equal(app.status.textContent, startupError);
  app.page('pagehide', false);
  assert.deepEqual(app.log, [['tips']]);
});

test('pagehide disposes the screen and info tips for both persisted values', () => {
  for (const persisted of [false, true]) {
    const app = harness();
    startApp(app.root, app.options);
    app.page('pagehide', persisted);
    assert.deepEqual(app.log, [['tips'], ['mount', 'overview'], ['dispose', 'overview'], ['tips off']]);
  }
});

test('a persisted pageshow reloads once without mounting another screen or tips', () => {
  const app = harness('history');
  startApp(app.root, app.options);
  app.page('pagehide', true);
  app.page('pageshow', true);
  assert.deepEqual(app.log, [['tips'], ['mount', 'history'], ['dispose', 'history'], ['tips off'], ['reload']]);
  app.page('pagehide', false);
  assert.equal(app.log.length, 5, 'reload can hide the already disposed document');
});

test('a document retained again before its reload lands asks for one reload per return and disposes once', () => {
  const app = harness();
  startApp(app.root, app.options);
  for (let index = 0; index < 2; index++) {
    app.page('pagehide', true);
    app.page('pageshow', true);
  }
  assert.deepEqual(app.log, [['tips'], ['mount', 'overview'], ['dispose', 'overview'], ['tips off'], ['reload'], ['reload']]);
});

test('an ordinary pageshow neither reloads nor mounts', () => {
  const app = harness();
  startApp(app.root, app.options);
  app.page('pageshow', false);
  assert.deepEqual(app.log, [['tips'], ['mount', 'overview']]);
});

test('the detail page explains status 6 (ended unexpectedly) and only for that status', async t => {
  for (const [status, label, hidden] of [[{ code: 6, name: 'halted' }, 'Ended unexpectedly', false],
    [{ code: 4, name: 'failed' }, 'Failed', true]]) {
    const dom = detailDOM();
    const id = JSON.parse(dom.document.getElementById('app-config').textContent).execution_id;
    const response = detailResponse(id);
    response.data.status = status;
    t.mock.method(globalThis, 'fetch', async url => {
      if (url.pathname.endsWith('/meta')) return jsonResponse(envelope(metadata()));
      if (url.pathname.endsWith('/server')) return jsonResponse(envelope({ server_name: 'Server' }));
      return jsonResponse(response);
    });
    const view = mountDetailScreen(dom.root);
    await settle();
    assert.equal(dom.field('status').textContent, label);
    assert.equal(dom.get('ended-unexpectedly').hidden, hidden);
    view.dispose();
    assert.equal(dom.get('ended-unexpectedly').hidden, true, 'disposal clears the note');
    t.mock.restoreAll();
  }
});
