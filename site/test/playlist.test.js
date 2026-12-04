import test from 'node:test';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { readFileSync } from 'node:fs';
import app from '../src/index.js';

const origin = 'https://lights.algoluna.com';
function environment() {
  const db = new DatabaseSync(':memory:');
  db.exec(readFileSync(new URL('../schema.sql', import.meta.url), 'utf8'));
  return {TREE_BRIDGE_KEY:'bridge-secret-for-tests', PLAYLIST_ADMIN_KEY:'owner-secret-for-tests', DB:{prepare(sql) {
    let values = [];
    return {bind(...args) {values=args; return this;},
      async first() {return db.prepare(sql).get(...values) || null;},
      async all() {return {results:db.prepare(sql).all(...values)};},
      async run() {return {meta:{changes:db.prepare(sql).run(...values).changes}};}};
  }}};
}
const heartbeat = (revision=0) => ({catalog:[
  {name:'sugar_plum_fairy_theatre',title:'Sugar Plum Fairy Theatre',duration_s:94.33},
  {name:'hall_of_the_mountain_king',title:'In the Hall of the Mountain King',duration_s:144.94}],
  playback:{name:'hall_of_the_mountain_king',volume:.9}, playlist:{enabled:false,error:null},applied_revision:revision});
function sync(env, data=heartbeat(), key=env.TREE_BRIDGE_KEY) {
  return app.fetch(new Request(origin+'/api/tree/sync',{method:'POST',headers:{Authorization:`Bearer ${key}`,'content-type':'application/json'},body:JSON.stringify(data)}),env);
}
function post(env, values, cookie='', url='/playlist', requestOrigin=origin) {
  return app.fetch(new Request(origin+url,{method:'POST',headers:{origin:requestOrigin,cookie,'content-type':'application/x-www-form-urlencoded'},body:new URLSearchParams(values)}),env);
}
async function login(env) {
  const response = await post(env,{key:env.PLAYLIST_ADMIN_KEY},'','/playlist/login');
  assert.equal(response.status,303);
  return response.headers.get('set-cookie').split(';')[0];
}

test('owner sign-in, safe cookies, CSRF protection and public read-only view', async () => {
  const env=environment();
  await sync(env);
  assert.equal((await post(env,{revision:0,mode:'sequence',action:'save'})).status,403);
  const signedIn=await post(env,{key:env.PLAYLIST_ADMIN_KEY},'','/playlist/login');
  assert.match(signedIn.headers.get('set-cookie'),/HttpOnly; Secure; SameSite=Strict/);
  const cookie=signedIn.headers.get('set-cookie').split(';')[0];
  assert.equal((await post(env,{revision:0,mode:'sequence',action:'save'},cookie,'/playlist','https://evil.example')).status,403);
  const publicPage=await (await app.fetch(new Request(origin+'/playlist'),env)).text();
  assert.match(publicPage,/Owner sign-in/);
  assert.doesNotMatch(publicPage,/name="mode"|bridge-secret|owner-secret/);
  const ownerPage=await (await app.fetch(new Request(origin+'/playlist',{headers:{cookie}}),env)).text();
  assert.match(ownerPage,/In the Hall of the Mountain King/);
  assert.match(ownerPage,/Add an existing song/);
});

test('add, reorder, remove, shuffle, start, next and stop sync to the tree', async () => {
  const env=environment();
  assert.equal((await sync(env,heartbeat(),'wrong')).status,401);
  assert.equal((await sync(env)).status,200);
  const cookie=await login(env);
  const edit=async (revision,action,extra={}) => {
    const response=await post(env,{revision,mode:'sequence',action,...extra},cookie);
    assert.equal(response.status,303,await response.text());
    return (await sync(env)).json();
  };
  let config=await edit(0,'add',{song:'sugar_plum_fairy_theatre'});
  assert.deepEqual(config.entries,['sugar_plum_fairy_theatre']);
  config=await edit(1,'add',{song:'hall_of_the_mountain_king'});
  config=await edit(2,'up:1');
  assert.deepEqual(config.entries,['hall_of_the_mountain_king','sugar_plum_fairy_theatre']);
  config=await edit(3,'restart',{mode:'shuffle'});
  assert.equal(config.mode,'shuffle'); assert.equal(config.enabled,true); assert.equal(config.action,'restart');
  config=await edit(4,'next',{mode:'shuffle',enabled:'yes'});
  assert.equal(config.action,'next');
  config=await edit(5,'remove:0',{enabled:'yes'});
  assert.deepEqual(config.entries,['sugar_plum_fairy_theatre']);
  config=await edit(6,'remove:0',{enabled:'yes'});
  assert.deepEqual(config.entries,[]); assert.equal(config.enabled,false);
  config=await edit(7,'stop'); assert.equal(config.enabled,false);
  const publicState=await (await app.fetch(new Request(origin+'/api/playlist'),env)).json();
  assert.equal(publicState.revision,8);
  const active=await (await app.fetch(new Request(origin+'/api/active'),env)).json();
  assert.equal(active.active,'hall_of_the_mountain_king');
});

