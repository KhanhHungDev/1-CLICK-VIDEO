"""Bridge to the local Remotion + Three.js 3D Engine (engines/ricks-remotion-3d).

Renders real Three.js 3D scenes + DynamicStickman2D characters + word-synced RicksClips
captions + RMS mouth lip-sync + BGM/SFX using bin/node.exe and Remotion CLI.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

from app.config import (
    REMOTION_ENGINE_DIR,
    TIMEOUT_REMOTION_RENDER,
    get_runtime_env,
    resolve_binary,
)
from app.core.logger import get_logger
from app.services.subtitle_service import SubtitleService, compute_mouth_envelope
from app.services.task_runner import CancelToken, TaskCancelledError

logger = get_logger("remotion_engine")

FPS = 30
SCENE_GAP_SEC = 0.35


def _wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def _infer_scene_style(sc: dict[str, Any], idx: int) -> dict[str, Any]:
    """Map narration/visual_prompt/sfx_hint keywords to 3D set, expression, costume, and prop."""
    blob = f"{sc.get('visual_prompt', '')} {sc.get('narration', '')} {sc.get('sfx_hint', '')}".lower()

    if any(k in blob for k in ("palace", "king", "throne", "cung", "vua", "triều", "hoàng", "crown")):
        setting = "palace"
    elif any(k in blob for k in ("sea", "ocean", "beach", "boat", "biển", "thuyền", "khơi", "pearl")):
        setting = "sea"
    elif any(k in blob for k in ("forest", "jungle", "mountain", "rừng", "núi", "săn", "cây")):
        setting = "forest"
    elif any(k in blob for k in ("night", "dream", "moon", "star", "đêm", "mơ", "thần", "khuya", "sleep")):
        setting = "night"
    elif any(k in blob for k in ("kitchen", "stove", "cook", "fire", "bếp", "nấu", "gói", "bánh chưng", "lửa")):
        setting = "kitchen"
    elif any(k in blob for k in ("village", "gate", "làng", "cổng", "bình minh", "dawn", "sunrise")):
        setting = "village"
    elif any(k in blob for k in ("street", "market", "shop", "chợ", "phố", "đèn lồng", "cafe")):
        setting = "street"
    else:
        cycle = ("village", "interior", "street", "kitchen")
        setting = cycle[idx % len(cycle)]

    if any(k in blob for k in ("shock", "surpris", "ngạc nhiên", "giật mình", "bất ngờ", "boom")):
        expression = "surprised"
    elif any(k in blob for k in ("worr", "sad", "poor", "lo", "buồn", "nghèo", "khó")):
        expression = "worried"
    elif any(k in blob for k in ("happy", "smile", "laugh", "vui", "cười", "sum vầy", "chúc mừng")):
        expression = "happy"
    elif any(k in blob for k in ("suspect", "skeptic", "nghi", "suy nghĩ", "dò xét")):
        expression = "skeptical"
    elif any(k in blob for k in ("determin", "fight", "quyết", "vung", "đập", "ra lệnh")):
        expression = "determined"
    else:
        expression = "default"

    hold_item = "none"
    if any(k in blob for k in ("spear", "giáo", "săn")):
        hold_item = "spear"
    elif any(k in blob for k in ("bánh chưng", "banh chung")):
        hold_item = "banhchung"
    elif any(k in blob for k in ("bánh giầy", "bánh dày", "banh giay")):
        hold_item = "banhgiay"
    elif any(k in blob for k in ("đèn lồng", "lantern")):
        hold_item = "lantern"
    elif any(k in blob for k in ("ngọc", "pearl")):
        hold_item = "pearl"
    elif any(k in blob for k in ("gạo", "rice", "thúng", "basket")):
        hold_item = "basket"

    costume = "robe" if setting == "palace" else ("tunic" if setting in ("village", "forest", "kitchen") else "shirt")
    hat = "crown" if ("vua" in blob or "king" in blob or "crown" in blob) else ("nonla" if setting == "village" else "none")
    shirt_palette = ["#e05a47", "#2a9d8f", "#e76f51", "#3a86ff", "#c1121f", "#457b9d"]
    return {
        "setting": setting,
        "expression": expression,
        "holdItem": hold_item,
        "costume": costume,
        "hat": hat,
        "shirtColor": shirt_palette[idx % len(shirt_palette)],
        "secondaryPresent": any(k in blob for k in ("two", "family", "friend", "gia đình", "mọi người", "họ hàng", "vua", "thần")) or (idx % 3 == 0),
    }


class Remotion3DEngine:
    """Runs Remotion + Three.js (engines/ricks-remotion-3d) from Python."""

    def __init__(self, engine_dir: Path | None = None) -> None:
        self.engine_dir = engine_dir or REMOTION_ENGINE_DIR
        self.public_audio_dir = self.engine_dir / "public" / "audio"

    def is_available(self) -> tuple[bool, str]:
        node = resolve_binary("node")
        if not node:
            return False, "Chưa tìm thấy node.exe trong bin/ hoặc PATH."
        if not (self.engine_dir / "src" / "index.ts").is_file():
            return False, f"Chưa tìm thấy Engine Remotion 3D tại {self.engine_dir}."
        if not (self.engine_dir / "node_modules").is_dir():
            return False, f"Chưa cài node_modules trong {self.engine_dir} (chạy npm install)."
        return True, str(self.engine_dir)

    def _run_remotion_cli(
        self,
        args: list[str],
        cancel_token: CancelToken | None = None,
        progress_cb=None,
    ) -> None:
        ok, msg = self.is_available()
        if not ok:
            raise RuntimeError(msg)

        npx_cmd = resolve_binary("npx")
        if not npx_cmd:
            node = resolve_binary("node")
            assert node is not None
            npx_candidate = Path(node).parent / "npx.cmd"
            npx_cmd = str(npx_candidate) if npx_candidate.is_file() else "npx.cmd"

        cmd = [npx_cmd, "remotion", *args]
        creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        proc = subprocess.Popen(
            cmd,
            cwd=str(self.engine_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=get_runtime_env(),
            creationflags=creation,
        )
        if cancel_token:
            cancel_token.register_process(proc)

        lines: list[str] = []
        try:
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                if cancel_token and cancel_token.is_cancelled:
                    proc.terminate()
                    raise TaskCancelledError("Người dùng đã bấm Dừng render Remotion 3D.")
                line = raw_line.strip()
                if line:
                    lines.append(line)
                    m = re.search(r"Rendered\s+(\d+)/(\d+)", line)
                    if m and progress_cb:
                        cur_f, tot_f = int(m.group(1)), max(1, int(m.group(2)))
                        progress_cb(min(0.99, cur_f / tot_f), f"Remotion 3D: {cur_f}/{tot_f} frames...")
            rc = proc.wait(timeout=TIMEOUT_REMOTION_RENDER)
            if rc != 0:
                tail = "\n".join(lines[-15:])
                raise RuntimeError(f"Remotion 3D render thất bại (exit {rc}):\n{tail}")
        finally:
            try:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=3)
            except Exception:
                pass
            if cancel_token:
                cancel_token.unregister_process(proc)

    def _build_dynamic_props(
        self,
        project_dir: Path,
        scenes: list[dict[str, Any]],
        aspect_ratio: str,
        bgm_volume_percent: int,
        words_per_chunk: int,
        subtitle_service: SubtitleService,
        tag: str,
    ) -> tuple[Path, list[Path]]:
        ffmpeg = resolve_binary("ffmpeg")
        if not ffmpeg:
            raise FileNotFoundError("Không tìm thấy ffmpeg.exe.")

        self.public_audio_dir.mkdir(parents=True, exist_ok=True)
        work_dir = project_dir / "remotion_build"
        work_dir.mkdir(parents=True, exist_ok=True)
        gap_wav = work_dir / "gap.wav"
        creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        subprocess.run(
            [ffmpeg, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", str(SCENE_GAP_SEC), "-c:a", "pcm_s16le", str(gap_wav)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=get_runtime_env(),
            creationflags=creation,
        )

        scene_items: list[dict[str, Any]] = []
        captions: list[dict[str, Any]] = []
        concat_lines: list[str] = []
        cur_sec = 0.0

        for idx, sc in enumerate(scenes):
            wav_p = Path(sc["audio_path"])
            dur = float(sc.get("audio_duration") or _wav_duration(wav_p))
            text = (sc.get("narration") or "").strip()

            try:
                segs, _ = subtitle_service.align_words_with_script(
                    wav_p, text, dur, words_per_chunk=words_per_chunk, language="vi"
                )
            except Exception:
                segs = subtitle_service._fallback_align(text, dur, words_per_chunk=words_per_chunk)

            for seg in segs:
                captions.append(
                    {
                        "text": seg["text"],
                        "startFrame": round((cur_sec + float(seg["start"])) * FPS),
                        "endFrame": max(
                            round((cur_sec + float(seg["start"])) * FPS) + 3,
                            round((cur_sec + float(seg["end"])) * FPS),
                        ),
                    }
                )

            gap = SCENE_GAP_SEC if idx < len(scenes) - 1 else 0.5
            st_f = round(cur_sec * FPS)
            en_f = round((cur_sec + dur + gap) * FPS)
            vo_en_f = round((cur_sec + dur) * FPS)
            style_meta = _infer_scene_style(sc, idx)
            banner_txt = re.sub(r"[^A-Za-z0-9\sÀ-ỹ]", "", text)[:18].strip().upper() or f"SCENE {idx + 1}"

            scene_items.append(
                {
                    "id": f"S{int(sc.get('scene_index', idx + 1)):02d}",
                    "startFrame": st_f,
                    "endFrame": en_f,
                    "voiceEndFrame": vo_en_f,
                    "bannerText": banner_txt,
                    **style_meta,
                }
            )
            concat_lines.append(f"file '{wav_p.resolve().as_posix()}'")
            if idx < len(scenes) - 1:
                concat_lines.append(f"file '{gap_wav.resolve().as_posix()}'")
            cur_sec += dur + gap

        concat_txt = work_dir / "concat.txt"
        concat_txt.write_text("\n".join(concat_lines), encoding="utf-8")

        vo_name = f"dynamic_vo_{tag}.wav"
        out_vo = self.public_audio_dir / vo_name
        subprocess.run(
            [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "1", str(out_vo)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=get_runtime_env(),
            creationflags=creation,
        )

        total_frames = max(30, scene_items[-1]["endFrame"] if scene_items else 150)
        mouth = compute_mouth_envelope(out_vo, total_frames=total_frames, fps=FPS)

        bgm_file = "audio/tet_bgm.wav" if (self.public_audio_dir / "tet_bgm.wav").is_file() else ""
        sfx_file = "audio/whoosh_soft.wav" if (self.public_audio_dir / "whoosh_soft.wav").is_file() else ""

        props = {
            "aspectRatio": "16:9" if aspect_ratio == "16:9" else "9:16",
            "totalFrames": total_frames,
            "voFile": f"audio/{vo_name}",
            "bgmFile": bgm_file,
            "sfxFile": sfx_file,
            "bgmVolume": round(max(0.0, min(1.0, bgm_volume_percent / 100.0)), 2),
            "scenes": scene_items,
            "captions": captions,
            "mouth": mouth,
        }
        props_path = work_dir / f"props_{tag}.json"
        props_path.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
        return props_path, [out_vo, props_path]

    def render_preview_still(
        self,
        project_dir: Path,
        sc: dict[str, Any],
        output_png: Path,
        aspect_ratio: str = "9:16",
        cancel_token: CancelToken | None = None,
    ) -> Path:
        """Render a single real Three.js still PNG for scene preview."""
        output_png.parent.mkdir(parents=True, exist_ok=True)
        work_dir = project_dir / "remotion_build"
        work_dir.mkdir(parents=True, exist_ok=True)
        idx = int(sc.get("scene_index", 1)) - 1
        meta = _infer_scene_style(sc, max(0, idx))
        props = {
            "aspectRatio": "16:9" if aspect_ratio == "16:9" else "9:16",
            "totalFrames": 60,
            "voFile": "",
            "bgmFile": "",
            "sfxFile": "",
            "scenes": [
                {
                    "id": f"S{idx + 1:02d}",
                    "startFrame": 0,
                    "endFrame": 60,
                    "voiceEndFrame": 50,
                    "bannerText": (sc.get("narration") or "PREVIEW")[:18].upper(),
                    **meta,
                }
            ],
            "captions": [],
            "mouth": [0.4] * 60,
        }
        props_path = work_dir / f"still_props_{idx + 1}.json"
        props_path.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
        try:
            self._run_remotion_cli(
                ["still", "src/index.ts", "DynamicRicksStory", str(output_png.resolve()), "--frame=24", f"--props={props_path.resolve()}", "--gl=angle", "--log=error"],
                cancel_token=cancel_token,
            )
        finally:
            props_path.unlink(missing_ok=True)
        return output_png

    def render_vietnamese_story_3d(
        self,
        project_dir: Path,
        aspect_ratio: str,
        scenes: list[dict[str, Any]],
        output_mp4: Path,
        bgm_volume_percent: int = 14,
        words_per_chunk: int = 2,
        subtitle_service: SubtitleService | None = None,
        cancel_token: CancelToken | None = None,
        progress_cb=None,
        tag: str = "full",
    ) -> Path:
        """Render a full multi-scene or single-scene sample MP4 with Three.js + DynamicStickman2D."""
        output_mp4.parent.mkdir(parents=True, exist_ok=True)
        sub = subtitle_service or SubtitleService()
        props_path, cleanup_files = self._build_dynamic_props(
            project_dir=project_dir,
            scenes=scenes,
            aspect_ratio=aspect_ratio,
            bgm_volume_percent=bgm_volume_percent,
            words_per_chunk=words_per_chunk,
            subtitle_service=sub,
            tag=tag,
        )
        try:
            self._run_remotion_cli(
                ["render", "src/index.ts", "DynamicRicksStory", str(output_mp4.resolve()), f"--props={props_path.resolve()}", "--gl=angle", "--log=error"],
                cancel_token=cancel_token,
                progress_cb=progress_cb,
            )
        finally:
            for f in cleanup_files:
                try:
                    if f.is_file():
                        f.unlink()
                except Exception:
                    pass
        return output_mp4
