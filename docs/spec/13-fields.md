# 13 · Từ điển trường dữ liệu

**Trạng thái** — Tài liệu học và duyệt, lập ngày 16/12/2026. Nội dung “hiện có” được đọc từ code và schema thử nghiệm. Nội dung “dự thảo DC” lấy từ [hợp đồng dữ liệu v0.1](05-data-contracts.md). Chưa có xác nhận giảng viên đã duyệt schema, kiểu, khóa hay quy tắc thiếu dữ liệu. Tài liệu này không tạo bảng và không chuyển dữ liệu.

## 1. Cách đọc từ điển

| Nhãn | Nghĩa |
|---|---|
| Hiện có · SQLite | Trường vật lý trong `daily.sqlite3` |
| Hiện có · JSON | Thuộc tính nằm trong chuỗi `payload_json` |
| Hiện có · Silver/Gold | Trường của artifact thử nghiệm, schema còn nhãn `unapproved` |
| Dự thảo DC | Trường logic cần duyệt trước khi triển khai hai kiến trúc |

Quy ước chung dự thảo gồm ID là chuỗi, thời điểm lưu UTC, ngày nghiệp vụ dùng kiểu DATE, số tiền dùng DECIMAL và dung lượng chuẩn hóa theo GB. Giá trị thiếu phải là `null` cùng trạng thái hoặc issue khi nó ảnh hưởng nghiệp vụ. Chuỗi rỗng, số 0 và `null` không được coi là tương đương.

## 2. DC-01 · Request và dữ liệu thu thập hiện có

Một request là một giao dịch HTTP đã ghi nhận. Khóa kho dự thảo là `(source, market, request_id)`. `request_id` hiện chỉ là khóa chính trong từng file SQLite, vì vậy không dùng riêng nó để nối toàn kho.

### 2.1 Bảng `requests` trong SQLite

| Trường | Trạng thái và kiểu | Nguồn, ý nghĩa và ví dụ | Thiếu và nơi sử dụng |
|---|---|---|---|
| `request_id` | Hiện có · SQLite `TEXT`, khóa chính | Mã một giao dịch HTTP, ví dụ `7e5f...`. Sinh trong crawler | Bắt buộc. Dùng nối `products`, `observations`, lineage và request_key |
| `run_id` | Hiện có · SQLite `TEXT` | Mã lượt crawler tạo request | Bắt buộc. Dùng nhóm request và báo cáo lượt chạy |
| `source` | Hiện có · SQLite `TEXT` | Nguồn bán lẻ, ví dụ `fptshop` | Bắt buộc. Cùng `market` tạo namespace nguồn |
| `product_url` | Hiện có · SQLite `TEXT` | URL mục tiêu do inventory/crawler cung cấp | Bắt buộc. Không tự chứng minh trang là một sản phẩm hoặc cùng offer xuyên ngày |
| `observed_at_utc` | Hiện có · SQLite `TEXT` ISO-8601 | Thời điểm response được quan sát theo UTC | Bắt buộc. Dùng chọn trạng thái gần nhất và suy ngày nghiệp vụ sau khi duyệt múi giờ |
| `http_status` | Hiện có · SQLite `INTEGER` nullable | HTTP status, ví dụ `200`, `301` | Có thể thiếu khi giao dịch không nhận response. HTTP 200 không tự chứng minh có giá hợp lệ |
| `raw_gzip` | Hiện có · SQLite `BLOB` nullable | Body HTTP được nén gzip mức 9, `mtime=0` | Thiếu khi không có body. Parser chỉ đọc sau khi giải nén và kiểm hash |
| `raw_sha256` | Hiện có · SQLite `TEXT` nullable | SHA-256 của body **sau giải nén**, trước khi lưu gzip, 64 ký tự hex | Thiếu khi không có body. Kiểm toàn vẹn, không thay request identity |
| `payload_json` | Hiện có · SQLite `TEXT` chứa JSON | Metadata crawler theo giao dịch, xem mục 2.2 | Bắt buộc ở schema hiện tại. Cần parse JSON và kiểm trường trước khi dùng |

