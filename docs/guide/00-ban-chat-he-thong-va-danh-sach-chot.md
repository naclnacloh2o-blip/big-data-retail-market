# 00 · Bản chất toàn bộ hệ thống, thư viện và lộ trình chốt từng bước

**Mục đích của tài liệu này:** Giải thích **tận gốc bản chất** từng khâu của đồ án — đi từ câu hỏi rất đời thường của người mua điện thoại đến từng công cụ, từng thư viện, từng hàm Python/Spark/HDFS và lý do vì sao chọn nó mà không chọn cách khác. Tài liệu ưu tiên **kiến trúc gọn nhất, bám sát bài giảng môn Big Data ở trường (HDFS + Spark trên 2 máy)** để bạn đọc hiểu chắc chắn 100% trước khi ta chốt và làm từng bước.

---

## Phần 1 · Bài toán gốc nhìn từ người xem (và vì sao nó trở thành bài toán Big Data)

### 1.1 Câu hỏi của người xem rất đơn giản
Một người muốn mua điện thoại (ví dụ **iPhone 15 128GB màu Đen** hoặc **HONOR 400 5G 512GB**). Họ mở trang web của nhóm lên chỉ để biết **3 điều thực tế**:
1. **Hôm nay cửa hàng nào bán đúng chiếc máy, đúng cấu hình đó với giá RẺ NHẤT (mà phải còn hàng mua được thật)?**
2. **Lịch sử giá những ngày qua của chiếc máy đó ở từng cửa hàng tăng giảm ra sao?**
3. **Mức giá rẻ hôm nay là "hời thật" hay chỉ là "khuyến mãi ảo" (ngày thường vốn đã bán giá đó)?** *(Đây chính là phần "Data analysis / Khai phá thông tin ẩn" vừa sức, thực tế nhất theo slide `Yêu cầu.pdf` của cô).*

### 1.2 Vì sao không thể làm đơn giản kiểu "tải trang về rồi lấy số tiền nhỏ nhất"?
Trong kho dữ liệu thật mà nhóm đã cào hơn 45 ngày qua (tới 20/12/2026 đã nặng **4,6 GB nén ≈ hơn 25 GB HTML sau giải nén**), nếu chỉ tìm số tiền nhỏ nhất trên trang HTML sẽ dính ngay **4 cái bẫy sai hoàn toàn**:
- **Bẫy 1 — Giá rẻ nhưng Hết hàng:** Trang CellphoneS mẫu `HONOR 400 5G` vẫn để giá `11.490.000đ` trong mã trang, nhưng trạng thái là `OutOfStock` (hết hàng). Đưa lên xếp "rẻ nhất" là lừa người mua.
- **Bẫy 2 — Máy ngừng bán nhưng trang vẫn có giá của máy khác:** Trong 245 trang Hoàng Hà (08–14/12), có **112 trang** sản phẩm chính đã treo chữ *"Sản phẩm ngừng kinh doanh"*, không còn giá. Nhưng ngay bên dưới trang đó lại có dãy *"Sản phẩm gợi ý / Phụ kiện"* chứa giá `3.990.000đ`, `7.490.000đ` của máy khác! Nhặt bừa số tiền trên trang là gán râu ông nọ cắm cằm bà kia.
- **Bẫy 3 — Một trang HTML nhét nhiều cấu hình và nhiều loại giá:** Một file HTML của FPT Shop hoặc Samsung KR chứa cùng lúc giá bản `128GB`, `256GB`, `512GB`, kèm cả *giá mua thẳng* lẫn *giá thu cũ đổi mới / trả góp*. Không tách đúng cấu hình thì so sánh vô nghĩa.
- **Bẫy 4 — Khối lượng tích lũy theo ngày (3V: Volume, Velocity, Variety):** Mỗi ngày cào thêm hàng trăm trang từ nhiều chuỗi bán lẻ khác cấu trúc HTML. Sau hơn 45 ngày đã có >25.000 lượt tải (>25 GB HTML thô). Nếu mỗi ngày có dữ liệu mới hoặc sửa 1 quy tắc lọc giá mà phải mở bung toàn bộ >25 GB HTML ra dựng cây trên 1 máy 16 GB RAM thì vừa nghẽn RAM/CPU, vừa không chứng minh được kiến trúc lưu trữ & xử lý phân tán của môn học.

### 1.3 Toàn bộ đường đi của dữ liệu qua 5 chặng
Để giải bài toán trên một cách gọn nhất, dữ liệu đi qua đúng **5 chặng**:

```text
[Chặng 1] Tải trang web (Crawler)         ──► Lưu bằng chứng gốc vào daily.sqlite3 (trên máy cào)
     │
     ▼
[Chặng 2] Đưa lên Kho phân tán (HDFS)     ──► Gom lô nén vào Parquet Bronze trên HDFS (2 máy cùng thấy)
     │
     ▼
[Chặng 3] Bóc tách HTML (Parser)          ──► Giải nén + dùng lxml/XPath & json lấy đúng giá, cấu hình, trạng thái
     │
     ▼
[Chặng 4] Xử lý bảng song song (PySpark)  ──► Spark chạy trên 2 máy: lọc hàng còn bán, chốt giá cuối ngày,
     │                                        tìm nơi rẻ nhất, tính thống kê xu hướng & phát hiện giảm giá bất thường
     ▼
[Chặng 5] Truy vấn & Hiển thị (Dashboard) ──► DuckDB / Spark SQL + FastAPI trả biểu đồ tổng quan & tra cứu giá rẻ nhất
```

