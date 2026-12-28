# PriceLens · Schema DuckDB và từ điển dữ liệu

Bản `full48_20261228T080609Z` dùng Silver `v000002`. Các quan hệ và khóa dưới đây được kiểm tra bằng SQL trên bản chỉ đọc. Chúng mô tả dữ liệu đã quan sát, không bổ sung ràng buộc DDL. Cột **Số NULL** đếm giá trị thiếu bằng `count(*) - count(cột)` trên cả bảng. Kiểu lấy từ `DESCRIBE`.

## ERD logic

```mermaid
erDiagram
    observation_bindings ||--o| daily_price : "observation_id"
    observation_bindings ||--o| review_queue : "observation_id"
    observation_bindings ||--o| product_image : "observation_id"
    image_cache ||--o{ product_image : "image_url = image_src"
    daily_price ||--o| dashboard_prices : "observation_id"
    daily_price ||--o| dashboard_ranges : "observation_id"
    daily_price ||--|{ gold_price_stats : "offer_id + business_date"
    image_cache o|--o{ daily_price : "image_url = image_src"
    observation_bindings {
        varchar observation_id PK
        varchar request_id
        varchar raw_sha256
        varchar evidence_locator
    }
    daily_price {
        varchar offer_id PK
        date business_date PK
        varchar observation_id FK
        varchar local_product_id
        varchar variant_candidate_id
        varchar currency
        decimal valid_price
    }
    gold_price_stats {
        varchar offer_id PK
        date business_date PK
        int window_days PK
        varchar currency
        varchar label
    }
    dashboard_prices {
        varchar observation_id PK
        decimal valid_price
        varchar label
    }
    dashboard_ranges {
        varchar observation_id PK
        decimal aggregate_low
        decimal aggregate_high
    }
    image_cache {
        varchar image_url PK
        varchar sha256
        varchar status
    }
    product_image {
        varchar local_product_id
        varchar image_src FK
        varchar observation_id FK
    }
    review_queue {
        varchar observation_id PK
        varchar binding_reason
    }
```

## Cách đọc bản Gold

- Dùng `offer_id` cho chuỗi theo thời gian. Có 41 chuỗi trong `daily_price` đổi `local_product_id` giữa các ngày. Trong 130 mã cấu hình ứng viên, không có mã nào mang hai giá trị mạng, RAM, dung lượng, màu, thị trường hoặc tiền tệ khác nhau đã biết.
- Có 274 dòng giá ngày thiếu tiền tệ, tương ứng 548 dòng thống kê. `dashboard_prices` chứa 15.683 dòng giá thường sau phép nối theo tiền tệ. `daily_price` còn chứa 694 dòng trả góp và 449 dòng khoảng giá.
- Cả 17.100 dòng giá ngày đều có quan sát nguồn. Các kiểm tra nối ngược từ hàng chờ duyệt, ảnh sản phẩm và thống kê về bảng cha đều cho 0 dòng mồ côi. `product_image` có nhiều ảnh cho một mẫu máy. Cùng nội dung ảnh có thể xuất hiện ở nhiều URL.
- Macro `products_on(day_filter, market_filter)` đối chiếu danh mục giá hợp lệ. Macro `price_history(selected_offer, first_day, last_day)` trả trục ngày. Định nghĩa gốc nằm tại [gold_dashboard.sql](../../scripts/gold_dashboard.sql).

## `observation_bindings` · 18.739 dòng

Một quan sát Silver. Khóa `observation_id`. Có 923 dòng chưa có `offer_id`.

