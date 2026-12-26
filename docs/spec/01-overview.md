# 01 · Theo dõi giá điện thoại qua thời gian

**Câu hỏi người xem cần trả lời** — Với đúng cấu hình tôi chọn, cửa hàng nào còn bán, giá ghi nhận trong ngày là bao nhiêu và đã thay đổi thế nào?

**Câu hỏi của đồ án Big Data** — Khi mỗi ngày có thêm HTML, làm thế nào để trả lời câu hỏi trên mà vẫn giữ được lịch sử, kiểm tra được nguồn và chỉ làm lại phần thực sự bị ảnh hưởng?

## Phạm vi bản đầu

Người xem tìm model tại một thị trường, chọn ngày, mở trang chi tiết, chọn cấu hình và xem đường giá từng cửa hàng. Chỉ có **hai màn hình, ba UC, một biểu đồ chính**. Người vận hành phụ trách kiểm tra đầu vào, theo dõi lỗi và phục hồi dữ liệu qua báo cáo kỹ thuật. Không mở thêm màn hình quản trị trong bản này.

| Quyết định về phạm vi | Hệ quả đối với dữ liệu |
|---|---|
| Điện thoại tại Việt Nam, Mỹ, Hàn Quốc | Tách VND, USD, KRW. Mỗi lần lọc và xếp hạng chỉ xét một thị trường |
| Một mã nội bộ cho mỗi model | Một thẻ trên danh sách. Chọn dung lượng, màu và biến thể RAM khi cần trước khi so sánh |
| Lịch sử theo cửa hàng và cấu hình | Giữ từng lần quan sát. Phân biệt giá hiển thị theo ngày với bằng chứng thô |
| Có ảnh đại diện và sản phẩm liên quan | Trích URL từ HTML đã có, ghi nguồn. Chưa quyết định tải, lưu bản sao hay phục vụ ảnh từ xa |
| Spark dùng để so sánh hai hướng lưu trữ | Đánh giá cả tính đúng và chi phí trên cùng dữ liệu. Kiến trúc cuối cùng còn mở |

Ngoài phạm vi bản này gồm định giá tự động, dự báo, giao dịch mua hàng, so sánh quy đổi xuyên quốc gia, thuế, vận chuyển và laptop trên giao diện. Giữ lại raw của những nhóm khác. Mục tiêu 60 ngày trong [đề xuất gốc](../documents/proposals/) là mục tiêu thu thập. Số ngày từng sản phẩm có giá hợp lệ phải đo riêng.

## Một ví dụ xuyên suốt

Ngày 14/12/2026, mẫu HONOR 400 5G 12GB 512GB ở CellphoneS ghi 11.490.000 VND và trạng thái hết hàng. Nếu truy vấn “rẻ nhất” chỉ lấy số nhỏ nhất thì người xem có thể chọn một máy không mua được. Hệ thống phải giữ nguyên bằng chứng, cho biết trạng thái, loại mức giá ấy khỏi xếp hạng còn hàng và giải thích được quyết định khi truy ngược. Xem [dữ liệu](02-data.md), [quy tắc](03-business.md) và [truy vấn](04-queries.md).

## Câu hỏi nghiên cứu và bằng chứng cần thu

| Câu hỏi | Giữ cố định | Bằng chứng để trả lời |
|---|---|---|
| RQ-01. lxml + XPath có đọc đúng và nhanh hơn bộ đọc hiện tại? | Cùng HTML, trường đích, quy tắc giải nghĩa và máy | EXP-01, chênh lệch theo từng trường trên mẫu đã gán nhãn, thời gian và RAM |
| RQ-02. Delta đáng dùng trong trường hợp nào? | Spark, khóa, dữ liệu, phép biến đổi, truy vấn và đầu ra | EXP-02, số file và byte đọc/ghi lại khi thêm mới, sửa muộn, chạy lại và phục hồi |
| RQ-03. Chia việc đồng thời và xử lý tăng dần tiết kiệm bao nhiêu? | Cùng trạng thái cuối, tài nguyên được ghi rõ | EXP-03, đối chiếu kết quả với lần dựng toàn bộ, số trang phải parse, thời gian và chi phí |
| RQ-04. Dữ liệu tăng ảnh hưởng gì đến truy vấn? | Cùng Q-01…Q-06, tham số và phiên bản dữ liệu | Phép đo truy vấn ở [BD-05](06-requirements.md), ghi riêng khi đang cập nhật |

## Khoảng cách từ hiện trạng đến nghiệm thu

- [Bộ chạy theo ngày](../code/e2e_day_pilot/run_day.py) đọc SQLite theo lô. [Gold thử nghiệm](../code/gold_pilot/build_gold.py) nhận một số đầu ra Silver, có khóa phụ thuộc request. Cần kiểm chứng việc gán mã bền vững và tránh ghép nhầm.
- [Dashboard thử nghiệm](../code/phase1_dashboard/app.py) có tìm kiếm và lịch sử quan sát. Cần kiểm chứng các bộ lọc, giá đại diện, lịch đầy đủ cả ngày thiếu cùng sáu truy vấn của bản mới.
- [Thử nghiệm 15/11](../documents/reports/ket_qua_thu_spark_delta_duckdb_20261115.md) bắt đầu sau khi parse cho nhánh Spark. Thời gian cũ chưa trả lời RQ-01…03.

**Đích nghiệm thu** — Dựng lại từ cùng đầu vào cho kết quả nghiệp vụ tương đương, nhập lại không trùng, truy được từng giá đến HTML và khôi phục được sau lỗi. Các ca nghiệp vụ, dữ liệu và vận hành cần có bằng chứng độc lập trong [ma trận](09-traceability.md). Chỉ chọn kiến trúc sau khi đánh giá cả hai hướng. Nếu thiếu bằng chứng thì ghi rõ chưa kết luận.
