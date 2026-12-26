# 02 — Hiểu dữ liệu và kiểm kê snapshot

## 1. Mục đích và trạng thái

Tài liệu này mô tả dữ liệu thực tế dùng để đặc tả hệ thống lịch sử giá điện thoại. Nó không chứng minh parser hiện tại đúng, không biến số dòng thành số sản phẩm duy nhất và không phải báo cáo benchmark.

Các nhãn trạng thái được dùng xuyên suốt tài liệu.

| Nhãn | Ý nghĩa |
|---|---|
| **Quan sát** | Kết quả đọc trực tiếp file hoặc SQLite tại thời điểm kiểm kê |
| **Đã thống nhất** | Phạm vi hoặc quy tắc đã được người dùng duyệt |
| **Đề xuất** | Thiết kế cần được review hoặc thực nghiệm |
| **Chưa kiểm chứng** | Chưa có test hoặc bằng chứng đủ để kết luận |

**Mốc snapshot chính** là toàn bộ `data/<source>/<YYYY-MM-DD>/daily.sqlite3` có ngày thư mục từ 04/11/2026 đến hết 15/12/2026. Dữ liệu ngày 16/12/2026 đã xuất hiện trong workspace khi viết tài liệu, nhưng được loại khỏi mọi số liệu bên dưới để giữ một mốc tái lập cố định.

## 2. Phạm vi dữ liệu

### 2.1 Phạm vi nghiệp vụ đã thống nhất

- Sản phẩm phục vụ giao diện là điện thoại.
- Thị trường gồm Việt Nam, Mỹ và Hàn Quốc.
- Giá được giữ theo nguyên tệ VND, USD hoặc KRW. Chưa quy đổi tỷ giá.
- Dữ liệu ngoài điện thoại vẫn được giữ trong kho raw và có thể dùng để đánh giá khả năng lưu trữ, nhưng không thuộc nghiệp vụ giao diện phiên bản đầu.

### 2.2 Các lớp dữ liệu đang có

| Lớp hiện hữu | Vị trí | Grain quan sát được | Lưu ý |
|---|---|---|---|
| Cấu hình URL | `code/daily_crawler/sources.json` | Một URL được cấu hình cho nguồn | Cấu hình hiện tại không chứng minh đã được dùng cho mọi lượt lịch sử |
| Raw daily | `data/<source>/<date>/daily.sqlite3` | Request, response nén và metadata | Là nguồn chính của snapshot này |
| Parser output daily | Các bảng `products`, `observations` trong SQLite | Dòng do parser tại thời điểm crawl sinh ra | Không phải số sản phẩm hoặc giá duy nhất |
| Raw lịch sử | `data/<source>/<date>/.../*.html.gz` | File HTML nén theo các đợt cũ | Có hard link giữa thư mục nguồn và `_tong_hop` |
| Lịch sử dùng chung | `data/historical_shared/` | Catalog, request, observation, summary theo run | Phải nối bằng lineage trước khi kết hợp với daily |
| Silver pilot | Các artifact Parquet trong `documents/reports/` | Evidence node theo request và locator | Schema vẫn mang trạng thái pilot hoặc chưa duyệt |
| Gold pilot | `documents/reports/gold_pilot_20261114/` | Product, variant, offer, observation ứng viên | Phạm vi mẫu, chưa phải toàn kho |

## 3. Phương pháp kiểm kê

Các SQLite được mở riêng bằng URI `mode=ro`. Phép quét không gọi mạng, không chạy crawler, không ghi dữ liệu và không giải nén toàn bộ HTML vào RAM.

Các đại lượng được tính như sau.

| Đại lượng | Cách tính |
|---|---|
| Request | `count(*)` trong bảng `requests` |
| Có body | `raw_gzip IS NOT NULL` |
| HTTP 200 | `http_status = 200` |
| Byte nén daily | `sum(length(raw_gzip))` |
| Byte sau giải nén daily | Tổng `payload_json.raw_uncompressed_bytes` do collector lưu |
| Request điện thoại | `payload_json.category = 'smartphone'` |
| Observation | `count(*)` trong bảng `observations` |
| Raw lịch sử | Quét file gzip, khử lặp theo `(device, inode)` và đọc kích thước chưa nén từ gzip footer |