| Cột | Kiểu DuckDB | Số NULL | Ý nghĩa |
|---|---|---:|---|
| `crawl_date` | `VARCHAR` | 0 | Phân vùng ngày thu thập |
| `observation_id` | `VARCHAR` | 0 | Khóa quan sát Silver, dùng để truy vết |
| `request_id` | `VARCHAR` | 0 | Định danh yêu cầu thu thập |
| `source` | `VARCHAR` | 0 | Mã nguồn thu thập |
| `market` | `VARCHAR` | 0 | Thị trường VN, US hoặc KR |
| `observed_at_utc` | `VARCHAR` | 0 | Thời điểm quan sát gốc theo UTC |
| `product_url` | `VARCHAR` | 0 | URL của trang thu thập |
| `raw_sha256` | `VARCHAR` | 85 | SHA-256 nội dung thô được ghi nhận khi thu |
| `parser_name` | `VARCHAR` | 0 | Tên bộ trích xuất |
| `parser_version` | `VARCHAR` | 0 | Phiên bản bộ trích xuất |
| `product_name_raw` | `VARCHAR` | 757 | Tên sản phẩm do nguồn công bố |
| `brand_raw` | `VARCHAR` | 4.215 | Hãng ghi trên trang |
| `sku_raw` | `VARCHAR` | 1.374 | Mã SKU trên trang |
| `storage_gb` | `BIGINT` | 964 | Bộ nhớ lưu trữ trích xuất theo GB |
| `ram_gb` | `BIGINT` | 10.632 | RAM trích xuất theo GB |
| `color_raw` | `VARCHAR` | 4.701 | Tên màu nguồn công bố |
| `price_raw` | `VARCHAR` | 1.126 | Nội dung giá gốc |
| `price_amount` | `DECIMAL(11,2)` | 2.419 | Giá dạng số trước bước xét đủ điều kiện |
| `currency` | `VARCHAR` | 1.126 | Đơn vị tiền của giá |
| `price_kind` | `VARCHAR` | 0 | Kiểu giá đã phân loại |
| `availability` | `VARCHAR` | 0 | Trạng thái hàng ghi nhận tại nguồn |
| `seller_raw` | `VARCHAR` | 6.812 | Người bán do trang nguồn công bố |
| `image_url` | `VARCHAR` | 209 | URL ảnh nguồn |
| `evidence_locator` | `VARCHAR` | 0 | Vị trí thông tin giá trong tài liệu nguồn |
| `quality_issue` | `VARCHAR` | 15.697 | Cờ chất lượng của quan sát |
| `source_key` | `VARCHAR` | 1.403 | Định danh chào bán tại nguồn |
| `offer_url` | `VARCHAR` | 1.168 | Liên kết của chào bán |
| `page_type` | `VARCHAR` | 0 | Loại trang nguồn |
| `offer_kind` | `VARCHAR` | 0 | Loại chào bán của nguồn |
| `aggregate_low` | `DECIMAL(10,2)` | 18.234 | Biên dưới của AggregateOffer |
| `aggregate_high` | `DECIMAL(11,2)` | 18.234 | Biên trên của AggregateOffer |
| `image_scope` | `VARCHAR` | 0 | Mức chi tiết ảnh, model_product chỉ đến mẫu máy |
| `spec_locators_json` | `VARCHAR` | 691 | Vị trí của từng thuộc tính cấu hình trong trang nguồn |
| `local_product_id` | `VARCHAR` | 923 | Khóa model cục bộ của bản Gold |
| `variant_candidate_id` | `VARCHAR` | 15.433 | Khóa cấu hình ứng viên, để trống nếu chưa đủ bằng chứng |
| `offer_id` | `VARCHAR` | 923 | Định danh chuỗi chào bán theo nguồn và điều kiện |
| `series_kind` | `VARCHAR` | 0 | Chuỗi thường, giá khoảng hoặc trả góp nhà mạng |
| `match_status` | `VARCHAR` | 0 | Trạng thái ghép định danh |
| `binding_reason` | `VARCHAR` | 15.088 | Lý do gắn hoặc tách định danh |
| `family` | `VARCHAR` | 824 | Mã dòng máy chuẩn hóa |
| `brand` | `VARCHAR` | 803 | Khóa hãng chuẩn hóa |
| `network` | `VARCHAR` | 13.195 | Mạng đã quan sát, giữ NULL khi chưa rõ |
| `ram` | `BIGINT` | 10.355 | Dung lượng RAM chuẩn hóa theo GB |
| `storage` | `BIGINT` | 964 | Bộ nhớ lưu trữ chuẩn hóa theo GB |
| `color` | `VARCHAR` | 4.701 | Mã màu đã chuẩn hóa |
| `zone` | `VARCHAR` | 0 | Múi giờ dùng để tính ngày nghiệp vụ |
| `expected_currency` | `VARCHAR` | 0 | Tiền tệ dự kiến của thị trường |
| `image_src` | `VARCHAR` | 209 | URL ảnh dùng để nối image_cache |

## `daily_price` · 17.100 dòng

Một chào bán cho mỗi ngày. Khóa ghép `offer_id, business_date`. Quan sát được chọn cũng duy nhất theo `observation_id`.