Dưới đây là giải thích **bản chất từng chặng, từng thư viện và từng hàm** để bạn nắm tận gốc.

---

## Phần 2 · Giải thích bản chất từng chặng và từng thư viện

### Chặng 1 · Lấy trang HTML từ website về: Dùng thư viện gì, hàm gì, sao KHÔNG dùng `curl`?

#### 1. Code hiện tại của dự án đang dùng thư viện gì và hàm nào?
Mở file `retail_market/code/daily_crawler/collector.py`, dự án **KHÔNG dùng `curl`** và cũng **KHÔNG dùng thư viện ngoài `requests`**, mà dùng bộ **thư viện chuẩn có sẵn trong Python**:

| Thư viện chuẩn Python | Hàm cụ thể trong `collector.py` | Đầu vào → Đầu ra & Bản chất việc nó làm |
|---|---|---|
| `urllib.request` | `Request(url, headers={...})` | Đóng gói địa chỉ URL và thông tin trình duyệt (`User-Agent`, `Accept`) thành một đối tượng yêu cầu HTTP. |
| `urllib.request` | `build_opener(NoRedirect())` | Tạo bộ gửi HTTP nhưng **khóa không cho tự động nhảy trang** khi gặp mã `301/302`. *(Rất quan trọng: khi điện thoại ngừng bán, web hay chuyển hướng `301` về trang chủ hoặc trang danh mục; nếu tự nhảy trang thì crawler sẽ cào nhầm trang chủ mà tưởng là trang điện thoại đó!)* |
| `urllib.request` | `opener.open(request, timeout)` và `response.read()` | Mở kết nối mạng TCP/TLS tới server bán lẻ, đọc về **3 thứ tách bạch ngay trong RAM**: mã số trạng thái `response.status` (`200`, `301`, `404`, `503`...), từ điển `response.headers`, và mảng byte thô `body` (`bytes`) của trang HTML. |
| `urllib.error` | `HTTPError`, `URLError` | Bắt riêng lỗi HTTP (ví dụ `403` bị chặn, `429` quá tải, `500` lỗi web) và lỗi đứt mạng/quá giờ (`TimeoutError`) để quyết định có chờ vài giây rồi thử lại hay dừng. |
| `hashlib` | `hashlib.sha256(body).hexdigest()` | Băm mảng byte HTML gốc thành chuỗi **64 ký tự hex** (dấu vân tay duy nhất). Nếu sau này file nén bị lỗi 1 bit, băm lại sẽ khác ngay. |
| `gzip` | `gzip.compress(body, compresslevel=9, mtime=0)` | Nén mảng byte HTML nhỏ lại ~7–8 lần (ví dụ trang 800 KB nén còn ~100 KB). Tham số `mtime=0` xóa dấu giờ hệ thống trong header nén để cùng một trang HTML nén lúc nào cũng ra dãy byte giống hệt nhau. |
| `sqlite3` | `sqlite3.connect(...)`, `execute("BEGIN IMMEDIATE")`, `commit()` | Ghi nguyên tử cả thông tin lượt tải + mã HTTP + dấu vân tay `raw_sha256` + cục HTML nén `raw_gzip` vào một file `daily.sqlite3` của ngày hôm đó, kèm bảng `idempotency` để lỡ chạy lệnh cào 2 lần trong cùng ca cũng không tải trùng. |

#### 2. Tại sao KHÔNG gọi lệnh `curl` để tải trang?
`curl` là một chương trình dòng lệnh viết bằng C rất tốt khi bạn gõ tay kiểm thử 1 đường link trên Terminal. Nhưng khi thu thập tự động hàng chục nghìn lượt cho hệ thống dữ liệu, gọi `curl` gặp **4 bất lợi bản chất**:
1. **Chi phí đẻ tiến trình của hệ điều hành (Process Spawn Overhead):** Mỗi lần gọi `curl <url>`, hệ điều hành phải tạo mới một tiến trình riêng (`fork/exec`), nạp chương trình, chạy xong rồi hủy. Với gần 1.000 URL mỗi ngày, đẻ hàng nghìn tiến trình rời rạc tốn CPU/thời gian hơn nhiều so với giữ một tiến trình Python mở kết nối trực tiếp bằng `urllib.request`.
2. **Khó kiểm soát trạng thái HTTP, Redirect và Retry trong code:** `curl` xuất chữ ra màn hình (`stdout`). Muốn tách riêng *mã HTTP*, *header `Location` (để kiểm tra xem nó có đá sang trang lạ không)*, *header `Retry-After` (xem server bảo chờ mấy giây)* và *nội dung HTML trả về khi lỗi*, nếu dùng `curl` bạn phải cắt gọt chuỗi văn bản rất dễ sai. Trong Python `urllib.request`, mọi thứ đã là biến có kiểu rõ ràng (`response.status` là số `int`, `headers` là `dict`, `body` là `bytes`).
3. **Điều tiết tốc độ gửi theo từng website (Rate-limiting trong RAM):** Trong `collector.py`, biến `_LAST_REQUEST_BY_HOST` giữ trong RAM giúp đảm bảo 2 lần hỏi cùng một cửa hàng (ví dụ FPT Shop) luôn cách nhau tối thiểu `minimum_interval` giây để không làm phiền server họ và tránh bị khóa IP. Gọi `curl` rời rạc không tự chia sẻ bộ nhớ này.
4. **Tính toàn vẹn giao dịch (Atomicity):** Python nhận `bytes` trong RAM → tính `SHA-256` → nén `gzip` → ghi vào SQLite trong **1 giao dịch duy nhất**. Nếu dùng `curl` ghi từng file `.html` rời ra thư mục rồi mất điện giữa chừng, ổ đĩa sẽ có những file HTML cụt một nửa mà không biết file nào lành, file nào rách.

