# 12 · Sổ tay ngôn ngữ và thư viện

**Trạng thái ngày 16/12/2026:** tài liệu giải thích hiện trạng và các ứng viên để duyệt theo D14. Phiên bản “đã quan sát” được đọc từ môi trường hoặc báo cáo chạy đã lưu. Điều đó chỉ chứng minh phiên bản từng tồn tại trong phạm vi nêu, chưa phải dependency lock của hệ thống mới. Chưa có thư viện nào trong chương này được coi là giảng viên đã duyệt.

## 1. Vì sao code hiện tại dùng Python?

Python hiện nối được bốn phần của prototype trong cùng một tiến trình: đọc SQLite và gzip bằng thư viện chuẩn, gọi parser theo nguồn, ghi Arrow/Parquet, rồi tạo DuckDB phục vụ SQL. PySpark cũng cung cấp giao diện Python cho Spark. Vì vậy nhóm có thể tái sử dụng parser và fixture đang có khi so một máy với Spark.

Đây mới là lý do chọn cho giai đoạn thử nghiệm. Python không tự làm chương trình phân tán và vòng lặp tạo nhiều object có thể tốn CPU/RAM. Phần DataFrame của Spark chạy trên JVM và engine tối ưu, còn hàm Python tùy biến có thêm chi phí truyền dữ liệu giữa JVM và Python worker. Trước khi chốt ngôn ngữ cho từng bước phải đo đúng workload.

| Phương án | Điểm phù hợp | Điều phải kiểm chứng |
|---|---|---|
| Python | Parser và pipeline thử đã có; thư viện chuẩn mạnh; PyArrow, DuckDB, PySpark và FastAPI cùng hệ sinh thái | Hiệu năng parsing, chi phí Python worker, dependency và kiểu dữ liệu |
| Scala/Java | API gốc của Spark/JVM, giảm một số ranh giới Python–JVM | Phải viết lại parser, test và công cụ hiện có; thời gian học và bảo trì |
| SQL | Rõ cho lọc, join, window và aggregate sau khi dữ liệu có schema | Không phù hợp để tự giải nén và hiểu nhiều cấu trúc HTML theo nguồn |

Python 3.14.0 là runtime mặc định đã quan sát ở demo Python. Nhánh Spark cũ dùng Python 3.12 với PySpark 4.0.1. Hai runtime này phải được khóa và kiểm tra tương thích trước khi chạy so sánh mới. Không dùng kết quả hai runtime khác nhau để kết luận riêng về format.

## 2. Danh mục dependency và trạng thái

| Thành phần | Phiên bản quan sát | Vai trò hiện tại hoặc dự kiến | Trạng thái |
|---|---:|---|---|
| Python | 3.14.0; nhánh Spark cũ dùng 3.12 | Ngôn ngữ orchestration, parser, test, API | Đang dùng, chưa có lock chung |
| lxml | 6.1.3 trong môi trường mặc định | Ứng viên tạo cây HTML và chạy XPath | Chưa dùng trong pipeline chính, cần EXP-01 |
| PyArrow | 23.0.1 | Schema cột và đọc/ghi Parquet | Đang dùng trong Silver/Gold pilot |
| DuckDB | 1.5.5 | SQL local, read model và đối chiếu Parquet | Đang dùng trong pilot/dashboard |
| FastAPI | 0.133.0 | API/dashboard local đọc DuckDB | Đang dùng trong pilot |
| PySpark | 4.0.1 trong môi trường cũ | Spark SQL/DataFrame local | Đã chạy pilot, chưa xác nhận môi trường hiện tại |
| delta-spark | 4.0.0 trong môi trường tạm cũ | Cấu hình Delta, `DeltaTable`, `MERGE` | Đã chạy trial hẹp, môi trường tạm không còn được bảo đảm |
| pytest | 9.0.2 | Test fixture và assertion | Đang có trong môi trường mặc định |
| requests | 2.32.5 | Có trong môi trường nhưng crawler hiện không import | Không phải dependency của crawler hiện tại |

