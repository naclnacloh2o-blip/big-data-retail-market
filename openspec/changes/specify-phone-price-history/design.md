# Thiết kế để duyệt

## Context

Dùng [kiểm kê](../../../docs/spec/02-data.md) làm căn cứ chọn mẫu. Mã Gold hiện tại có thể phụ thuộc request, trong khi giao diện cần mã model bền vững. Chưa có số đo cho hai kiến trúc trên cùng quy trình.

## Decisions

- D02, D06 và D12 xác định dữ liệu cần giữ. [Hợp đồng](../../../docs/spec/05-data-contracts.md) tách bằng chứng, lần quan sát, chào bán và kết quả ngày.
- D05 so sánh hai parser trước khi thêm quy tắc DOM. D03, D07 để mở. [Hai thiết kế](../../../docs/spec/07-design.md) dùng cùng định nghĩa đầu ra và [giao thức](../../../docs/spec/08-experiments.md).
- Chỉ công bố sau đối soát. Ghi phiên bản theo từng bộ bảng, giữ con trỏ cũ khi lỗi. [Yêu cầu vận hành](../../../docs/spec/06-requirements.md) nêu các điểm ngắt cần thử.

## Risks and open questions

Ghép nhầm SKU, gán sai ngày, giá có điều kiện hoặc ảnh sai màu làm thay đổi kết quả truy vấn. Phải duyệt [các câu hỏi mở](../../../docs/spec/10-decisions.md) và kiểm tra [ma trận](../../../docs/spec/09-traceability.md). Chưa chuyển dữ liệu thật. Khi lập kế hoạch chuyển cần ánh xạ khóa cũ, đọc song song trên bản sao, đối chiếu và thử quay lại bản công bố cũ.