*(Ghi chú thêm khi bảo vệ: Giữa `urllib.request` và thư viện `requests` nổi tiếng của Python thì bản chất đều là tải HTTP tĩnh mà không chạy JavaScript; `urllib.request` có ưu thế là thư viện chuẩn đi kèm Python, không phụ thuộc gói cài ngoài. Còn `Selenium/Playwright` là mở hẳn trình duyệt thật để chạy JavaScript — tốn hàng trăm MB RAM mỗi tab, không cần thiết vì giá ở các nguồn ta chọn đã nằm sẵn trong mã HTML trả về).*

---

### Chặng 2 · Kho lưu trữ Big Data: Bản chất HDFS, chuyện dữ liệu đã nén, và các loại lưu trữ trong bài giảng

#### 1. Chốt dùng HDFS cho đúng bài giảng ở trường (Bỏ MinIO/Object Storage cho đỡ rối!)
Bạn nhận xét hoàn toàn đúng: môn Big Data ở trường dạy trọng tâm **Hadoop HDFS + Apache Spark** (trên Slide 2 `Yêu cầu.pdf` của cô cũng vẽ đúng `HDFS (All Data)` ở tầng lưu trữ). Với 2 máy của bạn, **dùng HDFS là chuẩn bài giảng nhất, dễ giải thích nhất và không phải gánh thêm công cụ lạ ngoài giáo trình**.

#### 2. Trong bài giảng môn Big Data có những kiểu lưu trữ nào và khác nhau bản chất ở đâu?
Để khi cô hỏi *"Tại sao chỗ này dùng HDFS, chỗ kia dùng Parquet, chỗ cuối dùng DuckDB/NoSQL?"*, bạn chỉ cần nắm đúng 4 khái niệm sau:

| Loại lưu trữ trong bài giảng | Bản chất hoạt động | Mạnh ở đâu? | Yếu ở đâu? | Vai trò trong đồ án của ta |
|---|---|---|---|---|
| **1. Hệ thống file cục bộ / SQLite (`daily.sqlite3`)** | Lưu trên ổ cứng của **1 máy duy nhất**. | Gọn nhẹ cho máy đi cào dữ liệu hằng ngày, có giao dịch chống ghi dở dang. | Máy thứ 2 không nhìn thấy; dung lượng bó hẹp trong 1 máy; hỏng ổ là mất; không chia cho nhiều máy cùng đọc song song được. | Chỉ giữ ở **máy cào ban đầu** làm kho bằng chứng gốc (chỉ đọc). |
| **2. HDFS (Hadoop Distributed File System)** | Hệ thống file phân tán trên **nhiều máy**. Gồm **1 NameNode** (giữ "mục lục" cây thư mục và vị trí các mảnh dữ liệu trong RAM) và **nhiều DataNode** (các máy thực sự lưu các cục dữ liệu gọi là **Block**, mặc định **128 MB/block**, có nhân bản sang máy kia để hỏng 1 máy không mất dữ liệu). | Lưu được dữ liệu rất lớn vượt ổ cứng 1 máy; **2 máy Spark cùng đọc/ghi song song**; Spark biết Block nằm ở máy nào thì ưu tiên giao việc cho CPU máy đó (**Data Locality** — đỡ tốn mạng). | **Rất ghét hàng vạn file nhỏ lẻ** (làm tràn RAM mục lục của NameNode); chỉ giỏi đọc/ghi theo lô lớn chứ không giỏi sửa lẻ 1 dòng hay tra cứu web tức thì. | **Kho lưu trữ phân tán chính của đồ án trên 2 máy** (chứa dữ liệu Bronze, Silver, Gold). |
| **3. Object Storage (S3, GCS, MinIO)** *(chỉ cần hiểu để trả lời nếu cô hỏi so sánh)* | Kho lưu trữ phẳng trên Cloud dạng `Bucket + Key → Cục dữ liệu` qua giao thức HTTP (không chia block gắn với máy tính toán như HDFS). | Thuê lưu trữ trên Cloud rẻ, tách hẳn máy lưu khỏi máy tính toán (tắt máy tính đi dữ liệu vẫn còn). | Không có tính cục bộ (Data Locality) ngay trên ổ đĩa máy tính toán; đổi tên thư mục chậm; phải cấu hình thêm thư viện mạng `s3a`. | **Không cần cài trong đồ án này** để hệ thống gọn nhẹ; chỉ nêu làm đối chiếu lý thuyết với HDFS. |
| **4. Định dạng cột Parquet (đặt BÊN TRÊN HDFS)** | Lưu dữ liệu bảng theo **từng cột** thay vì từng dòng, chia thành các *Row Group* có nén và thống kê min/max ngay đầu mỗi khúc. *(Lưu ý: HDFS là "cái ổ đĩa phân tán", còn Parquet là "cách sắp xếp dữ liệu bên trong file" đặt trên ổ HDFS đó — hai thứ bổ trợ nhau, không thay thế nhau!).* | Khi tính trung bình cột `price_amount`, Spark chỉ đọc đúng cột tiền trên HDFS, bỏ qua cột chữ dài; nén rất chặt. | Bản thân file Parquet là bất biến (ghi xong không sửa đè 1 ô giữa file mà ghi file phân vùng mới). | Định dạng file chuẩn lưu các bảng trên HDFS của đồ án. |
| **5. Lớp Serving / CSDL tra cứu nhanh (NoSQL / Hive / DuckDB)** | Trên slide của cô có vẽ *Serving Layer (Elasticsearch / Batch view)*. Bản chất là một lớp đọc nhanh đặt ở cuối cùng để phục vụ người dùng xem web. | Trả lời cú click tìm kiếm/lọc giá trong vài chục mili-giây mà không cần đánh thức cả cụm Spark. | Không dùng để cất giữ toàn bộ kho HTML thô hàng chục GB ban đầu. | Dùng **DuckDB** (hoặc đối chiếu với **Spark SQL**) đọc bảng kết quả Gold đã tính sẵn để trả dữ liệu cho Dashboard. |

