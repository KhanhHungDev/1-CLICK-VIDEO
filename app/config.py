"""Central configuration, directory layout, constants, and presets."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "1 CLICK VIDEO Studio"
APP_VERSION = "0.1.0"


def get_base_dir() -> Path:
    """Return the root folder of the project (supports both source and PyInstaller .exe)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


BASE_DIR: Path = get_base_dir()
APP_DIR: Path = BASE_DIR / "app"
DATA_DIR: Path = APP_DIR / "data"
BIN_DIR: Path = BASE_DIR / "bin"
ENGINES_DIR: Path = BASE_DIR / "engines"
STICKMAN_ENGINE_DIR: Path = ENGINES_DIR / "stickman-video-director"
REMOTION_ENGINE_DIR: Path = ENGINES_DIR / "ricks-remotion-3d"

# Subdirectories inside app/data (all persistent app state lives here)
DB_PATH: Path = DATA_DIR / "studio.db"
PROJECTS_DIR: Path = DATA_DIR / "projects"
LIBRARY_DIR: Path = DATA_DIR / "library"
LIBRARY_VIDEOS_DIR: Path = LIBRARY_DIR / "videos"
LIBRARY_IMAGES_DIR: Path = LIBRARY_DIR / "images"
LIBRARY_VOICES_DIR: Path = LIBRARY_DIR / "voices"
LIBRARY_BGM_DIR: Path = LIBRARY_DIR / "bgm"
LOGS_DIR: Path = DATA_DIR / "logs"
LOG_FILE_PATH: Path = LOGS_DIR / "studio.log"
EXPORTS_DIR: Path = DATA_DIR / "exports"
CACHE_DIR: Path = DATA_DIR / "cache"
HF_CACHE_DIR: Path = CACHE_DIR / "huggingface"
TORCH_CACHE_DIR: Path = CACHE_DIR / "torch"
UV_CACHE_DIR: Path = CACHE_DIR / "uv"
PIP_CACHE_DIR: Path = CACHE_DIR / "pip"

ALL_DATA_DIRS = [
    DATA_DIR,
    PROJECTS_DIR,
    LIBRARY_DIR,
    LIBRARY_VIDEOS_DIR,
    LIBRARY_IMAGES_DIR,
    LIBRARY_VOICES_DIR,
    LIBRARY_BGM_DIR,
    LOGS_DIR,
    EXPORTS_DIR,
    CACHE_DIR,
    HF_CACHE_DIR,
    TORCH_CACHE_DIR,
    UV_CACHE_DIR,
    PIP_CACHE_DIR,
    BIN_DIR,
    ENGINES_DIR,
]


def configure_local_caches() -> None:
    """Lock all AI model & package caches (HuggingFace, PyTorch, VieNeu-TTS, WhisperX, uv) inside app/data/cache."""
    os.environ.setdefault("HF_HOME", str(HF_CACHE_DIR))
    os.environ.setdefault("HUGGINGFACE_HUB_CACHE", str(HF_CACHE_DIR / "hub"))
    os.environ.setdefault("TORCH_HOME", str(TORCH_CACHE_DIR))
    os.environ.setdefault("XDG_CACHE_HOME", str(CACHE_DIR))
    os.environ.setdefault("UV_CACHE_DIR", str(UV_CACHE_DIR))
    os.environ.setdefault("PIP_CACHE_DIR", str(PIP_CACHE_DIR))


def ensure_directories() -> None:
    """Create all required application directories if they do not exist and lock caches to project drive."""
    for directory in ALL_DATA_DIRS:
        directory.mkdir(parents=True, exist_ok=True)
    configure_local_caches()


configure_local_caches()


# Timeouts (seconds)
TIMEOUT_SCRIPT_GEN = 120       # 2 minutes for script/idea generation
TIMEOUT_IMAGE_GEN = 240        # 4 minutes max for image generation (required)
TIMEOUT_VEO_GEN = 360          # 6 minutes max for Veo hook generation
TIMEOUT_TTS_GEN = 120          # 2 minutes per scene TTS
TIMEOUT_WHISPERX = 300         # 5 minutes for subtitle alignment
TIMEOUT_FFMPEG_RENDER = 600    # 10 minutes for render
TIMEOUT_B6_ENGINE = 600        # 10 minutes for Node.js B6 engine
TIMEOUT_REMOTION_RENDER = 600  # 10 minutes for Remotion + Three.js 3D render

