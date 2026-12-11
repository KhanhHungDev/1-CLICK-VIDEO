"""Vietnamese TTS Service: VieNeu-TTS v3 Turbo (ONNX CPU + Voice Cloning) & Microsoft Edge fallback.

Supports voice-locking hash so unchanged narration reuses existing audio without regenerating.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import subprocess
import sys
from pathlib import Path

from app.config import CACHE_DIR, HF_CACHE_DIR, get_runtime_env, resolve_binary
from app.core.database import Database
from app.core.logger import get_logger

logger = get_logger("tts")


def compute_narration_hash(provider: str, voice_id: str, speed: float, text: str) -> str:
    payload = f"{provider}|{voice_id}|{speed:.2f}|{text.strip()}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:24]


class TTSService:
    """Synthesizes Vietnamese speech via VieNeu-TTS v3 Turbo or Edge-TTS."""

    def __init__(self, db: Database) -> None:
        self.db = db
        self._vieneu_instance = None

    def _get_vieneu(self):
        if self._vieneu_instance is None:
            from app.config import configure_local_caches

            configure_local_caches()
            offline_pref = self.db.get_setting("hf_offline_mode", "true").lower() == "true"
            local_model = HF_CACHE_DIR / "hub" / "models--pnnbao-ump--VieNeu-TTS-v3-Turbo"
            if offline_pref and local_model.exists():
                os.environ["HF_HUB_OFFLINE"] = "1"
            from vieneu import Vieneu

            self._vieneu_instance = Vieneu(mode="v3turbo", device="cpu")
        return self._vieneu_instance

    def synthesize(
        self,
        text: str,
        output_path: Path,
        provider: str = "vieneu",
        voice_id: str = "Hải Đăng",
        speed: float = 1.05,
        allow_fallback: bool | None = None,
    ) -> Path:
        """Generate speech audio to output_path (.wav or .mp3)."""
        text = text.strip()
        if not text:
            raise ValueError("Lời thoại trống, không thể tạo giọng đọc.")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if allow_fallback is None:
            strict = self.db.get_setting("tts_strict_no_fallback", "true").lower() == "true"
            allow_fallback = not strict

        if provider == "vieneu":
            try:
                return self._synth_vieneu(text, output_path, voice_id, speed, strict=not allow_fallback)
            except Exception as exc:
                logger.warning("VieNeu-TTS v3 Turbo lỗi (%s).", exc)
                if not allow_fallback:
                    raise RuntimeError(
                        f"VieNeu-TTS (giọng '{voice_id}') lỗi và đang bật chế độ nghiêm ngặt (không tự đổi giọng): {exc}"
                    ) from exc
                logger.info("Chuyển sang dự phòng miễn phí Microsoft Edge (edge-tts).")
                fallback_voice = "vi-VN-NamMinhNeural"
                return self._synth_edge(text, output_path, fallback_voice, speed)
        return self._synth_edge(text, output_path, voice_id or "vi-VN-HoaiMyNeural", speed)

    def _synth_vieneu(
        self,
        text: str,
        output_path: Path,
        voice_id: str,
        speed: float,
        strict: bool = False,
    ) -> Path:
        tts = self._get_vieneu()
        raw_wav = output_path.with_suffix(".raw.wav")

        # Check if this is a user-cloned voice (3-5s sample)
        cloned_profile = None
        if voice_id.startswith("clone:"):
            for prof in self.db.list_voice_profiles():
                if prof["voice_id"] == voice_id:
                    cloned_profile = prof
                    break

        if cloned_profile and Path(cloned_profile["ref_audio_path"]).is_file():
            audio = tts.infer(
                text=text,
                ref_audio=cloned_profile["ref_audio_path"],
            )
        else:
            try:
                voice_data = tts.get_preset_voice(voice_id)
            except Exception as exc:
                if strict:
                    raise ValueError(f"Không tìm thấy giọng preset '{voice_id}' trong VieNeu-TTS: {exc}") from exc
                voice_data = tts.get_preset_voice(None)
            audio = tts.infer(text=text, voice=voice_data)

        if hasattr(tts, "save"):
            tts.save(audio, str(raw_wav))
        else:
            import soundfile as sf

            sf.write(str(raw_wav), audio, 48000, subtype="PCM_16")

        # Always normalize to standard PCM 16-bit WAV (so Windows winsound.PlaySound plays reliably)
        # and apply speed adjustment via ffmpeg atempo when needed.
        self._normalize_wav_ffmpeg(raw_wav, output_path, speed)
        try:
            if raw_wav != output_path:
                raw_wav.unlink(missing_ok=True)
        except Exception:
            pass
        return output_path

    def _synth_edge(self, text: str, output_path: Path, voice_id: str, speed: float) -> Path:
        import edge_tts

        rate_pct = int(round((speed - 1.0) * 100))
        rate_str = f"+{rate_pct}%" if rate_pct >= 0 else f"{rate_pct}%"
        mp3_tmp = output_path if output_path.suffix.lower() == ".mp3" else output_path.with_suffix(".edge.mp3")

        async def _run() -> None:
            comm = edge_tts.Communicate(text=text, voice=voice_id, rate=rate_str)
            await comm.save(str(mp3_tmp))

        asyncio.run(_run())

        if mp3_tmp != output_path:
            self._normalize_wav_ffmpeg(mp3_tmp, output_path, 1.0)
            try:
                mp3_tmp.unlink(missing_ok=True)
            except Exception:
                pass
        return output_path

    @staticmethod
    def _normalize_wav_ffmpeg(src: Path, dst: Path, speed: float) -> None:
        """Convert any audio to Windows-safe PCM 16-bit 44.1kHz mono WAV (with optional atempo)."""
        ffmpeg = resolve_binary("ffmpeg")
        if not ffmpeg:
            if src != dst:
                src.replace(dst)
            return
        speed = max(0.5, min(2.0, speed))
        cmd = [ffmpeg, "-y", "-i", str(src)]
        if abs(speed - 1.0) > 0.02:
            cmd += ["-filter:a", f"atempo={speed:.2f}"]
        if dst.suffix.lower() == ".wav":
            cmd += ["-c:a", "pcm_s16le", "-ar", "44100", "-ac", "1"]
        cmd.append(str(dst))
        subprocess.run(
            cmd,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=get_runtime_env(),
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )

    def preview_voice(self, provider: str, voice_id: str, speed: float, sample_text: str) -> Path:
        """Generate a quick PCM-16 WAV preview in app/data/cache and play it immediately."""
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        key = compute_narration_hash(provider, voice_id, speed, sample_text)
        out_wav = CACHE_DIR / f"preview_pcm16_{key}.wav"
        if not out_wav.is_file() or out_wav.stat().st_size < 1000:
            self.synthesize(sample_text, out_wav, provider=provider, voice_id=voice_id, speed=speed)

        if sys.platform == "win32":
            import winsound

            winsound.PlaySound(None, winsound.SND_PURGE)
            winsound.PlaySound(str(out_wav), winsound.SND_FILENAME | winsound.SND_ASYNC)
        return out_wav
