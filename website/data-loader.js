/* Load local catalog indexes only when their page needs them; works offline. */
window.PortalData = (() => {
  const indexes = {
    skills: {path: 'data/skills-index.js', global: 'PATCHBENCH_SKILLS'},
    explorer: {path: 'data/explorer-index.js', global: 'PATCHBENCH_EXPLORER'}
  };
  const pending = new Map();
  function load(name) {
    const index = indexes[name];
    if (!index) return Promise.reject(new Error('Unknown catalog index.'));
    if (window[index.global]) return Promise.resolve(window[index.global]);
    if (pending.has(name)) return pending.get(name);
    const promise = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = index.path;
      const fail = () => {
        clearTimeout(timer);
        script.onload = script.onerror = null;
        script.remove();
        pending.delete(name);
        reject(new Error('Could not load ' + index.path + '. Keep the complete website folder together, then retry.'));
      };
      const timer = setTimeout(fail, 15000);
      script.onerror = fail;
      script.onload = () => {
        if (!window[index.global]) { fail(); return; }
        clearTimeout(timer);
        script.onload = script.onerror = null;
        resolve(window[index.global]);
      };
      document.head.appendChild(script);
    });
    pending.set(name, promise);
    return promise;
  }
  return {load};
})();
