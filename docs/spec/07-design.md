# 07 — Thiết kế kỹ thuật dự kiến

**Trạng thái:** bản đặc tả để review trước khi code. Các công cụ và kiến trúc dưới đây là phương án cần kiểm chứng, chưa phải kết luận benchmark hay kiến trúc cuối cùng.

## 1. Mục tiêu và ranh giới

Thiết kế phục vụ ba nghiệp vụ đã thống nhất: duyệt điện thoại theo ngày, xem giá theo cấu hình/cửa hàng và xem lịch sử giá. Pipeline phải giữ được bằng chứng từ kết quả hiển thị về đúng request và HTML gốc.

Phạm vi trước mắt gồm điện thoại tại Việt Nam, Mỹ và Hàn Quốc. Mỗi thị trường giữ nguyên đơn vị tiền tệ. Việc quy đổi tỷ giá, thuế và chi phí nhập khẩu nằm ngoài phạm vi.

Các nguyên tắc bắt buộc:

- Raw SQLite và HTML gzip hiện có là bằng chứng, chỉ đọc trong pipeline.
- Khóa request logic tối thiểu là `(source, market, request_id)`; `raw_sha256` xác nhận nội dung body.
- Mỗi output ghi `parser_version`, phiên bản schema, run và lineage.
- Ngày phục vụ nghiệp vụ được đề xuất tính theo `Asia/Ho_Chi_Minh`; timestamp gốc vẫn giữ UTC. Quy tắc này cần được duyệt vì nguồn Mỹ và Hàn Quốc có múi giờ riêng.
- Chạy lại cùng input và cùng phiên bản phải cho kết quả nghiệp vụ tương đương, không tạo quan sát trùng.

## 2. Luồng dữ liệu logic

```text
SQLite daily + HTML gzip
        │ snapshot/manifest, kiểm tra raw_sha256
        ▼
Bronze request có lineage
        │ giải nén và bóc tách HTML
        ▼
Silver product / variant / offer / observation / issue
        │ quy tắc định danh và chọn giá trong ngày
        ▼
Gold product / variant / daily_price / product_image
        │ publish phiên bản đã kiểm chứng
        ▼
Serving → API → danh sách sản phẩm / chi tiết / biểu đồ
```

Bronze, Silver và Gold là ranh giới hợp đồng dữ liệu. Chúng không tự bảo đảm dữ liệu đúng. Mỗi lần chuyển lớp phải có validation và manifest.

## 3. Thiết kế parser HTML

### 3.1 Vai trò của lxml, XPath và JSON

`lxml.html` chuyển chuỗi HTML thành cây phần tử. XPath là ngôn ngữ chọn node hoặc thuộc tính trong cây đó. JSON-LD đã tồn tại dưới dạng chuỗi trong thẻ `script`; XPath chỉ lấy chuỗi script, sau đó `json.loads()` mới giải mã chuỗi thành object.

```text
HTML bytes → lxml.html.fromstring() → cây HTML
                                      ├─ XPath → text/attribute trong DOM
                                      └─ XPath → chuỗi JSON-LD → json.loads()
```

Ví dụ minh họa, chưa phải implementation đã duyệt:

```python
import json
from lxml import etree, html

JSON_LD = etree.XPath(
    '//script[translate(normalize-space(@type), '
    '"ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")='
    '"application/ld+json"]/text()'
)

def extract_jsonld(raw_html: bytes) -> tuple[list, list]:
    tree = html.fromstring(raw_html.decode("utf-8", errors="replace"))
    documents, issues = [], []
    for index, text in enumerate(JSON_LD(tree)):
        try:
            documents.append(json.loads(text))
        except json.JSONDecodeError as exc:
            issues.append((index, exc.msg))
    return documents, issues
```

### 3.2 Tại sao thử lxml + XPath

- Có thể xác định rõ vùng sản phẩm chính, tránh lấy giá của sản phẩm gợi ý.
- XPath biên dịch một lần có thể dùng lại cho nhiều HTML trong cùng worker.
- Cây HTML hỗ trợ lấy JSON-LD, metadata ảnh và DOM theo cùng một lần parse.
- Dễ lưu locator làm bằng chứng và viết fixture cho từng cấu trúc website.

Các phương án đối chứng:

