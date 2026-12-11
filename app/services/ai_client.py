"""AI Clients for Google Gemini API (Text, Image, Veo Hook) and optional OpenAI API."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

from app.config import TIMEOUT_IMAGE_GEN, TIMEOUT_SCRIPT_GEN, TIMEOUT_VEO_GEN
from app.core.logger import get_logger
from app.services.task_runner import AITaskError, CancelToken, run_with_timeout

logger = get_logger("ai")


def _extract_json_block(text: str) -> Any:
    """Robustly parse JSON from an LLM response (handles ```json fences)."""
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Try finding outermost array or object
        for open_ch, close_ch in (("[", "]"), ("{", "}")):
            s = cleaned.find(open_ch)
            e = cleaned.rfind(close_ch)
            if s != -1 and e > s:
                return json.loads(cleaned[s : e + 1])
        raise


class GeminiClient:
    """Wrapper over google-genai SDK with strict timeouts and clear error reporting."""

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise AITaskError("Gemini", "auth", "Chưa cấu hình Gemini API Key. Hãy bấm nút 'Gemini' trên thanh công cụ.")
        self._api_key = api_key
        from google import genai

        self._client = genai.Client(api_key=api_key)

    @staticmethod
    def list_models(api_key: str) -> list[str]:
        from google import genai

        client = genai.Client(api_key=api_key)
        names: list[str] = []
        for m in client.models.list():
            name = getattr(m, "name", "") or ""
            if name.startswith("models/"):
                name = name[len("models/") :]
            low = name.lower()
            if name and any(k in low for k in ("gemini", "veo", "imagen")) and "embedding" not in low:
                names.append(name)
        return sorted(set(names))

    def generate_script(
        self,
        prompt: str,
        style_id: str,
        duration: str,
        aspect_ratio: str,
        model: str,
        cancel_token: CancelToken | None = None,
    ) -> list[dict[str, Any]]:
        if style_id == "ricks_remotion_3d":
            style_hint = (
                "Phong cách chuẩn RicksClips 3D Remotion (Three.js + DynamicStickman2D, theo SKILL stickman-3d): "
                "- Tổng độ dài lời thoại toàn video khoảng 190–220 từ cho video 60 giây (chia thành 10–12 phân cảnh nhỏ, mỗi cảnh 3–5 giây). "
                "- Kịch bản 4 nhịp: Mở đầu nghịch lý gây tò mò -> Dẫn dắt (Bạn thấy đấy...) -> Cao trào -> Cú twist bất ngờ. "
                "- visual_prompt bằng tiếng Anh nêu rõ bối cảnh (village gate, palace throne, forest, sea, night dream, kitchen stove, interior, street) "
                "và cảm xúc/đạo cụ (surprised, worried, happy, skeptical, determined, spear, lantern, basket, banh chung, pearl) cùng ánh sáng Warm vs Cool."
            )
            scene_count_hint = "Chia thành 10 đến 12 phân cảnh nhỏ nhịp nhanh (mỗi cảnh 15–25 từ)."
        elif style_id == "ricks_3d_cinematic":
            style_hint = (
                "Phong cách kênh @RicksClips3000 (RicksClips 3D Cinematic Fun-Fact): "
                "Cảnh 1 mở đầu bằng câu hỏi/sự thật gây sốc trong 2 giây đầu; nhịp kể fun-fact/lịch sử cực nhanh, dứt khoát, kịch tính. "
                "visual_prompt mô tả nhân vật stickman trắng tối giản đứng trong bối cảnh 3D điện ảnh ánh sáng tương phản mạnh (moody cinematic lighting, shallow depth of field, warm/cool rim light, bloom)."
            )
            scene_count_hint = "Chia thành 5 đến 8 phân cảnh chặt chẽ."
        elif style_id == "b6_meme_story":
            style_hint = (
                "Phong cách chuẩn vàng B6 Meme Story Animation (Sample 1 Portrait): "
                "NHÂN VẬT: đầu tròn vẽ tay bằng cọ sơn mờ (matte painted), nét mực đen dày không đều (irregular pressure-varying ink), "
                "tay chân dạng que nét mực dày đậm (heavy single painted stick limbs, KHÔNG vẽ tay thịt), biểu cảm meme bất đối xứng cực hài hước, có trang phục/đạo cụ bám sát nội dung. "
                "BỐI CẢNH: thế giới vẽ tay nhiều lớp có chiều sâu kiểu tranh gouache/sơn mờ ấm áp, ánh sáng mềm mại, bóng đổ nhẹ — TUYỆT ĐỐI KHÔNG viết 'minimalist background' hay nền trắng trơn. "
                "Mỗi visual_prompt phải mô tả rõ hành động kịch tính, bố cục tiền cảnh-hậu cảnh và cảm xúc nhân vật."
            )
            scene_count_hint = "Chia thành 5 đến 8 phân cảnh chặt chẽ."
        else:
            style_hint = f"Phong cách {style_id}, hình ảnh rõ nét, dễ nhìn trên màn hình nhỏ, giữ nhất quán nhân vật."
            scene_count_hint = "Chia thành 5 đến 8 phân cảnh chặt chẽ."
        sys_prompt = (
            "Bạn là đạo diễn kịch bản video ngắn chuyên nghiệp cho TikTok/Shorts/Reels.\n"
            "Hãy trả về DUY NHẤT một mảng JSON hợp lệ (không thêm lời giải thích ngoài JSON), gồm các phân cảnh.\n"
            "Mỗi phần tử JSON phải có đúng các trường:\n"
            '- "scene_index": số thứ tự bắt đầu từ 1\n'
            '- "narration": lời thoại tiếng Việt tự nhiên, súc tích, dễ đọc bằng TTS\n'
            '- "visual_prompt": mô tả hình ảnh tiếng Anh chi tiết, bám sát lời kể, bố cục rõ trên màn hình nhỏ\n'
            '- "sfx_hint": gợi ý hiệu ứng âm thanh ngắn (vd: whoosh, pop, vine boom, dramatic hit, record scratch)\n'
            '- "is_hook": true cho cảnh 1 (mở đầu hút mắt), false cho các cảnh còn lại\n'
        )
        user_prompt = (
            f"Chủ đề: {prompt}\n"
            f"Thời lượng mục tiêu: {duration} | Tỉ lệ khung: {aspect_ratio}\n"
            f"{style_hint}\n"
            f"{scene_count_hint}"
        )

        def _call() -> str:
            resp = self._client.models.generate_content(
                model=model,
                contents=f"{sys_prompt}\n\n{user_prompt}",
            )
            return resp.text or ""

        raw = run_with_timeout(_call, TIMEOUT_SCRIPT_GEN, model, cancel_token)
        parsed = _extract_json_block(raw)
        if isinstance(parsed, dict) and "scenes" in parsed:
            parsed = parsed["scenes"]
        if not isinstance(parsed, list) or not parsed:
            raise AITaskError(model, "unknown", "AI không trả về danh sách phân cảnh JSON hợp lệ.")

        scenes: list[dict[str, Any]] = []
        for idx, item in enumerate(parsed, start=1):
            scenes.append(
                {
                    "scene_index": int(item.get("scene_index", idx)),
                    "narration": str(item.get("narration", "")).strip(),
                    "visual_prompt": str(item.get("visual_prompt", "")).strip(),
                    "sfx_hint": str(item.get("sfx_hint", "pop")).strip(),
                    "is_hook": bool(item.get("is_hook", idx == 1)),
                }
            )
        return scenes

    def rewrite_scene(
        self,
        narration: str,
        instruction: str,
        model: str,
        cancel_token: CancelToken | None = None,
    ) -> str:
        prompt = (
            "Viết lại câu lời thoại tiếng Việt sau sao cho tự nhiên, cuốn hút khi đọc voice-over. "
            "Chỉ trả về duy nhất câu lời thoại mới, không thêm ngoặc kép hay giải thích.\n"
            f"Lời thoại cũ: {narration}\n"
            f"Yêu cầu chỉnh sửa: {instruction or 'Ngắn gọn, giàu cảm xúc và dễ nghe hơn.'}"
        )

        def _call() -> str:
            resp = self._client.models.generate_content(model=model, contents=prompt)
            return (resp.text or "").strip().strip('"')

        return run_with_timeout(_call, TIMEOUT_SCRIPT_GEN, model, cancel_token)

    def generate_image(
        self,
        visual_prompt: str,
        output_path: Path,
        model: str,
        ref_paths: list[str] | None = None,
        aspect_ratio: str = "9:16",
        style_id: str = "",
        cancel_token: CancelToken | None = None,
    ) -> Path:
        """Generate a scene image (supports reference images for Character/Product/Background consistency).

        Hard timeout: TIMEOUT_IMAGE_GEN (240 seconds = 4 minutes).
        """
        from google.genai import types
        from PIL import Image

        output_path.parent.mkdir(parents=True, exist_ok=True)
        contents: list[Any] = []
        for rp in ref_paths or []:
            if rp and Path(rp).is_file():
                contents.append(Image.open(rp))

        if style_id == "ricks_3d_cinematic":
            style_lock = (
                "RicksClips3000 3D cinematic stickman aesthetic: minimalist smooth white stickman / bean-bodied character "
                "inside a richly modeled 3D environment with dramatic moody volumetric lighting, warm/cool rim light, "
                "shallow depth of field (DOF), soft bloom, and cinematic ACES color grading. NO text or watermarks. "
            )
        elif style_id == "b6_meme_story":
            style_lock = (
                "STRICTLY MATCH THE EXACT ART STYLE OF THE PROVIDED REFERENCE IMAGES (B6 Meme Story Animation, Sample 1): "
                "hand-painted matte gouache illustration with rich layered depth background world (NEVER blank or minimalist white background), "
                "soft warm painted light, subtle bloom, pale colored contact shadows; "
                "expressive round-headed meme stickman characters with irregular pressure-varying dark ink outlines, "
                "visibly heavy single painted stick arm/leg strokes (NO realistic fleshy forearms), "
                "unified painted head/body brushwork, funny asymmetric meme facial expressions, period costumes/props matching the story. "
                "NO text, NO captions, NO watermarks inside the artwork. "
            )
        else:
            style_lock = (
                "Keep character, product, and background strictly consistent with the provided reference images. "
                "High clarity, bold readable composition for mobile screens. NO text or watermarks inside the image. "
            )

        full_prompt = f"Aspect ratio {aspect_ratio}. {style_lock}Scene action & composition: {visual_prompt}"
        contents.append(full_prompt)

        def _call() -> bytes:
            resp = self._client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
            )
            for cand in getattr(resp, "candidates", []) or []:
                for part in getattr(cand.content, "parts", []) or []:
                    inline = getattr(part, "inline_data", None)
                    if inline and getattr(inline, "data", None):
                        return inline.data
            raise RuntimeError("Model không trả về dữ liệu ảnh (inline_data trống).")

        img_bytes = run_with_timeout(_call, TIMEOUT_IMAGE_GEN, model, cancel_token)
        output_path.write_bytes(img_bytes)
        return output_path

    def generate_veo_hook(
        self,
        visual_prompt: str,
        output_path: Path,
        model: str,
        aspect_ratio: str = "9:16",
        cancel_token: CancelToken | None = None,
    ) -> Path:
        """Generate high-motion opening hook video via Gemini Veo API (Hybrid strategy)."""
        from google.genai import types

        output_path.parent.mkdir(parents=True, exist_ok=True)

        def _call() -> Path:
            op = self._client.models.generate_videos(
                model=model,
                prompt=visual_prompt,
                config=types.GenerateVideosConfig(aspect_ratio=aspect_ratio),
            )
            while not op.done:
                if cancel_token and cancel_token.is_cancelled:
                    raise RuntimeError("Đã hủy Veo theo yêu cầu người dùng.")
                time.sleep(5)
                op = self._client.operations.get(op)

            videos = getattr(op.response, "generated_videos", None) or []
            if not videos:
                raise RuntimeError("Gemini Veo không trả về video nào.")
            video_file = videos[0].video
            self._client.files.download(file=video_file)
            video_file.save(str(output_path))
            return output_path

        return run_with_timeout(_call, TIMEOUT_VEO_GEN, model, cancel_token)

    def generate_publish_meta(
        self,
        prompt: str,
        scenes: list[dict[str, Any]],
        model: str,
        cancel_token: CancelToken | None = None,
    ) -> dict[str, str]:
        script_summary = "\n".join(f"- Cảnh {s['scene_index']}: {s['narration']}" for s in scenes)
        req = (
            "Hãy tạo tiêu đề video ngắn thật thu hút và mô tả kèm 5 hashtag tiếng Việt phù hợp TikTok/Shorts/Reels.\n"
            'Trả về DUY NHẤT JSON: {"title": "...", "description": "..."}\n'
            f"Chủ đề: {prompt}\nKịch bản:\n{script_summary}"
        )

        def _call() -> str:
            resp = self._client.models.generate_content(model=model, contents=req)
            return resp.text or ""

        raw = run_with_timeout(_call, TIMEOUT_SCRIPT_GEN, model, cancel_token)
        data = _extract_json_block(raw)
        return {
            "title": str(data.get("title", prompt[:60])).strip(),
            "description": str(data.get("description", "")).strip(),
        }

    def analyze_channel_and_ideas(
        self,
        metadata: dict[str, Any],
        transcript: str,
        model: str,
        cancel_token: CancelToken | None = None,
    ) -> str:
        req = (
            "Bạn là chuyên gia phân tích kênh YouTube/TikTok Shorts.\n"
            "Dựa vào thông tin video đối thủ dưới đây, hãy trình bày bằng Tiếng Việt:\n"
            "1. Phân tích điểm hút mắt (Hook), nhịp kể và lý do video giữ chân người xem.\n"
            "2. Đề xuất 5 ý tưởng video mới đột phá hơn (mỗi ý tưởng 1 dòng rõ ràng để đưa thẳng vào sản xuất).\n\n"
            f"Tiêu đề: {metadata.get('title', '')}\n"
            f"Kênh: {metadata.get('uploader', '')} | Lượt xem: {metadata.get('view_count', 'N/A')}\n"
            f"Mô tả: {(metadata.get('description', '') or '')[:600]}\n"
            f"Phụ đề / Nội dung trích xuất:\n{transcript[:2500]}"
        )

        def _call() -> str:
            resp = self._client.models.generate_content(model=model, contents=req)
            return (resp.text or "").strip()

        return run_with_timeout(_call, TIMEOUT_SCRIPT_GEN, model, cancel_token)


class OpenAIClient:
    """Optional OpenAI client for listing models and text generation."""

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise AITaskError("OpenAI", "auth", "Chưa cấu hình OpenAI API Key.")
        from openai import OpenAI

        self._client = OpenAI(api_key=api_key)

    @staticmethod
    def list_models(api_key: str) -> list[str]:
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        names = [m.id for m in client.models.list().data if any(k in m.id.lower() for k in ("gpt", "o1", "o3", "o4"))]
        return sorted(set(names))

    def generate_text(self, prompt: str, model: str, cancel_token: CancelToken | None = None) -> str:
        def _call() -> str:
            resp = self._client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
            )
            return (resp.choices[0].message.content or "").strip()

        return run_with_timeout(_call, TIMEOUT_SCRIPT_GEN, model, cancel_token)
