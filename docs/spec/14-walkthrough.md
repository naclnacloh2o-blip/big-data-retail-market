# 14 · Walkthrough code hiện tại

**Mục đích:** giúp người mới lần theo một request từ crawler đến dashboard, hiểu mỗi module đang làm gì, trường nào được tạo và giới hạn nào còn tồn tại.

**Trạng thái:** tài liệu mô tả code đang có tại ngày 16/12/2026. Các mục ghi “thiết kế dự kiến” thuộc bộ spec mới và chưa được triển khai. Tài liệu này không chứng minh một pipeline production đã hoàn tất.

## 1. Bản đồ đọc code

```text
sources.json → daily_crawler/run_daily.py → daily_crawler/collector.py
                                                        │
                                                        ▼
                                  data/<source>/<date>/daily.sqlite3

Khởi chạy riêng cho ngày đã chọn
e2e_day_pilot/run_day.py đọc SQLite và gọi silver_pilot/run_expanded.py
    │
    └── request_manifest.parquet + silver_nodes.parquet
           ├── serving.duckdb → dashboard dùng Silver
           └── gold_pilot/build_gold.py đọc các bộ Silver đã chọn
                  ├── gold.duckdb → dashboard khi cấu hình Gold
                  └── các bảng xuất Parquet

Nhánh thử riêng
request_manifest.parquet + silver_nodes.parquet
                    │
                    ▼
phase1_spark_delta/run_delta_trial.py
```

Điểm bắt đầu nhanh:

