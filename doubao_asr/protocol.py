from __future__ import annotations

import gzip
import json
import struct
from dataclasses import dataclass
from typing import Any, Optional


PROTOCOL_VERSION = 0b0001
HEADER_SIZE_WORDS = 0b0001  # 1 * 4 bytes


class MessageType:
    FULL_CLIENT_REQUEST = 0b0001
    AUDIO_ONLY_REQUEST = 0b0010
    FULL_SERVER_RESPONSE = 0b1001
    ERROR_RESPONSE = 0b1111


class Serialization:
    NONE = 0b0000
    JSON = 0b0001


class Compression:
    NONE = 0b0000
    GZIP = 0b0001


class Flags:
    NO_SEQUENCE = 0b0000
    HAS_POS_SEQUENCE = 0b0001
    LAST_NO_SEQUENCE = 0b0010
    LAST_HAS_NEG_SEQUENCE = 0b0011


def _build_header(message_type: int, flags: int, serialization: int, compression: int) -> bytes:
    b0 = (PROTOCOL_VERSION << 4) | HEADER_SIZE_WORDS
    b1 = ((message_type & 0x0F) << 4) | (flags & 0x0F)
    b2 = ((serialization & 0x0F) << 4) | (compression & 0x0F)
    b3 = 0x00
    return bytes([b0, b1, b2, b3])


def _parse_header(header: bytes) -> tuple[int, int, int, int]:
    if len(header) != 4:
        raise ValueError("invalid header length")
    b0, b1, b2, _ = header
    version = (b0 >> 4) & 0x0F
    header_words = b0 & 0x0F
    if version != PROTOCOL_VERSION or header_words != HEADER_SIZE_WORDS:
        raise ValueError(f"unsupported protocol header: version={version} words={header_words}")
    message_type = (b1 >> 4) & 0x0F
    flags = b1 & 0x0F
    serialization = (b2 >> 4) & 0x0F
    compression = b2 & 0x0F
    return message_type, flags, serialization, compression


def pack_full_client_request(payload_obj: dict[str, Any]) -> bytes:
    payload_json = json.dumps(payload_obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    payload = gzip.compress(payload_json)
    header = _build_header(
        MessageType.FULL_CLIENT_REQUEST, Flags.NO_SEQUENCE, Serialization.JSON, Compression.GZIP
    )
    return header + struct.pack(">I", len(payload)) + payload


def pack_audio_only_request(pcm_bytes: bytes, is_last: bool) -> bytes:
    payload = gzip.compress(pcm_bytes) if pcm_bytes else gzip.compress(b"")
    flags = Flags.LAST_NO_SEQUENCE if is_last else Flags.NO_SEQUENCE
    header = _build_header(
        MessageType.AUDIO_ONLY_REQUEST, flags, Serialization.NONE, Compression.GZIP
    )
    return header + struct.pack(">I", len(payload)) + payload


@dataclass(frozen=True)
class ServerResponse:
    sequence: Optional[int]
    is_final: bool
    payload: Any
    raw_message_type: int
    raw_flags: int


def _maybe_decompress(compression: int, payload: bytes) -> bytes:
    if compression == Compression.GZIP:
        return gzip.decompress(payload)
    return payload


def parse_server_message(message: bytes) -> ServerResponse:
    if len(message) < 4:
        raise ValueError("server message too short")
    message_type, flags, serialization, compression = _parse_header(message[:4])

    if message_type == MessageType.ERROR_RESPONSE:
        if len(message) >= 12:
            code = struct.unpack(">I", message[4:8])[0]
            size = struct.unpack(">I", message[8:12])[0]
            rest = message[12:]
            text = ""
            if len(rest) == size:
                text = rest.decode("utf-8", errors="replace")
                payload: Any = {"error_code": code, "error_message": text}
            else:
                try:
                    decoded = _maybe_decompress(compression, rest)
                    if serialization == Serialization.JSON:
                        payload = json.loads(decoded.decode("utf-8", errors="replace"))
                    else:
                        payload = {"error_code": code, "error_message": decoded.decode("utf-8", errors="replace")}
                except Exception:
                    payload = {"error_code": code, "error_message": rest.decode("utf-8", errors="replace")}
            return ServerResponse(
                sequence=None,
                is_final=True,
                payload=payload,
                raw_message_type=message_type,
                raw_flags=flags,
            )
        return ServerResponse(
            sequence=None,
            is_final=True,
            payload={"error_message": message[4:].decode("utf-8", errors="replace")},
            raw_message_type=message_type,
            raw_flags=flags,
        )

    if message_type != MessageType.FULL_SERVER_RESPONSE:
        raise ValueError(f"unexpected message type: {message_type}")

    offset = 4
    sequence: Optional[int] = None
    # flags 决定 header 后 4 字节是否为 sequence
    if flags in (Flags.HAS_POS_SEQUENCE, Flags.LAST_HAS_NEG_SEQUENCE):
        if len(message) < offset + 4:
            raise ValueError("full server response missing sequence")
        sequence = struct.unpack(">I", message[offset : offset + 4])[0]
        offset += 4

    if len(message) < offset + 4:
        raise ValueError("full server response missing payload size")
    payload_size = struct.unpack(">I", message[offset : offset + 4])[0]
    offset += 4
    payload_bytes = message[offset : offset + payload_size]
    decoded = _maybe_decompress(compression, payload_bytes)
    if serialization == Serialization.JSON:
        text = decoded.decode("utf-8", errors="replace").strip()
        payload = json.loads(text) if text else {}
    else:
        payload = decoded

    is_final = flags in (Flags.LAST_HAS_NEG_SEQUENCE, Flags.LAST_NO_SEQUENCE)
    return ServerResponse(
        sequence=sequence,
        is_final=is_final,
        payload=payload,
        raw_message_type=message_type,
        raw_flags=flags,
    )


def extract_text(payload: Any) -> str:
    if isinstance(payload, dict):
        result = payload.get("result")
        if isinstance(result, dict):
            text = result.get("text")
            if isinstance(text, str):
                return text
    return ""
