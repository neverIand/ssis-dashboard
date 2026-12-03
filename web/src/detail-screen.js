import { mountBootstrap } from './bootstrap.js';
import { mountDetail } from './render-detail.js';
import { openChangeStream } from './live-updates.js';

export function mountDetailScreen(root) {
  const dispose = mountBootstrap(root, { ready(metadata, api, config) {
    const live = openChangeStream({ config, metadata, window: root.ownerDocument.defaultView });
    let detail;
    try {
      detail = mountDetail(root, { metadata, api, executionId: config.execution_id, appBase: config.app_base,
        stream: live?.stream ?? null });
    } catch (error) {
      live?.dispose();               // a mount that fails leaves no stream behind
      throw error;
    }
    live?.attach(detail);
    return () => {
      live?.dispose();
      detail.dispose();
    };
  } });
  return { dispose };
}
