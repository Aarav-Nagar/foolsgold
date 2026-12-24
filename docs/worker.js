// Runs the real foolsgold package in the browser. Nothing here does statistics.
import { loadPyodide } from 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs';

const files = ['foolsgold/__init__.py', 'foolsgold/api.py', 'foolsgold/autolog.py', 'foolsgold/demo.py', 'foolsgold/ledger.py', 'foolsgold/reporting.py', 'foolsgold/stats.py', 'foolsgold/table.py', 'site_search.py'];
async function read(url) {
  for (let i = 0; ; i++) {
    try { const r = await fetch(url, i ? { cache: 'reload' } : {}); if (!r.ok) throw new Error(url + ' ' + r.status); return await r.text(); }
    catch (e) { if (i === 3) throw e; await new Promise(f => setTimeout(f, 500 * 2 ** i)); }
  }
}
const ready = (async () => {
  const [py, ...texts] = await Promise.all([loadPyodide({ indexURL: 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/' }), ...files.map(f => read('py/' + f))]);
  py.FS.mkdirTree('/site/foolsgold'); files.forEach((f, i) => py.FS.writeFile('/site/' + f, texts[i]));
  py.runPython('import sys, json\nsys.path.insert(0, "/site")\nimport site_search\ndef call(name, args):\n    try:\n        return json.dumps({"ok": getattr(site_search, name)(*json.loads(args))})\n    except site_search.BadFile as e:\n        return json.dumps({"bad": str(e)})');
  return py.globals.get('call');
})();
ready.then(() => postMessage({ ready: true }), e => postMessage({ failed: String(e) }));
onmessage = async ({ data }) => {
  try { const call = await ready; postMessage({ id: data.id, ...JSON.parse(call(data.name, JSON.stringify(data.args))) }); }
  catch (e) { postMessage({ id: data.id, error: String(e) }); }
};