| Cột | Kiểu DuckDB | Số NULL | Ý nghĩa |
|---|---|---:|---|
| `crawl_date` | `VARCHAR` | 0 | Phân vùng ngày thu thập |
| `observation_id` | `VARCHAR` | 0 | Khóa quan sát Silver, dùng để truy vết |
| `request_id` | `VARCHAR` | 0 | Định danh yêu cầu thu thập |
| `source` | `VARCHAR` | 0 | Mã nguồn thu thập |
| `market` | `VARCHAR` | 0 | Thị trường VN, US hoặc KR |
| `observed_at_utc` | `VARCHAR` | 0 | Thời điểm quan sát gốc theo UTC |
| `product_url` | `VARCHAR` | 0 | URL của trang thu thập |
| `raw_sha256` | `VARCHAR` | 0 | SHA-256 nội dung thô được ghi nhận khi thu |
| `parser_name` | `VARCHAR` | 0 | Tên bộ trích xuất |
| `parser_version` | `VARCHAR` | 0 | Phiên bản bộ trích xuất |
| `product_name_raw` | `VARCHAR` | 0 | Tên sản phẩm do nguồn công bố |
| `brand_raw` | `VARCHAR` | 3.226 | Hãng ghi trên trang |
| `sku_raw` | `VARCHAR` | 445 | Mã SKU trên trang |
| `storage_gb` | `BIGINT` | 583 | Bộ nhớ lưu trữ trích xuất theo GB |
| `ram_gb` | `BIGINT` | 9.479 | RAM trích xuất theo GB |
| `color_raw` | `VARCHAR` | 3.790 | Tên màu nguồn công bố |
| `price_raw` | `VARCHAR` | 274 | Nội dung giá gốc |
| `currency` | `VARCHAR` | 274 | Đơn vị tiền của giá |
| `availability` | `VARCHAR` | 0 | Trạng thái hàng ghi nhận tại nguồn |
| `seller_raw` | `VARCHAR` | 5.177 | Người bán do trang nguồn công bố |
| `image_url` | `VARCHAR` | 0 | URL ảnh nguồn |
| `evidence_locator` | `VARCHAR` | 0 | Vị trí thông tin giá trong tài liệu nguồn |
| `quality_issue` | `VARCHAR` | 14.994 | Cờ chất lượng của quan sát |
| `source_key` | `VARCHAR` | 425 | Định danh chào bán tại nguồn |
| `offer_url` | `VARCHAR` | 294 | Liên kết của chào bán |
| `page_type` | `VARCHAR` | 0 | Loại trang nguồn |
| `offer_kind` | `VARCHAR` | 0 | Loại chào bán của nguồn |
| `image_scope` | `VARCHAR` | 0 | Mức chi tiết ảnh, model_product chỉ đến mẫu máy |
| `local_product_id` | `VARCHAR` | 0 | Khóa model cục bộ của bản Gold |
| `variant_candidate_id` | `VARCHAR` | 13.794 | Khóa cấu hình ứng viên, để trống nếu chưa đủ bằng chứng |
| `offer_id` | `VARCHAR` | 0 | Định danh chuỗi chào bán theo nguồn và điều kiện |
| `series_kind` | `VARCHAR` | 0 | Chuỗi thường, giá khoảng hoặc trả góp nhà mạng |
| `match_status` | `VARCHAR` | 0 | Trạng thái ghép định danh |
| `binding_reason` | `VARCHAR` | 14.462 | Lý do gắn hoặc tách định danh |
| `family` | `VARCHAR` | 45 | Mã dòng máy chuẩn hóa |
| `brand` | `VARCHAR` | 31 | Khóa hãng chuẩn hóa |
| `network` | `VARCHAR` | 11.598 | Mạng đã quan sát, giữ NULL khi chưa rõ |
| `ram` | `BIGINT` | 9.202 | Dung lượng RAM chuẩn hóa theo GB |
| `storage` | `BIGINT` | 583 | Bộ nhớ lưu trữ chuẩn hóa theo GB |
| `color` | `VARCHAR` | 3.790 | Mã màu đã chuẩn hóa |
| `image_src` | `VARCHAR` | 0 | URL ảnh dùng để nối image_cache |
| `ts_utc` | `TIMESTAMP` | 0 | Thời điểm quan sát đã chuyển sang kiểu thời gian UTC |
| `business_date` | `DATE` | 0 | Ngày nghiệp vụ theo múi giờ thị trường |
| `candidate_ids` | `VARCHAR[]` | 0 | Các observation_id tham gia chọn bản ghi ngày |
| `state_conflict` | `BOOLEAN` | 0 | Cờ mâu thuẫn trạng thái trong ngày |
| `price_amount` | `DECIMAL(11,2)` | 1.536 | Giá dạng số trước bước xét đủ điều kiện |
| `price_kind` | `VARCHAR` | 0 | Kiểu giá đã phân loại |
| `aggregate_low` | `DECIMAL(10,2)` | 16.651 | Biên dưới của AggregateOffer |
| `aggregate_high` | `DECIMAL(11,2)` | 16.651 | Biên trên của AggregateOffer |
| `valid_price` | `DECIMAL(11,2)` | 5.811 | Giá hợp lệ còn hàng dùng cho lịch sử |
| `comparison_eligible` | `BOOLEAN` | 0 | Đủ điều kiện so sánh chính thức, luôn false ở bản này |
| `price_rank` | `BIGINT` | 17.100 | Hạng chính thức, luôn NULL ở bản này |
| `map_version` | `VARCHAR` | 0 | Phiên bản quy tắc liên kết |
| `ruleset_version` | `VARCHAR` | 0 | Phiên bản quy tắc thống kê |
| `preview_rank` | `INTEGER` | 14.365 | Hạng thử nghiệm của cấu hình ứng viên |
| `previous_price` | `DECIMAL(11,2)` | 7.442 | Giá tham chiếu trước đó do Gold lưu |
| `delta_pct` | `DECIMAL(31,15)` | 7.560 | Thay đổi phần trăm so với ngày lịch D−1 trên cùng chuỗi |