Giới hạn của phương pháp.

- Đây không phải snapshot nguyên tử toàn kho. Mỗi SQLite được đọc trong một kết nối riêng.
- Ngày là tên thư mục lưu dữ liệu, chưa phải ngày nghiệp vụ đã chuyển múi giờ.
- `raw_uncompressed_bytes` là metadata collector ghi tại thời điểm crawl. Phép kiểm kê này chưa giải nén và băm lại 22.751 body.
- Kích thước SQLite bao gồm bảng, index và overhead. Không cộng kích thước file SQLite với byte BLOB để gọi là dung lượng nội dung duy nhất.
- Gzip footer lưu kích thước modulo 2^32. Các file lịch sử quan sát được nhỏ hơn giới hạn này.

## 4. Tổng quan snapshot daily đến hết 15/12/2026

| Chỉ số | Kết quả quan sát |
|---|---:|
| SQLite | 331 file |
| Ngày có ít nhất một nguồn daily | 41 ngày |
| Khoảng ngày | 04/11/2026–15/12/2026 |
| Ngày trống toàn bộ trong khoảng | 26/11/2026 |
| Request | 22.862 |
| Request có body | 22.751 |
| Request HTTP 200 | 22.654 |
| Observation do parser cũ sinh | 107.328 dòng |
| Dung lượng 331 SQLite | 3.612.622.848 byte, khoảng 3,61 GB |
| Raw nén nằm trong SQLite | 2.734.878.301 byte, khoảng 2,73 GB |
| Raw sau giải nén theo metadata | 21.064.710.944 byte, khoảng 21,06 GB |
| Request điện thoại | 15.797 |
| Request điện thoại có body | 15.716 |
| Raw điện thoại nén | 2.067.454.401 byte, khoảng 2,07 GB |
| Raw điện thoại sau giải nén | 16.130.805.502 byte, khoảng 16,13 GB |

41 ngày có dữ liệu nằm trong khoảng 42 ngày theo lịch. Đây chưa phải 41 ngày đầy đủ cho mọi nguồn. Samsung US không có body ngày 17/11, còn Tiki và Hoàng Hà thiếu thêm ngày 28/11.

## 5. Kiểm kê daily theo nguồn

Các cột byte điện thoại chỉ tính request có `category = smartphone`. Dấu `?` dùng cho hai SQLite rỗng, nơi không có request để đọc trường `market`.

| Nguồn | Thị trường | Số ngày | Khoảng ngày | Request | Có body | HTTP 200 | Observation | Request điện thoại | Body điện thoại | Điện thoại nén | Điện thoại sau giải nén |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Apple KR | KR | 41 | 04/11–15/12 | 166 | 165 | 165 | 0 | 166 | 165 | 15,03 MB | 73,16 MB |
| Apple US | US | 41 | 04/11–15/12 | 168 | 165 | 165 | 0 | 168 | 165 | 22,03 MB | 186,89 MB |
| AT&T | US? | 1 | 04/11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Best Buy | US? | 1 | 04/11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CellphoneS | VN | 41 | 04/11–15/12 | 9.912 | 9.844 | 9.750 | 9.735 | 7.751 | 7.684 | 712,90 MB | 5,76 GB |
| Di Động Việt | VN | 1 | 04/11 | 3 | 3 | 3 | 0 | 3 | 3 | 0,26 MB | 2,05 MB |
| FPT Shop | VN | 41 | 04/11–15/12 | 3.559 | 3.556 | 3.556 | 3.276 | 1.355 | 1.353 | 265,38 MB | 1,95 GB |
| Hoàng Hà | VN | 40 | 04/11–15/12 | 3.780 | 3.752 | 3.752 | 1.873 | 1.400 | 1.400 | 120,86 MB | 704,18 MB |
| Samsung KR | KR | 41 | 04/11–15/12 | 2.549 | 2.543 | 2.541 | 89.893 | 2.549 | 2.543 | 653,34 MB | 4,00 GB |
| Samsung US | US | 41 thư mục, 40 có body | 04/11–15/12 | 1.921 | 1.920 | 1.920 | 1.920 | 1.921 | 1.920 | 253,35 MB | 3,33 GB |
| Thế Giới Di Động | VN | 1 | 04/11 | 2 | 2 | 2 | 8 | 2 | 2 | 0,18 MB | 1,12 MB |
| Tiki | VN | 40 | 04/11–15/12 | 801 | 800 | 800 | 623 | 481 | 480 | 24,14 MB | 121,48 MB |
| Verizon | US | 1 | 04/11 | 1 | 1 | 0 | 0 | 1 | 1 | 0,003 MB | 0,005 MB |

