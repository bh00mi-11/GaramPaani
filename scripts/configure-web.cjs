// Amplify build step: only the public endpoint is written to the web bundle.
const fs = require('node:fs');
const path = require('node:path');
const raw = (process.env.GARAM_PANI_API_URL || '/api').trim().replace(/\/$/, '');
if (raw !== '/api') {
  const url = new URL(raw);
  if (url.protocol !== 'https:' || url.username || url.password || url.search || url.hash) {
    throw new Error('GARAM_PANI_API_URL must be an HTTPS API base URL without credentials, query or fragment');
  }
}
fs.writeFileSync(path.join(__dirname, '../web/config.js'),
  '// Generated public API endpoint; no credentials.\nwindow.GARAM_PANI_API_URL = ' + JSON.stringify(raw) + ';\n');
