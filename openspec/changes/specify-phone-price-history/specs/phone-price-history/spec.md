## ADDED Requirements

### Requirement: Một model trên danh sách theo ngày
Hệ thống SHALL trả tối đa một thẻ mỗi model đã xác minh trong thị trường được chọn, kèm cấu hình và cửa hàng của giá từ đủ điều kiện. Tham chiếu UC-01 và Q-01.

#### Scenario: Có giá thấp hơn nhưng hết hàng
- **WHEN** cùng cấu hình tại A còn hàng giá 20 triệu VND và B hết hàng giá 18 triệu VND
- **THEN** thẻ ghi giá từ 20 triệu VND tại A và không dùng 18 triệu để xếp hạng

#### Scenario: Thiếu cơ sở tính biến động
- **WHEN** thẻ không có cặp giá hợp lệ của cùng chào bán theo BR-08
- **THEN** biến động hiển thị chưa đủ dữ liệu và không được tính là 0%

### Requirement: Đổi cấu hình trong trang chi tiết
Hệ thống SHALL giữ model, ngày và thị trường khi người dùng chọn cấu hình, cập nhật giá theo cửa hàng và lịch sử, tách điều kiện mua, hiển thị ảnh và khu vực sản phẩm liên quan theo UC-02 và Q-02 đến Q-04.

#### Scenario: Chuyển dung lượng
- **WHEN** đổi bản 256 GB sang bản 512 GB
- **THEN** giá và lịch sử chỉ thuộc bản 512 GB, giá thu cũ có nhãn riêng

#### Scenario: Không có gợi ý hoặc ảnh màu
- **WHEN** không có model khác phù hợp và thiếu ảnh đúng màu
- **THEN** trang vẫn hoạt động, ẩn gợi ý và dùng ảnh model đã duyệt hoặc ảnh giữ chỗ

### Requirement: Lịch sử có thể kiểm tra
Hệ thống SHALL hiển thị chuỗi ngày theo từng chào bán, giữ bằng chứng gốc và tính thống kê riêng trên điểm đủ điều kiện theo UC-03, Q-05 và Q-06.

#### Scenario: Hai lần thu và một ngày thiếu
- **WHEN** cùng offer có giá 20 triệu lúc 09h và 19,5 triệu lúc 15h rồi không có quan sát ngày hôm sau
- **THEN** ngày đầu hiển thị 19,5 triệu, giữ hai quan sát và để trống ngày sau

#### Scenario: Hết hàng trong khoảng xem
- **WHEN** chỉ có giá kèm trạng thái hết hàng
- **THEN** giữ trạng thái, số điểm mua hợp lệ bằng 0 và các mức thống kê trả null