Observation là output parser đang lưu, không phải một mức giá độc lập. Samsung KR có thể sinh nhiều observation từ một HTML do một trang chứa nhiều variant. Apple có raw nhưng parser daily hiện không sinh observation. Hai trường hợp này cho thấy không được so chất lượng nguồn chỉ bằng tổng observation.

## 6. Raw lịch sử ngoài SQLite

Thư mục lịch sử có nhiều đường dẫn hard link cùng trỏ vào một inode. Kết quả sau đã khử lặp theo inode.

| Chỉ số | Kết quả quan sát |
|---|---:|
| Đường dẫn `*.html.gz` | 11.226 |
| HTML gzip duy nhất theo inode | 5.613 |
| Dung lượng HTML nén duy nhất | 595.730.508 byte, khoảng 595,73 MB |
| Dung lượng HTML sau giải nén theo gzip footer | 4.697.987.470 byte, khoảng 4,70 GB |
| Các gzip khác như XML hoặc text | 4 inode |
| Tổng mọi gzip duy nhất | 5.617 inode, 596.039.575 byte nén, 4.700.462.909 byte sau giải nén |

Không cộng raw lịch sử và daily thành số request duy nhất. Một phần lịch sử đã được gom hoặc dẫn xuất qua nhiều lớp. Cần đối chiếu run, raw locator và hash trước khi kết hợp.

## 7. Lát cắt cố định cho phát triển parser và Silver

Lát cắt được chọn trong quá trình đặc tả gồm điện thoại của ba retailer Việt Nam từ 08/12 đến 14/12/2026.

| Nguồn | Request điện thoại |
|---|---:|
| CellphoneS | 1.372 |
| FPT Shop | 231 |
| Hoàng Hà | 245 |
| **Tổng** | **1.848** |

Raw của lát cắt này có 182.905.912 byte nén, khoảng 174,43 MiB, và 1.482.955.972 byte sau giải nén, khoảng 1,38 GiB. Các số được lấy từ truy vấn read-only trong phiên đặc tả ngày 16/12/2026.

Khi dùng bộ đọc Silver hiện tại trên mẫu này, CellphoneS có 1.344 phản hồi HTTP 200 có trường giá và 28 chuyển hướng HTTP 301. FPT có 231 phản hồi HTTP 200, tất cả đều có nhiều trường giá từ JSON-LD và RSC. Hoàng Hà có 245 phản hồi HTTP 200, trong đó 133 có trường giá. Đây là khảo sát độ phủ của bộ đọc cũ, chưa phải nhãn xác nhận giá bán đúng.

Lát cắt này phù hợp để so parser vì có ba cấu trúc website khác nhau và vẫn đủ nhỏ để đối chiếu thủ công. Nó chưa đại diện cho Mỹ, Hàn Quốc, marketplace, trang hãng hoặc toàn bộ 41 ngày.

## 8. Ví dụ dữ liệu và cách diễn giải

### 8.1 CellphoneS

Trang HONOR 400 5G 12GB/512GB trong lát cắt có JSON-LD chứa tên, giá 11.490.000 VND và trạng thái `OutOfStock`. Giá xuất hiện cả bảy ngày 08–14/12 trong quan sát daily.

Kết luận được phép là website vẫn công bố một giá cùng trạng thái hết hàng trong các response đã lưu. Không kết luận người dùng có thể mua với mức giá đó.

### 8.2 FPT Shop