# Video presets & options
ASPECT_RATIOS = ["9:16", "16:9"]
RESOLUTIONS = ["1080p", "4K"]
DURATIONS = ["30s", "60s", "90s", "120s", "180s", "Tự do"]

STYLE_PRESETS = [
    {
        "id": "ricks_remotion_3d",
        "name": "RicksClips 3D Remotion (Three.js + Rig 2D Động)",
        "engine": "ricks_remotion_3d",
        "description": "Engine Remotion + Three.js thật: bối cảnh 3D có vân, nhân vật DynamicStickman2D nhép miệng theo giọng đọc, camera glide & phụ đề 1–2 từ.",
    },
    {
        "id": "b6_meme_story",
        "name": "B6 - Meme Story Animation",
        "engine": "stickman_b6",
        "description": "Chuẩn chất lượng mẫu B6 (kaomei/stickman-video-director) + kho 774 SFX/BGM.",
    },
    {
        "id": "ricks_3d_cinematic",
        "name": "RicksClips 3D (Cục bộ 2.5D nhanh)",
        "engine": "ricks_3d",
        "description": "Phong cách @RicksClips3000 dựng nhanh bằng Python + DOF giả lập, 0đ API.",
    },
    {
        "id": "hybrid_cinematic",
        "name": "Hybrid Cinematic (Veo Hook + Ảnh Ken Burns)",
        "engine": "ffmpeg_hybrid",
        "description": "Cảnh mở đầu dùng Gemini Veo chuyển động mạnh; các cảnh sau dùng ảnh Gemini + Ken Burns.",
    },
    {
        "id": "viral_explainer",
        "name": "Explainer Minh họa 2D",
        "engine": "ffmpeg_hybrid",
        "description": "Hình minh họa rõ nét, dễ nhìn trên màn hình nhỏ, giữ nhất quán nhân vật.",
    },
    {
        "id": "product_review",
        "name": "Review Sản phẩm / Affiliate",
        "engine": "ffmpeg_hybrid",
        "description": "Ưu tiên bám sát ảnh tham chiếu sản phẩm và nhân vật.",
    },
]

# TTS Providers & defaults
TTS_PROVIDERS = [
    {"id": "vieneu", "name": "VieNeu-TTS v3 Turbo (Offline CPU)"},
    {"id": "edge_tts", "name": "Microsoft Edge (Online miễn phí)"},
]

def load_vieneu_v3_turbo_voices() -> list[dict[str, str]]:
    """Load the official 25 preset voices directly from vieneu/assets/voices_v3_turbo.json."""
    import importlib.util
    import json

    fallback = [
        {"id": "Hải Đăng", "name": "Hải Đăng — Nam · Bắc · Phong cách tự nhiên", "provider": "vieneu"},
        {"id": "Adam bựa", "name": "Adam bựa — Nam · Bắc · Phong cách tự nhiên", "provider": "vieneu"},
        {"id": "Trúc Ly", "name": "Trúc Ly — Nữ · Bắc · Phong cách tự nhiên", "provider": "vieneu"},
        {"id": "Thiện Minh", "name": "Thiện Minh — Nam · Bắc · Phong cách kể chuyện", "provider": "vieneu"},
        {"id": "Mai Anh", "name": "Mai Anh — Nữ · Bắc · Phong cách tin tức", "provider": "vieneu"},
        {"id": "Thùy Dung", "name": "Thùy Dung — Nữ · Nam · Phong cách tin tức", "provider": "vieneu"},
        {"id": "Thiền Tâm Đức", "name": "Thiền Tâm Đức — Nam · Bắc · Phong cách kể chuyện", "provider": "vieneu"},
    ]
    try:
        spec = importlib.util.find_spec("vieneu")
        if not spec or not spec.origin:
            return fallback
        voices_json = Path(spec.origin).parent / "assets" / "voices_v3_turbo.json"
        if not voices_json.is_file():
            return fallback
        data = json.loads(voices_json.read_text(encoding="utf-8"))
        presets = data.get("presets", {})
        default_v = data.get("default_voice", "Hải Đăng")
        result: list[dict[str, str]] = []
        # Put default voice first so it is easy to find
        ordered_keys = ([default_v] if default_v in presets else []) + [
            k for k in presets.keys() if k != default_v
        ]
        for k in ordered_keys:
            info = presets.get(k, {})
            desc = info.get("description", "") if isinstance(info, dict) else ""
            label = f"{k} — {desc}" if desc else k
            result.append({"id": k, "name": label, "provider": "vieneu"})
        return result or fallback
    except Exception:
        return fallback


