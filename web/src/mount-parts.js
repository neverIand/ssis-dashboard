// The parts of one mount, disposed in reverse order. A mount that throws partway (served markup that lacks a node)
// disposes the parts it already has before the error leaves, so no listener or window handler outlives it.
// The nodes a mount needs, including those it uses only when it renders or is disposed: a missing one throws while
// mounting, so the caller never keeps a component that fails later.
export function requireNodes(what, ...nodes) {
  if (nodes.some(node => !node)) throw new TypeError(`Missing ${what} markup.`);
}

export function mountParts(build) {
  const parts = [];
  // A part is held once, however often it is owned, so it is released once.
  const own = part => { if (!parts.includes(part)) parts.push(part); return part; };
  const release = part => { if (typeof part === 'function') part(); else part.dispose(); };
  // With parts named, only those are released now, in the order given; the rest wait for a later dispose().
  const dispose = (...only) => {
    if (only.length) {
      for (const part of only) if (parts.includes(part)) { parts.splice(parts.indexOf(part), 1); release(part); }
      return;
    }
    for (const part of parts.splice(0).reverse()) release(part);
  };
  try { return build(own, dispose); } catch (error) {
    // Every part is released; the mount's own error is the one reported.
    for (const part of parts.splice(0).reverse()) try { release(part); } catch { /* reported below */ }
    throw error;
  }
}
