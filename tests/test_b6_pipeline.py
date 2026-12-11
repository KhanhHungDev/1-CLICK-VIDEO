"""End-to-end verification test: UI + Controller + DPAPI + Timeout/Stop + Real B6 Video Sample."""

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

from app.config import EXPORTS_DIR, PROJECTS_DIR, ensure_directories
from app.core.database import Database
from app.core.security import decrypt_secret, encrypt_secret
from app.services.b6_engine import B6StickmanEngine
from app.services.controller import StudioController
from app.services.media_service import MediaService
from app.services.subtitle_service import SubtitleService, write_srt
from app.services.task_runner import AITaskError, CancelToken, TaskCancelledError, run_with_timeout
from app.ui.main_window import StudioMainWindow


def _generate_beep_wav(path: Path, duration_sec: float = 2.0, freq: float = 440.0) -> Path:
    """Create a deterministic offline WAV tone for testing when TTS network/model is offline."""
    path.parent.mkdir(parents=True, exist_ok=True)
    sr = 24000
    n_samples = int(sr * duration_sec)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n_samples):
            val = int(8000 * math.sin(2.0 * math.pi * freq * i / sr))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return path


def main() -> int:
    ensure_directories()

    # 1. Verify DPAPI encryption roundtrip
    sample_secret = "AIzaSyVerifyDPAPI000111222333"
    enc = encrypt_secret(sample_secret)
    assert enc.startswith("DPAPI_B64:")
    assert decrypt_secret(enc) == sample_secret

    # 2. Verify Timeout & Stop cancellation guard
    tok = CancelToken(generation_id=1)
    tok.cancel()
    try:
        run_with_timeout(lambda: "ok", 5.0, "gemini-2.5-flash", tok)
        raise AssertionError("Expected TaskCancelledError")
    except TaskCancelledError:
        pass

    try:
        import time

        run_with_timeout(lambda: time.sleep(2), 0.4, "gemini-2.5-flash-image")
        raise AssertionError("Expected AITaskError timeout")
    except AITaskError as err:
        assert err.category == "timeout"
        assert "gemini-2.5-flash-image" in str(err)

    # 3. Verify PySide6 Window + StudioController binding offscreen
    app = QApplication.instance() or QApplication(sys.argv)
    db = Database()
    win = StudioMainWindow(db)
    ctrl = StudioController(db, win.state)
    win.bind_controller(ctrl)
    assert win.stack.count() == 7

    # 4. End-to-end B6 Meme Story Animation sample render via Node.js engine + FFmpeg + 774 SFX/BGM
    b6 = B6StickmanEngine()
    ok, msg = b6.is_available()
    assert ok, f"Engine B6 chưa sẵn sàng: {msg}"

    pid = db.create_project(
        title="Kiểm thử B6 Meme Story Animation",
        prompt="Mèo béo đi phỏng vấn xin việc nhưng ngủ quên trên bàn giám đốc",
        style_id="b6_meme_story",
        aspect_ratio="9:16",
        resolution="1080p",
        target_duration="30s",
    )
    scenes_input = [
        {
            "scene_index": 1,
            "narration": "Hôm nay mèo béo đi phỏng vấn xin việc cực kỳ tự tin.",
            "visual_prompt": "Stickman meme cat walking into office confidently",
            "sfx_hint": "whoosh",
            "is_hook": True,
        },
        {
            "scene_index": 2,
            "narration": "Nhưng mới ngồi chờ năm phút, nó đã ngủ khò ngay trên bàn giám đốc!",
            "visual_prompt": "Stickman meme cat snoring on boss desk",
            "sfx_hint": "pop",
            "is_hook": False,
        },
    ]
    db.replace_scenes(pid, scenes_input)
    scenes = db.list_scenes(pid)

    proj_dir = PROJECTS_DIR / f"project_{pid}"
    proj_dir.mkdir(parents=True, exist_ok=True)
    sub_svc = SubtitleService()
    prepared = []
    full_subs = []
    cursor = 0.0

    for sc in scenes:
        idx = sc["scene_index"]
        wav_p = proj_dir / f"scene_{idx:02d}.wav"
        _generate_beep_wav(wav_p, duration_sec=2.0, freq=420.0 + idx * 60)
        dur = MediaService.probe_duration(wav_p)

        srt_p = proj_dir / f"scene_{idx:02d}.srt"
        sub_svc.transcribe_or_align(wav_p, sc["narration"], dur, srt_p, language="vi")

        img_p = proj_dir / f"scene_{idx:02d}.png"
        MediaService.create_placeholder_scene_image(sc["narration"], img_p, "9:16")

        db.update_scene(sc["id"], audio_path=str(wav_p), audio_duration=dur, srt_path=str(srt_p), image_path=str(img_p))
        sc_copy = dict(sc)
        sc_copy.update({"audio_path": str(wav_p), "srt_path": str(srt_p), "image_path": str(img_p)})
        prepared.append(sc_copy)
        full_subs.append({"start": cursor, "end": cursor + dur, "text": sc["narration"]})
        cursor += dur

    out_mp4 = EXPORTS_DIR / f"test_b6_sample_{pid}.mp4"
    out_srt = EXPORTS_DIR / f"test_b6_sample_{pid}.srt"
    write_srt(full_subs, out_srt)

    res = b6.sync_vietnamese_story_and_render(
        project_dir=proj_dir,
        aspect_ratio="9:16",
        resolution="1080p",
        scenes=prepared,
        output_mp4=out_mp4,
        bgm_volume_percent=18,
    )
    assert out_mp4.is_file() and out_mp4.stat().st_size > 10_000, "MP4 đầu ra không hợp lệ"

    # Extract 3 inspection frames & Thumbnail JPG & Publish TXT
    f1, f2, f3 = MediaService.extract_three_frames(out_mp4, proj_dir / "inspect_frames")
    assert f1.is_file() and f2.is_file() and f3.is_file()

    thumb_jpg = EXPORTS_DIR / f"test_b6_sample_{pid}_thumb.jpg"
    MediaService.create_thumbnail_jpg(Path(prepared[0]["image_path"]), "MÈO BÉO ĐI PHỎNG VẤN!", thumb_jpg)
    assert thumb_jpg.is_file()

    warnings = sub_svc.check_safe_zone_warnings(out_srt, "9:16")

    print("ALL_TESTS_PASSED")
    print("B6_MP4:", out_mp4, f"({out_mp4.stat().st_size} bytes)")
    print("B6_SRT:", out_srt)
    print("B6_THUMB:", thumb_jpg)
    print("B6_WORKSPACE:", res["b6_workspace"])
    print("B6_SFX_MATCHED:", res["sfx_matched_count"])
    print("B6_BGM_USED:", res["bgm_used"])
    print("SAFE_ZONE_WARNINGS:", warnings)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