| Phương án | Giá trị đối chứng | Giới hạn cần đo |
|---|---|---|
| `html.parser.HTMLParser` hiện tại | Không thêm dependency, hành vi baseline đã có test | Nhiều state thủ công, selector phức tạp khó đọc |
| Regex lấy script | Nhẹ cho mẫu rất ổn định | Có thể sai khi HTML/attribute thay đổi hoặc script phức tạp |
| BeautifulSoup | API dễ đọc | Cần chọn backend và đo thêm object/memory overhead |
| Selectolax | Có tiềm năng throughput tốt | Dependency mới, cần chứng minh tương thích dữ liệu thật |

Không chọn lxml chỉ dựa trên cảm nhận tốc độ. `EXP-01` trong tài liệu thực nghiệm phải kiểm tra cả tính đúng, coverage, bộ nhớ và khả năng bảo trì.

### 3.3 Trình tự trích xuất đề xuất

1. Xác minh gzip và `raw_sha256`.
2. Tạo cây HTML một lần.
3. Lấy JSON-LD để thu product, offer, giá, tiền tệ, tình trạng và ảnh.
4. Lấy RSC ở FPT để liên kết SKU, cấu hình và giá từng phiên bản.
5. Dùng XPath theo nguồn để lấy trạng thái hoặc dữ liệu DOM còn thiếu trong đúng vùng sản phẩm chính.
6. Giữ bằng chứng từng trường gồm locator, extraction method và raw value.
7. Đối chiếu JSON-LD, RSC và DOM. Mâu thuẫn được ghi thành `issue`, không tự chọn giá thấp nhất.

Ví dụ interface parser dự kiến:

```python
def parse_request(raw_html: bytes, context: dict) -> dict:
    tree = parse_html(raw_html)
    return {
        "jsonld": extract_jsonld(tree),
        "rsc": extract_rsc(tree, context["source"]),
        "dom": extract_source_dom(tree, context["source"]),
        "issues": [],
    }
```

Parser hoàn chỉnh phải bắt lỗi trên từng request. Một HTML lỗi không được làm thất bại cả partition.

### 3.4 Ảnh sản phẩm

Silver lưu URL ảnh cùng nguồn bằng chứng từ JSON-LD hoặc `og:image`. Gold chọn một ảnh đại diện cho `product` và có thể gắn ảnh theo `variant` khi bằng chứng đủ rõ. Bản đầu chưa bắt buộc tải binary ảnh. Nếu tải ảnh sau này, cần hợp đồng riêng cho hash, bản quyền sử dụng, deduplication và retention.

## 4. Mô hình dữ liệu phục vụ thiết kế

| Bảng | Grain | Khóa/quan hệ chính |
|---|---|---|
| `product` | Một model nội bộ đã được xác minh | `product_id` |
| `variant` | Một cấu hình của model | `variant_id`, FK `product_id` |
| `offer` | Một cấu hình được một nguồn/cửa hàng chào bán dưới điều kiện cụ thể | `offer_id`, FK `variant_id` |
| `observation` | Một giá hoặc trạng thái quan sát tại một request, locator và thời điểm | `observation_id`, FK `offer_id`, lineage về request |
| `daily_price` | Một offer trong một ngày nghiệp vụ | `(offer_id, business_date)`, xét trạng thái mới nhất trước khi lọc giá |
| `product_image` | Một URL/hash ảnh gắn product hoặc variant | `image_id`, nguồn và bằng chứng |
| `source_map` | Mapping ID nguồn sang ID nội bộ đã duyệt | source key, entity type, status, evidence |
| `issue` | Một lỗi/chất lượng ở request hoặc entity | `issue_id`, loại, severity, lineage |

`observation_id` phải ổn định theo namespace, `(source, market, request_id)`, locator, loại giá hoặc trạng thái và parser version. Hai giá bằng nhau tại hai ngày vẫn là hai observation. `product_id` không được tạo chỉ từ tên tương tự giữa các nguồn.

## 5. Xử lý full, incremental và replay

Ở bước trích xuất, manifest quyết định phạm vi cần chạy theo `(source, market, request_id, raw_sha256, parser_version)`.

- Dữ liệu mới có request chưa thành công ở phiên bản parser hiện tại sẽ được parse.
- Cùng request, hash và parser version đã thành công sẽ được bỏ qua khi incremental.
- Hash thay đổi trên cùng khóa request phải cách ly theo DQ-02. Chỉ chạy lại sau khi xác minh. Khi đổi parser, xác định phạm vi chịu ảnh hưởng theo nguồn và phiên bản.
- Sửa quy tắc Gold có thể tái tạo Gold từ Silver mà không đọc HTML nếu Silver đã có đủ trường.
- Sửa extraction cần replay đúng source/ngày hoặc request bị ảnh hưởng từ raw.

