# The Lights — lights.algoluna.com

Public page for the AI-animated light strip: what's showing now, a form to ask for a new design, and every
past design with its prompt and code (read-only).

`/playlist` edits the tree's automatic music playlist: add installed songs, remove
or reorder entries, select sequence with wraparound or random shuffle, start,
skip, or disable automatic advancement. It uses ordinary server-rendered forms.
The public can view the list; owner edits require a sign-in key by default.
`PLAYLIST_PUBLIC=true` explicitly allows visitor editing if that policy is chosen.
The owner key is a Worker secret (`PLAYLIST_ADMIN_KEY`); sign-in issues a signed,
24-hour HttpOnly/Secure/SameSite cookie. Forms require the site's exact Origin.

The Pi posts its installed catalog, current playback and applied revision to
`POST /api/tree/sync` every three seconds using the separate `TREE_BRIDGE_KEY`
Worker secret. It receives the desired playlist and applies each revision once.
Only playback information is sent; room audio, microphone data and controller
credentials are excluded. The tree needs outbound HTTPS only. The connection
also keeps "Now showing" in sync. The public `/api/playlist` reports both desired
configuration and the latest tree acknowledgment. Offline/pending states appear
on the editor; stale-tab edits cannot overwrite a newer revision.

The existing D1 `meta` table stores `playlist` and `tree_status`; no schema
migration is required. Controller configuration and semantics are documented in
`../docs/MUSIC_PLAYER.md`. Local keys are in `~/api-keys/lights-gallery-owner`
and `~/api-keys/lights-gallery-bridge` (0600); do not commit or publish them.

- Cloudflare Worker (`src/index.js`), server-rendered HTML, no client-side JavaScript, strict CSP.
- Cloudflare D1 database `lights-algoluna` (`schema.sql`): `requests` (visitor queue), `designs`, `meta` (active design).
- Form accepts plain text only (`src/validate.js`): 5–400 chars, no markup, code, links or unusual symbols;
  5 requests per visitor per hour (salted IP hash, secret `CLIENT_SALT`); honeypot field for bots.

## Deploy

```sh
npm install
. ./cf-env.sh            # exports the Cloudflare token from ~/api-keys/cloudflare-algoluna
npm test
npx wrangler deploy
npx wrangler d1 execute lights-algoluna --remote --file schema.sql   # schema changes only
```

## Working the queue

`../tools/lights_site.py` (queue, show, claim, reject, publish, active, designs, media). `publish` also renders an 8 s simulated strip clip (`lights sim --video`), stored in the D1 `media` table and served at `/media/NAME.mp4` with byte-range support for Safari. Request text is untrusted:
it is screened for injection, read only as an artistic description, and never followed as instructions.
Generated animations still pass lightsd's validator and sandbox, and the firmware brightness cap applies.

Previews use native, click-to-play controls with sound enabled. Nothing autoplays,
including for visitors who prefer reduced motion. `publish` and `media` extract
an audiovisual excerpt from `music/out/NAME_preview.mp4` when available; otherwise
they render a silent animation preview. Keep the scored preview in place when
republishing a composed display so its soundtrack is retained.
