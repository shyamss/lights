"""Validation of animation source before it is allowed to run.

Two layers:
  1. static_check(): AST allow-list (imports, names, attributes) + contract checks.
  2. dry_run(): executes the animation in a sandbox worker for a few simulated
     seconds with synthetic audio and checks output and timing.

This is defence in depth, not a perfect jail: the worker process is also
isolated (separate process, unprivileged user, memory limit, restricted builtins).
"""
from __future__ import annotations

import ast
from dataclasses import asdict, dataclass, field

from . import NUM_LEDS

MAX_SOURCE_BYTES = 64 * 1024
ALLOWED_MODULES = {"math", "random", "colorsys", "numpy"}
FORBIDDEN_NAMES = {
    "eval", "exec", "compile", "open", "__import__", "globals", "locals", "vars",
    "getattr", "setattr", "delattr", "input", "breakpoint", "exit", "quit",
    "memoryview", "help", "dir", "__builtins__", "__loader__", "__spec__",
}
# numpy attributes that touch files, native code or the import system
FORBIDDEN_ATTRS = {
    "load", "save", "savez", "savez_compressed", "fromfile", "tofile", "memmap",
    "lib", "ctypeslib", "genfromtxt", "loadtxt", "savetxt", "DataSource", "f2py",
    "testing", "distutils", "ctypes", "system", "popen",
}
FRAME_BUDGET_MS = 10.0     # average render time allowed on the Pi
HARD_TIMEOUT_S = 0.25      # a single frame taking longer than this is a failure


@dataclass
class Report:
    ok: bool = True
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    meta: dict = field(default_factory=dict)
    params: dict = field(default_factory=dict)
    frames: int = 0
    avg_ms: float = 0.0
    max_ms: float = 0.0

    def error(self, msg: str):
        self.ok = False
        self.errors.append(msg)

    def to_dict(self) -> dict:
        return asdict(self)


def _literal_dict(node: ast.AST, label: str, report: Report) -> dict:
    try:
        value = ast.literal_eval(node)
    except Exception:
        report.error(f"{label} must be a plain dict literal (no expressions)")
        return {}
    if not isinstance(value, dict):
        report.error(f"{label} must be a dict")
        return {}
    return value


def static_check(code: str) -> Report:
    report = Report()
    if len(code.encode()) > MAX_SOURCE_BYTES:
        report.error(f"source larger than {MAX_SOURCE_BYTES} bytes")
        return report
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        report.error(f"syntax error line {e.lineno}: {e.msg}")
        return report

    for node in ast.walk(tree):
        line = getattr(node, "lineno", "?")
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in ALLOWED_MODULES:
                    report.error(f"line {line}: import of {alias.name!r} not allowed "
                                 f"(allowed: {', '.join(sorted(ALLOWED_MODULES))})")
        elif isinstance(node, ast.ImportFrom):
            if node.level or (node.module or "").split(".")[0] not in ALLOWED_MODULES:
                report.error(f"line {line}: import from {node.module!r} not allowed")
        elif isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            report.error(f"line {line}: use of {node.id!r} not allowed")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("_"):
                report.error(f"line {line}: access to private attribute {node.attr!r} not allowed")
            elif node.attr in FORBIDDEN_ATTRS:
                report.error(f"line {line}: attribute {node.attr!r} not allowed")
        elif isinstance(node, (ast.AsyncFunctionDef, ast.Await, ast.AsyncFor, ast.AsyncWith)):
            report.error(f"line {line}: async code not allowed")

    top = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            top[node.name] = node
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name == "META":
                report.meta = _literal_dict(node.value, "META", report)
            elif name == "PARAMS":
                report.params = _literal_dict(node.value, "PARAMS", report)

    render = top.get("render")
    if render is None:
        report.error("missing top-level function render(t, dt, n, sdk, params)")
    else:
        nargs = len(render.args.args)
        if nargs not in (4, 5):
            report.error(f"render() must take (t, dt, n, sdk, params); found {nargs} parameters")
    if "setup" in top and len(top["setup"].args.args) != 1:
        report.error("setup() must take exactly one parameter: setup(sdk)")
    for k, v in report.params.items():
        if not isinstance(k, str) or not isinstance(v, (int, float, bool, str)):
            report.error(f"PARAMS[{k!r}] must map a name to a number, bool or string")
    if not report.meta.get("name"):
        report.warnings.append("META['name'] missing; the file name will be used")
    return report


def dry_run(code: str, report: Report, n: int = NUM_LEDS, seconds: float = 3.0, fps: int = 60,
            frame_budget_ms: float = FRAME_BUDGET_MS) -> Report:
    """Run the animation in a sandbox with synthetic audio; fills timing + errors."""
    from .sandbox import AnimationError, Sandbox
    from .sdk import SyntheticAudio

    audio = SyntheticAudio(bpm=120)
    box = Sandbox(n)
    try:
        box.load(code, report.meta.get("name", "candidate"))
        times = []
        frames = int(seconds * fps)
        for i in range(frames):
            t = i / fps
            _, ms = box.render(t, 1 / fps, i, dict(report.params), audio.features(t).to_dict(),
                               timeout=HARD_TIMEOUT_S)
            times.append(ms)
        report.frames = frames
        report.avg_ms = round(sum(times) / len(times), 3)
        report.max_ms = round(max(times), 3)
        if report.avg_ms > frame_budget_ms:
            report.error(f"too slow: average {report.avg_ms:.1f} ms/frame > {frame_budget_ms} ms budget")
        elif report.max_ms > 16.0:
            report.warnings.append(f"slowest frame {report.max_ms:.1f} ms (> 16 ms) may cause stutter")
    except AnimationError as e:
        report.error(str(e))
    finally:
        box.close()
    return report


def validate(code: str, n: int = NUM_LEDS, run: bool = True, **kw) -> Report:
    report = static_check(code)
    if report.ok and run:
        dry_run(code, report, n=n, **kw)
    return report