Một trang iPhone 15 có JSON-LD và dữ liệu React Server Components. Một request có thể mô tả nhiều SKU và nhiều giá theo variant. Vì vậy, không chọn giá thấp nhất trên toàn HTML trước khi nối giá với đúng cấu hình.

### 8.3 Hoàng Hà

Trong 245 request điện thoại từ 08–14/12, parser generic hiện tìm được price node ở 133 request và không tìm được ở 112 request. Kiểm tra DOM có mục tiêu cho thấy 112 response còn lại có thông báo “Sản phẩm ngừng kinh doanh”. Một số trang vẫn chứa giá của sản phẩm liên quan ở vùng khác.

Đây là lý do XPath phải giới hạn trong vùng bán của đúng sản phẩm. Giá tìm thấy ở bất kỳ vị trí nào trên trang không tự trở thành giá của sản phẩm chính.

Các ví dụ trên là quan sát khảo sát phục vụ thiết kế. Chúng sẽ trở thành bằng chứng nghiệm thu khi có fixture bất biến, expected output được duyệt và test tự động tương ứng.

## 9. Vấn đề chất lượng dữ liệu

| ID | Vấn đề | Bằng chứng hiện có | Tác động |
|---|---|---|---|
| OBS-01 | HTTP 200 nhưng không có giá hợp lệ | Hoàng Hà, Apple và các báo cáo audit cũ | Không dùng HTTP status làm điều kiện giá hợp lệ |
| OBS-02 | Một HTML chứa nhiều variant và giá | FPT, Samsung KR | Cần giữ locator và quan hệ variant–offer–price |
| OBS-03 | Giá giống nhau chưa chắc là trùng | Sáu màu Samsung có thể cùng giá | Không khử trùng chỉ theo số tiền |
| OBS-04 | Giá mâu thuẫn trong cùng trang | RSC, JSON-LD hoặc DOM có thể khác nhau | Giữ riêng evidence và trạng thái cần kiểm tra |
| OBS-05 | Giá 0 đi cùng hết hàng | Đã ghi nhận trong báo cáo chất lượng | Không đưa vào xếp hạng giá rẻ |
| OBS-06 | Ngày thiếu dữ liệu | 26/11 thiếu toàn kho, một số nguồn thiếu thêm ngày | Biểu đồ phải để khoảng trống |
| OBS-07 | Redirect hoặc body thiếu | 111 request daily không có body | Coverage phải phân biệt request, response và observation |
| OBS-08 | Trang security hoặc challenge | Đã ghi nhận ở Tiki | Không coi nội dung challenge là trang sản phẩm |
| OBS-09 | Danh tính sản phẩm xuyên nguồn chưa xác minh | Gold pilot chưa có mapping variant đã duyệt | Không gộp sản phẩm chỉ vì tên gần giống |
| OBS-10 | Ảnh có nhiều ứng viên | JSON-LD và `og:image` có thể khác ảnh hoặc màu | Lưu URL, nguồn, locator và thời điểm quan sát |

## 10. Data Quality Rules dự kiến

Các quy tắc dưới đây là yêu cầu cho pipeline mới. Trạng thái triển khai sẽ được theo dõi trong ma trận truy vết.

| ID | Quy tắc |
|---|---|
| DQR-01 | Mỗi raw body phải giữ `source`, `market`, `request_id`, URL, thời điểm, HTTP status, raw locator và SHA-256 khi có body |
| DQR-02 | Body chỉ được parse sau khi giải nén thành công và hash khớp metadata |
| DQR-03 | Mọi trường trích xuất phải giữ locator hoặc evidence path đủ để truy về raw |
| DQR-04 | Giá phải giữ giá trị gốc, số tiền chuẩn hóa, tiền tệ, loại giá và trạng thái parse |
| DQR-05 | Giá chỉ vào chuỗi so sánh khi nối được với đúng variant, offer, thị trường và điều kiện mua đã duyệt |
| DQR-06 | Ngày không có observation hợp lệ được giữ là ngày thiếu, không forward-fill |
| DQR-07 | Giá 0, hết hàng, ngừng kinh doanh và chưa rõ điều kiện phải có trạng thái riêng |
| DQR-08 | Chạy lại cùng request, raw hash và parser version không sinh thêm observation nghiệp vụ |
| DQR-09 | Khi parser version thay đổi, manifest phải xác định request nào cần replay và lý do |
| DQR-10 | Không trộn tiền tệ trong cùng phép xếp hạng hoặc thống kê nếu chưa có quy tắc quy đổi được duyệt |

