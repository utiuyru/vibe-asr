from __future__ import annotations

import asyncio
import inspect
import uuid
from dataclasses import dataclass
import threading
from typing import Callable

import websockets
from websockets.exceptions import InvalidStatusCode

from .config import AppConfig
from .audio import AudioFormat, MicStream
from .protocol import (
    extract_text,
    pack_audio_only_request,
    pack_full_client_request,
    parse_server_message,
)


@dataclass(frozen=True)
class TranscribeEvent:
    kind: str  # "status" | "partial" | "final" | "error"
    text: str = ""
    detail: str = ""


def _build_full_request(cfg: AppConfig) -> dict:
    return {
        "user": {"uid": cfg.uid},
        "audio": {
            "format": "pcm",
            "codec": "raw",
            "rate": cfg.sample_rate,
            "bits": cfg.sample_width_bits,
            "channel": cfg.channels,
        },
        "request": {
            "model_name": "bigmodel",
            "enable_itn": True,
            "enable_punc": True,
            "enable_ddc": False,
            "show_utterances": False,
        },
    }


def _ws_connect(uri: str, headers: dict[str, str]):
    sig = inspect.signature(websockets.connect)
    kwargs = {}
    if "compression" in sig.parameters:
        # 部分服务端不接受 permessage-deflate，禁用可避免握手 400
        kwargs["compression"] = None
    if "additional_headers" in sig.parameters:
        return websockets.connect(uri, additional_headers=headers, **kwargs)
    if "extra_headers" in sig.parameters:
        return websockets.connect(uri, extra_headers=headers, **kwargs)
    if "headers" in sig.parameters:
        return websockets.connect(uri, headers=headers, **kwargs)
    return websockets.connect(uri, extra_headers=headers, **kwargs)


def _candidate_urls(primary: str) -> list[str]:
    urls = [primary]
    async_url = "wss://openspeech.bytedance.com/api/v3/sauc/bigmodel_async"
    base_url = "wss://openspeech.bytedance.com/api/v3/sauc/bigmodel"
    for u in (base_url, async_url):
        if u not in urls:
            urls.append(u)
    return urls


def _format_handshake_error(err: InvalidStatusCode) -> str:
    logid = ""
    try:
        logid = err.headers.get("X-Tt-Logid", "")
    except Exception:
        logid = ""

    body = None
    if hasattr(err, "body"):
        body = getattr(err, "body")
    elif hasattr(err, "response") and getattr(err.response, "body", None) is not None:
        body = err.response.body

    body_text = ""
    if body:
        if isinstance(body, (bytes, bytearray)):
            body_text = body.decode("utf-8", errors="replace").strip()
        else:
            body_text = str(body).strip()
        if len(body_text) > 500:
            body_text = f"{body_text[:500]}…"

    extras = []
    if logid:
        extras.append(f"X-Tt-Logid={logid}")
    if body_text:
        extras.append(f"响应体={body_text}")
    return "；".join(extras)


async def _run_transcribe_session(
    cfg: AppConfig,
    stop_event: "threading.Event",
    on_event: Callable[[TranscribeEvent], None],
) -> None:
    connect_id = str(uuid.uuid4())
    headers = {
        "X-Api-App-Key": cfg.volc_app_key,
        "X-Api-Access-Key": cfg.volc_access_key,
        "X-Api-Resource-Id": cfg.volc_resource_id,
        "X-Api-Connect-Id": connect_id,
    }

    fmt = AudioFormat(
        sample_rate=cfg.sample_rate, channels=cfg.channels, dtype="int16", chunk_ms=cfg.chunk_ms
    )
    mic = MicStream(fmt)
    mic.start()

    last_text = ""
    on_event(TranscribeEvent(kind="status", detail="已开启麦克风，正在识别…"))

    try:
        ws = None
        last_handshake_error: Exception | None = None
        chosen_url = cfg.volc_ws_url

        for url in _candidate_urls(cfg.volc_ws_url):
            chosen_url = url
            on_event(TranscribeEvent(kind="status", detail=f"正在连接服务… ({url})"))
            try:
                ws_cm = _ws_connect(url, headers=headers)
                ws = await ws_cm.__aenter__()
                last_handshake_error = None
                break
            except InvalidStatusCode as e:
                last_handshake_error = e
            except Exception as e:  # noqa: BLE001
                last_handshake_error = e

        if ws is None:
            if isinstance(last_handshake_error, InvalidStatusCode):
                detail = _format_handshake_error(last_handshake_error)
                extra = f"（{detail}）" if detail else ""
                raise RuntimeError(
                    "WebSocket 握手失败：HTTP "
                    f"{last_handshake_error.status_code}{extra}。"
                    "请检查 .env 里的 VOLC_APP_KEY / VOLC_ACCESS_KEY(Access Token) / VOLC_RESOURCE_ID，"
                    "以及 WS URL 是否可用。"
                ) from last_handshake_error
            raise RuntimeError(f"WebSocket 连接失败：{last_handshake_error}") from last_handshake_error

        try:
            await ws.send(pack_full_client_request(_build_full_request(cfg)))

            async def sender() -> None:
                while not stop_event.is_set():
                    chunk = await asyncio.to_thread(mic.read, 0.5)
                    if chunk is None:
                        break
                    if chunk:
                        await ws.send(pack_audio_only_request(chunk, is_last=False))
                final_chunk = await asyncio.to_thread(mic.read, 0.1)
                await ws.send(pack_audio_only_request(final_chunk or b"", is_last=True))

            async def receiver() -> None:
                nonlocal last_text
                async for msg in ws:
                    if not isinstance(msg, (bytes, bytearray)):
                        continue
                    resp = parse_server_message(bytes(msg))
                    payload = resp.payload
                    if isinstance(payload, dict) and payload.get("code") not in (None, 0, 20000000):
                        on_event(
                            TranscribeEvent(
                                kind="error",
                                detail=f"服务端返回错误：{payload.get('code')} {payload.get('message') or payload}",
                            )
                        )
                        return
                    text = extract_text(payload)
                    if text and text != last_text:
                        last_text = text
                        on_event(TranscribeEvent(kind="partial", text=text))
                    if resp.is_final and last_text:
                        on_event(TranscribeEvent(kind="final", text=last_text))
                        return

            await asyncio.gather(sender(), receiver())
        finally:
            try:
                await ws.close()
            except Exception:
                pass

    except Exception as e:  # noqa: BLE001
        on_event(TranscribeEvent(kind="error", detail=str(e)))
    finally:
        mic.stop()


def run_transcribe_session(
    cfg: AppConfig,
    stop_flag: "threading.Event",
    on_event: Callable[[TranscribeEvent], None],
) -> None:
    asyncio.run(_run_transcribe_session(cfg, stop_flag, on_event))
