# The Lights — lights.algoluna.com

Public page for the AI-animated light strip: what's showing now, a form to ask for a new design, and every
past design with its prompt and code (read-only).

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