#### 3. Giải đáp thắc mắc cực quan trọng của bạn: *"Dữ liệu ta đã nén rồi thì lưu lên HDFS có được không?"*
**Lưu ĐƯỢC HOÀN TOÀN**, nhưng có **2 nguyên lý sống còn của HDFS với dữ liệu nén** mà bạn hiểu xong sẽ thấy cực kỳ sáng tỏ:

1. **Nguyên lý 1 — Tại sao KHÔNG chép thẳng 25.000 file `.html.gz` lẻ tẻ lên HDFS? (*Bài toán Small Files Problem kinh điển của HDFS*)**
   - Mỗi trang HTML nén `.html.gz` chỉ nặng tầm **80 KB – 150 KB**, trong khi HDFS được thiết kế cho các Block **128 MB** (lớn gấp ~1.000 lần!).
   - Nếu bạn quăng thẳng 25.000 file `.html.gz` lẻ vào HDFS:
     - `NameNode` phải gánh 25.000 mục quản lý trong RAM.
     - Khi Spark đọc thư mục đó, mỗi file nhỏ sinh ra **1 task riêng** → Spark phải khởi tạo và lập lịch **25.000 task tí hon**, thời gian quản lý task còn lâu hơn thời gian bóc HTML gấp nhiều lần!
   - **Cách giải quyết vừa giữ được nén, vừa đúng chuẩn HDFS:**
     - Ta đọc các file `daily.sqlite3`, giữ nguyên cột byte đã nén `raw_gzip` (không bung nén ra 25 GB trên đĩa!), gom hàng nghìn request lại đóng thành **vài file Parquet lớn (lớp Bronze)** rồi đặt lên HDFS (ví dụ `hdfs://master:9000/retail/bronze/...`).
     - Kết quả: Dữ liệu nằm trên HDFS **vẫn ở dạng nén gọn nhẹ (~2–3 GB)**, mà số file trên HDFS chỉ còn vài chục file lớn, NameNode nhẹ tênh!

2. **Nguyên lý 2 — File nén có cắt đôi cho 2 máy cùng đọc được không? (*Splittable vs. Non-splittable Compression*)**
   - Nếu bạn gom toàn bộ HTML nén thành **1 cục `.tar.gz` hoặc `.csv.gz` khổng lồ duy nhất (ví dụ 3 GB)** rồi đưa lên HDFS: thuật toán `gzip` nén móc xích từ đầu đến cuối file nên **không thể cắt từ giữa file để đọc (`non-splittable`)**. Hậu quả là dù bạn có 2 máy 16 nhân CPU, Spark vẫn buộc phải giao cả cục 3 GB đó cho **đúng 1 nhân CPU trên 1 máy** ngồi giải nén từ đầu tới cuối, máy kia ngồi không!
   - Ngược lại, khi ta đóng thành **file Parquet trên HDFS** (trong đó mỗi dòng chứa cục `raw_gzip` 100 KB của riêng trang web đó, và bản thân Parquet chia thành từng khúc *Row Group* độc lập): Spark **cắt chia hoàn toàn tự do (`splittable`)**! Máy 1 nhận một nửa số dòng tự bung nén trong RAM của Máy 1, Máy 2 nhận nửa còn lại tự bung nén trong RAM của Máy 2 — **chạy song song thật sự 100%**!

---

### Chặng 3 · Bóc tách dữ liệu từ HTML: Bản chất `HTMLParser` khác gì `lxml` + `XPath`?

Khi một trang HTML đã được giải nén ra chữ trong RAM, tại sao trang HTML lại khó đọc và hai công cụ này khác nhau từ gốc rễ thế nào?

