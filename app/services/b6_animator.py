"""Fast Local 0-cost B6 Meme Story Animator powered directly by upstream b6_puppet.py & assets/b6/.

Optimized for CPU speed (~10x faster):
- Pre-computes blurred floor shadows once per scene instead of per frame.
- Renders articulated 2D stickman animation on "twos" (12fps choreography -> 24fps output)
  at crisp 540x960 (or 960x540) stage resolution, then upscales cleanly via FFmpeg Lanczos.
- Mixes matched SFX from the 774-asset b-audio-library and burns in B6 Arial Black subtitles.
"""

from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from app.config import STICKMAN_ENGINE_DIR, TIMEOUT_FFMPEG_RENDER, get_runtime_env, resolve_binary
from app.core.logger import get_logger
from app.services.media_service import MediaService, _escape_ffmpeg_sub_path
from app.services.task_runner import CancelToken, TaskCancelledError

logger = get_logger("b6_animator")

_PUPPET_MOD = None
_CHAR_CACHE: dict[str, Any] = {}


def _load_b6_runtime():
    global _PUPPET_MOD
    skill_root = STICKMAN_ENGINE_DIR / "skills" / "directing-stickman-videos"
    scripts_dir = str(skill_root / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    if _PUPPET_MOD is None:
        import b6_puppet

        _PUPPET_MOD = b6_puppet
    if not _CHAR_CACHE:
        cdir = skill_root / "assets" / "b6" / "characters"
        _CHAR_CACHE["keeper"] = _PUPPET_MOD.load_character(cdir / "kiosk_keeper")
        _CHAR_CACHE["runner"] = _PUPPET_MOD.load_character(cdir / "parcel_runner")
    return _PUPPET_MOD, _CHAR_CACHE, skill_root


def _smooth(v: float) -> float:
    v = float(np.clip(v, 0.0, 1.0))
    return v * v * (3.0 - 2.0 * v)


def _placement(x: float, y: float, scale: float = 1.0) -> np.ndarray:
    return np.array([[scale, 0.0, x], [0.0, scale, y], [0.0, 0.0, 1.0]], dtype=float)


class B6LocalAnimator:
    """Fast local B6 puppet animator (0-cost, runs cleanly on CPU)."""

    def __init__(self) -> None:
        self.runtime, self.chars, self.skill_root = _load_b6_runtime()
        self.paint_dir = self.skill_root / "assets" / "b6" / "paint"

    def _build_stage_assets(self, aspect_ratio: str, scene_index: int, preview_hd: bool = False) -> dict[str, Any]:
        if preview_hd:
            w, h = (720, 1280) if aspect_ratio == "9:16" else (1280, 720)
        else:
            # Stage render size (upscaled cleanly to 720x1280 / 1280x720 by FFmpeg Lanczos)
            w, h = (480, 854) if aspect_ratio == "9:16" else (854, 480)

        bgs = [
            self.paint_dir / "hotel-panorama.png",
            self.paint_dir / "study-panorama.png",
            self.paint_dir / "paris-panorama.png",
            self.paint_dir / "foreign-panorama.png",
        ]
        avail = [p for p in bgs if p.is_file()]
        bg_path = avail[(scene_index - 1) % len(avail)]
        raw_bg = Image.open(bg_path).convert("RGB")

        scale = (h * 1.06) / raw_bg.height
        bw = max(int(w * 1.22), int(round(raw_bg.width * scale)))
        bh = max(h, int(round(raw_bg.height * scale)))
        pano = raw_bg.resize((bw, bh), Image.Resampling.LANCZOS).convert("RGBA")

        floor_y = int(h * 0.72) if aspect_ratio == "9:16" else int(h * 0.88)
        lx = int(w * 0.30) if aspect_ratio == "9:16" else int(w * 0.36)
        rx = int(w * 0.72) if aspect_ratio == "9:16" else int(w * 0.66)

        # Pre-compute blurred contact shadow ONCE (instead of per frame!)
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
        rad_x = int(w * 0.10)
        rad_y = max(8, int(h * 0.012))
        for cx in (lx, rx):
            sd.ellipse((cx - rad_x, floor_y - rad_y, cx + rad_x, floor_y + rad_y), fill=(48, 32, 22, 68))
        shadow_layer = shadow.filter(ImageFilter.GaussianBlur(5))

        table = None
        tp = self.paint_dir / "table.png"
        if tp.is_file():
            table = Image.open(tp).convert("RGBA")
            tw = int(w * 0.48) if aspect_ratio == "9:16" else int(w * 0.26)
            table.thumbnail((tw, int(tw * 0.85)), Image.Resampling.LANCZOS)

        lamp = None
        lp = self.paint_dir / "foreground-lamp.png"
        if lp.is_file():
            lamp = Image.open(lp).convert("RGBA")
            lw = int(w * 0.25) if aspect_ratio == "9:16" else int(w * 0.16)
            lamp.thumbnail((lw, int(lw * 1.6)), Image.Resampling.LANCZOS)

        return {
            "size": (w, h),
            "pano": pano,
            "shadow": shadow_layer,
            "floor_y": floor_y,
            "lx": lx,
            "rx": rx,
            "table": table,
            "lamp": lamp,
            "keeper": self.runtime.Puppet(self.chars["keeper"], "front", "keeper"),
            "runner": self.runtime.Puppet(self.chars["runner"], "three_quarter", "runner"),
        }

    def render_frame_rgb(
        self,
        stage: dict[str, Any],
        t: float,
        duration: float,
        scene_index: int,
        aspect_ratio: str,
        frame_index: int,
    ) -> Image.Image:
        w, h = stage["size"]
        u = _smooth(t / max(0.25, duration))
        pano = stage["pano"]

        max_pan = max(0, pano.width - w)
        pan_dir = 1 if scene_index % 2 == 1 else -1
        crop_x = int(max_pan * (0.15 + 0.55 * u)) if pan_dir > 0 else int(max_pan * (0.70 - 0.55 * u))
        crop_y = max(0, (pano.height - h) // 2)
        bg = pano.crop((crop_x, crop_y, crop_x + w, crop_y + h)).copy()

        # Composite pre-computed shadow + table
        bg.alpha_composite(stage["shadow"])
        floor_y = stage["floor_y"]
        lx, rx = stage["lx"], stage["rx"]
        if stage["table"] is not None:
            tbl = stage["table"]
            bg.alpha_composite(tbl, ((w - tbl.width) // 2, floor_y - int(tbl.height * 0.85)))

        keeper = stage["keeper"]
        runner = stage["runner"]
        k_views = ("front", "three_quarter", "side")
        r_views = ("three_quarter", "front", "side")
        keeper.set_view(k_views[(scene_index + (1 if u > 0.55 else 0)) % len(k_views)], allow_cut=True)
        runner.set_view(r_views[(scene_index + (1 if u > 0.35 else 0)) % len(r_views)], allow_cut=True)

        scale_factor = w / (720.0 if aspect_ratio == "9:16" else 1280.0)
        actor_scale = (1.22 if aspect_ratio == "9:16" else 1.15) * scale_factor
        bob_k = 4.5 * scale_factor * math.sin(t * 5.2)
        bob_r = 3.8 * scale_factor * math.sin(t * 4.4 + 1.4)
        km = _placement(lx, floor_y + bob_k, actor_scale)
        rm = _placement(rx, floor_y + bob_r, actor_scale)

        act_cycle = ("offer", "reach", "receive", "retract")
        k_act = act_cycle[scene_index % len(act_cycle)]
        r_act = act_cycle[(scene_index + 2) % len(act_cycle)]
        # Smooth continuous ping-pong phase (0 -> 1 -> 0) so b6_puppet never sees a limb teleport!
        k_phase = 0.5 - 0.5 * math.cos(t * math.pi / 1.4)
        r_phase = 0.5 - 0.5 * math.cos(t * math.pi / 1.6)

        ka = keeper.pose(
            action=k_act,
            phase=k_phase,
            placement=km,
            arm_actions={"left": {"action": "rest", "phase": 1.0}},
            frame_index=frame_index,
        )
        ra = runner.pose(
            action=r_act,
            phase=r_phase,
            placement=rm,
            arm_actions={"right": {"action": "rest", "phase": 1.0}},
            frame_index=frame_index,
        )

        composed = self.runtime.render_scene(
            (w, h),
            actors=[ka, ra],
            background=bg,
            frame_index=frame_index,
        )
        raw_img = getattr(composed, "beauty", composed)
        frame_img = Image.fromarray(raw_img).convert("RGBA") if isinstance(raw_img, np.ndarray) else raw_img.convert("RGBA")

        if stage["lamp"] is not None:
            lamp = stage["lamp"]
            lamp_x = w - lamp.width - int(14 * scale_factor * u)
            frame_img.alpha_composite(lamp, (max(0, lamp_x), 0))

        return frame_img.convert("RGB")

    def render_preview_image(
        self,
        output_png: Path,
        aspect_ratio: str = "9:16",
        scene_index: int = 1,
    ) -> Path:
        """Render a crisp HD B6 painted puppet frame as PNG for Tab 1 / Tab 2 preview."""
        output_png.parent.mkdir(parents=True, exist_ok=True)
        stage = self._build_stage_assets(aspect_ratio, scene_index, preview_hd=True)
        img = self.render_frame_rgb(stage, t=1.2, duration=3.0, scene_index=scene_index, aspect_ratio=aspect_ratio, frame_index=24)
        img.save(output_png, "PNG")
        return output_png

    def render_animated_scene_mp4(
        self,
        audio_path: Path,
        output_mp4: Path,
        aspect_ratio: str = "9:16",
        scene_index: int = 1,
        srt_path: Path | None = None,
        sfx_path: Path | None = None,
        margin_v_9_16: int = 115,
        cancel_token: CancelToken | None = None,
        progress_cb=None,
    ) -> Path:
        """Render a fast animated B6 scene MP4 (12fps choreography -> 24fps HD output) + SRT + SFX."""
        ffmpeg = resolve_binary("ffmpeg")
        if not ffmpeg:
            raise FileNotFoundError("Không tìm thấy ffmpeg.exe trong bin/ hoặc PATH.")

        output_mp4.parent.mkdir(parents=True, exist_ok=True)
        duration = MediaService.probe_duration(audio_path)
        stage = self._build_stage_assets(aspect_ratio, scene_index, preview_hd=False)
        w, h = stage["size"]
        out_w, out_h = (720, 1280) if aspect_ratio == "9:16" else (1280, 720)
        anim_fps = 12  # Authentic 2D animation "on twos" -> 2x faster on CPU, converted to 24fps
        total_frames = max(anim_fps, int(round(duration * anim_fps)))

        vf_parts = [f"scale={out_w}:{out_h}:flags=lanczos", "fps=24", "format=yuv420p"]
        if srt_path and srt_path.is_file():
            sub_esc = _escape_ffmpeg_sub_path(srt_path)
            mv = margin_v_9_16 if aspect_ratio == "9:16" else 42
            vf_parts.insert(
                1,
                f"subtitles='{sub_esc}':force_style='FontName=Arial Black,FontSize=15,PrimaryColour=&H00FFFFFF,OutlineColour=&H00191317,Outline=2,Shadow=1,Alignment=2,MarginV={mv}'",
            )

        cmd = [
            ffmpeg,
            "-y",
            "-loglevel",
            "warning",
            "-f",
            "rawvideo",
            "-vcodec",
            "rawvideo",
            "-s",
            f"{w}x{h}",
            "-pix_fmt",
            "rgb24",
            "-r",
            str(anim_fps),
            "-i",
            "-",
            "-i",
            str(audio_path),
        ]

        if sfx_path and sfx_path.is_file():
            cmd += [
                "-i",
                str(sfx_path),
                "-filter_complex",
                "[2:a]volume=0.45[sfx];[1:a][sfx]amix=inputs=2:duration=first:dropout_transition=1[aout]",
                "-map",
                "0:v:0",
                "-map",
                "[aout]",
            ]
        else:
            cmd += ["-map", "0:v:0", "-map", "1:a:0"]

        cmd += [
            "-vf",
            ",".join(vf_parts),
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "21",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-t",
            f"{duration:.3f}",
            str(output_mp4),
        ]

        creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        err_log_path = output_mp4.with_suffix(".ffmpeg.log")
        err_file = open(err_log_path, "w", encoding="utf-8", errors="replace")
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=err_file,
            env=get_runtime_env(),
            creationflags=creation,
        )
        if cancel_token:
            cancel_token.register_process(proc)

        try:
            assert proc.stdin is not None
            for i in range(total_frames):
                if cancel_token and cancel_token.is_cancelled:
                    proc.terminate()
                    raise TaskCancelledError("Người dùng đã bấm Dừng dựng B6.")
                t = i / anim_fps
                frame_img = self.render_frame_rgb(stage, t, duration, scene_index, aspect_ratio, i)
                proc.stdin.write(frame_img.tobytes())
                if progress_cb and (i % 4 == 0 or i == total_frames - 1):
                    progress_cb((i + 1) / total_frames)
            proc.stdin.close()
            proc.wait(timeout=TIMEOUT_FFMPEG_RENDER)
            err_file.close()
            if proc.returncode != 0:
                err_txt = err_log_path.read_text(encoding="utf-8", errors="replace")[-500:] if err_log_path.is_file() else ""
                raise RuntimeError(f"FFmpeg render B6 lỗi (mã {proc.returncode}): {err_txt}")
        finally:
            try:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=3)
            except Exception:
                pass
            try:
                err_file.close()
            except Exception:
                pass
            try:
                err_log_path.unlink(missing_ok=True)
            except Exception:
                pass
            if cancel_token:
                cancel_token.unregister_process(proc)

        return output_mp4