Nguồn code chính gồm [crawler](../code/daily_crawler/collector.py), [pipeline theo ngày](../code/e2e_day_pilot/run_day.py), [Silver parser](../code/silver_pilot/), [Gold](../code/gold_pilot/build_gold.py), [Delta trial](../code/phase1_spark_delta/run_delta_trial.py) và [dashboard](../code/phase1_dashboard/app.py). Phiên bản thử Spark/Delta được ghi trong [README của trial](../code/phase1_spark_delta/README.md).

## 3. Thư viện chuẩn Python

Thư viện chuẩn đi cùng Python, không cài bằng pip. Vẫn phải hiểu API và hành vi vì chúng nằm trên đường dữ liệu chính.

### 3.1 `sqlite3` · lưu request theo giao dịch và đọc theo lô

Crawler dùng `sqlite3.connect(path, timeout=30)` để tạo database từng nguồn/ngày, bật foreign key và synchronous full. Pipeline đọc dùng URI `file:<path>?mode=ro`, `PRAGMA query_only=ON`, transaction và `fetchmany(batch_size)`.

| API | Input chính | Output | Ý nghĩa trong dự án |
|---|---|---|---|
| `sqlite3.connect(database, timeout, uri)` | Đường dẫn chuỗi, số giây và cờ URI | `Connection` | Mở một file SQLite. `mode=ro` ngăn mở nhầm theo chế độ ghi |
| `Connection.execute(sql, params)` | SQL và tham số | `Cursor` | Đọc request hoặc ghi giao dịch. Giá trị từ người dùng phải truyền tham số |
| `Cursor.fetchmany(size)` | Số dòng tối đa | Danh sách `Row`/tuple | Giữ một lô nhỏ trong RAM thay vì `fetchall()` toàn ngày |
| `Connection.close()` | Không có | `None` | Giải phóng handle và khóa |

Ví dụ rút gọn từ code hiện tại:

```python
connection = sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True)
connection.row_factory = sqlite3.Row
connection.execute("PRAGMA query_only=ON")
cursor = connection.execute("SELECT * FROM requests ORDER BY request_id")
rows = cursor.fetchmany(25)
```