### 2.2 Các trường chính trong `requests.payload_json`

| Trường | Kiểu quan sát | Ý nghĩa, đơn vị và ví dụ | Thiếu và nơi sử dụng |
|---|---|---|---|
| `source`, `market`, `category` | chuỗi | Nguồn, thị trường và nhóm URL. Ví dụ `fptshop`, `VN`, `smartphone` | `market` cần fallback cấu hình ở code cũ. Bản mới coi ba trường là bắt buộc trong request contract |
| `product_url`, `requested_url` | chuỗi | URL sản phẩm logic và URL của giao dịch, có thể khác khi redirect | Giữ cả hai để giải thích chuyển hướng. Không dùng tên URL làm product_id duy nhất |
| `observed_at_utc` | chuỗi ISO-8601 | Thời điểm quan sát UTC | Dùng lineage và thời gian observation |
| `event`, `method` | chuỗi | Loại sự kiện và HTTP method. Fixture có thể ghi `FIXTURE` | Dùng audit. Không tham gia tính giá |
| `http_status`, `content_type` | số nguyên, chuỗi nullable | Status và content type của response | Thiếu response thì null. Kiểm đầu vào parser |
| `raw_file` | chuỗi nullable | Locator kiểu `sqlite:requests/<id>/raw_gzip` | Chỉ là locator logic. Bản xử lý thêm đường dẫn SQLite để tạo raw_locator đầy đủ |
| `raw_sha256`, `raw_sha256_basis` | chuỗi nullable | Hash và mô tả dữ liệu được băm, hiện là `uncompressed_http_response_bytes` | Phải khớp cột SQLite khi có body |
| `raw_uncompressed_bytes`, `raw_compressed_bytes` | số nguyên byte | Kích thước body trước và sau gzip | Không phải kích thước toàn file SQLite. Dùng kiểm kê, throughput và tỷ lệ nén |
| `redirect_index`, `redirect_location` | số nguyên, chuỗi nullable | Vị trí giao dịch trong chuỗi redirect và đích redirect | Null khi không redirect. Dùng audit request |
| `retry_after`, `attempt` | chuỗi/số nullable | Chỉ dẫn retry của server và số lần thử | Dùng vận hành crawler |
| `run_id`, `request_id` | chuỗi | Lặp lại ID của dòng để artifact JSON tự mô tả | Phải nhất quán với cột vật lý |
| `parser_version`, `parser_errors` | chuỗi, mảng | Phiên bản parser crawler và danh sách lỗi | Lỗi không được biến thành giá bán. Phiên bản hỗ trợ replay |
| `product_count`, `observation_count` | số nguyên | Số dòng parser crawler sinh cho giao dịch cuối | Là số output parser cũ, không phải số model/giá duy nhất đã xác minh |
| `is_final_transaction`, `transaction_count` | boolean, số nguyên | Đánh dấu response cuối và tổng giao dịch trong chuỗi | Dùng phân biệt redirect với response cuối |
| `idempotency_key_sha256`, `idempotency_retained` | chuỗi, boolean | Khóa chống chạy trùng crawler và trạng thái giữ reservation | Không thay observation_id hoặc raw_sha256 |

### 2.3 DC-01 dự thảo bổ sung

| Trường | Kiểu dự thảo | Ý nghĩa và cách tạo | Thiếu và nơi sử dụng |
|---|---|---|---|
| `request_key` | chuỗi hoặc khóa cấu trúc | ID toàn kho từ `source`, `market`, `request_id`; không chứa đường dẫn máy | Bắt buộc. Hiện `run_day.py` dùng hash gồm đường dẫn database và request_id, cần migration/đối chiếu trước khi thay |
| `requested_url` | chuỗi URL | URL thực sự gửi trong giao dịch | Bắt buộc nếu có request; giữ `product_url` làm ngữ cảnh riêng khi cần |
| `raw_locator` | chuỗi | Locator tới SQLite/file/object chứa raw, ví dụ `data/...sqlite3::requests[request_id=...]` | Có thể thiếu ở raw lịch sử cũ và phải ghi issue |
| `category` | chuỗi enum dự kiến | `smartphone` trong phạm vi giao diện đầu tiên | Thiếu thì không tự phân loại từ giá hoặc ảnh |
| `body_status` | enum | Trạng thái như `verified`, `missing`, `gzip_error`, `hash_mismatch` | Bắt buộc sau bước kiểm tra. Quyết định có được parse hay không |