#### 1. Trong 1 trang HTML bán điện thoại chứa những gì?
Một trang HTML thực tế có 3 chỗ có thể chứa giá:
- **Chỗ 1 — Thẻ `<script type="application/ld+json">` (JSON-LD):** Các web như CellphoneS, Hoàng Hà, Apple hay nhúng một đoạn dữ liệu chuẩn cho Google đọc (chứa tên máy, `offers.price`, `offers.availability`).
- **Chỗ 2 — Thẻ `<script>` của React/Next.js (`self.__next_f.push(...)` — gọi là RSC):** FPT Shop nhúng danh sách toàn bộ các biến thể `128GB / 256GB / 512GB` kèm giá từng màu vào chuỗi kịch bản này.
- **Chỗ 3 — Các thẻ giao diện mắt người nhìn thấy (`<div>`, `<span>` — gọi là DOM):** Chứa dòng chữ *"Sản phẩm ngừng kinh doanh"*, *"Hết hàng tạm thời"*, hoặc hộp giá bán chính và hộp *"Sản phẩm tương tự"* ở cuối trang.

#### 2. Bản chất `html.parser.HTMLParser` (Thư viện chuẩn đang dùng ở code cũ `silver_pilot/generic.py`)
- **Cơ chế:** **Đọc luồng sự kiện tuần tự từ trên xuống dưới (Event-driven)** — giống hệt đầu đọc băng cát-xét chạy một mạch từ dòng 1 đến dòng cuối cùng của văn bản HTML, **KHÔNG xây dựng sơ đồ cây của trang web**.
- Nó chỉ có 3 hàm tự kích hoạt khi chạy ngang qua thẻ:
  - `handle_starttag(tag, attrs)`: báo *"vừa gặp thẻ mở `<script>` hoặc `<div>`"*.
  - `handle_data(text)`: báo *"vừa gặp đoạn chữ bên trong"*.
  - `handle_endtag(tag)`: báo *"vừa gặp thẻ đóng `</script>`"*.
- **Điểm mạnh:** Có sẵn trong Python, tốn rất ít RAM vì đọc qua dòng nào là quên dòng đó luôn, không lưu cả trang thành cây. Nếu **chỉ** cần lấy nội dung thẻ `<script type="application/ld+json">` thì viết 15 dòng bật/tắt cờ `self.capture = True/False` là xong.
- **Điểm BẤT TIỆN chết người:** Vì **không dựng cây cha–con**, khi trang web thiếu JSON-LD (như 112 trang Hoàng Hà ngừng bán) và ta phải đọc chữ trong các thẻ `<div>` / `<span>`, `HTMLParser` bị "mù vị trí"! Khi nó gặp con số `4.990.000đ`, nó không biết thẻ `<span>` này nằm bên trong hộp `<div class="khung-mua-hang-chinh">` hay nằm bên trong hộp `<div class="san-pham-goi-y-cuoi-trang">`. Muốn biết, người lập trình phải tự viết hàng chục biến đếm tầng đóng/mở `div` bằng tay — chỉ cần website chèn thêm 1 thẻ `<div>` quảng cáo là đếm lệch tầng và bóc sai ngay!

#### 3. Bản chất `lxml.html` + `XPath` (Và đi kèm `json.loads`)
- **`lxml` là gì?** Là thư viện cài thêm của Python bọc ra ngoài thư viện **`libxml2` viết bằng ngôn ngữ C**.
  - Khi gọi hàm `tree = lxml.html.fromstring(html_str)`, code C phân tích toàn bộ trang HTML và **dựng thành một Cây Gia Phả (DOM Tree)** hoàn chỉnh trong RAM: rõ ràng thẻ nào là cha, thẻ nào là con, thẻ nào nằm trong vùng nào.
- **`XPath` là gì?** XPath **không phải** một thư viện riêng, mà là **ngôn ngữ viết đường dẫn truy vấn trên cây** (được biên dịch bằng hàm `lxml.etree.XPath("...")`). Nó cho phép chỉ định chính xác vùng cần lấy:
  - Lấy mọi đoạn JSON-LD: `//script[@type="application/ld+json"]/text()`
  - Lấy ảnh đại diện: `//meta[@property="og:image"]/@content`
  - **Khoanh cứng vùng bán hàng chính (không bao giờ nhặt nhầm giá ở vùng gợi ý cuối trang):**
    `//div[contains(@class, "product-center")]//strong[contains(@class, "price")]/text()`
- **Đừng nhầm vai trò của `json`:** XPath chỉ rút được **chuỗi chữ** nằm trong thẻ `<script>`. Muốn đọc được con số `offers["price"]` bên trong chuỗi JSON đó, Python vẫn phải gọi hàm `json.loads(chuoi_json)` (hoặc `json.JSONDecoder().raw_decode(...)` với dữ liệu RSC của FPT) để biến chuỗi chữ thành `dict/list`, rồi dùng `decimal.Decimal(str(gia))` để giữ số tiền chính xác tuyệt đối (không dùng `float` vì số thực nhị phân cộng trừ tiền dễ lẻ `19990000.000000004`).
- **Đánh đổi (Trade-off) bạn cần nhớ để trả lời cô:**
  - `lxml + XPath` khoanh vùng DOM cực chuẩn, viết luật rõ ràng và chạy bằng nhân C rất nhanh; **đổi lại** dựng cả cây HTML trong RAM sẽ tốn RAM hơn `HTMLParser`. Vì vậy khi chạy song song trên Spark, ta phải xử lý cuốn chiếu từng trang (`yield` xong giải phóng cây ngay), không dựng 1.000 cây cùng lúc!

