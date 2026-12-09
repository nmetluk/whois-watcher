"""Bounded import transport parsing; no database or queue access."""

import json

from aiohttp import BodyPartReader, web

from src.config.limits import Limits

_OVERHEAD_BYTES = 64 * 1024
_CHUNK_BYTES = 64 * 1024


class ImportRequestError(ValueError):
    def __init__(self, code: str, status: int = 400):
        self.code = code
        self.status = status
        super().__init__(code)


def import_transport_limit(limits: Limits) -> int:
    # JSON may escape each ASCII byte as six bytes (\\uXXXX).
    return max(1024 * 1024, 6 * limits.webapp_import_max_bytes + _OVERHEAD_BYTES)


async def read_import_content(request: web.Request, limits: Limits) -> bytes:
    cap = limits.webapp_import_max_bytes
    if request.content_length is not None and request.content_length > import_transport_limit(
        limits
    ):
        raise ImportRequestError("file_too_large", 413)
    if request.content_type == "application/json":
        try:
            data = json.loads(await request.read())
        except web.HTTPRequestEntityTooLarge:
            raise ImportRequestError("file_too_large", 413) from None
        except (ValueError, UnicodeError):
            raise ImportRequestError("invalid_request") from None
        if not isinstance(data, dict) or set(data) not in ({"text"}, {"content"}):
            raise ImportRequestError("invalid_request")
        value = next(iter(data.values()))
        if not isinstance(value, str):
            raise ImportRequestError("invalid_request")
        try:
            content = value.encode("utf-8")
        except UnicodeError:
            raise ImportRequestError("invalid_request") from None
        if len(content) > cap:
            raise ImportRequestError("file_too_large", 413)
        return content
    if request.content_type != "multipart/form-data":
        raise ImportRequestError("unsupported_content_type", 415)
    transport_cap = cap + _OVERHEAD_BYTES
    if request.content_length is not None and request.content_length > transport_cap:
        raise ImportRequestError("file_too_large", 413)
    try:
        reader = await request.multipart()
        part = await reader.next()
        if request.content.total_bytes > transport_cap:
            raise ImportRequestError("file_too_large", 413)
        if not isinstance(part, BodyPartReader) or part.name != "file" or part.filename is None:
            raise ImportRequestError("invalid_upload")
        output = bytearray()
        while chunk := await part.read_chunk(_CHUNK_BYTES):
            output.extend(chunk)
            if len(output) > cap or request.content.total_bytes > transport_cap:
                raise ImportRequestError("file_too_large", 413)
        if await reader.next() is not None:
            raise ImportRequestError("invalid_upload")
        if request.content.total_bytes > transport_cap:
            raise ImportRequestError("file_too_large", 413)
        return bytes(output)
    except ImportRequestError:
        raise
    except (ValueError, AssertionError, UnicodeError):
        raise ImportRequestError("invalid_upload") from None
