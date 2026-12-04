"""Run one animation module inside an isolated worker process.

The engine talks to the worker over a Pipe:
    ("load", code, name)                         -> ("ok", meta, params) | ("error", msg)
    ("render", t, dt, frame, params, audio_dict) -> ("frame", rgb_bytes, ms) | ("error", msg)
    ("stop",)

If a render takes longer than its timeout the worker is killed (it may be stuck
in an infinite loop) and AnimationTimeout is raised.
"""
from __future__ import annotations

import builtins
import inspect
import multiprocessing as mp
import time
import traceback

from .validate import permitted_import, static_check

SAFE_BUILTINS = [
    "abs", "all", "any", "bool", "dict", "divmod", "enumerate", "filter", "float", "frozenset",
    "int", "isinstance", "len", "list", "map", "max", "min", "next", "pow", "print", "range",
    "reversed", "round", "set", "slice", "sorted", "str", "sum", "tuple", "zip", "iter",
    "True", "False", "None", "Exception", "ValueError", "IndexError", "KeyError", "TypeError",
    "ZeroDivisionError", "ArithmeticError", "StopIteration", "object", "staticmethod", "property",
    "classmethod", "super", "hash", "callable", "chr", "ord", "bin", "hex",
]
MEMORY_LIMIT_BYTES = 768 * 1024 * 1024


class AnimationError(Exception):
    """The animation failed to load or render."""


class AnimationTimeout(AnimationError):
    """A single call exceeded its time limit; the worker was killed."""


def _restricted_import(name, globals=None, locals=None, fromlist=(), level=0):
    # ndarray reductions import their implementation from C using the caller's
    # __import__. Allow those exact helpers; source-level dotted/private imports
    # remain rejected by static_check before the animation executes.
    if not level and name in {'numpy._core._methods', 'numpy.core._methods'}:
        return builtins.__import__(name, globals, locals, fromlist, level)
    if level or not permitted_import(name, fromlist):
        raise ImportError(f"import of {name!r} is not allowed in animations")
    return builtins.__import__(name, globals, locals, fromlist, level)


def _short_tb(exc: BaseException, filename: str, lines: list) -> str:
    """Error summary pointing at the line of animation source that failed."""
    frames = [f for f in traceback.extract_tb(exc.__traceback__) if f.filename == filename]
    where = ""
    if frames:
        no = frames[-1].lineno or 0
        src = lines[no - 1].strip() if 0 < no <= len(lines) else ""
        where = f" (line {no}: {src})"
    return f"{type(exc).__name__}: {exc}{where}"


def _worker_main(conn, n: int, branches=None):  # runs in the child process
    import os
    for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[var] = "1"  # BLAS thread pools reserve lots of virtual memory
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
        os.nice(5)  # never starve the engine loop
    except Exception:
        pass

    from .protocol import to_rgb_bytes
    from .sdk import SDK, AudioFeatures

    sdk = SDK(n,branches)
    render = None
    nargs = 5
    filename = "<animation>"
    lines: list = []
    while True:
        try:
            msg = conn.recv()
        except EOFError:
            return
        kind = msg[0]
        if kind == "stop":
            return
        if kind == "load":
            _, code, name = msg
            filename = f"<animation:{name}>"
            lines = code.splitlines()
            safe = {k: getattr(builtins, k) for k in SAFE_BUILTINS if hasattr(builtins, k)}
            safe["__import__"] = _restricted_import
            module = {"__builtins__": safe, "__name__": f"anim_{name}"}
            try:
                exec(compile(code, filename, "exec"), module)
                render = module.get("render")
                if not callable(render):
                    raise AnimationError("render() not defined")
                nargs = len(inspect.signature(render).parameters)
                setup = module.get("setup")
                if callable(setup):
                    setup(sdk)
                conn.send(("ok", module.get("META", {}), module.get("PARAMS", {})))
            except Exception as e:  # noqa: BLE001 - report anything to the engine
                render = None
                conn.send(("error", f"load failed: {_short_tb(e, filename, lines)}"))
        elif kind == "render":
            _, t, dt, frame, params, audio = msg
            if render is None:
                conn.send(("error", "no animation loaded"))
                continue
            sdk.frame = frame
            sdk.audio = AudioFeatures.from_dict(audio)
            start = time.perf_counter()
            try:
                args = (t, dt, n, sdk, params)[:nargs]
                rgb = to_rgb_bytes(render(*args), n)
                conn.send(("frame", rgb, (time.perf_counter() - start) * 1000.0))
            except Exception as e:  # noqa: BLE001
                conn.send(("error", f"render failed: {_short_tb(e, filename, lines)}"))


class Sandbox:
    """Engine-side handle to one worker process running one animation."""

    _ctx = mp.get_context("spawn")  # never fork: the engine has threads

    def __init__(self, n: int, branches=None):
        self.n = n
        self.meta: dict = {}
        self.params: dict = {}
        self._conn, child = self._ctx.Pipe()
        self._proc = self._ctx.Process(target=_worker_main, args=(child, n, branches), daemon=True)
        self._proc.start()
        child.close()

    def _call(self, msg, timeout: float):
        if not self._proc.is_alive():
            raise AnimationError("worker process is not running")
        try:
            self._conn.send(msg)
            if not self._conn.poll(timeout):
                self.kill()
                raise AnimationTimeout(f"{msg[0]} took longer than {timeout * 1000:.0f} ms (killed)")
            return self._conn.recv()
        except (EOFError, ConnectionError, OSError):
            self.kill()
            raise AnimationError("worker process died (memory limit or crash)") from None

    def load(self, code: str, name: str, timeout: float = 10.0):
        report = static_check(code)
        if not report.ok:
            raise AnimationError('; '.join(report.errors))
        reply = self._call(("load", code, name), timeout)
        if reply[0] == "error":
            raise AnimationError(reply[1])
        _, self.meta, self.params = reply
        return self.meta, self.params

    def render(self, t: float, dt: float, frame: int, params: dict, audio: dict, timeout: float):
        """Returns (rgb_bytes, render_ms)."""
        reply = self._call(("render", t, dt, frame, params, audio), timeout)
        if reply[0] == "error":
            raise AnimationError(reply[1])
        return reply[1], reply[2]

    @property
    def alive(self) -> bool:
        return self._proc.is_alive()

    def kill(self):
        if self._proc.is_alive():
            self._proc.kill()
        self._proc.join(timeout=1)

    def close(self):
        try:
            if self._proc.is_alive():
                self._conn.send(("stop",))
                self._proc.join(timeout=0.5)
        except (BrokenPipeError, OSError):
            pass
        self.kill()
        self._conn.close()
