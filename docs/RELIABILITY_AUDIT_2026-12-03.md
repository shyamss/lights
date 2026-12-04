# Code, reliability and skill audit — 2026-12-03

## Outcome and scope

Reviewed the controller engine, audio/source switching, sample transport and
callbacks, bundle loading/install, sandbox and validator, API/CLI, layouts and
serial protocol, preview/rescore pipeline, gallery bridge, public Worker request
and playlist paths, deployment/firmware source, tests, and both project skills.
This is a source review with regression remediation, not a formal security proof
or a physical hardware qualification. Firmware/deployment review was static.

The checkout already contained substantial uncommitted work. Existing work was
preserved; no git commit, push, controller restart, site deployment or firmware
flash was performed. Controller/site fixes are local pending deployment. The
local CLI and installed skill symlink use this checkout immediately.

Baseline: **148 Python tests and 11 site tests passed**. The initial audit
regression group exposed **19 failures** outside that existing coverage. After
fixes and additional concurrency, lifecycle and input tests: **185 Python tests
and 17 site tests pass**, an increase of 43 test cases across the two suites.

Read-only live check at completion: `carol_bells_color_journey` still selected,
100% volume, music playing, 60 fps, no reported playback errors, clipped samples
or underruns. The receiver is compatible with the legacy single-string profile,
but does not report the newer wiring fingerprint, so hardware verification remains
false. These observations concern the currently installed code, not deployment
validation of the local changes.

## Findings fixed locally

Priorities indicate the impact of the demonstrated failure, not a claim that an
unauthenticated public visitor could directly execute controller code.

| Priority | Finding and trigger | Resulting fix and evidence |
| --- | --- | --- |
| P1 | Source import checks accepted aliased forbidden exports, wildcard imports and NumPy submodule imports; ndarray `dump` could write files. Direct Sandbox loads did not enforce the AST checks. | Shared import policy, blocked unsafe exports/file interfaces, strict names, and AST validation at the worker entry point. Regression cases verify rejection before a temporary marker file can be created. Exact internal NumPy reduction helpers remain supported; every bundled animation validates. |
| P1 | Changing songs could reset volume, output/loop/microphone preferences or calibration, especially after selecting `none`. | Controller retains playback options unless explicitly overridden. CLI reads saved options and exposes both directions of boolean overrides (`--loop`, `--audible`, `--no-mic`). Stop/select/settings-retention regression passes. First-use source defaults remain unchanged. |
| P1 | A volume/pause command during bundle loading could update the old source, then disappear when the new source was installed. | Music controls and source selection share the same lock order. A coordinated two-thread test verifies that the volume command reaches the new source. |
| P1 | Parameter patches changed early fields before a later conversion failed; nonfinite values could enter live/persisted parameters. Invalid activation parameters could leak a worker and return HTTP 500. | Coerce into a candidate dictionary, reject nonfinite numeric defaults/updates, commit together, close workers on activation errors, return HTTP 422 for invalid activation values. Regression checks preserve the original parameters after a rejected patch. |
| P1 | A microphone processing abort was ignored by the duplex wrapper, allowing playback to continue despite a fatal reactive-input failure. Later watchdog errors could replace the original cause. | Propagate capture abort to the output callback, return silence/abort and retain the concrete microphone error. Existing DAC-clock, rollback, echo-reference and transport tests remain green. |
| P1/P2 | Serial writes could block indefinitely; short writes counted as successful frames. Shutdown left serial/render threads and the serial handle unmanaged. Reconnection retained an old receiver's wiring fingerprint. | Bounded serial write timeout, short-write failure handling, interruptible waits, joined render/serial workers, closed port, and invalidated receiver identity on disconnect/new boot. Regression tests cover low-fps shutdown, partial writes and a changed receiver profile. |
| P2 | Malformed state/configuration could prevent startup or kill a worker loop (for example, a list instead of a state object, invalid parameter maps, zero fps, nonfinite timing or non-object audio configuration). | Normalize invalid persisted top-level state, sanitize restored identifiers/preferences/revision shapes, and validate operational configuration before workers start. Configuration assignment is limited to actual dataclass fields. |
| P2 | A ZIP/NPZ disguised as `lights.npy` produced an unhandled attribute error instead of a validation error. | Require a single ndarray after loading and normalize malformed/truncated asset failures. Existing ZIP traversal, symlink, audio format and immutable-install checks still pass. |
| P2 | MP3 uploads buffered an unlimited request before enforcing size and reused a shared temporary filename. Site form/heartbeat limits trusted Content-Length or counted characters rather than bytes. | Count streamed bytes before retaining over-limit chunks, give each upload a unique temporary file, and use a shared bounded UTF-8/form reader on the Worker. Tests cover missing/false Content-Length, multibyte input, split UTF-8 characters and preserving an earlier successful upload. |
| P2 | Malformed gallery catalog/heartbeat data could fail an entire sync; stale active entries survived a stopped tree; future diagnostic fields could reach public state. Catalog I/O ran under the frame lock. | Validate catalog and heartbeat structure, skip corrupt local manifests, clear stale active state, report standalone animation selection, whitelist public playback/playlist fields and sanitize public error text. Catalog filesystem reads occur outside the frame lock. |
| P2 | Concurrent visitor requests could all pass the same pre-insertion rate/queue checks. | Recheck limits in the SQL insertion statement. Twelve simultaneous requests from one visitor result in five accepted rows and seven rate-limit responses. |
| P2 | Concurrent preview builders shared scratch WAV/video files, and failed renders could leave partial artifacts. Rescoring replaced a concise musical title with a long animation description. | Isolated per-build scratch directories and atomic replacement of completed previews; failed renders preserve the prior preview. Rescores retain the source musical title unless META explicitly supplies a new title. Parallel/failing-preview and title-preservation regressions pass. |