test('stale tabs and unknown songs cannot overwrite the playlist', async () => {
  const env=environment(); await sync(env); const cookie=await login(env);
  assert.equal((await post(env,{revision:0,mode:'sequence',action:'add',song:'hall_of_the_mountain_king'},cookie)).status,303);
  const conflict=await post(env,{revision:0,mode:'sequence',action:'stop'},cookie);
  assert.match(await conflict.text(),/changed in another tab/);
  const unknown=await post(env,{revision:1,mode:'sequence',action:'add',song:'missing'},cookie);
  assert.match(await unknown.text(),/Choose an available song/);
  assert.equal((await (await sync(env)).json()).revision,1);
});

test('public-edit policy is explicit and offline edits remain queued', async () => {
  const env=environment(); env.PLAYLIST_PUBLIC='true'; await sync(env);
  assert.equal((await post(env,{revision:0,mode:'sequence',action:'add',song:'hall_of_the_mountain_king'})).status,303);
  const page=await (await app.fetch(new Request(origin+'/playlist'),env)).text();
  assert.match(page,/Changes saved. Waiting/);
  assert.doesNotMatch(page,/Owner sign-in/);
});

test('malformed heartbeats are rejected and a stopped tree clears stale Now showing', async () => {
  const env=environment();
  for (const bad of [null, [], {}, {...heartbeat(),catalog:[null]}, {...heartbeat(),catalog:[{name:'bad\n',title:'Bad',duration_s:1}]}, {...heartbeat(),catalog:[{name:'one',title:'One',duration_s:0}]}]) {
    assert.equal((await sync(env,bad)).status,400);
  }
  await sync(env);
  assert.equal((await (await app.fetch(new Request(origin+'/api/active'),env)).json()).active,'hall_of_the_mountain_king');
  await sync(env,{...heartbeat(),playback:{}});
  assert.equal((await (await app.fetch(new Request(origin+'/api/active'),env)).json()).active,null);
});

test('public heartbeat state drops private playback diagnostics', async () => {
  const env=environment();
  const data=heartbeat();
  data.playback.input_rms=.17;
  data.playback.private_device='private room microphone';
  data.playlist.gallery_error='private diagnostic path';
  await sync(env,data);
  const text=await (await app.fetch(new Request(origin+'/api/playlist'),env)).text();
  assert.doesNotMatch(text,/input_rms|private_device|private room|gallery_error|private diagnostic/);
});

test('body limits work without Content-Length and count bytes rather than characters', async () => {
  const env=environment();
  let response=await post(env,{key:'a'.repeat(5000)},'','/playlist/login');
  assert.equal(response.status,413);
  response=await app.fetch(new Request(origin+'/request',{method:'POST',headers:{'content-type':'application/x-www-form-urlencoded'},body:'prompt='+('a'.repeat(4100))}),env);
  assert.equal(response.status,413);
  response=await sync(env,{...heartbeat(),padding:'é'.repeat(33000)});
  assert.equal(response.status,413);
  const cookie=await login(env);
  response=await post(env,{revision:0,mode:'sequence',action:'save',padding:'a'.repeat(9000)},cookie);
  assert.equal(response.status,413);
});

test('concurrent visitor submissions cannot bypass the per-hour limit', async () => {
  const env=environment();
  const responses=await Promise.all(Array.from({length:12},()=>app.fetch(new Request(origin+'/request',{
    method:'POST',headers:{'content-type':'application/x-www-form-urlencoded','cf-connecting-ip':'test-visitor'},
    body:new URLSearchParams({prompt:'Deep ocean waves with gold reflections',name:'Visitor'})}),env)));
  assert.equal(responses.filter(r=>r.status===303).length,5);
  assert.equal(responses.filter(r=>r.status===429).length,7);
  assert.equal((await env.DB.prepare('SELECT COUNT(*) AS n FROM requests').first()).n,5);
});
