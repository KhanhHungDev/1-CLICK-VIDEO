"""StudioController — orchestrates UI actions, background workers, timeouts, Stop & stale-response guard."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

from app.config import EXPORTS_DIR, PROJECTS_DIR
from app.core.database import Database
from app.core.logger import get_logger
from app.services.ai_client import GeminiClient, OpenAIClient
from app.services.b6_engine import B6StickmanEngine
from app.services.media_service import MediaService
from app.services.remotion_engine import Remotion3DEngine
from app.services.research_service import ResearchService
from app.services.subtitle_service import SubtitleService, write_srt
from app.services.task_runner import AITaskError, CancelToken, TaskCancelledError
from app.services.tts_service import TTSService, compute_narration_hash
from app.ui.state import StudioState

logger = get_logger("controller")


class StudioController(QObject):
    """Connects StudioMainWindow to all backend services with strict stale-response protection."""

    _ui_call = Signal(object)  # Safely marshal callbacks onto Qt main thread

    def __init__(self, db: Database, state: StudioState) -> None:
        super().__init__()
        self.db = db
        self.state = state
        self.window = None

        self.tts = TTSService(db)
        self.subtitles = SubtitleService()
        self.media = MediaService()
        self.research = ResearchService()
        self.b6 = B6StickmanEngine()
        self.remotion = Remotion3DEngine()

        # Generation counters prevent late/stale responses from overwriting project data after Stop
        self._ai_gen = 0
        self._sample_gen = 0
        self._render_gen = 0
        self._queue_gen = 0

        self._ai_token: CancelToken | None = None
        self._sample_token: CancelToken | None = None
        self._render_token: CancelToken | None = None
        self._queue_token: CancelToken | None = None
        self._queue_paused = False
        self._queue_running = False

        self._ui_call.connect(self._exec_on_ui)

    def _exec_on_ui(self, fn) -> None:
        try:
            fn()
        except Exception as exc:
            logger.exception("Lỗi cập nhật giao diện: %s", exc)

    def _post_ui(self, fn) -> None:
        self._ui_call.emit(fn)

    @staticmethod
    def _fmt_duration(seconds: float) -> str:
        s = max(0, int(round(seconds)))
        m, sec = divmod(s, 60)
        return f"{m}p {sec:02d}s" if m > 0 else f"{sec}s"

    def _emit_progress(self, start_ts: float, fraction: float, stage_text: str) -> None:
        frac = max(0.0, min(1.0, float(fraction)))
        pct = int(round(frac * 100))
        elapsed = max(0.1, time.monotonic() - start_ts)
        if frac >= 0.03:
            remaining = elapsed * (1.0 - frac) / frac
            eta_txt = f"Đã chạy: {self._fmt_duration(elapsed)} · Dự tính còn lại: ~{self._fmt_duration(remaining)}"
        else:
            eta_txt = f"Đã chạy: {self._fmt_duration(elapsed)} · Đang ước tính..."
        self._post_ui(lambda p=pct, st=stage_text, et=eta_txt: self.state.progress_updated.emit(p, st, et))

    def _finish_progress(self) -> None:
        self._post_ui(self.state.progress_finished.emit)

    def bind_window(self, window) -> None:
        self.window = window

        # Global voice preview (works even while AI is generating!)
        self.state.preview_voice_requested.connect(self._on_preview_voice)

        # ShortStudioView (Tab 2: Duyệt mẫu & Khóa giọng)
        sv = window.short_view
        sv.generate_script_requested.connect(self._on_generate_script)
        sv.rewrite_scene_requested.connect(self._on_rewrite_scene)
        sv.generate_visuals_requested.connect(self._on_generate_visuals)
        sv.render_sample_requested.connect(self._on_render_sample)
        sv.stop_ai_requested.connect(self.stop_ai_tasks)
        sv.stop_sample_requested.connect(self.stop_sample_tasks)

        # ExportView (Tab 3: Xuất video & Safe Zone)
        ev = window.export_view
        ev.render_full_requested.connect(self._on_render_full)
        ev.stop_render_requested.connect(self.stop_render_tasks)
        ev.inspect_mp4_requested.connect(lambda pid: self._on_inspect_scene_mp4(pid, 0))
        ev.export_thumbnail_requested.connect(lambda pid, txt: self._on_export_thumbnail(pid, 0, txt))
        ev.generate_meta_requested.connect(self._on_generate_meta)
        ev.export_txt_requested.connect(self._on_export_txt)

        # BatchView (Tab 1) & Sidebar Pause
        bv = window.batch_view
        bv.start_queue_requested.connect(self._on_start_queue)
        bv.stop_queue_requested.connect(self._on_stop_queue)
        bv.retry_failed_requested.connect(self._on_retry_failed)
        bv.retry_single_job_requested.connect(self._on_retry_single_job)
        bv.delete_single_job_requested.connect(self._on_delete_single_job)
        window.pause_queue_requested.connect(self._on_pause_queue)

        # ResearchView (Tab 4)
        rv = window.research_view
        rv.analyze_url_requested.connect(self._on_analyze_url)
        rv.auto_edit_video_requested.connect(self._on_auto_edit_video)

        # PostProdView (Tab 5: Hậu kỳ nhanh & Thư viện)
        window.postprod_view.quick_merge_requested.connect(self._on_quick_post_merge)

        # SettingsView (Tab 7: Test Gemini)
        window.settings_view.test_gemini_requested.connect(self._on_test_gemini_from_settings)

        # Auto-fetch real models from saved Gemini API key on startup (background thread)
        saved_gkey = self.db.get_secret("gemini_api_key")
        if saved_gkey:
            self._on_test_gemini_from_settings(saved_gkey)

    # ── Top Bar Model Fetchers ─────────────────────────────────────────────
    def fetch_gemini_models(self, api_key: str) -> list[str]:
        return GeminiClient.list_models(api_key)

    def fetch_openai_models(self, api_key: str) -> list[str]:
        return OpenAIClient.list_models(api_key)

    # ── Instant Stop Controls (Block Stale Responses) ──────────────────────
    def stop_ai_tasks(self) -> None:
        self._ai_gen += 1
        if self._ai_token:
            self._ai_token.cancel()
        logger.info("Người dùng đã bấm Dừng tác vụ AI (chặn mọi phản hồi đến muộn).")
        self.state.status_message.emit("warn", "Đã dừng tác vụ AI. Mọi phản hồi cũ đến muộn sẽ bị bỏ qua.")

    def stop_sample_tasks(self) -> None:
        self._sample_gen += 1
        if self._sample_token:
            self._sample_token.cancel()
        logger.info("Người dùng đã bấm Dừng dựng mẫu.")
        self.state.status_message.emit("warn", "Đã dừng dựng cảnh mẫu.")

    def stop_render_tasks(self) -> None:
        self._render_gen += 1
        if self._render_token:
            self._render_token.cancel()
        logger.info("Người dùng đã bấm Dừng dựng video toàn bộ.")
        self.state.status_message.emit("warn", "Đã dừng quá trình dựng video.")

    def _new_ai_token(self) -> CancelToken:
        self._ai_gen += 1
        if self._ai_token:
            self._ai_token.cancel()
        self._ai_token = CancelToken(self._ai_gen)
        return self._ai_token

    def _is_stale_ai(self, token: CancelToken) -> bool:
        return token.is_cancelled or token.generation_id != self._ai_gen

    # ── Voice Preview (Independent Thread — works while AI runs!) ──────────
    def _on_preview_voice(self, provider: str, voice_id: str, speed: float, sample_text: str) -> None:
        def _worker() -> None:
            try:
                self._post_ui(lambda: self.state.status_message.emit("info", f"Đang tạo giọng nghe thử ({voice_id}, {speed:.2f}x)..."))
                self.tts.preview_voice(provider, voice_id, speed, sample_text)
                self._post_ui(lambda: self.state.status_message.emit("info", "Đang phát giọng đọc thử..."))
            except Exception as exc:
                logger.error("Lỗi nghe thử giọng đọc: %s", exc)
                self._post_ui(lambda e=str(exc): self.state.status_message.emit("error", f"Lỗi nghe thử giọng: {e}"))

        threading.Thread(target=_worker, daemon=True).start()

    # ── Script Generation ──────────────────────────────────────────────────
    def _on_generate_script(self, project_id: int) -> None:
        token = self._new_ai_token()

        def _worker() -> None:
            try:
                proj = self.db.get_project(project_id)
                if not proj:
                    return
                api_key = self.db.get_secret("gemini_api_key")
                model = self.state.gemini_text_model
                self._post_ui(lambda: self.state.status_message.emit("info", f"Đang viết kịch bản bằng {model}..."))
                client = GeminiClient(api_key)
                scenes = client.generate_script(
                    prompt=proj["prompt"],
                    style_id=proj["style_id"],
                    duration=proj["target_duration"],
                    aspect_ratio=proj["aspect_ratio"],
                    model=model,
                    cancel_token=token,
                )
                if self._is_stale_ai(token):
                    logger.info("Bỏ qua kết quả kịch bản đến muộn (stale response).")
                    return

                self.db.replace_scenes(project_id, scenes)
                self.db.update_project(project_id, status="script_ready", error_message="")
                logger.info("Đã tạo xong %d phân cảnh cho dự án #%d.", len(scenes), project_id)
                self._post_ui(
                    lambda: (
                        self.window.short_view.refresh_scenes(),
                        self.state.status_message.emit("info", f"Đã viết xong {len(scenes)} phân cảnh."),
                    )
                )
            except TaskCancelledError:
                pass
            except Exception as exc:
                if self._is_stale_ai(token):
                    return
                msg = str(exc)
                logger.error("Lỗi viết kịch bản dự án #%d: %s", project_id, msg)
                self.db.update_project(project_id, error_message=msg)
                self._post_ui(
                    lambda m=msg: (
                        self.window.short_view.show_error(m),
                        self.state.status_message.emit("error", m),
                    )
                )

        threading.Thread(target=_worker, daemon=True).start()

    # ── Rewrite Single Scene Narration ─────────────────────────────────────
    def _on_rewrite_scene(self, project_id: int, scene_id: int, instruction: str) -> None:
        token = self._new_ai_token()

        def _worker() -> None:
            try:
                scenes = self.db.list_scenes(project_id)
                target = next((s for s in scenes if s["id"] == scene_id), None)
                if not target:
                    return
                api_key = self.db.get_secret("gemini_api_key")
                model = self.state.gemini_text_model
                self._post_ui(lambda: self.state.status_message.emit("info", f"Đang viết lại lời cảnh {target['scene_index']}..."))
                client = GeminiClient(api_key)
                new_text = client.rewrite_scene(target["narration"], instruction, model, cancel_token=token)
                if self._is_stale_ai(token):
                    return
                self.db.update_scene(scene_id, narration=new_text)
                self._post_ui(
                    lambda: (
                        self.window.short_view.refresh_scenes(),
                        self.state.status_message.emit("info", f"Đã cập nhật lời thoại cảnh {target['scene_index']}."),
                    )
                )
            except TaskCancelledError:
                pass
            except Exception as exc:
                if self._is_stale_ai(token):
                    return
                msg = str(exc)
                logger.error("Lỗi viết lại lời cảnh #%d: %s", scene_id, msg)
                self._post_ui(
                    lambda m=msg: (
                        self.window.short_view.show_error(m),
                        self.state.status_message.emit("error", m),
                    )
                )

        threading.Thread(target=_worker, daemon=True).start()

    def _get_b6_style_references(self) -> list[str]:
        """Return official B6 Sample 1 reference images (character + extracted frames from eiffel-portrait-v44.mp4)."""
        from app.config import CACHE_DIR, get_runtime_env, resolve_binary
        import subprocess, sys

        refs: list[str] = []
        ref_dir = self.b6.skill_root / "assets" / "b6" / "reference"
        char_ref = ref_dir / "approved-character-v21b.png"
        if char_ref.is_file():
            refs.append(str(char_ref))

        out_dir = CACHE_DIR / "b6_style_refs"
        out_dir.mkdir(parents=True, exist_ok=True)
        f_char = out_dir / "b6_sample1_char.jpg"
        f_world = out_dir / "b6_sample1_world.jpg"
        ref_mp4 = ref_dir / "eiffel-portrait-v44.mp4"
        ff = resolve_binary("ffmpeg")
        if ff and ref_mp4.is_file():
            creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            for out_f, ts in ((f_char, "0.8"), (f_world, "6.5")):
                if not out_f.is_file():
                    try:
                        subprocess.run(
                            [ff, "-y", "-ss", ts, "-i", str(ref_mp4), "-frames:v", "1", "-q:v", "2", str(out_f)],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            env=get_runtime_env(),
                            creationflags=creation,
                            timeout=20,
                        )
                    except Exception:
                        pass
        for f in (f_char, f_world):
            if f.is_file():
                refs.append(str(f))
        return refs

    # ── Visuals & Hybrid Veo Hook Generation (Max 4 min/image, live strip) ─
    def _on_generate_visuals(self, project_id: int) -> None:
        token = self._new_ai_token()

        def _worker() -> None:
            try:
                proj = self.db.get_project(project_id)
                scenes = self.db.list_scenes(project_id)
                if not proj or not scenes:
                    self._post_ui(lambda: self.state.status_message.emit("warn", "Chưa có kịch bản để tạo hình."))
                    return

                proj_dir = PROJECTS_DIR / f"project_{project_id}"
                proj_dir.mkdir(parents=True, exist_ok=True)

                # Phương án A (0đ tiền thật): Với chế độ Remotion 3D, B6 hoặc RicksClips 3D cục bộ
                if proj["style_id"] in ("ricks_remotion_3d", "b6_meme_story", "ricks_3d_cinematic"):
                    if proj["style_id"] == "ricks_remotion_3d":
                        for sc in scenes:
                            token.check()
                            idx = sc["scene_index"]
                            img_path = proj_dir / f"scene_{idx:02d}.png"
                            self._post_ui(
                                lambda i=idx, tot=len(scenes): self.state.status_message.emit(
                                    "info", f"Đang dựng ảnh phác 3D Remotion cảnh {i}/{tot}..."
                                )
                            )
                            self.remotion.render_preview_still(
                                proj_dir, sc, img_path, aspect_ratio=proj["aspect_ratio"], cancel_token=token
                            )
                            if self._is_stale_ai(token):
                                return
                            self.db.update_scene(sc["id"], image_path=str(img_path), status="remotion_stage_ready")
                            self._post_ui(
                                lambda p=project_id: (
                                    self.window.short_view.refresh_scenes(),
                                    self.window.batch_view.refresh_scene_strip(p),
                                )
                            )
                        self._post_ui(
                            lambda: self.state.status_message.emit(
                                "info", "Đã dựng xong ảnh phác Remotion 3D! Bấm 'Dựng 1 cảnh mẫu' để xem chuyển động."
                            )
                        )
                        return

                    if proj["style_id"] == "ricks_3d_cinematic":
                        from app.services.ricks_animator import RicksCinematicAnimator

                        animator = RicksCinematicAnimator()
                        label = "RicksClips 3D"
                    else:
                        from app.services.b6_animator import B6LocalAnimator

                        animator = B6LocalAnimator()
                        label = "B6"

                    for sc in scenes:
                        token.check()
                        idx = sc["scene_index"]
                        img_path = proj_dir / f"scene_{idx:02d}.png"
                        self._post_ui(
                            lambda i=idx, tot=len(scenes), lb=label: self.state.status_message.emit(
                                "info", f"Đang dựng sân khấu {lb} cục bộ (0đ) cảnh {i}/{tot}..."
                            )
                        )
                        animator.render_preview_image(img_path, aspect_ratio=proj["aspect_ratio"], scene_index=idx)
                        if self._is_stale_ai(token):
                            return
                        self.db.update_scene(sc["id"], image_path=str(img_path), status="b6_stage_ready")
                        self._post_ui(
                            lambda p=project_id: (
                                self.window.short_view.refresh_scenes(),
                                self.window.batch_view.refresh_scene_strip(p),
                            )
                        )
                    self._post_ui(
                        lambda lb=label: self.state.status_message.emit(
                            "info", f"Đã dựng xong toàn bộ sân khấu {lb} cục bộ (0đ)! Bấm 'Dựng 1 cảnh mẫu' để xem chuyển động."
                        )
                    )
                    return

                api_key = self.db.get_secret("gemini_api_key")
                client = GeminiClient(api_key)
                refs = [
                    p
                    for p in (
                        proj.get("ref_character_path", ""),
                        proj.get("ref_product_path", ""),
                        proj.get("ref_background_path", ""),
                    )
                    if p and Path(p).is_file()
                ]

                use_veo = self.db.get_setting("use_veo_for_hook", "true").lower() == "true"

                for sc in scenes:
                    token.check()
                    idx = sc["scene_index"]
                    img_path = proj_dir / f"scene_{idx:02d}.png"
                    self._post_ui(
                        lambda i=idx, tot=len(scenes): self.state.status_message.emit(
                            "info", f"Đang tạo hình chuẩn B6 cảnh {i}/{tot} ({self.state.gemini_image_model})..."
                        )
                    )
                    client.generate_image(
                        visual_prompt=sc["visual_prompt"] or sc["narration"],
                        output_path=img_path,
                        model=self.state.gemini_image_model,
                        ref_paths=refs,
                        aspect_ratio=proj["aspect_ratio"],
                        style_id=proj["style_id"],
                        cancel_token=token,
                    )
                    if self._is_stale_ai(token):
                        return

                    updates: dict[str, Any] = {"image_path": str(img_path), "status": "image_ready"}

                    # Hybrid strategy: Gemini Veo for opening hook scenes
                    if sc.get("is_hook") and use_veo and proj["style_id"] != "b6_meme_story":
                        veo_out = proj_dir / f"hook_{idx:02d}.mp4"
                        try:
                            self._post_ui(lambda i=idx: self.state.status_message.emit("info", f"Đang tạo video Hook Veo cảnh {i}..."))
                            client.generate_veo_hook(
                                visual_prompt=sc["visual_prompt"],
                                output_path=veo_out,
                                model=self.state.gemini_veo_model,
                                aspect_ratio=proj["aspect_ratio"],
                                cancel_token=token,
                            )
                            updates["video_clip_path"] = str(veo_out)
                            updates["status"] = "veo_hook_ready"
                        except Exception as veo_exc:
                            logger.warning("Veo Hook cảnh %d không thành công (%s), dùng ảnh + Ken Burns.", idx, veo_exc)

                    self.db.update_scene(sc["id"], **updates)
                    # Live update completed strip on both BatchView & ShortStudioView as soon as each image saves!
                    self._post_ui(
                        lambda p=project_id: (
                            self.window.short_view.refresh_scenes(),
                            self.window.batch_view.refresh_scene_strip(p),
                        )
                    )

                self._post_ui(lambda: self.state.status_message.emit("info", "Đã tạo xong hình ảnh cho toàn bộ kịch bản!"))
            except TaskCancelledError:
                pass
            except Exception as exc:
                if self._is_stale_ai(token):
                    return
                msg = str(exc)
                logger.error("Lỗi tạo hình dự án #%d: %s", project_id, msg)
                # Keep approved narration intact and return user to script view with exact model + cause
                self._post_ui(
                    lambda m=msg: (
                        self.window.short_view.show_error(
                            f"{m}\n(Lời thoại đã duyệt được giữ nguyên — bạn có thể đổi model hoặc thử lại.)"
                        ),
                        self.state.status_message.emit("error", m),
                    )
                )

        threading.Thread(target=_worker, daemon=True).start()

    # ── Ensure TTS + Subtitles (respects Voice Locking!) ───────────────────
    def _ensure_scene_audio_and_srt(self, proj: dict[str, Any], sc: dict[str, Any], proj_dir: Path) -> dict[str, Any]:
        idx = sc["scene_index"]
        provider = self.state.tts_provider
        voice_id = self.state.tts_voice
        speed = self.state.tts_speed
        text = sc["narration"].strip()
        new_hash = compute_narration_hash(provider, voice_id, speed, text)

        audio_path = Path(sc["audio_path"]) if sc.get("audio_path") else (proj_dir / f"scene_{idx:02d}.wav")
        srt_path = Path(sc["srt_path"]) if sc.get("srt_path") else (proj_dir / f"scene_{idx:02d}.srt")

        # Voice Lock reuse: if voice is locked and narration text hasn't changed, reuse existing audio!
        reuse_audio = (
            bool(proj.get("voice_locked"))
            and audio_path.is_file()
            and sc.get("audio_text_hash", "")
            and sc.get("audio_text_hash", "").endswith(new_hash[-12:])
        ) or (audio_path.is_file() and sc.get("audio_text_hash") == new_hash)

        if not reuse_audio:
            audio_path = proj_dir / f"scene_{idx:02d}.wav"
            self.tts.synthesize(
                text,
                audio_path,
                provider=provider,
                voice_id=voice_id,
                speed=speed,
                allow_fallback=not self.state.tts_strict_no_fallback,
            )

        duration = self.media.probe_duration(audio_path)
        wpc = self.state.subtitle_words_per_chunk if proj.get("style_id") == "ricks_remotion_3d" else 5
        if not srt_path.is_file() or not reuse_audio:
            srt_path = proj_dir / f"scene_{idx:02d}.srt"
            self.subtitles.transcribe_or_align(
                audio_path, text, duration, srt_path, language="vi", words_per_chunk=wpc
            )

        self.db.update_scene(
            sc["id"],
            audio_path=str(audio_path),
            audio_text_hash=new_hash,
            audio_duration=duration,
            srt_path=str(srt_path),
        )
        sc = dict(sc)
        sc.update(
            {
                "audio_path": str(audio_path),
                "audio_text_hash": new_hash,
                "audio_duration": duration,
                "srt_path": str(srt_path),
            }
        )
        return sc

    # ── Render 1-Scene Sample (with Audio + SRT + 3-Frame Safe Zone) ───────
    def _on_render_sample(self, project_id: int, scene_id: int) -> None:
        self._sample_gen += 1
        if self._sample_token:
            self._sample_token.cancel()
        token = CancelToken(self._sample_gen)
        self._sample_token = token

        def _worker() -> None:
            try:
                proj = self.db.get_project(project_id)
                scenes = self.db.list_scenes(project_id)
                sc = next((s for s in scenes if s["id"] == scene_id), None)
                if not proj or not sc:
                    return

                proj_dir = PROJECTS_DIR / f"project_{project_id}"
                proj_dir.mkdir(parents=True, exist_ok=True)
                self._post_ui(lambda: self.state.status_message.emit("info", f"Đang dựng thử cảnh mẫu {sc['scene_index']}..."))

                sc = self._ensure_scene_audio_and_srt(proj, sc, proj_dir)
                token.check()

                sample_mp4 = proj_dir / f"sample_scene_{sc['scene_index']:02d}.mp4"
                if proj["style_id"] == "ricks_remotion_3d":
                    img_p = proj_dir / f"scene_{sc['scene_index']:02d}.png"
                    if not img_p.is_file():
                        self.remotion.render_preview_still(
                            proj_dir, sc, img_p, aspect_ratio=proj["aspect_ratio"], cancel_token=token
                        )
                        self.db.update_scene(sc["id"], image_path=str(img_p))
                    bgm_vol = int(self.db.get_setting("bgm_volume_percent", "14"))
                    self.remotion.render_vietnamese_story_3d(
                        project_dir=proj_dir,
                        aspect_ratio=proj["aspect_ratio"],
                        scenes=[sc],
                        output_mp4=sample_mp4,
                        bgm_volume_percent=bgm_vol,
                        words_per_chunk=self.state.subtitle_words_per_chunk,
                        subtitle_service=self.subtitles,
                        cancel_token=token,
                        tag=f"p{project_id}_s{sc['scene_index']}",
                    )
                elif proj["style_id"] in ("b6_meme_story", "ricks_3d_cinematic"):
                    if proj["style_id"] == "ricks_3d_cinematic":
                        from app.services.ricks_animator import RicksCinematicAnimator

                        animator = RicksCinematicAnimator()
                    else:
                        from app.services.b6_animator import B6LocalAnimator

                        animator = B6LocalAnimator()
                    img_p = proj_dir / f"scene_{sc['scene_index']:02d}.png"
                    animator.render_preview_image(img_p, aspect_ratio=proj["aspect_ratio"], scene_index=sc["scene_index"])
                    self.db.update_scene(sc["id"], image_path=str(img_p))
                    sfx_file = self.b6.match_sfx_from_library(sc.get("sfx_hint", "pop"))
                    mv = int(self.db.get_setting("subtitle_margin_v_9_16", "115"))
                    animator.render_animated_scene_mp4(
                        audio_path=Path(sc["audio_path"]),
                        output_mp4=sample_mp4,
                        aspect_ratio=proj["aspect_ratio"],
                        scene_index=sc["scene_index"],
                        srt_path=Path(sc["srt_path"]),
                        sfx_path=sfx_file,
                        margin_v_9_16=mv,
                        cancel_token=token,
                    )
                else:
                    img_p = Path(sc["image_path"]) if sc.get("image_path") and Path(sc["image_path"]).is_file() else None
                    if img_p is None:
                        img_p = proj_dir / f"scene_{sc['scene_index']:02d}.png"
                        self.media.create_placeholder_scene_image(
                            sc["narration"], img_p, proj["aspect_ratio"], scene_index=sc["scene_index"]
                        )
                        self.db.update_scene(sc["id"], image_path=str(img_p), status="image_ready")
                    self.media.render_ken_burns_scene(
                        img_p,
                        Path(sc["audio_path"]),
                        sample_mp4,
                        aspect_ratio=proj["aspect_ratio"],
                        resolution=proj["resolution"],
                        srt_path=Path(sc["srt_path"]),
                        cancel_token=token,
                    )
                if token.is_cancelled or token.generation_id != self._sample_gen:
                    return

                self.db.update_scene(sc["id"], sample_mp4_path=str(sample_mp4), status="sample_ready")
                f1, f2, f3 = self.media.extract_three_frames(sample_mp4, proj_dir / "inspect_frames")
                warnings = self.subtitles.check_safe_zone_warnings(Path(sc["srt_path"]), proj["aspect_ratio"])

                self._post_ui(
                    lambda: (
                        self.window.short_view.refresh_scenes(),
                        self.window.export_view.safe_zone_widget.set_frames(
                            str(f1), str(f2), str(f3), proj["aspect_ratio"], warnings
                        ),
                        self.state.status_message.emit("info", f"Đã dựng xong cảnh mẫu: {sample_mp4.name}"),
                    )
                )
            except TaskCancelledError:
                pass
            except Exception as exc:
                logger.error("Lỗi dựng cảnh mẫu: %s", exc)
                self._post_ui(lambda m=str(exc): self.state.status_message.emit("error", f"Lỗi dựng mẫu: {m}"))

        threading.Thread(target=_worker, daemon=True).start()

    # ── Render Full Video (B6 Engine or Hybrid FFmpeg) ─────────────────────
    def _on_render_full(self, project_id: int) -> None:
        self._render_gen += 1
        if self._render_token:
            self._render_token.cancel()
        token = CancelToken(self._render_gen)
        self._render_token = token

        def _worker() -> None:
            try:
                out_mp4, out_srt = self._render_project_sync(project_id, token)
                if token.is_cancelled or token.generation_id != self._render_gen:
                    return
                proj = self.db.get_project(project_id)
                proj_dir = PROJECTS_DIR / f"project_{project_id}"
                f1, f2, f3 = self.media.extract_three_frames(out_mp4, proj_dir / "inspect_frames")
                warnings = self.subtitles.check_safe_zone_warnings(out_srt, proj["aspect_ratio"])

                self._post_ui(
                    lambda: (
                        self.window.export_view.load_project(project_id),
                        self.window.export_view.safe_zone_widget.set_frames(
                            str(f1), str(f2), str(f3), proj["aspect_ratio"], warnings
                        ),
                        self.window.postprod_view.video_lib.refresh(),
                        self.state.status_message.emit("info", f"Xuất video thành công: {out_mp4}"),
                    )
                )
            except TaskCancelledError:
                pass
            except Exception as exc:
                logger.error("Lỗi dựng toàn bộ video #%d: %s", project_id, exc)
                self._post_ui(lambda m=str(exc): self.state.status_message.emit("error", f"Lỗi dựng video: {m}"))
            finally:
                self._finish_progress()

        threading.Thread(target=_worker, daemon=True).start()

    def _render_project_sync(self, project_id: int, token: CancelToken) -> tuple[Path, Path]:
        start_ts = time.monotonic()
        proj = self.db.get_project(project_id)
        scenes = self.db.list_scenes(project_id)
        if not proj or not scenes:
            raise ValueError("Dự án chưa có kịch bản phân cảnh.")

        proj_dir = PROJECTS_DIR / f"project_{project_id}"
        proj_dir.mkdir(parents=True, exist_ok=True)
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

        prepared_scenes: list[dict[str, Any]] = []
        full_srt_segments: list[dict[str, Any]] = []
        offset = 0.0
        total_sc = max(1, len(scenes))

        logger.info("Bắt đầu xuất video dự án #%d (%d cảnh, phong cách %s).", project_id, total_sc, proj["style_id"])
        self._emit_progress(start_ts, 0.02, f"Khởi tạo giọng đọc & phụ đề (0/{total_sc} cảnh)...")

        for idx_pos, sc in enumerate(scenes):
            token.check()
            s_num = sc["scene_index"]
            msg = f"Đang tổng hợp giọng đọc & phụ đề cảnh {s_num}/{total_sc}..."
            logger.info(msg)
            self._emit_progress(start_ts, 0.03 + 0.37 * (idx_pos / total_sc), msg)
            self._post_ui(lambda m=msg: self.state.status_message.emit("info", m))
            sc = self._ensure_scene_audio_and_srt(proj, sc, proj_dir)
            dur = float(sc["audio_duration"])
            full_srt_segments.append({"start": offset, "end": offset + dur, "text": sc["narration"]})
            offset += dur
            prepared_scenes.append(sc)
            self._emit_progress(start_ts, 0.03 + 0.37 * ((idx_pos + 1) / total_sc), f"Xong giọng & phụ đề cảnh {s_num}/{total_sc}")

        out_mp4 = EXPORTS_DIR / f"project_{project_id}_{proj['style_id']}.mp4"
        out_srt = EXPORTS_DIR / f"project_{project_id}_{proj['style_id']}.srt"
        write_srt(full_srt_segments, out_srt)

        bgm_vol = int(self.db.get_setting("bgm_volume_percent", "14"))
        if proj["style_id"] == "ricks_remotion_3d":
            logger.info("Bắt đầu dựng video Remotion + Three.js 3D dự án #%d...", project_id)
            self._post_ui(
                lambda: self.state.status_message.emit(
                    "info", "Đang dựng cảnh 3D Remotion + DynamicStickman2D (1080p 30fps)..."
                )
            )
            self.remotion.render_vietnamese_story_3d(
                project_dir=proj_dir,
                aspect_ratio=proj["aspect_ratio"],
                scenes=prepared_scenes,
                output_mp4=out_mp4,
                bgm_volume_percent=bgm_vol,
                words_per_chunk=self.state.subtitle_words_per_chunk,
                subtitle_service=self.subtitles,
                cancel_token=token,
                progress_cb=lambda frac, label_txt: self._emit_progress(start_ts, 0.40 + 0.56 * frac, label_txt),
                tag=f"p{project_id}",
            )
            self._emit_progress(start_ts, 0.98, "Đang hoàn thiện MP4 & trích 3 khung kiểm tra Safe Zone...")
        elif proj["style_id"] in ("b6_meme_story", "ricks_3d_cinematic"):
            label = "RicksClips 3D" if proj["style_id"] == "ricks_3d_cinematic" else "B6"
            logger.info("Bắt đầu dựng hoạt hình %s 24fps + 774 SFX/BGM cho dự án #%d...", label, project_id)
            self._post_ui(lambda lb=label: self.state.status_message.emit("info", f"Đang dựng hoạt hình {lb} (24fps + 774 SFX/BGM)..."))
            self.b6.sync_vietnamese_story_and_render(
                project_dir=proj_dir,
                aspect_ratio=proj["aspect_ratio"],
                resolution=proj["resolution"],
                scenes=prepared_scenes,
                output_mp4=out_mp4,
                bgm_volume_percent=bgm_vol,
                style_id=proj["style_id"],
                cancel_token=token,
                progress_cb=lambda frac, label_txt: self._emit_progress(start_ts, 0.40 + 0.54 * frac, label_txt),
            )
            self._emit_progress(start_ts, 0.98, "Đang hoàn thiện MP4 & trích 3 khung kiểm tra Safe Zone...")
        else:
            clips: list[Path] = []
            for idx_pos, sc in enumerate(prepared_scenes):
                token.check()
                idx = sc["scene_index"]
                self._emit_progress(start_ts, 0.40 + 0.48 * (idx_pos / total_sc), f"Đang dựng cảnh {idx}/{total_sc}...")
                clip_out = proj_dir / f"render_scene_{idx:02d}.mp4"
                srt_p = Path(sc["srt_path"])
                if sc.get("video_clip_path") and Path(sc["video_clip_path"]).is_file():
                    self.media.fit_video_clip_to_audio(
                        Path(sc["video_clip_path"]), Path(sc["audio_path"]), clip_out,
                        proj["aspect_ratio"], proj["resolution"], srt_p, token
                    )
                else:
                    img_p = Path(sc["image_path"]) if sc.get("image_path") and Path(sc["image_path"]).is_file() else None
                    if img_p is None:
                        img_p = proj_dir / f"scene_{idx:02d}.png"
                        self.media.create_placeholder_scene_image(sc["narration"], img_p, proj["aspect_ratio"])
                    self.media.render_ken_burns_scene(
                        img_p, Path(sc["audio_path"]), clip_out,
                        proj["aspect_ratio"], proj["resolution"], srt_p, token
                    )
                clips.append(clip_out)
            self._emit_progress(start_ts, 0.90, "Đang ghép các cảnh + trộn nhạc nền Auto-Ducking...")
            self.media.concat_scenes_with_bgm(
                clips, out_mp4, bgm_path=self.b6.pick_default_bgm(), bgm_volume_percent=bgm_vol, cancel_token=token
            )

        self._emit_progress(start_ts, 1.0, f"Hoàn tất xuất video: {out_mp4.name}")
        logger.info("Xuất video thành công: %s", out_mp4)
        self.db.update_project(project_id, status="exported", output_mp4_path=str(out_mp4), output_srt_path=str(out_srt))
        self.db.add_asset("video", out_mp4.name, str(out_mp4))
        return out_mp4, out_srt

    # ── Inspect 3 Frames / Export Thumbnail JPG / Publish Meta TXT ─────────
    def _on_inspect_scene_mp4(self, project_id: int, scene_id: int) -> None:
        proj = self.db.get_project(project_id)
        if not proj:
            return
        scenes = self.db.list_scenes(project_id)
        sc = next((s for s in scenes if s["id"] == scene_id), None)
        mp4_str = (sc.get("sample_mp4_path") if sc else "") or proj.get("output_mp4_path", "")
        srt_str = (sc.get("srt_path") if sc else "") or proj.get("output_srt_path", "")
        if not mp4_str or not Path(mp4_str).is_file():
            self.state.status_message.emit("warn", "Chưa có MP4 cho cảnh hoặc dự án này. Hãy dựng thử hoặc dựng toàn bộ trước.")
            return
        try:
            f1, f2, f3 = self.media.extract_three_frames(Path(mp4_str), PROJECTS_DIR / f"project_{project_id}" / "inspect_frames")
            warnings = self.subtitles.check_safe_zone_warnings(Path(srt_str) if srt_str else None, proj["aspect_ratio"])
            self.window.export_view.safe_zone_widget.set_frames(str(f1), str(f2), str(f3), proj["aspect_ratio"], warnings)
        except Exception as exc:
            self.state.status_message.emit("error", f"Lỗi trích 3 khung hình: {exc}")

    def _on_export_thumbnail(self, project_id: int, scene_id: int, overlay_text: str) -> None:
        proj = self.db.get_project(project_id)
        scenes = self.db.list_scenes(project_id)
        sc = next((s for s in scenes if s["id"] == scene_id), scenes[0] if scenes else None)
        if not proj or not sc:
            self.state.status_message.emit("warn", "Chưa có cảnh nào để xuất ảnh bìa.")
            return
        img_str = sc.get("image_path", "")
        if not img_str or not Path(img_str).is_file():
            self.state.status_message.emit("warn", "Cảnh đang chọn chưa có ảnh. Hãy tạo hình hoặc dựng mẫu trước.")
            return
        out_jpg = EXPORTS_DIR / f"project_{project_id}_thumbnail.jpg"
        try:
            self.media.create_thumbnail_jpg(Path(img_str), overlay_text or proj["title"], out_jpg)
            self.db.update_project(project_id, thumbnail_path=str(out_jpg))
            self.db.add_asset("image", out_jpg.name, str(out_jpg))
            self.window.postprod_view.image_lib.refresh()
            self.state.status_message.emit("info", f"Đã xuất ảnh bìa JPG: {out_jpg}")
        except Exception as exc:
            self.state.status_message.emit("error", f"Lỗi xuất ảnh bìa: {exc}")

    def _on_generate_meta(self, project_id: int) -> None:
        token = self._new_ai_token()

        def _worker() -> None:
            try:
                proj = self.db.get_project(project_id)
                scenes = self.db.list_scenes(project_id)
                client = GeminiClient(self.db.get_secret("gemini_api_key"))
                meta = client.generate_publish_meta(proj["prompt"], scenes, self.state.gemini_text_model, token)
                if self._is_stale_ai(token):
                    return
                self.db.update_project(project_id, publish_title=meta["title"], publish_description=meta["description"])
                self._post_ui(
                    lambda: (
                        self.window.export_view.pub_title_edit.setText(meta["title"]),
                        self.window.export_view.pub_desc_edit.setPlainText(meta["description"]),
                        self.state.status_message.emit("info", "Đã sinh tiêu đề & mô tả đăng kênh."),
                    )
                )
            except Exception as exc:
                self._post_ui(lambda m=str(exc): self.state.status_message.emit("error", f"Lỗi sinh tiêu đề/mô tả: {m}"))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_export_txt(self, project_id: int, title: str, description: str) -> None:
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        out_txt = EXPORTS_DIR / f"project_{project_id}_dang_kenh.txt"
        content = f"TIÊU ĐỀ:\n{title}\n\nMÔ TẢ:\n{description}\n"
        out_txt.write_text(content, encoding="utf-8")
        self.db.update_project(project_id, publish_title=title, publish_description=description)
        self.state.status_message.emit("info", f"Đã xuất tệp TXT đăng kênh: {out_txt}")

    # ── Research (yt-dlp + auto-editor) ────────────────────────────────────
    def _on_analyze_url(self, url: str, download_media: bool) -> None:
        token = self._new_ai_token()

        def _worker() -> None:
            try:
                self._post_ui(lambda: self.state.status_message.emit("info", "Đang dùng yt-dlp lấy metadata & phụ đề..."))
                res = self.research.fetch_url_info(url, download_media=download_media)
                meta = res["metadata"]
                transcript = res["transcript"]

                report = (
                    f"TIÊU ĐỀ: {meta.get('title', '')}\n"
                    f"KÊNH: {meta.get('uploader', '')} | LƯỢT XEM: {meta.get('view_count', 'N/A')}\n"
                    f"THỜI LƯỢNG: {meta.get('duration', 'N/A')}s\n\n"
                )
                api_key = self.db.get_secret("gemini_api_key")
                if api_key:
                    self._post_ui(lambda: self.state.status_message.emit("info", "Đang phân tích & sinh ý tưởng bằng Gemini..."))
                    client = GeminiClient(api_key)
                    ai_text = client.analyze_channel_and_ideas(meta, transcript, self.state.gemini_text_model, token)
                    report += "=== PHÂN TÍCH & Ý TƯỞNG AI ===\n" + ai_text
                else:
                    report += "=== PHỤ ĐỀ TRÍCH XUẤT (chưa nhập Gemini API Key để phân tích AI) ===\n" + transcript[:3000]

                self.db.save_channel_analysis(url, meta.get("title", ""), meta, transcript, [])
                self._post_ui(
                    lambda r=report: (
                        self.window.research_view.set_result_text(r),
                        self.state.status_message.emit("info", "Hoàn tất phân tích video/kênh đối thủ."),
                    )
                )
            except Exception as exc:
                logger.error("Lỗi phân tích yt-dlp: %s", exc)
                self._post_ui(lambda m=str(exc): self.state.status_message.emit("error", f"Lỗi phân tích: {m}"))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_auto_edit_video(self, input_path: str) -> None:
        def _worker() -> None:
            try:
                self._post_ui(lambda: self.state.status_message.emit("info", "Đang cắt khoảng lặng bằng auto-editor..."))
                out_p = self.research.run_auto_editor(Path(input_path))
                self.db.add_asset("video", out_p.name, str(out_p))
                self._post_ui(
                    lambda p=out_p: (
                        self.window.postprod_view.video_lib.refresh(),
                        self.state.status_message.emit("info", f"auto-editor hoàn tất: {p}"),
                    )
                )
            except Exception as exc:
                logger.error("Lỗi auto-editor: %s", exc)
                self._post_ui(lambda m=str(exc): self.state.status_message.emit("error", f"Lỗi auto-editor: {m}"))

        threading.Thread(target=_worker, daemon=True).start()

    # ── Quick Post-Production Bottom Bar ───────────────────────────────────
    def _on_quick_post_merge(self, payload: dict[str, Any]) -> None:
        vid = payload.get("video_path", "")
        if not vid or not Path(vid).is_file():
            self.state.status_message.emit("warn", "Hậu kỳ nhanh: Vui lòng chọn video đầu vào hợp lệ.")
            return

        def _worker() -> None:
            try:
                self._post_ui(lambda: self.state.status_message.emit("info", "Đang ghép Hậu kỳ nhanh..."))
                voice_wav = None
                if payload.get("voice_text"):
                    voice_wav = EXPORTS_DIR / "_quick_voice.wav"
                    self.tts.synthesize(
                        payload["voice_text"],
                        voice_wav,
                        provider=payload["tts_provider"],
                        voice_id=payload["tts_voice"],
                        speed=float(payload["tts_speed"]),
                    )
                out_mp4 = EXPORTS_DIR / f"{Path(vid).stem}_hau_ky.mp4"
                self.media.quick_post_merge(
                    video_path=Path(vid),
                    output_mp4=out_mp4,
                    voice_wav=voice_wav,
                    bgm_path=Path(payload["bgm_path"]) if payload.get("bgm_path") else None,
                    bgm_volume_percent=int(payload.get("bgm_volume_percent", 18)),
                    srt_path=Path(payload["srt_path"]) if payload.get("srt_path") else None,
                )
                if voice_wav:
                    voice_wav.unlink(missing_ok=True)
                self.db.add_asset("video", out_mp4.name, str(out_mp4))
                self._post_ui(
                    lambda p=out_mp4: (
                        self.window.postprod_view.video_lib.refresh(),
                        self.state.status_message.emit("info", f"Hậu kỳ nhanh hoàn tất: {p}"),
                    )
                )
            except Exception as exc:
                logger.error("Lỗi Hậu kỳ nhanh: %s", exc)
                self._post_ui(lambda m=str(exc): self.state.status_message.emit("error", f"Lỗi Hậu kỳ nhanh: {m}"))

        threading.Thread(target=_worker, daemon=True).start()

    # ── Batch Queue Execution ──────────────────────────────────────────────
    def _on_pause_queue(self, paused: bool) -> None:
        self._queue_paused = paused
        self.state.status_message.emit(
            "info", "Đã tạm dừng lấy việc tiếp theo trong hàng đợi." if paused else "Đã tiếp tục hàng đợi."
        )

    def _on_stop_queue(self) -> None:
        self._queue_gen += 1
        self._queue_running = False
        if self._queue_token:
            self._queue_token.cancel()
        self.state.status_message.emit("warn", "Đã dừng hàng đợi sản xuất.")

    def _on_retry_failed(self) -> None:
        for job in self.db.list_queue_jobs():
            if job["status"] in ("failed", "stopped"):
                self.db.update_queue_job(job["id"], status="queued", error_message="")
        self.state.queue_updated.emit()
        self._on_start_queue()

    def _on_retry_single_job(self, job_id: int) -> None:
        self.db.update_queue_job(job_id, status="queued", error_message="")
        self.state.queue_updated.emit()
        self._on_start_queue()

    def _on_delete_single_job(self, job_id: int) -> None:
        self.db.delete_queue_job(job_id)
        self.state.queue_updated.emit()
        self.state.status_message.emit("info", f"Đã xóa luồng #{job_id} khỏi hàng đợi.")

    def _on_test_gemini_from_settings(self, api_key: str) -> None:
        def _worker() -> None:
            try:
                models = self.fetch_gemini_models(api_key)
                self._post_ui(
                    lambda m=models: (
                        self.state.update_gemini_model_list(m),
                        self.state.status_message.emit("info", f"Kết nối Gemini thành công! Đã nạp {len(m)} model."),
                    )
                )
            except Exception as exc:
                self._post_ui(lambda e=str(exc): self.state.status_message.emit("error", f"Lỗi kết nối Gemini: {e}"))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_start_queue(self) -> None:
        if self._queue_running:
            return
        self._queue_running = True
        self._queue_gen += 1
        token = CancelToken(self._queue_gen)
        self._queue_token = token

        def _worker() -> None:
            try:
                while not token.is_cancelled:
                    if self._queue_paused:
                        threading.Event().wait(0.5)
                        continue
                    jobs = [j for j in self.db.list_queue_jobs() if j["status"] == "queued"]
                    if not jobs:
                        break
                    job = jobs[0]
                    jid = job["id"]
                    pid = job["project_id"]
                    self.db.update_queue_job(jid, status="running", error_message="")
                    self._post_ui(self.state.queue_updated.emit)

                    try:
                        api_key = self.db.get_secret("gemini_api_key")
                        if api_key:
                            client = GeminiClient(api_key)
                            proj = self.db.get_project(pid)
                            scenes = client.generate_script(
                                proj["prompt"], proj["style_id"], proj["target_duration"],
                                proj["aspect_ratio"], self.state.gemini_text_model, token
                            )
                            self.db.replace_scenes(pid, scenes)
                            self.db.update_queue_job(jid, progress_done=1, progress_total=len(scenes) + 1)

                        if job.get("stop_for_review"):
                            self.db.update_queue_job(jid, status="paused_review")
                            self._post_ui(self.state.queue_updated.emit)
                            continue

                        self._render_project_sync(pid, token)
                        self.db.update_queue_job(jid, status="done")
                    except TaskCancelledError:
                        self.db.update_queue_job(jid, status="stopped")
                        break
                    except Exception as exc:
                        self.db.update_queue_job(jid, status="failed", error_message=str(exc))
                    self._post_ui(self.state.queue_updated.emit)
            finally:
                self._queue_running = False
                self._post_ui(lambda: self.state.status_message.emit("info", "Hàng đợi sản xuất đã hoàn tất lượt chạy."))

        threading.Thread(target=_worker, daemon=True).start()
