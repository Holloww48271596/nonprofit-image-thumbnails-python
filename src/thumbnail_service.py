"""Nonprofit image thumbnail workflow backed by Infrai."""

import base64
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status
        self.detail = detail


@dataclass(frozen=True)
class ThumbnailRequest:
    kind: str
    filename: str
    image: bytes


SIZES = {
    "receipt": (640, 480),
    "reminder": (800, 450),
    "report": (1200, 675),
}


class InfraiClient:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc"):
        self.key = key
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else __import__("json").dumps(body).encode()
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        for attempt in range(4):
            try:
                response = urlopen(Request(self.base_url + path, data=payload, headers=headers, method=method), timeout=30)
                status = response.status
                raw = response.read()
                retry_after = None
            except HTTPError as error:
                status = error.code
                raw = error.read()
                retry_after = error.headers.get("Retry-After")
            except URLError as error:
                raise InfraiError("transport_error", str(error), 0) from error
            envelope = __import__("json").loads(raw.decode())
            if not envelope.get("ok"):
                if status == 429 and attempt < 3:
                    delay = float(retry_after) if retry_after else 2**attempt
                    time.sleep(delay)
                    continue
                detail = envelope.get("error", {})
                raise InfraiError(detail.get("code", "request_failed"), detail, status)
            return envelope
        raise InfraiError("request_failed", "retry limit reached", status)

    def ensure_bucket(self, bucket: str) -> None:
        self.request("POST", "/v1/storage/bucket/create", {"name": bucket})

    def create_thumbnail(self, request: ThumbnailRequest, bucket: str) -> dict[str, Any]:
        width, height = SIZES[request.kind]
        upload = self.request("POST", "/v1/image/upload", {
            "file": base64.b64encode(request.image).decode(),
            "filename": request.filename,
        })
        image_id = upload["data"]["id"]
        # Canonical capability: image.resize.
        resized = self.request("POST", "/v1/image/resize", {
            "image": image_id,
            "width": width,
            "height": height,
            "fit": "cover",
            "enlarge": False,
            "format": "webp",
            "store": True,
        })
        object_key = f"thumbnails/{uuid.uuid4()}.webp"
        signed = self.request("POST", f"/v1/storage/object/presign/{bucket}/{object_key}", {
            "op": "put",
            "expires_seconds": 900,
            "content_type": "image/webp",
            "idempotency_key": object_key,
        })
        resized_data = resized["data"]
        if isinstance(resized_data, str):
            image_bytes = base64.b64decode(resized_data)
        else:
            image_value = next(
                resized_data[key]
                for key in ("file", "image", "data", "content")
                if key in resized_data
            )
            image_bytes = base64.b64decode(image_value)
        upload_request = Request(
            signed["data"]["url"],
            data=image_bytes,
            headers={"Content-Type": "image/webp"},
            method="PUT",
        )
        with urlopen(upload_request, timeout=30) as response:
            if response.status < 200 or response.status >= 300:
                raise InfraiError("object_upload_failed", response.status, response.status)
        return {"kind": request.kind, "dimensions": [width, height], "image": resized["data"], "upload_url": signed["data"]["url"]}


def build_client() -> InfraiClient:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise RuntimeError("Set INFRAI_API_KEY before running the service.")
    return InfraiClient(key)


def thumbnail_plan(kind: str) -> tuple[int, int]:
    """Choose the display size for a nonprofit asset."""
    try:
        return SIZES[kind]
    except KeyError as error:
        raise ValueError(f"Unsupported asset kind: {kind}") from error