## 3. DC-02 · Evidence và schema Silver hiện có

Một evidence là một trường hoặc node được trích tại một vị trí cụ thể. Silver hiện lưu một dòng cho node và nhúng các trường nghiệp vụ vào JSON. Hợp đồng dự thảo có thể chuẩn hóa tiếp ở bảng evidence mà vẫn phải giữ node gốc.

### 3.1 Trường vật lý Silver pilot

| Trường | Kiểu hiện có | Ý nghĩa và ví dụ | Thiếu và nơi sử dụng |
|---|---|---|---|
| `record_id` | `string` | SHA-256 từ schema version, parser version, source, request, entity và locator | Bắt buộc. ID node Silver, có thể thay khi parser version thay |
| `schema_version`, `parser_version` | `string` | Phiên bản cấu trúc và logic parser, hiện có nhãn pilot/unapproved | Bắt buộc cho replay và giải thích output |
| `source`, `market`, `date_dir` | `string` | Nguồn, thị trường và ngày thư mục đầu vào | `date_dir` là ngày lưu thư mục, chưa chắc là business_date |
| `requested_url`, `request_id`, `run_id` | `string` | Ngữ cảnh request | Bắt buộc cho lineage theo code pilot |
| `observed_at_utc` | `string` | Thời điểm quan sát UTC | Bắt buộc để tạo lịch sử |
| `http_status` | `int32` | HTTP status của request | Có thể null theo Arrow schema. Lỗi không tạo giá đủ điều kiện |
| `raw_locator`, `body_sha256` | `string` | Vị trí raw và hash đã xác minh | Thiếu phải ghi issue và có thể chặn publish |
| `entity_type` | `string enum` | `page`, `product`, `variant`, `offer`, `price`, `issue`, `reference` | Bắt buộc. Quyết định cách diễn giải node |
| `node_locator`, `parent_locator` | `string` | Vị trí logic trong JSON-LD/RSC/DOM và vị trí cha | `node_locator` bắt buộc; cha có thể null ở node gốc |
| `markup_status` | `string enum` | `active`, `html_comment`, `unknown` | Bằng chứng comment không tạo offer đang bán |
| `selection_status` | `string enum` | Trạng thái nguồn chọn/candidate/chưa rõ | Không thay verification_status của cấu hình |
| `attributes_json` | chuỗi JSON | Giá trị trích xuất như `name_raw`, `price_raw`, `currency_raw` | Có thể là `{}`. Giá trị thô phải giữ nguyên |
| `field_evidence_json` | chuỗi JSON | Ánh xạ tên trường sang locator, ví dụ `price_raw → .../price` | Trường nghiệp vụ thiếu evidence không được công bố |
| `flags_json` | chuỗi JSON array | Cờ như conflict, range, zero hoặc needs_review | Mảng rỗng hợp lệ. Dùng quality gate |

### 3.2 DC-02 dự thảo

| Trường | Kiểu dự thảo | Ý nghĩa | Thiếu và nơi sử dụng |
|---|---|---|---|
| `evidence_id` | chuỗi | ID ổn định theo request_key, parser_version, method, locator và field_name | Bắt buộc cho evidence chuẩn hóa |
| `request_key` | FK DC-01 | Request chứa bằng chứng | Bắt buộc |
| `field_name` | chuỗi | Trường được chứng minh, ví dụ `price_raw` | Bắt buộc khi tách evidence theo trường |
| `method` | enum/chuỗi | `jsonld`, `rsc`, `xpath_dom` hoặc phương pháp đã duyệt | Bắt buộc. Không gọi JSON là kết quả của XPath nếu JSON-LD đã nằm sẵn trong script |
| `raw_value` | kiểu giữ nguyên hoặc JSON nullable | Giá trị đúng như nguồn | Có thể null để ghi bằng chứng về thiếu/trạng thái |

