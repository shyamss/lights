// lights.algoluna.com — "The Lights": request a new animation, see what's showing and what came before.
// Plain server-rendered HTML, no client-side JavaScript. Storage: Cloudflare D1 (binding DB).
import { checkPrompt, checkName, MAX_LEN, NAME_MAX } from "./validate.js";
import CSS from "./style.css.js";
import { playlistRoute, playlistData, playlistSummary } from './playlist.js';
import { readForm, RequestBodyError } from './body.js';

// cache-busting version for the stylesheet: changes whenever the CSS does
const CSS_VERSION = [...CSS].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7).toString(36);
const PER_HOUR = 5;        // requests per visitor per hour
const QUEUE_MAX = 200;     // stop accepting when this many are waiting

const SECURITY_HEADERS = {
  "content-security-policy":
    "default-src 'none'; style-src 'self'; img-src 'self' data:; media-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
  "x-content-type-options": "nosniff",
  "referrer-policy": "no-referrer",
  "permissions-policy": "camera=(), microphone=(), geolocation=()",
};

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    try {
      if (url.pathname.startsWith('/playlist') || url.pathname === '/api/playlist' || url.pathname === '/api/tree/sync') {
        const response = await playlistRoute(request, env);
        if (response) return response;
      }
      if (url.pathname === "/" && request.method === "GET") return await page(env, { sent: url.searchParams.has("sent") });
      if (url.pathname === "/request" && request.method === "POST") return await submit(request, env);
      if (url.pathname === "/style.css") return new Response(CSS, { headers: { "content-type": "text/css; charset=utf-8", "cache-control": "public, max-age=31536000, immutable" } });
      if (url.pathname === "/api/designs" && request.method === "GET") return json(await designs(env, true));
      if (url.pathname === "/api/active" && request.method === "GET") return json({ active: await active(env) });
      const media = url.pathname.match(/^\/media\/([a-z0-9_]{1,40})\.(mp4|png)$/);
      if (media && request.method === "GET") return await serveMedia(env, media[1], media[2], request.headers.get("range"));
      if (url.pathname === "/favicon.ico") return new Response(null, { status: 204 });
      if (url.pathname === "/robots.txt") return new Response("User-agent: *\nAllow: /\n", { headers: { "content-type": "text/plain" } });
      return html(layout("Not found", `<main><h1>Not found</h1><p><a href="/">Back to The Lights</a></p></main>`), 404);
    } catch (e) {
      if (e instanceof RequestBodyError) return html(layout('Invalid request', `<main><h1>Invalid request</h1><p>${esc(e.message)}</p></main>`), e.status);
      console.error(e);
      return html(layout("Something went wrong", `<main><h1>Something went wrong</h1><p>Please try again in a minute. <a href="/">Back</a></p></main>`), 500);
    }
  },
};

// ---------------------------------------------------------------------------------- data
async function designs(env, withCode) {
  const cols = withCode ? "name, prompt, description, code, created_at" : "name, prompt, description, preview, code, created_at";
  const { results } = await env.DB.prepare(`SELECT ${cols} FROM designs ORDER BY created_at DESC`).all();
  return results;
}

async function serveMedia(env, name, kind, range) {
  const row = await env.DB.prepare(`SELECT ${kind === "mp4" ? "mp4" : "poster"} AS b64 FROM media WHERE name = ?`).bind(name).first();
  if (!row) return new Response("Not found", { status: 404 });
  const bytes = Uint8Array.from(atob(row.b64), (c) => c.charCodeAt(0));
  const headers = {
    "content-type": kind === "mp4" ? "video/mp4" : "image/png",
    "cache-control": "public, max-age=31536000, immutable",     // URLs carry ?v=updated_at
    "x-content-type-options": "nosniff",
    "accept-ranges": "bytes",
  };
  // Safari only plays video from servers that honour byte ranges
  const m = range && range.match(/^bytes=(\d*)-(\d*)$/);
  if (m && (m[1] || m[2])) {
    const size = bytes.length;
    let start = m[1] ? Number(m[1]) : size - Number(m[2]);
    let end = m[1] && m[2] ? Number(m[2]) : size - 1;
    start = Math.max(0, start); end = Math.min(size - 1, end);
    if (start > end) return new Response(null, { status: 416, headers: { "content-range": `bytes */${size}` } });
    return new Response(bytes.slice(start, end + 1), { status: 206,
      headers: { ...headers, "content-range": `bytes ${start}-${end}/${size}` } });
  }
  return new Response(bytes, { headers });
}

async function mediaVersions(env) {
  const { results } = await env.DB.prepare("SELECT name, updated_at FROM media").all();
  return Object.fromEntries(results.map((r) => [r.name, encodeURIComponent(r.updated_at)]));
}

// User-started previews allow music playback without autoplay or unexpected sound.
function strip(d, v, { featured }) {
  const label = `Simulated view of the light string playing ${title(d.name)}`;
  if (!v) {
    return d.preview && featured ? `<img class="preview" src="${esc(d.preview)}" alt="${esc(label)}">` : "";
  }
  const poster = `/media/${esc(d.name)}.png?v=${v}`, clip = `/media/${esc(d.name)}.mp4?v=${v}`;
  return `<div class="strip${featured ? "" : " small"}">
      <video controls loop playsinline preload="metadata" poster="${poster}" aria-label="${esc(label)}"><source src="${clip}" type="video/mp4"><a href="${clip}">Play the preview</a></video>
    </div>`;
}

