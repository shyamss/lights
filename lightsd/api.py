"""HTTP control API (FastAPI). All /api routes need `Authorization: Bearer <token>`
(or `?token=` for the WebSocket / browser preview).

    GET    /                        browser preview page
    GET    /api/status
    GET    /api/animations          list with meta/params/valid
    GET    /api/animations/{name}   source code
    POST   /api/animations          {code, name?, activate?, params?} -> validation report (+ saved/activated)
    POST   /api/validate            {code} -> validation report (nothing saved)
    POST   /api/animations/{name}/activate   {params?}
    DELETE /api/animations/{name}
    PATCH  /api/params              {key: value, ...} for the active animation
    POST   /api/stop                stop sending frames (ESP32 built-in fallback runs)
    POST   /api/fallback            {mode: off|rainbow|warm_breathe}
    GET    /api/audio               current audio source + uploaded media files
    PUT    /api/audio/files/{file}  raw MP3 body -> stored in <data_dir>/media
    DELETE /api/audio/files/{file}
    POST   /api/audio/source        {source: mic|file|synthetic|none, file?, loop?, play?, bpm?}
    GET    /api/music               installed scores and music playback status
    PUT    /api/music/bundles/{name}  ZIP data-only score bundle
    PATCH  /api/music               {paused?, volume?, trigger?}
    WS     /api/preview?token=      binary frames (n*3 RGB bytes) at ~30 fps
"""
from __future__ import annotations

import asyncio
import hmac
import re
import tempfile
from pathlib import Path

from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

from . import protocol
from .library import check_name
from .sandbox import AnimationError
from .validate import validate
from .music.bundle import MAX_BYTES as MAX_MUSIC_BYTES, install_bundle

WEB_DIR = Path(__file__).parent / "web"
MEDIA_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._ -]{0,99}\.mp3$")
MAX_MEDIA_BYTES = 100 * 1024 * 1024