## 4. DC-03 · Product

| Trường | Kiểu dự thảo | Nguồn và ý nghĩa | Thiếu, hiện trạng và nơi sử dụng |
|---|---|---|---|
| `product_id` | chuỗi | Mã nội bộ cho một model đã xác minh | Bắt buộc. Gold pilot hiện băm SKU theo từng nguồn hoặc request/node khi thiếu SKU, nên chưa phải mã liên nguồn đã duyệt |
| `brand` | chuỗi nullable | Thương hiệu từ `brand_raw` sau chuẩn hóa | Thiếu thì null và ghi chất lượng; dùng lọc UC-01 |
| `model` | chuỗi nullable | Model/MPN được chứng minh | Không suy chỉ từ tên nếu có nhiều khả năng |
| `display_name` | chuỗi | Tên hiển thị đã duyệt | Gold pilot hiện dùng `product_name`. Bắt buộc khi publish catalog |
| `category` | chuỗi | `smartphone` cho bản đầu | Bắt buộc ở catalog phục vụ |

Trường Gold thử nghiệm liên quan còn có `source_product_sku`, `source`, `market`, `evidence_status`, `warning`, `first_observed_at_utc`, `last_observed_at_utc`, `request_count` và `evidence_count`. Chúng dùng kiểm toán và phạm vi nguồn, chưa thay `source_map` dự thảo.

## 5. DC-04 · Variant

| Trường | Kiểu dự thảo | Nguồn, đơn vị và ví dụ | Thiếu, hiện trạng và nơi sử dụng |
|---|---|---|---|
| `variant_id` | chuỗi | Mã cấu hình của product | Bắt buộc. Gold pilot tạo candidate theo SKU/màu/dung lượng/RAM hoặc theo request evidence |
| `product_id` | FK DC-03 | Model chứa cấu hình | Bắt buộc khi publish; thiếu thì giữ candidate ở phạm vi evidence |
| `color` | chuỗi nullable | Màu chuẩn hóa từ `color_raw`, ví dụ `Đen` | Thiếu thì “Chưa rõ”, không tự gộp màu |
| `storage_gb` | số nguyên/decimal nullable, GB | Dung lượng lưu trữ chuẩn hóa từ `storage_raw`, ví dụ `256` | Giữ raw ở evidence. Thiếu thì không đủ cấu hình để so sánh chính thức |
| `ram_gb` | số nguyên/decimal nullable, GB | RAM chuẩn hóa từ `ram_raw`/`memory_raw` | Thiếu một phía có thể review; RAM mâu thuẫn phải tách |
| `verification_status` | enum | `verified`, `candidate`, `unclear` theo quy tắc đã duyệt | Bắt buộc. Gold pilot hiện dùng `match_status` như `unclear_configuration` |

Gold thử nghiệm còn giữ `source_variant_sku`, `source`, `market`, `warning`, khoảng thời gian, số request và số evidence. Đây là metadata kiểm toán.

## 6. DC-05 · Source mapping