## `dashboard_prices` · 15.683 dòng

Giá thường kèm thống kê 30 ngày, tối đa một dòng cho mỗi `observation_id` được chọn. Có 11.289 giá hợp lệ.

| Cột | Kiểu DuckDB | Số NULL | Ý nghĩa |
|---|---|---:|---|
| `business_date` | `DATE` | 0 | Ngày nghiệp vụ theo múi giờ thị trường |
| `market` | `VARCHAR` | 0 | Thị trường VN, US hoặc KR |
| `currency` | `VARCHAR` | 0 | Đơn vị tiền của giá |
| `local_product_id` | `VARCHAR` | 0 | Khóa model cục bộ của bản Gold |
| `variant_candidate_id` | `VARCHAR` | 12.377 | Khóa cấu hình ứng viên, để trống nếu chưa đủ bằng chứng |
| `offer_id` | `VARCHAR` | 0 | Định danh chuỗi chào bán theo nguồn và điều kiện |
| `source` | `VARCHAR` | 0 | Mã nguồn thu thập |
| `seller_raw` | `VARCHAR` | 3.764 | Người bán do trang nguồn công bố |
| `brand` | `VARCHAR` | 18 | Khóa hãng chuẩn hóa |
| `family` | `VARCHAR` | 25 | Mã dòng máy chuẩn hóa |
| `product_name_raw` | `VARCHAR` | 0 | Tên sản phẩm do nguồn công bố |
| `network` | `VARCHAR` | 10.275 | Mạng đã quan sát, giữ NULL khi chưa rõ |
| `ram` | `BIGINT` | 8.073 | Dung lượng RAM chuẩn hóa theo GB |
| `storage` | `BIGINT` | 158 | Bộ nhớ lưu trữ chuẩn hóa theo GB |
| `color` | `VARCHAR` | 3.089 | Mã màu đã chuẩn hóa |
| `availability` | `VARCHAR` | 0 | Trạng thái hàng ghi nhận tại nguồn |
| `valid_price` | `DECIMAL(11,2)` | 4.394 | Giá hợp lệ còn hàng dùng cho lịch sử |
| `preview_rank` | `INTEGER` | 12.948 | Hạng thử nghiệm của cấu hình ứng viên |
| `delta_pct` | `DECIMAL(31,15)` | 6.143 | Thay đổi phần trăm so với ngày lịch D−1 trên cùng chuỗi |
| `image_src` | `VARCHAR` | 0 | URL ảnh dùng để nối image_cache |
| `image_scope` | `VARCHAR` | 0 | Mức chi tiết ảnh, model_product chỉ đến mẫu máy |
| `observation_id` | `VARCHAR` | 0 | Khóa quan sát Silver, dùng để truy vết |
| `product_url` | `VARCHAR` | 0 | URL của trang thu thập |
| `raw_sha256` | `VARCHAR` | 0 | SHA-256 nội dung thô được ghi nhận khi thu |
| `request_id` | `VARCHAR` | 0 | Định danh yêu cầu thu thập |
| `crawl_date` | `VARCHAR` | 0 | Phân vùng ngày thu thập |
| `source_key` | `VARCHAR` | 0 | Định danh chào bán tại nguồn |
| `match_status` | `VARCHAR` | 0 | Trạng thái ghép định danh |
| `quality_issue` | `VARCHAR` | 14.545 | Cờ chất lượng của quan sát |
| `ts_utc` | `TIMESTAMP` | 0 | Thời điểm quan sát đã chuyển sang kiểu thời gian UTC |
| `evidence_locator` | `VARCHAR` | 0 | Vị trí thông tin giá trong tài liệu nguồn |
| `local_path` | `VARCHAR` | 0 | Đường dẫn ảnh tính từ GOLD_ROOT |
| `source_sqlite_relpath` | `VARCHAR` | 0 | Đường dẫn tương đối tới kho thu thập riêng |
| `n` | `BIGINT` | 0 | Số giá hợp lệ trong cửa sổ trước D |
| `median_price` | `DECIMAL(11,2)` | 4.234 | Trung vị trong cửa sổ trước D |
| `prior_all_time_min` | `DECIMAL(11,2)` | 4.223 | Đáy hợp lệ từ đầu chuỗi đến hết D−1 |
| `label` | `VARCHAR` | 0 | Nhãn thống kê của Gold |