## 11. Khóa và lineage quan sát được

SQLite daily hiện có `request_id` làm khóa request trong từng file. Pipeline mới cần coi khóa request ở phạm vi kho là tổ hợp tối thiểu sau.

```text
(source, market, request_id)
```

`raw_sha256` nhận diện nội dung response đã giải nén. Nó không thay thế request identity vì cùng nội dung có thể được quan sát ở nhiều ngày và mọi ngày vẫn cần xuất hiện trên biểu đồ.

Một output Silver dự kiến cần ít nhất các thành phần sau để tái lập danh tính.

```text
(schema_version, parser_version, source, market,
 request_id, entity_type, node_locator)
```

Xem [hợp đồng định danh đề xuất](05-data-contracts.md) cho product, variant và offer. Không dùng tên sản phẩm làm khóa duy nhất.

## 12. Cách tái lập kiểm kê

Từ thư mục `retail_market`, truy vấn một SQLite mà không thay đổi dữ liệu.

```bash
sqlite3 -readonly data/cellphones/2026-12-15/daily.sqlite3 \
  "SELECT count(*), count(raw_gzip), sum(http_status = 200) FROM requests;"
```

Kiểm tra schema trước khi sử dụng các trường JSON.

```bash
sqlite3 -readonly data/cellphones/2026-12-15/daily.sqlite3 \
  "PRAGMA table_info(requests);"
```

Khi viết script kiểm kê toàn kho, phải áp dụng các điều kiện sau.

1. Chỉ chọn đường dẫn khớp `data/*/YYYY-MM-DD/daily.sqlite3` và ngày không sau 15/12/2026.
2. Mở bằng URI `file:<path>?mode=ro`, bật `PRAGMA query_only=ON` và đọc trong transaction.
3. Ghi lại đường dẫn, kích thước, mtime trước và sau khi đọc.
4. Tách số request, body, HTTP status, observation, category và byte. Không gộp các grain.
5. Với raw lịch sử, khử hard link theo `(device, inode)` trước khi cộng dung lượng.
6. Lưu script, phiên bản code, thời gian chạy và checksum output cùng báo cáo thực nghiệm.

Các nguồn đối chiếu hiện có gồm [kiểm kê raw 12/11](../documents/reports/kiem_ke_du_lieu_goc_20261112/README.md), [EDA tổng hợp 12/11](../documents/reports/EDA_TONG_HOP_RAW_VA_PIPELINE_20261112.md), [chất lượng dữ liệu 13/11](../documents/reports/danh_gia_chat_luong_du_lieu_20261113/fields_README.md) và [chất lượng Silver 14/11](../documents/reports/danh_gia_chat_luong_silver_20261114/README.md). Các tài liệu đó là snapshot lịch sử, không thay thế số liệu chốt đến 15/12 trong tài liệu này.

## 13. Kết luận dùng cho các phần spec sau

- Raw daily điện thoại đã lớn hơn 16 GB sau giải nén, trong khi từng ngày gần đây khoảng 527 MB. Hệ thống có thể xử lý theo ngày hoặc partition mà không cần nạp toàn kho vào RAM.
- Dữ liệu đầu vào có nhiều nguồn, nhiều cấu trúc HTML và nhiều trạng thái chất lượng. Parser cần theo nguồn và phải lưu evidence.
- Số observation không phản ánh số sản phẩm duy nhất. Mô hình product–variant–offer–observation và identity rules phải được hoàn thiện trước khi xây biểu đồ liên nguồn.
- Snapshot 1.848 request là baseline phát triển parser. Snapshot toàn kho đến 15/12 là baseline đánh giá storage, full processing và incremental processing.
- Dữ liệu ngày 16/12 trở đi là đầu vào phù hợp cho kịch bản incremental sau khi baseline được đóng băng bằng manifest và hash.