Ví dụ Spark SQL trên hai view ứng viên và manifest của bước parse đã xác minh đầu ra. View manifest tách input_ref, version_set và state thành các cột bên dưới. Loại riêng trường hợp thiếu hash hoặc hash xung đột trước khi chạy.

```sql
SELECT r.*
FROM bronze_request r
LEFT ANTI JOIN processing_manifest p
  ON r.source = p.source
 AND r.market = p.market
 AND r.request_id = p.request_id
 AND r.raw_sha256 = p.raw_sha256
 AND p.parser_version = :parser_version
 AND p.status = 'SUCCESS'
```

Phần parser có thể thử `mapPartitions()` để khởi tạo XPath một lần trên mỗi partition. Số partition, worker và batch size phải được đo. Không mặc định càng nhiều task càng nhanh.

## 6. Hai kiến trúc cần so sánh

### A — Spark + Parquet

- Ghi dataset theo run/partition, chẳng hạn `source` và `business_date`.
- Manifest quản lý input, output, version và trạng thái publish.
- Incremental append phân vùng mới; sửa dữ liệu ghi lại phân vùng bị ảnh hưởng rồi publish snapshot mới.
- Serving đọc một snapshot được kiểm chứng. DuckDB là một read-model ứng viên, chưa được chọn làm đích mặc định.

Ưu điểm dự kiến là đơn giản, gần code hiện có và dễ đọc bằng nhiều engine. Trách nhiệm tự xây gồm idempotency, schema validation, snapshot, publish nguyên tử ở mức phù hợp và rollback.

### B — Spark + Delta Lake

- Dữ liệu vật lý vẫn ở file cột, kèm transaction log của bảng.
- Có thể thử `MERGE` để insert/update theo khóa đã duyệt, kiểm soát schema và đọc version bảng.
- Incremental vẫn cần manifest và impact analysis. Delta không tự biết parser hay business rule nào thay đổi.
- `time travel` hỗ trợ kiểm tra phiên bản còn được giữ, không thay thế bảng observation hay backup.

Ưu điểm cần kiểm chứng là quản lý cập nhật/replay và publish bảng. Chi phí cần đo gồm dependency/runtime, transaction log, small files, thời gian MERGE, storage và cách xuất serving snapshot.

Ví dụ `MERGE` chỉ cho lô thêm mới đã duy nhất theo khóa. Nếu đổi parser, phải thay cả tập quan sát của request liên quan, kể cả dòng biến mất theo [DC-07](05-data-contracts.md).

```sql
MERGE INTO observation AS target
USING parsed_observation AS incoming
ON target.observation_id = incoming.observation_id
WHEN NOT MATCHED THEN INSERT *
```

Hai phương án phải dùng cùng input snapshot, parser, business rules và output contract. Kết luận chỉ được đưa ra sau `EXP-02` và `EXP-03`.

## 7. Publish, phục hồi và serving

Một run xây output ở vị trí mới, chạy kiểm tra schema, khóa, lineage, counts và đối chiếu nghiệp vụ. Chỉ run đạt kiểm tra mới được cập nhật con trỏ serving. Run lỗi giữ artifact và trạng thái để điều tra; serving tiếp tục đọc phiên bản trước.

Phục hồi phải thử tối thiểu các tình huống: lỗi giữa parse, lỗi giữa ghi output, chạy lại cùng batch, late data và rollback serving. Mọi cơ chế phụ thuộc filesystem hoặc storage cụ thể phải được xác minh trong môi trường thực nghiệm.

## 8. Quyết định còn mở trước khi code

- Duyệt timezone nghiệp vụ cho ba thị trường.
- Chốt Data Contract chi tiết và quy tắc canonical product/variant.
- Chọn cách đưa raw SQLite vào Spark mà không nhân bản quá mức.
- Chọn partition strategy dựa trên thống kê file/row thực tế.
- Chốt serving engine sau khi có query workload và benchmark.
- Chốt Parquet hoặc Delta sau các thực nghiệm, không dựa trên tính năng được quảng bá.


## 9. Ví dụ để duyệt trước khi viết chương trình

Các đoạn sau minh họa giao diện, chưa phải lệnh chạy dự án. Cần duyệt lựa chọn, dữ liệu mẫu, đầu ra và cách báo lỗi trước khi triển khai từng phần.

**Đọc dữ liệu.** SQLite cho phép đọc theo lô, giữ nguyên HTML gzip đã thu. So với xuất Bronze Parquet trước khi đưa vào Spark, đọc trực tiếp giảm bản sao nhưng mỗi worker phải truy cập được file và tải giữa nguồn dễ lệch. Đề xuất thử cùng cơ chế nạp cho A/B, đo riêng chi phí nếu có xuất trung gian.

