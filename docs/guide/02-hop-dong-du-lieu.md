# 02 · Hợp đồng dữ liệu (Bronze / Silver / Gold)

Tài liệu này định nghĩa rõ **mỗi bảng gồm những cột nào, kiểu dữ liệu gì và một dòng đại diện cho cái gì** để bạn giải thích chính xác khi bảo vệ.

---

## Tầng 1 · Bronze (`bronze_requests` trên HDFS — Đang duyệt ở Bước 2)

- **Một dòng đại diện cho:** 1 lượt crawler gửi yêu cầu tải trang HTTP (khóa duy nhất: `source` + `market` + `request_id`).
- **Bản chất:** Đọc từ 387 file `daily.sqlite3` ở chế độ chỉ đọc (`mode=ro`), **CHƯA mở/parse HTML**, chỉ đọc nhãn ngoài `payload_json` để tách 2 cột lọc `market` và `category`.

| Tên cột | Kiểu Arrow / Parquet | Nguồn lấy | Ý nghĩa & Ghi chú |
|---|---|---|---|
| `request_id` | `string` | `requests.request_id` | Mã duy nhất của lượt tải trang |
| `run_id` | `string` | `requests.run_id` | Mã đợt chạy crawler |
| `source` | `string` | `requests.source` | Tên cửa hàng (`cellphones`, `fptshop`, `hoangha`, `samsung_kr`...) |
| `market` | `string` | `payload_json["market"]` | Thị trường (`VN`, `US`, `KR`) — có sẵn 100% ở nhãn ngoài |
| `category` | `string` | `payload_json["category"]` | Nhóm hàng (`smartphone`, `laptop`) — có sẵn 100% ở nhãn ngoài |
| `crawl_date` *(cột phân vùng thư mục)* | `crawl_date=YYYY-MM-DD/` | Tên thư mục ngày của SQLite | Chuẩn Hive/Spark `partitionBy`: nằm ở tên thư mục để lọc ngày không cần mở file khác |
| `product_url` | `string` | `requests.product_url` | Đường dẫn trang sản phẩm đã tải |
| `observed_at_utc` | `string` (ISO-8601 UTC) | `requests.observed_at_utc` | Mốc giờ tải chính xác theo giờ quốc tế UTC |
| `http_status` | `int32` *(có thể null)* | `requests.http_status` | Mã HTTP (`200`, `301`, `403`, `500`...; `null` nếu đứt mạng) |
| `raw_gzip` | `binary` *(có thể null)* | `requests.raw_gzip` | Toàn bộ trang HTML **đang nén gzip** (~50–150 KB/dòng) |
| `raw_sha256` | `string` *(có thể null)* | `requests.raw_sha256` | Dấu vân tay SHA-256 (64 ký tự hex) của HTML trước khi nén |
| `raw_uncompressed_bytes` | `int64` *(có thể null)* | `payload_json["raw_uncompressed_bytes"]` | Kích thước HTML sau giải nén (byte) để thống kê 3V |
| `source_sqlite_relpath` | `string` | Đường dẫn tương đối file SQLite | Dấu vết truy ngược về đúng file `daily.sqlite3` gốc |

---

## Tầng 2 · Silver (`silver_observations` trên HDFS — Sẽ chốt chi tiết ở Bước 3)

- **Một dòng đại diện cho:** 1 mẩu bằng chứng giá / trạng thái được bóc ra từ bên trong `raw_gzip` bằng `lxml + XPath` + `json.loads`.
- **Các nhóm cột chính (khung dự kiến):**
  - **Truy vết gốc:** `observation_id` (băm SHA-256 tất định), `request_id`, `source`, `market`, `observed_at_utc`, `raw_sha256`, `parser_version`, `evidence_locator` (đường dẫn JSON-LD / RSC / XPath nơi tìm thấy số tiền).
  - **Thông tin sản phẩm & cấu hình:** `product_name_raw`, `model_key`, `storage_gb`, `color`, `ram_gb`, `image_url`.
  - **Giá & trạng thái:** `price_raw`, `price_amount` (`DECIMAL(20,2)`, không dùng `float`), `currency` (`VND`/`USD`/`KRW`), `price_kind` (giá thường / thu cũ / trả góp), `availability` (`IN_STOCK` / `OUT_OF_STOCK` / `DISCONTINUED` / `UNKNOWN`), `quality_issue` (lý do nếu trang lỗi hoặc mâu thuẫn).

---

## Tầng 3 · Gold (`gold_daily_prices` & `gold_anomalies` — Sẽ chốt chi tiết ở Bước 4–5)

- **`gold_daily_prices`:** 1 dòng = **giá đại diện cuối ngày** của đúng 1 `(sản phẩm, cấu hình, cửa hàng, loại giá)` trong 1 ngày nghiệp vụ.
  - Quy tắc cốt lõi: chỉ giá `IN_STOCK` (còn hàng) và mua thường mới được tham gia xếp hạng **"cửa hàng rẻ nhất"**; ngày thiếu dữ liệu để trống (không tự điền giá ngày cũ); giữ `observation_id` để truy ngược về trang HTML gốc.
- **`gold_anomalies` / thống kê xu hướng:** So sánh giá hôm nay với lịch sử 30–45 ngày (`min`, `max`, `avg`, `stddev`, `Δ%`) để gắn cờ **"Giảm sâu bất thường / Chạm đáy"** so với **"Bằng mức giá thường ngày"**.
