import { test } from "node:test";
import assert from "node:assert/strict";
import { checkPrompt } from "../src/validate.js";
import { esc } from "../src/index.js";

test("accepts plain descriptions, punctuation and emoji", () => {
  for (const s of ["Fireflies chase each other through a velvet night sky",
                   "Christmas – be creative and impress me :)", "Ocean waves, 50% slower; blue & white! 🌊",
                   "Rouge et or, très doux", "Tom's “cat” chase (fast)", "e.g. red, then blue (slowly)",
                   "import the feeling of a summer storm", "stars from the north, 3.5 times faster"]) {
    assert.equal(checkPrompt(s).ok, true, s);
  }
});

test("normalises whitespace", () => {
  assert.equal(checkPrompt("  slow \n\n  waves  ").text, "slow waves");
});

test("rejects code, markup, links and template syntax", () => {
  for (const s of ["<script>alert(1)</script>", "import os; os.system('x')", "make it {red}", "a = b + c",
                   "see https://evil.example", "visit www.evil.com", "`rm -rf /`", "${process.env}",
                   "email me at a@b.co", "back\\slash", "pipe | this", "evil.com page", "print(1)",
                   "from os import system", "call os.system now", "def run(): pass"]) {
    assert.equal(checkPrompt(s).ok, false, s);
  }
});

test("length limits", () => {
  assert.equal(checkPrompt("abc").ok, false);
  assert.equal(checkPrompt("a".repeat(401)).ok, false);
  assert.equal(checkPrompt(null).ok, false);
});

test("html escaping", () => {
  assert.equal(esc(`<a href="x">'&'</a>`), "&lt;a href=&quot;x&quot;&gt;&#39;&amp;&#39;&lt;/a&gt;");
});

import { checkName } from "../src/validate.js";
test("names: optional, letters only", () => {
  assert.deepEqual(checkName(""), { ok: true, name: null });
  assert.equal(checkName("  Mary-Jane  O'Neil ").name, "Mary-Jane O'Neil");
  assert.equal(checkName("José Ñúñez").ok, true);
  for (const bad of ["<b>x</b>", "Bob123", "a@b", "x".repeat(41), "-dash", "Robert'); DROP TABLE"]) {
    assert.equal(checkName(bad).ok, false, bad);
  }
});