`rows` chứa tối đa 25 request. SQLite là kho giao dịch đơn giản cho crawler trên một máy. Một file local không tự trở thành kho dùng chung cho executor Spark trên nhiều máy. Phương án thay thế cho raw gồm file đối tượng, PostgreSQL hoặc queue kết hợp object storage. Việc chuyển đổi chưa được duyệt. Tài liệu chính thức: [Python sqlite3](https://docs.python.org/3/library/sqlite3.html).

### 3.2 `gzip` · nén và giải nén body

Crawler gọi `gzip.compress(body, compresslevel=9, mtime=0)`. `body` là `bytes`, kết quả cũng là `bytes`. `mtime=0` làm header không chứa thời gian hiện tại, giúp cùng nội dung và mức nén tạo output ổn định hơn. Pipeline gọi `gzip.decompress(blob)` trước khi kiểm SHA-256.

Giới hạn là phải có đủ body đã giải nén trong bộ nhớ của một task. HTML lớn cần giới hạn kích thước từ lúc tải. Gzip giảm dung lượng raw nhưng không tạo schema cột. Parquet giải quyết lớp dữ liệu có cấu trúc sau parse. Tài liệu: [Python gzip](https://docs.python.org/3/library/gzip.html).

### 3.3 `hashlib` · kiểm tra tính toàn vẹn và tạo ID xác định

`hashlib.sha256(data).hexdigest()` nhận bytes và trả chuỗi hex 64 ký tự. Crawler băm body chưa nén. Pipeline giải nén rồi băm lại để phát hiện nội dung bị đổi hoặc hỏng.

SHA-256 không nói hai request là cùng sự kiện nghiệp vụ. Hai ngày cùng HTML vẫn là hai quan sát. Khi tạo ID từ nhiều trường, phải serialize ổn định và phân biệt null với chuỗi rỗng. Hash collision cực khó nhưng không thay thế kiểm tra quan hệ và bằng chứng. Tài liệu: [Python hashlib](https://docs.python.org/3/library/hashlib.html).

### 3.4 `json` · giải mã JSON và chuẩn hóa chuỗi

`json.loads(text)` biến chuỗi/bytes JSON thành dict, list, str, int, Decimal theo hook hoặc `None`. `json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))` tạo chuỗi ổn định hơn để băm và lưu evidence.

Parser generic hiện dùng `parse_float=str, parse_int=str` ở một số vị trí để giữ biểu diễn giá gốc. FPT dùng `json.JSONDecoder().raw_decode()` vì payload JSON nằm trong chuỗi lớn của React Server Components. `raw_decode()` trả `(value, end_index)` và có thể giải một JSON bắt đầu tại vị trí đang xét mà không yêu cầu phần sau chuỗi phải rỗng.

XPath chỉ lấy text của thẻ script. JSON đã tồn tại trong HTML. `json.loads()` mới giải chuỗi thành object Python. Tài liệu: [Python json](https://docs.python.org/3/library/json.html).

### 3.5 `html.parser.HTMLParser` · baseline parser hiện tại

`HTMLParser` là parser event-driven trong thư viện chuẩn. Lớp con override `handle_starttag`, `handle_data` và `handle_endtag`. Các parser hiện tại dùng nó để gom text trong `<script>` mà không tạo toàn bộ cây DOM.

```python
class Scripts(HTMLParser):
    def handle_starttag(self, tag, attrs):
        if tag.lower() == "script" and dict(attrs).get("type") == "application/ld+json":
            self.capture = True

    def handle_data(self, text):
        if self.capture:
            self.parts.append(text)
```

Điểm mạnh là không có dependency ngoài và có thể giữ state tối thiểu. Điểm khó là mọi quan hệ cha/con, comment và selector phức tạp phải tự quản lý. Nó là baseline P0 trong EXP-01, không được thay đổi rule khi so với lxml P1. Tài liệu: [Python HTMLParser](https://docs.python.org/3/library/html.parser.html).

### 3.6 `urllib` · HTTP và URL trong crawler hiện tại

Crawler dùng `urllib.request.Request`, `build_opener()` và custom redirect handler, bắt `HTTPError`/`URLError`, đồng thời dùng `urllib.robotparser`. Đây là thư viện chuẩn. URL được chuẩn hóa bằng `urllib.parse`.

`Request(url, headers, method)` biểu diễn request. `opener.open(request, timeout)` trả response byte stream hoặc ném lỗi. Lý do hiện tại là không cần dependency HTTP ngoài và có thể kiểm soát redirect. Hạn chế gồm API thấp hơn, retry/backoff phải tự viết và client async không có sẵn. `requests` hiện có trong máy nhưng crawler không import, nên không được mô tả là đang sử dụng. Tài liệu: [urllib.request](https://docs.python.org/3/library/urllib.request.html) và [robotparser](https://docs.python.org/3/library/urllib.robotparser.html).

### 3.7 Nhóm hỗ trợ khác

| Module | API tiêu biểu | Vai trò | Lưu ý |
|---|---|---|---|
| `pathlib` | `Path`, `resolve`, `glob`, `stat` | Đường dẫn, khám phá file, kích thước/mtime | `resolve()` tạo đường tuyệt đối, không đưa đường máy vào ID nghiệp vụ |
| `datetime` | `datetime.now(timezone.utc)` | Timestamp UTC | Ngày nghiệp vụ là quy tắc riêng BR-09 |
| `decimal` | `Decimal(str(value))` | Parse tiền không qua float nhị phân | Phải kiểm finite, scale và currency |
| `re` | `compile`, `findall`, `search` | Marker RSC, token và validation | Không dùng regex để hiểu toàn bộ HTML |
| `argparse` | `ArgumentParser` | CLI tái lập | Lưu config đã resolve trong manifest |
| `time` | `perf_counter_ns` | Đo khoảng thời gian monotonic | Không dùng cho timestamp nghiệp vụ |
| `resource` | `getrusage` | Peak RSS gần đúng trên Unix | Đơn vị khác theo OS, không bao gồm đầy đủ JVM con |
| `subprocess` | `Popen`, `check_output` | Chạy và đo cây tiến trình trong script benchmark | Phải lưu command, exit code và stderr |

## 4. lxml và XPath · ứng viên P1/P2

### 4.1 Hai thứ khác nhau

`lxml` là thư viện Python bọc các thư viện C libxml2/libxslt. `lxml.html.fromstring()` nhận bytes hoặc text và tạo cây element. XPath là ngôn ngữ truy vấn cây. `etree.XPath(expression)` biên dịch biểu thức thành callable có thể dùng lại trên nhiều cây.

```python
from lxml import etree, html

get_jsonld = etree.XPath(
    '//script[@type="application/ld+json"]/text()'
)
tree = html.fromstring(raw_html.decode("utf-8", errors="replace"))
json_texts = get_jsonld(tree)
documents = [json.loads(text) for text in json_texts]
```

Luồng kiểu dữ liệu là `bytes → str → HtmlElement → list[str] → object JSON`. JSON không phải output tự động của XPath.

### 4.2 Vì sao thử lxml?

- Có thể giới hạn XPath vào vùng bán của sản phẩm chính, tránh số tiền trong sản phẩm liên quan.
- Một cây dùng lại để lấy JSON-LD, RSC script, metadata ảnh và DOM.
- Locator và fixture selector dễ đọc hơn state machine dài.
- Biểu thức XPath có thể biên dịch một lần trong mỗi partition.

Chi phí gồm bộ nhớ của cả cây, xử lý HTML lỗi khác baseline, dependency native và nguy cơ XPath gắn chặt CSS/DOM của website. lxml không chạy JavaScript. P1 chỉ thay công cụ và giữ rule. P2 mới bổ sung DOM fallback theo nguồn. Không gộp kết quả hai thí nghiệm.

Phương án thay thế gồm `HTMLParser`, BeautifulSoup với backend được khai báo và Selectolax. EXP-01 đo precision, recall, coverage, thời gian và peak RAM trên cùng mẫu. Tài liệu: [lxml HTML](https://lxml.de/lxmlhtml.html) và [XPath trong lxml](https://lxml.de/xpathxslt.html).

## 5. PyArrow · schema bộ nhớ và file Parquet

PyArrow cung cấp kiểu Arrow dạng cột và API Parquet. Pipeline định nghĩa `pa.schema`, chuyển một lô dict thành `pa.Table.from_pylist(rows, schema=...)`, rồi ghi bằng `pq.ParquetWriter` hoặc `pq.write_table`.

| API | Tham số quan trọng | Input → output | Dùng trong code |
|---|---|---|---|
| `pa.schema(fields)` | Danh sách `(name, DataType)` | Python description → `Schema` | Khóa kiểu và thứ tự cột Silver/manifest |
| `pa.Table.from_pylist(rows, schema)` | List dict và schema | Row objects → columnar `Table` | Chuyển batch parser thành Arrow |
| `pq.ParquetWriter(path, schema, compression)` | Đường dẫn, schema, codec | Writer state | Ghi nhiều batch vào cùng file |
| `writer.write_table(table)` | Arrow Table | Thêm row group | Hạn chế tích lũy toàn ngày trong list |
| `pq.write_table(table, path, compression)` | Table, file, codec | File Parquet | Manifest hoặc bảng nhỏ |
| `pq.read_table(path, columns)` | File và danh sách cột tùy chọn | Parquet → Arrow Table | Verify và đọc chọn cột |

Code hiện dùng Snappy cho Silver, Zstandard cho một số manifest Gold. Codec phải đo theo tỷ lệ nén, CPU và khả năng đọc. Parquet là file cột có row group và metadata, thuận tiện cho projection và predicate pushdown khi engine hỗ trợ. Nó không tự cung cấp transaction, version bảng hoặc chống chạy trùng.

PyArrow phù hợp vì parser Python cần ghi schema rõ và DuckDB/Spark đọc Parquet. Phương án khác gồm pandas/fastparquet hoặc để Spark ghi trực tiếp. pandas dễ tạo object và suy kiểu ngoài ý muốn; Spark direct write cần đưa dữ liệu qua worker và vẫn cần schema. Tài liệu: [PyArrow Parquet](https://arrow.apache.org/docs/python/parquet.html) và [ParquetWriter](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.ParquetWriter.html).

## 6. DuckDB · SQL phân tích và read model local

DuckDB là database phân tích nhúng, chạy trong process Python. `duckdb.connect(path, read_only=True)` trả `DuckDBPyConnection`. SQL `read_parquet()` cho phép query file Parquet. Pilot tạo table/view trong file `.duckdb`, index khóa, chạy join, window và aggregate; dashboard mở file read-only.

```python
connection = duckdb.connect(str(database), read_only=True)
rows = connection.execute(
    "SELECT * FROM daily_price WHERE variant_id = ? ORDER BY business_date",
    [variant_id],
).fetchall()
```

Tham số `?` tách giá trị khỏi SQL. `execute()` trả connection/result, `description` chứa tên cột và `fetchall()` materialize toàn bộ kết quả. API cần limit/pagination để không kéo bảng lớn vào Python.

Lý do dùng hiện tại là SQL mạnh, đọc Parquet trực tiếp, triển khai local đơn giản và phù hợp read model prototype. DuckDB không phải object storage, không phân phối một query sang cluster và file database cần quy tắc writer/readers. Phương án phục vụ khác gồm PostgreSQL, ClickHouse, Trino hoặc Spark SQL. D09 còn mở. Tài liệu: [DuckDB Python API](https://duckdb.org/docs/stable/clients/python/dbapi) và [query Parquet](https://duckdb.org/docs/stable/data/parquet/overview.html).

## 7. PySpark · xử lý DataFrame phân tán

PySpark là API Python của Apache Spark. Driver tạo `SparkSession`; DataFrame biểu diễn dữ liệu phân tán có schema. Các transformation như `select`, `filter`, `join`, `withColumn` được đánh giá lười. Action như `count`, `collect` hoặc ghi file mới kích hoạt job.

| API | Input/parameter | Output hoặc tác dụng |
|---|---|---|
| `SparkSession.builder.master(...).config(...).getOrCreate()` | Master URL và config | Spark session/driver context |
| `spark.read.parquet(paths)` | Một hay nhiều path | DataFrame lười |
| `df.select/filter/join/groupBy` | Biểu thức cột/DataFrame | DataFrame mới, chưa chắc đã chạy |
| `Window.partitionBy(...).orderBy(...)` | Khóa nhóm và thứ tự | Window spec cho giá gần nhất |
| `df.rdd.mapPartitions(fn)` | Hàm iterator → iterator | RDD; Python worker chạy hàm cho mỗi partition |
| `df.write.mode(...).partitionBy(...).parquet(path)` | Mode, partition columns, target | Action ghi dataset |

Spark phù hợp để đánh giá parallel/distributed processing, shuffle, partition và scale. Nó không phải kho bền vững. Cache của executor phục vụ ứng dụng đang chạy; dữ liệu lâu dài phải ghi ra storage. `local[2]` chỉ dùng hai task slot trên một máy, chưa chứng minh scale-out.

Parser lxml là code Python tùy biến. `mapPartitions()` cho phép khởi tạo XPath một lần trên partition và yield từng kết quả, nhưng làm mất một số tối ưu Catalyst ở bên trong hàm Python và có chi phí serialize JVM–Python. Cần so với parse trước Spark hoặc Arrow UDF nếu sau này phù hợp. Không gọi `collect()` trên toàn bộ HTML về driver.

Phiên bản 4.0.1 đã được dùng trong trial. Cần khóa Java, Scala binary, PySpark, Python worker và connector storage khi tái lập. Tài liệu: [PySpark DataFrame 4.0.1](https://spark.apache.org/docs/4.0.1/api/python/getting_started/quickstart_df.html), [cluster overview](https://spark.apache.org/docs/4.0.1/cluster-overview.html) và [RDD programming guide](https://spark.apache.org/docs/4.0.1/rdd-programming-guide.html).

## 8. Delta Lake · lớp quản lý bảng trên file

Package `delta-spark` tích hợp Delta với Spark. `configure_spark_with_delta_pip(builder)` bổ sung dependency cho session; code vẫn cấu hình extension và catalog. `df.write.format("delta").mode("errorifexists").save(path)` tạo bảng. `DeltaTable.forPath(spark, path)` mở bảng. API `alias().merge(source, condition)` xây lệnh upsert và chỉ thực thi sau `execute()`.

```python
target = DeltaTable.forPath(spark, table_path)
(
    target.alias("old")
    .merge(incoming.alias("new"), "old.observation_id = new.observation_id")
    .whenNotMatchedInsertAll()
    .execute()
)
```

Đoạn này chỉ thêm khóa chưa có. Khi parser mới làm một observation cũ biến mất, chỉ `whenNotMatchedInsertAll()` không xóa bản cũ. Replay cần hợp đồng thay toàn bộ tập của request hoặc cơ chế hết hiệu lực đã duyệt.

Delta lưu file dữ liệu dạng Parquet và `_delta_log` mô tả transaction/version. Nó hỗ trợ snapshot isolation, schema checks và time travel trong phạm vi file/log còn giữ. Delta không tự biết request nào cần parse lại, không thay backup, không tự ghép product và không bảo đảm mọi object store có cùng semantics/config.

Lý do thử là workload có append ngày mới, dữ liệu đến muộn, replay parser và publish phiên bản. Phương án đối chứng là Parquet với manifest/snapshot được thiết kế tương đương. EXP-02 đo byte đọc/ghi, số file, thời gian, phục hồi và độ phức tạp vận hành. Phiên bản 4.0.0 từng chạy với Spark 4.0.1, môi trường phải tái tạo trước thử mới. Tài liệu: [Delta Lake quick start](https://docs.delta.io/latest/quick-start.html), [MERGE](https://docs.delta.io/latest/delta-update.html#upsert-into-a-table-using-merge) và [table utility](https://docs.delta.io/latest/delta-utility.html).

## 9. FastAPI, Starlette TestClient và Jinja2

FastAPI xây API trên ASGI. `FastAPI(...)` tạo application. Decorator `@app.get(path)` đăng ký route. `Query(default, ge, le, max_length)` khai báo và validate query parameter. `HTTPException(status_code, detail)` trả lỗi có cấu trúc. `HTMLResponse`, `StaticFiles` và `Jinja2Templates` phục vụ prototype HTML/CSS/JS.

```python
app = FastAPI(title="Retail Market", docs_url=None, redoc_url=None)

@app.get("/api/history")
def history(variant_id: str, limit: int = Query(100, ge=1, le=200)):
    return {"variant_id": variant_id, "limit": limit}
```

FastAPI dùng type hint để parse/validate input và tạo OpenAPI khi docs được bật. Hàm route đồng bộ chạy theo cơ chế threadpool của framework. DuckDB connection cần mở/đóng rõ, tránh chia sẻ một connection bận giữa threads.

Lý do hiện tại là viết API typed nhanh và test request bằng `fastapi.testclient.TestClient`. Nó không quyết định database, cache, authentication hay deployment production. Phương án khác gồm Flask, Django, Litestar hoặc service ở ngôn ngữ khác. D09 và NFR tải vẫn mở. Tài liệu: [FastAPI Query Parameters](https://fastapi.tiangolo.com/tutorial/query-params-str-validations/), [StaticFiles](https://fastapi.tiangolo.com/tutorial/static-files/) và [Templates](https://fastapi.tiangolo.com/advanced/templates/).

## 10. pytest · kiểm tra hành vi và regression

pytest tìm hàm `test_*`, cung cấp fixture, `tmp_path`, parametrization và assertion introspection. Test hiện dùng fixture tạo Parquet/DuckDB nhỏ, chạy parser và kiểm eligibility/lineage. `TestClient` gọi API trong process.

```python
def test_missing_day_is_not_filled(tmp_path):
    actual = run_query(build_fixture(tmp_path))
    assert actual["missing_dates"] == ["2026-12-11"]
```

Test nhỏ chứng minh hành vi được assert trên fixture, không chứng minh toàn catalog đúng hoặc benchmark đại diện. EXP cần artifact và metrics riêng. Phương án chuẩn Python là `unittest`, hiện cũng xuất hiện trong một số file cũ. Cần chọn một convention cho code mới. Tài liệu: [pytest documentation](https://docs.pytest.org/en/stable/).

## 11. Những thành phần hay bị gọi nhầm là thư viện

| Thành phần | Bản chất | Quan hệ với thư viện |
|---|---|---|
| JSON | Định dạng dữ liệu | Module `json` mã hóa/giải mã |
| XPath | Ngôn ngữ chọn node | `lxml.etree.XPath` thực thi biểu thức |
| Parquet | Định dạng file cột | PyArrow, DuckDB và Spark đọc/ghi |
| Delta Lake | Giao thức/định dạng quản lý bảng | `delta-spark` tích hợp với Spark |
| Spark | Engine xử lý phân tán | PySpark là API Python |
| SQLite, DuckDB | Hai database engine khác nhau | Module Python là client/embedded binding |
| FastAPI | Web framework | Chạy trên ASGI, dùng Starlette/Pydantic ở bên dưới |
| Data Lake/Lakehouse | Kiến trúc | Không phải package cài bằng pip |
| Object storage | Dịch vụ lưu object | Spark dùng connector như S3A để truy cập |

## 12. Mẫu duyệt thư viện theo D14

Trước khi thêm hoặc đổi một dependency, tạo mục có đủ nội dung sau trong nhật ký phần việc.

1. Vấn đề cụ thể và dữ liệu đầu vào mà dependency giải quyết.
2. Tên package, nguồn chính thức, license, phiên bản pin, runtime/OS/Java liên quan và checksum lock nếu có.
3. Cơ chế, API/hàm/tham số sẽ dùng, kiểu vào/ra và ví dụ tối thiểu.
4. Ít nhất một phương án thay thế, kể cả thư viện chuẩn hoặc code hiện có.
5. Rủi ro về bộ nhớ, CPU, I/O, mạng, bảo mật, thread/process, schema và khả năng tái lập.
6. TC/EXP kiểm chứng tính đúng, hiệu năng và phạm vi thất bại. Ghi rõ điều kiện gỡ dependency.
7. Trạng thái tách biệt gồm `đề xuất`, `người dùng đã duyệt`, `giảng viên đã duyệt`, `đã triển khai`, `đã kiểm chứng`.

Không ghi “chọn vì phổ biến” hoặc “vì nhanh” nếu chưa có nguồn và phép đo đúng workload. Khi code dùng lại thư viện đã duyệt, vẫn phải giải thích API mới, trường mới và khác biệt so với phần trước.
