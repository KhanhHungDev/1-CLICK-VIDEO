"""Windows DPAPI encryption for API keys + log redaction utilities.

Uses Windows CryptProtectData / CryptUnprotectData scoped to the current Windows user
(CRYPTPROTECT_UI_FORBIDDEN = 0x01). No plaintext API keys are ever stored on disk or logged.
"""

from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes as wintypes
import re
import sys

CRYPTPROTECT_UI_FORBIDDEN = 0x01
DPAPI_PREFIX = "DPAPI_B64:"


class DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _setup_crypt32():
    if sys.platform != "win32":
        raise RuntimeError("Windows DPAPI is only available on Windows.")

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32

    crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(DATA_BLOB),  # pDataIn
        wintypes.LPCWSTR,           # szDataDescr
        ctypes.POINTER(DATA_BLOB),  # pOptionalEntropy
        wintypes.LPVOID,            # pvReserved
        wintypes.LPVOID,            # pPromptStruct
        wintypes.DWORD,             # dwFlags
        ctypes.POINTER(DATA_BLOB),  # pDataOut
    ]
    crypt32.CryptProtectData.restype = wintypes.BOOL

    crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(DATA_BLOB),  # pDataIn
        ctypes.POINTER(wintypes.LPWSTR),  # ppszDataDescr
        ctypes.POINTER(DATA_BLOB),  # pOptionalEntropy
        wintypes.LPVOID,            # pvReserved
        wintypes.LPVOID,            # pPromptStruct
        wintypes.DWORD,             # dwFlags
        ctypes.POINTER(DATA_BLOB),  # pDataOut
    ]
    crypt32.CryptUnprotectData.restype = wintypes.BOOL

    kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
    kernel32.LocalFree.restype = wintypes.HLOCAL

    return crypt32, kernel32


def encrypt_secret(plaintext: str, description: str = "1ClickVideoSecret") -> str:
    """Encrypt a UTF-8 string using Windows DPAPI (current Windows user scope)."""
    if not plaintext:
        return ""

    crypt32, kernel32 = _setup_crypt32()
    raw = plaintext.encode("utf-8")
    buf = ctypes.create_string_buffer(raw, len(raw))
    blob_in = DATA_BLOB(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()

    ok = crypt32.CryptProtectData(
        ctypes.byref(blob_in),
        description,
        None,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise OSError(f"DPAPI CryptProtectData failed (error {ctypes.GetLastError()}).")

    try:
        encrypted_bytes = ctypes.string_at(blob_out.pbData, blob_out.cbData)
        return DPAPI_PREFIX + base64.b64encode(encrypted_bytes).decode("ascii")
    finally:
        kernel32.LocalFree(blob_out.pbData)


def decrypt_secret(token: str) -> str:
    """Decrypt a DPAPI-protected string created by encrypt_secret."""
    if not token:
        return ""
    if not token.startswith(DPAPI_PREFIX):
        raise ValueError("Invalid encrypted secret format (missing DPAPI prefix).")

    crypt32, kernel32 = _setup_crypt32()
    encrypted_bytes = base64.b64decode(token[len(DPAPI_PREFIX):])
    buf = ctypes.create_string_buffer(encrypted_bytes, len(encrypted_bytes))
    blob_in = DATA_BLOB(len(encrypted_bytes), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()

    ok = crypt32.CryptUnprotectData(
        ctypes.byref(blob_in),
        None,
        None,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise OSError(
            f"DPAPI CryptUnprotectData failed (error {ctypes.GetLastError()}). "
            "Khóa chỉ có thể giải mã trên đúng tài khoản Windows đã lưu."
        )

    try:
        decrypted_bytes = ctypes.string_at(blob_out.pbData, blob_out.cbData)
        return decrypted_bytes.decode("utf-8")
    finally:
        kernel32.LocalFree(blob_out.pbData)


def mask_secret(secret: str) -> str:
    """Return a safe masked preview (never exposes full key)."""
    if not secret:
        return "(chưa thiết lập)"
    if len(secret) <= 8:
        return "••••••••"
    return f"{secret[:4]}••••{secret[-4:]}"


# Patterns for automatic redaction in logs and UI error messages
_SECRET_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),                 # Google / Gemini API keys
    re.compile(r"sk-[A-Za-z0-9\-_]{20,}"),                 # OpenAI API keys
    re.compile(r"Bearer\s+[A-Za-z0-9\-_\.=]{16,}", re.I),  # Bearer tokens
    re.compile(r"DPAPI_B64:[A-Za-z0-9+/=]{16,}"),          # DPAPI blobs
]

_REGISTERED_SECRETS: set[str] = set()


def register_secret_for_redaction(secret: str) -> None:
    """Register an active secret in memory so logger always strips it."""
    if secret and len(secret) >= 6:
        _REGISTERED_SECRETS.add(secret)


def redact_sensitive_text(text: str) -> str:
    """Remove any API keys, tokens, or registered secrets from text."""
    if not text:
        return text
    sanitized = text
    for pattern in _SECRET_PATTERNS:
        sanitized = pattern.sub("[REDACTED_SECRET]", sanitized)
    for secret in list(_REGISTERED_SECRETS):
        if secret in sanitized:
            sanitized = sanitized.replace(secret, "[REDACTED_SECRET]")
    return sanitized
