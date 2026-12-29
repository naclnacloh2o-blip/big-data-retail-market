# Retail Market Big Data · Hệ thống Lưu trữ & Xử lý Lịch sử Giá Điện thoại

Dự án môn **Big Data Storage and Processing (Nhóm 9 — HUST)**: thu thập giá điện thoại đa nguồn theo ngày, lưu trữ phân tán trên **Hadoop HDFS (2 máy Mac)**, xử lý song song & tăng dần bằng **Apache Spark (PySpark)**, và phục vụ tra cứu cửa hàng rẻ nhất cùng lịch sử biến động giá qua **DuckDB + FastAPI**.

## PriceLens · Tra cứu và phân tích giá

Xem [hướng dẫn cài đặt, API và chia sẻ cho Windows](apps/dashboard/README.md), [ERD và từ điển dữ liệu](docs/guide/pricelens-schema.md) và [kết quả kiểm thử](docs/guide/pricelens-tests.md). Dữ liệu Full48 được phục vụ ở chế độ `LOCAL_PREVIEW`.

Sau khi cài đặt, chạy tại gốc dự án và mở [dashboard](http://127.0.0.1:8000/) hoặc [Swagger](http://127.0.0.1:8000/docs).

```bash
./scripts/pricelens
```

## Cấu trúc thư mục

```text
retail_market/
├── configs/                # Cấu hình cụm 2 máy HDFS/Spark và danh mục nguồn
├── openspec/               # Đặc tả hành vi & kịch bản nghiệm thu chính thức (OpenSpec)
├── docs/                   # Bộ tài liệu chia 3 ngăn rõ ràng:
│   ├── guide/              #   4 file ngắn gọn để học bản chất thư viện & chốt từng bước
│   ├── spec/               #   Bộ đặc tả chi tiết 15 chương (01..15) nối với openspec/
│   └── proposals/          #   Đề bài & bản phê duyệt gốc của cô (Yêu cầu.pdf, Đề Xuất...)
├── src/retail_lakehouse/   # Mã nguồn chính thức chia đúng 5 tầng
│   ├── contracts/          #   Schema định nghĩa cột cho Bronze / Silver / Gold
│   ├── bronze/             #   [Bước 2] Đọc daily.sqlite3 -> đóng gói Bronze Parquet -> HDFS
│   ├── silver/             #   [Bước 3] Giải nén & bóc tách HTML (lxml/XPath) trên Spark
│   ├── gold/               #   [Bước 4–5] Spark SQL chốt giá cuối ngày, nơi rẻ nhất, bất thường
│   └── serving/            #   [Bước 6] Truy vấn DuckDB / Spark SQL + FastAPI
├── apps/dashboard/         # Giao diện web cho người xem
├── scripts/                # Lệnh chạy mỏng gọi vào src/retail_lakehouse/
├── experiments/            # Thực nghiệm đối chứng (HTMLParser vs lxml, 1 vs 2 máy, Parquet vs Delta)
├── tests/                  # Kiểm thử tự động pytest
├── code/daily_crawler/     # [GIỮ NGUYÊN] Bộ cào hằng ngày đang chạy ổn định
├── data/                   # [NGOÀI GIT] Dữ liệu gốc daily.sqlite3 (387 file tính tới 22/12/2026)
└── archive/                # [NGOÀI GIT] Lưu trữ an toàn báo cáo tháng 11 & code pilot cũ
```

## Đọc tài liệu bắt đầu từ đâu?

- **Học bản chất & chốt từng bước:** [docs/guide/00-ban-chat-he-thong-va-danh-sach-chot.md](docs/guide/00-ban-chat-he-thong-va-danh-sach-chot.md) → [01-kien-truc](docs/guide/01-kien-truc-va-quyet-dinh.md) → [02-hop-dong](docs/guide/02-hop-dong-du-lieu.md) → [03-nhat-ky](docs/guide/03-nhat-ky-duyet-va-thuc-nghiem.md)
- **Đặc tả chính thức (Spec):** [openspec/changes/specify-phone-price-history/proposal.md](openspec/changes/specify-phone-price-history/proposal.md) và [docs/spec/README.md](docs/spec/README.md) (`01`–`15`)
- **Đề bài & góp ý gốc của cô:** [docs/proposals/](docs/proposals/)

## Lưu ý vận hành dữ liệu gốc

- `code/daily_crawler/` và `data/` được giữ nguyên đường dẫn để không làm gián đoạn lịch thu thập hằng ngày. Mọi bước xử lý đều mở `daily.sqlite3` ở chế độ **chỉ đọc (`mode=ro`)**.
- `data/` và `archive/` đã nằm trong `.gitignore` để khi đẩy lên Git cho Máy 2 chỉ truyền mã nguồn nhẹ và tài liệu.