Main implementation locations: `lightsd/engine.py`, `config.py`, `validate.py`,
`sandbox.py`, `api.py`, `cli.py`; `lightsd/music/source.py`, `bundle.py`, `gallery.py`;
`tools/music_build.py`, `music_rescore.py`; `site/src/body.js`, `index.js`,
`playlist.js`. New controller regression cases are in `tests/test_reliability.py`;
related gallery/rescore and site tests are extended alongside their implementation.

## Skill and documentation audit

Both `compose-display` and `lights-requests` pass the skill validator. Markdown
reference links resolve. The installed compose-display skill is a symlink to the
repository skill, so there is no second copy to drift out of sync.

The manual workflow review covered: a simple play/volume command; a new energetic
commission; a color-only revision of approved motion/audio; public-queue triage;
publication; and a skill/audit-only request. The instructions preserve the scope
of those requests, keep public briefs untrusted, and do not authorize deployment
or playback merely because a review is requested. This was a manual instruction
review, not an independent agent execution experiment.

Recent artistic guidance remains explicit in the main composition skill and its
composition reference: preserve synchronization, tempo/mood matching, varied
whole-string motion and authored rests; broaden textures and edge character;
use bold, musically developing color and transform returning motifs; do not turn
an earlier palette criticism into a permanent color ban. Color-only revisions
preserve approved motion and audio, with checks appropriate to the revision.

Corrections from this audit:

- Operations now describe saved-option preservation and explicit overrides,
  while warning that an older installed controller may still discard settings.
- The queue skill's invalid `lights params NAME k=v` example is corrected to
  `lights params k=v`.
- Idle pulses are scoped to intentional live-audio idle behavior; scored rests
  and clearing pauses retain their meaning.
- Removed a blanket instruction to paraphrase brand/character names in owner
  briefs; public text should preserve the brief while omitting private details.
- SDK documentation no longer asserts a historical 80/255 firmware brightness
  cap. Checked-in firmware uses 255/255 with a 5 A power cap; installed firmware
  may differ. No hardware limits were changed.
- Documented root-module/safe-export import rules, finite/atomic parameters, and
  the actual limits of process isolation. The worker uses the daemon's OS user;
  it is not a separate filesystem/network jail.

## Validation

```
.venv/bin/python -m pytest tests/ spikes/music/test_overlays.py -q
# 185 passed; one existing Starlette/httpx TestClient deprecation warning

cd site && npm test
# 17 passed
```

Also passed: Python compilation checks for `lightsd`, `tools` and `tests`;
`bash -n deploy/deploy.sh`; `git diff --check`; both skill format validators;
and resolution of the skills' Markdown reference links. Tests use temporary
libraries, mocked devices, generated small audio bundles and in-memory SQLite;
no regression test connects to the tree or production database.

## Remaining work and limits

1. **P1: Stronger OS isolation if hostile Python must be supported.** AST/import
   checks reduce accidental/demonstrated unsafe operations, but NumPy and a shared
   daemon OS user are not a sufficient security boundary for adversarial code.
   A separate worker identity/filesystem/network policy needs a designed and
   tested deployment change. Do not expose arbitrary public code execution on
   the assumption that this audit made the Python worker a complete jail.
2. **P2: Deployment and hardware qualification.** Local tests do not establish
   ALSA/PyAudio behavior, serial reconnect recovery, actual firmware limits,
   speaker/light latency, acoustic echo rejection or a long-run soak on the Pi.
   Deploy controller/site changes with the current selection/settings captured,
   verify rollback and device availability, and check actual post-deploy playback.
   A newer firmware profile would be required for a verified wiring fingerprint;
   the legacy profile remains compatible and was not flashed during the audit.
3. **P2: Legacy MP3 output semantics.** `FileAudio._open_output` can fall back to
   analysis without audible output, and an unmatched requested output hint can
   fall through to the system device. This differs from strict scored-music
   startup. A follow-up should make the desired legacy fallback policy explicit,
   close resources on failed opens, and test startup/rollback on actual devices.
   Scored music is the active production path and retains strict device checks.
4. **P2: Release/publication atomicity.** `deploy/deploy.sh` overlays files in a
   live directory and restarts, without versioned release rollback. Gallery
   publishing performs several remote writes without one publication transaction.
   These deserve staging/rollback work and failure-injection tests before claiming
   transactional deployment/publication. They were reviewed, not executed.
5. **P3: Environment reproducibility.** Runtime apt dependencies and local Python
   dependencies are not one fully pinned/tested environment. The existing
   Starlette TestClient deprecation warning remains. Dependency migration should
   be checked against the Pi's distribution/Python and the full suite rather than
   upgraded incidentally during a behavior audit. Firmware was not compiled or
   tested on hardware in this pass.

The remaining items are explicit follow-up scope, not claims of verification.
