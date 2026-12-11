# AGENTS.md — Quy tắc vận hành bắt buộc

1. **Sửa trực tiếp trên mã nguồn gốc và bản đang dùng.** Chỉ build file `.exe`, file `.zip` hoặc bộ cài khi người dùng yêu cầu rõ ràng.
2. **Minh bạch tệp tin:** Luôn báo trước tên tệp và đường dẫn đầy đủ trước khi lưu, ghi đè hoặc xuất file. Xin duyệt trước khi tạo tệp tạm để chỉnh sửa; làm xong phải dọn sạch hoặc báo cáo danh sách tệp còn dư.
3. **Báo lỗi & Bảo mật:** Mọi lỗi đều phải hiển thị rõ trên giao diện và ghi vào file log hiện có (`app/data/logs/studio.log`). Tuyệt đối giữ kín API key, mật khẩu và dữ liệu nhạy cảm — không bao giờ in ra log hoặc màn hình.
4. **Rõ ràng trạng thái & Chi phí:** Ghi rõ mục nào đã sẵn sàng, mục nào thiếu gì (kèm nút tải/cài), và mục nào tốn phí ở bước nào, của dịch vụ nào.
5. **Đồng bộ tính năng:** Mọi thao tác mới (như chọn nhanh giọng đọc/model AI) phải được đưa vào đầy đủ các màn hình liên quan, không để rời rạc chỉ nằm trong Cài đặt.
6. **Cô lập dữ liệu:** Toàn bộ dự án, thư viện, nhật ký và cấu hình nằm gọn trong `app/data`. Loại trừ `app/data` khi xuất gói ZIP bàn giao.
