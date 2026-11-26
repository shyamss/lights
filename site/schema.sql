-- Visitor requests for new animation designs. Untrusted text: never executed, only read by the designer.
CREATE TABLE IF NOT EXISTS requests (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  prompt      TEXT NOT NULL,
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
  status      TEXT NOT NULL DEFAULT 'queued',   -- queued | in_progress | done | rejected
  note        TEXT,                              -- why rejected, or what was made
  design      TEXT,                              -- designs.name it produced
  client      TEXT,                              -- salted hash of the sender's IP, for rate limiting only (never shown)
  name        TEXT                               -- optional name the visitor gave (shown publicly)
);
CREATE INDEX IF NOT EXISTS requests_status ON requests(status, id);
CREATE INDEX IF NOT EXISTS requests_client ON requests(client, created_at);

-- Published designs (read-only on the site).
CREATE TABLE IF NOT EXISTS designs (
  name        TEXT PRIMARY KEY,
  prompt      TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  code        TEXT NOT NULL,
  preview     TEXT,                              -- data:image/png;base64 timeline (x = light, y = time)
  request_id  INTEGER,
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
  updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

-- Small key/value settings, e.g. active = currently showing design name.
CREATE TABLE IF NOT EXISTS meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

-- Simulated strip clips per design (base64): looping MP4 and a still PNG poster.
CREATE TABLE IF NOT EXISTS media (
  name        TEXT PRIMARY KEY,
  mp4         TEXT NOT NULL,
  poster      TEXT NOT NULL,
  updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
