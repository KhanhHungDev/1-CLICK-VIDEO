"""Shared reactive application state synchronized across all Studio screens."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from app.config import DEFAULT_EDGE_VOICES, DEFAULT_VIENEU_VOICES
from app.core.database import Database


class StudioState(QObject):
    """Central signal bus so voice/model changes sync instantly across all views."""

    voice_changed = Signal(str, str, float)          # provider, voice_id, speed
    voice_policy_changed = Signal(bool, bool)        # strict_no_fallback, hf_offline_mode
    subtitle_policy_changed = Signal(int)            # words_per_chunk
    gemini_models_changed = Signal(list, str)        # available_models, selected_text_model
    openai_models_changed = Signal(list, str)        # available_models, selected_text_model
    project_selected = Signal(int)                   # project_id
    queue_updated = Signal()
    status_message = Signal(str, str)                # level ("info"|"warn"|"error"), text
    progress_updated = Signal(int, str, str)         # percent (0..100), stage_text, eta_text
    progress_finished = Signal()
    preview_voice_requested = Signal(str, str, float, str)  # provider, voice_id, speed, sample_text

    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db

        self.tts_provider: str = db.get_setting("tts_provider", "vieneu")
        self.tts_voice: str = db.get_setting("tts_voice", "Hải Đăng")
        # Auto-migrate legacy v1/v2 voice IDs (Binh/Doan/...) to official v3 Turbo default voice
        valid_vieneu_ids = {v["id"] for v in DEFAULT_VIENEU_VOICES}
        if self.tts_provider == "vieneu" and self.tts_voice not in valid_vieneu_ids and not self.tts_voice.startswith("clone:"):
            self.tts_voice = DEFAULT_VIENEU_VOICES[0]["id"] if DEFAULT_VIENEU_VOICES else "Hải Đăng"
            db.set_setting("tts_voice", self.tts_voice)
        try:
            self.tts_speed: float = float(db.get_setting("tts_speed", "1.05"))
        except ValueError:
            self.tts_speed = 1.05
        self.tts_strict_no_fallback: bool = db.get_setting("tts_strict_no_fallback", "true").lower() == "true"
        self.hf_offline_mode: bool = db.get_setting("hf_offline_mode", "true").lower() == "true"
        try:
            self.subtitle_words_per_chunk: int = max(1, min(6, int(db.get_setting("subtitle_words_per_chunk", "2"))))
        except ValueError:
            self.subtitle_words_per_chunk = 2

        self.gemini_text_model: str = db.get_setting("gemini_text_model", "gemini-2.5-flash")
        self.gemini_image_model: str = db.get_setting("gemini_image_model", "gemini-2.5-flash-image")
        self.gemini_veo_model: str = db.get_setting("gemini_veo_model", "veo-2.0-generate-001")
        self.openai_text_model: str = db.get_setting("openai_text_model", "gpt-4o-mini")

        self.gemini_models: list[str] = [
            "gemini-2.5-flash",
            "gemini-2.5-pro",
            "gemini-2.0-flash",
        ]
        if self.gemini_text_model and self.gemini_text_model not in self.gemini_models:
            self.gemini_models.insert(0, self.gemini_text_model)

        self.openai_models: list[str] = [
            "gpt-4o-mini",
            "gpt-4o",
            "gpt-4.1-mini",
        ]
        if self.openai_text_model and self.openai_text_model not in self.openai_models:
            self.openai_models.insert(0, self.openai_text_model)

        self.current_project_id: int | None = None

    def get_voices_for_provider(self, provider: str) -> list[dict]:
        """Return built-in voices + user-cloned voice profiles for the provider."""
        base = list(DEFAULT_VIENEU_VOICES if provider == "vieneu" else DEFAULT_EDGE_VOICES)
        for prof in self.db.list_voice_profiles():
            if prof["provider"] == provider:
                base.append(
                    {
                        "id": prof["voice_id"],
                        "name": f"[Nhân bản] {prof['name']}",
                        "provider": provider,
                        "ref_audio_path": prof["ref_audio_path"],
                        "ref_text": prof["ref_text"],
                    }
                )
        return base

    def set_voice(self, provider: str, voice_id: str, speed: float, persist: bool = True) -> None:
        self.tts_provider = provider
        self.tts_voice = voice_id
        self.tts_speed = round(float(speed), 2)
        if persist:
            self.db.set_setting("tts_provider", self.tts_provider)
            self.db.set_setting("tts_voice", self.tts_voice)
            self.db.set_setting("tts_speed", str(self.tts_speed))
        self.voice_changed.emit(self.tts_provider, self.tts_voice, self.tts_speed)

    def set_voice_policy(self, strict_no_fallback: bool, hf_offline_mode: bool, persist: bool = True) -> None:
        self.tts_strict_no_fallback = bool(strict_no_fallback)
        self.hf_offline_mode = bool(hf_offline_mode)
        if persist:
            self.db.set_setting("tts_strict_no_fallback", "true" if self.tts_strict_no_fallback else "false")
            self.db.set_setting("hf_offline_mode", "true" if self.hf_offline_mode else "false")
        self.voice_policy_changed.emit(self.tts_strict_no_fallback, self.hf_offline_mode)

    def set_subtitle_words_per_chunk(self, count: int, persist: bool = True) -> None:
        self.subtitle_words_per_chunk = max(1, min(6, int(count)))
        if persist:
            self.db.set_setting("subtitle_words_per_chunk", str(self.subtitle_words_per_chunk))
        self.subtitle_policy_changed.emit(self.subtitle_words_per_chunk)

    def set_gemini_text_model(self, model_name: str, persist: bool = True) -> None:
        model_name = model_name.strip()
        if not model_name:
            return
        self.gemini_text_model = model_name
        if model_name not in self.gemini_models:
            self.gemini_models.insert(0, model_name)
        if persist:
            self.db.set_setting("gemini_text_model", model_name)
        self.gemini_models_changed.emit(list(self.gemini_models), self.gemini_text_model)

    def update_gemini_model_list(self, models: list[str]) -> None:
        """Refresh model list while preserving the user's current selection."""
        current = self.gemini_text_model
        merged = list(dict.fromkeys(models))
        if current and current not in merged:
            merged.insert(0, current)
        self.gemini_models = merged or [current]
        self.gemini_models_changed.emit(list(self.gemini_models), self.gemini_text_model)

    def set_openai_text_model(self, model_name: str, persist: bool = True) -> None:
        model_name = model_name.strip()
        if not model_name:
            return
        self.openai_text_model = model_name
        if model_name not in self.openai_models:
            self.openai_models.insert(0, model_name)
        if persist:
            self.db.set_setting("openai_text_model", model_name)
        self.openai_models_changed.emit(list(self.openai_models), self.openai_text_model)

    def update_openai_model_list(self, models: list[str]) -> None:
        """Refresh OpenAI model list while preserving the user's current selection."""
        current = self.openai_text_model
        merged = list(dict.fromkeys(models))
        if current and current not in merged:
            merged.insert(0, current)
        self.openai_models = merged or [current]
        self.openai_models_changed.emit(list(self.openai_models), self.openai_text_model)
