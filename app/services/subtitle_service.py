"""Subtitle Service: whisperX word-level timestamps (.srt / .ass) + 9:16 Safe Zone validator."""

from __future__ import annotations

import difflib
import os
import re
import subprocess
import sys
import unicodedata
import wave
from pathlib import Path
from typing import Any

import numpy as np

from app.config import HF_CACHE_DIR, get_runtime_env, resolve_binary
from app.core.logger import get_logger

logger = get_logger("subtitle")


def _fmt_srt_time(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    h = ms // 3_600_000
    ms %= 3_600_000
    m = ms // 60_000
    ms %= 60_000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(segments: list[dict[str, Any]], srt_path: Path) -> Path:
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for idx, seg in enumerate(segments, start=1):
        start = _fmt_srt_time(float(seg["start"]))
        end = _fmt_srt_time(float(seg["end"]))
        text = str(seg["text"]).strip()
        if not text:
            continue
        lines.append(f"{idx}\n{start} --> {end}\n{text}\n")
    srt_path.write_text("\n".join(lines), encoding="utf-8")
    return srt_path


def _norm_word(w: str) -> str:
    w = unicodedata.normalize("NFC", w.lower())
    return re.sub(r"[^\w]", "", w)


def compute_mouth_envelope(wav_path: Path, total_frames: int | None = None, fps: int = 30) -> list[float]:
    """Compute per-frame normalized RMS speech amplitude (0..1) for stickman lip-sync."""
    if not wav_path.is_file():
        return [0.0] * max(1, total_frames or 1)
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        n_ch = wf.getnchannels()
        pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    if n_ch > 1:
        pcm = pcm.reshape(-1, n_ch).mean(axis=1)
    hop = max(1, sr // fps)
    if total_frames is None:
        total_frames = max(1, int(round((len(pcm) / max(1, sr)) * fps)))
    env: list[float] = []
    for f in range(total_frames):
        seg = pcm[f * hop : (f + 1) * hop]
        env.append(float(np.sqrt(np.mean(seg**2))) if len(seg) else 0.0)
    arr = np.array(env, dtype=np.float32)
    pos = arr[arr > 0]
    peak = float(np.percentile(pos, 95)) if len(pos) else 1.0
    peak = max(peak, 1e-4)
    return [round(min(1.0, float(v) / peak), 3) for v in arr]


class SubtitleService:
    """Uses faster-whisper / whisperX for word-level alignment when available, with deterministic fallback."""

    def __init__(self) -> None:
        self._whisper_model = None
        self._faster_model = None
        self._align_models: dict[str, tuple[Any, Any]] = {}

    def transcribe_or_align(
        self,
        audio_path: Path,
        narration_text: str,
        duration_sec: float,
        srt_output: Path,
        language: str = "vi",
        words_per_chunk: int = 5,
    ) -> list[dict[str, Any]]:
        """Produce word-level / phrase-level SRT from audio."""
        try:
            segments, _ratio = self.align_words_with_script(
                audio_path, narration_text, duration_sec, words_per_chunk=words_per_chunk, language=language
            )
            if segments:
                write_srt(segments, srt_output)
                return segments
        except Exception as exc:
            logger.info("faster-whisper align chưa khả dụng (%s), thử whisperX...", exc)

        try:
            segments = self._run_whisperx(audio_path, language, words_per_chunk=words_per_chunk)
            if segments:
                write_srt(segments, srt_output)
                return segments
        except Exception as exc:
            logger.info("WhisperX chưa nạp hoặc dùng fallback căn thời gian trực tiếp (%s).", exc)

        segments = self._fallback_align(narration_text, duration_sec, words_per_chunk=words_per_chunk)
        write_srt(segments, srt_output)
        return segments

    def align_words_with_script(
        self,
        audio_path: Path,
        narration_text: str,
        duration_sec: float,
        words_per_chunk: int = 2,
        language: str = "vi",
    ) -> tuple[list[dict[str, Any]], float]:
        """Align exact Vietnamese script words against audio using faster-whisper + SequenceMatcher."""
        words = [w for w in re.split(r"\s+", narration_text.strip()) if w]
        if not words:
            return [{"start": 0.0, "end": max(0.5, duration_sec), "text": ""}], 1.0

        rec: list[tuple[str, float, float]] = []
        model = self._get_faster_whisper()
        pcm = self._decode_pcm16k(audio_path)
        segs, _ = model.transcribe(pcm, language=language, word_timestamps=True, beam_size=3)
        for s in segs:
            for w in getattr(s, "words", None) or []:
                for piece in str(w.word).split():
                    rec.append((_norm_word(piece), float(w.start), float(w.end)))

        a = [_norm_word(w) for w in words]
        b = [r[0] for r in rec]
        times: list[tuple[float, float] | None] = [None] * len(a)
        sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
        matched = 0
        for blk in sm.get_matching_blocks():
            for k in range(blk.size):
                times[blk.a + k] = (rec[blk.b + k][1], rec[blk.b + k][2])
                matched += 1

        known = [i for i, t in enumerate(times) if t is not None]
        dur = max(0.3, float(duration_sec))
        if not known:
            step = dur / max(1, len(a))
            word_times = [(i * step, (i + 1) * step) for i in range(len(a))]
            ratio = 0.0
        else:
            raw_times: list[tuple[float, float]] = []
            for i in range(len(a)):
                if times[i] is not None:
                    raw_times.append(times[i])  # type: ignore[arg-type]
                    continue
                prev = max([k for k in known if k < i], default=None)
                nxt = min([k for k in known if k > i], default=None)
                t0 = times[prev][1] if prev is not None else 0.0  # type: ignore[index]
                t1 = times[nxt][0] if nxt is not None else dur  # type: ignore[index]
                lo = prev if prev is not None else -1
                hi = nxt if nxt is not None else len(a)
                frac0 = (i - lo - 1) / max(1, hi - lo - 1)
                frac1 = (i - lo) / max(1, hi - lo - 1)
                raw_times.append((t0 + (t1 - t0) * frac0, t0 + (t1 - t0) * frac1))
            word_times = []
            last = 0.0
            for s, e in raw_times:
                s = max(s, last)
                word_times.append((s, max(e, s + 0.06)))
                last = s
            ratio = matched / max(1, len(a))

        chunks: list[tuple[int, int]] = []
        i = 0
        chunk_max = max(1, int(words_per_chunk))
        while i < len(words):
            if chunk_max <= 2:
                take = 1 if (len(words[i]) > 6 or re.search(r"[,.:;!?]$", words[i])) else min(2, len(words) - i)
            else:
                take = min(chunk_max, len(words) - i)
                for j in range(1, take):
                    if re.search(r"[,.:;!?]$", words[i + j - 1]):
                        take = j
                        break
            chunks.append((i, take))
            i += take

        out: list[dict[str, Any]] = []
        for ci, (wi, take) in enumerate(chunks):
            st = word_times[wi][0]
            last_end = word_times[wi + take - 1][1]
            if ci + 1 < len(chunks):
                nxt_st = word_times[chunks[ci + 1][0]][0]
                en = nxt_st if nxt_st - last_end < 0.35 else last_end + 0.2
            else:
                en = max(last_end + 0.15, dur)
            txt = " ".join(words[wi : wi + take]).strip(",.:;!?")
            if txt:
                out.append({"start": round(st, 3), "end": round(max(st + 0.1, en), 3), "text": txt})
        return out, ratio

    def _get_faster_whisper(self):
        if self._faster_model is None:
            if (HF_CACHE_DIR / "hub").exists():
                os.environ.setdefault("HF_HUB_OFFLINE", "1")
            from faster_whisper import WhisperModel

            self._faster_model = WhisperModel("small", device="cpu", compute_type="int8")
        return self._faster_model

    @staticmethod
    def _decode_pcm16k(audio_path: Path) -> np.ndarray:
        ffmpeg = resolve_binary("ffmpeg")
        if not ffmpeg:
            raise FileNotFoundError("Không tìm thấy ffmpeg để giải mã PCM 16kHz.")
        creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        raw = subprocess.run(
            [ffmpeg, "-i", str(audio_path), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
            check=True,
            capture_output=True,
            env=get_runtime_env(),
            creationflags=creation,
        ).stdout
        return np.frombuffer(raw, dtype=np.float32)

    def _run_whisperx(self, audio_path: Path, language: str = "vi", words_per_chunk: int = 5) -> list[dict[str, Any]]:
        import whisperx

        device = "cpu"
        if self._whisper_model is None:
            self._whisper_model = whisperx.load_model("small", device, compute_type="int8", language=language)
        audio = whisperx.load_audio(str(audio_path))
        result = self._whisper_model.transcribe(audio, batch_size=4, language=language)

        # Word-level alignment (cached per language)
        try:
            if language not in self._align_models:
                self._align_models[language] = whisperx.load_align_model(language_code=language, device=device)
            align_model, metadata = self._align_models[language]
            result = whisperx.align(result["segments"], align_model, metadata, audio, device)
        except Exception as exc:
            logger.warning("Bỏ qua align word-level whisperX (%s), dùng segment timestamps.", exc)

        out: list[dict[str, Any]] = []
        for seg in result.get("segments", []):
            words = seg.get("words") or []
            if words:
                # Group into crisp 4-6 word mobile-readable subtitle chunks
                chunk_words: list[dict] = []
                for w in words:
                    chunk_words.append(w)
                    if len(chunk_words) >= max(1, words_per_chunk):
                        st = chunk_words[0].get("start", seg.get("start", 0.0))
                        en = chunk_words[-1].get("end", seg.get("end", st + 0.5))
                        txt = " ".join(str(x.get("word", "")).strip() for x in chunk_words).strip()
                        if txt:
                            out.append({"start": float(st), "end": float(en), "text": txt})
                        chunk_words = []
                if chunk_words:
                    st = chunk_words[0].get("start", seg.get("start", 0.0))
                    en = chunk_words[-1].get("end", seg.get("end", st + 0.5))
                    txt = " ".join(str(x.get("word", "")).strip() for x in chunk_words).strip()
                    if txt:
                        out.append({"start": float(st), "end": float(en), "text": txt})
            else:
                out.append(
                    {
                        "start": float(seg.get("start", 0.0)),
                        "end": float(seg.get("end", 0.0)),
                        "text": str(seg.get("text", "")).strip(),
                    }
                )
        return out

    @staticmethod
    def _fallback_align(text: str, duration_sec: float, words_per_chunk: int = 5) -> list[dict[str, Any]]:
        """Split Vietnamese narration into clean word chunks proportional to character count."""
        words = [w for w in re.split(r"\s+", text.strip()) if w]
        if not words:
            return [{"start": 0.0, "end": max(1.0, duration_sec), "text": ""}]

        step = max(1, int(words_per_chunk))
        chunks = [" ".join(words[i : i + step]) for i in range(0, len(words), step)]
        total_chars = sum(max(1, len(c)) for c in chunks)
        dur = max(1.0, float(duration_sec))
        cursor = 0.0
        segments: list[dict[str, Any]] = []
        for idx, ch in enumerate(chunks):
            span = dur * (max(1, len(ch)) / total_chars)
            end = dur if idx == len(chunks) - 1 else cursor + span
            segments.append({"start": round(cursor, 3), "end": round(end, 3), "text": ch})
            cursor = end
        return segments

    @staticmethod
    def check_safe_zone_warnings(srt_path: Path | None, aspect_ratio: str = "9:16") -> list[str]:
        """Warn if 9:16 captions are too long (auto-shrunk) or risk overlapping TikTok/Shorts UI."""
        warnings: list[str] = []
        if aspect_ratio != "9:16":
            return warnings
        if not srt_path or not srt_path.is_file():
            return warnings

        content = srt_path.read_text(encoding="utf-8", errors="replace")
        blocks = [b.strip() for b in re.split(r"\n\s*\n", content) if b.strip()]
        long_lines = 0
        multi_line_blocks = 0
        for blk in blocks:
            lines = blk.splitlines()[2:]
            if len(lines) >= 3:
                multi_line_blocks += 1
            for ln in lines:
                if len(ln.strip()) > 34:
                    long_lines += 1

        if long_lines > 0:
            warnings.append(
                f"Phát hiện {long_lines} dòng phụ đề dài (>34 ký tự) có thể bị thu nhỏ chữ hoặc tràn sang cụm nút bên phải (9:16)."
            )
        if multi_line_blocks > 0:
            warnings.append(
                f"Phát hiện {multi_line_blocks} đoạn phụ đề có từ 3 dòng trở lên, dễ đè lên vùng mô tả phía dưới của TikTok/Shorts/Reels."
            )
        return warnings
