# 03 · Nhật ký duyệt từng bước, thư viện và thực nghiệm

Nguyên tắc làm việc của dự án: **Hiểu bản chất từng thư viện, từng hàm và dữ liệu thực tế rồi mới chốt và viết code cho bước đó.** Không viết hàng loạt code khi chưa duyệt.

---

## Bảng theo dõi 6 bước triển khai

| Bước | Nội dung | Thư viện / Công cụ chính | Trạng thái |
|---|---|---|---|
| **Bước 1** | Chốt kiến trúc 2 máy Mac (**HDFS + Spark Standalone + Tailscale**), phạm vi theo góp ý `[VT3]` của cô và khung thư mục chuẩn dự án lớn | Hadoop HDFS, Apache Spark, Tailscale, Git | **Đã chốt & đã dựng khung (22/12/2026)** |
| **Bước 2** | Đọc `daily.sqlite3` (chỉ đọc) → đóng gói **Bronze Parquet** đẩy lên HDFS | `sqlite3`, `json`, `pyarrow` (`pa.schema`, `pa.Table.from_pylist`, `pq.ParquetWriter`), `hdfs dfs -put` | **Đã viết code, `pytest` xanh & chạy thử thành công ngày 14/12 (22/12/2026)** |
| **Bước 3** | Giải nén + bóc HTML bằng **`lxml` + XPath** và so sánh với **`HTMLParser`** (`EXP-01`) trên 3 chuỗi VN | `gzip`, `hashlib`, `lxml.html`, `lxml.etree.XPath`, `json`, `decimal`, `html.parser` | **Đã viết code, `pytest` 5/5 xanh & đo xong `EXP-01` trên ngày 14/12 (22/12/2026)** |
| **Bước 4** | Cài đặt cụm **2 máy Mac** và chạy **PySpark** song song + xử lý tăng dần (`EXP-03` 1 vs 2 máy; cân nhắc `EXP-02` Parquet vs Delta) | `pyspark` (`RDD.mapPartitions`, `pyspark.sql.DataFrame`, `Window`, `functions`), Java 17 | Chưa bắt đầu |
| **Bước 5** | Tính thống kê xu hướng, xếp hạng cửa hàng rẻ nhất còn hàng và phát hiện giá giảm bất thường | `pyspark.sql` (cân nhắc thêm 1 mô hình nhẹ `pyspark.ml` nếu cần) | Chưa bắt đầu |
| **Bước 6** | Lớp truy vấn phục vụ & Dashboard tra cứu giá + truy ngược HTML gốc | `duckdb`, `fastapi`, `jinja2`, `pytest` | Chưa bắt đầu |

---

## Nhật ký chi tiết

### 22/12/2026 — Hoàn thành Bước 1 & Dọn khung dự án lớn
- **Kiểm kê thực tế trên Máy Mac 1:** 387 file `daily.sqlite3` (8 nguồn chính × 48 ngày + 5 file thử 04/11), tổng **26.933 dòng** trong bảng `requests` (~4,6 GB nén); 100% dòng có sẵn nhãn `category` và `market` trong cột `payload_json`.
- **Dọn dẹp an toàn:** Xóa file rác tạm (`~$*.docx`, `.DS_Store`, `.pytest_cache`, `.mypy_cache`); di chuyển báo cáo nháp tháng 11, code `*_pilot` cũ và bản OpenSpec cũ (`reorganize-retail-platform`) vào `retail_market/archive/` (đã loại khỏi `.gitignore`); giữ nguyên `openspec/changes/specify-phone-price-history/`, `docs/spec/` (15 chương đặc tả chi tiết), `docs/proposals/` (đề bài & phê duyệt của cô), `code/daily_crawler/` và `data/`.
- **Dựng khung chính thức:** Tạo `pyproject.toml`, `.gitignore`, `configs/`, `src/retail_lakehouse/{contracts,bronze,silver,gold,serving}/`, `apps/dashboard/`, `scripts/`, `experiments/`, `tests/`, và rút gọn `docs/` còn 4 file trọng tâm + `proposals/`.
- **Bước kế tiếp:** Chuyển sang Chặng 2 (viết bộ parse HTML `lxml + XPath` cho tầng Silver và đo thử `EXP-01` trên lát cắt nhỏ).

### 22/12/2026 — Hoàn thành Chặng 1 (Bước 2: Bronze Ingest)
- **Tệp đã tạo:** `src/retail_lakehouse/contracts/bronze_schema.py`, `src/retail_lakehouse/bronze/ingest.py`, `scripts/ingest_bronze.py`, `tests/test_bronze_ingest.py`.
- **Chi tiết kỹ thuật quan trọng học được khi test:** Theo chuẩn Hive/Spark `partitionBy("crawl_date")`, cột phân vùng `crawl_date` nằm ở tên thư mục `crawl_date=YYYY-MM-DD/` và không lặp lại bên trong file Parquet để tránh xung đột kiểu (`string` vs `dictionary`) khi đọc dataset.
- **Kiểm tra:** `pytest -v tests/test_bronze_ingest.py` → `1 passed` (0,35s).
- **Chạy thử dữ liệu thật ngày `2026-12-14`:** 8 file `daily.sqlite3` (84,12 MB) → 1 file `part-000.parquet` (63,03 MB, chứa 581/581 dòng, 580 có body, 1 không body, đại diện cho 503,47 MB HTML thô). Đọc kiểm chứng thành công bằng DuckDB (`hive_partitioning=true`) không cần giải nén `raw_gzip`.

### 22/12/2026 — Hoàn thành Chặng 2 (Bước 3: Silver Parser & Đối chứng `EXP-01` trên ngày 14/12)
- **Tệp đã tạo:** `src/retail_lakehouse/contracts/silver_schema.py`, `src/retail_lakehouse/silver/{common.py,parser_htmlparser.py,parser_lxml.py,pipeline.py}`, `experiments/exp01_compare_parsers.py`, `tests/test_silver_parsers.py`.
- **Kiểm tra:** `pytest -v tests/` → `5 passed` (0,38s), kiểm chứng khớp `P0 == P1`, bẫy Hoàng Hà ngừng kinh doanh không nhặt giá gợi ý, lỗi SHA-256 và HTTP 301.
- **Kết quả đo thực tế trên 264 trang smartphone VN ngày `2026-12-14` (3 tiến trình độc lập, đo OS Peak RSS bằng `resource.getrusage`):**
  - Đối soát đúng–sai `P0` vs `P1`: chênh lệch **`0 / 264` dòng** (khớp 100%).
  - `P0 (HTMLParser)`: `6,93 s` (`38,1 trang/s`, Peak RSS `349,8 MB`) — 16 trang Hoàng Hà thiếu JSON-LD bị kẹt `UNKNOWN`.
  - `P1 (lxml cùng luật)`: `2,98 s` (`88,6 trang/s`, Peak RSS `394,2 MB`) — nhanh gấp **2,33×**, RAM nhỉnh hơn ~44 MB do dựng cây DOM.
  - `P2 (lxml + XPath DOM)`: `2,83 s` (`93,1 trang/s`, Peak RSS `364,7 MB`) — nhận diện đúng **16/16** trang Hoàng Hà `DISCONTINUED` trong khung `[grid-area:buy]`, không nhặt nhầm giá gợi ý.