```python
with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
    cursor = db.execute("SELECT request_id, raw_gzip, raw_sha256 FROM requests")
    while batch := cursor.fetchmany(25):
        inspect_batch(batch)  # kiểm tra trạng thái, gzip và hash từng request
```

**Lấy bằng chứng.** Với HONOR 400, JSON-LD có thể cho chuỗi “11490000” trong offers.price. Trạng thái OutOfStock phải đi kèm giá đó. Ở FPT, script chứa dữ liệu React có thể bao gồm nhiều SKU. Đọc cấu trúc nhúng bằng bộ giải mã JSON, tránh thực thi JavaScript của website. Đối chiếu SKU với offer trước khi gắn giá. Nếu cần DOM, giới hạn trong phần bán của sản phẩm chính đã xác minh theo website.

```python
image_urls = tree.xpath('//meta[@property="og:image"]/@content')
for script in tree.xpath('//script[contains(., "self.__next_f.push(")]'):
    fragment = script.text.split("self.__next_f.push(", 1)[1]
    payload, consumed = json.JSONDecoder().raw_decode(fragment.lstrip())
    # Ví dụ chỉ đọc phần tử đầu. Bản đầy đủ duyệt mọi lần push, giữ vị trí và lỗi.
```

**Chia việc.** Spark được dùng để thử thay đổi số tác vụ trên cùng dữ liệu. So với vòng lặp một tiến trình, chi phí khởi động JVM, truyền dữ liệu và phân phối lại có thể lớn hơn thời gian tiết kiệm. Đọc tuần tự trong từng partition, không kéo toàn bộ HTML về driver.

```python
def parse_partition(rows):
    selectors = compile_selectors()
    for row in rows:
        yield from parse_or_issue(row, selectors)

nodes = spark.createDataFrame(requests.rdd.mapPartitions(parse_partition), schema)
```

**Ghi phân vùng Parquet.** Khi sửa ngày cũ cần dựng đủ dữ liệu của phần thay thế. Ghi vào thư mục mới rồi tham chiếu cả file cũ không đổi và file mới trong manifest. Cách này tránh xóa nhầm các ngày khác. Đo số file nhỏ trước khi chốt khóa phân vùng.

```python
(rebuilt_partitions.write.mode("errorifexists")
    .partitionBy("source", "business_date").parquet(staging_path))
```

**Chọn giá ngày.** Áp dụng sau xử lý xung đột cùng thời điểm. Cửa sổ SQL giữ liên kết với dòng gốc, trong khi chỉ lấy MAX(price_amount) có thể chọn nhầm mức cao nhất buổi sáng. Tính business_date trước truy vấn theo BR-09, lọc còn hàng ở bước sau.

```sql
SELECT * FROM (
  SELECT o.*, ROW_NUMBER() OVER (
    PARTITION BY offer_id, business_date
    ORDER BY observed_at_utc DESC, observation_id
  ) AS rn
  FROM resolved_observation o
) ranked WHERE rn = 1
```

**Phục vụ.** Có thể dùng DuckDB đọc snapshot Parquet đã công bố cho cả hai nhánh để giữ Q-01…06 cố định. Phương án truy vấn trực tiếp Spark cần đo riêng với cùng bộ lọc. Tách thời gian xuất snapshot khỏi thời gian truy vấn, kiểm tra độ mới khi cập nhật. Ví dụ Q-05 dưới đây chỉ lấy các dòng đã có, phần trả lời còn cần lịch ngày thiếu.

```sql
SELECT business_date, price_amount, availability, observation_id
FROM daily_price
WHERE offer_id = ? AND business_date BETWEEN ? AND ?
ORDER BY business_date
```

## 10. D15 · Xử lý phân tán và lưu trữ phân tán

**Đã duyệt bổ sung phạm vi nghiên cứu.** Chưa chọn kho lưu trữ, thuê máy hay cấu hình cluster. Ba quyết định độc lập cần được đánh giá lần lượt.

| Câu hỏi | Thành phần chịu trách nhiệm | Ví dụ dự kiến |
|---|---|---|
| Máy nào xử lý từng phần dữ liệu? | Spark phân lịch task theo partition cho executor | Một máy local hoặc nhiều worker trên các máy khác nhau |
| Sau khi dừng Spark, ứng dụng khác đọc lại từ đâu? | Hệ thống lưu file hoặc đối tượng | File local, kho dùng chung, S3 Standard hoặc cụm Ceph |
| Ai quản lý phiên bản dữ liệu của bảng? | Quy trình ghi và quản lý bảng | Parquet kèm manifest tự quản lý hoặc Delta Lake với nhật ký giao dịch |