def create_app(engine, library, token: str) -> FastAPI:
    app = FastAPI(title="lightsd", version="1.0")

    def auth(request: Request):
        header = request.headers.get("authorization", "")
        supplied = header[7:] if header.lower().startswith("bearer ") else request.query_params.get("token", "")
        if not hmac.compare_digest(supplied.encode(), token.encode()):
            raise HTTPException(401, "missing or invalid token")

    async def bounded_body(request, limit, detail):
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > limit:
                raise HTTPException(413, detail)
            data.extend(chunk)
        return data

    def _activate(name: str, params: dict | None):
        try:
            engine.activate(name, params=params)
        except KeyError:
            raise HTTPException(404, f"no animation named {name!r}") from None
        except AnimationError as e:
            raise HTTPException(422, f"activation failed: {e}") from None
        except (ValueError, TypeError, OverflowError) as e:
            raise HTTPException(422, f"bad activation value: {e}") from None

    @app.get("/", response_class=HTMLResponse)
    def preview_page():
        return (WEB_DIR / "preview.html").read_text()

    @app.get("/api/status", dependencies=[Depends(auth)])
    def status():
        return engine.status()

    @app.get("/api/animations", dependencies=[Depends(auth)])
    def list_animations():
        active = engine.current.name if engine.current and engine.audio.name != 'music' else None
        items = library.list()
        for it in items:
            it["active"] = it["name"] == active
            it["broken"] = engine.broken.get(it["name"])
        return items

    @app.get("/api/animations/{name}", dependencies=[Depends(auth)])
    def get_animation(name: str):
        try:
            return {"name": name, "code": library.get(name)}
        except (KeyError, ValueError):
            raise HTTPException(404, f"no animation named {name!r}") from None

    @app.post("/api/validate", dependencies=[Depends(auth)])
    def validate_only(code: str = Body(..., embed=True)):
        return validate(code, n=engine.n,branches=engine.layout.logical_spec()).to_dict()

    @app.get('/api/layout',dependencies=[Depends(auth)])
    def layout_status():
        return engine.layout_status()

    @app.post("/api/animations", dependencies=[Depends(auth)])
    def upload(code: str = Body(...), name: str | None = Body(None), activate: bool = Body(False),
               params: dict | None = Body(None)):
        report = validate(code, n=engine.n,branches=engine.layout.logical_spec())
        name = name or report.meta.get("name")
        result = report.to_dict()
        if not name:
            raise HTTPException(422, "name missing: pass `name` or set META['name']")
        try:
            check_name(name)
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        result["name"] = name
        result["saved"] = result["activated"] = False
        if not report.ok:
            return result
        changed = not library.exists(name) or library.get(name) != code
        library.save(name, code)
        if changed:
            engine.forget_params(name)  # new code: its PARAMS defaults win over old live tweaks
        result["saved"] = True
        if activate:
            _activate(name, params)
            result["activated"] = True
        return result

    @app.post("/api/animations/{name}/activate", dependencies=[Depends(auth)])
    def activate(name: str, params: dict | None = Body(None, embed=True)):
        _activate(name, params)
        return engine.status()

    @app.delete("/api/animations/{name}", dependencies=[Depends(auth)])
    def delete(name: str):
        if engine.current and engine.current.name == name:
            raise HTTPException(409, "cannot delete the active animation")
        try:
            library.delete(name)
        except (KeyError, ValueError):
            raise HTTPException(404, f"no animation named {name!r}") from None
        return {"deleted": name}

    @app.patch("/api/params", dependencies=[Depends(auth)])
    def params(updates: dict = Body(...)):
        try:
            return engine.set_params(updates)
        except KeyError as e:
            raise HTTPException(422, str(e)) from None
        except (TypeError, ValueError) as e:
            raise HTTPException(422, f"bad value: {e}") from None

    @app.post("/api/stop", dependencies=[Depends(auth)])
    def stop():
        engine.deactivate()
        return {"active": None}

    def _media_path(file: str) -> Path:
        if not MEDIA_NAME.fullmatch(file) or ".." in file:
            raise HTTPException(422, "bad file name (letters, digits, . _ - space; must end in .mp3)")
        return engine.cfg.media_dir / file

    @app.get("/api/audio", dependencies=[Depends(auth)])
    def audio_status():
        media = engine.cfg.media_dir
        files = sorted(p.name for p in media.iterdir() if p.is_file() and MEDIA_NAME.fullmatch(p.name)) if media.is_dir() else []
        return {"spec": engine.audio_spec, "status": engine.audio.status(), "files": files}

    @app.put("/api/audio/files/{file}", dependencies=[Depends(auth)])
    async def upload_media(file: str, request: Request):
        path = _media_path(file)
        data = await bounded_body(request, MAX_MEDIA_BYTES, 'file too large (max 100 MB)')
        if not data:
            raise HTTPException(422, "empty body")
        path.parent.mkdir(parents=True, exist_ok=True)
        # Each upload has its own temporary file; concurrent writers cannot
        # truncate or rename each other's in-progress upload.
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.upload-', delete=False) as out:
            tmp = Path(out.name)
            try:
                out.write(data)
                out.close()
                tmp.replace(path)
            finally:
                tmp.unlink(missing_ok=True)
        return {"saved": file, "bytes": len(data)}

    @app.delete("/api/audio/files/{file}", dependencies=[Depends(auth)])
    def delete_media(file: str):
        path = _media_path(file)
        if engine.audio_spec and engine.audio_spec.get("file") == file:
            raise HTTPException(409, "file is playing; switch the audio source first")
        if not path.is_file():
            raise HTTPException(404, f"no media file {file!r}")
        path.unlink()
        return {"deleted": file}

    @app.post("/api/audio/source", dependencies=[Depends(auth)])
    def audio_source(spec: dict = Body(...)):
        if spec.get("file") is not None:
            _media_path(spec["file"])
        try:
            return engine.set_audio(spec)
        except (ValueError, FileNotFoundError, KeyError, RuntimeError, OSError, ImportError) as e:
            raise HTTPException(422, str(e)) from None

    @app.get('/api/music', dependencies=[Depends(auth)])
    def music_status():
        root = engine.cfg.music_dir
        bundles = sorted(p.name for p in root.iterdir()
                         if p.is_dir() and not p.name.startswith('.')) if root.exists() else []
        return {'bundles': bundles, 'status': engine.audio.status() if engine.audio.name == 'music' else None}

    @app.put('/api/music/bundles/{name}', dependencies=[Depends(auth)])
    async def upload_music(name: str, request: Request):
        data = await bounded_body(request, MAX_MUSIC_BYTES, 'music bundle exceeds 160 MiB')
        try:
            return await asyncio.to_thread(install_bundle, engine.cfg.music_dir, name, data)
        except FileExistsError as exc:
            raise HTTPException(409, str(exc)) from None
        except (ValueError, OSError) as exc:
            raise HTTPException(422, str(exc)) from None

    @app.patch('/api/music', dependencies=[Depends(auth)])
    def music_control(updates: dict = Body(...)):
        try:
            return engine.music_control(updates)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    @app.get('/api/playlist', dependencies=[Depends(auth)])
    def playlist_status():
        return engine.playlist_status()

    @app.put('/api/playlist', dependencies=[Depends(auth)])
    def playlist_update(updates: dict = Body(...)):
        try:
            return engine.update_playlist(updates)
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(422, str(exc)) from None

    @app.post('/api/playlist/next', dependencies=[Depends(auth)])
    def playlist_next():
        try:
            return engine.update_playlist({}, action='next')
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    @app.post("/api/fallback", dependencies=[Depends(auth)])
    def fallback(mode: str = Body(..., embed=True)):
        if mode not in protocol.FALLBACK_MODES:
            raise HTTPException(422, f"mode must be one of {sorted(protocol.FALLBACK_MODES)}")
        engine.set_fallback(mode)
        return {"fallback": mode}

    @app.websocket("/api/preview")
    async def preview(ws: WebSocket, tok: str = Query("", alias="token")):
        if not hmac.compare_digest(tok.encode(), token.encode()):
            await ws.close(code=1008)
            return
        await ws.accept()
        try:
            while True:
                await ws.send_bytes(engine.latest_rgb)
                await asyncio.sleep(1 / 30)
        except (WebSocketDisconnect, RuntimeError):
            pass

    return app
