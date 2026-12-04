"""`lights` command-line tool (runs on the PC or the Pi).

Local (no Pi needed):
    lights validate FILE                 static + dry-run checks
    lights sim FILE [--seconds 4] [--image out.png] [--video out.mp4 [--poster still.png]] [--live]

Remote (talks to lightsd; LIGHTS_URL, token from LIGHTS_TOKEN or ~/api-keys/lightsd-token):
    lights push FILE [--name N] [--activate] [-p key=value ...]
    lights play NAME [-p key=value ...]
    lights list | status | stop | get NAME | delete NAME
    lights params key=value ...
    lights fallback off|rainbow|warm_breathe
    lights preview                       print the browser preview URL
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from pathlib import Path

DEFAULT_URL = "http://10.0.0.219:8080"
TOKEN_PATHS = [Path.home() / "api-keys" / "lightsd-token", Path.home() / ".config" / "lightsd" / "token"]


# ---------------------------------------------------------------- helpers
def _kv(pairs) -> dict:
    out = {}
    for p in pairs or []:
        k, sep, v = p.partition("=")
        if not sep:
            raise SystemExit(f"expected key=value, got {p!r}")
        try:
            out[k] = json.loads(v)
        except ValueError:
            out[k] = v
    return out


def _token() -> str:
    if os.environ.get("LIGHTS_TOKEN"):
        return os.environ["LIGHTS_TOKEN"]
    for p in TOKEN_PATHS:
        if p.exists():
            return p.read_text().strip()
    raise SystemExit(f"no API token: set LIGHTS_TOKEN or create {TOKEN_PATHS[0]}")


def _api(method: str, path: str, body=None, raw: bytes | None = None):
    url = os.environ.get("LIGHTS_URL", DEFAULT_URL).rstrip("/") + urllib.parse.quote(path)
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    ctype = "application/octet-stream" if raw is not None else "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {_token()}", "Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        try:
            detail = json.loads(detail).get("detail", detail)
        except ValueError:
            pass
        raise SystemExit(f"HTTP {e.code}: {detail}") from None
    except urllib.error.URLError as e:
        raise SystemExit(f"cannot reach lightsd at {url}: {e.reason}") from None


def _print(obj):
    print(json.dumps(obj, indent=2))


def _print_report(rep: dict):
    state = "OK" if rep["ok"] else "REJECTED"
    timing = f" avg {rep['avg_ms']} ms, max {rep['max_ms']} ms over {rep['frames']} frames" if rep.get("frames") else ""
    print(f"{state}{timing}")
    for e in rep.get("errors", []):
        print(f"  error: {e}")
    for w in rep.get("warnings", []):
        print(f"  warning: {w}")


def write_png(path: str, rows: list[bytes], width: int):
    """Minimal RGB PNG writer (no Pillow needed). rows: list of width*3 bytes."""
    raw = b"".join(b"\x00" + r for r in rows)
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, len(rows), 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    Path(path).write_bytes(png)


# ---------------------------------------------------------------- commands
def cmd_validate(args):
    from .validate import validate
    from .layout import Layout
    layout=Layout.from_file(args.layout) if args.layout else Layout()
    rep = validate(Path(args.file).read_text(),n=layout.n,branches=layout.logical_spec()).to_dict()
    _print_report(rep)
    return 0 if rep["ok"] else 1


def cmd_sim(args):
    from . import NUM_LEDS
    from .sandbox import AnimationError, Sandbox
    from .sdk import SyntheticAudio
    from .validate import static_check
    from .layout import Layout

    code = Path(args.file).read_text()
    rep = static_check(code)
    if not rep.ok:
        _print_report(rep.to_dict())
        return 1
    layout=Layout.from_file(args.layout) if args.layout else Layout(NUM_LEDS)
    n, fps = layout.n, args.fps
    params = {**rep.params, **_kv(args.param)}
    audio = SyntheticAudio(bpm=args.bpm)
    box = Sandbox(n,layout.logical_spec())
    rows, times = [], []
    live = args.live and sys.stdout.isatty()
    try:
        box.load(code, rep.meta.get("name", Path(args.file).stem))
        frames = int(args.seconds * fps)
        for i in range(frames):
            t = i / fps
            rgb, ms = box.render(t, 1 / fps, i, params, audio.features(t).to_dict(), timeout=0.25)
            rows.append(rgb)
            times.append(ms)
            if live:
                line = "".join(f"\x1b[38;2;{rgb[j*3]};{rgb[j*3+1]};{rgb[j*3+2]}m█" for j in range(n))
                sys.stdout.write("\r" + line + "\x1b[0m")
                sys.stdout.flush()
                time.sleep(1 / fps)
    except AnimationError as e:
        print(f"\nFAILED at frame {len(rows)}: {e}")
        return 1
    finally:
        box.close()
    if live:
        print()
    lum = [sum(r) / len(r) for r in rows]
    print(f"{len(rows)} frames @ {fps} fps, render avg {sum(times)/len(times):.2f} ms max {max(times):.2f} ms, "
          f"mean level {sum(lum)/len(lum):.0f}/255 (min {min(lum):.0f}, max {max(lum):.0f})")
    if args.image:
        scale = max(1, args.zoom)
        big = [bytes(b for px in range(n) for b in r[px*3:px*3+3] * scale) for r in rows]
        write_png(args.image, big, n * scale)
        print(f"timeline image: {args.image} (x = pixel, y = time, {len(rows)} rows)")
    if args.video:
        from .strip_video import write_video
        write_video(args.video, rows, n, fps, poster=args.poster,layout=layout)
        print(f"strip video: {args.video} ({Path(args.video).stat().st_size // 1024} KB)"
              + (f", poster {args.poster}" if args.poster else ""))
    return 0


def cmd_layout(args):
    from .layout import Layout
    if not args.file:
        if args.firmware_header:raise SystemExit('provide a layout file to generate firmware')
        _print(_api('GET','/api/layout'))
        return
    layout=Layout.from_file(args.file)
    _print(layout.to_dict())
    if args.firmware_header:
        Path(args.firmware_header).write_text(layout.firmware_header())
        print(f'firmware header: {args.firmware_header}')


def cmd_push(args):
    code = Path(args.file).read_text()
    rep = _api("POST", "/api/animations", {"code": code, "name": args.name, "activate": args.activate,
                                            "params": _kv(args.param) or None})
    _print_report(rep)
    if rep.get("saved"):
        print(f"saved as {rep['name']}" + (" and activated" if rep.get("activated") else ""))
    return 0 if rep["ok"] else 1


def cmd_play(args):
    s = _api("POST", f"/api/animations/{args.name}/activate", {"params": _kv(args.param) or None})
    print(f"playing {s['active']} {s['params']}")


def cmd_list(args):
    for a in _api("GET", "/api/animations"):
        flags = ("*" if a["active"] else " ") + ("!" if a.get("broken") or not a["valid"] else " ")
        audio = " [audio]" if a["audio"] else ""
        print(f"{flags} {a['name']:<22}{audio} {a['description']}")


def cmd_status(args):
    _print(_api("GET", "/api/status"))


def cmd_params(args):
    _print(_api("PATCH", "/api/params", _kv(args.pairs)))


def cmd_stop(args):
    _api("POST", "/api/stop", {})
    print("stopped; ESP32 fallback takes over in ~1 s")


def cmd_get(args):
    print(_api("GET", f"/api/animations/{args.name}")["code"], end="")


def cmd_delete(args):
    _print(_api("DELETE", f"/api/animations/{args.name}"))


def cmd_fallback(args):
    _print(_api("POST", "/api/fallback", {"mode": args.mode}))


def cmd_audio(args):
    a = args.action
    if a in (None, "status"):
        _print(_api("GET", "/api/audio"))
    elif a == "play":
        if not args.target:
            raise SystemExit("usage: lights audio play FILE.mp3 [--once] [--silent]")
        src = Path(args.target)
        name = src.name
        if src.is_file():   # local file: upload unless the Pi already has it
            if name not in _api("GET", "/api/audio")["files"]:
                print(f"uploading {name} ({src.stat().st_size / 1e6:.1f} MB)...")
                _api("PUT", f"/api/audio/files/{name}", raw=src.read_bytes())
        _print(_api("POST", "/api/audio/source", {"source": "file", "file": name,
                                                   "loop": not args.once, "play": not args.silent}))
    elif a in ("mic", "synthetic", "none"):
        _print(_api("POST", "/api/audio/source", {"source": a}))
    elif a == "rm":
        _print(_api("DELETE", f"/api/audio/files/{args.target}"))
    else:
        raise SystemExit(f"unknown audio action {a!r}")


def cmd_preview(args):
    url = os.environ.get("LIGHTS_URL", DEFAULT_URL).rstrip("/")
    print(f"{url}/?token={_token()}")


def cmd_music(args):
    action, target = args.action, args.target
    if action == 'status':
        _print(_api('GET', '/api/music'))
    elif action == 'push':
        if not target:
            raise SystemExit('usage: lights music push BUNDLE.zip')
        path = Path(target)
        _print(_api('PUT', f'/api/music/bundles/{path.stem}', raw=path.read_bytes()))
    elif action == 'play':
        if not target:
            raise SystemExit('usage: lights music play NAME [--volume 0.25] [--mic]')
        current = _api('GET', '/api/audio').get('spec') or {}
        options = {key: current[key] for key in ('volume', 'loop', 'play', 'mic', 'latency_ms', 'echo_delay_ms')
                   if key in current}
        for key in ('volume', 'mic', 'latency_ms', 'echo_delay_ms'):
            value = getattr(args, key)
            if value is not None:
                options[key] = value
        if args.once is not None:
            options['loop'] = not args.once
        if args.silent is not None:
            options['play'] = not args.silent
        _print(_api('POST', '/api/audio/source', dict(source='music', name=target, **options)))
    elif action == 'stop':
        _print(_api('POST', '/api/audio/source', {'source': 'none'}))
    elif action in ('pause', 'resume'):
        _print(_api('PATCH', '/api/music', {'paused': action == 'pause'}))
    elif action in ('volume', 'trigger'):
        try:
            value = float(target) if target is not None else (0.5 if action == 'trigger' else None)
        except ValueError:
            raise SystemExit(f'{action} requires a number between 0 and 1') from None
        if value is None or not 0 <= value <= 1:
            raise SystemExit(f'{action} requires a number between 0 and 1')
        _print(_api('PATCH', '/api/music', {action: value}))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="lights", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("validate"); p.add_argument("file"); p.add_argument('--layout'); p.set_defaults(fn=cmd_validate)
    p = sub.add_parser("sim")
    p.add_argument("file"); p.add_argument("--seconds", type=float, default=4.0); p.add_argument("--fps", type=int, default=30)
    p.add_argument('--layout',help='named branch layout JSON')
    p.add_argument("--bpm", type=float, default=120.0); p.add_argument("--image"); p.add_argument("--zoom", type=int, default=4)
    p.add_argument("--video", help="write a looping MP4 of the lit string (needs ffmpeg)")
    p.add_argument("--poster", help="with --video: also write a still PNG of one frame")
    p.add_argument("--live", action="store_true", help="animate in the terminal (truecolor)")
    p.add_argument("-p", "--param", action="append"); p.set_defaults(fn=cmd_sim)
    p = sub.add_parser("push")
    p.add_argument("file"); p.add_argument("--name"); p.add_argument("--activate", action="store_true")
    p.add_argument("-p", "--param", action="append"); p.set_defaults(fn=cmd_push)
    p = sub.add_parser("play"); p.add_argument("name"); p.add_argument("-p", "--param", action="append"); p.set_defaults(fn=cmd_play)
    p = sub.add_parser("list"); p.set_defaults(fn=cmd_list)
    p = sub.add_parser("status"); p.set_defaults(fn=cmd_status)
    p = sub.add_parser("params"); p.add_argument("pairs", nargs="+"); p.set_defaults(fn=cmd_params)
    p = sub.add_parser("stop"); p.set_defaults(fn=cmd_stop)
    p = sub.add_parser("get"); p.add_argument("name"); p.set_defaults(fn=cmd_get)
    p = sub.add_parser("delete"); p.add_argument("name"); p.set_defaults(fn=cmd_delete)
    p = sub.add_parser("fallback"); p.add_argument("mode", choices=["off", "rainbow", "warm_breathe"]); p.set_defaults(fn=cmd_fallback)
    p = sub.add_parser("preview"); p.set_defaults(fn=cmd_preview)
    p = sub.add_parser('layout',help='inspect layout or generate an ESP32 branch header')
    p.add_argument('file',nargs='?'); p.add_argument('--firmware-header'); p.set_defaults(fn=cmd_layout)
    p = sub.add_parser("audio", help="audio source: status | play FILE | mic | synthetic | none | rm FILE")
    p.add_argument("action", nargs="?", choices=["status", "play", "mic", "synthetic", "none", "rm"])
    p.add_argument("target", nargs="?")
    p.add_argument("--once", action="store_true", help="play the file once instead of looping")
    p.add_argument("--silent", action="store_true", help="drive the lights without playing sound on the Pi")
    p.set_defaults(fn=cmd_audio)

    p = sub.add_parser('music', help='scored music: push, play, status, pause, resume, volume, trigger, stop')
    p.add_argument('action', nargs='?', default='status',
                   choices=['push', 'play', 'status', 'pause', 'resume', 'volume', 'trigger', 'stop'])
    p.add_argument('target', nargs='?')
    p.add_argument('--volume', type=float, help='override the saved master volume (0–1)')
    looping = p.add_mutually_exclusive_group()
    looping.add_argument('--once', dest='once', action='store_true')
    looping.add_argument('--loop', dest='once', action='store_false')
    output = p.add_mutually_exclusive_group()
    output.add_argument('--silent', dest='silent', action='store_true', help='advance without audio output')
    output.add_argument('--audible', dest='silent', action='store_false', help='enable audio output')
    p.add_argument('--mic', action=argparse.BooleanOptionalAction, default=None,
                   help='override saved microphone reactivity')
    p.add_argument('--latency-ms', type=float, help='override extra light delay for speaker latency')
    p.add_argument('--echo-delay-ms', type=float, help='override speaker-to-microphone acoustic delay')
    p.set_defaults(once=None, silent=None)
    p.set_defaults(fn=cmd_music)

    args = ap.parse_args(argv)
    return args.fn(args) or 0


if __name__ == "__main__":
    sys.exit(main())