### Spark giữ được dữ liệu gì?

Spark có thể giữ các partition được cache trên RAM hoặc ổ đĩa của nhiều executor. Khi một phần bị mất, Spark có thể tính lại nếu vẫn còn dữ liệu nguồn và chuỗi phép biến đổi. File trung gian khi phân phối lại dữ liệu cũng phục vụ ứng dụng đang chạy. Không dựa vào các bản này để giữ lịch sử giá qua các lần chạy. Muốn ứng dụng ngày mai đọc độc lập, cần ghi ra một kho bền vững và lưu phiên bản đã công bố. Xem [Spark RDD Persistence](https://spark.apache.org/docs/latest/rdd-programming-guide.html#rdd-persistence) và [Spark Cluster Overview](https://spark.apache.org/docs/latest/cluster-overview.html).

Ví dụ minh họa riêng cho nhánh Parquet, chưa chạy. Biến df đại diện cho các dòng đã qua kiểm tra. Cùng một lệnh ghi có thể nhắm đến các kho khác nhau. URL dưới đây chỉ là mẫu, cần duyệt quyền, phiên bản connector và cơ chế công bố trước khi thử.

```python
from pyspark import StorageLevel

cached = df.persist(StorageLevel.MEMORY_AND_DISK)
cached.count()  # kích hoạt tính toán, ví dụ khi cần dùng lại trong cùng ứng dụng
target = "s3a://example-bucket/retail/staging/run-001/daily_price"
cached.write.mode("errorifexists").parquet(target)
cached.unpersist()
# Trong một ứng dụng Spark khác có quyền đọc
restored = spark.read.parquet(target)
```

S3A là bộ kết nối Spark sử dụng qua thư viện Hadoop để giao tiếp với S3. Không cần dựng HDFS chỉ để dùng bộ kết nối này. Không mặc định mọi kho tương thích S3 có cùng hành vi khi ghi đồng thời hoặc đổi tên. Xác minh ghi, đọc lại và phục hồi với đúng phiên bản phần mềm. [Tài liệu tích hợp cloud của Spark](https://spark.apache.org/docs/latest/cloud-integration.html).

### Chọn nơi lưu theo mục đích

- **Local** làm mốc chi phí và tốc độ trên một máy. Một đường dẫn local trên driver không tự xuất hiện ở worker khác.
- **Thư mục mạng NFS** phù hợp để thử nhiều worker cùng đọc. Nếu chỉ có một máy chủ lưu file, vẫn có điểm lỗi tập trung.
- **Amazon S3 Standard** là ứng viên khi được dùng cloud. Dữ liệu được phân bố trên nhiều vùng sẵn sàng do nhà cung cấp quản lý. Phải ghi chi phí lưu, truy cập và truyền dữ liệu. Nhóm không tự kiểm thử được lỗi ổ đĩa nội bộ của dịch vụ. [AWS về độ bền dữ liệu](https://docs.aws.amazon.com/AmazonS3/latest/userguide/DataDurability.html).
- **Ceph với Object Gateway** là ứng viên nếu nhóm muốn tự phân bố dữ liệu trên nhiều máy và quan sát hành vi khi một máy lưu trữ mất kết nối. Đổi lại phải cấu hình cụm, dự phòng và giám sát. [Ceph Object Gateway](https://docs.ceph.com/en/latest/radosgw/).
- **HDFS** là phương án tham khảo khi muốn nghiên cứu block và tính cục bộ của dữ liệu, hoặc đã có cụm Hadoop. Chưa có yêu cầu buộc dự án vận hành thêm NameNode và DataNode. [Kiến trúc HDFS](https://hadoop.apache.org/docs/current/hadoop-project-dist/hadoop-hdfs/HdfsDesign.html).

**Áp dụng cho kho hiện tại.** Giữ SQLite gốc ở nơi thu thập. Đề xuất thử xuất các lô mới thành file chứa request_key, thời điểm, metadata, raw_gzip, raw_sha256 và raw_locator trên kho chung. Spark chia việc đọc các file đó. Đo cả chi phí tạo bản trung gian, đối chiếu với đọc trực tiếp bản SQLite bất biến trên đường dẫn dùng chung khi môi trường hỗ trợ. Không giả định sqlite3 mở trực tiếp URI s3a. Dùng cùng cách nạp cho cả hai nhánh D07.
