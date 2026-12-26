# 04 · Kiến thức nền (Base): Kiến trúc 2 máy, HDFS, Spark `mapPartitions` & Chịu lỗi (Fault Tolerance)

**Trạng thái trung thực tính tới 22/12/2026:**
- Hai bước ta vừa code chạy thử (`Bronze ingest` và `Silver parser lxml`) hiện mới đang chạy **thuần Python trên ổ cứng cục bộ Máy Mac 1** để kiểm chứng đúng–sai trước.
- **Ta CHƯA cài Java 17, CHƯA cài Hadoop HDFS và CHƯA cài Apache Spark.**
- Tài liệu này giải thích **tận gốc kiến trúc dự kiến** và **6 khái niệm nền tảng (Base)** kèm link gốc của Apache để bạn hiểu chắc 100% trước khi bắt tay cài đặt cụm 2 máy.

---

## 1. Kiến trúc dự kiến trọn bộ trên 2 máy Mac

Mục tiêu của hệ thống là ghép **2 máy Mac** (nối qua mạng LAN/Wi-Fi chung hoặc mạng LAN ảo **Tailscale**) thành **1 cụm lưu trữ và xử lý song song**:

```text
                        [TẦNG 1 · THU THẬP — ĐANG CHẠY SẴN TRÊN MAC 1]
                  code/daily_crawler/ -> data/<nguồn>/<ngày>/daily.sqlite3
                                           │
                                           │ (Python + PyArrow: gom thành Bronze Parquet)
                                           │ hdfs dfs -put
                                           ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                       TẦNG 2 · LƯU TRỮ PHÂN TÁN — HADOOP HDFS                          │
│                                                                                        │
│   MÁY MAC 1                                       MÁY MAC 2                            │
│   • NameNode (cổng 9000 / Web UI :9870)           • DataNode 2                         │
│     -> Giữ mục lục: file nào nằm ở đâu              -> Góp ổ cứng lưu Block dữ liệu    │
│   • DataNode 1                                                                         │
│     -> Góp ổ cứng lưu Block dữ liệu               [Replication = 2: mỗi mảnh lưu ở     │
│                                                    CẢ 2 MÁY để hỏng 1 máy không mất!]  │
│                                                                                        │
│   Cây thư mục trên HDFS:                                                               │
│     /retail/bronze/requests/crawl_date=YYYY-MM-DD/part-000.parquet                     │
│     /retail/silver/observations/crawl_date=YYYY-MM-DD/*.parquet                        │
│     /retail/gold/daily_prices/version=vNNN/*.parquet                                   │
│     /retail/manifests/processed_requests/*.parquet                                     │
└───────────────────────────▲────────────────────────────────────▲───────────────────────┘
                            │ đọc/ghi song song (Data Locality)  │
┌───────────────────────────┴────────────────────────────────────┴───────────────────────┐
│                    TẦNG 3 · XỬ LÝ SONG SONG — APACHE SPARK STANDALONE                  │
│                                                                                        │
│   MÁY MAC 1                                       MÁY MAC 2                            │
│   • Spark Master (cổng 7077 / Web UI :8080)       • Spark Worker 2 -> Executor 2       │
│   • Spark Driver (chạy code PySpark của mình)       -> Tự đọc mảnh trên ổ Mac 2        │
│   • Spark Worker 1 -> Executor 1                    -> Chạy mapPartitions(lxml)        │
│     -> Tự đọc mảnh trên ổ Mac 1                     -> Tham gia Spark SQL tính Gold    │
│     -> Chạy mapPartitions(lxml) & Spark SQL                                            │
└───────────────────────────┬────────────────────────────────────────────────────────────┘
                            │ xuất bản bản Gold đã kiểm duyệt (Atomic Publish)
                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                  TẦNG 4 · PHỤC VỤ & DASHBOARD (CHẠY TRÊN MAC 1)                        │
│   DuckDB (đọc Gold Parquet cực nhanh, vài ms) -> FastAPI -> Trình duyệt Dashboard      │
│   • Tab 1: Tổng quan 3V, tỷ lệ lỗi/hết hàng, cảnh báo giảm giá bất thường              │
│   • Tab 2: Tìm máy, chọn dung lượng/màu, cửa hàng rẻ nhất, biểu đồ lịch sử + truy gốc  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Sáu kiến thức nền tảng (The Base) — Hiểu gốc + Link chính thức

### Base 1 · HDFS là gì? (`NameNode`, `DataNode`, `Block`, `Replication`)
*Tài liệu gốc:* [Apache Hadoop HDFS Architecture](https://hadoop.apache.org/docs/stable/hadoop-project-dist/hadoop-hdfs/HdfsDesign.html)

HDFS (**Hadoop Distributed File System**) là một hệ thống file phân tán biến ổ cứng của nhiều máy tính thành **1 ổ đĩa khổng lồ duy nhất** (đường dẫn bắt đầu bằng `hdfs://IP-May-1:9000/...`). Nó gồm 4 khái niệm cốt lõi:
1. **Block (Khối dữ liệu — mặc định `128 MB`):** Khi bạn chép 1 file `300 MB` vào HDFS, HDFS tự cắt thành 3 mảnh rời: `Block 1 (128 MB)`, `Block 2 (128 MB)`, `Block 3 (44 MB)` — bạn không cần viết code cắt.
2. **NameNode (Thủ thư giữ mục lục — chạy trên Mac 1):** Không lưu dữ liệu thật, chỉ lưu trong RAM danh sách tên file và ghi chú *"Block 1 đang ở Mac 1 và Mac 2, Block 2 đang ở..."*. Mở trình duyệt cổng `:9870` là xem được giao diện quản lý của NameNode.
3. **DataNode (Thủ kho giữ hàng — chạy trên cả Mac 1 và Mac 2):** Là nơi thực sự ghi các cục Block 128 MB lên ổ cứng từng máy. Cứ mỗi 3 giây, DataNode gửi tín hiệu nhịp tim (**Heartbeat**) báo cho NameNode biết *"tôi vẫn sống"*.
4. **Replication Factor (Hệ số nhân bản):** Với 2 máy Mac, ta cấu hình `dfs.replication = 2`. Nghĩa là mỗi Block dữ liệu được lưu **1 bản ở Mac 1 và 1 bản sao y hệt ở Mac 2**.
   - **Data Locality (Tính cục bộ dữ liệu):** Khi Spark cần xử lý `Block 2`, nó hỏi NameNode xem `Block 2` đang nằm ở đâu, rồi gửi lệnh xử lý tới đúng CPU máy đang giữ sẵn cục đó — đỡ phải bắn hàng GB dữ liệu qua mạng Wi-Fi!

