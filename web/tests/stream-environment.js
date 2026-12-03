// One tab's browser APIs for createChangeStream in screen tests (P5.3e): Web Locks, a channel, and EventSource
// instances the test fires frames on. Several tabs and handovers are the subject of change-stream.test.js.
export function streamEnvironment(window, document) {
  const held = new Set(), sources = [], errors = [];
  Object.assign(window, {
    document, isSecureContext: true, reportError: error => errors.push(error),
    navigator: { locks: {
      request(name, options, callback) {
        if (typeof options === 'function') [options, callback] = [{}, options];
        held.add(name);
        return Promise.resolve().then(() => callback({ name })).finally(() => held.delete(name));
      },
      query: async () => ({ held: [...held].map(name => ({ name, mode: 'exclusive' })), pending: [] }),
    } },
    BroadcastChannel: class { addEventListener() {} postMessage() {} close() {} },
    EventSource: class extends EventTarget {
      constructor(url) {
        super();
        Object.assign(this, { url, readyState: 0 });
        sources.push(this);
      }
      close() { this.readyState = 2; }
    },
    crypto: { randomUUID: () => '00000000-0000-4000-8000-000000000001' },
    performance: { now: () => Date.now() },
  });
  const fire = (type, data, id) => {
    const source = sources.at(-1);
    source.readyState = 1;
    source.dispatchEvent(Object.assign(new Event(type), { data: JSON.stringify(data), lastEventId: id }));
  };
  return {
    held, sources, errors,
    open: () => sources.filter(source => source.readyState !== 2),
    resync: () => fire('resync', { reason: 'subscribe' }, '0123456789abcdef:1'),
    changes: (sequence = 2) => fire('changes', { ids: null }, `0123456789abcdef:${sequence}`),
  };
}