| Trường | Kiểu dự thảo | Ý nghĩa | Thiếu và nơi sử dụng |
|---|---|---|---|
| `mapping_id` | chuỗi | Mã một quyết định ánh xạ có phiên bản | Bắt buộc |
| `source`, `market`, `source_key` | chuỗi | Namespace và ID gốc của nguồn | Bắt buộc, không dùng source_key một mình xuyên nguồn |
| `entity_type`, `target_id` | enum, chuỗi | Loại product/variant/offer và ID nội bộ đích | Bắt buộc |
| `match_status` | enum | Candidate, verified, rejected hoặc superseded | Bắt buộc. Candidate không được xuất hiện như mapping đã xác nhận |
| `evidence_id` | FK DC-02 | Bằng chứng hỗ trợ quyết định | Bắt buộc khi verified |
| `valid_from`, `valid_to` | timestamp UTC | Khoảng hiệu lực ánh xạ | `valid_to` null nghĩa còn hiệu lực, chưa chứng minh vĩnh viễn |
| `ruleset_version` | chuỗi | Phiên bản quy tắc ghép | Bắt buộc cho replay |
| `reviewer` | chuỗi nullable | Người hoặc quy trình duyệt | Thiếu khi candidate. Không ghi tên cô đã duyệt nếu chưa có xác nhận |

Gold pilot mới có bảng `gold_variant_matches` rỗng với `match_id`, hai variant ID, `match_status`, `evidence` và `ruleset_version`. Chưa có mapping liên nguồn đã duyệt.

## 7. DC-06 · Offer

| Trường | Kiểu dự thảo | Nguồn và ý nghĩa | Thiếu, hiện trạng và nơi sử dụng |
|---|---|---|---|
| `offer_id` | chuỗi | Một cấu hình do một nguồn/seller chào bán dưới điều kiện xác định | Bắt buộc. Gold pilot hiện băm source, request_id và node_locator nên ID chưa bền xuyên request |
| `variant_id` | FK DC-04 | Cấu hình được bán | Có thể null ở candidate, bắt buộc trước so sánh |
| `source`, `market` | chuỗi | Website và thị trường | Bắt buộc |
| `seller_id` | chuỗi nullable | Người bán trong marketplace hoặc tổ chức bán | Có thể thiếu ở retailer trực tiếp; không tự đồng nhất chỉ từ domain |
| `sale_condition` | enum/chuỗi | Mua thường, trả góp, thu cũ, kèm gói hoặc điều kiện khác | Thiếu thì unknown và không gộp với giá thường khi chưa rõ |
| `price_kind` | enum | Loại giá như regular, variant, aggregate_low/high | Bắt buộc để xác định eligibility |
| `identity_status` | enum | Mức tin cậy offer identity | Bắt buộc trước nối xuyên ngày |

Gold thử nghiệm hiện lưu thêm `product_id`, `seller`, `availability`, `offer_url`, `active_status`, `warning`, request/node và thời gian. `availability` là trạng thái quan sát, không phải thuộc tính vĩnh viễn của offer.

## 8. DC-07 · Observation

| Trường | Kiểu dự thảo | Nguồn, đơn vị và ví dụ | Thiếu, hiện trạng và nơi sử dụng |
|---|---|---|---|
| `observation_id` | chuỗi | ID theo request_key, parser_version, loại giá/trạng thái và locator logic | Bắt buộc. Hai ngày cùng giá vẫn có hai observation; replay cùng request không tạo thêm |
| `request_key` | FK DC-01 | Request chứa quan sát | Bắt buộc |
| `offer_id` | FK DC-06 nullable | Offer đã nối | Null khi evidence chưa đủ; không vào chuỗi chính thức |
| `observed_at_utc` | timestamp UTC | Thời điểm quan sát | Bắt buộc |
| `price_raw` | chuỗi/JSON nullable | Giá đúng như nguồn, ví dụ `"11.490.000đ"` | Giữ cả khi không parse được số |
| `price_amount` | DECIMAL(20,2) nullable | Số tiền chuẩn hóa trong đơn vị tiền tệ, ví dụ `11490000.00` | Không dùng float. Null khi raw không xác minh hoặc là trạng thái không có giá |
| `currency` | mã chuỗi nullable | `VND`, `USD`, `KRW` | Thiếu thì không xếp hạng, trừ quy tắc suy đơn vị được duyệt và có evidence |
| `availability` | enum | IN_STOCK, OUT_OF_STOCK, DISCONTINUED, PREORDER, UNKNOWN | Bắt buộc sau chuẩn hóa, UNKNOWN khi nguồn không đủ rõ |
| `price_kind` | enum nullable | Loại giá nguồn | Thiếu thì không coi là regular |
| `condition` | chuỗi/enum nullable | Điều kiện mua hoặc tình trạng hàng | Null chỉ khi nguồn thật sự không ghi và không phát hiện điều kiện |
| `quality_status` | enum | Valid, review, excluded hoặc error | Bắt buộc cho publish gate |
| `evidence_ids` | mảng FK DC-02 | Tất cả vị trí xác nhận hoặc mâu thuẫn | Bắt buộc với giá công bố |
| `parser_version` | chuỗi | Phiên bản tạo quan sát | Bắt buộc cho replay |

