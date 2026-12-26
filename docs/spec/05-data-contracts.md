# 05 · Mô hình dữ liệu và hợp đồng giữa các bước

**Bản thiết kế để duyệt.** Các tên dưới đây là tên logic chung cho hai phương án lưu trữ. Chúng chưa phải lệnh tạo bảng hay thay đổi schema của kho cũ. Dùng cùng một nghĩa dữ liệu trước khi so tốc độ.

## Các khóa thường bị nhầm

| Câu hỏi | Khóa cần dùng | Ví dụ minh họa |
|---|---|---|
| Người xem click vào đâu? | product_id | P01 là iPhone 17 |
| Biểu đồ đang xét máy nào? | variant_id | V01 là P01 màu đen 256 GB. Bản trắng có mã khác |
| Cửa hàng đang bán máy đó theo điều kiện gì? | offer_id | O01 của nhà bán A tại VN, hàng mới, mua thường. Trả góp hoặc nhà bán B có điều kiện riêng |
| Bằng chứng đến từ lượt thu nào? | request_key và observation_id | Hai hôm liên tiếp có cùng số tiền vẫn có hai quan sát |
| Điểm nào được vẽ? | offer_id và business_date | Một kết quả cuối ngày hoặc trạng thái chưa đủ dữ liệu |

Một model có nhiều cấu hình. Một cấu hình có nhiều chào bán. Mỗi chào bán có thể có nhiều quan sát. Một request có thể chứa nhiều chào bán, nhiều giá và nhiều vị trí lặp lại cùng một giá. Quan sát chưa xác minh vẫn tồn tại trước khi gắn được offer.

## Hợp đồng logic đề xuất v0.1

Quy ước: các ID và mã là chuỗi, thời điểm là timestamp UTC, ngày là DATE, tiền là DECIMAL(20,2) đã kiểm tra độ chính xác trước khi chuyển, dung lượng chuẩn hóa theo GB, không dùng số thực nhị phân để cộng tiền. Dấu ? biểu thị được thiếu và cần lưu lý do khi ảnh hưởng truy vấn. Các bảng kết quả được đọc trong cùng một phiên bản công bố.

| ID và đối tượng | Một dòng đại diện cho | Khóa và trường chính | Bên dùng |
|---|---|---|---|
| DC-01 request | Một giao dịch HTTP đã ghi nhận | request_key = (source, market, request_id), run_id, requested_url, observed_at_utc, http_status?, raw_locator, raw_sha256?, category, body_status | Kiểm kê và parser |
| DC-02 evidence | Một trường ở một vị trí của lần trích xuất | evidence_id, request_key, parser_version, node_locator, field_name, method, raw_value?, markup_status, parent_locator? | Đối chiếu JSON-LD, RSC, DOM |
| DC-03 product | Một model đã được định danh | product_id, brand, model, display_name, category | Danh sách và chi tiết |
| DC-04 variant | Một cấu hình của model | variant_id, product_id, color?, storage_gb?, ram_gb?, verification_status | Bộ chọn, lọc cấu hình |
| DC-05 source_map | Một liên kết có hiệu lực từ nguồn đến đối tượng nội bộ | mapping_id, source, market, source_key, entity_type, target_id, match_status, evidence_id, valid_from, valid_to?, ruleset_version, reviewer? | Ghép model, cấu hình, offer xuyên ngày |
| DC-06 offer | Một chào bán cho cấu hình và điều kiện cụ thể | offer_id, variant_id, source, market, seller_id?, sale_condition, price_kind, identity_status | Lịch sử và so sánh |
| DC-07 observation | Một lần quan sát giá hoặc trạng thái | observation_id, request_key, offer_id?, observed_at_utc, price_raw?, price_amount?, currency?, availability, price_kind?, condition?, quality_status, evidence_ids, parser_version | Chọn giá ngày và kiểm toán |
| DC-08 daily_price | Trạng thái cuối ngày của một offer có quan sát | (offer_id, business_date), observation_id?, price_amount?, currency?, availability, comparison_eligible BOOL, reason?, candidate_ids, ruleset_version | Danh sách, chi tiết, chuỗi giá |
| DC-09 product_image | Một URL ảnh có bằng chứng | image_id, product_id, variant_id?, image_url, evidence_id, observed_at_utc, review_status | Ảnh đại diện hoặc ảnh màu |
| DC-10 issue | Một lỗi hoặc nghi vấn có thể truy lại | issue_id, request_key?, entity_ref, rule_id, severity, reason, evidence_ids, run_id | Báo cáo chất lượng |
| DC-11 processing_manifest | Một đơn vị công việc theo phiên bản | run_id, stage, input_ref, input_digest, version_set, state, output_ref?, counts, started_at, finished_at?, error? | Chạy lại, đối soát và công bố |

Dữ liệu thô nằm trong SQLite hoặc file gzip lịch sử. raw_locator chỉ đường tới dữ liệu đó. Với bản lịch sử thiếu khóa request, giữ định danh riêng theo nguồn và danh mục gốc, chưa nhập chung vào benchmark daily khi chưa xác minh liên kết. Trạng thái bán đề xuất gồm IN_STOCK, OUT_OF_STOCK, DISCONTINUED, PREORDER, UNKNOWN. Ngày không có quan sát được sinh khi nối lịch ở truy vấn.

