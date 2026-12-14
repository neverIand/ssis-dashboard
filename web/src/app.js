// Start one screen per document, chosen by data-screen.
export function startApp(root, { window, screens, mountTips }) {
  let dispose, disposeTips;
  window.addEventListener('pagehide', () => {
    dispose?.();
    disposeTips?.();
  }, { once: true });
  window.addEventListener('pageshow', (event) => {
    if (event.persisted) window.location.reload();
  });
  try {
    // Tips whose markup is incomplete stop the start-up as a screen would, with nothing of theirs left behind.
    disposeTips = mountTips(root);
    if (!Object.hasOwn(screens, root.dataset.screen)) throw new TypeError('Unknown screen.');
    dispose = screens[root.dataset.screen](root).dispose;
  } catch {
    root.dataset.startup = 'error';
    root.querySelector('[data-app-status]').textContent =
      'The dashboard could not start. Reload the page or use the legacy dashboard.';
    root.querySelector('[data-app-status]').hidden = false;
  }
}
