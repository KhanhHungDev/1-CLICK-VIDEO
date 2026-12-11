"""Verification test for Remotion 3D Engine, Hải Đăng TTS policies, Subtitle alignment & UI sync."""

from __future__ import annotations

import math
import struct
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication

from app.config import CACHE_DIR, DEFAULT_SETTINGS, STYLE_PRESETS, ensure_directories
from app.core.database import Database
from app.core.env_check import check_environment
from app.services.controller import StudioController
from app.services.remotion_engine import Remotion3DEngine
from app.services.subtitle_service import SubtitleService, compute_mouth_envelope
from app.ui.dialogs import VoiceSettingsDialog
from app.ui.main_window import StudioMainWindow


def _make_wav(path: Path, dur: float = 1.0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    sr = 44100
    n = int(sr * dur)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n):
            val = int(10000 * math.sin(2.0 * math.pi * 440.0 * i / sr))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return path


def main() -> int:
    ensure_directories()

    # 1. Verify defaults & style presets
    assert DEFAULT_SETTINGS["tts_voice"] == "Hải Đăng"
    assert DEFAULT_SETTINGS["tts_strict_no_fallback"] == "true"
    assert DEFAULT_SETTINGS["hf_offline_mode"] == "true"
    assert DEFAULT_SETTINGS["subtitle_words_per_chunk"] == "2"
    style_ids = [s["id"] for s in STYLE_PRESETS]
    assert "ricks_remotion_3d" in style_ids

    # 2. Verify environment checker detects Remotion 3D Engine & faster-whisper
    env_items = {e.name: e for e in check_environment()}
    assert "Engine Remotion 3D (Three.js + DynamicStickman2D)" in env_items
    assert env_items["Engine Remotion 3D (Three.js + DynamicStickman2D)"].ready
    assert "faster-whisper" in env_items
    assert env_items["faster-whisper"].ready

    # 3. Verify PySide6 UI + Settings sync across StudioState, SettingsView, VoiceSettingsDialog
    app = QApplication.instance() or QApplication(sys.argv)
    db = Database()
    win = StudioMainWindow(db)
    ctrl = StudioController(db, win.state)
    win.bind_controller(ctrl)

    prev_strict = win.state.tts_strict_no_fallback
    prev_offline = win.state.hf_offline_mode
    prev_wpc = win.state.subtitle_words_per_chunk
    try:
        win.state.set_voice_policy(False, True, persist=False)
        assert win.settings_view.strict_voice_chk.isChecked() is False
        assert win.settings_view.offline_hf_chk.isChecked() is True
        win.state.set_subtitle_words_per_chunk(3, persist=False)
        assert win.settings_view.sub_words_spin.value() == 3

        dlg = VoiceSettingsDialog(win.state)
        assert dlg.strict_chk.isChecked() is False
        assert dlg.offline_chk.isChecked() is True
        dlg.close()
    finally:
        win.state.set_voice_policy(prev_strict, prev_offline, persist=False)
        win.state.set_subtitle_words_per_chunk(prev_wpc, persist=False)

    # 4. Verify mouth envelope + fallback chunking
    tmp_dir = CACHE_DIR / "_test_remotion_verify"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    wav_p = _make_wav(tmp_dir / "tone.wav", dur=1.0)
    env = compute_mouth_envelope(wav_p, total_frames=30, fps=30)
    assert len(env) == 30 and max(env) > 0.5

    sub = SubtitleService()
    segs = sub._fallback_align("Một hai ba bốn năm sáu", 2.0, words_per_chunk=2)
    assert len(segs) == 3

    # 5. Verify Remotion3DEngine availability & real Three.js still render
    rem = Remotion3DEngine()
    ok, msg = rem.is_available()
    assert ok, f"Remotion3DEngine chưa sẵn sàng: {msg}"

    still_png = tmp_dir / "still_preview.png"
    rem.render_preview_still(
        project_dir=tmp_dir,
        sc={
            "scene_index": 1,
            "narration": "Cổng làng Tết Nguyên Đán",
            "visual_prompt": "village gate dawn lanterns",
            "sfx_hint": "whoosh",
        },
        output_png=still_png,
        aspect_ratio="9:16",
    )
    assert still_png.is_file() and still_png.stat().st_size > 10_000, "Still PNG không hợp lệ"

    # Clean temp verification artifacts inside app/data/cache
    for p in (still_png, wav_p):
        p.unlink(missing_ok=True)

    print("REMOTION_AND_SETTINGS_TESTS_PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