Gold pilot hiện dùng `price_amount_source`, `comparison_eligible`, `warning`, `flags_json`, `raw_locator` và `node_locator` để giải thích cách parse và loại dữ liệu. Các trường này vẫn cần bảo toàn trong lớp kiểm toán dù API chỉ trả phần an toàn.

## 9. DC-08 · Daily price

| Trường | Kiểu dự thảo | Ý nghĩa | Thiếu và nơi sử dụng |
|---|---|---|---|
| `offer_id`, `business_date` | FK, DATE, khóa ghép | Trạng thái đại diện của offer trong ngày nghiệp vụ | Bắt buộc. Quy tắc múi giờ còn chờ duyệt |
| `observation_id` | FK DC-07 nullable | Quan sát được chọn sau xử lý xung đột | Null khi ngày chỉ có trạng thái/issue không tạo điểm giá |
| `price_amount`, `currency` | DECIMAL, mã nullable | Giá ngày và đơn vị | Null khi hết hàng/không đủ điều kiện theo BR |
| `availability` | enum | Trạng thái mới nhất đã xác minh của ngày | Bắt buộc kể cả khi giá null |
| `comparison_eligible` | boolean | Có được dùng cho giá từ, xếp hạng và thống kê hay không | Bắt buộc, không dùng null |
| `reason` | chuỗi nullable | Lý do không đủ điều kiện hoặc cần review | Bắt buộc khi eligibility false và lý do không hiển nhiên |
| `candidate_ids` | mảng ID | Các observation được cân nhắc trước khi chọn | Giữ để audit, kể cả candidate bị loại |
| `ruleset_version` | chuỗi | Phiên bản quy tắc chọn điểm ngày | Bắt buộc cho phép tính lại Gold |

`daily_price` chưa được triển khai đúng hợp đồng mới trong Gold pilot. `date_dir` hiện có là ngày thư mục, không được đổi tên thành business_date mà không kiểm tra múi giờ và thời điểm quan sát.

## 10. DC-09 · Product image

| Trường | Kiểu dự thảo | Nguồn và ý nghĩa | Thiếu và nơi sử dụng |
|---|---|---|---|
| `image_id` | chuỗi | ID URL ảnh cùng evidence hoặc hash binary nếu sau này tải ảnh | Bắt buộc cho một dòng ảnh |
| `product_id` | FK DC-03 | Model sở hữu ảnh | Bắt buộc trước khi hiển thị |
| `variant_id` | FK DC-04 nullable | Màu/cấu hình cụ thể của ảnh | Null nghĩa ảnh model chung, không được tự gán màu |
| `image_url` | chuỗi URL | URL từ JSON-LD hoặc `og:image` | Bắt buộc. Chưa quyết định tải binary hay phụ thuộc URL nguồn |
| `evidence_id` | FK DC-02 | Vị trí chứng minh URL ảnh | Bắt buộc |
| `observed_at_utc` | timestamp UTC | Thời điểm URL được quan sát | Bắt buộc để xử lý URL thay đổi |
| `review_status` | enum | Candidate, verified, rejected | Bắt buộc. Khi thiếu ảnh verified dùng ảnh model hoặc placeholder theo DQ-09 |

