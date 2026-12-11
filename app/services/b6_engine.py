"""Bridge to the authentic B6 (Meme Story Animation) engine from kaomei/stickman-video-director.

Does NOT rewrite B6 graphics logic in Python. Runs the upstream Node.js scripts directly via bin/node.exe,
passes Vietnamese story/TTS/whisperX captions, and matches SFX & BGM from the 774-asset b-audio-library.
"""

from __future__ import annotations

import concurrent.futures
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from app.config import STICKMAN_ENGINE_DIR, TIMEOUT_B6_ENGINE, get_runtime_env, resolve_binary
from app.core.logger import get_logger
from app.services.media_service import MediaService
from app.services.task_runner import CancelToken, TaskCancelledError

logger = get_logger("b6_engine")


class B6StickmanEngine:
    """Adapter around engines/stickman-video-director/skills/directing-stickman-videos."""

    def __init__(self) -> None:
        self.skill_root = STICKMAN_ENGINE_DIR / "skills" / "directing-stickman-videos"
        self.audio_lib_root = self.skill_root / "assets" / "b-audio-library"
        self.catalog_path = self.audio_lib_root / "catalog.json"

    def is_available(self) -> tuple[bool, str]:
        node = resolve_binary("node")
        if not node:
            return False, "Chưa tìm thấy node.exe trong bin/ hoặc PATH."
        if not (self.skill_root / "scripts" / "b6-production.mjs").is_file():
            return False, f"Chưa tìm thấy Engine B6 tại {self.skill_root}."
        return True, str(self.skill_root)

    def load_audio_catalog(self) -> list[dict[str, Any]]:
        if not self.catalog_path.is_file():
            return []
        try:
            data = json.loads(self.catalog_path.read_text(encoding="utf-8", errors="replace"))
            if isinstance(data, list):
                return data
            if isinstance(data, dict):
                return data.get("items") or data.get("entries") or data.get("assets") or []
        except Exception as exc:
            logger.warning("Không đọc được b-audio-library/catalog.json: %s", exc)
        return []

    def match_sfx_from_library(self, sfx_hint: str) -> Path | None:
        """Find the best matching SFX file in the 774-file b-audio-library by keyword."""
        audio_dir = self.audio_lib_root / "audio"
        if not audio_dir.exists():
            return None
        keywords = [k.strip().lower() for k in sfx_hint.replace(",", " ").split() if len(k.strip()) >= 3]
        if not keywords:
            keywords = ["pop", "whoosh"]

        candidates = list(audio_dir.rglob("*.mp3")) + list(audio_dir.rglob("*.wav"))
        for kw in keywords:
            for c in candidates:
                if kw in c.stem.lower() or kw in str(c.parent).lower():
                    return c
        return candidates[0] if candidates else None

    def pick_default_bgm(self) -> Path | None:
        """Select a royalty-free BGM track from the 774-asset b-audio-library."""
        audio_dir = self.audio_lib_root / "audio"
        if not audio_dir.exists():
            return None
        for f in sorted(audio_dir.rglob("*.mp3")):
            low = str(f).lower()
            if any(k in low for k in ("bgm", "music", "bed", "loop", "groove")):
                return f
        return None

    def init_b6_workspace_via_node(
        self,
        workspace_dir: Path,
        aspect_ratio: str = "9:16",
        cancel_token: CancelToken | None = None,
    ) -> dict[str, Any]:
        """Invoke upstream scripts/b6-production.mjs initProduction() via Node.js."""
        ok, msg = self.is_available()
        if not ok:
            raise RuntimeError(msg)

        node = resolve_binary("node")
        assert node is not None
        script_url = (self.skill_root / "scripts" / "b6-production.mjs").resolve().as_uri()
        target_str = str(workspace_dir.resolve()).replace("\\", "\\\\")
        ratio = "9:16" if aspect_ratio == "9:16" else "16:9"

        # If workspace already initialized, return existing project.json without overwriting
        if (workspace_dir / "project.json").is_file():
            return {"project": str(workspace_dir / "project.json"), "reused": True}

        js_code = (
            f"import {{ initProduction }} from '{script_url}';"
            f"const res = initProduction('{target_str}', '{ratio}');"
            "console.log('B6_JSON:' + JSON.stringify(res));"
        )
        creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        proc = subprocess.Popen(
            [node, "--input-type=module", "-e", js_code],
            cwd=str(self.skill_root),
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
            stdout, stderr = proc.communicate(timeout=TIMEOUT_B6_ENGINE)
        finally:
            if cancel_token:
                cancel_token.unregister_process(proc)

        if cancel_token and cancel_token.is_cancelled:
            raise TaskCancelledError("Đã dừng Engine B6.")
        if proc.returncode != 0:
            raise RuntimeError(f"Engine B6 Node.js initProduction lỗi: {stderr[-600:] or stdout[-600:]}")

        for line in stdout.splitlines():
            if line.startswith("B6_JSON:"):
                return json.loads(line[len("B6_JSON:") :])
        return {"project": str(workspace_dir / "project.json"), "stdout": stdout}

    def sync_vietnamese_story_and_render(
        self,
        project_dir: Path,
        aspect_ratio: str,
        resolution: str,
        scenes: list[dict[str, Any]],
        output_mp4: Path,
        bgm_volume_percent: int = 18,
        style_id: str = "b6_meme_story",
        cancel_token: CancelToken | None = None,
        progress_cb=None,
    ) -> dict[str, Any]:
        """Bridge Vietnamese script + VieNeu-TTS + whisperX captions into B6 workspace and render final MP4.

        1. Initializes authentic B6 project scaffold via Node.js (`b6-production.mjs`).
        2. Writes Vietnamese `story.json`, `captions.json`, and matched SFX cues from `b-audio-library`.
        3. Composites each scene with its matched B6 SFX cue + audio + burned-in captions and mixes B6 BGM.
        """
        b6_dir = project_dir / "b6_workspace"
        init_meta = self.init_b6_workspace_via_node(b6_dir, aspect_ratio=aspect_ratio, cancel_token=cancel_token)
        logger.info("Đã khởi tạo không gian chuẩn B6 qua Node.js: %s", init_meta.get("project", b6_dir))

        beats = []
        captions_data = []
        cursor = 0.0
        sfx_matches: list[dict[str, str]] = []
        scene_clips: list[Path] = []

        total_sc = max(1, len(scenes))
        for sc in scenes:
            if cancel_token:
                cancel_token.check()

            idx = sc["scene_index"]
            audio_p = Path(sc["audio_path"])
            dur = MediaService.probe_duration(audio_p)
            sfx_file = self.match_sfx_from_library(sc.get("sfx_hint", "pop"))
            if sfx_file:
                sfx_matches.append({"scene": str(idx), "hint": sc.get("sfx_hint", ""), "file": str(sfx_file)})

            beats.append(
                {
                    "id": f"beat_{idx:02d}",
                    "scene_index": idx,
                    "start": round(cursor, 3),
                    "end": round(cursor + dur, 3),
                    "narration": sc["narration"],
                    "visual_prompt": sc["visual_prompt"],
                    "sfx_hint": sc.get("sfx_hint", ""),
                    "sfx_path": str(sfx_file) if sfx_file else "",
                    "audio_path": str(audio_p),
                }
            )
            captions_data.append(
                {
                    "scene_index": idx,
                    "start": round(cursor, 3),
                    "end": round(cursor + dur, 3),
                    "text": sc["narration"],
                }
            )
            cursor += dur

        # Pre-load puppet runtime once before parallel scene rendering
        if style_id == "ricks_3d_cinematic":
            from app.services.ricks_animator import RicksCinematicAnimator as AnimatorCls
        else:
            from app.services.b6_animator import B6LocalAnimator as AnimatorCls

        AnimatorCls()
        max_workers = min(3, max(1, (os.cpu_count() or 2) // 2), total_sc)
        done_lock = threading.Lock()
        scene_progress = [0.0] * total_sc
        ordered_clips: dict[int, Path] = {}

        def _render_one(pos: int, sc_item: dict[str, Any]) -> tuple[int, Path]:
            if cancel_token:
                cancel_token.check()
            idx = sc_item["scene_index"]
            audio_p = Path(sc_item["audio_path"])
            clip_out = project_dir / f"b6_scene_{idx:02d}.mp4"
            srt_p = Path(sc_item["srt_path"]) if sc_item.get("srt_path") else None
            sfx_file = self.match_sfx_from_library(sc_item.get("sfx_hint", "pop"))

            if sc_item.get("video_clip_path") and Path(sc_item["video_clip_path"]).is_file():
                MediaService.fit_video_clip_to_audio(
                    Path(sc_item["video_clip_path"]), audio_p, clip_out, aspect_ratio, resolution, srt_p, cancel_token
                )
            else:
                anim = AnimatorCls()

                def _on_frac(frac: float) -> None:
                    if not progress_cb:
                        return
                    with done_lock:
                        scene_progress[pos] = frac
                        overall = sum(scene_progress) / total_sc
                    progress_cb(overall, f"Đang dựng song song B6 ({max_workers} luồng) · {int(overall * 100)}%...")

                anim.render_animated_scene_mp4(
                    audio_path=audio_p,
                    output_mp4=clip_out,
                    aspect_ratio=aspect_ratio,
                    scene_index=idx,
                    srt_path=srt_p,
                    sfx_path=sfx_file,
                    cancel_token=cancel_token,
                    progress_cb=_on_frac,
                )
            with done_lock:
                scene_progress[pos] = 1.0
                if progress_cb:
                    overall = sum(scene_progress) / total_sc
                    progress_cb(overall, f"Đã xong cảnh {idx}/{total_sc} (tổng {int(overall * 100)}%)")
            return idx, clip_out

        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = [pool.submit(_render_one, pos, sc) for pos, sc in enumerate(scenes)]
            for fut in concurrent.futures.as_completed(futures):
                s_idx, clip_path = fut.result()
                ordered_clips[s_idx] = clip_path

        scene_clips = [ordered_clips[sc["scene_index"]] for sc in scenes]

        # Persist B6 story.json & captions.json into the Node.js B6 workspace
        (b6_dir / "story.json").write_text(
            json.dumps(
                {
                    "language": "vi",
                    "narration": "\n".join(s["narration"] for s in scenes),
                    "beats": beats,
                    "sfx_matches": sfx_matches,
                    "status": "authored_by_studio",
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        (b6_dir / "captions.json").write_text(
            json.dumps(captions_data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        bgm_path = self.pick_default_bgm()
        MediaService.concat_scenes_with_bgm(
            scene_clips,
            output_mp4,
            bgm_path=bgm_path,
            bgm_volume_percent=bgm_volume_percent,
            cancel_token=cancel_token,
        )
        return {
            "output_mp4": str(output_mp4),
            "b6_workspace": str(b6_dir),
            "sfx_matched_count": len(sfx_matches),
            "bgm_used": str(bgm_path) if bgm_path else "",
        }
