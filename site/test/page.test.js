import test from "node:test";
import assert from "node:assert/strict";
import app from "../src/index.js";

test("featured and gallery previews offer user-started sound and playback controls", async () => {
  const env = { DB: { prepare(query) {
    return {
      bind() { return this; },
      async first() { return { value: "the_fire_march" }; },
      async all() {
        if (query.includes("FROM designs")) return { results: [{
          name: "the_fire_march", prompt: "An electronic symphony", description: "Fire",
          code: "", created_at: "2026-12-02T16:00:00Z",
        }] };
        if (query.includes("FROM media")) return { results: [{
          name: "the_fire_march", updated_at: "2026-12-02T16:00:00Z",
        }] };
        return { results: [] };
      },
    };
  } } };
  const response = await app.fetch(new Request("https://lights.algoluna.com/"), env);
  assert.equal(response.status, 200);
  const page = await response.text();
  const players = [...page.matchAll(/<video\b[^>]*>/g)].map(m => m[0]);
  assert.equal(players.length, 2);
  for (const player of players) {
    assert.match(player, /\bcontrols\b/);
    assert.match(player, /\bplaysinline\b/);
    assert.doesNotMatch(player, /\b(?:autoplay|muted)\b/);
  }
  assert.match(page, /Composed displays include music/);
  assert.match(page, /\/media\/the_fire_march\.mp4\?v=/);
});
