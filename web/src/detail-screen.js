import { mountBootstrap } from './bootstrap.js';
import { mountDetail } from './render-detail.js';

export function mountDetailScreen(root) {
  const dispose = mountBootstrap(root, { ready(metadata, api, config) {
    const detail = mountDetail(root, { metadata, api, executionId: config.execution_id, appBase: config.app_base });
    return detail.dispose;
  } });
  return { dispose };
}