## Cách nối dữ liệu và chống trùng

1. Giữ nguyên ID ngoài của từng nguồn. Gán mã nội bộ bền vững qua danh mục ánh xạ có phiên bản. Cùng chuỗi SKU ở hai hệ thống bán lẻ chưa đủ để ghép. Khi nguồn đổi URL phải kiểm tra lại liên kết.
2. So model, màu và dung lượng. Khi hai bên có RAM khác nhau, tách cấu hình. Thiếu RAM một bên cho phép xem xét nếu chỉ còn một lựa chọn phù hợp. Thiếu màu hoặc dung lượng giữ ở nhóm chưa rõ. Không ghép bắc cầu qua một bản thiếu RAM khi có nhiều khả năng.
3. Nếu chưa chắc cùng seller, có thể liên kết tạm cùng nguồn, thị trường, URL và cấu hình khi điều kiện không mâu thuẫn. Gắn nhãn tạm, giữ mọi lần gốc. Chỉ đưa vào so sánh chính thức khi đã xác minh. Các ánh xạ xung đột cùng thời gian hiệu lực phải chờ duyệt.
4. Đề xuất băm SHA-256 trên mảng JSON chuẩn hóa, phân biệt null và chuỗi rỗng. evidence_id dùng request_key, phiên bản parser, phương pháp, locator và trường. observation_id dùng request_key, parser_version, loại giá hoặc trạng thái và vị trí logic trong request. Gộp các vị trí đã xác minh trùng nghĩa bằng cách chọn locator chuẩn theo thứ tự cố định và lưu đủ evidence_ids. Không dùng đường dẫn máy hay thời điểm chạy làm khóa.
5. Khi parser đổi và vị trí dịch chuyển, thay tập quan sát của request bị ảnh hưởng trong phiên bản mới, kể cả bản ghi cũ đã biến mất. Lưu phiên bản trước để đối chiếu. Cùng request_key mà raw_sha256 đổi phải cách ly và kiểm tra nguồn gốc. Hai request khác nhau cùng hash vẫn giữ riêng.
6. Từ UTC suy ngày theo múi giờ đã cấu hình, đề xuất Asia/Ho_Chi_Minh cho lần so sánh đầu. Với cùng offer, xét trạng thái mới nhất trước khi lọc giá đủ điều kiện. Nếu cùng thời điểm có giá xung đột, giữ cả hai bằng chứng, gắn “Cần kiểm tra”, bỏ khỏi xếp hạng. Thiếu tiền tệ chỉ suy VND khi có bằng chứng chắc chắn từ giá khác cùng offer và lưu liên kết suy ra.

## Quy tắc chất lượng và ca kiểm chứng

| ID | Ca thử | Xử lý kỳ vọng |
|---|---|---|
| DQ-01 | HTTP 301, thiếu body hoặc gzip lỗi | Có trong thống kê request, ghi nguyên nhân, không tạo giá bán |
| DQ-02 | Sai SHA-256, trùng khóa khác nội dung | Cách ly, chặn công bố phần bị ảnh hưởng, giữ phiên bản trước |
| DQ-03 | Giá trong comment, thẻ gợi ý hoặc khoảng low/high chưa rõ biến thể | Giữ bằng chứng kỹ thuật khi có, không tạo giá hợp lệ |
| DQ-04 | Hai bản cùng tên nhưng khác dung lượng hoặc RAM mâu thuẫn | Không nối chuỗi, ghi ứng viên cần kiểm tra nếu chưa định danh |
| DQ-05 | Giá 0, âm, thiếu đơn vị hoặc USD trong thị trường VN | Không xếp hạng. Giữ giá gốc, chỉ cho phép suy đơn vị theo quy tắc trên |
| DQ-06 | Đã ngừng kinh doanh nhưng trang còn giá phụ kiện, hoặc có giá niêm yết khi hết hàng | Hiện đúng trạng thái, loại khỏi tập giá đang bán |
| DQ-07 | Hai giá không rõ điều kiện hoặc hai bằng chứng xác nhận cùng giá | Trường hợp đầu hiển thị cả hai có cảnh báo, trường hợp sau giữ một giá với đủ vị trí gốc |
| DQ-08 | Nạp lại, thiếu liên kết tới raw hoặc khóa ngoại mồ côi | Replay không tăng số dòng nghiệp vụ. Chặn xuất bản nếu thiếu bằng chứng bắt buộc |
| DQ-09 | Thiếu hoặc sai ảnh theo màu | Dùng ảnh model được xác nhận, sau đó dùng ảnh giữ chỗ. Không suy cấu hình từ tên file ảnh |

## Kiểm soát thay đổi

Đối chiếu với [schema Silver hiện tại](../code/silver_pilot/run_pilot.py) và [Gold thử nghiệm](../code/gold_pilot/build_gold.py). Lưu ánh xạ ID cũ tới ID mới kèm phạm vi và lý do. Đọc thử trên bản sao, kiểm tra va chạm, khóa ngoại, tổng số request và truy vết trước khi đổi phiên bản. Thêm trường tùy chọn phải có kiểm thử đọc dữ liệu cũ. Đổi nghĩa, kiểu hoặc khóa cần tăng phiên bản, dựng lại phần phụ thuộc và duyệt riêng. Chưa thực hiện migration.