> **Lưu ý tránh lỗi Small Files của HDFS:** Vì mỗi file và mỗi block đều tốn 1 dòng ghi chú trong RAM của NameNode, HDFS rất ghét hàng vạn file 50 KB lẻ tẻ. Đó là lý do Bước 2 ta gom 8 file SQLite (581 trang HTML) thành **1 file Bronze Parquet ~63 MB/ngày** trước khi đẩy lên HDFS.

---

### Base 2 · Kiến trúc Spark (`Driver`, `Master`, `Worker`, `Executor`, `Partition`)
*Tài liệu gốc:* [Apache Spark Cluster Mode Overview](https://spark.apache.org/docs/latest/cluster-overview.html)

Khi bật cụm Spark Standalone trên 2 máy Mac, có 5 vai trò bạn cần phân biệt rạch ròi:
- **Driver (Ông đạo diễn — chạy script Python của bạn trên Mac 1):** Đọc code `PySpark`, lên kế hoạch chia việc thành các bước (DAG) rồi gửi yêu cầu xin tài nguyên từ Master.
- **Cluster Manager / Spark Master (Quản đốc — chạy trên Mac 1, Web UI `:8080`):** Biết cụm có bao nhiêu máy Worker, mỗi máy còn trống bao nhiêu nhân CPU và bao nhiêu GB RAM.
- **Worker (Quản lý từng máy — chạy trên Mac 1 và Mac 2):** Nhận lệnh từ Master để mở ra các **Executor**.
- **Executor (Công nhân thực sự chạy tính toán — chạy trên Mac 1 và Mac 2):** Mỗi Executor ôm 1 phần CPU + RAM để chạy các **Task** song song.
- **Partition (Mảnh dữ liệu):** Spark chia 1 bảng lớn (ví dụ 26.933 dòng Bronze) thành `N` mảnh nhỏ độc lập (ví dụ `16` mảnh, mỗi mảnh ~1.700 dòng). Quy tắc vàng của Spark: **1 mảnh (Partition) = 1 nhiệm vụ (Task) chạy trên 1 nhân CPU**. Nhờ vậy Mac 1 và Mac 2 mỗi máy cùng lúc gặm nhiều mảnh song song!

---

### Base 3 · `map` khác gì `mapPartitions`? *(Slide gốc có nói không?)*
*Tài liệu gốc:* [Spark RDD Programming Guide](https://spark.apache.org/docs/latest/rdd-programming-guide.html) · [PySpark `RDD.mapPartitions` API](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.RDD.mapPartitions.html)

- **Slide đề bài (`Yêu cầu.pdf` và `Proposal_BigData.pdf`) có nhắc tên hàm `mapPartitions` không?**
  **KHÔNG.** Slide chỉ yêu cầu ở mức kiến trúc (*HDFS + Apache Spark*). `mapPartitions` là **hàm lập trình cụ thể bên trong PySpark** ta chọn dùng cho bước bóc HTML để chạy hiệu quả nhất.
- **So sánh trực quan `map` vs `mapPartitions`** trên 1 mảnh (Partition) gồm **500 trang HTML**:

| Cách gọi trong PySpark | Cách chạy thực tế trên Worker | Vấn đề / Ưu điểm |
|---|---|---|
| **`rdd.map(ham_parse_1_trang)`** | Gọi hàm **500 lần lẻ tẻ** cho từng dòng một. | Nếu trong hàm có bước khởi tạo/biên dịch bộ XPath (`etree.XPath(...)`) hay mở kết nối, nó phải **khởi tạo lại 500 lần** cho 500 trang! |
| **`rdd.mapPartitions(ham_parse_ca_manh)`** | Đưa nguyên **1 ống dẫn (`iterator`) gồm 500 trang** vào hàm **đúng 1 lần duy nhất**. | Hàm biên dịch bộ XPath **1 lần duy nhất ở đầu mảnh**, rồi lặp `for row in partition:` xử lý cuốn chiếu từng trang (`yield` xong thả RAM cây `lxml` ngay), xong mảnh là xong! |

Ví dụ 6 dòng nhìn phát hiểu luôn:
```python
def parse_one_partition(rows_iterator):
    # Chạy ĐÚNG 1 LẦN cho cả mảnh 500 trang trên Worker
    selectors = compile_xpath_selectors()
    for row in rows_iterator:
        # Bóc từng trang, trả kết quả ngay rồi giải phóng cây lxml
        for silver_row in parse_request_lxml(row, selectors):
            yield silver_row

silver_rdd = bronze_df.rdd.mapPartitions(parse_one_partition)
```

---

### Base 4 · Fault Tolerance / Node Tolerance (Chịu lỗi) — Gồm đúng 3 tầng rõ rệt!
*Tài liệu gốc:* [HDFS Data Replication](https://hadoop.apache.org/docs/stable/hadoop-project-dist/hadoop-hdfs/HdfsDesign.html#Data_Replication) · [Spark RDD Lineage](https://spark.apache.org/docs/latest/rdd-programming-guide.html#resilient-distributed-datasets-rdds)

Khi nhắc tới **"Fault Tolerance / Node Tolerance"** trong đồ án Big Data, bạn tách thành **3 lớp bảo vệ độc lập** để trình bày và demo cực thuyết phục:

| Tầng chịu lỗi | Tình huống sự cố | Cơ chế tự chống chịu của hệ thống | Cách demo sống trước mặt cô |
|---|---|---|---|
| **1. Node Tolerance ở Lưu trữ (HDFS)** | Máy Mac 2 bị sập nguồn / rớt mạng Wi-Fi đột ngột. | Vì `dfs.replication = 2`, mọi Block trên Mac 2 đều có bản sao trên Mac 1. NameNode thấy mất Heartbeat của DataNode 2 thì tự điều hướng mọi lệnh đọc sang bản sao trên Mac 1 → **không mất 1 byte dữ liệu nào**. | Tắt dịch vụ `datanode` trên Mac 2 → chạy lệnh đọc lại bảng trên HDFS vẫn ra đủ 100% số dòng! |
| **2. Task / Node Tolerance ở Tính toán (Spark)** | Máy Mac 2 đang chạy dở Task bóc mảnh số 3 thì bị tắt Executor / đứt mạng. | Spark lưu lại **Lineage (Sơ đồ phả hệ phép biến đổi)**: biết mảnh số 3 đọc từ Block nào trên HDFS. Master thấy Executor 2 mất kết nối → **tự lập lịch chạy lại đúng mảnh số 3 đó trên Executor của Mac 1** (không phải chạy lại từ đầu các mảnh đã xong!). | Tắt Executor Mac 2 giữa lúc job đang chạy → xem Spark UI tự đánh dấu task fail ở Mac 2 và retry thành công ở Mac 1. |
| **3. Atomic Publish & Idempotency ở Ứng dụng (Chống ghi rách & trùng lặp)** | Mất điện hoặc bấm `Ctrl+C` đúng lúc job đang ghi dở bảng Gold mới. | Job luôn ghi ra thư mục phiên bản mới (`version=v002_staging/`), chạy xong và đối soát đủ số dòng mới đổi con trỏ `current_version.json` sang `v002`. Nếu sập giữa chừng: **Dashboard vẫn đọc bản cũ `v001` nguyên vẹn**, còn khi chạy lại job sẽ dùng `LEFT ANTI JOIN` + mã `observation_id` tất định nên **không bị nhân đôi dòng**. | Bật cờ `--simulate-crash` làm job lỗi trước bước công bố → F5 Dashboard vẫn sống với dữ liệu cũ → chạy lại không cờ → lên bản mới sạch sẽ. |

---

### Base 5 · Parquet + Hive Partitioning + Incremental Processing
*Tài liệu gốc:* [Apache Parquet Overview](https://parquet.apache.org/docs/overview/) · [Spark SQL Partition Discovery](https://spark.apache.org/docs/latest/sql-programming-guide.html#partition-discovery)

- **Parquet (Columnar Storage):** Lưu từng cột riêng biệt. Nếu bảng có 12 cột trong đó cột `raw_gzip` nặng 63 MB còn cột `category` nặng 1 KB, khi Spark chạy `SELECT count(*) WHERE category='smartphone'`, nó chỉ đọc đúng 1 KB cột `category`, bỏ qua hoàn toàn 63 MB `raw_gzip` (*Column Pruning*).
- **Hive Partitioning (`crawl_date=2026-12-14/`):** Đặt cột ngày làm tên thư mục. Khi cần lọc `WHERE crawl_date = '2026-12-14'`, Spark bỏ qua luôn 47 thư mục ngày khác không thèm mở (*Partition Pruning*).
- **Incremental Processing (`LEFT ANTI JOIN` với `Manifest`):** So bảng Bronze với danh sách `request_id` đã xử lý thành công để **chỉ chạy `mapPartitions(lxml)` cho ngày mới phát sinh**, không bao giờ parse lại 47 ngày cũ.

---

### Base 6 · Vì sao cần tách lớp Batch (`Spark`) và lớp Serving (`DuckDB + FastAPI`)?
*Tài liệu gốc:* [DuckDB Reading Parquet](https://duckdb.org/docs/stable/data/parquet/overview.html)

- **Apache Spark** là động cơ **xử lý lô (Batch)** tối ưu cho hàng chục GB trên nhiều máy, nhưng mỗi lần khởi động job phân tán tốn vài giây lập lịch.
- **DuckDB** là động cơ SQL phân tích nhúng chạy ngay trong Python (cũng viết bằng C++), đọc trực tiếp bảng **Gold Parquet** nhỏ gọn (~vài MB) và trả kết quả lọc/tìm kiếm/biểu đồ lịch sử cho **FastAPI** chỉ trong **vài mili-giây** (và ta sẽ đo đối chứng trực tiếp `DuckDB` vs `Spark SQL` ở `EXP-04` để có số liệu chứng minh!).