## `dashboard_ranges` · 449 dòng

Khoảng giá có hai biên hợp lệ. Khóa `observation_id`. Không dùng biên dưới để xếp hạng.

| Cột | Kiểu DuckDB | Số NULL | Ý nghĩa |
|---|---|---:|---|
| `business_date` | `DATE` | 0 | Ngày nghiệp vụ theo múi giờ thị trường |
| `source` | `VARCHAR` | 0 | Mã nguồn thu thập |
| `market` | `VARCHAR` | 0 | Thị trường VN, US hoặc KR |
| `currency` | `VARCHAR` | 0 | Đơn vị tiền của giá |
| `offer_id` | `VARCHAR` | 0 | Định danh chuỗi chào bán theo nguồn và điều kiện |
| `product_name_raw` | `VARCHAR` | 0 | Tên sản phẩm do nguồn công bố |
| `aggregate_low` | `DECIMAL(10,2)` | 0 | Biên dưới của AggregateOffer |
| `aggregate_high` | `DECIMAL(11,2)` | 0 | Biên trên của AggregateOffer |
| `availability` | `VARCHAR` | 0 | Trạng thái hàng ghi nhận tại nguồn |
| `product_url` | `VARCHAR` | 0 | URL của trang thu thập |
| `observation_id` | `VARCHAR` | 0 | Khóa quan sát Silver, dùng để truy vết |
| `candidate_ids` | `VARCHAR[]` | 0 | Các observation_id tham gia chọn bản ghi ngày |
| `local_path` | `VARCHAR` | 0 | Đường dẫn ảnh tính từ GOLD_ROOT |

## `gold_price_stats` · 34.200 dòng

Mỗi dòng ngày sinh hai bản ghi. Khóa quan sát được là `offer_id, business_date, window_days`. Khi phân tích giá luôn nối thêm `currency`, loại các khóa tiền tệ thiếu.