---

### Chặng 4 · Xử lý song song trên 2 máy bằng `PySpark`: Bên trong PySpark có những mô-đun nào, dùng cái nào, làm gì?

`PySpark` không phải một hàm đơn lẻ, mà là giao diện Python của **Apache Spark** gồm nhiều thư viện con bên trong. Dưới đây là bản đồ rõ ràng để cô hỏi tới mô-đun nào trong Spark bạn cũng phân biệt được ngay:

| Mô-đun bên trong PySpark | Class / Hàm tiêu biểu | Bản chất nó làm gì? | Đồ án của ta có dùng không & dùng ở bước nào? |
|---|---|---|---|
| **1. Spark Core (`RDD`)** | `SparkContext`, `df.rdd.mapPartitions(fn)` | Tầng nền tảng nhất: chia danh sách dữ liệu thành nhiều mảnh (`Partition`), gửi xuống các máy `Worker` (Máy 1 và Máy 2) để chạy **hàm Python tự viết** song song. | **CÓ — Dùng ở bước Bronze → Silver (Bóc tách HTML).** Mỗi partition trên Máy 1 và Máy 2 khởi tạo bộ XPath 1 lần, lặp qua từng dòng trong mảnh của mình, gọi `gzip.decompress` → kiểm `sha256` → `lxml` bóc ra các dòng giá rồi trả về. |
| **2. Spark SQL & DataFrame (`pyspark.sql`)** | `SparkSession`, `DataFrame`, `functions as F`, `Window`, `spark.read.parquet`, `df.write.parquet` | Tầng xử lý **bảng có cấu trúc cột** chạy trên nhân tối ưu JVM (**Catalyst Optimizer**): tự biết chỉ đọc đúng cột cần thiết trên file Parquet và đẩy điều kiện lọc xuống sớm nhất. | **CÓ — Trụ cột chính ở bước Silver → Gold & Phân tích.** Dùng để:<br>• Đối chiếu `LEFT ANTI JOIN` với bảng nhật ký `manifest` để **chỉ xử lý những trang HTML mới** (Incremental, không bóc lại ngày cũ!).<br>• Dùng hàm cửa sổ `Window.partitionBy("offer_id", "business_date").orderBy(F.col("observed_at_utc").desc())` để chốt **1 mức giá đại diện mới nhất cuối ngày** (`daily_price`).<br>• Lọc mặt hàng **còn hàng (`IN_STOCK`)**, tìm `F.min("price_amount")` để chỉ ra **cửa hàng rẻ nhất** cho từng máy/cấu hình.<br>• Tính thống kê chuỗi ngày (`min`, `max`, `avg`, `stddev`) để phát hiện khuyến mãi thật/ảo. |
| **3. Spark MLlib (`pyspark.ml`)** | `VectorAssembler`, `StandardScaler`, `KMeans` hoặc `LinearRegression` | Thư viện **Học máy (Machine Learning) phân tán** chạy trực tiếp trên Spark DataFrame. | **TÙY CHỌN GỌN NHẸ (1 mô hình nhỏ dễ giải thích để ăn điểm Slide 5 của cô).** Ví dụ dùng `KMeans` gom các mẫu điện thoại thành 3 cụm hành vi giá (*Giữ giá ổn định* / *Trượt giá đều* / *Biến động thất thường*), hoặc `LinearRegression` tính tốc độ giảm giá mỗi tuần. Không dùng mô hình hộp đen phức tạp! |
| **4. Spark Streaming (`pyspark.sql.streaming`)** | `readStream`, `writeStream` (đi với Kafka/Flume trên Slide 2) | Xử lý dòng sự kiện bắn về liên tục từng giây (log cảm biến, giao dịch thẻ). | **KHÔNG DÙNG.** *Lý do bảo vệ rất chắc trước cô:* Giá điện thoại trên website bán lẻ thu thập theo đợt trong ngày (không bắn từng mili-giây và không được spam website người ta), nên xử lý theo **Incremental Batch (lô tăng dần hằng ngày)** là đúng bản chất kỹ thuật nhất. |
| **5. GraphX / GraphFrames** | Đồ thị đỉnh–cạnh | Phân tích mạng xã hội, đường đi đồ thị. | **KHÔNG DÙNG** (không thuộc bài toán lịch sử giá). |

*(Lưu ý về **Delta Lake / `delta-spark`**: Trong báo cáo cũ nhóm từng thử `delta-spark` để so với `Parquet thuần + bảng manifest` khi cập nhật/sửa dữ liệu ngày cũ trên Spark. Bản chất Delta Lake vẫn lưu dữ liệu bằng chính file **Parquet** trên HDFS, chỉ đính kèm thêm thư mục nhật ký `_delta_log` để ghi nhận phiên bản bảng. Khi chốt bước 4, bạn hoàn toàn có thể chọn: hoặc giữ hệ thống thật gọn bằng **HDFS + Spark + Parquet có manifest**, hoặc chạy thêm 1 phép đo nhỏ với `delta-spark` để có bảng số liệu so sánh).*