1. Đọc [cấu hình và điều phối crawler](../code/daily_crawler/run_daily.py#L57).
2. Đọc [một lượt thu thập](../code/daily_crawler/collector.py#L407).
3. Đọc [một ngày từ SQLite sang Silver](../code/e2e_day_pilot/run_day.py#L272).
4. Đọc [quy tắc tạo Gold](../code/gold_pilot/build_gold.py#L152).
5. Đọc [API dashboard](../code/phase1_dashboard/app.py#L281).
6. Đọc [thử nghiệm Spark/Delta](../code/phase1_spark_delta/run_delta_trial.py#L39).

## 2. Một ví dụ xuyên suốt

Giả sử crawler thu trang HONOR 400 vào ngày D.

| Giai đoạn | Ví dụ rút gọn |
|---|---|
| Cấu hình | `source=cellphones`, `market=VN`, `category=smartphone`, URL sản phẩm |
| HTTP response | status 200, HTML dạng bytes |
| Raw đã lưu | `raw_gzip`, SHA-256 của HTML chưa nén, timestamp UTC |
| Silver | node `product`, `variant`, `offer`, `price` và locator JSON-LD |
| Gold thử nghiệm | product/variant/offer/price observation có cờ `comparison_eligible` |
| Dashboard | tìm sản phẩm, xem observation và truy về `raw_locator` |

Trang mẫu đã khảo sát có giá `11.490.000 VND` cùng trạng thái `OutOfStock`. Vì vậy số tiền vẫn là bằng chứng lịch sử, nhưng không được hiểu là mức giá đang mua được. Đây là ví dụ chính để đọc [BR-05](03-business.md), [DQ-06](05-data-contracts.md) và các bộ lọc trong Gold.

## 3. Crawler hằng ngày

### 3.1 `run_daily.py` điều phối nguồn và URL

Hàm [run](../code/daily_crawler/run_daily.py#L57) đọc `sources.json`, chọn nguồn, kiểm tra robots, rồi gọi collector cho từng URL.

Luồng chính trong code thật:

1. [load_config](../code/daily_crawler/run_daily.py#L39) yêu cầu `schema_version=1` và một object `sources`.
2. `run` tạo `run_id`, dùng ngày theo `Asia/Ho_Chi_Minh`, duyệt URL theo thứ tự cấu hình.
3. [robots_allowed](../code/daily_crawler/run_daily.py#L46) tải và cache robots.txt theo nguồn.
4. Mỗi URL nhận idempotency key gồm nguồn, URL và ngày.
5. Dừng cả nguồn nếu gặp 401, 403, 429, lỗi mạng, challenge hoặc lỗi collector. Đây là lựa chọn an toàn hiện tại.
6. Ghi summary theo nguồn vào chính SQLite daily.

Ví dụ đối tượng đầu vào gửi sang collector:

```python
SimpleNamespace(
    source="cellphones",
    market="VN",
    category="smartphone",
    url="https://example.invalid/phone-a",
    slot="2026-12-14",
    idempotency_key="cellphones|https://example.invalid/phone-a|2026-12-14",
    max_attempts=1,
    max_redirects=0,
)
```

Đây là ví dụ giải thích interface, không phải lệnh crawl. Không gọi website khi học hoặc kiểm tra code nếu chưa duyệt phạm vi theo D14.

### 3.2 `collector.py` lưu raw và parser cũ

[open_database](../code/daily_crawler/collector.py#L54) tạo SQLite với các bảng `requests`, `products`, `observations`, `idempotency`, `duplicate_events`, `run_summaries` và `metadata`.

[collect](../code/daily_crawler/collector.py#L407) thực hiện:

1. Kiểm tra output phải là một file `.sqlite3`.
2. Băm idempotency key và đặt reservation trong database.
3. Tải response hoặc đọc fixture cục bộ.
4. Nếu response cuối là HTTP 200 và có body, gọi [parse_page](../code/daily_crawler/collector.py#L310).
5. Băm SHA-256 trên body chưa nén, nén bằng gzip mức 9 với `mtime=0`, rồi lưu cả raw và metadata.
6. Lưu mỗi transaction redirect thành request riêng. Request cuối mới sinh product và observation.
7. Commit giao dịch và hoàn tất trạng thái idempotency.

Ý nghĩa của `mtime=0`: cùng nội dung và cùng mức nén có output gzip ổn định hơn, không bị khác chỉ vì thời điểm nén. SHA-256 vẫn tính trên body chưa nén, nên kiểm tra toàn vẹn không phụ thuộc gzip.

Một `requests.payload_json` rút gọn:

```json
{
  "source": "cellphones",
  "market": "VN",
  "category": "smartphone",
  "observed_at_utc": "2026-12-14T02:00:00Z",
  "http_status": 200,
  "raw_sha256": "...",
  "raw_uncompressed_bytes": 500000,
  "raw_compressed_bytes": 70000,
  "parser_version": "..."
}
```

Lỗi và cách code hiện tại xử lý:

| Trường hợp | Hành vi |
|---|---|
| Chạy lại cùng URL/ngày thành công | Trả `duplicate_skipped`, ghi sự kiện trùng |
| Request thất bại | Vẫn ghi request, giải phóng idempotency để có thể thử lại |
| Redirect khác host | Không tự đi theo |
| Challenge page | Không sinh product/observation hợp lệ |
| Exception giữa lượt thu | Giải phóng reservation, giữ database hợp lệ theo test hiện có |

Test định hướng đọc code nằm trong [test_collector.py](../code/daily_crawler/test_collector.py), nổi bật gồm `test_successful_url_day_is_idempotent`, `test_redirect_transactions_keep_separate_compressed_raw` và `test_challenge_page_never_becomes_product_data`. Những test này kiểm code crawler hiện tại, chưa phải TC của pipeline mới.

## 4. Từ SQLite sang Silver

### 4.1 Bộ chọn parser theo nguồn

[parse_body](../code/silver_pilot/run_expanded.py#L88) nhận body đã giải nén và context. Nó chọn parser riêng cho Tiki, FPT và Samsung KR, còn lại dùng parser generic.

```text
source=fptshop    → fpt.parse
source=samsung_kr → samsung_kr.parse
source=tiki       → tiki.parse và có thể bổ sung generic
source khác       → generic.parse
```

Parser trả danh sách node chung với các trường:

```text
entity_type, node_locator, parent_locator,
markup_status, selection_status,
attributes, field_evidence, flags
```

Nếu body thiếu, parser lỗi hoặc không sinh node, wrapper tạo node `issue`. Một lỗi trang không làm mất cả batch.

Parser generic hiện dùng `HTMLParser` để lấy JSON-LD. Parser FPT đọc thêm React Server Components để giữ nhiều SKU và bằng chứng giá. [EXP-01](08-experiments.md) mới là kế hoạch so các parser hiện tại với lxml + XPath. lxml chưa thay parser đang chạy.

Các test nên đọc:

- [test_generic.py](../code/silver_pilot/tests/test_generic.py) kiểm giá 0, khoảng giá, JSON-LD comment và nhiều product không liên kết.
- [test_fpt.py](../code/silver_pilot/tests/test_fpt.py) kiểm nhiều SKU, giá mâu thuẫn và không tự suy RAM.
- [test_run_expanded.py](../code/silver_pilot/tests/test_run_expanded.py) kiểm lỗi parser được giới hạn thành issue.

### 4.2 `run_day.py` xử lý toàn bộ request của một ngày

[discover_databases](../code/e2e_day_pilot/run_day.py#L62) tìm `data/*/<date>/daily.sqlite3`. [iter_rows](../code/e2e_day_pilot/run_day.py#L88) mở từng SQLite bằng `mode=ro`, bật `query_only`, bắt đầu transaction và đọc theo `fetchmany(batch_size)`.

[run](../code/e2e_day_pilot/run_day.py#L272) xử lý theo thứ tự:

1. Từ chối output đã tồn tại.
2. Kiểm tra file đầu vào trước khi đọc.
3. Đọc từng batch và từng request.
4. Giải nén `raw_gzip`, tính SHA-256, so với `raw_sha256` đã lưu.
5. Với HTTP khác 200, body lỗi hoặc thiếu, tạo issue thay vì giả giá.
6. Parse body hợp lệ, validate node, chuẩn hóa thành schema Arrow chung.
7. Từ chối `record_id` trùng trong cùng lần chạy.
8. Ghi Silver theo lô bằng `ParquetWriter`, không tích lũy toàn bộ node trong RAM.
9. Ghi `request_manifest.parquet`, tạo `serving.duckdb`, metrics và run manifest.

[normalize_record](../code/e2e_day_pilot/run_day.py#L126) tạo `record_id` từ schema version, parser version, source, request ID, entity type và locator. Đây là khóa của node Silver hiện tại. [DC-02 và DC-07](05-data-contracts.md) đề xuất hợp đồng mới rộng hơn và chưa được migration vào code.

Ví dụ chuyển đổi:

```text
SQLite row
  request_id = r1
  raw_gzip = <bytes>
  raw_sha256 = abc...

Sau xác minh
  body_verification_status = verified
  body_sha256_verified = abc...

Parser node
  entity_type = price
  node_locator = active_jsonld[1]#/offers/price
  attributes.price_raw = 11490000

Silver row
  record_id = SHA-256([...])
  attributes_json = {"price_raw":"11490000", ...}
  raw_locator = data/.../daily.sqlite3::requests[request_id=r1].raw_gzip
```

Đầu ra thật của runner:

| Artifact | Vai trò |
|---|---|
| `request_manifest.parquet` | Một dòng mỗi request đã chọn, trạng thái body và số issue |
| `silver_nodes.parquet` | Một dòng mỗi evidence node chuẩn hóa |
| `serving.duckdb` | Read model thử nghiệm tạo từ hai Parquet trên |
| `metrics.json` | Count, stage time, peak RSS, phiên bản môi trường và caveat |
| `run_manifest.json` | Fingerprint input, code và output của lần chạy |

Giới hạn được code tự ghi nhận: mỗi SQLite có transaction đọc riêng, nên toàn bộ các nguồn chưa phải một snapshot nguyên tử. Test [test_run_day.py](../code/e2e_day_pilot/tests/test_run_day.py) kiểm manifest, trace và replay logic, chưa chứng minh xử lý phân tán.

## 5. Từ Silver sang Gold thử nghiệm

[run](../code/gold_pilot/build_gold.py#L372) chọn artifact Silver, ghi hai manifest, tạo `gold.duckdb`, xuất bảng Parquet và đo một số truy vấn.

[build_input_manifest](../code/gold_pilot/build_gold.py#L64) ưu tiên full-day trước sample và giữ audit manifest của candidate. [_create_database](../code/gold_pilot/build_gold.py#L129) đăng ký Arrow table vào DuckDB, đọc các file Silver Parquet và tạo index duy nhất.

[_create_gold_tables](../code/gold_pilot/build_gold.py#L152) dùng SQL để tạo:

- `gold_products`
- `gold_variants`
- `gold_offers`
- `gold_price_observations`
- `gold_variant_matches`
- `gold_issues`
- `gold_coverage`
- `gold_trace`

Logic đáng chú ý:

- Product ID dùng source SKU nếu có. Nếu thiếu, nó phụ thuộc request và locator. Vì vậy chưa phải mã model liên nguồn theo D02.
- Variant ID giữ màu, storage và RAM trong khóa ứng viên khi có.
- Offer ID hiện phụ thuộc source, request và node locator. Cùng offer qua hai ngày chưa chắc nối thành cùng chuỗi.
- `comparison_eligible` yêu cầu markup active, HTTP 200, body verified, có variant, tên, màu, storage, currency, giá dương, loại giá cho phép và không có conflict/range/điều kiện đặc biệt/hết hàng.
- `gold_variant_matches` được tạo rỗng. Code không tự xác minh match liên nguồn.

Đây là lý do [hợp đồng dữ liệu mới](05-data-contracts.md) tách `product`, `variant`, `offer`, `observation`, `source_map` và `daily_price`. Gold hiện tại là nguồn học và baseline. Nó chưa thực hiện đầy đủ UC-01 đến UC-03.

Ví dụ một observation đủ điều kiện:

```text
markup_status = active
http_status = 200
body_verification_status = verified
variant_id != null
color, storage, currency đều có
price_amount > 0
availability không phải OutOfStock
```

Chỉ cần thiếu currency hoặc cấu hình, observation vẫn được lưu nhưng `comparison_eligible=false` kèm warning. Đây là cách giữ bằng chứng mà không đưa dữ liệu chưa chắc vào so sánh.

Các acceptance test hiện tại ở [test_gold_acceptance.py](../code/gold_pilot/tests/test_gold_acceptance.py) kiểm không gộp cấu hình mâu thuẫn, giá đặc biệt không đủ điều kiện, lineage và replay cùng input. Chúng chưa kiểm sáu truy vấn Q-01 đến Q-06 của spec mới.

## 6. Dashboard đọc Silver hoặc Gold

[create_app](../code/phase1_dashboard/app.py#L281) nhận đường dẫn read model Silver, history JSON, daily stats và Gold database tùy chọn. Mọi kết nối DuckDB dùng `read_only=True`.

Các endpoint thật:

| Endpoint | Chức năng hiện tại | Quan hệ với spec mới |
|---|---|---|
| `/` | Render HTML template | Có thể tiếp tục làm entry point |
| `/api/overview` | Coverage và số entity | Trang vận hành, ngoài hai màn hình người xem |
| `/api/daily` | Coverage Gold kết hợp nhãn legacy | Chưa phải Q-01 |
| `/api/search` | Tìm observation/cấu hình hiện có | Chưa bảo đảm một thẻ mỗi model theo Q-01 |
| `/api/history` | Trả observation Gold hoặc lịch sử pilot nhỏ | Chưa tạo đầy đủ daily price và ngày thiếu theo Q-05 |
| `/api/issues` | Nhóm issue và ví dụ | Hữu ích cho BD-04 |
| `/api/trace/{request_id}` | Truy evidence theo request | Hữu ích cho FR-03.04 và AC-03.05 |

[run_dashboard.py](../code/phase1_dashboard/run_dashboard.py#L14) chỉ cho bind `127.0.0.1` hoặc `localhost`, tạo app rồi chạy bằng Uvicorn. Đây là giới hạn an toàn cho pilot local, chưa phải deployment nhiều người dùng.

Ví dụ trace:

```text
GET /api/trace/<request_id>
    ↓
validate request_id
    ↓
SELECT ... FROM gold_trace hoặc request_trace
    ↓
trả raw_locator, hash, entity, locator, attributes và flags
```

Dashboard không giải nén raw. Người vận hành dùng locator để tìm bằng chứng. Đường dẫn và raw không nên lộ ở API công khai của bản nghiệp vụ mới.

## 7. Spark/Delta trial là nhánh độc lập

[main](../code/phase1_spark_delta/run_delta_trial.py#L39) chạy Spark ở `local[2]`, đọc hai Parquet đã do Python tạo, ghi sang Delta và kiểm tra round-trip.

Trình tự code thật:

1. Tạo SparkSession có Delta extension, timezone UTC, hai partition.
2. Đọc `request_manifest.parquet` và `silver_nodes.parquet`.
3. Ghi hai Delta table mới bằng `errorifexists`.
4. Chọn FPT ngày 13/11, chạy `MERGE` theo `request_key`, kiểm số dòng trước/sau và history.
5. So dữ liệu Parquet đầu vào với Delta đọc lại bằng phép trừ hai chiều.
6. Chạy ba aggregate gần dashboard.
7. Trên bảng kiểm soát riêng, chạy update và đọc version 0 so với latest.
8. Ghi metrics rồi dừng Spark.

Nhánh này không đo:

- đọc SQLite
- giải nén gzip
- xác minh hash
- parse HTML
- Spark nhiều máy
- pipeline incremental theo hợp đồng mới

Do đó kết quả cũ chỉ chứng minh một số thao tác local với dữ liệu sau parse. Nó không đủ để chốt Delta hay Lakehouse. [EXP-02 và EXP-03](08-experiments.md) mô tả phép so mới cần thực hiện.

## 8. Code thật và thiết kế dự kiến

| Chủ đề | Code thật hiện tại | Thiết kế dự kiến, cần duyệt trước code |
|---|---|---|
| Parser | HTMLParser, JSON-LD và parser theo nguồn | So lxml + XPath trong EXP-01, giữ cùng rule trước khi thêm fallback DOM |
| Mã model | Theo source SKU hoặc request evidence | Một `product_id` nội bộ, mapping liên nguồn có bằng chứng và thời hạn |
| Chuỗi giá | Observation theo request | `offer_id` bền vững và `daily_price` theo business date |
| Incremental | Idempotency crawler và replay pilot | Processing manifest theo input, hash, version và impact analysis |
| Lưu bảng | SQLite, Parquet, DuckDB và Delta trial | So Parquet + manifest với Delta trên cùng output contract |
| Phân tán | Spark local[2] trial | Thử local và đa máy trên kho dùng chung theo D15 |
| Giao diện | Dashboard kỹ thuật pilot | Hai màn hình, ba UC, sáu truy vấn Q-01 đến Q-06 |

## 9. Cách đọc một thay đổi code sau này

Theo [D14](10-decisions.md#d14), cần trình bày các mục sau, chờ người dùng xác nhận và báo cô đã duyệt đúng phạm vi trước khi sửa code.

1. **Vấn đề:** ví dụ parser Hoàng Hà không tìm được giá vì trang ngừng kinh doanh.
2. **Dữ liệu thật:** request nào, node nào, giá nào nằm trong khu vực gợi ý.
3. **Công cụ:** vì sao dùng lxml/XPath, API nào, kiểu đầu vào/đầu ra.
4. **Logic:** XPath khoanh vùng sản phẩm chính, trạng thái ưu tiên, điều kiện tạo issue.
5. **Ví dụ:** HTML rút gọn → node Silver mong đợi.
6. **Ca lỗi:** selector không khớp, nhiều vùng bán, encoding lỗi, JSON lỗi.
7. **Test:** fixture nhỏ, tập gán nhãn, full/incremental equivalence và metric.
8. **Sau code:** file/hàm thay đổi, kết quả test thật, giới hạn và câu hỏi bảo vệ.

Mẫu đọc diff:

```text
Input contract → hàm biến đổi → output contract
       │                │              │
       ▼                ▼              ▼
field dictionary   nhánh lỗi      AC / TC / EXP
```

Nếu một diff thêm trường mà không cập nhật [Data Field Handbook](13-fields.md), thêm thư viện mà không cập nhật [Library Handbook](12-libraries.md), hoặc thay hành vi mà không liên kết [ma trận truy vết](09-traceability.md), phần đó chưa đạt quy trình D14.

## 10. Câu hỏi bảo vệ gắn với walkthrough

| Câu hỏi | Câu trả lời dựa trên code hiện tại |
|---|---|
| Vì sao lưu raw gzip trong SQLite? | Crawler gom request, metadata và raw vào một artifact theo nguồn/ngày, nén giảm dung lượng và transaction giữ quan hệ. Cần đo lại khi đưa dữ liệu sang kho phân tán |
| Vì sao giữ hash của body chưa nén? | Kiểm tra đúng nội dung HTTP sau giải nén và độc lập metadata gzip. Hash không thay thế danh tính lần quan sát |
| Vì sao đọc SQLite theo batch? | Không giữ tất cả request và HTML của ngày trong RAM. `fetchmany` còn cho phép đo thời gian đọc từng lô |
| Vì sao Silver lưu locator và JSON evidence? | Để kiểm tra mỗi trường quay về vị trí raw, giữ schema chung trong khi thuộc tính từng nguồn khác nhau |
| Vì sao giá thấp nhất không đủ? | Một HTML có nhiều SKU, điều kiện, khoảng giá, sản phẩm gợi ý và trạng thái hết hàng. Phải nối đúng variant/offer và kiểm eligibility |
| Delta trial đã chứng minh gì? | Local Spark có thể round-trip dữ liệu sau parse, MERGE một source/day và đọc version kiểm soát. Nó chưa chứng minh parser phân tán hoặc Delta thắng Parquet |
| Vì sao chưa coi dashboard là sản phẩm cuối? | API hiện ưu tiên evidence và coverage pilot. Các khóa xuyên ngày, daily price, Q-01 đến Q-06 và hai màn hình mới chưa được triển khai đầy đủ |

## 11. Bằng chứng kiểm tra tài liệu này

Walkthrough này được lập bằng cách đọc source và tên test hiện có. Không chạy crawler, pipeline, test hoặc benchmark khi viết tài liệu. Trước khi dùng để bảo vệ, cần đối chiếu lại số dòng và hành vi với commit hoặc archive code được nộp, vì code có thể thay đổi sau ngày tài liệu.