DEFAULT_VIENEU_VOICES = load_vieneu_v3_turbo_voices()

DEFAULT_EDGE_VOICES = [
    {"id": "vi-VN-HoaiMyNeural", "name": "Hoài My (Nữ Tiếng Việt)", "provider": "edge_tts"},
    {"id": "vi-VN-NamMinhNeural", "name": "Nam Minh (Nam Tiếng Việt)", "provider": "edge_tts"},
]

DEFAULT_SETTINGS = {
    "tts_provider": "vieneu",
    "tts_voice": "Hải Đăng",
    "tts_speed": "1.05",
    "tts_strict_no_fallback": "true",
    "hf_offline_mode": "true",
    "subtitle_words_per_chunk": "2",
    "gemini_text_model": "gemini-2.5-flash",
    "gemini_image_model": "gemini-2.5-flash-image",
    "gemini_veo_model": "veo-2.0-generate-001",
    "openai_text_model": "gpt-4o-mini",
    "default_aspect_ratio": "9:16",
    "default_resolution": "1080p",
    "default_style": "ricks_remotion_3d",
    "bgm_volume_percent": "14",
    "use_veo_for_hook": "true",
    "hook_scene_count": "1",
}

# Safe Zone ratios for 9:16 vertical video (TikTok / Shorts / Reels)
# Values are normalized (0.0 to 1.0)
SAFE_ZONE_9_16 = {
    "top_margin": 0.13,      # Top header / search bar
    "bottom_margin": 0.24,   # Caption, username, audio bar
    "right_margin": 0.16,    # Like, comment, share, bookmark buttons
    "left_margin": 0.05,     # Small edge padding
}


def resolve_binary(name: str) -> str | None:
    """Resolve an executable preferring bundled bin/, then active venv Scripts/, then system PATH."""
    exe_name = name if name.lower().endswith(".exe") else f"{name}.exe"
    bundled = BIN_DIR / exe_name
    if bundled.is_file():
        return str(bundled)

    venv_bin = Path(sys.executable).resolve().parent / exe_name
    if venv_bin.is_file():
        return str(venv_bin)

    # Check common Windows install locations for espeak-ng as fallback
    if name.lower() == "espeak-ng":
        for candidate in [
            Path(r"C:\Program Files\eSpeak NG\espeak-ng.exe"),
            Path(r"C:\Program Files (x86)\eSpeak NG\espeak-ng.exe"),
        ]:
            if candidate.is_file():
                return str(candidate)

    import shutil

    found = shutil.which(name) or shutil.which(exe_name)
    return found


def get_runtime_env() -> dict[str, str]:
    """Return environment dict with bundled bin/ prepended to PATH and caches locked on project drive."""
    configure_local_caches()
    env = os.environ.copy()
    bin_str = str(BIN_DIR)
    current_path = env.get("PATH", "")
    if bin_str not in current_path:
        env["PATH"] = f"{bin_str}{os.pathsep}{current_path}"
    env["HF_HOME"] = str(HF_CACHE_DIR)
    env["HUGGINGFACE_HUB_CACHE"] = str(HF_CACHE_DIR / "hub")
    env["TORCH_HOME"] = str(TORCH_CACHE_DIR)
    env["XDG_CACHE_HOME"] = str(CACHE_DIR)
    return env
