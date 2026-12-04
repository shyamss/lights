// Playlist editor and outbound tree heartbeat. No controller credentials reach HTML.
import CSS from './style.css.js';
import { readForm, readText } from './body.js';
const STYLE_VERSION = [...CSS].reduce((h,c)=>(h*31+c.charCodeAt(0))>>>0,7).toString(36);
const DEFAULT = { entries: [], mode: 'sequence', enabled: false, revision: 0, action: null };
const NAME = /^[a-z][a-z0-9_]{0,39}$/;
const validName = value => typeof value === 'string' && NAME.exec(value)?.[0] === value;
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const title = s => String(s).replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
const headers = { 'cache-control': 'no-store', 'x-content-type-options': 'nosniff',
  'referrer-policy': 'no-referrer', 'content-security-policy': "default-src 'none'; style-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'" };
const json = (body, status = 200) => new Response(JSON.stringify(body), {status, headers: {...headers, 'content-type':'application/json'}});
const redirect = (path, extra = {}) => new Response(null, {status:303, headers:{...headers, location:path, ...extra}});
const doc = body => new Response(`<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Playlist · The Lights</title><link rel="stylesheet" href="/style.css?v=${STYLE_VERSION}"></head><body><header><h1>The Lights</h1><p><a href="/">Gallery</a> · Playlist</p></header><main>${body}</main></body></html>`, {headers:{...headers, 'content-type':'text/html; charset=utf-8'}});

async function record(env, key, fallback) {
  const row = await env.DB.prepare('SELECT value FROM meta WHERE key = ?').bind(key).first();
  try { return row ? JSON.parse(row.value) : fallback; } catch { return fallback; }
}
export async function playlistData(env) {
  const [desired, tree] = await Promise.all([record(env, 'playlist', DEFAULT), record(env, 'tree_status', null)]);
  return {desired, tree};
}
function fresh(tree) { return tree && Date.now() - tree.seen_at < 20000; }
export function playlistSummary({desired, tree}) {
  return `<section aria-labelledby="playlist-title"><h2 id="playlist-title">Tree playlist</h2>
    <p>${desired.entries.length} ${desired.entries.length === 1 ? 'song' : 'songs'} · ${desired.mode === 'shuffle' ? 'Shuffle' : 'In order, repeating'} · ${desired.enabled ? 'Automatic advance on' : 'Automatic advance off'}</p>
    <p class="hint">${fresh(tree) ? `Tree connected${tree.playback?.name ? ' · Playing ' + esc(title(tree.playback.name)) : ''}.` : 'Waiting for the tree to connect.'}</p>
    <a href="/playlist">View and edit playlist</a></section>`;
}

async function hmac(secret, value) {
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(secret), {name:'HMAC', hash:'SHA-256'}, false, ['sign']);
  return [...new Uint8Array(await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(value)))].map(b=>b.toString(16).padStart(2,'0')).join('');
}
async function equal(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string') return false;
  const digest = value => crypto.subtle.digest('SHA-256', new TextEncoder().encode(value));
  const [x,y] = await Promise.all([digest(a), digest(b)]);
  return new Uint8Array(x).reduce((diff, byte, i) => diff | (byte ^ new Uint8Array(y)[i]), 0) === 0;
}
async function canEdit(request, env) {
  if (env.PLAYLIST_PUBLIC === 'true') return true;
  if (!env.PLAYLIST_ADMIN_KEY) return false;
  const raw = (request.headers.get('cookie') || '').match(/(?:^|;\s*)lights_owner=([^;]+)/)?.[1] || '';
  const [expires, signature] = raw.split('.');
  return Number(expires) > Date.now() && Number(expires) < Date.now() + 86401000 && await equal(signature, await hmac(env.PLAYLIST_ADMIN_KEY, expires));
}
function sameOrigin(request) { return request.headers.get('origin') === new URL(request.url).origin; }

export async function playlistRoute(request, env) {
  const path = new URL(request.url).pathname;
  if (path === '/api/tree/sync' && request.method === 'POST') return sync(request, env);
  if (path === '/api/playlist' && request.method === 'GET') {
    const {desired, tree} = await playlistData(env);
    return json({ ...desired, tree });
  }
  if (path === '/playlist/login' && request.method === 'POST') {
    if (!sameOrigin(request)) return json({error:'Use the gallery sign-in form.'}, 403);
    const form = await readForm(request, 4096);
    if (!env.PLAYLIST_ADMIN_KEY || !await equal(String(form.get('key') || ''), env.PLAYLIST_ADMIN_KEY)) return doc('<h2>Sign-in failed</h2><p>The key was not accepted. <a href="/playlist">Try again</a>.</p>');
    const expires = String(Date.now() + 86400000);
    return redirect('/playlist', {'set-cookie':`lights_owner=${expires}.${await hmac(env.PLAYLIST_ADMIN_KEY, expires)}; HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age=86400`});
  }
  if (path === '/playlist/logout' && request.method === 'POST') {
    if (!sameOrigin(request)) return json({error:'Invalid origin'}, 403);
    return redirect('/playlist', {'set-cookie':'lights_owner=; HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age=0'});
  }
  if (path === '/playlist' && request.method === 'GET') return editor(request, env);
  if (path === '/playlist' && request.method === 'POST') {
    if (!sameOrigin(request) || !await canEdit(request, env)) return json({error:'Sign in to edit the playlist.'}, 403);
    return edit(request, env);
  }
  return null;
}

