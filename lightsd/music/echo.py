"""Timestamped output reference and native SpeexDSP echo cancellation."""
from collections import deque
import ctypes as C
import ctypes.util
import threading

import numpy as np


class Reference:
    def __init__(self, rate):
        self.rate = rate
        self.blocks = deque(maxlen=200)
        self.lock = threading.Lock()

    def add(self, dac_time, stereo):
        with self.lock:
            self.blocks.append((dac_time, stereo.mean(axis=1).copy()))

    def read(self, adc_time, count):
        out = np.zeros(count, np.float32)
        covered = np.zeros(count, bool)
        with self.lock:
            for timestamp, block in self.blocks:
                offset = round((timestamp - adc_time) * self.rate)
                a, b = max(0, offset), min(count, offset + len(block))
                if b > a:
                    out[a:b] = block[a - offset:b - offset]
                    covered[a:b] = True
        return out if covered.all() else None


class EchoCanceller:
    def __init__(self, rate, frames):
        library = ctypes.util.find_library('speexdsp')
        if not library:
            raise RuntimeError('microphone overlays require libspeexdsp1')
        self.lib = C.CDLL(library)
        self.lib.speex_echo_state_init.argtypes = [C.c_int, C.c_int]
        self.lib.speex_echo_state_init.restype = C.c_void_p
        self.lib.speex_echo_state_destroy.argtypes = [C.c_void_p]
        self.lib.speex_echo_ctl.argtypes = [C.c_void_p, C.c_int, C.c_void_p]
        self.lib.speex_echo_ctl.restype = C.c_int
        self.lib.speex_echo_cancellation.argtypes = [C.c_void_p, C.c_void_p, C.c_void_p, C.c_void_p]
        self.state = self.lib.speex_echo_state_init(frames, rate // 4)
        if not self.state:
            raise RuntimeError('could not allocate echo canceller')
        sample_rate = C.c_int(rate)
        if self.lib.speex_echo_ctl(self.state, 24, C.byref(sample_rate)) != 0:
            self.close()
            raise RuntimeError('could not set echo sample rate')
        self.frames = frames

    def process(self, captured, reference):
        if len(captured) != self.frames or len(reference) != self.frames:
            raise ValueError('echo frame size mismatch')
        mic = (np.clip(captured, -1, 1) * 32767).astype(np.int16)
        ref = (np.clip(reference, -1, 1) * 32767).astype(np.int16)
        out = np.empty(self.frames, np.int16)
        self.lib.speex_echo_cancellation(self.state, mic.ctypes.data, ref.ctypes.data, out.ctypes.data)
        return out.astype(np.float32) / 32768

    def close(self):
        if self.state:
            self.lib.speex_echo_state_destroy(self.state)
            self.state = None
