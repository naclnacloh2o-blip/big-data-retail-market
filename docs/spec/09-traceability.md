# 09 · Ma trận truy vết và nghiệm thu

**Trạng thái chung — chưa chạy theo đặc tả này.** Đọc từng hàng từ trái sang phải để tìm ca cần kiểm tra khi một yêu cầu đổi. Mã chỉ tới [nghiệp vụ](03-business.md), [truy vấn](04-queries.md), [hợp đồng và chất lượng](05-data-contracts.md), [yêu cầu Big Data](06-requirements.md) và [thực nghiệm](08-experiments.md).

## Người xem và truy vấn

| UC | Yêu cầu | Quy tắc | Truy vấn | Điều kiện nghiệm thu | Ca kiểm tra | Bằng chứng cần nộp |
|---|---|---|---|---|---|---|
| UC-01 | FR-01.01, FR-01.02 | BR-01, BR-06, BR-09 | Q-01 | AC-01.01 | TC-01.03, TC-01.04 | Danh sách ID và bộ lọc nguồn, tiền tệ, ngày |
| UC-01 | FR-01.03 | BR-02, BR-05, BR-08 | Q-01 | AC-01.02 | TC-01.02 | Thứ tự, cặp giá gốc và giá trị thiếu |
| UC-01 | FR-01.04 | BR-01, BR-02, BR-11 | Q-01 | AC-01.01 | TC-01.01 | Một thẻ, offer tạo giá từ và ảnh |
| UC-02 | FR-02.01, FR-02.02 | BR-01, BR-11 | Q-02 | AC-02.01, AC-02.03 | TC-02.01, TC-02.03, TC-02.05 | ID cấu hình, ảnh, tổ hợp không tồn tại |
| UC-02 | FR-02.03 | BR-03, BR-05, BR-07, BR-09 | Q-03 | AC-02.01, AC-02.02 | TC-02.01, TC-02.02 | Giá theo cửa hàng, loại giá và trạng thái |
| UC-02 | FR-02.04 | BR-06, BR-10 | Q-04 | AC-02.03 | TC-02.04, TC-02.05 | Danh sách thứ tự ID gợi ý và tập rỗng |
| UC-03 | FR-03.01 | BR-03, BR-05, BR-07, BR-09, BR-12 | Q-05 | AC-03.01, AC-03.03 | TC-03.01, TC-03.03, TC-03.07 | Điểm ngày, trạng thái mới nhất, kết quả replay |
| UC-03 | FR-03.02 | BR-04 | Q-05 | AC-03.02 | TC-03.02 | Ngày thiếu của từng chuỗi |
| UC-03 | FR-03.03 | BR-03, BR-05, BR-07 | Q-06 | AC-03.04 | TC-03.04, TC-03.06 | Tổng, số điểm, min, max và ngày gần nhất |
| UC-03 | FR-03.04 | BR-03 | Q-05 | AC-03.05 | TC-03.05 | Mã điểm → quan sát → request → hash và vị trí |

## Từ yêu cầu hệ thống tới phép đo

| Yêu cầu | Hợp đồng và kiểm tra | AC / TC hệ thống | Thực nghiệm liên quan | AC thực nghiệm | Ca thực nghiệm |
|---|---|---|---|---|---|
| BD-01 | DC-01, DC-02, DC-11, DQ-02 | AC-BD-01, TC-BD-01 | EXP-02 | AC-EXP-06 | TC-EXP-07 |
| BD-02 | DC-01, DC-02, DC-07, DC-10, DQ-01, DQ-03 | AC-BD-02, TC-BD-02 | EXP-01, EXP-03 | AC-EXP-01, AC-EXP-02 | TC-EXP-01, TC-EXP-08 |
| BD-03 | DC-07, DC-08, DC-11, DQ-08 | AC-BD-03, TC-BD-03 | EXP-02, EXP-03 | AC-EXP-02, AC-EXP-03, AC-EXP-04 | TC-EXP-02, TC-EXP-03, TC-EXP-04, TC-EXP-05 |
| BD-04 | DC-03, DC-04, DC-05, DC-06, DC-09, DQ-04, DQ-05, DQ-06, DQ-07, DQ-09 | AC-BD-04, TC-BD-04 | EXP-01, EXP-02 | AC-EXP-01, AC-EXP-06 | TC-EXP-01, TC-EXP-07 |
| BD-05 | DC-08, QC-01, QC-02, QC-03, QC-04, QC-05, QC-06 | AC-BD-05, TC-BD-05 | EXP-02 và đo riêng Q-01…06 | AC-EXP-05, AC-EXP-06 | TC-EXP-06, TC-EXP-07 |
| BD-06 | DC-11, DQ-02, DQ-08 | AC-BD-06, TC-BD-06 | EXP-02, EXP-03 | AC-EXP-02, AC-EXP-05 | TC-EXP-06, TC-EXP-08 |

Các vấn đề OBS và quy tắc dự kiến DQR trong [kiểm kê](02-data.md) dẫn tới các phép kiểm sau.

| Vấn đề quan sát | Quy tắc đầu vào | Nơi kiểm chứng |
|---|---|---|
| OBS-01, OBS-07, OBS-08 | DQR-01, DQR-02 | DQ-01, DQ-02, TC-BD-02 |
| OBS-02, OBS-03, OBS-04, OBS-09 | DQR-03, DQR-05 | DQ-03, DQ-04, DQ-07, TC-02.01 |
| OBS-05, OBS-06 | DQR-04, DQR-06, DQR-07, DQR-10 | DQ-05, DQ-06, TC-03.02, TC-01.04 |
| OBS-10 | DQR-03 | DQ-09, TC-02.05 |
| Kiểm soát chạy lại | DQR-08, DQR-09 | DQ-08, TC-BD-03 |

## Ghi kết quả sau khi triển khai

Mỗi ca có một bản ghi gồm ID, phiên bản yêu cầu, run_id, hash bộ đầu vào, môi trường, kết quả kỳ vọng và thực nhận, trạng thái, đường dẫn bằng chứng, người kiểm tra và ngày. Phân biệt chưa chạy, bị chặn, đạt và không đạt. Chỉ ghi đạt nếu có bằng chứng đúng phiên bản. Khi thay BR hoặc DC, tìm các hàng liên quan để chạy lại và giữ kết quả cũ theo phiên bản.

## Phần mở rộng D15

- BD-01, AC-BD-01, TC-BD-01 và EXP-02 kiểm tra ứng dụng mới đọc đúng bản đã ghi sau khi ứng dụng cũ kết thúc.
- BD-06, AC-BD-06, TC-BD-06 và EXP-03 kiểm tra phân bố task, phục hồi executor và lỗi kết nối kho riêng biệt. Giữ sơ đồ các máy, vị trí lưu và log phục hồi theo [chương 08, mục 12](08-experiments.md).
