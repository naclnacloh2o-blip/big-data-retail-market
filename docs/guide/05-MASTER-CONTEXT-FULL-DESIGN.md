# Nhóm 9 | Thiết kế hệ thống theo dõi giá điện thoại đa nguồn

**Big Data Storage and Processing, SOICT – HUST**  
**Chốt dữ liệu đến 25/12/2026 theo giờ Việt Nam.** Tài liệu điều hành duy nhất để tiếp tục từ M1 đến M6. Đường dẫn trong dấu nháy ngược tính từ thư mục `retail_market/`.

> **Điểm bắt đầu cho phiên kế tiếp**  
> Mở [bảng gán nhãn](../labeling/Bang_Gan_Nhan_San_Pham_Nhom9.xlsx) và kiểm tra các ca M1 ở mục 4. Đã có crawler, Bronze và Silver chạy thử trên một máy. Còn thiếu quy tắc xác định đúng sản phẩm, cấu hình và bộ nhãn kiểm thử độc lập. Cụm HDFS, PySpark phân tán, Gold, Serving và các thử nghiệm tiếp theo chưa có kết quả triển khai trong luồng chính.

| Đọc nhanh | Nội dung |
|---|---|
| [1. Phạm vi](#scope) | Mục tiêu, góp ý của giảng viên, nguyên tắc làm việc |
| [2. Hiện trạng](#facts) | Kiểm kê 25/12, kết quả 14/12, tệp đang có |
| [3. Bằng chứng](#evidence) | Sản phẩm lẫn, màu và SKU, nguồn đặc thù, JDK và hai DataNode |
| [4. M1](#m1) | Khám phá dữ liệu, gán nhãn và đóng băng mẫu |
| [5. M2](#m2) | Hạ tầng, HDFS và Bronze |
| [6. M3](#m3) | Silver trên PySpark, tăng dần, phục hồi |
| [7. M4](#m4) | Sáu khóa, ánh xạ, chốt giá, xếp hạng và biến động |
| [8. M5](#m5) | Thống kê, IQR và KMeans |
| [9. M6](#m6) | Công bố, DuckDB, FastAPI, giao diện |
| [10. Đối chứng](#exp) | EXP-01 đến EXP-04 và điều kiện báo cáo |

### Cách dùng bằng chứng

- **[Quan sát dữ liệu thật]** ghi những gì đọc được từ SQLite, HTML, Parquet, mã nguồn hoặc nhật ký đo đã ghi ngày. Kết quả một lần chạy chỉ áp dụng cho mẫu và môi trường đó.
- **[Tài liệu chính thức]** dẫn hồ sơ môn học hoặc tài liệu nhà phát triển. Quyết định của nhóm được nêu riêng để phân biệt với yêu cầu của cô và mặc định của thư viện.
- **[Thiết kế đề xuất chưa chạy]** mô tả đích triển khai, gồm cả lựa chọn nhóm thống nhất sẽ thử. Chỉ đánh dấu đạt khi có bằng chứng. Các ví dụ ngưỡng và ngân sách tài nguyên có thể thay đổi sau thực nghiệm.

Khi có khác biệt, dùng quy tắc tại đây cho công việc mới, giữ nguyên mã và số đo cũ để tái lập. Ghi ngày, phạm vi, lý do, phiên bản, kết quả, liên kết tới kiểm thử và thay đổi quyết định ngay tại mục liên quan. Tài liệu này thay các mô tả dự kiến mâu thuẫn trong guide 00–04 và spec ngày 16/12. Mã nguồn cho biết cái gì đã chạy. Việc ghi thiết kế không xác nhận giảng viên đã duyệt từng chi tiết.

<a id="scope"></a>
## 1. Bài toán và tiêu chí của môn

**[Tài liệu chính thức]** [Yêu cầu môn học, trang 5](../proposals/Yêu%20cầu.pdf) yêu cầu nêu nguồn, dữ liệu, khó khăn, dung lượng, xử lý và trực quan hóa. Cần thống kê. ML/AI được khuyến khích khi giúp giải quyết vấn đề. [Đề xuất có nhận xét, trang 1–2](../proposals/Đề%20Xuất%20Đồ%20Án%20Big%20Data-20261-Nhóm%209.pdf) và [slide Nhóm 9, trang 2](../proposals/Proposal_BigData.pdf) là hồ sơ gốc.

| Ý kiến | Điều nhóm phải chứng minh |
|---|---|
| VT1 – API cho phép lấy gì, có bị giới hạn hoặc chặn không | Lập danh mục URL, ghi HTTP status, tần suất, trường nhìn thấy, chuyển hướng và lỗi. Phân biệt trang HTML công khai với API. Không coi HTTP 200 là đã lấy đúng sản phẩm. |
| VT2 – Bóc tách thông tin bằng cách nào | Minh họa tải HTML, giải nén, xác minh SHA, JSON-LD, XPath, dữ liệu cấu hình nhúng, kiểm chứng thủ công và truy nguyên từng trường. |
| VT3 – “tập trung hơn vào phần xử lý dữ liệu thu thập và lưu trữ” | Nhóm rút thuế, vận chuyển và dự toán chi phí nhập khẩu khỏi bản này. Trình bày HDFS, Spark, tăng dần, chịu lỗi và chi phí thực tế. |
| VT4 – Số lượng đối tượng/bản ghi | Đếm tách URL, request, HTML có nội dung, bằng chứng, model, variant và offer. Chưa đếm model chuẩn khi chưa xác minh ánh xạ. |

**[Thiết kế đề xuất chưa chạy]** Người xem chọn thị trường, ngày, model, RAM, dung lượng và màu. Hai màn hình phục vụ ba nhu cầu. Danh sách hiển thị tối đa một thẻ mỗi model với giá từ và bản tương ứng. Chi tiết cho đổi cấu hình, so sánh đúng hàng còn bán, xem ảnh và sản phẩm liên quan. Biểu đồ theo ngày giữ khoảng trống, đánh dấu mức giảm khác thường, đáy lịch sử hoặc giá cần kiểm tra. Mỗi điểm mở được bằng chứng HTML đã lưu. “Còn hàng” chỉ phản ánh lần quan sát cuối ngày tại website. Giá trả thẳng chưa xác nhận thanh toán hoặc tồn kho ở từng chi nhánh.

Giữ VN/VND, US/USD, KR/KRW riêng. Giữ raw của laptop, màn hình và trang lỗi để kiểm tra, chỉ phục vụ điện thoại. Không dùng LLM để suy diễn nguyên nhân giảm. Logic ứng dụng viết bằng Python, PySpark và SQL. Java phục vụ môi trường chạy.

**Cách làm ở mỗi mốc.** Theo [OpenSpec](../../openspec/changes/specify-phone-price-history/) và [quy trình D14](../spec/10-decisions.md), trước khi code cần giải thích đầu vào, đầu ra, hàm/thư viện, từng cấu hình quan trọng, lợi ích, chi phí nếu thay đổi, ví dụ và cách nghiệm thu. Ghi rõ phần đã được duyệt. Giữ crawler đang chạy và `data/` nguyên trạng. Thực hiện theo phạm vi người dùng giao. Kiểm tra bằng `pytest` và đối soát tính đúng trước đo tốc độ. Không dùng việc hai bộ đọc khớp nhau làm bằng chứng giá đúng.

**Hồ sơ tra cứu.** [Đề xuất](../../openspec/changes/specify-phone-price-history/proposal.md), [thiết kế](../../openspec/changes/specify-phone-price-history/design.md), [nhiệm vụ](../../openspec/changes/specify-phone-price-history/tasks.md), [kịch bản giá](../../openspec/changes/specify-phone-price-history/specs/phone-price-history/spec.md), [kịch bản xử lý](../../openspec/changes/specify-phone-price-history/specs/retail-data-processing/spec.md). [Mục lục 15 chương](../spec/README.md) gồm 01–04 phạm vi, dữ liệu, nghiệp vụ và Q-01…06, 05–09 hợp đồng, yêu cầu, thiết kế, thử nghiệm và truy vết, 10–15 quyết định, công nghệ, thư viện, trường, luồng và bảo vệ.

<a id="facts"></a>
## 2. Kiểm kê và ranh giới giữa kết quả với kế hoạch

### 2.1. [Quan sát dữ liệu thật] Toàn kho đến 25/12/2026

Đếm file `data/<source>/YYYY-MM-DD/daily.sqlite3` theo ngày thư mục từ 04/11/2026. Mở SQLite đã đóng sổ ở `mode=ro&immutable=1`. Tính khóa phân biệt theo bộ ba đầy đủ, đếm thân phản hồi khác rỗng, cộng độ dài gzip và đối chiếu độ dài sau giải nén cùng SHA-256. Đơn vị GB dùng 10⁹ byte, MiB dùng 2²⁰ byte.

| Chỉ tiêu | Mốc chính 25/12 | Đối chiếu cũ 22/12 |
|---|---:|---:|
| File SQLite hằng ngày | 411 | 387 |
| Dung lượng file SQLite (byte) | 4.489.023.488 | 4.233.052.160 |
| Ngày có dữ liệu / ngày lịch | 51 / 52 | 48 / 49 |
| Request / khóa riêng biệt | 28.676 / 28.676 | 26.933 / 26.933 |
| Có nội dung / không có nội dung | 28.551 / 125 | 26.811 / 122 |
| Tổng `raw_gzip` (byte) | 3.388.250.336 | 3.199.092.717 |
| HTML sau giải nén (byte) | 26.274.499.307 | 24.775.089.086 |
| Request có `category=smartphone` | 19.751 | 18.566 |
| HTML smartphone sau giải nén | 20.098.679.147 byte | khoảng 18,932 GB |

Đến 25/12, 125 request thiếu nội dung gồm 97 HTTP 301 và 28 thiếu mã HTTP. Toàn bộ 28.551 thân phản hồi giải nén khớp độ dài đã lưu và SHA-256. Thư mục `data/` rộng hơn tập SQLite, chiếm khoảng 5,03 GiB trên đĩa (`du -sk` trả 5.275.888 KiB), gồm cả lịch sử và các tệp khác. Không cộng trùng bản liên kết khi dự trù đĩa. Tổng dung lượng HTML không phải RAM đỉnh.

| Nguồn | File | Request | Trong đó smartphone | URL điện thoại hiện hành | Laptop | Khác |
|---|---:|---:|---:|---:|---:|---:|
| cellphones | 51 | 12.475 | 9.714 | 196 | 60 | 0 |
| fptshop | 51 | 4.439 | 1.685 | 33 | 55 | 0 |
| hoangha | 50 | 4.760 | 1.750 | 35 | 62 | 0 |
| tiki | 50 | 1.002 | 602 | 12 | 4 | 4 |
| samsung_us | 51 | 2.401 | 2.401 | 48 | 0 | 0 |
| samsung_kr | 51 | 3.179 | 3.179 | 63 | 0 | 0 |
| apple_us | 51 | 208 | 208 | 4 | 0 | 0 |
| apple_kr | 51 | 206 | 206 | 4 | 0 | 0 |
| Lần thử ngoài 8 nguồn | 5 | 6 | 6 | 0 | 0 | 0 |
| **Tổng** | **411** | **28.676** | **19.751** | **395** | **181** | **4** |

Thiếu 26/11 toàn kho. Hoàng Hà và Tiki thiếu thêm 28/11. Năm file thử ngày 04/11 gồm didongviet (3), thegioididong (2), verizon_us (1), att_us và bestbuy_us (0). Chỉ 8 nguồn chính có 406 file, 28.670 request và 19.745 request smartphone.

[Danh mục nguồn](../../code/daily_crawler/sources.json) có **580 URL phân biệt**. 276 điện thoại VN + 119 quốc tế = 395. Bốn URL `unknown` là màn hình Tiki. Ngày 25/12, cả 8 nguồn có SQLite, 581 request gồm đủ 580 URL và một URL laptop Hoàng Hà ngoài danh mục (`asus-gaming-v16-v3607vu-tk416w`). Chia việc theo danh mục, giữ đủ request trong Bronze. SHA-256 của danh mục tại thời điểm tạo sổ là `d807f95011320755e29661ed0231a8e24c71ce088b598840c2a6d9aaf70fc11e`.

### 2.2. [Quan sát dữ liệu thật] Phần đã chạy trên một Mac

| Thành phần | Kết quả có bằng chứng | Giới hạn |
|---|---|---|
| [Crawler](../../code/daily_crawler/collector.py) | HTTP, gzip, SHA-256, SQLite. `requests` là dữ liệu gốc. `products` và `observations` là kết quả bộ đọc cũ | Một request có thể tạo 0, 1 hoặc nhiều quan sát |
| [Bronze](../../src/retail_lakehouse/bronze/ingest.py) và [schema](../../src/retail_lakehouse/contracts/bronze_schema.py) | Ngày 14/12, 8 SQLite 88.211.456 byte (84,12 MiB), 581/581 request, 580 body. [Manifest](../../runs/bronze_requests/crawl_date=2026-12-14/_manifest.json) ghi một `part-000.parquet` 66.090.136 byte (63,03 MiB), 9 Row Group | Ghi local, lô đọc 200 dòng, Snappy mọi cột, chưa nạp HDFS |
| [Silver](../../src/retail_lakehouse/silver/pipeline.py) và [schema](../../src/retail_lakehouse/contracts/silver_schema.py) | 264 request smartphone ngày 14/12 thuộc CellphoneS 196, FPT 33, Hoàng Hà 35. [P2](../../runs/exp01_preview/p2/crawl_date=2026-12-14/_manifest.json) cho 156 còn hàng, 86 hết, 16 ngừng bán, 2 đặt trước, 4 chuyển hướng | PyArrow đọc từng lô 100 dòng. Chưa có Spark, ánh xạ hay chốt giá |
| [Thử nghiệm](../../experiments/exp01_compare_parsers.py) | [Nhật ký ngày 22/12](03-nhat-ky-duyet-va-thuc-nghiem.md) ghi 5/5 test qua và lần đo trên dữ liệu 14/12. Đã đối chiếu lại 581 khóa và nội dung nén, tái tạo khớp 264 dòng P2 trong bộ nhớ | Chưa có độ chính xác theo nhãn độc lập. Không chuyển kết quả 14/12 thành phép đo 25/12 |
| [Cấu hình](../../configs/cluster.yaml), [thư viện](../../pyproject.toml) | File mẫu còn `local[*]`, IP mẫu, một Java 17, chỉ giới hạn dưới cho một số gói | Gold và Serving mới có khung trong `src/retail_lakehouse/`. Dashboard mới chưa có giao diện. Mã `archive/` chỉ tham khảo |

**EXP-01 thử ban đầu.** Ba nhánh là ba tiến trình riêng, cùng bộ lọc. Peak RSS là mức bộ nhớ thường trú cao nhất của từng tiến trình theo hệ điều hành. Mã đo trên macOS chia byte cho 2²⁰, nên số ghi MB trong nhật ký thực chất là MiB.

| Nhánh | Thời gian | Trang/s | Peak RSS | Ý nghĩa |
|---|---:|---:|---:|---|
| [P0 HTMLParser](../../src/retail_lakehouse/silver/parser_htmlparser.py) | 6,93 s | 38,1 | 349,8 MiB | 16 trang Hoàng Hà UNKNOWN |
| [P1 lxml](../../src/retail_lakehouse/silver/parser_lxml.py) cùng luật | 2,98 s | 88,6 | 394,2 MiB | Khớp 264/264. Lần thử nhanh gấp 2,33 và tăng 44,4 MiB |
| P2 lxml + XPath | 2,83 s | 93,1 | 364,7 MiB | 16/16 trường hợp trên được nhận diện DISCONTINUED. Có thay luật, tách khỏi so sánh tốc độ P0/P1 |

Tồn tại cần giải quyết ngay ở M3. `color_raw` có giá trị 0/264, `storage_gb` có giá trị 0/33 ở FPT. Tổng cộng 47 quan sát thiếu dung lượng (FPT 33, Hoàng Hà 10, CellphoneS 4). Có 6 giá bằng 0 đi kèm hết hàng. Hàm `_logical_signature` dùng tập hợp có thể che dòng lặp. Đối soát lại theo **đa tập**, tức so cả số lần lặp của mỗi dòng. `_manifest.json` hiện chỉ kiểm đếm. Hai lần thay file dữ liệu và file manifest riêng biệt có thể làm lệch trạng thái khi mất điện. Chạy lại riêng một nguồn rồi ghi đè cả ngày có thể làm mất nguồn khác.

<a id="evidence"></a>
## 3. Bốn phát hiện quyết định thiết kế

### 3.1. [Quan sát dữ liệu thật] Một URL có thể nhúng hai sản phẩm

[HONOR 600S](https://cellphones.com.vn/dien-thoai-honor-600s.html), 29/11, `cellphones/VN/4532c3f1f7a445f79bd51ed39bb24db8`. Trong `requests.raw_gzip` sau giải nén, dòng 131 có hai thẻ JSON-LD loại Product và hai BreadcrumbList. Đã kiểm SHA-256 `a34e8e581b60d0a1141f293389225f3501b474d77f093ddc0840262fd290db08`. Không có bằng chứng đủ để khẳng định laptop là quảng cáo trả tiền.

| Vị trí | Giá | Đối chiếu |
|---|---:|---|
| `jsonld[0]/offers/price` | 7.990.000 VND | URL khớp trang chính, H1 HONOR 600S 5G 6GB 128GB, màu Đen, child 144875 |
| `jsonld[2]/offers/price` | 19.370.000 VND | [ASUS Vivobook 15](https://cellphones.com.vn/laptop-asus-vivobook-15-x1504ma-bq632w.html), URL khác |

P0 và P2 đều trả hai dòng, chưa gắn cờ. Nếu nhầm 19.370.000 làm mốc thì ra −58,75% (xấp xỉ −58,8%). Đúng cùng máy từ 28/11 (8.390.000) sang 29/11 (7.990.000) chỉ giảm **4,77%**. Giữ cả hai bằng chứng, đánh dấu `offer_url_mismatch` cho ứng viên ASUS, loại khỏi chào bán HONOR. Trạng thái `SUSPECT_ERROR` áp dụng cho bằng chứng mâu thuẫn, không loại oan giá HONOR đã xác minh.

### 3.2. [Quan sát dữ liệu thật] Ba bằng chứng của iPhone 17 256GB Tím Oải Hương

Cùng ngày 14/12, cùng thị trường, ba JSON-LD báo còn hàng. Tên JSON-LD đơn lẻ thiếu thông tin màu. Đối chiếu thêm phần trang đã chọn và mã biến thể trước khi nối.

| Nguồn | Khóa nguồn | Giá VND | Vị trí cần giữ |
|---|---|---:|---|
| [Hoàng Hà](https://hoanghamobile.com/dien-thoai/iphone-17) | `sku:MG6M4ZP` | 27.990.000 | JSON-LD + nút `data-option-active='true'` có chữ Tím Oải Hương, H1 256GB. Request `5bea439e58aa47e3ac7a149cdda4cb2d` |
| [FPT Shop](https://fptshop.com.vn/dien-thoai/iphone-17) | `sku:00921654` | 28.490.000 | `variantResult.skus[isDefaultSku=true]` trong RSC có tên đủ màu, GB. Đối chiếu `productAdvanceInfo.sku/finalPrice` và JSON-LD. Request `c77df8bccd2841bda010410c96a4c865` |
| [CellphoneS](https://cellphones.com.vn/iphone-17-256gb.html) | `child:112601` | 28.990.000 | `li[data-product-id="112601"]` có viền chọn `border-primary-500`, màu và giá. Request `743c96d497a0446cb783b98b6f028725` |

Kết quả mong đợi khi bản đồ đã duyệt và các điều kiện mua tương đương là một model, một cấu hình và ba offer. Hoàng Hà thấp nhất, chênh 500.000 VND so với FPT và 1.000.000 VND so với CellphoneS. Đây là ca kiểm thử Gold dựa trên raw. Crawler có [enrich_fpt_rsc](../../code/daily_crawler/collector.py#L270), Silver mới chưa áp dụng phép kiểm này.

### 3.3. [Quan sát dữ liệu thật] Những ca cần đưa vào kiểm thử hồi quy

| Nguồn và mốc | Quan sát | Quy tắc cần kiểm tra |
|---|---|---|
| [HONOR 400 5G](https://cellphones.com.vn/dien-thoai-honor-400-5g-12gb-512gb.html) 14/12 | 12/512, Đen, 11.490.000 VND, `OutOfStock` | Lưu giá quan sát và trạng thái, loại khỏi xếp hạng và thống kê giá có thể mua |
| [OPPO Find X9](https://hoanghamobile.com/dien-thoai/dien-thoai-oppo-find-x9-12gb-256gb) 14/12 | `CPH279712256TI`, `[grid-area:buy]` báo ngừng kinh doanh. 8 thẻ `article` chứa **25 chuỗi tiền** gồm trả góp và ưu đãi | `DISCONTINUED`, giá NULL. Không suy ra 25 sản phẩm hoặc dùng giá Reno15 |
| [Redmi Note 15 Pro](https://cellphones.com.vn/dien-thoai-xiaomi-redmi-note-15-pro.html) và [bản 5G](https://cellphones.com.vn/dien-thoai-xiaomi-redmi-note-15-pro-5g.html) 14/12 | Cùng 12/256. Bảng thông số bản 7.499.000 ghi 4G, bản 8.999.000 nêu 5G | Giữ token mạng và khác biệt chip, tách model. Thiếu chữ 5G chưa đủ để suy ra 4G |
| [S26 Ultra CellphoneS](https://cellphones.com.vn/dien-thoai-samsung-galaxy-s26-ultra.html) và [Hoàng Hà](https://hoanghamobile.com/dien-thoai/samsung-galaxy-s26-ultra) 14/12 | Đều 12/256 nhưng màu chọn Tím Cobalt và Trắng | Khác `variant_id` |
| Samsung KR | Đến 22/12 có 105.902 quan sát cũ trên 2.990 request. Đến 25/12 có 112.763 trên 3.179 request, chỉ 73 mã nguồn | Chọn SKU khớp `modelCode`. Trang nhóm chưa xác định SKU giữ dạng nhóm, không nhân bản mọi SKU cho từng URL |
| [Apple US](https://www.apple.com/shop/buy-iphone/iphone-16) và [Apple KR](https://www.apple.com/kr/shop/buy-iphone/iphone-16) | Ngày 25/12, cả 8 trang trả `AggregateOffer`. iPhone 16 US từ 799 đến 829 USD. Crawler lưu sản phẩm, không có observation giá lẻ | Lưu `aggregate_low/high`, không gán giá khởi điểm cho một GB. Kể cả low = high vẫn cần khóa biến thể |
| Tiki | Trong 1.002 request chưa thấy bằng chứng CAPTCHA thật qua kiểm tra dấu hiệu challenge. Có 4 màn hình thuộc `unknown` trong danh mục | Giữ `spid` và người bán. Không suy trạng thái bị chặn chỉ từ thiếu giá, không cam kết website luôn truy cập được |
| [S26 FE Mỹ](https://www.samsung.com/us/smartphones/galaxy-s26-fe/buy/galaxy-s26-fe-128gb-unlocked-sku-sm-s741ulgaxaa/) | SKU `SM-S741ULGAXAA`, 499,99 USD lúc 23:04 ngày 19/11 New York, trong thư mục 20/11. Thấp hơn 16,67% so với trung vị 599,99 USD của 50 quan sát đến 25/12 | Đây là đối chiếu hồi cứu. Khi chạy thật chỉ lấy lịch sử trước D. Không khẳng định thời điểm bắt đầu chiến dịch từ lượt cào đầu tiên thấy giá |

**Hiệu chỉnh Samsung KR.** Ngày 25/12 có 60 URL kèm mã, hai trang mua chung và một trang danh mục. Cùng tập 22 SKU được nhúng trên 23 URL, tập 38 SKU trên 39 URL. Crawler cũ sinh `23 × 35 + 39 × 38 = 2.287` quan sát. Không dùng số đó như số giá độc lập. Nhận định cũ “62× một nhóm 22 SKU, biến động 0%” không đúng cho cả kho. Đến 25/12, 46/73 mã có hai mức giá thô. Ví dụ `SM-S948NZKRKOO` đổi 2.481.600 thành 2.566.200 KRW từ 01/12. Đo lại sau khi ràng buộc SKU.

### 3.4. [Tài liệu chính thức] Phiên bản Java và số máy thay thế

- [Ma trận Java của Hadoop](https://cwiki.apache.org/confluence/display/HADOOP/Hadoop+Java+Versions) và [cấu hình cụm 3.4.1](https://hadoop.apache.org/docs/r3.4.1/hadoop-project-dist/hadoop-common/ClusterSetup.html) cho phép dùng JDK 11 để chạy Hadoop 3.4.1. Hỗ trợ Java 17 đầy đủ phía máy chủ bắt đầu ở dòng 3.5. [Spark 4.0.1](https://spark.apache.org/docs/4.0.1/) hỗ trợ Java 17/21 và Python từ 3.9. Nhóm chọn Python 3.12 với `uv` và JDK 17 cho Spark.
- [hdfs-default.xml của bản 3.4.1](https://raw.githubusercontent.com/apache/hadoop/rel/release-3.4.1/hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml) quy định chính sách `DEFAULT` chỉ tìm DataNode thay thế khi số bản sao yêu cầu `r ≥ 3` và đủ điều kiện về pipeline. Với `r=2` không có lý do mặc định khẳng định ghi sẽ sập do thiếu máy thứ ba. Chính sách này chỉ ảnh hưởng pipeline đang ghi, độc lập với tái tạo replica sau sự cố.

<a id="m1"></a>
## 4. M1 | Chốt dữ liệu tham chiếu và kiểm tra tay

**[Quan sát dữ liệu thật]** [Sổ gán nhãn](../labeling/Bang_Gan_Nhan_San_Pham_Nhom9.xlsx) dùng dữ liệu 25/12 của cả tám nguồn. [Script tái lập](../../scripts/generate_labeling_sheet.py) đọc đúng URL đầy đủ, gồm cả tham số. Sổ mới có bảy tab, A–X ở mỗi tab cá nhân. B là giá trị logic, G–H là tham khảo từ `products` và `observations` của crawler, J là gợi ý hãng. Trường bổ sung từ HTML được ghi rõ. Đây chưa phải nhãn do con người xác nhận.

| Thành viên | MSSV | Tab | VN | Quốc tế | Tổng |
|---|---|---|---:|---:|---:|
| Nguyễn Minh Khôi | 202416249 | 1_Khoi | 69 | 30 | 99 |
| Trần Quí Đôn | 20235039 | 2_Don | 69 | 30 | 99 |
| Đặng Hữu Khanh | 20235116 | 3_Khanh | 69 | 30 | 99 |
| Phạm Ngọc Mạnh | 202416277 | 4_Manh | 69 | 29 | 98 |

**Kiểm tra sổ ngày 25/12.** Đã đọc lại 7 tab, 25 phần XML và quan hệ, 109 công thức tổng hợp và 580 liên kết. Tập URL khớp danh mục và có mặt trong SQLite cùng ngày. Đã xem bản kết xuất và thử thay đổi cột B, W ở dòng đầu và cuối trên bản trong bộ nhớ. Sổ gốc bắt đầu ở 0/395. Chưa nhập thử trực tiếp lên Google Sheets. Khi chuyển sang Sheets, chọn B2:B100 trên ba tab đầu của thành viên và B2:B99 trên tab Mạnh, dùng **Chèn → Hộp kiểm**. Giữ kiểu TRUE/FALSE để công thức đếm đúng.

Từ thư mục gốc chạy `python3 scripts/generate_labeling_sheet.py --as-of 2026-12-25 --output /tmp/nhom9-20261225.xlsx` để tạo bản riêng khi cần. Script dùng Python chuẩn và Node với `@oai/artifact-tool` trong runtime Codex để xuất và đọc kiểm tra. Có thể chỉ định `LABEL_NODE` và `LABEL_NODE_MODULES`. Mặc định lấy ngày hiện tại theo Việt Nam và file mới nhất không vượt mốc cho mỗi nguồn. Không ghi đè sổ đã có nhãn. Giữ phiên bản sổ đã chốt cùng ngày nguồn và mã băm danh mục.

**[Thiết kế đề xuất chưa chạy]** Tách hai mục đích.

1. **Rà danh mục 395 URL** để hiểu kiểu trang, cấu hình, giá và lỗi parser. Mỗi link thuộc đúng một người. Làm VN trước. Với link đổi nội dung, chọn `CAN_HOP_NHOM`, ghi ngày, cấu hình và lý do ở X. Cung cấp link website và HTML lưu của đúng lượt thu để nhóm tự xem. Không lấy giá đang hiển thị hôm nay để chấm một request lịch sử.
2. **Kiểm thử độc lập EXP-01** chọn từ request gốc trước khi lọc thành công. Mẫu E0 ngày 08–14/12 có 1.848 request điện thoại của ba chuỗi VN. Theo [giao thức đề xuất](../spec/08-experiments.md#11-bộ-tham-số-đề-xuất-để-tái-lập-lần-thử-đầu), xếp HTTP 200 theo SHA-256 của seed `20261215` và khóa chuẩn hóa, lấy 30 mỗi nguồn. Hai người đọc độc lập từng trường và vị trí trước khi xem parser, xử lý bất đồng. Không để một ca đã dùng sửa luật lọt bộ chấm cuối. Mẫu bổ sung gồm trang lỗi/301, thiếu giá, cấu hình mơ hồ, nhiều giá, ngoài danh mục và các ca khó ở mục 3. Báo riêng mẫu bổ sung, không suy kết quả ba chuỗi cho cả tám nguồn.

Sổ 395 URL có lộ gợi ý, không tự động trở thành bộ kiểm thử độc lập. Nếu dùng cùng biểu mẫu cho người chấm, ẩn G–H và J trước khi xem. Khi nhập nhãn, ánh xạ URL + nguồn + ngày kiểm kê tới `request_key` và hash. Nếu có nhiều lượt, yêu cầu rõ giờ và bản lưu. Ghi `field, expected_value, expected_locator, reviewer, reviewed_at, decision` cho từng trường trong tập tham chiếu. Đối chiếu giá phải đúng sản phẩm, biến thể, loại giá, tiền tệ và số tiền. Chấm riêng trạng thái. Trang ngừng bán đúng là NULL, không biến NULL thành giá 0.

**Nghiệm thu M1**

- [x] Phân đủ 395 URL khác nhau, 185 ngoài phạm vi và 69 URL VN/người. Kiểm tra dữ liệu, công thức, danh sách chọn và liên kết trong sổ.
- [ ] Chốt giờ thu, phiên bản HTML, người duyệt và nhãn. Giải quyết hoặc ghi rõ mẫu còn bất đồng. Đóng băng bộ phát triển và bộ chấm.
- [ ] Chốt chuẩn hóa tên, 4G/5G, GB, màu, ngày, điều kiện mua, ảnh và khóa nguồn. Lưu sai lệch với URL, ví dụ raw và phương án sửa.

<a id="m2"></a>
## 5. M2 | Dựng HDFS và đưa Bronze lên hai máy

### 5.1. [Thiết kế đề xuất chưa chạy] Trách nhiệm và tài nguyên

`SQLite → Bronze Parquet → HDFS → PySpark/lxml → Silver → Spark SQL → Gold → bản công bố cục bộ → DuckDB + FastAPI → trình duyệt`

| Máy | Tiến trình | Vai trò và ngân sách thử đầu |
|---|---|---|
| Mac 1, Apple M2 8 core, 16 GB | Crawler, NameNode RPC 9000 và UI 9870, DataNode 1, Spark Master 7077 và UI 8080, Worker 1, Driver client UI 4040, FastAPI và DuckDB 8000 | NameNode `-Xmx1g`, DataNode `-Xmx1g`, Driver `2g`, một executor `3g` với 2 core |
| Mac 2, macOS | DataNode 2, Spark Worker 2 | DataNode `-Xmx1g`, một executor `3g` với 2 core. Đo RAM thật trước khi tăng tải |
| Windows 3 | Máy khách, máy chiếu | Chỉ cần trình duyệt và kết nối phù hợp. Mở `mac1:9870`, `:8080`, `:4040` khi có job và `:8000`. Không chạy task |

Cả hai Mac lưu và tính. Tách máy điều phối riêng sẽ giảm tranh chấp RAM nhưng làm mất một máy xử lý nếu chỉ có hai Mac. Không khóa nguồn vào từng worker. Để Spark lập lịch theo phần dữ liệu, tránh chờ một nguồn nặng. Mac 1 vẫn là điểm lỗi tập trung của NameNode, Master, Driver và dịch vụ. Hai bản sao dữ liệu không tạo NameNode dự phòng. Cần sao lưu metadata và nguồn độc lập nếu muốn chứng minh khôi phục khi mất máy 1.

Dùng [Tailscale MagicDNS](https://tailscale.com/kb/1081/magicdns) khi phát triển. Đo chính thức trên LAN hoặc hotspot 5 GHz chung, xác nhận hostname thực sự đi qua đường mạng cần đo. Cả hai máy phải phân giải đúng địa chỉ quảng bá của nhau. Đặt `JAVA_HOME` trỏ JDK 11 trong `hadoop-env.sh`, JDK 17 trong `spark-env.sh`. Dùng riêng `HDFS_NAMENODE_OPTS` và `HDFS_DATANODE_OPTS` cho heap. Nếu thử tất cả trên JDK 17 kèm `--add-opens`, ghi thành thử nghiệm tương thích riêng. Không mặc định môi trường đó được hỗ trợ.

Đồng bộ Python 3.12, PySpark 4.0.1, PyArrow, lxml và gói `retail_lakehouse` giữa Driver và worker. Đặt `PYSPARK_PYTHON` trên hai máy, `PYSPARK_DRIVER_PYTHON` trên máy 1. `SPARK_MASTER_HOST=mac1`, `SPARK_LOCAL_IP` theo từng máy, `spark://mac1:7077` khi chạy cụm. Không dùng loopback làm địa chỉ liên máy. Lưu phiên bản Python, JVM, Hadoop, Spark, Arrow, lxml và thư viện Delta tương thích Scala vào hồ sơ mỗi lần thử.

### 5.2. [Tài liệu chính thức] Đọc, ghi và chịu lỗi

[Kiến trúc HDFS](https://hadoop.apache.org/docs/r3.4.1/hadoop-project-dist/hadoop-hdfs/HdfsDesign.html) quy định NameNode quản lý không gian tên và ánh xạ file sang block. FsImage là ảnh metadata tại checkpoint, EditLog ghi thay đổi kể từ checkpoint. Vị trí replica sống được cập nhật từ DataNode. DataNode lưu byte block và checksum trong thư mục riêng.

Client hỏi NameNode để chọn đích. Với hai bản sao, dữ liệu đi theo pipeline qua hai DataNode, ACK về theo chiều ngược lại. Gói ghi cỡ 64 KiB chỉ minh họa truyền dữ liệu. Đọc lấy vị trí từ NameNode rồi truy cập replica phù hợp, ưu tiên gần nếu có thể. Không bảo đảm hai phần file nằm kề nhau về vật lý trên SSD. File 63,03 MiB có một block ở cỡ 128 MiB, file 200 MiB có hai block 128 và 72 MiB. Block cuối chỉ chứa phần đã ghi. Đổi cỡ mặc định áp dụng cho file mới, không đánh số lại file cũ.

### 5.3. [Thiết kế đề xuất chưa chạy] Cấu hình thử và vận hành

| Nơi đặt | Khóa và giá trị | Ý nghĩa và giới hạn |
|---|---|---|
| `core-site.xml` | `fs.defaultFS=hdfs://mac1:9000` | Mặc định hệ thống file, tránh local nhầm. Phân phối cùng cấu hình cho Spark client |
| `hdfs-site.xml` | `dfs.namenode.name.dir`, `dfs.datanode.data.dir` | Chọn thư mục bền riêng theo tiến trình trên từng Mac, tách khỏi `data/` của crawler |
| HDFS | `dfs.blocksize=134217728`, `dfs.replication=2` | 128 MiB giảm số mục metadata cho file lớn. Hai bản sao cho Bronze, Silver, Gold tốn thêm đĩa và băng thông ghi |
| HDFS | `dfs.client.use.datanode.hostname=true`, `dfs.datanode.use.datanode.hostname=true` | Client và hai DN phải kết nối được qua tên quảng bá. Nếu bind RPC riêng, phân biệt địa chỉ lắng nghe với tên client dùng |
| HDFS demo | `dfs.heartbeat.interval=3` giây, `dfs.namenode.heartbeat.recheck-interval=10000` ms | Ngưỡng chết 2 × 10.000 + 10 × 3 × 1.000 = 50.000 ms theo [DatanodeManager](https://raw.githubusercontent.com/apache/hadoop/rel/release-3.4.1/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/blockmanagement/DatanodeManager.java). Thời điểm log còn tùy vòng kiểm tra |
| HDFS demo | `dfs.namenode.stale.datanode.interval=30000` ms, `dfs.namenode.avoid.read.stale.datanode=true` | Tránh DN im lặng lâu nếu có replica khác. Stale khác Dead. Ngưỡng ngắn làm tăng cảnh báo giả khi Wi-Fi chập chờn |
| HDFS client | `dfs.client.block.write.replace-datanode-on-failure.enable=true`, `dfs.client.block.write.replace-datanode-on-failure.policy=NEVER` | Không tìm DN mới trong pipeline hai máy. `dfs.client.block.write.replace-datanode-on-failure.best-effort` không phát huy khi NEVER. Không bảo đảm mọi lần ghi đang dở đều thành công |

Dự toán cũ 3,6 GB logic × 2 ≈ 7,2 GB toàn cụm là ví dụ. Đo lại sau khi có Silver/Gold và tính cả staging, phiên bản cũ, checksum và dung lượng dự phòng. Khi cả hai bản sao đều khỏe và NameNode còn chạy, mục tiêu khi tắt DN2 là vẫn đọc được 100% block đã sao chép đủ. Kiểm qua `hdfs fsck` và đọc đối chiếu từng tầng. Trong thời gian chỉ còn DN1, file thiếu bản sao, chưa có máy thứ ba để khôi phục mức hai.

### 5.4. [Thiết kế đề xuất chưa chạy] Tệp Bronze và nạp theo ngày

Một dòng cho một lượt tải. Giữ `request_id, run_id, source, market, category, product_url, observed_at_utc, http_status, raw_gzip, raw_sha256, raw_uncompressed_bytes, source_sqlite_relpath` theo [schema Bronze](../../src/retail_lakehouse/contracts/bronze_schema.py). `crawl_date` nằm ở tên thư mục. Giữ gzip để có thể bóc thêm trường và truy bằng chứng. Giữ raw ít nhất trong kỳ 60 ngày đã bàn, sau đó đánh giá lưu trữ lạnh. Không tự xóa dữ liệu hoặc làm mất nguồn của một điểm đang công bố.

- Partition thư mục `crawl_date=YYYY-MM-DD` cho phép bỏ qua ngày ngoài bộ lọc. Không tạo thư mục theo từng offer. Chỉ thêm source nếu số liệu chứng minh lợi ích lớn hơn chi phí file nhỏ.
- [Row Group của Parquet](https://parquet.apache.org/docs/concepts/) là một nhóm dòng bên trong file. Một block HDFS có thể chứa nhiều nhóm. Spark có thể giao các nhóm khác nhau cho nhiều task. Một nhóm quá lớn có thể làm một task nặng, dù đặt mục tiêu đọc 8 MiB. Không suy số task từ số block, số nhóm hay số lô Arrow.
- Theo [ParquetWriter](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.ParquetWriter.html), lập bản đồ compression đầy đủ cho từng cột, `NONE` cho `raw_gzip`, `snappy` cho phần còn lại. `write_statistics` chỉ liệt kê các cột khác. Đặt `row_group_size` khi `write_table`, thử 64/100/128/200 dòng. Lô nhỏ hơn giới hạn tạo nhóm ngắn. So kích thước thật, số task rỗng hoặc lệch, CPU, RAM và tốc độ. Không coi 64 dòng luôn là 8 MiB.
- **[Quan sát dữ liệu thật]** Thử lại trong RAM với 9 nhóm ngày 14/12, giữ nguyên thống kê. Snappy tất cả cột cho 66.090.136 byte, bỏ nén cột raw cho 66.091.037 byte. Chỉ tiết kiệm 901 byte trên 65.976.769 byte gzip. Bỏ thêm thống kê raw trong phương án mới cho 66.090.743 byte. Chưa kết luận tốc độ.
- Đóng sổ SQLite trước khi đọc, phân lô. Ghi Parquet tạm local, kiểm schema, khóa, số dòng, byte, SHA-256 file. Nạp bằng `hdfs dfs -put` vào `/retail/bronze/requests/_staging/<run_id>/`. So SHA-256 của **byte file Parquet** sau đọc lại, không coi checksum nội bộ HDFS là SHA của HTML. Tạo manifest, rồi `hdfs dfs -mv` nguyên thư mục sang đích phiên bản mới trên cùng HDFS. Chỉ đọc các path thuộc manifest đã commit. Nếu đã có ngày cũ, thêm phiên bản, không ghi đè mù. Ghi thẳng vào staging HDFS cũng được nếu triển khai được writer và kiểm chứng tương đương.

**Nghiệm thu M2**

- [ ] NameNode thấy hai DN sống. Hai worker đăng ký đúng địa chỉ. Windows mở được UI. Ghi bằng chứng phiên bản và tuyến mạng.
- [ ] Tái lập mẫu 14/12 với 581 khóa, 580 body. Các phương án Parquet cho 0 dòng nghiệp vụ lệch. Kiểm chứng số replica thực từng block.
- [ ] Tắt riêng DN2 trong thử nghiệm cô lập, ghi thời điểm stale, dead, đọc lại và trở về đủ replica. Đo riêng trường hợp tắt Worker, không đánh đồng với mất DN hoặc mất Mac 1.

<a id="m3"></a>
## 6. M3 | Silver phân tán, chạy tăng dần và phục hồi

### 6.1. [Thiết kế đề xuất chưa chạy] Chạy Python trên Spark 4.0.1

Giữ [hàm đọc một request](../../src/retail_lakehouse/silver/parser_lxml.py) dùng chung cho cả hai nhánh. Đặt phần điều phối mới trong `src/retail_lakehouse/silver/`. Mỗi executor chạy Python trên chính máy của nó. Cài sẵn cùng môi trường rồi phân phối mã nguồn theo phiên bản. Không truyền cây DOM qua mạng. Không gom cột HTML về Driver.

**[Tài liệu chính thức]** [Spark Standalone](https://spark.apache.org/docs/4.0.1/spark-standalone.html), [cấu hình Spark](https://spark.apache.org/docs/4.0.1/configuration.html), [đọc Parquet](https://spark.apache.org/docs/4.0.1/sql-data-sources-parquet.html) và [tối ưu Spark SQL](https://spark.apache.org/docs/4.0.1/sql-performance-tuning.html) mô tả ý nghĩa các tham số. Các trị số sau là phương án thử của Nhóm 9.

| Tham số | Mức thử đầu | Khi thay đổi cần đo gì |
|---|---|---|
| `spark.cores.max`, `spark.executor.cores`, `spark.executor.memory`, `spark.driver.memory` | 4, 2, 3g, 2g | Giới hạn từng Worker ở 2 core trong lượt hai máy. Tăng số task đồng thời làm nhiều Python worker và cây HTML cùng tồn tại. Heap 3g chưa bao gồm RAM Python, Arrow và hệ điều hành. Đặt bộ nhớ Driver trước khi khởi chạy client |
| `spark.sql.files.maxPartitionBytes` | `8m` | Mục tiêu gom vùng đọc file. Thử 4/8/16 MiB. Giảm có thể sinh task rỗng hoặc tốn lập lịch, tăng có thể thiếu việc cho máy thứ hai. Không xẻ đôi Row Group để đủ 8 MiB |
| `spark.sql.parquet.columnarReaderBatchSize` | 64 dòng | Lô của bộ đọc cột khi bật vectorized reader. Giảm để hạ RAM đỉnh khi đọc nhị phân, tăng để giảm số lần nạp lô |
| `spark.sql.execution.arrow.maxRecordsPerBatch` | 32 dòng | Giới hạn dòng mỗi lô chuyển sang Python. Thử 16/32/64. Ép nhỏ thêm chi phí chuyển lô, tăng dễ tràn RAM ở trang lớn |
| `spark.sql.adaptive.enabled`, `spark.sql.shuffle.partitions` | `true`, 8 | Khởi đầu 8 phần khi trao đổi dữ liệu cho phép nối hoặc gom nhóm. Spark có thể gộp phần nhỏ sau khi thấy kích thước thực. Kiểm tra kế hoạch cuối, tránh nhầm với số task đọc |
| `spark.task.maxFailures`, `spark.sql.session.timeZone` | 4, `UTC` | Ngưỡng thất bại liên tiếp tính trên một task theo cơ chế của Spark. Lỗi tất định cần sửa. Thống nhất giờ trước khi tách ngày từng thị trường |

**[Quan sát dữ liệu thật]** 28.551 body nén đến 25/12 có trung bình 118.674 byte, lớn nhất 2.156.797 byte. 32 dòng ở mức trung bình là khoảng 3,62 MiB gzip. Phép nhân giả định 32 dòng cùng bằng cực đại cho 65,82 MiB, chưa gồm HTML giải nén, chuỗi, cây DOM và vùng nhớ JVM. Con số 32 không bảo đảm tránh tràn RAM.

**[Thiết kế đề xuất chưa chạy]** Ví dụ file 63,03 MiB một block có hai replica và chín Row Group. Spark lập các vùng đọc theo byte, giao nhóm nguyên vẹn cho vùng thích hợp. Hai task khác nhau có thể đọc hai phần từ bản sao gần mình. Không nhân đôi kết quả vì có hai replica. Một vùng có thể rơi vào khoảng không có nhóm, vùng khác nhận nhóm 12 MiB. Một partition 200 dòng nếu chuyển liên tục thành lô tối đa 32 cần ít nhất 7 lô, vẫn là một task của lần chạy stage đó. Kiểm tra bằng Spark UI, số dòng và byte từng partition, tên host, event log và `explain("formatted")`.

### 6.2. [Thiết kế đề xuất chưa chạy] Hợp đồng xử lý

1. Đọc danh sách file Bronze đã xác nhận, lọc `crawl_date` và phạm vi nguồn ở đầu kế hoạch. Đọc cột nhẹ để tìm khóa thay đổi, chỉ đưa body cần thiết vào parser. Đo cả byte vật lý đọc lại do các khóa nằm chung nhóm. Không suy số byte đọc đĩa từ số trang được parse.
2. [DataFrame.mapInArrow](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.mapInArrow.html) nhận bộ lặp các `pyarrow.RecordBatch`. Duyệt từng request, gọi `parse_request_lxml`, phát các lô kết quả theo schema khai báo. Một request sinh 0…n bằng chứng và đúng một kết quả xử lý. Có thể phát chung theo `record_type` rồi tách sau khi ghi tạm một lần. Giới hạn cả lô đầu ra khi một trang có nhiều SKU. Không tích lũy toàn bộ partition vào danh sách.
3. Nhánh đối chứng [RDD.mapPartitions](https://spark.apache.org/docs/4.0.1/api/python/reference/api/pyspark.RDD.mapPartitions.html) duyệt các Row, gọi cùng hàm và trả từng dòng, dựng DataFrame với cùng schema. So cả chi phí đổi kiểu, tuần tự hóa, RSS và thời gian. Không giả định Arrow nhanh hơn khi bên trong vẫn bóc từng HTML.
4. Kiểm HTTP, body, gzip, độ dài, SHA trên byte đã giải nén rồi mới đọc HTML. Hỏng dữ liệu cụ thể thì ghi lý do và bằng chứng. Lỗi hạ tầng hay lỗi code chưa phân loại làm thất bại lượt chạy. Giữ hàm thuần, không ghi file, gửi thông báo hoặc cập nhật manifest trong task vì Spark có thể chạy lại.
5. Mở rộng [Silver v1](../../src/retail_lakehouse/contracts/silver_schema.py) có phiên bản. Giữ các trường gốc và `evidence_locator`. Bổ sung `source_key, offer_url, page_type, offer_kind, aggregate_low, aggregate_high, image_scope` cùng vị trí từng trường cấu hình. Dùng `DECIMAL(20,2)` từ chuỗi cho giá, số nguyên nullable cho RAM và GB, mã SKU kiểu chuỗi để giữ số 0 đầu. Cột `crawl_date` lấy từ thư mục và được giữ xuyên suốt khi ghi lại. Ghi `issue` theo request hoặc quan sát kể cả khi không tìm thấy giá.

| Nhánh xử lý | Quy tắc ưu tiên tại M3 |
|---|---|
| CellphoneS | Duyệt JSON-LD object, list và `@graph`. So URL đích, H1, model và child đang chọn. Giữ tham số nhận dạng. Cô lập bằng chứng sai sản phẩm trước khi chọn giá chính |
| FPT Shop | Tìm đúng SKU mặc định trong dữ liệu RSC nhúng, so với `productAdvanceInfo` và giá. Không suy dung lượng từ giá hoặc SKU đầu danh sách |
| Hoàng Hà | Khoanh khối mua chính và nút chọn đang bật, kiểm cả trạng thái ngừng bán khi có JSON-LD. Loại thẻ gợi ý, trả góp, thu cũ khỏi giá trả thẳng |
| Tiki | Giữ mã biến thể và người bán, phân biệt giá chung với giá của người bán đã chọn. Không ánh xạ màn hình thành điện thoại |
| Samsung US/KR | Chọn mã khớp URL, SKU và trang. Phân biệt bản mở mạng với giá kèm nhà mạng. Tách trang nhóm và loại lặp theo cùng bằng chứng, giữ dấu vết gốc |
| Apple US/KR | Giữ khoảng giá như bằng chứng cấp model. Đợi giá cụ thể và cấu hình xác minh được trước khi tạo chào bán so sánh |

### 6.3. [Thiết kế đề xuất chưa chạy] Ghi dữ liệu và manifest cùng nhau

**Bất biến cần giữ** — Người đọc chỉ thấy phiên bản cũ đầy đủ hoặc phiên bản mới đầy đủ. Một lần chạy có đúng một tiến trình được quyền công bố. Tách thư mục ghi tạm và phiên bản đã chốt, không đọc toàn bộ thư mục bằng ký tự đại diện.

1. Đọc phiên bản cha. Tạo `input_digest` bằng SHA-256 của mảng JSON UTF-8 có thứ tự cố định gồm khóa request, ngày, URL, giờ UTC, loại hàng, HTTP status, độ dài, hash raw và các đầu vào khác thực sự dùng. Giữ `null` khác chuỗi rỗng, có chỉ dấu body vắng mặt. Nếu raw không có hash, kiểm byte thật và ghi lỗi. Khi raw đổi dù khóa giữ nguyên vẫn phải đọc lại.
2. Với từng nguồn, xác định `parser_version` từ bản luật và mã thực thi. Dùng [LEFT ANTI JOIN](https://spark.apache.org/docs/4.0.1/sql-ref-syntax-qry-select-join.html) giữa đầu vào và các kết quả kết thúc hợp lệ của cha trên `(request_key, input_digest, parser_version)`. Request đã xử lý hợp lệ nhưng không có offer vẫn có bản ghi. Lỗi tạm thời phải thử lại. Bỏ qua chạy mới khi thực sự không có thay đổi. Thay bản đồ sản phẩm đơn thuần chỉ cần tính lại từ M4.
3. Tạo `/retail/silver/observations/_staging/<run_id>/`. Với từng ngày bị ảnh hưởng, lấy dữ liệu cha bỏ **mọi** kết quả cũ thuộc khóa xử lý lại rồi ghép kết quả mới, kể cả khi nay trả 0 dòng. Giữ nguồn không đổi cùng ngày. Chỉ thu hồi khóa vắng mặt nếu có danh sách thu hồi rõ ràng hoặc đầu vào đầy đủ đã xác nhận. Không suy xóa từ batch thiếu.
4. Ghi dữ liệu theo ngày, bảng vấn đề và `processing_manifest` theo request. Ghi `manifest.json` chứa phiên bản cha, run, phạm vi, schema, tham số, số request, số quan sát, trạng thái, danh sách file và hash. Lập danh mục **đầy đủ** cho phiên bản đọc, tham chiếu lại file bất biến của ngày không đổi. Khai báo đường dẫn file mới tương đối với gốc phiên bản, tránh lưu nhầm đường staging. Giữ mọi phiên bản còn được tham chiếu.
5. Đọc kiểm và chốt manifest cuối cùng trong staging. Kiểm lại cha. Đổi tên **một thư mục** sang `/retail/silver/observations/versions/v000001/` rồi lần sau `v000002/`, đích mới chưa tồn tại, cùng HDFS. Đây là điểm cam kết dựa trên [ngữ nghĩa rename của Hadoop](https://hadoop.apache.org/docs/r3.4.1/hadoop-project-dist/hadoop-common/filesystem/introduction.html). Với một tiến trình công bố, chọn phiên bản đã chốt lớn nhất theo số, kiểm manifest rồi ghim phiên bản cho cả job. Gặp phiên bản hỏng thì báo lỗi và phục hồi có kiểm soát.

| Điểm dừng | Nhìn thấy sau khi khởi động lại | Cách xử lý |
|---|---|---|
| Đang ghi Silver hoặc thiếu manifest | Chỉ phiên bản cha | Bỏ qua staging dang dở, chạy lại từ cha |
| Đã ghi manifest nhưng chưa đổi tên | Chỉ cha | Xác minh tất cả file, hash và cha trước khi tiếp tục hoặc dựng lại |
| Đã đổi tên nhưng chưa báo thành công | Phiên bản mới đã đủ | Nhận diện run đã commit, không nối thêm dữ liệu lần hai |
| Executor 2 bị `kill -9` trong môi trường thử | Mất tiến trình và phần RAM của nó. DN2 có thể vẫn sống | Driver có thể lập lịch lại task, dựng lại partition hoặc shuffle đã mất theo các bước phụ thuộc. Kiểm cả bản ghi tạm, số lần làm lại và kết quả |
| Mac 2 mất kết nối | Mất Worker 2 và DN2 cùng lúc | Cần DN1 có bản sao và Worker 1 đủ tài nguyên. Đo khả năng hoàn tất hoặc chạy lại |
| Driver hoặc Mac 1 dừng | Có thể mất ứng dụng hoặc không truy cập được HDFS | Khôi phục dịch vụ, đọc phiên bản đã chốt cuối và chạy lại. Worker không tự thay NameNode |

**Nghiệm thu M3**

- [ ] Kiểm các ca mục 3, giá, màu, GB, trạng thái theo nhãn. Tách thống kê thiếu thật và parser bỏ sót. Hai cách chạy Python cho 0 dòng logic lệch.
- [ ] Mọi request có kết quả xử lý. Không có `observation_id` trùng trong cùng phiên bản. Có thể tra ngược body và vị trí từ từng quan sát.
- [ ] Kiểm lần chạy lặp, ngày mới, thay hash, thay parser riêng một nguồn, từ hai quan sát về một hoặc về 0, lỗi giữa ghi và commit. So với full rebuild và kiểm hai máy thực sự có task.

<a id="m4"></a>
## 7. M4 | Từ bằng chứng Silver đến giá ngày Gold

### 7.1. [Thiết kế đề xuất chưa chạy] Sáu khóa giải quyết sáu câu hỏi

| Khóa | Cách tạo hoặc lấy | Khi nào giữ nguyên |
|---|---|---|
| `request_key` | K = `(source, market, request_id)` từ Bronze | Cùng lượt HTTP. Cào lại cùng URL hôm khác là lượt khác |
| `observation_id` | 32 ký tự hex đầu của SHA-256 trên JSON chứa K trải phẳng, `parser_version` và `evidence_locator` | Cùng lượt, phiên bản luật và vị trí. Đổi luật có thể làm ID đổi. Lưu phiên bản dữ liệu cùng ID khi truy vết |
| `source_key` | Mã biến thể của nguồn kèm loại mã. Ví dụ `child:112601`, `sku:00921654`, `sku:MG6M4ZP` | Chỉ tra trong đúng nguồn, thị trường và khoảng hiệu lực. Không dùng SKU của model chung làm SKU màu |
| `product_id` | Nhóm cấp một ID nội bộ bền cho model đã duyệt | Giữ khi đổi màu hoặc GB cùng model. Phân biệt Pro, Pro Max, 4G và 5G |
| `variant_id` | ID nội bộ trong bảng cấu hình, gắn model với dung lượng, màu, RAM và khác biệt phần cứng có ý nghĩa | Dùng chung qua nhiều chuỗi khi có bằng chứng. Thiếu trường quyết định thì chờ xác minh |
| `offer_id` | Nhóm cấp theo bộ `(source, market, seller_id nếu áp dụng, variant_id, offer_kind)` | Không thay khi giá, ngày, trạng thái thay đổi. Người bán hoặc điều kiện mua khác tạo chào bán khác |

**[Quan sát dữ liệu thật]** [make_observation_id](../../src/retail_lakehouse/silver/common.py#L30) dùng `json.dumps([source,market,request_id,parser_version,evidence_locator], ensure_ascii=False, separators=(",",":"))` rồi mã hóa UTF-8. Để dùng lại hàm, vị trí phải phân biệt chỉ số script, node, SKU hoặc offer và trường giá/trạng thái khi một node có nhiều ứng viên. Kiểm va chạm và kiểm trùng trước khi ghi, không dùng ID để che lỗi đọc lặp.

**[Thiết kế đề xuất chưa chạy]** Duy trì [các bảng logic DC-01…11](../spec/05-data-contracts.md) và bổ sung bảng liên kết. Xử lý như sau.

1. Giữ `observation` bất biến. Bảng `evidence` ghi trường, giá trị thô, phương pháp đọc, vị trí và K. Bảng `product_image` ghi URL ảnh, cấp model hay màu và bằng chứng. Bảng `issue` lưu lỗi, thời điểm, URL sản phẩm và ID để người duyệt mở lại.
2. Lập `source_map(source, market, source_key, entity_type, target_id, valid_from, valid_to, match_status, evidence_id, reviewer, map_version)`. Chuẩn hóa chuỗi, giữ cả giá trị gốc, 1 TB = 1024 GB. Dùng tên tương tự để tạo ứng viên. Đối chiếu mã, model, mạng, GB, màu và RAM khi cần. Nguồn không nêu RAM chỉ được nối nếu có bằng chứng độc lập xác định đúng cấu hình. Không điền FPT 256 GB chỉ vì hai cửa hàng kia có 256 GB.
3. Tra bản đồ theo thời điểm quan sát trong `[valid_from, valid_to)`, cuối NULL là còn hiệu lực. `UNMAPPED` là chưa có khóa, `CANDIDATE` là đề cử, `CONFLICT` là mâu thuẫn, `VERIFIED` là đủ bằng chứng. Hai ánh xạ đã duyệt chồng hiệu lực cho cùng loại đích phải bị chặn. Nếu bản đồ nhỏ, thử [broadcast join](https://spark.apache.org/docs/4.0.1/sql-ref-syntax-qry-select-hints.html) để gửi một bản tới từng executor, giảm chuyển dữ liệu lớn qua mạng. Đo RAM và bỏ gợi ý broadcast khi bản đồ lớn.
4. Ghi `observation_bindings(observation_id, map_version, source_key, product_id, variant_id, offer_id, match_status, reason)`. Một liên kết cuối cùng cho một quan sát trong một bản đồ. Giữ danh sách ứng viên riêng nếu mơ hồ. Cần xác minh variant trước khi đưa vào so sánh. Thiếu mã người bán trên sàn thì giữ nghi vấn. Với cửa hàng trực tiếp, dùng định danh nhất quán của chính cửa hàng.
5. `offer_kind` mô tả điều kiện mua bền vững, chẳng hạn `regular`. `price_kind` mô tả loại số tiền đọc được trong lần đó. Nếu đúng cấu hình đã ngừng bán, vẫn nối về offer mua thường, với `price_kind='none'`, tiền NULL. Nếu không nhận diện nổi cấu hình thì để chờ duyệt, không phát tán trạng thái cho mọi màu.

### 7.2. [Thiết kế đề xuất chưa chạy] Trình tự Spark SQL

**BR-09 đã đổi so với [bản cũ](../spec/03-business.md).** `crawl_date` là ngày thư mục dùng để đọc file. Phân tích `observed_at_utc` có múi giờ thành `ts_utc` đúng một lần trong session UTC. Dùng `to_date(from_utc_timestamp(ts_utc, zone))` với VN → `Asia/Ho_Chi_Minh`, US → `America/New_York`, KR → `Asia/Seoul`. Lưu cả hai ngày. Không trừ cứng 5 giờ ở Mỹ. Lọc dữ liệu đầu vào đủ hai biên ngày, kể cả thư mục lân cận. Báo độ phủ theo thị trường và thời điểm thu cuối, tránh coi ngày còn dang dở là ngày đã đủ.

Thực hiện tuần tự bằng [cửa sổ Spark SQL](https://spark.apache.org/docs/4.0.1/sql-ref-syntax-qry-select-window.html). Giữ lại các bước trung gian để kiểm thử.

| Bước | Thao tác | Điều tránh được |
|---|---|---|
| 1. Xác định ứng viên | Chọn bằng chứng chính gắn đúng offer, gồm cả hết hàng, ngừng bán và đặt trước. Giữ lỗi HTTP hoặc trang không xác định trong bảng vấn đề, không suy ra “hết hàng” | Không để ASUS đi vào chuỗi HONOR |
| 2. Phát hiện mâu thuẫn | Với `(offer_id, business_date)` tìm `MAX(ts_utc)`. Chỉ tại thời điểm đó đếm số bộ trạng thái khác nhau gồm tồn hàng, tiền, đơn vị và loại giá, giữ cả NULL. `state_count > 1` chuyển sang CONFLICT, lưu mọi ID ứng viên | Hai mức tiền cùng giờ khác việc sáng bán, tối hết |
| 3. Chọn một dòng | `ROW_NUMBER() OVER (PARTITION BY offer_id, business_date ORDER BY ts_utc DESC, observation_id ASC)`. Lấy dòng 1 khi đã xét xung đột. Nếu trùng cùng trạng thái, lưu thêm mọi ID bằng chứng. Nếu mâu thuẫn, để trống giá so sánh | Khóa phụ chỉ phá hòa kỹ thuật, không xác nhận tiền đúng |
| 4. Xét điều kiện | `comparison_eligible` đúng khi liên kết VERIFIED, mua thẳng thông thường, giá đơn dương, IN_STOCK, đúng tiền tệ, không lỗi chặn. Tách trường hợp mới/cũ, thu cũ, trả góp, kèm gói, khoảng giá và nghi vấn | Không hồi sinh giá buổi sáng đã hết hàng lúc tối |
| 5. Xếp hạng | Chỉ trên tập đủ điều kiện, `RANK() OVER (PARTITION BY variant_id, market, currency, business_date ORDER BY price_amount)`. Nối hạng ngược về bảng ngày | Giữ tất cả cửa hàng đồng hạng một. Không thêm tên cửa hàng vào tiêu chí tính hạng |
| 6. So ngày | Tự nối trái `daily_price d` với `daily_price p` trên cùng offer, tiền tệ và `p.business_date = date_sub(d.business_date, 1)`. Tính `100 × (d.price_amount − p.price_amount) / p.price_amount` khi cả hai hợp lệ | 27/11 thiếu 26/11 trả NULL. Nếu dùng LAG thì kiểm `datediff = 1` trước khi tính |

**Đầu ra.** `daily_price` có tối đa một dòng cho `(offer_id, business_date)`, giữ `observation_id, candidate_ids, ts_utc, price_amount, currency, availability, comparison_eligible, reason, price_rank, delta_pct, map_version, ruleset_version`. Lưu trạng thái thực, chỉ vẽ `price_amount` khi đủ điều kiện. Nếu giá bị nghi vấn, hiện lý do và link rà tay. Không biến thiếu dữ liệu thành nhận định giá đi ngang.

**Tính lại khi có sửa đổi.** So cả khóa cũ và mới để xác định offer và ngày bị ảnh hưởng. Tính lại chốt giá D, xếp hạng của cả nhóm cùng cấu hình tại D, giá từ của model, biến động D và D+1. Với lịch sử, cập nhật các ngày dùng D trong cửa sổ. Nếu sửa đáy toàn kỳ, có thể phải tính lại mọi ngày sau D. Khi quy mô còn nhỏ, ưu tiên dựng lại đầy đủ phần Gold phụ thuộc và đối soát trước khi tối ưu.

**Nghiệm thu M4**

- [ ] Một iPhone 17 Tím 256 GB, ba offer, Hoàng Hà đứng đầu ngày 14/12 sau xác minh. Hai Redmi khác mạng và hai màu S26 Ultra không nhập nhầm. FPT thiếu cấu hình chưa xác minh không xếp hạng.
- [ ] Thử sáng còn tối hết, đồng hạng, hai trạng thái trái nhau cùng giờ, giá 0, giá kèm điều kiện, thiếu ngày 26/11 và mốc Mỹ 19/11. Không có khóa ngoại mồ côi hoặc liên kết nhân dòng.
- [ ] Đổi một ánh xạ, kiểm cả offer cũ và mới. Chạy lại giữ nguyên kết quả. Xếp hạng, biến động và truy vết khớp kết quả kiểm tra tay.

<a id="m5"></a>
## 8. M5 | Đo biến động và phát hiện giá cần xem lại

### 8.1. [Thiết kế đề xuất chưa chạy] Tách ba mốc so sánh

Bảng `gold_price_stats` có khóa `(offer_id, business_date, window_days, ruleset_version)`. Tính riêng từng chào bán và đơn vị tiền tệ. Không gộp giá các màu, cửa hàng hoặc thị trường vào cùng lịch sử.

| Câu hỏi | Tập so sánh | Trả về |
|---|---|---|
| So với hôm qua | Đúng ngày D−1 | `delta_pct` tại M4. Không có cặp thì NULL |
| So với mức thường thấy | W = 30 hoặc 45 ngày lịch, từ D−W tới D−1 | n, số ngày thiếu, độ phủ, trung vị, trung bình, độ lệch chuẩn mẫu, nhỏ nhất, lớn nhất, Q1, Q3 và phần trăm so trung vị |
| Có chạm đáy kể từ ngày đầu theo dõi | Mọi ngày hợp lệ trước D của offer đó | `prior_all_time_min`, ngày bắt đầu, cờ chạm hoặc phá đáy. Giữ riêng đáy 30/45 ngày |

Chọn cửa sổ 30 làm mặc định thử, 45 để kiểm độ nhạy. 30 phản ứng sớm với thay đổi gần đây, 45 cho nhiều điểm hơn khi thiếu ngày nhưng lẫn giai đoạn giá cũ. Dùng thứ tự ngày dạng số, ví dụ `ORDER BY unix_date(business_date) RANGE BETWEEN 30 PRECEDING AND 1 PRECEDING`. Không dùng 30 dòng gần nhất để đại diện 30 ngày lịch. Cho giá không đủ điều kiện thành NULL trong hàm tổng hợp, dùng `COUNT(valid_price)`. Tính `MEDIAN, AVG, STDDEV_SAMP, MIN, MAX` và phân vị cùng quy ước nội suy. Tập rỗng, mẫu quá nhỏ hoặc mẫu số không hợp lệ trả NULL kèm lý do.

**[Tài liệu chính thức]** Theo [NIST về phân vị và ngưỡng phát hiện điểm ngoại lệ](https://www.itl.nist.gov/div898/handbook/eda/section3/boxplot.htm), khoảng tứ phân vị `IQR = Q3 − Q1` đo độ rộng của nửa giữa dãy giá. Mốc thấp thường thử là `Q1 − 1,5 × IQR`. Nằm ngoài mốc này chỉ là tín hiệu thống kê.

**[Thiết kế đề xuất chưa chạy]** Lượt thử đầu dùng tối thiểu 10 ngày hợp lệ và mức giảm đáng kể 10% so trung vị. Đây là tham số để kiểm thử. So sánh với quy tắc chỉ dùng phần trăm và báo số cảnh báo, số sai và số bỏ sót theo nguồn trước khi chọn. Khi IQR bằng 0, một thay đổi rất nhỏ cũng có thể vượt mốc phân vị nên vẫn cần kiểm mức giảm. Ghi song song từng cờ và lấy nhãn hiển thị theo thứ tự sau.

| Ưu tiên | Nhãn | Điều kiện |
|---:|---|---|
| 1 | `SUSPECT_ERROR` | Sai hash, nhầm sản phẩm, giá mâu thuẫn, tiền sai loại hoặc mức tiền bất khả tín theo bằng chứng. Ghi vào hàng chờ rà tay kèm URL, lý do, thời điểm và locator |
| 2 | `NOT_ELIGIBLE` | Không đủ điều kiện mua hoặc so sánh. Ví dụ Apple chỉ có khoảng giá, OFFER hết hàng. Không gắn cờ sai chỉ vì không còn hàng |
| 3 | `INSUFFICIENT_HISTORY` | Chưa đủ n, không có trung vị dương hoặc thiếu căn cứ để so sánh |
| 4 | `ANOMALY_DROP` | Giá thấp hơn ngưỡng IQR và thấp hơn trung vị ít nhất mức phần trăm đã chọn |
| 5 | `AT_HISTORICAL_LOW` | Giá hiện tại không cao hơn đáy toàn lịch sử đã quan sát trước đó. Nếu cùng thỏa nhãn 4, giữ thêm cờ đáy |
| 6 | `NORMAL` | Chưa chạm các ngưỡng trên. Vẫn hiển thị số tiền, ngày so sánh và mức tăng hoặc giảm khi có |

Không tạo một daily price giả cho lỗi raw chưa gắn offer. Ca nghi vấn nằm trong `issue` vẫn mở được URL và bản lưu. Chỉ tăng mức ưu tiên kiểm tra khi thấy giá biến động mạnh. Không tự kết luận parser sai hoặc có khuyến mãi. Giao diện hiển thị bằng chứng và phép tính, không cần LLM.

### 8.2. [Quan sát dữ liệu thật] S26 FE Mỹ và hai cách đặt ngưỡng

Kiểm riêng SKU `SM-S741ULGAXAA` trong `data/samsung_us/`, lấy lần cuối ngày New York từ quan sát cũ và kiểm hash, mã máy, giá trong JSON-LD. Trước 19/11 có **10 ngày** có giá cuối ngày, gồm 1 ngày 549,99 USD, 5 ngày 599,99 USD, 4 ngày 699,99 USD. Ngày 19/11 còn thấy 549,99 USD lúc 01:07 và 499,99 USD lúc 23:04. Lần 23:04 thuộc request trong thư mục 20/11. Không có quan sát địa phương ngày 18/11.

| Phép thử trên các giá vừa nêu | Kết quả |
|---|---|
| So với 18/11 | NULL. Con số 549,99 lúc 01:07 là cùng ngày |
| So với trung vị các ngày trước | 100 × (499,99 − 599,99) / 599,99 ≈ −16,67%. Vượt ngưỡng giảm 10% |
| IQR với Q1 = 599,99 và Q3 = 699,99 | Mốc dưới là 449,99. Giá 499,99 cao hơn mốc đó |
| So với đáy trước đó | 499,99 thấp hơn 549,99 USD |

**[Thiết kế đề xuất chưa chạy]** Nếu các offer đều qua M4, luật kết hợp sẽ cho `AT_HISTORICAL_LOW`, còn luật chỉ xét phần trăm sẽ báo giảm mạnh. Đây là ví dụ kiểm tay để so hai quy tắc. Chưa có kết quả Spark Gold hay kết luận về chương trình bán hàng.

### 8.3. [Thiết kế đề xuất chưa chạy] KMeans là nhánh phân tích phụ

Mục đích là gom các chuỗi có cách thay đổi giá tương tự để khảo sát. Không dùng cụm để chọn giá rẻ nhất, xác nhận độ chính xác parser hoặc tự gán nhãn bất thường.

- Tại một ngày chốt và một cửa sổ cố định, lấy một dòng cho mỗi offer có đủ quan sát. Tính `cv = STDDEV_SAMP / AVG`, `price_range_ratio = (MAX − MIN) / MEDIAN` và `drop_rate = số cặp ngày liền nhau giảm / số cặp ngày liền nhau hợp lệ`. Loại dòng thiếu mẫu số, báo số bị loại. Ngày thiếu không phải một lần giá đứng yên.
- Ghép ba trường bằng `VectorAssembler`, chuẩn hóa bằng `StandardScaler` trên tập huấn luyện rồi thử [pyspark.ml.clustering.KMeans](https://spark.apache.org/docs/4.0.1/ml-clustering.html) với `k=3`, seed cố định. Ba cụm thuận tiện để đọc tâm và xem từng ví dụ. So k = 2, 3, 4 nếu đủ chuỗi khác nhau. Bỏ qua nếu dữ liệu không đủ.
- Lưu mốc dữ liệu, tham số chuẩn hóa, seed, số mẫu mỗi cụm, tâm quy về đơn vị gốc, độ tách cụm silhouette và độ ổn định khi đổi seed. Đặt tên cụm sau khi xem tâm. Không gán ý nghĩa cố định cho mã cụm.

**Nghiệm thu M5**

- [ ] Đối chiếu bằng tay ca S26 FE, giá phẳng, thiếu ngày, n nhỏ, IQR bằng 0, cao/thấp bất thường, vừa giảm sâu vừa chạm đáy, lịch sử thay đổi sau sửa muộn.
- [ ] Sửa D không làm thay đổi thống kê trước D. Tính lại D và các cửa sổ tới D+W, xét thêm ảnh hưởng lên cặp ngày liền kề, đáy toàn kỳ và cụm phụ thuộc.
- [ ] Kiểm tỷ lệ bỏ sót và cảnh báo sai trên mẫu độc lập. Ghi kết quả hoặc lý do bỏ qua KMeans. Dashboard hoạt động khi không có mô hình.

<a id="m6"></a>
## 9. M6 | Công bố nhất quán và phục vụ truy vấn

### 9.1. [Thiết kế đề xuất chưa chạy] Từ Gold đến Mac 1

1. Chốt một bản Gold bất biến trên HDFS theo cơ chế ở M3. Khai báo phiên bản Bronze, Silver, bản đồ, luật, phạm vi ngày và danh sách file chính xác. Dùng đúng phiên bản kể cả khi có job mới đang chạy.
2. Kiểm khóa chính, khóa ngoại, hợp đồng kiểu, số dòng và hash từng file. Mọi giá vẽ được phải trỏ về quan sát của cùng bản, request và bằng chứng. Chặn giá bằng 0, âm, sai tiền tệ, hết hàng, đặt trước, ngừng bán, giá điều kiện hoặc ánh xạ mơ hồ lọt vào bảng xếp hạng. Đếm bản ghi bị loại theo lý do.
3. Đồng bộ về `serving/versions/<version>/` trên Mac 1. Chỉ mang bảng phục vụ, chỉ mục ánh xạ bằng chứng và manifest. Không chép toàn bộ HTML vào DuckDB. Kiểm số byte, SHA, mở DuckDB đọc đúng các file Parquet, chạy Q-01…06 và đối chiếu. Đủ điều kiện mới ghi `_VALIDATED` kèm phiên bản và hash manifest.
4. Một tiến trình công bố ghi `current_version.json.tmp` với phiên bản và hash, flush, đồng bộ file xuống đĩa rồi gọi `os.replace("current_version.json.tmp", "current_version.json")` trong cùng thư mục local. Đồng bộ thư mục cha khi hệ thống hỗ trợ. [Tài liệu Python về os.replace](https://docs.python.org/3.12/library/os.html#os.replace) mô tả thao tác thay tên nguyên tử khi thành công. Phải thử thêm độ bền khi máy dừng đột ngột. Không dùng lệnh này để đổi tên trên HDFS.
5. FastAPI đọc con trỏ một lần đầu request, kiểm marker và ghim bản đó cho mọi truy vấn con. Đưa `data_version` vào phản hồi và khóa cache. Cho giao diện yêu cầu lại cùng bản khi đổi cấu hình hoặc mở bằng chứng. Giữ bản cũ khi còn lượt đọc. Nếu dừng trước khi thay con trỏ, người dùng vẫn đọc bản cũ. Nếu đã thay, bản mới phải đủ. Quay lui bằng cách kiểm lại bản trước rồi công bố lại con trỏ theo cùng quy trình.

### 9.2. [Thiết kế đề xuất chưa chạy] Giao diện và API

Dùng [FastAPI kiểm tham số truy vấn](https://fastapi.tiangolo.com/tutorial/query-params-str-validations/) và DuckDB với SQL có tham số. Kiểm thị trường, thứ tự ngày, kích thước trang và danh sách cột được phép sắp xếp. Trả ngày ISO, thời điểm UTC, giá chính xác kèm currency và lý do NULL. Các đường API dưới đây là đề xuất để làm việc từ [danh mục truy vấn](../spec/04-queries.md).

| Mã | GET | Kết quả cần kiểm |
|---|---|---|
| Q-01 | `/products` | Lọc ngày, thị trường, từ khóa, hãng, cửa hàng, khoảng tiền. Một model một thẻ, giá từ, cấu hình đại diện, biến động đúng offer, phân trang ổn định |
| Q-02 | `/products/{product_id}` | Chỉ lựa chọn kết hợp RAM, GB và màu thật sự có. Ảnh đúng màu khi đủ bằng chứng, kế đến ảnh chung model rồi ảnh giữ chỗ |
| Q-03 | `/variants/{variant_id}/offers` | Các cửa hàng, trạng thái, giá thường, giá điều kiện tách riêng, đồng hạng, thời điểm và URL. Không có hàng thì ghi rõ |
| Q-04 | `/products/{product_id}/related` | Tối đa bốn model khác, cùng thị trường và tiền tệ, lọc ±20% giá, ưu tiên cùng hãng rồi chênh lệch tiền, tên và ID |
| Q-05 | `/variants/{variant_id}/history` | Chuỗi theo từng offer, mặc định 30 ngày kết thúc tại ngày chọn. Có 7 ngày, toàn kỳ hoặc khoảng tự chọn. Vẽ khoảng đứt, không nội suy |
| Q-06 | `/variants/{variant_id}/stats` | Mới nhất có giá kèm ngày thật, min, max, trung bình, số ngày hợp lệ trong khoảng. Hiển thị riêng thống kê so với trước D của M5 |
| Truy vết | `/observations/{observation_id}/evidence` | Trả mã phiên bản, K, thời điểm, nguồn, URL gốc, hash, phiên bản parser, vị trí, giá trị gốc và đường xem HTML lưu |

**Khung ngày Q-05.** Sinh ngày bằng [generate_series](https://duckdb.org/docs/current/sql/functions/timestamp) gồm cả hai đầu. Giới hạn danh sách offer theo bộ lọc trước khi nhân với lịch. Đoạn SQL minh họa giả định hai tham số ngày đã được kiểm tra và `selected_offers` là danh sách duy nhất.

```sql
WITH calendar AS (
  SELECT CAST(t AS DATE) AS d
  FROM generate_series(CAST(? AS TIMESTAMP), CAST(? AS TIMESTAMP),
                       INTERVAL '1 day') AS g(t)
)
SELECT o.offer_id, c.d AS business_date,
       CASE WHEN p.comparison_eligible THEN p.price_amount END AS chart_price,
       CASE WHEN p.offer_id IS NULL THEN 'NO_OBSERVATION'
            ELSE p.availability END AS status,
       p.reason, p.observation_id
FROM selected_offers o CROSS JOIN calendar c
LEFT JOIN daily_price p
  ON p.offer_id = o.offer_id AND p.business_date = c.d
ORDER BY o.offer_id, c.d
```

Không đặt điều kiện lọc giá hợp lệ trong WHERE sau phép nối trái vì sẽ làm mất ngày trống. `NO_OBSERVATION` là thiếu dòng ngày của offer. Lỗi lấy trang có thể tra qua bảng vấn đề. `OUT_OF_STOCK` có quan sát thật, khác ngày trống. Thống kê đếm giá hợp lệ, không đếm số dòng lịch.

**Mở bằng chứng.** Từ điểm giá theo `data_version → daily_price → observation_id → observation_bindings + observation → request_key → Bronze manifest → raw_gzip`. Đối chiếu SHA-256 sau giải nén, mở đúng locator, hiển thị văn bản nguồn đã thoát ký tự, không chạy script của website. Chỉ tra đường dẫn thuộc manifest đã kiểm, không nhận đường dẫn tùy ý từ trình duyệt. Cho người kiểm tra cả link trang đang bán và bản đã thu. Khi kho raw mất kết nối, báo rõ tình trạng bằng chứng. Không lấy HTML mới thay bản cũ.

**Nghiệm thu M6**

- [ ] Đối soát Q-01…06, đổi màu đúng giá và ảnh, đồng hạng, khoảng ngày thiếu, trường hợp toàn bộ cửa hàng hết, hai đồng tiền khác nhau. Mở được HTML theo ID và đối chiếu đúng trường.
- [ ] Mô phỏng file thiếu, hash sai, lỗi trước và sau thay con trỏ, quay lui, hai lượt đọc đồng thời khi công bố. Không phục vụ bản trộn hoặc thiếu marker.
- [ ] Windows chỉ dùng trình duyệt vẫn mở được hai màn hình và đường dẫn kiểm chứng. Ghi độ trễ, phiên bản và kết quả EXP-04.

<a id="exp"></a>
## 10. Đối chứng và điều kiện báo cáo

### 10.1. [Thiết kế đề xuất chưa chạy] Giao thức chung

Dùng [giao thức cũ](../spec/08-experiments.md) để tái lập E0. Với lần đánh giá mở rộng đầu tiên của bản này, đóng băng thêm **E25** tới 25/12. Nếu chọn toàn bộ smartphone của tám nguồn thì kỳ vọng 19.745 request gồm cả HTTP lỗi. Nếu chọn tất cả thư mục kể cả lần thử cũ thì kỳ vọng 19.751. Ghi rõ bộ lọc. Không trộn hai tập và không thay đổi đầu vào giữa các lượt đo.

- Giữ manifest đầu vào gồm danh mục file, SHA-256, K, ngày, URL, HTTP, kích thước, sơ đồ cột và phạm vi. Lưu bản mã, phiên bản thư viện, tham số, số core, RAM, máy thực thi, đường mạng, trạng thái cache, seed, mã lượt chạy và phiên bản kết quả.
- Kiểm `python3 -m pytest -q` trên fixture tách biệt. Kiểm schema, tính duy nhất, khóa ngoại, NULL, trạng thái, issue, loại tiền, bằng chứng và kết quả phục hồi. Dùng `EXCEPT ALL` hai chiều trên cùng danh sách cột đã chuẩn hóa, đếm **0 dòng lệch**. Với trường dẫn xuất từ phiên bản khác nhau, đối chiếu qua khóa logic đồng thời lưu bảng nối ID gốc. Không loại cột nghiệp vụ để làm hai nhánh khớp.
- Đối với nhánh chủ động thay đổi luật, liệt kê từng khác biệt được duyệt với nhãn và locator. Chỉ so hiệu năng thay thế tương đương khi không còn sai lệch chưa giải thích. Phân biệt khớp giữa hai hệ thống với độ chính xác trên mẫu người duyệt.
- Thử làm nóng 1 lượt, sau đó 5 lượt mỗi nhánh, đảo thứ tự chạy. Đo tách khởi động và xử lý, ghi cả lần lỗi. Báo từng lần, trung vị, min–max, thông lượng, CPU, RAM đỉnh toàn cây tiến trình, byte đọc/ghi, mạng, shuffle, spill và số file. Báo p50/p95 theo request khi có đủ mẫu. Không suy p95 đại diện từ năm lượt chạy toàn job.

### 10.2. EXP-01 | Độ đúng và chi phí parser

**[Quan sát dữ liệu thật]** Mục 2.2 là lần đo ban đầu. Ngày 25/12 chạy lại **5/5 kiểm thử hiện có** trên fixture trong thư mục tạm. Các kiểm thử này chưa đánh giá tám nguồn trên nhãn người dùng.

**[Thiết kế đề xuất chưa chạy]** Khóa mẫu ở M1. So P0/P1 cùng luật, sau đó đo thay đổi chất lượng của P2 và phiên bản nâng cấp. Kiểm HTML lỗi, script trong comment, JSON-LD lồng, RSC, trạng thái trái nhau, ảnh, giá gợi ý và toàn bộ mục 3. Chấm riêng từng nguồn, trường và kiểu trang.

- `precision = số giá trị trả đúng / số giá trị đã trả`. `recall = số giá trị trả đúng / số giá trị cần có theo nhãn`. Ghép một-một theo request, cấu hình và điều kiện. Một giá trả sai vừa không phải kết quả đúng vừa bỏ lỡ giá chuẩn. Mẫu số 0 ghi không áp dụng.
- Ví dụ minh họa, người duyệt xác nhận 100 giá cần lấy, parser trả 90, trong đó 87 đúng. Precision là 96,67%, recall là 87%. Số lượng trả về không tự chứng minh đúng. Đo thêm tỷ lệ có dữ liệu, nhận đúng trang không có giá và tỷ lệ xác định đúng trạng thái.
- Lưu danh sách lỗi kèm URL sản phẩm, K, SHA và vị trí để rà tay. Hash khác chỉ báo nội dung thay đổi, có thể do giá, quảng cáo hoặc mã động. Theo dõi thêm tỷ lệ thiếu trường, lệch URL, số node, selector trượt và phân bố giá theo nguồn. Chỉ kết luận trong phạm vi đã gán nhãn.

### 10.3. EXP-02 | Parquet + Manifest và Delta Lake 4.0.1

**[Tài liệu chính thức]** [Bảng tương thích Delta Lake](https://docs.delta.io/releases/) liệt kê 4.0.1 với Spark 4.0.x. [Tài liệu MERGE](https://docs.delta.io/delta-update/) mô tả cập nhật, thêm và xử lý dòng đích không còn khớp nguồn. Ghim thư viện và thử trên môi trường riêng trước khi đo.

**[Thiết kế đề xuất chưa chạy]** Điểm cần phân biệt là ai quản lý tập file hợp lệ. Với Parquet, nhóm tự duy trì phiên bản và cam kết cả danh mục theo M3. Delta có nhật ký giao dịch để xác định trạng thái của **từng bảng**. Cả hai vẫn cần luật nhận biết thay đổi, lấy đúng dữ liệu và công bố nhất quán giữa các bảng.

| Tình huống | Parquet + Manifest | Delta Lake |
|---|---|---|
| Thêm, chạy lại, sửa muộn | Ghi lại phần ngày bị ảnh hưởng, giữ file không đổi qua manifest | `DeltaTable.merge` với một dòng nguồn cho mỗi khóa đích. Loại trùng trước khi merge, chặn mâu thuẫn |
| Đổi luật khiến HONOR từ hai bằng chứng còn một chào bán hợp lệ | Thay đầy đủ kết quả của phạm vi, giữ bản cũ để kiểm toán | Chỉ thêm/cập nhật có thể để sót dòng cũ, đặc biệt khi đổi ID theo parser. Dùng xóa có điều kiện khi đã dựng lại đủ phạm vi |
| Mở lại bằng ứng dụng khác | Đọc đúng manifest của phiên bản | Đọc bảng theo transaction log và phiên bản đã ghim. Xuất snapshot Parquet đã xác minh cho DuckDB. Không đọc glob thư mục Delta vì có thể gặp file đã mất hiệu lực |

**Giới hạn xóa.** Khi tái dựng toàn bộ Hoàng Hà VN ngày 14/12, lọc và kiểm đủ dữ liệu đầu vào rồi đặt `scope` trên **các cột đích** bằng đúng source, market và `crawl_date=2026-12-14`. Giới hạn cả nguồn lẫn điều kiện ghép. Chỉ dùng `whenNotMatchedBySourceDelete(condition=scope)` nếu bộ thay thế là trạng thái đầy đủ của phạm vi đó. Không giới hạn theo phiên bản parser mới nếu cần loại các kết quả parser cũ. Nếu chỉ sửa một số request, thu hẹp tới đúng tập khóa được tái dựng đầy đủ hoặc ghi lại phân vùng sau khi ghép phần giữ nguyên. Không cho lô trống do lỗi, timeout hoặc thiếu file dẫn tới xóa hàng loạt. Xác nhận riêng trường hợp thật sự trả 0 kết quả. Giữ bằng chứng bị bác trong Silver hoặc bảng vấn đề theo hợp đồng, không xóa HTML gốc.

Đo nạp mới, thêm ngày, chạy lại, cập nhật muộn, đổi parser riêng Hoàng Hà, đổi luật Gold, dừng khi ghi và mở lại ở ứng dụng độc lập. So cả số byte ghi lại, dung lượng metadata, thời gian khôi phục, dòng mất/trùng, phạm vi ảnh hưởng và công vận hành. Chưa chọn bên thắng.

### 10.4. EXP-03 | Một máy và hai máy, toàn bộ và tăng dần

**[Thiết kế đề xuất chưa chạy]** Cùng HDFS hai DN, cùng bản đầu vào và định dạng. “Một máy” ở đây là một máy tính toán. Giữ vị trí Driver cố định. Đo cùng ngân sách trước, ví dụ tổng 4 core và 6g heap executor nếu đủ RAM. Cấu hình một máy phải qua thử tải trước. Nếu thiếu RAM, giảm cả hai nhánh tương ứng. Đo tăng tài nguyên riêng, không lẫn với phép so cùng ngân sách.

| Nhánh | Máy thực sự chạy executor | Phạm vi công việc |
|---|---|---|
| X1 | Một Mac | Dựng toàn bộ 08–14/12 |
| X2 | Hai Mac | Dựng toàn bộ cùng tập |
| X3 | Một Mac | Từ cùng bản 08–13/12, thêm 14/12 |
| X4 | Hai Mac | Từ cùng bản 08–13/12, thêm 14/12 |

X3/X4 phải tính chi phí tìm thay đổi, báo riêng chi phí ban đầu và tổng tích lũy. Thử thêm ngày cũ bằng cách tạm giữ request HTTP 200 đầu tiên Hoàng Hà 10/12 khi sắp theo request_id trong **bản thử**, rồi bổ sung lại. Từng tình huống khởi đầu từ cùng bản sạch. Lặp với hash đổi, lỗi thành thành công, parser đổi, mất executor và ngắt kết nối kho trong môi trường thử. Đo thời gian khôi phục cùng số task chạy lại. So kết quả cuối với full kể cả truy vết. Dùng Spark UI và event log chứng minh từng host có việc. Chạy `local[*]` chỉ xác minh một máy.

### 10.5. EXP-04 | DuckDB và Spark SQL

**[Thiết kế đề xuất chưa chạy]** Cùng snapshot Gold, cùng tham số Q-01…06, sắp xếp ổn định và cùng cách biểu diễn khoảng trống. So dữ liệu đã đưa về cùng điều kiện lưu trữ trước, sau đó đo riêng cấu hình triển khai thật DuckDB local và Spark đọc HDFS. Tách thời gian SQL, đọc file, khởi động, truyền kết quả và API. Đo lần đầu, lần đã làm nóng, nhiều người xem, p50/p95, RAM và thời gian đồng bộ bản mới. Ghi rõ đã kiểm soát được cache nào. Không quy hết chênh lệch local/HDFS cho bộ máy SQL.

**Kiểm thử kỹ thuật trên dữ liệu mô phỏng.** Đã thử riêng đoạn SQL Q-05 ở mục 9.2 trong DuckDB 1.5.5 với bảng tạm trong bộ nhớ. Hai offer × ba ngày sinh sáu dòng. Dòng thiếu quan sát có giá và ID rỗng, dòng hết hàng có giá vẽ rỗng nhưng giữ ID. Chưa đo hiệu năng hoặc chạy API.

### 10.6. Hồ sơ bàn giao từng mốc

| Mốc | Đầu ra cần giữ để người sau tiếp tục |
|---|---|
| M1 | Sổ đã rà, bộ nhãn độc lập đã chốt, danh mục và manifest có ngày, kết quả giải quyết bất đồng |
| M2 | Phiên bản cấu hình, sơ đồ địa chỉ, Bronze có manifest, kiểm tra đủ replica, số liệu mất DN và phục hồi |
| M3 | Silver, processing manifest, issue, báo cáo kiểm thử từng nguồn, so hai cách chạy, nhật ký mô phỏng sự cố |
| M4 | Bản đồ đã duyệt, bảng liên kết, model, cấu hình, offer, ảnh, giá ngày và kiểm thử BR-01…12 |
| M5 | Thống kê, luật và lý do gắn cờ, danh sách URL cần xem, kết quả cụm nếu có |
| M6 | Manifest Gold, hash bản phục vụ, kết quả Q-01…06, thử quay lui, ảnh demo và báo cáo EXP-01…04 |

**Việc tiếp theo** là chốt nhãn tham chiếu M1 và quy tắc nhận diện đúng biến thể trên HTML đã lưu. Chỉ ghi nhận một mốc là hoàn tất khi đã có kết quả cho từng mục nghiệm thu tương ứng.
