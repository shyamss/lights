"""Outbound gallery bridge: no public inbound access to the room controller."""
from __future__ import annotations

import json
import http.client
from contextlib import contextmanager
from pathlib import Path
import socket
import threading
import urllib.request
import urllib.parse

from ..library import check_name


def _connect_ipv4(address, timeout, source_address=None):
    # The room network advertises IPv6 but cannot reach the gallery over it.
    # Scope IPv4 selection to this connection; keep normal hostname TLS checks.
    error = None
    for family, kind, proto, _, target in socket.getaddrinfo(*address, family=socket.AF_INET, type=socket.SOCK_STREAM):
        connection = socket.socket(family, kind, proto)
        try:
            connection.settimeout(timeout)
            if source_address:
                connection.bind(source_address)
            connection.connect(target)
            return connection
        except OSError as exc:
            connection.close()
            error = exc
    raise error or OSError('no IPv4 address for gallery')


@contextmanager
def _post(request, timeout):
    url = urllib.parse.urlsplit(request.full_url)
    if url.scheme != 'https' or not url.hostname:
        raise ValueError('gallery sync requires an HTTPS URL')
    connection = http.client.HTTPSConnection(url.hostname, url.port or 443, timeout=timeout)
    connection._create_connection = _connect_ipv4
    try:
        path = urllib.parse.urlunsplit(('', '', url.path or '/', url.query, ''))
        connection.request('POST', path, body=request.data, headers=dict(request.header_items()))
        response = connection.getresponse()
        if response.status != 200:
            raise OSError(f'gallery returned HTTP {response.status}')
        with response:
            yield response
    finally:
        connection.close()


class GallerySync:
    def __init__(self, engine):
        self.engine = engine
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self.run, name='gallery-sync', daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=1)

    def catalog(self):
        result = []
        for path in sorted(self.engine.cfg.music_dir.glob('*/manifest.json')):
            try:
                check_name(path.parent.name)
                meta = json.loads(path.read_text())
                if not isinstance(meta, dict):
                    continue
                title = meta.get('title')
                # Older visual rescores used the full animation description as a title.
                if not isinstance(title, str) or not title.strip() or len(title) > 120:
                    title = path.parent.name.replace('_', ' ').title()
                duration = meta['duration_samples'] / meta['sample_rate']
                if not 0 < duration <= 300:
                    continue
                result.append(dict(name=path.parent.name, title=title, duration_s=duration))
            except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError):
                continue
        return result

    def sync(self):
        engine = self.engine
        token = Path(engine.cfg.gallery['token_file']).read_text().strip()
        catalog = self.catalog()  # filesystem work must not hold the frame lock
        with engine._lock:
            audio = engine.audio.status()
            # Send only intentionally public playback information, never room/mic data.
            playback = {key: audio[key] for key in ('name', 'volume', 'paused', 'position_s', 'finished') if key in audio}
            if engine.audio.name != 'music' and engine.current:
                playback['name'] = engine.current.name
            playlist = engine.playlist_status()
            public_playlist = {key: playlist[key] for key in ('entries', 'mode', 'enabled', 'index', 'current')}
            public_playlist['error'] = 'The controller could not apply the playlist. Check its local status.' if playlist['error'] else None
            payload = dict(catalog=catalog, playlist=public_playlist, playback=playback,
                           applied_revision=engine.gallery_revision)
        request = urllib.request.Request(engine.cfg.gallery['url'], data=json.dumps(payload).encode(),
                                         headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json',
                                                  'User-Agent': 'LightsController/1.0', 'Accept': 'application/json'},
                                         method='POST')
        with _post(request, timeout=8) as response:
            desired = json.load(response)
        if not isinstance(desired, dict):
            raise ValueError('invalid gallery playlist response')
        revision = desired.get('revision')
        if type(revision) is not int or revision < 0:
            raise ValueError('invalid gallery playlist revision')
        if revision > engine.gallery_revision and engine._running:
            try:
                engine.update_playlist({key: desired[key] for key in ('entries', 'mode', 'enabled')},
                                       action=desired.get('action'))
            except (ValueError, OSError) as exc:
                # Acknowledge a rejected edit once; don't retry a broken song every poll.
                with engine._lock:
                    engine.playlist.error = str(exc)
            with engine._lock:
                engine.gallery_revision = revision
                engine._save_state()
        engine.gallery_error = None

    def run(self):
        while not self._stop.is_set():
            try:
                self.sync()
            except Exception as exc:
                self.engine.gallery_error = f'Gallery connection: {exc}'
            self._stop.wait(3)
