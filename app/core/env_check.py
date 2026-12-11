"""Runtime environment checker & transparent cost disclosure."""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass

from app.config import REMOTION_ENGINE_DIR, STICKMAN_ENGINE_DIR, resolve_binary


@dataclass
class ToolStatus:
    name: str
    category: str       # "binary" | "python" | "engine"
    ready: bool
    location: str
    install_url: str
    install_hint: str
    cost_note: str


COST_DISCLOSURE = [
    {
        "service": "Google Gemini API (Text)",
        "step": "Phân tích kênh, lên ý tưởng, viết/sửa kịch bản JSON, tiêu đề & mô tả",
        "cost": "Có phí theo token API (tùy gói Free/Pay-as-you-go của tài khoản)",
    },
    {
        "service": "Google Gemini API (Image)",
        "step": "Tạo ảnh nhân vật, sản phẩm, bối cảnh & minh họa từng cảnh",
        "cost": "Có phí theo số ảnh sinh ra",
    },
    {
        "service": "Google Gemini Veo API",
        "step": "Tạo video chuyển động mạnh cho cảnh mở đầu (Hook — chế độ Hybrid)",
        "cost": "Có phí cao hơn ảnh tĩnh (chỉ dùng cho cảnh hook để tiết kiệm)",
    },
    {
        "service": "OpenAI API (Tùy chọn)",
        "step": "Chỉ phát sinh nếu người dùng chọn model OpenAI viết kịch bản/phân tích",
        "cost": "Có phí theo token API OpenAI",
    },
    {
        "service": "VieNeu-TTS v3 Turbo, Edge-TTS, faster-whisper / WhisperX, FFmpeg, yt-dlp, auto-editor, Engine B6 & Remotion 3D",
        "step": "Tạo giọng đọc, bóc phụ đề word-level, tải mẫu, cắt khoảng lặng, dựng video 3D/2D & SFX/BGM",
        "cost": "Miễn phí (0đ — chạy cục bộ hoặc dịch vụ miễn phí)",
    },
]


def _check_python_pkg(module_name: str) -> tuple[bool, str]:
    spec = importlib.util.find_spec(module_name)
    if spec is None:
        return False, "Chưa cài trong môi trường hiện tại"
    return True, str(spec.origin or "Đã cài đặt")


def check_environment() -> list[ToolStatus]:
    """Inspect all required binaries, Python libraries, and B6 engine."""
    results: list[ToolStatus] = []

    # Python version
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    py_ok = (3, 10) <= sys.version_info[:2] <= (3, 13)
    results.append(
        ToolStatus(
            name=f"Python ({py_ver})",
            category="python",
            ready=py_ok,
            location=sys.executable,
            install_url="https://docs.astral.sh/uv/",
            install_hint="Khuyến nghị .venv Python 3.12 (tương thích 100% PySide6, VieNeu-TTS, WhisperX)",
            cost_note="Miễn phí",
        )
    )

    # Binaries
    binaries = [
        ("ffmpeg", "https://www.gyan.dev/ffmpeg/builds/", "Đặt ffmpeg.exe vào thư mục bin/ hoặc cài winget install Gyan.FFmpeg.Essentials"),
        ("ffprobe", "https://www.gyan.dev/ffmpeg/builds/", "Đi kèm bộ FFmpeg Essentials trong bin/"),
        ("node", "https://nodejs.org/en/download", "Đặt node.exe Portable vào bin/ hoặc cài Node.js LTS (chạy engine B6)"),
        ("espeak-ng", "https://github.com/espeak-ng/espeak-ng/releases", "Cài winget install eSpeak-NG.eSpeak-NG (hỗ trợ VieNeu-TTS)"),
        ("yt-dlp", "https://github.com/yt-dlp/yt-dlp", "Đã gồm trong .venv (pip install yt-dlp)"),
        ("auto-editor", "https://auto-editor.com/", "Đã gồm trong .venv (pip install auto-editor)"),
    ]
    for bin_name, url, hint in binaries:
        path = resolve_binary(bin_name)
        results.append(
            ToolStatus(
                name=bin_name,
                category="binary",
                ready=path is not None,
                location=path or "Chưa tìm thấy",
                install_url=url,
                install_hint=hint,
                cost_note="Miễn phí",
            )
        )

    # Python libraries
    py_pkgs = [
        ("PySide6", "PySide6", "https://pypi.org/project/PySide6/", "Giao diện Desktop", "Miễn phí"),
        ("google.genai", "google-genai", "https://ai.google.dev/", "SDK Gemini API", "Có phí API theo mức dùng"),
        ("openai", "openai", "https://platform.openai.com/", "SDK OpenAI (tùy chọn)", "Có phí API nếu dùng"),
        ("vieneu", "VieNeu-TTS v3 Turbo", "https://github.com/pnnbao97/VieNeu-TTS", "Giọng tiếng Việt ONNX CPU", "Miễn phí (Offline)"),
        ("edge_tts", "edge-tts", "https://pypi.org/project/edge-tts/", "Giọng Microsoft Edge dự phòng", "Miễn phí"),
        ("faster_whisper", "faster-whisper", "https://github.com/SYSTRAN/faster-whisper", "Căn phụ đề word-level tiếng Việt", "Miễn phí (Offline)"),
        ("whisperx", "whisperX", "https://github.com/m-bain/whisperX", "Phụ đề word-level", "Miễn phí (Offline)"),
        ("yt_dlp", "yt-dlp (Python)", "https://github.com/yt-dlp/yt-dlp", "Tải video/metadata đối thủ", "Miễn phí"),
        ("PIL", "Pillow", "https://pypi.org/project/pillow/", "Xử lý ảnh bìa & Safe Zone", "Miễn phí"),
    ]
    for mod, label, url, hint, cost in py_pkgs:
        ok, loc = _check_python_pkg(mod)
        results.append(
            ToolStatus(
                name=label,
                category="python",
                ready=ok,
                location=loc,
                install_url=url,
                install_hint=hint,
                cost_note=cost,
            )
        )

    # Engine B6
    b6_ready = (STICKMAN_ENGINE_DIR / "skills" / "directing-stickman-videos").exists()
    results.append(
        ToolStatus(
            name="Engine B6 (stickman-video-director)",
            category="engine",
            ready=b6_ready,
            location=str(STICKMAN_ENGINE_DIR) if b6_ready else "Chưa tải vào engines/stickman-video-director",
            install_url="https://github.com/kaomei/stickman-video-director",
            install_hint="Tải repo kaomei/stickman-video-director vào engines/stickman-video-director",
            cost_note="Miễn phí (MIT License)",
        )
    )

    # Engine Remotion 3D (Three.js + DynamicStickman2D)
    remotion_ready = (
        (REMOTION_ENGINE_DIR / "src" / "index.ts").is_file()
        and (REMOTION_ENGINE_DIR / "node_modules").is_dir()
    )
    results.append(
        ToolStatus(
            name="Engine Remotion 3D (Three.js + DynamicStickman2D)",
            category="engine",
            ready=remotion_ready,
            location=str(REMOTION_ENGINE_DIR) if remotion_ready else "Chạy npm install trong engines/ricks-remotion-3d",
            install_url="https://www.remotion.dev/",
            install_hint="Chạy npm install trong engines/ricks-remotion-3d (cần node.exe trong bin/ hoặc PATH)",
            cost_note="Miễn phí (chạy cục bộ)",
        )
    )

    return results
