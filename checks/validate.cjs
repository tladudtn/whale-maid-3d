const v = require('gltf-validator'), fs = require('fs');
(async () => { for (const f of process.argv.slice(2)) { const r = await v.validateBytes(new Uint8Array(fs.readFileSync(f)), { maxIssues: 400 });
  const c = {}; for (const m of r.issues.messages) c[m.severity + ' ' + m.code] = (c[m.severity + ' ' + m.code] || 0) + 1;
  console.log(f.split('/').pop(), 'errors', r.issues.numErrors, 'warnings', r.issues.numWarnings, 'infos', r.issues.numInfos, JSON.stringify(c)); if (r.issues.numErrors) console.log(r.issues.messages.filter(m => m.severity === 0).slice(0, 4)); } })();