async function editor(request, env, message = '') {
  const {desired, tree} = await playlistData(env);
  const owner = await canEdit(request, env);
  const songs = tree?.catalog || [];
  const labels = new Map(songs.map(s => [s.name, s.title]));
  const enabled = desired.enabled;
  const stale = !fresh(tree);
  const pending = desired.revision > (tree?.applied_revision || 0);
  const errors = tree?.playlist?.error;
  const notice = message ? `<p class="notice err" role="alert">${esc(message)}</p>` : '';
  const status = `<p class="hint">${stale ? 'Tree offline. Saved changes will apply when it reconnects.' : pending ? 'Changes saved. Waiting for the tree to apply them.' : 'Playlist is synced with the tree.'}${tree?.playback?.name ? ` Playing: ${esc(labels.get(tree.playback.name) || title(tree.playback.name))}.` : ''}</p>
    ${errors ? `<p class="notice err" role="alert">${esc(errors)}</p>` : ''}`;
  const rows = desired.entries.map((name, i) => `<li class="playlist-row"><span><span class="muted">${i+1}.</span> ${esc(labels.get(name) || title(name))}${tree?.playback?.name === name ? ' <span class="badge">playing</span>' : ''}</span>
    ${owner ? `<span class="playlist-actions"><button name="action" value="up:${i}" aria-label="Move ${esc(title(name))} earlier" ${i === 0 ? 'disabled' : ''}>Earlier</button><button name="action" value="down:${i}" aria-label="Move ${esc(title(name))} later" ${i === desired.entries.length-1 ? 'disabled' : ''}>Later</button><button name="action" value="remove:${i}" aria-label="Remove ${esc(title(name))}">Remove</button></span>` : ''}</li>`).join('');
  const choices = songs.filter(s => !desired.entries.includes(s.name));
  const list = `<ol class="playlist-list">${rows}</ol>${rows ? '' : '<p>No songs selected yet. Add existing songs below.</p>'}`;
  const form = owner ? `<form method="post" action="/playlist"><input type="hidden" name="revision" value="${desired.revision}">
    ${list}<div class="playlist-add"><label for="song">Add an existing song</label><select name="song" id="song"><option value="">Choose a song</option>${choices.map(s => `<option value="${esc(s.name)}">${esc(s.title)}</option>`).join('')}</select><button name="action" value="add" ${choices.length ? '' : 'disabled'}>Add song</button></div>
    <label for="mode">Play order</label><select id="mode" name="mode"><option value="sequence" ${desired.mode === 'sequence' ? 'selected' : ''}>In sequence, wrap to the beginning</option><option value="shuffle" ${desired.mode === 'shuffle' ? 'selected' : ''}>Shuffle, choose a random next song</option></select>
    <p class="hint">Shuffle avoids playing the same song twice in a row when there are other choices.</p>
    <label class="check"><input type="checkbox" name="enabled" value="yes" ${enabled ? 'checked' : ''}> Automatically advance when a song finishes</label>
    <div class="playlist-actions"><button name="action" value="save">Save playlist</button><button name="action" value="restart" ${rows ? '' : 'disabled'}>Start playlist</button><button name="action" value="next" ${rows ? '' : 'disabled'}>Next song</button><button name="action" value="stop">Disable automatic advance</button></div>
    <p class="hint">Removing a playing song lets it finish. Disabling automatic advance leaves the current song repeating. The playlist runs on the tree even when this page is closed.</p></form>` : `${list}<form method="post" action="/playlist/login"><h3>Owner sign-in</h3><label for="key">Playlist sign-in key</label><input id="key" name="key" type="password" autocomplete="current-password" required><button type="submit">Sign in to edit</button></form>`;
  return doc(`<h2>Tree playlist</h2>${notice}${status}${form}<p class="hint"><a href="/playlist">Refresh playback status</a></p>${owner && env.PLAYLIST_PUBLIC !== 'true' ? '<form class="plain" method="post" action="/playlist/logout"><button>Sign out</button></form>' : ''}`);
}

