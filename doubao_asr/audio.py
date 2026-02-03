from __future__ import annotations

import queue
import threading
from dataclasses import dataclass
from typing import Optional

import sounddevice as sd


@dataclass(frozen=True)
class AudioFormat:
    sample_rate: int = 16000
    channels: int = 1
    dtype: str = "int16"
    chunk_ms: int = 200

    @property
    def chunk_frames(self) -> int:
        return int(self.sample_rate * self.chunk_ms / 1000)

    @property
    def bytes_per_frame(self) -> int:
        return 2 * self.channels  # int16

    @property
    def chunk_bytes(self) -> int:
        return self.chunk_frames * self.bytes_per_frame


class MicStream:
    def __init__(self, fmt: AudioFormat):
        self._fmt = fmt
        self._q: "queue.Queue[bytes]" = queue.Queue()
        self._closed = threading.Event()
        self._stream: Optional[sd.InputStream] = None

    def start(self) -> None:
        if self._stream is not None:
            return

        def callback(indata, frames, time, status):  # noqa: ANN001
            if status:
                pass
            if self._closed.is_set():
                return
            # 使用 RawInputStream，避免依赖 numpy（也避免某些环境下 numpy/blas 的崩溃）
            self._q.put(bytes(indata))

        self._stream = sd.RawInputStream(
            samplerate=self._fmt.sample_rate,
            channels=self._fmt.channels,
            dtype=self._fmt.dtype,
            blocksize=self._fmt.chunk_frames,
            callback=callback,
        )
        self._stream.start()

    def read(self, timeout_s: float = 0.5) -> Optional[bytes]:
        if self._closed.is_set():
            return None
        try:
            return self._q.get(timeout=timeout_s)
        except queue.Empty:
            return b""

    def stop(self) -> None:
        self._closed.set()
        if self._stream is not None:
            try:
                self._stream.stop()
            finally:
                self._stream.close()
            self._stream = None