Code Silver/Gold hiện chưa có bảng `product_image` theo contract mới. HTML mẫu đã có URL ảnh, nhưng điều đó chưa chứng minh ảnh đúng màu hoặc quyền sử dụng.

## 11. DC-10 · Issue

| Trường | Kiểu dự thảo | Ý nghĩa | Thiếu và nơi sử dụng |
|---|---|---|---|
| `issue_id` | chuỗi | Mã lỗi/nghi vấn có thể chạy lại ổn định theo phạm vi | Bắt buộc |
| `request_key` | FK DC-01 nullable | Request liên quan | Null với issue cấp run hoặc schema |
| `entity_ref` | chuỗi/struct | Tham chiếu product, variant, offer, observation hoặc evidence | Có thể null với lỗi toàn run |
| `rule_id` | chuỗi | Quy tắc phát hiện, ví dụ DQ-05 | Bắt buộc để giải thích và thống kê |
| `severity` | enum | Info, warning, error hoặc blocking | Bắt buộc, quyết định publish gate |
| `reason` | chuỗi | Mô tả cụ thể, không chỉ mã lỗi | Bắt buộc |
| `evidence_ids` | mảng FK | Bằng chứng hỗ trợ issue | Có thể rỗng với lỗi hạ tầng, phải có với mâu thuẫn dữ liệu |
| `run_id` | chuỗi | Lượt phát hiện issue | Bắt buộc |

Gold pilot hiện có `gold_issues` với `issue_type`, source, market, date, request, record, raw locator và warning. Chưa có severity/rule contract hoàn chỉnh.

## 12. DC-11 · Processing manifest

| Trường | Kiểu dự thảo | Ý nghĩa và ví dụ | Thiếu và nơi sử dụng |
|---|---|---|---|
| `run_id` | chuỗi | Mã lượt xử lý | Bắt buộc |
| `stage` | enum/chuỗi | Bước ingest, parse, Silver, Gold, validate hoặc publish | Bắt buộc |
| `input_ref` | chuỗi/struct | Request, partition hoặc snapshot đầu vào | Bắt buộc |
| `input_digest` | SHA-256/struct | Dấu vân tay đầu vào đã canonicalize | Bắt buộc cho skip/replay; cách canonicalize phải ghi phiên bản |
| `version_set` | struct/JSON | Schema, parser, ruleset, code và dependency version | Bắt buộc |
| `state` | enum | PENDING, RUNNING, SUCCESS, FAILED, PUBLISHED hoặc trạng thái đã duyệt | Bắt buộc, transition cần kiểm thử |
| `output_ref` | chuỗi nullable | Artifact hoặc bảng đầu ra | Chỉ có sau khi tạo output; SUCCESS phải kiểm tra output còn tồn tại |
| `counts` | struct/JSON | Số input, output, lỗi theo grain | Bắt buộc khi kết thúc để đối soát |
| `started_at`, `finished_at` | timestamp UTC | Khoảng thời gian xử lý | `finished_at` null khi đang chạy |
| `error` | struct/JSON nullable | Mã, thông báo, bước và phạm vi lỗi | Bắt buộc khi FAILED, tránh lưu secret |

Manifest ngày hiện tại đã có `request_key`, source/market/date, đường dẫn database, request/run, URL, thời gian, status, raw locator, body status, hai hash, byte nén/giải nén, parser version, processing status và issue count. Metrics hiện có thêm input/processing fingerprint, hash code/config, số dòng, thời gian từng stage, peak RSS và môi trường. Đây là bằng chứng pilot, chưa thay DC-11 có state transition và publish contract.

## 13. Trường JSON nghiệp vụ của parser crawler hiện tại

Các bảng `products` và `observations` trong SQLite lưu toàn bộ dòng dưới `payload_json`. Đây là schema cũ, hữu ích để hiểu nguồn nhưng không phải hợp đồng Gold mới.

