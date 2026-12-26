# 01 · Kiến trúc 2 máy Mac & Sổ quyết định đã chốt

**Cập nhật:** 22/12/2026 · Tài liệu tóm gọn kiến trúc chính thức bám sát [Yêu cầu.pdf](../proposals/Yêu%20cầu.pdf) và phê duyệt `[VT1]`–`[VT4]` trong [Đề Xuất Đồ Án](../proposals/Đề%20Xuất%20Đồ%20Án%20Big%20Data-20261-Nhóm%209.pdf).

---

## 1. Sơ đồ kiến trúc tổng thể (2 máy Mac)

```text
[Máy Mac 1 · Máy thu thập]
  code/daily_crawler/ (urllib.request + gzip + sha256 + sqlite3)
        │  ghi mỗi ngày 1 file/nguồn (387 file daily.sqlite3 = 26.933 dòng tới 22/12/2026)
        ▼
[Bước 2 · Bronze Ingest (Python + PyArrow)]
  Mở daily.sqlite3 (mode=ro, fetchmany) -> đóng gói thành file Bronze Parquet lớn (~64–128 MB)
  giữ nguyên cột byte nén raw_gzip + dấu vân tay raw_sha256 + nhãn ngoài phong bì (category, market)
        │  hdfs dfs -put
        ▼
┌────────────────────────────────────────────────────────────────────────────┐
│ KHO LƯU TRỮ PHÂN TÁN: HADOOP HDFS (2 máy nối mạng qua Tailscale / LAN)    │
│   Máy Mac 1: NameNode + DataNode 1        Máy Mac 2: DataNode 2            │
│   Chứa: /retail/bronze/  ──►  /retail/silver/  ──►  /retail/gold/ (Parquet)│
└────────────────────────▲────────────────────────────────▲──────────────────┘
                         │ đọc/ghi song song (Data Locality)
┌────────────────────────┴───────────┐   ┌────────────────┴──────────────────┐
│ MÁY MAC 1 (Master + Worker 1)      │   │ MÁY MAC 2 (Worker 2)              │
│ • Spark Master + Driver            │   │ • Spark Worker 2                  │
│ • Spark Worker 1                   │   │   [Bước 3] RDD mapPartitions:     │
│   (giải nén + lxml + Spark SQL)    │   │   giải nén -> sha256 -> lxml/XPath│
└────────────────────────┬───────────┘   └───────────────────────────────────┘
                         │ [Bước 4–5] Spark SQL: giá cuối ngày, nơi rẻ nhất, phát hiện bất thường
                         ▼
┌────────────────────────────────────────────────────────────────────────────┐
│ LỚP PHỤC VỤ (Serving trên Máy 1)                                           │
│   DuckDB (đọc Gold Parquet cực nhanh, đối chứng Spark SQL) -> FastAPI -> UI│
└────────────────────────────────────────────────────────────────────────────┘
```

## 2. Sổ quyết định cốt lõi

| Bước | Quyết định | Trạng thái | Ghi chú |
|---|---|---|---|
| **Bước 1** | Trọng tâm theo phê duyệt `[VT3]` của cô: tập trung sâu vào **Thu thập → Lưu trữ HDFS → Xử lý Spark (Parquet, cân nhắc đối chứng Delta) → Dashboard lịch sử & bất thường giá**. Bỏ phần thuế/vận chuyển quốc tế. | **Đã chốt (21/12)** | Khớp 100% góp ý của cô, tránh lan man. |
| **Bước 1** | Dùng **Hadoop HDFS + Apache Spark Standalone** trên **2 máy Mac**, nối mạng bằng **Tailscale** (hoặc chung Wi-Fi khi đo benchmark). Không dùng Object Storage/MinIO. | **Đã chốt (22/12)** | Đúng giáo trình trên lớp, dễ giải thích *Block 128 MB* và *Data Locality*. |
| **Bước 1** | Dựng khung thư mục chuẩn dự án lớn (`src/retail_lakehouse/`), giữ nguyên `code/daily_crawler/` và `data/`, gom đồ cũ tháng 11 vào `archive/`. | **Đã chốt (22/12)** | Đã triển khai khung rỗng; chưa viết code xử lý khi chưa duyệt từng bước. |
| **Bước 2** | Đóng gói `daily.sqlite3` thành **Bronze Parquet** trên HDFS (giữ nguyên `raw_gzip` dạng `binary`, không bung file lẻ, chưa parse HTML). | **Đang duyệt** | Chờ duyệt schema Bronze và đoạn code mẫu `sqlite3` + `pyarrow`. |
| **Bước 3** | Bóc tách HTML trên Spark: so sánh `HTMLParser` với `lxml + XPath` (`EXP-01`), xử lý bẫy hết hàng / ngừng kinh doanh / nhiều SKU. | **Chưa chốt** | Học qua 3 trang HTML thật trước khi chốt. |
| **Bước 4** | Xử lý song song & tăng dần trên Spark 2 máy (`EXP-03` 1 vs 2 máy; quyết định có chạy đối chứng `Delta Lake` `EXP-02` không). | **Chưa chốt** | Chốt quy tắc ghép cấu hình & chọn ngày nghiệp vụ. |
| **Bước 5–6** | Phép phân tích phát hiện "giảm giá thật vs giá thường ngày" + Dashboard (`DuckDB` + `FastAPI`). | **Chưa chốt** | Đảm bảo mọi điểm giá truy ngược được về HTML gốc. |

## 3. Hiện trạng môi trường Máy Mac 1 (kiểm tra ngày 22/12/2026)

- **Phần cứng:** Apple M2 · 8 nhân CPU · 16 GiB RAM.
- **Dữ liệu hiện có:** **387 file `daily.sqlite3`** (48 ngày, 8 nguồn chính) chứa **26.933 lượt tải HTML** (~4,6 GB nén trên đĩa).
- **Phần mềm đã có sẵn trên Máy 1:** Python `3.14.0`, `pyarrow 23.0.1`, `lxml 6.1.3`, `duckdb 1.5.5`, `fastapi 0.133.0`, `pytest 9.0.2`.
- **Phần mềm sẽ cần cài đồng bộ trên CẢ 2 máy Mac ở Bước 3–4:** **Java JDK 17**, **Python 3.12** (để đồng bộ tuyệt đối giữa Driver và Worker), **Hadoop HDFS**, **Apache Spark + PySpark**, và **Tailscale**.
