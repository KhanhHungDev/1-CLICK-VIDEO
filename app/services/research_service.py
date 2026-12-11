"""Competitor Research & Input Cleanup: yt-dlp (metadata/subs/media) & auto-editor (silence cut)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

from app.config import CACHE_DIR, EXPORTS_DIR, get_runtime_env
from app.core.logger import get_logger

logger = get_logger("research")


class ResearchService:
    """Fetches competitor metadata/subtitles/sample media via yt-dlp and trims silences via auto-editor."""

    @staticmethod
    def fetch_url_info(url: str, download_media: bool = False) -> dict[str, Any]:
        import yt_dlp

        out_dir = CACHE_DIR / "research"
        out_dir.mkdir(parents=True, exist_ok=True)

        opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": not download_media,
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": ["vi", "en"],
            "outtmpl": str(out_dir / "%(id)s.%(ext)s"),
        }

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=download_media)

        if "entries" in info and info["entries"]:
            info = info["entries"][0]

        vid_id = info.get("id", "video")
        transcript = ""
        for sub_file in out_dir.glob(f"{vid_id}*.vtt"):
            transcript = sub_file.read_text(encoding="utf-8", errors="replace")
            break
        if not transcript:
            for sub_file in out_dir.glob(f"{vid_id}*.srt"):
                transcript = sub_file.read_text(encoding="utf-8", errors="replace")
                break

        metadata = {
            "id": vid_id,
            "title": info.get("title", ""),
            "uploader": info.get("uploader", info.get("channel", "")),
            "view_count": info.get("view_count"),
            "duration": info.get("duration"),
            "description": info.get("description", ""),
            "webpage_url": info.get("webpage_url", url),
        }
        return {"metadata": metadata, "transcript": transcript}

    @staticmethod
    def run_auto_editor(input_video: Path, output_video: Path | None = None) -> Path:
        """Run auto-editor to strip silences and dead air from an input video."""
        if not input_video.is_file():
            raise FileNotFoundError(f"Không tìm thấy video đầu vào: {input_video}")

        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        out_path = output_video or (EXPORTS_DIR / f"{input_video.stem}_autoedited.mp4")

        cmd = [
            sys.executable,
            "-m",
            "auto_editor",
            str(input_video),
            "--output",
            str(out_path),
            "--no-open",
        ]
        creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=get_runtime_env(),
            creationflags=creation,
            timeout=600,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"auto-editor lỗi (mã {proc.returncode}): {proc.stderr[-500:]}")
        return out_path
