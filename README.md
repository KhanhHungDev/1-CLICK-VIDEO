# 1 CLICK VIDEO Studio

Ứng dụng Desktop (PySide6) tự động hóa quy trình sản xuất YouTube Shorts / TikTok / Reels với đa dạng engine dựng hình:
- **RicksClips 3D Remotion (`engines/ricks-remotion-3d/`)**: Dựng cảnh 3D bằng **Three.js + Remotion** kết hợp nhân vật 2D Rig động (`DynamicStickman2D`), ánh sáng Warm vs Cool, phụ đề từng từ (word-level sync) và lip-sync theo biên độ giọng nói.
- **B6 Meme Story Animation (`engines/stickman-video-director/`)**: Engine Node.js dựng nhân vật meme 2D kèm kho 774 SFX/BGM.
- **Hybrid Cinematic**: Kết hợp Gemini Veo Hook + ảnh AI Ken Burns.
- **Giọng đọc tiếng Việt Offline (`VieNeu-TTS v3 Turbo`)**: Hỗ trợ giọng preset (`Hải Đăng`, `Trúc Ly`, `Thiện Minh`,...) và nhân bản giọng (Voice Cloning) với chế độ **Strict No-Fallback** & **HF Offline Cache**.
- **Căn phụ đề chính xác (`faster-whisper` / `whisperX`)**: Tự động khớp từng cụm 1–2 từ theo giọng đọc và kiểm tra vùng an toàn 9:16.

## Cài đặt tự động trên Windows

Clone repo hoặc giải nén bản tải từ GitHub, rồi mở PowerShell tại thư mục gốc.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Install-Studio.ps1
.\.venv\Scripts\python.exe main.py
```

Trình cài dùng WinGet khi thiếu Python 3.12, Node.js/npm hoặc FFmpeg. Cần mạng để tải công cụ và thư viện. Nếu thiếu WinGet, cài [App Installer](https://apps.microsoft.com/detail/9nblggh4nns1) hoặc dùng hướng dẫn thủ công. Trong Studio, vào **Cài đặt** để nhập khóa Gemini của bạn và chuẩn bị model TTS. Lỗi cài được ghi trong `app/data/logs/studio.log`.

## Cài thủ công

1. **Môi trường Python (khuyến nghị Python 3.12):**
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Binaries (không đẩy lên GitHub do giới hạn dung lượng):**
   Đặt `ffmpeg.exe`, `ffprobe.exe` (FFmpeg Essentials) và `node.exe` (Node.js v20+) vào thư mục `bin/` (hoặc cài vào system `PATH`).

3. **Cài đặt Engine Remotion 3D:**
   ```powershell
   npm.cmd --prefix engines/ricks-remotion-3d ci
   ```

4. **Chạy ứng dụng:**
   ```powershell
   python main.py
   ```

## Lưu ý bảo mật & Dữ liệu
- Toàn bộ khóa API (Gemini, OpenAI) được mã hóa bằng **Windows DPAPI** theo tài khoản Windows hiện tại.
- Toàn bộ dữ liệu dự án, SQLite DB (`studio.db`), log (`app/data/logs/studio.log`), file xuất (`app/data/exports/`) và model cache (`app/data/cache/`) nằm gọn trong `app/data/` và đã được loại trừ khỏi Git qua `.gitignore`.
- Trên máy mới, vào **Cài đặt** để kiểm tra công cụ, nhập lại khóa Gemini và chọn model. VieNeu-TTS cần có cache mô hình trước khi bật chế độ ngoại tuyến.
- Các thao tác tạo nội dung trong Studio hiện gọi Gemini. OpenAI có phần cấu hình và liệt kê model. Chi phí văn bản, ảnh và Veo phụ thuộc model và gói tài khoản. Xem [bảng giá Gemini API](https://ai.google.dev/gemini-api/docs/pricing).

## Bàn giao và nguồn phụ thuộc

- [Tài liệu bàn giao DOCX](BAN_GIAO_1_CLICK_VIDEO.docx) mô tả quy trình sản xuất, Batch, các engine, vị trí dữ liệu và cách kiểm tra bản cài.
- [Stickman Video Director](https://github.com/kaomei/stickman-video-director) cung cấp runtime B6 và thư viện âm thanh. Bản mã Studio giữ các tài nguyên B6 dùng khi chạy. Xem [giấy phép engine](engines/stickman-video-director/LICENSE) và [ghi công âm thanh](engines/stickman-video-director/skills/directing-stickman-videos/assets/b-audio-library/CREDITS.md).
- [Remotion](https://github.com/remotion-dev/remotion) và [Three.js](https://github.com/mrdoob/three.js) được cài theo lockfile của engine 3D. Xem [điều khoản sử dụng Remotion](https://www.remotion.dev/docs/license).
- [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS), [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [WhisperX](https://github.com/m-bain/whisperX), [yt-dlp](https://github.com/yt-dlp/yt-dlp) và [auto-editor](https://github.com/WyattBlue/auto-editor) được cài qua `requirements.txt`.
