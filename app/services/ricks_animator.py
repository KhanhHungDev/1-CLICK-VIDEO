"""Local 0-cost RicksClips3000-style 3D Cinematic Stickman Animator.

Replicates the @RicksClips3000 signature aesthetic locally at 0 API image cost:
- Minimalist stickman / bean-head characters placed inside richly lit environments.
- Simulated 3D cinematic post-processing: background Depth-of-Field (DOF) blur,
  warm/cool dual-tone lighting grade, volumetric rim glow & vignette, smooth 3D push-in camera.
- Bold, punchy RicksClips-style word-group captions + matched SFX & BGM.
"""

from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from app.config import TIMEOUT_FFMPEG_RENDER, get_runtime_env, resolve_binary
from app.services.b6_animator import B6LocalAnimator, _placement, _smooth
from app.services.media_service import MediaService, _escape_ffmpeg_sub_path
from app.services.task_runner import CancelToken, TaskCancelledError


class RicksCinematicAnimator(B6LocalAnimator):
    """RicksClips3000-inspired cinematic lighting, DOF, and punchy pacing renderer."""

    def _build_cinematic_stage(self, aspect_ratio: str, scene_index: int, preview_hd: bool = False) -> dict[str, Any]:
        stage = self._build_stage_assets(aspect_ratio, scene_index, preview_hd=preview_hd)
        w, h = stage["size"]

        # Pre-apply Depth-of-Field (DOF) blur + moody 3D contrast to the background panorama
        pano_rgb = np.array(stage["pano"].convert("RGB"))
        pano_blur = cv2.GaussianBlur(pano_rgb, (9, 9), 2.2)

        # Moody cinematic color grade (cool shadows, warm highlights, deeper contrast)
        pano_f = pano_blur.astype(np.float32) / 255.0
        pano_f = np.clip((pano_f - 0.5) * 1.24 + 0.45, 0.0, 1.0)
        # Alternate cool teal-blue night vs warm amber dramatic scenes
        if scene_index % 2 == 1:
            tint = np.array([1.06, 0.96, 0.84], dtype=np.float32)  # Warm dramatic amber
        else:
            tint = np.array([0.82, 0.95, 1.12], dtype=np.float32)  # Cool cinematic blue
        pano_f = np.clip(pano_f * tint, 0.0, 1.0)
        stage["pano"] = Image.fromarray((pano_f * 255).astype(np.uint8)).convert("RGBA")

        # Pre-compute volumetric spotlight + dark cinematic vignette overlay
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        cx, cy = w * 0.5, h * 0.44
        dist = np.sqrt(((xx - cx) / (w * 0.58)) ** 2 + ((yy - cy) / (h * 0.52)) ** 2)
        vig = np.clip(1.0 - 0.55 * (dist ** 1.7), 0.25, 1.0)
        stage["vignette_mask"] = vig[..., None]
        return stage

    def render_cinematic_frame(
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

        # Smooth 3D-feel zoom-in + pan across DOF background
        max_pan = max(0, pano.width - w)
        pan_dir = 1 if scene_index % 2 == 1 else -1
        crop_x = int(max_pan * (0.18 + 0.50 * u)) if pan_dir > 0 else int(max_pan * (0.68 - 0.50 * u))
        crop_y = max(0, (pano.height - h) // 2)
        bg = pano.crop((crop_x, crop_y, crop_x + w, crop_y + h)).copy()

        # Subtle push-in zoom (1.0 -> 1.08) for cinematic tension
        zoom = 1.0 + 0.08 * u
        if zoom > 1.005:
            zw, zh = int(w / zoom), int(h / zoom)
            zx = (w - zw) // 2
            zy = (h - zh) // 2
            bg = bg.crop((zx, zy, zx + zw, zy + zh)).resize((w, h), Image.Resampling.BILINEAR)

        bg.alpha_composite(stage["shadow"])
        floor_y = stage["floor_y"]
        lx, rx = stage["lx"], stage["rx"]

        keeper = stage["keeper"]
        runner = stage["runner"]
        keeper.set_view(("front", "three_quarter", "side")[scene_index % 3], allow_cut=True)
        runner.set_view(("three_quarter", "front", "side")[(scene_index + 1) % 3], allow_cut=True)

        scale_factor = w / (720.0 if aspect_ratio == "9:16" else 1280.0)
        actor_scale = (1.28 if aspect_ratio == "9:16" else 1.18) * scale_factor * (1.0 + 0.04 * u)
        bob_k = 4.0 * scale_factor * math.sin(t * 5.8)
        bob_r = 3.5 * scale_factor * math.sin(t * 4.8 + 1.2)
        km = _placement(lx, floor_y + bob_k, actor_scale)
        rm = _placement(rx, floor_y + bob_r, actor_scale)

        act_cycle = ("offer", "reach", "receive", "retract")
        k_act = act_cycle[scene_index % len(act_cycle)]
        r_act = act_cycle[(scene_index + 1) % len(act_cycle)]
        k_phase = 0.5 - 0.5 * math.cos(t * math.pi / 1.25)
        r_phase = 0.5 - 0.5 * math.cos(t * math.pi / 1.45)

        ka = keeper.pose(action=k_act, phase=k_phase, placement=km, arm_actions={"left": {"action": "rest", "phase": 1.0}}, frame_index=frame_index)
        ra = runner.pose(action=r_act, phase=r_phase, placement=rm, arm_actions={"right": {"action": "rest", "phase": 1.0}}, frame_index=frame_index)

        composed = self.runtime.render_scene((w, h), actors=[ka, ra], background=bg, frame_index=frame_index)
        raw_img = getattr(composed, "beauty", composed)
        arr = np.asarray(raw_img)[:, :, :3].astype(np.float32)

        # Apply cinematic vignette & subtle highlight bloom
        arr = np.clip(arr * stage["vignette_mask"], 0.0, 255.0).astype(np.uint8)
        return Image.fromarray(arr)

    def render_preview_image(
        self,
        output_png: Path,
        aspect_ratio: str = "9:16",
        scene_index: int = 1,
    ) -> Path:
        output_png.parent.mkdir(parents=True, exist_ok=True)
        stage = self._build_cinematic_stage(aspect_ratio, scene_index, preview_hd=True)
        img = self.render_cinematic_frame(stage, t=1.2, duration=3.0, scene_index=scene_index, aspect_ratio=aspect_ratio, frame_index=24)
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
        margin_v_9_16: int = 125,
        cancel_token: CancelToken | None = None,
        progress_cb=None,
    ) -> Path:
        ffmpeg = resolve_binary("ffmpeg")
        if not ffmpeg:
            raise FileNotFoundError("Không tìm thấy ffmpeg.exe.")

        output_mp4.parent.mkdir(parents=True, exist_ok=True)
        duration = MediaService.probe_duration(audio_path)
        stage = self._build_cinematic_stage(aspect_ratio, scene_index, preview_hd=False)
        w, h = stage["size"]
        out_w, out_h = (720, 1280) if aspect_ratio == "9:16" else (1280, 720)
        anim_fps = 12
        total_frames = max(anim_fps, int(round(duration * anim_fps)))

        vf_parts = [f"scale={out_w}:{out_h}:flags=lanczos", "fps=24", "format=yuv420p"]
        if srt_path and srt_path.is_file():
            sub_esc = _escape_ffmpeg_sub_path(srt_path)
            mv = margin_v_9_16 if aspect_ratio == "9:16" else 48
            # RicksClips signature: bold yellow-white impact captions with thick black outline
            vf_parts.insert(
                1,
                f"subtitles='{sub_esc}':force_style='FontName=Arial Black,FontSize=17,PrimaryColour=&H0000EAFF,OutlineColour=&H00000000,Outline=3,Shadow=1,Alignment=2,MarginV={mv}'",
            )

        cmd = [
            ffmpeg, "-y", "-loglevel", "warning",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(anim_fps),
            "-i", "-", "-i", str(audio_path),
        ]
        if sfx_path and sfx_path.is_file():
            cmd += [
                "-i", str(sfx_path),
                "-filter_complex", "[2:a]volume=0.50[sfx];[1:a][sfx]amix=inputs=2:duration=first:dropout_transition=1[aout]",
                "-map", "0:v:0", "-map", "[aout]",
            ]
        else:
            cmd += ["-map", "0:v:0", "-map", "1:a:0"]

        cmd += [
            "-vf", ",".join(vf_parts),
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-t", f"{duration:.3f}",
            str(output_mp4),
        ]

        creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        err_log_path = output_mp4.with_suffix(".ffmpeg.log")
        err_file = open(err_log_path, "w", encoding="utf-8", errors="replace")
        proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err_file,
            env=get_runtime_env(), creationflags=creation,
        )
        if cancel_token:
            cancel_token.register_process(proc)

        try:
            assert proc.stdin is not None
            for i in range(total_frames):
                if cancel_token and cancel_token.is_cancelled:
                    proc.terminate()
                    raise TaskCancelledError("Người dùng đã bấm Dừng dựng RicksClips 3D.")
                frame_img = self.render_cinematic_frame(stage, i / anim_fps, duration, scene_index, aspect_ratio, i)
                proc.stdin.write(frame_img.tobytes())
                if progress_cb and (i % 4 == 0 or i == total_frames - 1):
                    progress_cb((i + 1) / total_frames)
            proc.stdin.close()
            proc.wait(timeout=TIMEOUT_FFMPEG_RENDER)
            err_file.close()
            if proc.returncode != 0:
                err_txt = err_log_path.read_text(encoding="utf-8", errors="replace")[-500:] if err_log_path.is_file() else ""
                raise RuntimeError(f"FFmpeg render RicksClips lỗi: {err_txt}")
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
