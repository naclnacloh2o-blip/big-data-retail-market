# Đề xuất · Lịch sử giá điện thoại và đánh giá xử lý tăng dần

**Trạng thái dự thảo, chờ duyệt.** [Bộ tài liệu 01–15](../../../docs/spec/README.md) là điểm bắt đầu.

## Why

Một trang có thể chứa nhiều giá, từ nhiều cấu hình, thậm chí giá của máy khác. Một giá trên biểu đồ phải trả lời được máy nào, cửa hàng nào, ngày nào và căn cứ nào. Khi thêm ngày mới cần kiểm tra lượng công việc thực sự phải làm lại.

## What Changes

- Đặc tả danh sách và trang chi tiết theo ngày, ba thị trường, tiền tệ gốc.
- Định nghĩa phép đối chiếu kết quả, tính tăng dần và khả năng phục hồi cho hai kiến trúc.
- Giữ nguyên [đề xuất tổ chức lại nền tảng](../reorganize-retail-platform/proposal.md). D03 và D07 theo [sổ quyết định mới](../../../docs/spec/10-decisions.md) vẫn chờ A/B.

## Capabilities

- [phone-price-history](specs/phone-price-history/spec.md) bao phủ UC-01…03 và Q-01…06.
- [retail-data-processing](specs/retail-data-processing/spec.md) bao phủ BD-01…06 và EXP-01…03.

## Duyệt từng phần

Áp dụng [D14 và phiếu duyệt](../../../docs/spec/10-decisions.md#d14) cho cả các bổ sung sau này. Tách trạng thái người dùng xác nhận khỏi việc cô duyệt do người dùng báo lại. Chương 11–15 giải thích lựa chọn, API, trường, code và cách bảo vệ từng quyết định. Các ví dụ chưa phải kết quả thực nghiệm.

## Impact

Chỉ bổ sung tài liệu. Chưa áp dụng thay đổi vào API, dữ liệu, dịch vụ hay môi trường. Xem [thiết kế](design.md) và [danh sách duyệt](tasks.md).
