"""Audio helpers in pure Python: G.711 mu-law (Python 3.13 removed audioop), WAV, and a small
energy-based voice detector for the phone line."""
from __future__ import annotations

import io
import math
import struct
import wave
from array import array

BIAS = 0x84
CLIP = 32635


def _ulaw_to_linear(u: int) -> int:
    u = ~u & 0xFF
    sign = u & 0x80
    exponent = (u >> 4) & 0x07
    mantissa = u & 0x0F
    sample = ((mantissa << 3) + BIAS) << exponent
    sample -= BIAS
    return -sample if sign else sample


def _linear_to_ulaw(sample: int) -> int:
    sign = 0x80 if sample < 0 else 0
    if sample < 0:
        sample = -sample
    sample = min(sample, CLIP) + BIAS
    exponent = 7
    mask = 0x4000
    while exponent > 0 and not (sample & mask):
        exponent -= 1
        mask >>= 1
    mantissa = (sample >> (exponent + 3)) & 0x0F
    return ~(sign | (exponent << 4) | mantissa) & 0xFF


ULAW_DECODE = array("h", (_ulaw_to_linear(i) for i in range(256)))
_ULAW_ENCODE = bytes(_linear_to_ulaw(i - 32768) for i in range(65536))


def ulaw_to_pcm16(data: bytes) -> bytes:
    return array("h", (ULAW_DECODE[b] for b in data)).tobytes()


def pcm16_to_ulaw(pcm: bytes) -> bytes:
    samples = array("h")
    samples.frombytes(pcm[: len(pcm) - (len(pcm) % 2)])
    return bytes(_ULAW_ENCODE[s + 32768] for s in samples)


def upsample_2x(pcm16: bytes) -> bytes:
    """8 kHz phone audio to 16 kHz by linear interpolation. Wispr Flow only takes 16 kHz; the
    phone line carries nothing above 4 kHz, so this adds no detail, only the right format."""
    src = array("h")
    src.frombytes(pcm16[: len(pcm16) - (len(pcm16) % 2)])
    out = array("h", bytes(4 * len(src)))
    n = len(src)
    for i in range(n):
        a = src[i]
        b = src[i + 1] if i + 1 < n else a
        out[2 * i] = a
        out[2 * i + 1] = (a + b) // 2
    return out.tobytes()


def wav_pcm(wav: bytes) -> tuple[bytes, int]:
    """PCM16 samples and the sample rate of a mono 16-bit WAV."""
    with wave.open(io.BytesIO(wav), "rb") as w:
        return w.readframes(w.getnframes()), w.getframerate()


def wav_bytes(pcm16: bytes, rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm16)
    return buf.getvalue()


def wav_to_pcm16(data: bytes) -> tuple[bytes, int]:
    """PCM samples and rate from a WAV file (the TTS LINEAR16 response is a WAV)."""
    with wave.open(io.BytesIO(data), "rb") as w:
        return w.readframes(w.getnframes()), w.getframerate()


def wav_duration(data: bytes) -> float:
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        return 0.0


def rms_ulaw(frame: bytes) -> float:
    if not frame:
        return 0.0
    total = 0
    for b in frame:
        s = ULAW_DECODE[b]
        total += s * s
    return math.sqrt(total / len(frame))


class VAD:
    """Turn-taking for 8 kHz phone audio in 20 ms frames.

    Speech starts after `start_ms` above an adaptive threshold and ends after `end_ms` of
    quiet. While Roko is speaking, a longer run is needed so echo doesn't count as barge-in.
    """

    def __init__(self, start_ms: int = 100, end_ms: int = 700, barge_ms: int = 240, max_ms: int = 20000):
        self.start_frames = start_ms // 20
        self.end_frames = end_ms // 20
        self.barge_frames = barge_ms // 20
        self.max_frames = max_ms // 20
        self.noise = 200.0
        self.in_speech = False
        self.loud = 0
        self.quiet = 0
        self.frames: list[bytes] = []
        self.pre: list[bytes] = []

    def threshold(self) -> float:
        return max(self.noise * 3.0, 450.0)

    def feed(self, frame: bytes, roko_speaking: bool = False) -> str | None:
        """Returns "start", "end" or None. After "end", take the utterance with `take()`."""
        level = rms_ulaw(frame)
        loud = level > self.threshold()
        if not self.in_speech:
            if not loud:
                self.noise = 0.95 * self.noise + 0.05 * level
            self.pre = (self.pre + [frame])[-15:]
            self.loud = self.loud + 1 if loud else 0
            need = self.barge_frames if roko_speaking else self.start_frames
            if self.loud >= need:
                self.in_speech = True
                self.frames = list(self.pre)
                self.quiet = 0
                return "start"
            return None
        self.frames.append(frame)
        self.quiet = 0 if loud else self.quiet + 1
        if self.quiet >= self.end_frames or len(self.frames) >= self.max_frames:
            self.in_speech = False
            self.loud = 0
            return "end"
        return None

    def take(self) -> bytes:
        data = b"".join(self.frames)
        self.frames, self.pre = [], []
        return data


def pcm16_rms(pcm: bytes) -> float:
    a = array("h")
    a.frombytes(pcm[: len(pcm) - (len(pcm) % 2)])
    if not a:
        return 0.0
    return math.sqrt(sum(s * s for s in a) / len(a))


def struct_le16(n: int) -> bytes:
    return struct.pack("<h", n)