#### Chạy 2 máy với HDFS + Spark Standalone hoạt động ra sao để không gặp lỗi?
Chỉ cần cài cùng bộ **Java (JDK 17) + Hadoop HDFS + Spark (chế độ Standalone có sẵn) + Python (cùng phiên bản, ví dụ 3.12) + `lxml`** trên 2 máy nối chung mạng LAN (hoặc Tailscale nếu khác Wi-Fi):
- **Máy 1 (Master + Worker 1):** Chạy `HDFS NameNode` + `HDFS DataNode 1` + `Spark Master` + `Spark Worker 1`.
- **Máy 2 (Worker 2):** Chạy `HDFS DataNode 2` + `Spark Worker 2` nối vào địa chỉ IP của Máy 1.
- Khi bấm chạy job PySpark: bạn mở trình duyệt vào cổng Web UI của HDFS (`:9870`) sẽ thấy rõ các block dữ liệu nằm trên cả 2 máy, và mở Web UI của Spark (`:8080` / `:4040`) sẽ thấy rõ **nửa số task chạy trên Máy 1, nửa số task chạy trên Máy 2** — bằng chứng trực quan tuyệt đối khi chiếu cho cô xem!

---

### Chặng 5 · Truy vấn, "Khai phá tri thức" & Hiển thị lên Web: Dùng gì cho ĐƠN GIẢN mà TRÚNG YÊU CẦU?

#### 1. "Khai phá tri thức" (Data Analysis) trong đồ án này cụ thể làm gì để KHÔNG phức tạp mà vẫn hay?
Bám đúng 4 gạch đầu dòng trong slide `Yêu cầu.pdf` của cô (*Dashboard tổng quan + Trend analysis + Detect unusual events + Giải quyết vấn đề thực tế của người mua*), ta chỉ làm **3 phép phân tích cực kỳ rõ nghĩa** ngay từ bảng Gold mà Spark đã tính:

1. **Xếp hạng "Cửa hàng rẻ nhất mua được thật" theo đúng cấu hình:**
   - Tự động loại bỏ giá hết hàng (`OutOfStock`), giá sản phẩm gợi ý, giá `0đ`, và tách riêng giá thu cũ đổi mới/trả góp để trả lời chính xác: *"Cùng bản 256GB, hôm nay mua thẳng ở đâu rẻ nhất và chênh với cửa hàng đắt nhất bao nhiêu %?"*
2. **Phát hiện "Giảm giá thật vs. Khuyến mãi ảo / Điểm rơi bất thường" (*Detect unusual events*):**
   - Với mỗi cấu hình tại mỗi cửa hàng, Spark tính sẵn trên cửa sổ lịch sử (ví dụ 30–45 ngày): giá trung bình $\mu$, giá thấp nhất, giá cao nhất và độ lệch chuẩn $\sigma$.
   - Khi giá hôm nay $P_t$ thấp hơn mức trung bình lịch sử vượt ngưỡng (ví dụ giảm $> 2\sigma$ hoặc chạm đáy mới thấp hơn trung bình $\ge 8\%$), hệ thống gắn nhãn **"Giảm sâu bất thường / Đáy giá thật"**; ngược lại nếu cửa hàng ghi khuyến mãi nhưng $P_t \approx \mu$ suốt 30 ngày qua thì hiển thị rõ **"Bằng mức giá thường ngày"**. *(Công thức thống kê trong sáng 100%, không ai bắt bẻ được!).*
3. **Tổng quan Xu hướng thị trường (*Trend analysis & Overview Charts*):**
   - Một khu vực tổng quan trên Dashboard vẽ: (a) Khối lượng dữ liệu thu thập & tỷ lệ trang hợp lệ/hết hàng/ngừng bán theo chuỗi cửa hàng (chứng minh 3V và chất lượng dữ liệu); (b) Đường xu hướng biến động giá trung bình theo thương hiệu/thị trường qua 45+ ngày; (c) *(Tùy chọn nếu muốn có MLlib)* Biểu đồ phân nhóm 3 cụm sản phẩm theo độ biến động giá bằng `pyspark.ml.clustering.KMeans`.

#### 2. Khi người xem mở Web bấm tìm kiếm, dùng thư viện gì để truy vấn và hiển thị?
- **Vì sao không bắt Spark quét lại HDFS mỗi lần người dùng gõ tìm 1 chiếc điện thoại trên web?**
  - Spark sinh ra để xử lý lô dữ liệu lớn hàng chục GB (mỗi lần phát lệnh phân tán tốn thời gian lập lịch task). Người xem web bấm chuột cần kết quả hiện ra trong **vài chục mili-giây**.