| Cột | Kiểu DuckDB | Số NULL | Ý nghĩa |
|---|---|---:|---|
| `offer_id` | `VARCHAR` | 0 | Định danh chuỗi chào bán theo nguồn và điều kiện |
| `business_date` | `DATE` | 0 | Ngày nghiệp vụ theo múi giờ thị trường |
| `currency` | `VARCHAR` | 548 | Đơn vị tiền của giá |
| `valid_price` | `DECIMAL(11,2)` | 11.622 | Giá hợp lệ còn hàng dùng cho lịch sử |
| `state_conflict` | `BOOLEAN` | 0 | Cờ mâu thuẫn trạng thái trong ngày |
| `quality_issue` | `VARCHAR` | 29.988 | Cờ chất lượng của quan sát |
| `ruleset_version` | `VARCHAR` | 0 | Phiên bản quy tắc thống kê |
| `window_days` | `INTEGER` | 0 | Độ dài cửa sổ lịch, 30 hoặc 45 ngày |
| `prior_all_time_min` | `DECIMAL(11,2)` | 11.280 | Đáy hợp lệ từ đầu chuỗi đến hết D−1 |
| `first_valid_date` | `DATE` | 11.280 | Ngày đầu tiên có giá hợp lệ trước D |
| `n` | `BIGINT` | 0 | Số giá hợp lệ trong cửa sổ trước D |
| `mean_price` | `DOUBLE` | 11.291 | Giá trung bình trong cửa sổ trước D |
| `stddev_price` | `DOUBLE` | 12.362 | Độ lệch chuẩn mẫu trong cửa sổ |
| `min_price` | `DECIMAL(11,2)` | 11.291 | Giá nhỏ nhất trong cửa sổ trước D |
| `max_price` | `DECIMAL(11,2)` | 11.291 | Giá lớn nhất trong cửa sổ trước D |
| `q1` | `DECIMAL(11,2)` | 11.291 | Phân vị liên tục 25% trước D |
| `median_price` | `DECIMAL(11,2)` | 11.291 | Trung vị trong cửa sổ trước D |
| `q3` | `DECIMAL(11,2)` | 11.291 | Phân vị liên tục 75% trước D |
| `missing_days` | `BIGINT` | 0 | Số ngày không có giá hợp lệ trong cửa sổ |
| `coverage` | `DOUBLE` | 0 | Tỷ lệ n trên window_days |
| `vs_median_pct` | `DOUBLE` | 12.575 | Phần trăm chênh lệch giá D so với trung vị trước D |
| `at_low` | `BOOLEAN` | 12.574 | Giá D thấp hơn hoặc bằng đáy trước D |
| `below_iqr` | `BOOLEAN` | 12.575 | Giá D dưới Q1 − 1,5 × (Q3 − Q1) |
| `label` | `VARCHAR` | 0 | Nhãn thống kê của Gold |

## `product_image` · 689 dòng

Một ảnh cho tổ hợp `local_product_id, source, image_src, image_scope` kèm quan sát đại diện. Dùng `local_product_id` để lấy thư viện ảnh.

| Cột | Kiểu DuckDB | Số NULL | Ý nghĩa |
|---|---|---:|---|
| `local_product_id` | `VARCHAR` | 0 | Khóa model cục bộ của bản Gold |
| `source` | `VARCHAR` | 0 | Mã nguồn thu thập |
| `image_src` | `VARCHAR` | 0 | URL ảnh dùng để nối image_cache |
| `image_scope` | `VARCHAR` | 0 | Mức chi tiết ảnh, model_product chỉ đến mẫu máy |
| `local_path` | `VARCHAR` | 0 | Đường dẫn ảnh tính từ GOLD_ROOT |
| `sha256` | `VARCHAR` | 0 | SHA-256 nội dung ảnh |
| `observation_id` | `VARCHAR` | 0 | Khóa quan sát Silver, dùng để truy vết |

## `image_cache` · 478 dòng

Một dòng mỗi `image_url`. Có 477 URL tải thành công, 357 mã băm nội dung khác nhau và một URL lỗi HTTP 404.

| Cột | Kiểu DuckDB | Số NULL | Ý nghĩa |
|---|---|---:|---|
| `image_url` | `VARCHAR` | 0 | URL ảnh nguồn |
| `local_path` | `VARCHAR` | 0 | Đường dẫn ảnh tính từ GOLD_ROOT |
| `sha256` | `VARCHAR` | 0 | SHA-256 nội dung ảnh |
| `bytes` | `VARCHAR` | 0 | Kích thước tệp theo byte |
| `status` | `VARCHAR` | 0 | Trạng thái tải ảnh, chỉ OK được phục vụ |
| `sources` | `VARCHAR` | 0 | Nguồn sử dụng URL ảnh |
| `silver_sha256` | `VARCHAR` | 0 | Mã băm bản Silver liên quan |

## `review_queue` · 11.052 dòng

Một dòng mỗi `observation_id` cần xem xét. Có thể do thiếu liên kết hoặc có cờ chất lượng.

| Cột | Kiểu DuckDB | Số NULL | Ý nghĩa |
|---|---|---:|---|
| `observation_id` | `VARCHAR` | 0 | Khóa quan sát Silver, dùng để truy vết |
| `source` | `VARCHAR` | 0 | Mã nguồn thu thập |
| `source_key` | `VARCHAR` | 1.403 | Định danh chào bán tại nguồn |
| `product_url` | `VARCHAR` | 0 | URL của trang thu thập |
| `quality_issue` | `VARCHAR` | 8.010 | Cờ chất lượng của quan sát |
| `match_status` | `VARCHAR` | 0 | Trạng thái ghép định danh |
| `binding_reason` | `VARCHAR` | 7.401 | Lý do gắn hoặc tách định danh |