async function active(env) {
  const row = await env.DB.prepare("SELECT value FROM meta WHERE key = 'active'").first();
  return row ? row.value : null;
}

async function clientId(request, env) {
  const ip = request.headers.get("cf-connecting-ip") || "unknown";
  const data = new TextEncoder().encode(`${env.CLIENT_SALT || "lights"}:${ip}`);
  const digest = await crypto.subtle.digest("SHA-256", data);
  return [...new Uint8Array(digest)].slice(0, 12).map((b) => b.toString(16).padStart(2, "0")).join("");
}

// ---------------------------------------------------------------------------------- form
async function submit(request, env) {
  const type = request.headers.get("content-type") || "";
  if (!type.startsWith("application/x-www-form-urlencoded")) return page(env, { error: "Please use the form on this page." }, 400);
  if (Number(request.headers.get("content-length") || 0) > 4096) return page(env, { error: "That request is too long." }, 413);
  const form = await readForm(request, 4096);
  if ((form.get("website") || "") !== "") return redirect("/?sent=1#request");        // bot honeypot: pretend success
  const draftName = String(form.get("name") || "").slice(0, NAME_MAX);
  const check = checkPrompt(form.get("prompt"));
  if (!check.ok) return page(env, { error: check.error, draft: String(form.get("prompt") || "").slice(0, MAX_LEN), draftName }, 400);
  const who = checkName(form.get("name"));
  if (!who.ok) return page(env, { error: who.error, errorField: "name", draft: check.text, draftName }, 400);

  const client = await clientId(request, env);
  const recent = await env.DB.prepare(
    "SELECT COUNT(*) AS n FROM requests WHERE client = ? AND created_at > strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-1 hour')"
  ).bind(client).first();
  if (recent.n >= PER_HOUR) return page(env, { error: "Thanks! You've sent a few already. Please try again in an hour.", draft: check.text, draftName }, 429);
  const waiting = await env.DB.prepare("SELECT COUNT(*) AS n FROM requests WHERE status = 'queued'").first();
  if (waiting.n >= QUEUE_MAX) return page(env, { error: "The request list is full right now. Please try again later.", draft: check.text, draftName }, 503);

  // Recheck limits in the insertion statement: concurrent requests can all pass
  // the earlier counts before any one of them has inserted its row.
  const inserted = await env.DB.prepare(`INSERT INTO requests (prompt, client, name)
    SELECT ?, ?, ? WHERE
      (SELECT COUNT(*) FROM requests WHERE client = ? AND created_at > strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-1 hour')) < ?
      AND (SELECT COUNT(*) FROM requests WHERE status = 'queued') < ?`)
    .bind(check.text, client, who.name, client, PER_HOUR, QUEUE_MAX).run();
  if (!inserted.meta?.changes) return page(env, {error:'The request limit was reached while saving. Please try again later.', draft:check.text, draftName}, 429);
  return redirect("/?sent=1#request");
}