- **Giải pháp chuẩn mô hình Batch + Serving Layer trên Slide 2 của cô:**
  1. Cụm **Spark + HDFS (2 máy)** chạy xong sẽ xuất ra bộ bảng kết quả sạch, rất gọn (**Gold Parquet** — chỉ còn vài MB bảng giá sạch theo ngày, đã gắn sẵn nơi rẻ nhất, thống kê, cờ giảm giá thật/ảo và mã truy vết về trang HTML gốc).
  2. Lớp Web dùng đúng **2 thư viện Python rất nhẹ** (đã có sẵn code khung trong `code/phase1_dashboard/app.py`):
     - **`duckdb`** (`duckdb.connect(..., read_only=True)`, `connection.execute("SELECT ... FROM read_parquet(...)", params)`): Là thư viện CSDL phân tích SQL nhúng chạy ngay trong Python, đọc trực tiếp file Parquet kết quả Gold và chạy câu lệnh SQL lọc/sắp xếp giá rẻ nhất trong vài mili-giây, không cần cài thêm server MySQL/PostgreSQL/Elasticsearch cồng kềnh. *(Ta cũng có thể chạy cùng câu lệnh SQL đó trên `Spark SQL` để có bảng số đo so sánh độ trễ Batch Engine vs. Serving Engine trình cô!).*
     - **`fastapi`** (`@app.get(...)`, `Jinja2Templates`): Thư viện web gọn nhẹ của Python nhận yêu cầu từ trình duyệt (ví dụ `?q=iphone+15&storage=256GB`), gọi câu SQL của `duckdb`, rồi trả trang HTML biểu đồ cho người xem.

---

## Phần 3 · Danh sách các vấn đề cần làm rõ & chốt dần từng bước

Bạn cứ đọc kỹ Phần 1 và Phần 2 ở trên. Khi nào thấy chỗ nào chưa thông, bạn hỏi sâu thêm chỗ đó; khi đã thông rồi, ta sẽ **chốt lần lượt từng bước một theo danh sách dưới đây** (chốt xong bước nào mới viết/sửa đúng bước đó, tuyệt đối không nhảy cóc):

- [ ] **Bước 1 — Chốt Kiến trúc vật lý 2 máy & HDFS:**
  - *Cần làm rõ:* Cấu hình Máy 1 và Máy 2 của bạn (hệ điều hành Mac/Windows/Linux, RAM, kết nối chung Wi-Fi/LAN như thế nào); cách cài **HDFS (1 NameNode + 2 DataNode)** và **Spark Standalone (1 Master + 2 Worker)** sao cho gọn nhất; kiểm tra thử chép 1 file Parquet lên HDFS và đọc từ cả 2 máy.
- [ ] **Bước 2 — Chốt Đóng gói dữ liệu cào vào lớp Bronze trên HDFS (Giải bài toán file nén & Small Files):**
  - *Cần làm rõ:* Xem kỹ bảng `requests` trong `daily.sqlite3` hiện có những cột gì; viết/duyệt đoạn script nhỏ dùng `sqlite3` + `pyarrow` gom các trang HTML nén (`raw_gzip` + `raw_sha256` + metadata) thành các file **Bronze Parquet** đẩy lên HDFS mà không làm mất/hỏng dữ liệu gốc.
- [ ] **Bước 3 — Chốt Bộ bóc tách HTML (`HTMLParser` vs `lxml + XPath`) trên dữ liệu thật:**
  - *Cần làm rõ:* Lấy thử 3 trang HTML thật trong kho (1 trang CellphoneS hết hàng, 1 trang Hoàng Hà ngừng kinh doanh còn giá gợi ý, 1 trang FPT nhiều dung lượng GB), chạy tận mắt cho bạn xem `HTMLParser` lấy ra cái gì và `lxml + XPath` khoanh vùng lấy ra cái gì, đo tốc độ/RAM (`EXP-01`) rồi chốt quy tắc bóc tách.
- [ ] **Bước 4 — Chốt Quy tắc bảng Gold & Xử lý song song / tăng dần trên PySpark 2 máy:**
  - *Cần làm rõ:* Chốt cách nối cùng 1 mặt hàng/cấu hình để tìm **cửa hàng rẻ nhất còn hàng**; chốt cách dùng `Spark Core (mapPartitions)` + `Spark SQL (Window, LEFT ANTI JOIN manifest)` để khi có ngày cào mới chỉ xử lý phần mới, không làm lại toàn bộ 45 ngày cũ; đo tốc độ 1 máy vs 2 máy (`EXP-03`), và quyết định dùng **Parquet + Manifest** thuần hay so thêm với **Delta Lake** (`EXP-02`).
- [ ] **Bước 5 — Chốt Phép phân tích "Khai phá thông tin" vừa sức:**
  - *Cần làm rõ:* Chốt công thức thống kê phát hiện **"Giảm giá thật vs. Giá thường ngày"** + xu hướng trượt giá theo hãng, và chốt xem có thêm 1 mô hình `KMeans` / `LinearRegression` nhỏ của `pyspark.ml` cho tròn yêu cầu khuyến khích ML ở Slide 5 của cô hay giữ thuần thống kê SQL.
- [ ] **Bước 6 — Chốt Truy vấn Serving (`DuckDB` / `Spark SQL`) & Giao diện Dashboard 2 phần:**
  - *Cần làm rõ:* Duyệt từng câu lệnh SQL lấy tổng quan thị trường + tìm cửa hàng rẻ nhất + vẽ biểu đồ lịch sử giá trên `FastAPI`, đảm bảo bấm vào bất kỳ điểm giá nào cũng truy ngược được về trang HTML gốc để cô kiểm tra tại buổi bảo vệ.
