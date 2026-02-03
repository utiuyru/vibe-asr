from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os


@dataclass(frozen=True)
class AppConfig:
    volc_app_key: str
    volc_access_key: str
    volc_resource_id: str
    volc_ws_url: str = "wss://openspeech.bytedance.com/api/v3/sauc/bigmodel"
    uid: str = "mac-user"
    sample_rate: int = 16000
    channels: int = 1
    sample_width_bits: int = 16
    chunk_ms: int = 200


def _load_dotenv(dotenv_path: Path) -> None:
    if not dotenv_path.exists():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def load_config() -> AppConfig:
    _load_dotenv(Path.cwd() / ".env")

    volc_app_key = os.environ.get("VOLC_APP_KEY", "").strip()
    volc_access_key = os.environ.get("VOLC_ACCESS_KEY", "").strip()
    volc_resource_id = os.environ.get("VOLC_RESOURCE_ID", "").strip()

    volc_ws_url = os.environ.get(
        "VOLC_WS_URL", "wss://openspeech.bytedance.com/api/v3/sauc/bigmodel"
    ).strip()
    uid = os.environ.get("ASR_UID", "mac-user").strip()

    if not volc_app_key or not volc_access_key or not volc_resource_id:
        raise ValueError(
            "缺少配置：请在 .env 里设置 VOLC_APP_KEY / VOLC_ACCESS_KEY / VOLC_RESOURCE_ID"
        )

    return AppConfig(
        volc_app_key=volc_app_key,
        volc_access_key=volc_access_key,
        volc_resource_id=volc_resource_id,
        volc_ws_url=volc_ws_url,
        uid=uid,
    )