| Nhóm trường | Trường chính | Ý nghĩa và xử lý |
|---|---|---|
| Ngữ cảnh chung | `source`, `market`, `category`, `product_url`, `requested_url`, `observed_at_utc`, `request_id`, `run_id`, `http_status`, `raw_file`, `raw_sha256` | Truy vết về request. Phải khớp request chứa dòng |
| Product | `product_name_raw`, `brand_raw`, `source_product_id`, `source_variant_id`, `variant_name_raw`, `model_raw` | Giá trị nguồn chưa canonicalize. `source_product_id` có thể là SKU, MPN hoặc URL tùy JSON-LD |
| Cấu hình | `ram_raw`, `storage_raw`, `cpu_raw`, `gpu_raw`, `color_raw`, `attributes_raw` | Chuỗi/JSON thô. Không tự dùng làm số GB trước chuẩn hóa và kiểm đơn vị |
| Observation | `observation_id`, `seller_raw`, `price_raw`, `currency`, `availability_raw`, `condition_raw`, `price_valid_until_raw` | Một offer JSON-LD đã dedup trong request cũ. ID hiện băm request/product/index |
| Giá bổ sung | `original_price_raw`, `discount_raw`, `price_basis`, `extraction_method`, `offer_index` | Giải thích giá và cách lấy. FPT có thể đổi method thành `jsonld+rsc_default_sku` khi SKU/giá khớp |

`price_raw` có thể là số hoặc chuỗi từ JSON. `original_price_raw` và `discount_raw` không tự xác nhận người mua được hưởng khuyến mại. `price_valid_until_raw` cần giữ như chuỗi nguồn cho tới khi duyệt định dạng thời gian.

## 14. Ví dụ xuyên lớp để học và bảo vệ

Một response CellphoneS có thể chứa giá `11490000`, tiền tệ `VND` và `OutOfStock` trong JSON-LD.

1. DC-01 giữ request, body gzip, hash và thời điểm.
2. DC-02 giữ ba trường nguồn cùng locator JSON-LD và parser version.
3. DC-03/DC-04 chỉ gắn model và cấu hình khi identity đủ bằng chứng.
4. DC-06 mô tả chào bán của nguồn. DC-07 giữ giá và trạng thái trong observation.
5. DC-08 chọn trạng thái cuối ngày. Vì hết hàng, `comparison_eligible=false`; giá nguồn có thể còn trong observation để kiểm toán nhưng không trở thành “giá từ”.
6. Q-01 và Q-06 không xếp hạng hoặc tính thống kê mua được từ điểm đó. Q-05 vẫn có thể hiện trạng thái hết hàng theo quy tắc nghiệp vụ.

Nếu bỏ `raw_sha256`, hệ thống khó chứng minh body parser đọc đúng dữ liệu đã thu. Nếu bỏ `node_locator` hoặc `evidence_ids`, người kiểm tra khó xác định con số đến từ sản phẩm chính hay vùng gợi ý. Nếu dùng `product_id` cho từng màu, model bị lặp trên UI. Nếu dùng một `variant_id` cho 256 GB và 512 GB, biểu đồ trộn giá hai cấu hình.

## 15. Những điểm cần duyệt trước khi triển khai schema

- Múi giờ tạo `business_date` theo thị trường hay lịch chung.
- Danh sách enum chính thức cho trạng thái, loại giá, quality và manifest state.
- Ai có quyền chuyển source mapping từ candidate sang verified và cách lưu reviewer.
- Chuẩn hóa màu, RAM, storage và cách biểu diễn cấu hình thiếu trường.
- Kiểu vật lý của mảng evidence/candidate trong Parquet và Delta.
- Retention của raw, bảng cũ, phiên bản Delta, issue và ảnh.
- Trường nào được trả công khai qua API và trường nào chỉ cho người vận hành.

Sau khi duyệt, mọi migration phải có ánh xạ trường cũ/mới, kiểm tra null, va chạm khóa, khóa ngoại, tổng số theo grain và truy vết mẫu. Chưa có phần nào trong chương này được ghi nhận là giảng viên đã duyệt.