// ---------------------------------------------------------------------------------- page
async function page(env, { sent = false, error = null, errorField = "prompt", draft = "", draftName = "" } = {}, status = 200) {
  const [list, current, queue, versions, playlist] = await Promise.all([
    env.DB.prepare(`SELECT d.name, d.prompt, d.description, d.preview, d.code, d.created_at, r.name AS requester
                    FROM designs d LEFT JOIN requests r ON r.id = d.request_id ORDER BY d.created_at DESC`).all().then((r) => r.results),
    active(env),
    // never select the client hash here: only what is shown publicly
    env.DB.prepare(`SELECT prompt, name, created_at, status FROM requests
                    WHERE status IN ('queued', 'in_progress') ORDER BY id`).all().then((r) => r.results),
    mediaVersions(env),
    playlistData(env),
  ]);
  const waiting = queue.length;
  const featured = list.find((d) => d.name === current);

  const now = featured
    ? `<section class="now" aria-labelledby="now-title">
        <h2 id="now-title">Now showing</h2>
        <div class="card">
          ${strip(featured, versions[featured.name], { featured: true })}
          <p class="soon">Press play to watch. Composed displays include music; use the player to adjust the sound. This is a simulation of the lights.</p>
          <div>
            <h3>${esc(title(featured.name))}</h3>
            <p class="prompt">“${esc(featured.prompt)}”</p>
            ${featured.description ? `<p>${esc(featured.description)}</p>` : ""}
          </div>
        </div>
      </section>`
    : `<section class="now" aria-labelledby="now-title"><h2 id="now-title">Now showing</h2><p>${current ? esc(title(current)) : 'The lights are resting.'}</p></section>`;

  const notice = sent
    ? `<p class="notice ok" role="status">Thanks! Your request is in the list.</p>`
    : error ? `<p class="notice err" role="alert" id="prompt-error">${esc(error)}</p>` : "";

  const form = `<section id="request" aria-labelledby="request-title">
      <h2 id="request-title">Ask for a new design</h2>
      <p>Describe an animation in a sentence or two: colours, mood, movement, and whether it should move to music.
         Requests are read and made from time to time, so it may not appear right away.</p>
      ${notice}
      <form method="post" action="/request">
        <label for="prompt">Your idea</label>
        <textarea id="prompt" name="prompt" rows="3" maxlength="${MAX_LEN}" minlength="5" required
          ${error && errorField === "prompt" ? 'aria-invalid="true" aria-describedby="prompt-error prompt-hint"' : 'aria-describedby="prompt-hint"'}
          placeholder="Example: slow ocean waves in deep blue, with white foam on each beat">${esc(draft)}</textarea>
        <p id="prompt-hint" class="hint">Plain words only, up to ${MAX_LEN} characters. No links or code.</p>
        <label for="name">Your name <span class="optional">(optional)</span></label>
        <input id="name" name="name" type="text" maxlength="${NAME_MAX}" autocomplete="given-name" value="${esc(draftName)}"
          ${error && errorField === "name" ? 'aria-invalid="true" aria-describedby="prompt-error name-hint"' : 'aria-describedby="name-hint"'}>
        <p id="name-hint" class="hint">Shown next to your request. Letters only, up to ${NAME_MAX} characters.</p>
        <div class="trap" aria-hidden="true"><label for="website">Leave this empty</label><input id="website" name="website" tabindex="-1" autocomplete="off"></div>
        <button type="submit">Send request</button>
        ${waiting ? `<p class="hint">${waiting} ${waiting === 1 ? "request is" : "requests are"} waiting.</p>` : ""}
      </form>
    </section>`;

  const pending = queue.length ? `<section aria-labelledby="queue-title">
      <h2 id="queue-title">Waiting for review</h2>
      <p class="hint">Each request is reviewed before it's made, so not every idea will appear.</p>
      <ol class="queue">${queue.map((q) => `<li>
        <p class="req">“${esc(q.prompt)}”</p>
        <p class="meta">${q.name ? `${esc(q.name)} · ` : ""}<time datetime="${esc(q.created_at)}">${esc(when(q.created_at))}</time>${q.status === "in_progress" ? ' · <span class="badge">in the works</span>' : ""}</p>
      </li>`).join("")}</ol>
    </section>` : "";

  const rows = list.map((d) => `<tr${d.name === current ? ' class="current"' : ""}>
        <th scope="row">${esc(title(d.name))}${d.name === current ? ' <span class="badge">showing</span>' : ""}</th>
        <td>${strip(d, versions[d.name], { featured: false })}<p class="req">${esc(d.prompt)}</p>${d.requester ? `<p class="meta">Requested by ${esc(d.requester)}</p>` : ""}</td>
        <td><time datetime="${esc(d.created_at)}">${esc(day(d.created_at))}</time></td>
        <td><details><summary>View code</summary><pre><code>${esc(d.code)}</code></pre></details></td>
      </tr>`).join("");
  const past = `<section aria-labelledby="past-title">
      <h2 id="past-title">All designs</h2>
      ${list.length ? `<div class="table-wrap"><table>
        <thead><tr><th scope="col">Design</th><th scope="col">Request</th><th scope="col">Made</th><th scope="col">Code</th></tr></thead>
        <tbody>${rows}</tbody></table></div>` : "<p>No designs yet.</p>"}
    </section>`;

  const body = `<header><h1>The Lights</h1>
      <p class="lede">A strip of 100 colour lights, animated by short programs that AI writes from a plain description.
         Ask for an idea below, and see what's playing and everything made so far.</p></header>
    <main>${now}${playlistSummary(playlist)}${form}${pending}${past}</main>
    <footer><p>Made at <a href="https://www.algoluna.com/">AlgoLuna</a>.</p></footer>`;
  return html(layout("The Lights", body), status);
}

// ---------------------------------------------------------------------------------- helpers
function layout(t, body) {
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(t)}</title>
<meta name="description" content="Request a new animation for a strip of AI-animated lights.">
<link rel="stylesheet" href="/style.css?v=${CSS_VERSION}">
</head><body>${body}</body></html>`;
}

function html(s, status = 200) {
  return new Response(s, { status, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", ...SECURITY_HEADERS } });
}

function json(data) {
  return new Response(JSON.stringify(data), { headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...SECURITY_HEADERS } });
}

function redirect(to) {
  return new Response(null, { status: 303, headers: { location: to, ...SECURITY_HEADERS } });
}

export function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

export function title(name) {
  return String(name).replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function when(iso) {
  const d = new Date(iso);
  return isNaN(d) ? "" : d.toLocaleString("en-US", { year: "numeric", month: "short", day: "numeric",
                                                     hour: "numeric", minute: "2-digit", timeZone: "UTC" }) + " UTC";
}

function day(iso) {
  const d = new Date(iso);
  return isNaN(d) ? "" : d.toLocaleDateString("en-US", { year: "numeric", month: "short", day: "numeric", timeZone: "UTC" });
}
