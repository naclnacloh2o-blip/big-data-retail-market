## ADDED Requirements

### Requirement: Giữ bằng chứng và phân biệt dữ liệu lỗi
Pipeline SHALL giữ dấu vết nguồn, request, thời điểm và vị trí của từng giá, kiểm tra body và phân biệt lỗi với hết hàng theo BD-01, BD-02 và BD-04.

#### Scenario: Trang ngừng kinh doanh có giá gợi ý
- **WHEN** HTML có thông báo ngừng kinh doanh trong vùng bán chính và một giá trong khu vực gợi ý
- **THEN** kết quả giữ trạng thái và không dùng giá gợi ý cho máy chính

#### Scenario: Hash không khớp
- **WHEN** hash sau giải nén khác bằng chứng gốc
- **THEN** ghi lỗi truy vết được, cách ly request và chặn công bố phần bị ảnh hưởng

### Requirement: Chỉ xử lý lại phần bị ảnh hưởng
Pipeline SHALL bảo toàn kết quả tương đương dựng toàn bộ khi nạp tăng dần hoặc chạy lại theo BD-03.

#### Scenario: Nạp lại đúng lô và phiên bản
- **WHEN** chạy lại một lô đã thành công, đầu ra còn nguyên và phiên bản không đổi
- **THEN** không parse lại request thành công, không tăng số quan sát và không thay đổi lịch sử

#### Scenario: Cùng HTML xuất hiện ngày khác
- **WHEN** hai request khác ngày có cùng nội dung và cùng giá hợp lệ
- **THEN** giữ hai quan sát và hai điểm ngày kể cả khi tái dùng kết quả parse

#### Scenario: Bổ sung ngày cũ
- **WHEN** nạp một request đến muộn
- **THEN** tính lại ngày và chỉ số phụ thuộc rồi đối chiếu với lần dựng đủ trên cùng tập đầu vào

### Requirement: Xuất bản nhất quán và kiểm chứng hai phương án
Hệ thống SHALL phục vụ phiên bản đã kiểm tra theo BD-05 và BD-06. Đánh giá lxml, lưu trữ và mức song song phải tách theo EXP-01, EXP-02 và EXP-03.

#### Scenario: Dừng trước khi công bố
- **WHEN** lần cập nhật dừng sau khi ghi dữ liệu nhưng chưa hoàn tất kiểm tra
- **THEN** người xem vẫn đọc bản cũ và chạy phục hồi cho kết quả tương đương dựng sạch

#### Scenario: Kết quả hai nhánh khác nhau
- **WHEN** Parquet và Delta trả khác tập giá hoặc truy vết trên cùng đầu vào
- **THEN** lưu sai khác và dừng kết luận về hiệu năng cho đến khi hai đầu ra đáp ứng cùng hợp đồng
