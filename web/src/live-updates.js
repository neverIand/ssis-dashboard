import { createChangeStream } from './change-stream.js';

// One change stream per page while /meta reports it (P5.3e). Its frames ask the screen's refresh owner for a refresh,
// and its state changes re-plan the owner's timer and redraw the status line. With the flag off there is no stream.
export function openChangeStream({ config, metadata, window, create = createChangeStream }) {
  if (metadata.capabilities.change_stream !== true) return null;
  let owner = null;
  const stream = create({ apiBase: config.api_base, enabled: true, environment: window,
    publish: () => owner?.streamChanged(), deliver: frame => owner?.request(frame) });
  return {
    stream,
    attach(value) { owner = value; },
    dispose() {
      owner = null;
      stream.dispose();
    },
  };
}