async function edit(request, env) {
  if (Number(request.headers.get('content-length') || 0) > 8192) return json({error:'Form too large'}, 413);
  const form = await readForm(request, 8192);
  const {desired, tree} = await playlistData(env);
  if (String(desired.revision) !== form.get('revision')) return editor(request, env, 'The playlist changed in another tab. Review the current list and try again.');
  const entries = [...desired.entries];
  const action = String(form.get('action') || 'save');
  const mode = form.get('mode');
  if (!['sequence','shuffle'].includes(mode)) return editor(request, env, 'Choose sequence or shuffle.');
  let enabled = form.get('enabled') === 'yes';
  if (action === 'add') {
    const song = String(form.get('song') || '');
    if (!tree?.catalog?.some(s => s.name === song) || entries.includes(song) || entries.length >= 128) return editor(request, env, 'Choose an available song to add.');
    entries.push(song);
  } else if (/^(up|down|remove):\d+$/.test(action)) {
    const [kind, number] = action.split(':');
    const i = Number(number);
    if (i >= entries.length) return editor(request, env, 'That playlist entry no longer exists.');
    if (kind === 'remove') entries.splice(i,1);
    else {
      const j = i + (kind === 'up' ? -1 : 1);
      if (j >= 0 && j < entries.length) [entries[i], entries[j]] = [entries[j], entries[i]];
    }
  } else if (!['save','restart','next','stop'].includes(action)) return json({error:'Unknown action'}, 400);
  if (action === 'restart' || action === 'next') enabled = true;
  if (action === 'stop' || entries.length === 0) enabled = false;
  const next = {entries, mode, enabled, revision:desired.revision+1, action:['restart','next'].includes(action) && entries.length ? action : null};
  // Optimistic revision prevents a stale tab from silently losing somebody's edit.
  const result = await env.DB.prepare(`INSERT INTO meta (key,value) VALUES ('playlist',?)
    ON CONFLICT(key) DO UPDATE SET value=excluded.value WHERE json_extract(meta.value,'$.revision')=?`).bind(JSON.stringify(next),desired.revision).run();
  if (!result.meta?.changes) return editor(request, env, 'The playlist changed while saving. Please try again.');
  return redirect('/playlist');
}

async function sync(request, env) {
  if (!env.TREE_BRIDGE_KEY || !await equal(request.headers.get('authorization'), `Bearer ${env.TREE_BRIDGE_KEY}`)) return json({error:'Unauthorized'}, 401);
  const body = await readText(request, 65536);
  let data;
  try { data = JSON.parse(body); } catch { return json({error:'Invalid JSON'},400); }
  if (!data || typeof data !== 'object' || !Array.isArray(data.catalog) || data.catalog.length > 128
      || data.catalog.some(s => !s || !validName(s.name) || typeof s.title !== 'string' || s.title.length > 160 || !Number.isFinite(s.duration_s) || s.duration_s <= 0 || s.duration_s > 300)
      || new Set(data.catalog.map(s => s.name)).size !== data.catalog.length
      || !Number.isSafeInteger(data.applied_revision) || data.applied_revision < 0) return json({error:'Invalid tree state'},400);
  const playback = Object.fromEntries(['name','volume','paused','position_s','finished']
    .filter(key => data.playback && Object.hasOwn(data.playback,key)).map(key => [key,data.playback[key]]));
  if (playback.name !== undefined && !validName(playback.name)) return json({error:'Invalid playback name'},400);
  const incoming = data.playlist || {};
  const playlist = {
    entries:Array.isArray(incoming.entries) && incoming.entries.length <= 128 && incoming.entries.every(validName) ? incoming.entries : [],
    mode:incoming.mode === 'shuffle' ? 'shuffle' : 'sequence', enabled:incoming.enabled === true,
    index:Number.isInteger(incoming.index) ? incoming.index : -1,
    current:validName(incoming.current) ? incoming.current : null,
    error:incoming.error ? 'The controller could not apply the playlist. Check its local status.' : null,
  };
  const tree = {catalog:data.catalog, playback, playlist, applied_revision:data.applied_revision, seen_at:Date.now()};
  await env.DB.prepare("INSERT INTO meta (key,value) VALUES ('tree_status',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value").bind(JSON.stringify(tree)).run();
  const name = tree.playback.name;
  if (validName(name)) await env.DB.prepare("INSERT INTO meta (key,value) VALUES ('active',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value WHERE meta.value != excluded.value").bind(name).run();
  else await env.DB.prepare("DELETE FROM meta WHERE key = 'active'").run();
  const {desired} = await playlistData(env);
  return json(desired);
}
