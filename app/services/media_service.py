"""Media & FFmpeg/ffprobe Service: Ken Burns, Auto-Ducking BGM, Burn-in SRT, 3-Frame Inspector, Thumbnail JPG."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.config import TIMEOUT_FFMPEG_RENDER, get_runtime_env, resolve_binary
from app.core.logger import get_logger
from app.services.task_runner import CancelToken, TaskCancelledError

logger = get_logger("media")


def _run_proc(cmd: list[str], timeout: float, cancel_token: CancelToken | None = None) -> subprocess.CompletedProcess:
    if cancel_token:
        cancel_token.check()

    creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=get_runtime_env(),
        creationflags=creation,
    )
    if cancel_token:
        cancel_token.register_process(proc)
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        raise TimeoutError(f"Lệnh media vượt quá thời gian chờ ({int(timeout)}s).")
    finally:
        if cancel_token:
            cancel_token.unregister_process(proc)

    if cancel_token and cancel_token.is_cancelled:
        raise TaskCancelledError("Đã dừng quá trình render theo yêu cầu.")
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg/ffprobe lỗi (mã {proc.returncode}): {stderr[-600:]}")
    return subprocess.CompletedProcess(cmd, proc.returncode, stdout, stderr)


def _escape_ffmpeg_sub_path(path: Path) -> str:
    """Escape a Windows path for FFmpeg subtitles= filter."""
    s = str(path.resolve()).replace("\\", "/")
    s = s.replace(":", r"\:")
    s = s.replace("'", r"\'")
    return s


def _target_dimensions(aspect_ratio: str, resolution: str) -> tuple[int, int]:
    is_4k = resolution.upper() == "4K"
    if aspect_ratio == "16:9":
        return (3840, 2160) if is_4k else (1920, 1080)
    return (2160, 3840) if is_4k else (1080, 1920)


class MediaService:
    """FFmpeg & ffprobe video assembly + 3-frame extractor + Thumbnail JPG exporter."""

    @staticmethod
    def probe_duration(media_path: Path) -> float:
        ffprobe = resolve_binary("ffprobe")
        if not ffprobe:
            raise FileNotFoundError("Không tìm thấy ffprobe.exe trong bin/ hoặc PATH.")
        res = _run_proc(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "json",
                str(media_path),
            ],
            timeout=30,
        )
        data = json.loads(res.stdout or "{}")
        return max(0.5, float(data.get("format", {}).get("duration", 3.0)))

    @staticmethod
    def render_ken_burns_scene(
        image_path: Path,
        audio_path: Path,
        output_mp4: Path,
        aspect_ratio: str = "9:16",
        resolution: str = "1080p",
        srt_path: Path | None = None,
        cancel_token: CancelToken | None = None,
    ) -> Path:
        """Create a smooth Ken Burns (zoom/pan) clip from a still image matched to exact audio duration."""
        ffmpeg = resolve_binary("ffmpeg")
        if not ffmpeg:
            raise FileNotFoundError("Không tìm thấy ffmpeg.exe trong bin/ hoặc PATH.")

        output_mp4.parent.mkdir(parents=True, exist_ok=True)
        duration = MediaService.probe_duration(audio_path)
        w, h = _target_dimensions(aspect_ratio, resolution)
        fps = 30
        frames = max(30, int(round(duration * fps)))

        vf_parts = [
            f"scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase",
            f"crop={w * 2}:{h * 2}",
            f"zoompan=z='min(zoom+0.0008,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}",
            "format=yuv420p",
        ]
        if srt_path and srt_path.is_file():
            sub_escaped = _escape_ffmpeg_sub_path(srt_path)
            margin_v = 110 if aspect_ratio == "9:16" else 40
            vf_parts.append(
                f"subtitles='{sub_escaped}':force_style='FontName=Arial,FontSize=15,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Alignment=2,MarginV={margin_v}'"
            )

        cmd = [
            ffmpeg,
            "-y",
            "-loop",
            "1",
            "-i",
            str(image_path),
            "-i",
            str(audio_path),
            "-vf",
            ",".join(vf_parts),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "21",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-t",
            f"{duration:.3f}",
            "-shortest",
            str(output_mp4),
        ]
        _run_proc(cmd, TIMEOUT_FFMPEG_RENDER, cancel_token)
        return output_mp4

    @staticmethod
    def fit_video_clip_to_audio(
        video_clip_path: Path,
        audio_path: Path,
        output_mp4: Path,
        aspect_ratio: str = "9:16",
        resolution: str = "1080p",
        srt_path: Path | None = None,
        cancel_token: CancelToken | None = None,
    ) -> Path:
        """Fit a Gemini Veo hook clip to the exact TTS narration duration + optional subtitles."""
        ffmpeg = resolve_binary("ffmpeg")
        if not ffmpeg:
            raise FileNotFoundError("Không tìm thấy ffmpeg.exe trong bin/ hoặc PATH.")

        output_mp4.parent.mkdir(parents=True, exist_ok=True)
        duration = MediaService.probe_duration(audio_path)
        w, h = _target_dimensions(aspect_ratio, resolution)
        vf_parts = [
            f"scale={w}:{h}:force_original_aspect_ratio=increase",
            f"crop={w}:{h}",
            "fps=30",
            "format=yuv420p",
        ]
        if srt_path and srt_path.is_file():
            sub_escaped = _escape_ffmpeg_sub_path(srt_path)
            margin_v = 110 if aspect_ratio == "9:16" else 40
            vf_parts.append(
                f"subtitles='{sub_escaped}':force_style='FontName=Arial,FontSize=15,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Alignment=2,MarginV={margin_v}'"
            )

        cmd = [
            ffmpeg,
            "-y",
            "-stream_loop",
            "-1",
            "-i",
            str(video_clip_path),
            "-i",
            str(audio_path),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-vf",
            ",".join(vf_parts),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-t",
            f"{duration:.3f}",
            str(output_mp4),
        ]
        _run_proc(cmd, TIMEOUT_FFMPEG_RENDER, cancel_token)
        return output_mp4

    @staticmethod
    def concat_scenes_with_bgm(
        scene_mp4s: list[Path],
        output_mp4: Path,
        bgm_path: Path | None = None,
        bgm_volume_percent: int = 18,
        cancel_token: CancelToken | None = None,
    ) -> Path:
        """Concatenate rendered scene clips and optionally mix BGM with auto-ducking."""
        ffmpeg = resolve_binary("ffmpeg")
        if not ffmpeg:
            raise FileNotFoundError("Không tìm thấy ffmpeg.exe trong bin/ hoặc PATH.")
        if not scene_mp4s:
            raise ValueError("Không có cảnh nào để ghép video.")

        output_mp4.parent.mkdir(parents=True, exist_ok=True)
        list_file = output_mp4.parent / "_concat_list.txt"
        lines = [f"file '{str(p.resolve()).replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" for p in scene_mp4s]
        list_file.write_text("\n".join(lines), encoding="utf-8")

        merged_no_bgm = output_mp4.parent / "_merged_voice.mp4" if (bgm_path and bgm_path.is_file()) else output_mp4
        try:
            _run_proc(
                [
                    ffmpeg,
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(list_file),
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "20",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    str(merged_no_bgm),
                ],
                TIMEOUT_FFMPEG_RENDER,
                cancel_token,
            )

            if bgm_path and bgm_path.is_file() and bgm_volume_percent > 0:
                vol = max(0.0, min(1.0, bgm_volume_percent / 100.0))
                # Auto-ducking BGM under voice using sidechaincompress
                fc = (
                    f"[1:a]volume={vol:.2f},aloop=loop=-1:size=2e+09[bgm];"
                    "[bgm][0:a]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=250[ducked];"
                    "[0:a][ducked]amix=inputs=2:duration=first:dropout_transition=2[aout]"
                )
                _run_proc(
                    [
                        ffmpeg,
                        "-y",
                        "-i",
                        str(merged_no_bgm),
                        "-i",
                        str(bgm_path),
                        "-filter_complex",
                        fc,
                        "-map",
                        "0:v:0",
                        "-map",
                        "[aout]",
                        "-c:v",
                        "copy",
                        "-c:a",
                        "aac",
                        "-b:a",
                        "192k",
                        "-shortest",
                        str(output_mp4),
                    ],
                    TIMEOUT_FFMPEG_RENDER,
                    cancel_token,
                )
        finally:
            list_file.unlink(missing_ok=True)
            if merged_no_bgm != output_mp4:
                merged_no_bgm.unlink(missing_ok=True)
        return output_mp4

    @staticmethod
    def extract_three_frames(mp4_path: Path, out_dir: Path) -> tuple[Path, Path, Path]:
        """Extract Start (10%), Middle (50%), End (90%) frames from an MP4 for Safe Zone inspection."""
        ffmpeg = resolve_binary("ffmpeg")
        if not ffmpeg:
            raise FileNotFoundError("Không tìm thấy ffmpeg.exe.")
        out_dir.mkdir(parents=True, exist_ok=True)
        dur = MediaService.probe_duration(mp4_path)
        marks = [
            ("start.jpg", max(0.05, dur * 0.10)),
            ("mid.jpg", max(0.10, dur * 0.50)),
            ("end.jpg", max(0.15, dur * 0.90)),
        ]
        outputs: list[Path] = []
        for fname, ts in marks:
            out_img = out_dir / fname
            _run_proc(
                [
                    ffmpeg,
                    "-y",
                    "-ss",
                    f"{ts:.3f}",
                    "-i",
                    str(mp4_path),
                    "-frames:v",
                    "1",
                    "-q:v",
                    "2",
                    str(out_img),
                ],
                timeout=30,
            )
            outputs.append(out_img)
        return outputs[0], outputs[1], outputs[2]

    @staticmethod
    def quick_post_merge(
        video_path: Path,
        output_mp4: Path,
        voice_wav: Path | None = None,
        bgm_path: Path | None = None,
        bgm_volume_percent: int = 18,
        srt_path: Path | None = None,
        cancel_token: CancelToken | None = None,
    ) -> Path:
        """Quick Post-Production bar: merge video + optional voice + optional BGM + optional SRT."""
        ffmpeg = resolve_binary("ffmpeg")
        if not ffmpeg:
            raise FileNotFoundError("Không tìm thấy ffmpeg.exe.")
        output_mp4.parent.mkdir(parents=True, exist_ok=True)

        inputs = ["-i", str(video_path)]
        idx_voice = None
        idx_bgm = None
        next_idx = 1
        if voice_wav and voice_wav.is_file():
            inputs += ["-i", str(voice_wav)]
            idx_voice = next_idx
            next_idx += 1
        if bgm_path and bgm_path.is_file() and bgm_volume_percent > 0:
            inputs += ["-i", str(bgm_path)]
            idx_bgm = next_idx
            next_idx += 1

        vf_args: list[str] = []
        if srt_path and srt_path.is_file():
            sub_esc = _escape_ffmpeg_sub_path(srt_path)
            vf_args = [
                "-vf",
                f"subtitles='{sub_esc}':force_style='FontName=Arial,FontSize=15,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Alignment=2,MarginV=90'",
            ]

        cmd = [ffmpeg, "-y"] + inputs
        if idx_voice is not None and idx_bgm is not None:
            vol = max(0.0, min(1.0, bgm_volume_percent / 100.0))
            fc = (
                f"[{idx_bgm}:a]volume={vol:.2f},aloop=loop=-1:size=2e+09[bgm];"
                f"[bgm][{idx_voice}:a]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=250[duck];"
                f"[{idx_voice}:a][duck]amix=inputs=2:duration=first[aout]"
            )
            cmd += ["-filter_complex", fc, "-map", "0:v:0", "-map", "[aout]"]
        elif idx_voice is not None:
            cmd += ["-map", "0:v:0", "-map", f"{idx_voice}:a:0"]
        elif idx_bgm is not None:
            vol = max(0.0, min(1.0, bgm_volume_percent / 100.0))
            fc = (
                f"[{idx_bgm}:a]volume={vol:.2f},aloop=loop=-1:size=2e+09[bgm];"
                "[0:a][bgm]amix=inputs=2:duration=first[aout]"
            )
            cmd += ["-filter_complex", fc, "-map", "0:v:0", "-map", "[aout]"]

        cmd += vf_args
        if vf_args:
            cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"]
        else:
            cmd += ["-c:v", "copy"]
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest", str(output_mp4)]
        _run_proc(cmd, TIMEOUT_FFMPEG_RENDER, cancel_token)
        return output_mp4

    @staticmethod
    def create_thumbnail_jpg(source_image: Path, overlay_text: str, output_jpg: Path) -> Path:
        """Export a crisp JPG thumbnail from a chosen scene image with bold Vietnamese overlay text."""
        output_jpg.parent.mkdir(parents=True, exist_ok=True)
        img = Image.open(source_image).convert("RGB")
        draw = ImageDraw.Draw(img)

        if overlay_text.strip():
            w, h = img.size
            font_size = max(36, int(w * 0.08))
            font = None
            for candidate in (
                r"C:\Windows\Fonts\arialbd.ttf",
                r"C:\Windows\Fonts\segoeuib.ttf",
                r"C:\Windows\Fonts\tahomabd.ttf",
            ):
                if Path(candidate).is_file():
                    font = ImageFont.truetype(candidate, font_size)
                    break
            if font is None:
                font = ImageFont.load_default()

            # Wrap text to fit width
            words = overlay_text.strip().split()
            lines: list[str] = []
            cur = ""
            for word in words:
                test = f"{cur} {word}".strip()
                bbox = draw.textbbox((0, 0), test, font=font)
                if bbox[2] - bbox[0] <= int(w * 0.86):
                    cur = test
                else:
                    if cur:
                        lines.append(cur)
                    cur = word
            if cur:
                lines.append(cur)

            y = int(h * 0.16)
            for line in lines:
                bbox = draw.textbbox((0, 0), line, font=font)
                tw = bbox[2] - bbox[0]
                th = bbox[3] - bbox[1]
                x = (w - tw) // 2
                draw.text(
                    (x, y),
                    line,
                    font=font,
                    fill=(255, 235, 59),
                    stroke_width=max(3, font_size // 12),
                    stroke_fill=(0, 0, 0),
                )
                y += th + 16

        img.save(output_jpg, "JPEG", quality=93)
        return output_jpg

    @staticmethod
    def create_placeholder_scene_image(text: str, output_png: Path, aspect_ratio: str = "9:16", scene_index: int = 1) -> Path:
        """Composite an authentic B6 painted stage frame using upstream assets/b6/paint/ layers."""
        from app.config import STICKMAN_ENGINE_DIR

        output_png.parent.mkdir(parents=True, exist_ok=True)
        w, h = (720, 1280) if aspect_ratio == "9:16" else (1280, 720)
        paint_dir = STICKMAN_ENGINE_DIR / "skills" / "directing-stickman-videos" / "assets" / "b6" / "paint"

        # Warm B6 paper canvas
        canvas = Image.new("RGBA", (w, h), color=(247, 241, 227, 255))

        # 1. Painted B6 panorama background (rotates across scenes)
        bgs = [
            paint_dir / "study-panorama.png",
            paint_dir / "hotel-panorama.png",
            paint_dir / "paris-panorama.png",
            paint_dir / "foreign-panorama.png",
        ]
        avail_bgs = [p for p in bgs if p.is_file()]
        if avail_bgs:
            bg_img = Image.open(avail_bgs[(scene_index - 1) % len(avail_bgs)]).convert("RGBA")
            scale = max(w / bg_img.width, h / bg_img.height)
            bg_resized = bg_img.resize((int(bg_img.width * scale), int(bg_img.height * scale)), Image.LANCZOS)
            left = max(0, (bg_resized.width - w) // 2)
            top = max(0, (bg_resized.height - h) // 2)
            bg_crop = bg_resized.crop((left, top, left + w, top + h))
            # Soften background slightly with warm paper wash so character & captions pop
            wash = Image.new("RGBA", (w, h), color=(247, 241, 227, 55))
            canvas = Image.alpha_composite(bg_crop, wash)

        # 2. Optional B6 table prop
        table_p = paint_dir / "table.png"
        if table_p.is_file():
            tbl = Image.open(table_p).convert("RGBA")
            tw = int(w * 0.72)
            th = int(tbl.height * (tw / tbl.width))
            tbl = tbl.resize((tw, th), Image.LANCZOS)
            canvas.alpha_composite(tbl, ((w - tw) // 2, int(h * 0.62)))

        # 3. Painted B6 hero character (body + expressive head)
        body_p = paint_dir / ("hero-body.png" if scene_index % 2 == 1 else "hero-side-body.png")
        head_p = paint_dir / ("hero-head.png" if scene_index % 2 == 1 else "hero-side-head.png")
        if body_p.is_file():
            body = Image.open(body_p).convert("RGBA")
            bw = int(min(w, h) * 0.44)
            bh = int(body.height * (bw / body.width))
            body = body.resize((bw, bh), Image.LANCZOS)
            bx = (w - bw) // 2
            by = int(h * 0.44)
            canvas.alpha_composite(body, (bx, by))

            if head_p.is_file():
                head = Image.open(head_p).convert("RGBA")
                hw = int(bw * 0.78)
                hh = int(head.height * (hw / head.width))
                head = head.resize((hw, hh), Image.LANCZOS)
                hx = (w - hw) // 2
                hy = max(20, by - int(hh * 0.68))
                canvas.alpha_composite(head, (hx, hy))

        # 4. Foreground lamp for B6 stage depth
        lamp_p = paint_dir / "foreground-lamp.png"
        if lamp_p.is_file():
            lamp = Image.open(lamp_p).convert("RGBA")
            lw = int(w * 0.28)
            lh = int(lamp.height * (lw / lamp.width))
            lamp = lamp.resize((lw, lh), Image.LANCZOS)
            canvas.alpha_composite(lamp, (w - lw - 8, 0))

        # 5. Subtle B6 ink border
        final_rgb = canvas.convert("RGB")
        draw = ImageDraw.Draw(final_rgb)
        draw.rectangle([14, 14, w - 14, h - 14], outline=(35, 30, 26), width=5)
        final_rgb.save(output_png, "PNG")
        return output_png
