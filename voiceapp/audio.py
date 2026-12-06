"""Capture 30 ms frames, segment with WebRTC VAD, and play local PCM."""
from collections import deque
from math import gcd
from queue import Queue, Empty, Full
import time
import numpy as np
from scipy.signal import resample_poly

RATE = 16000
FRAME_MS = 30

def resample(samples, source, target):
    samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    if source == target:
        return samples
    d = gcd(source, target)
    return resample_poly(samples, target // d, source // d).astype(np.float32)

def put_latest(queue, item):
    try:
        queue.put_nowait(item)
        return False
    except Full:
        try:
            queue.get_nowait()
        except Empty:
            pass
        try:
            queue.put_nowait(item)
        except Full:
            pass
        return True

class Segmenter:
    def __init__(self, detector, silence_ms=450, max_phrase_ms=9000):
        self.detector = detector
        self.silence_frames = max(1, silence_ms // FRAME_MS)
        self.max_frames = max(10, max_phrase_ms // FRAME_MS)
        self.reset()

    def reset(self):
        self.pre = deque(maxlen=8)
        self.active = []
        self.silence = 0
        self.voiced = 0

    def feed(self, frame):
        frame = np.asarray(frame, dtype=np.float32)
        pcm = (np.clip(frame, -1, 1) * 32767).astype("<i2").tobytes()
        speech = self.detector.is_speech(pcm, RATE)
        if not self.active:
            self.pre.append((frame, speech))
            if sum(v for _, v in self.pre) >= 3:
                self.active = [f for f, _ in self.pre]
                self.voiced = sum(v for _, v in self.pre)
                self.pre.clear()
            return None
        self.active.append(frame)
        self.voiced += int(speech)
        self.silence = 0 if speech else self.silence + 1
        if self.silence >= self.silence_frames or len(self.active) >= self.max_frames:
            result = np.concatenate(self.active) if self.voiced >= 6 else None
            self.reset()
            return result
        return None

def devices():
    import sounddevice as sd
    hosts = sd.query_hostapis()
    return [(i, dict(d), hosts[d["hostapi"]]["name"]) for i, d in enumerate(sd.query_devices())]

def capture(device, output, stop, muted, settings, notify):
    import sounddevice as sd
    import webrtcvad
    info = sd.query_devices(device)
    native = int(info["default_samplerate"])
    frames = Queue(maxsize=100)
    size = round(native * FRAME_MS / 1000)
    segmenter = Segmenter(webrtcvad.Vad(2), settings.silence_ms, settings.max_phrase_ms)

    def callback(indata, frame_count, timing, status):
        if not stop.is_set():
            put_latest(frames, indata.copy())

    with sd.InputStream(device=device, samplerate=native, channels=1,
                        dtype="float32", blocksize=size, callback=callback):
        while not stop.is_set():
            try:
                raw = frames.get(timeout=.15)
            except Empty:
                continue
            if muted.is_set():
                segmenter.reset()
                continue
            frame = resample(raw, native, RATE)
            if len(frame) != 480:
                frame = np.pad(frame[:480], (0, max(0, 480 - len(frame))))
            segment = segmenter.feed(frame)
            if segment is not None:
                if put_latest(output, (time.monotonic(), segment)):
                    notify("warning", "Audio backlog: oldest phrase dropped.")

def play(device, chunks, stop, muted):
    import sounddevice as sd
    info = sd.query_devices(device)
    native = int(info["default_samplerate"])
    channels = min(2, int(info["max_output_channels"]))
    played = 0
    with sd.OutputStream(device=device, samplerate=native, channels=channels,
                         dtype="float32", latency="low") as stream:
        for samples, rate in chunks:
            if stop.is_set() or muted.is_set():
                break
            data = np.clip(resample(samples, rate, native), -.98, .98)
            for offset in range(0, len(data), max(1, native // 10)):
                if stop.is_set() or muted.is_set():
                    return played
                block = np.repeat(data[offset:offset+native//10, None], channels, axis=1)
                stream.write(block)
                played += len(block)
    return played
