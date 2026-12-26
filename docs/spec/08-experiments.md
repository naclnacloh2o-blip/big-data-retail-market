# 08 — Thiết kế thực nghiệm

**Trạng thái:** kế hoạch tái lập để review. Chưa có benchmark mới và chưa có phương án thắng. Các con số bên dưới mô tả snapshot đã kiểm kê hoặc phạm vi dự kiến, không phải kết quả hiệu năng.

## 1. Mục tiêu và nguyên tắc

Ba nhóm thực nghiệm trả lời ba câu hỏi riêng:

- `EXP-01`: lxml + XPath có cải thiện extraction so với parser hiện tại không?
- `EXP-02`: với cùng Spark workload, Parquet và Delta khác nhau thế nào khi full, incremental, replay và phục hồi?
- `EXP-03`: sequential/parallel và full/incremental ảnh hưởng đến thời gian, tài nguyên và tính đúng ra sao?

Tính đúng là cổng trước hiệu năng. Hai run chỉ được so tốc độ khi cùng snapshot, output contract và business rules, đồng thời schema, multiset theo grain, null, issue và lineage tương đương sau khi chuẩn hóa các trường kỹ thuật đã khai báo. Chênh lệch nghiệp vụ chưa xử lý sẽ chặn so sánh tốc độ.

## 2. Dữ liệu thực nghiệm

### Snapshot cơ sở E0

- Ba nguồn Việt Nam: CellphoneS, FPT Shop và Hoàng Hà.
- Điện thoại từ 08–14/12/2026.
- 1.848 request đã kiểm kê.
- Khoảng 174,43 MiB HTML gzip và 1,48 GB sau giải nén theo metadata đã quan sát.
- Input manifest phải ghi đường dẫn, `(source, market, request_id)`, URL, timestamp, HTTP status, `raw_sha256`, kích thước và SHA-256 của file SQLite.

### Snapshot mở rộng E1

Toàn bộ request daily có `category=smartphone` đến hết 15/12/2026. Trước khi chạy phải đóng băng manifest và đếm lại row/byte vì crawler có thể đã có dữ liệu ngày mới. Snapshot này dùng đánh giá scale trên dữ liệu thật, không thay số liệu hiện tại bằng ước lượng.

### Dữ liệu tổng hợp, nếu cần

Dữ liệu tổng hợp phải có seed, generator version, tỷ lệ trùng/thiếu/lỗi, phân bố kích thước và nhãn rõ. Nó chỉ kiểm tra scale/tải, không được dùng làm bằng chứng về chất lượng thị trường thật.

## 3. Hợp đồng output dùng chung

Hai nhánh A/B sinh cùng các bảng logic theo [DC-01…11](05-data-contracts.md), gồm request, evidence và `product`, `variant`, `offer`, `observation`, `daily_price`, `product_image`, `source_map`, `issue` và `processing_manifest`.

Các khóa và lineage tối thiểu:

- Request theo `(source, market, request_id)` và `raw_sha256`.
- Mọi output extraction ghi `parser_version`.
- `observation_id` ổn định theo request, locator, loại giá hoặc trạng thái và parser version.
- `daily_price` giữ FK đến observation được chọn.
- Ngày nghiệp vụ dùng `Asia/Ho_Chi_Minh` trong kế hoạch hiện tại và phải được ghi thành tham số thực nghiệm.

Đối chiếu dùng sort/canonicalization xác định và hash theo row/multiset. Chỉ so tổng số dòng là chưa đủ.

## 4. EXP-01 — Parser hiện tại và lxml + XPath

### Giả thuyết

Lxml có thể giúp selector rõ hơn và extraction DOM chính xác hơn, đặc biệt khi cần khoanh vùng sản phẩm chính. Tốc độ và RAM chưa biết. HTMLParser hiện tại là baseline hành vi.

### Các nhánh

| Nhánh | Parser | Quy tắc nghiệp vụ |
|---|---|---|
| P0 | `HTMLParser` hiện tại | Giữ nguyên |
| P1 | `lxml.html` + XPath | Giữ nguyên để đo thay công cụ |
| P2 | lxml + XPath theo nguồn | Bổ sung DOM fallback đã duyệt, báo riêng coverage tăng thêm |

Khi đối chiếu hai parser, so nội dung và vị trí nguồn, ánh xạ ID dẫn xuất từ phiên bản về khóa logic. Giữ bản đối chiếu ID gốc để kiểm toán. P0 và P1 phải cho output logic tương đương trước khi so hiệu năng. P2 là thí nghiệm chất lượng riêng vì thay đổi extraction rule.

### Ca kiểm tra bắt buộc

- JSON-LD dạng object, list và `@graph`.
- JSON lỗi, HTML encoding lỗi và body gzip lỗi.
- RSC chứa nhiều SKU/giá.
- Script nằm trong HTML comment.
- Trang có giá sản phẩm chính và giá sản phẩm liên quan.
- Trang Hoàng Hà ngừng kinh doanh nhưng vẫn có giá ở phần gợi ý.
- URL ảnh ở JSON-LD và `og:image` khác nhau.

### Chỉ số

Wall time, requests/s, p50/p95 thời gian mỗi request, peak RSS của process tree, số lỗi, coverage theo source/field, số mâu thuẫn, và kết quả review thủ công. Mỗi khác biệt P0/P1 phải có request ID và locator để điều tra.

## 5. EXP-02 — Spark + Parquet và Spark + Delta Lake

### Giả thuyết

Delta có thể giảm công sức và phạm vi ghi lại trong workload upsert/replay nhờ transaction log và MERGE. Parquet có thể đơn giản và nhanh hơn cho append/snapshot nhỏ. Cả hai đều có thể incremental; chưa có giả định phương án nào thắng.

### Workload chung

1. Full build E0 từ cùng Silver input hoặc từ raw khi đo end-to-end.
2. Append một ngày mới.
3. Chạy lại đúng batch vừa append.
4. Thêm late data vào một ngày cũ.
5. Replay parser cho riêng Hoàng Hà.
6. Thay business rule daily price rồi tái tạo phần Gold bị ảnh hưởng.
7. Mô phỏng dừng giữa ghi/publish và phục hồi.
8. Đọc snapshot trước và sau cập nhật để kiểm tra rollback/audit.

Parquet dùng manifest và snapshot publish được thiết kế tương đương về semantics. Delta dùng transaction log/MERGE khi phù hợp. Không so một nhánh append đơn giản với một nhánh làm thêm validation hoặc compaction.

### Chỉ số

- Wall time gồm và không gồm Spark startup.
- Bytes/files đọc và ghi, số file đầu ra, kích thước metadata/log.
- Rows/s, CPU, peak RAM, spill và disk usage.
- Số partition bị ảnh hưởng và thời gian publish/recovery.
- Số bản ghi mất, trùng, sai khóa; hash/multiset output.
- Độ phức tạp vận hành được ghi bằng bước/lỗi thực tế, không bằng cảm nhận.

## 6. EXP-03 — Full/Incremental × Sequential/Parallel

### Ma trận thực nghiệm

| ID | Phạm vi | Mức song song |
|---|---|---|
| X1 | Full | 1 worker/task slot |
| X2 | Full | N worker/task slot |
| X3 | Incremental | 1 worker/task slot |
| X4 | Incremental | N worker/task slot |

Chạy cùng một format trong mỗi nhóm so sánh rồi lặp lại với format còn lại nếu tài nguyên cho phép. `N` được thử theo máy, chẳng hạn 2/4/6, và phải ghi rõ CPU/RAM. Local nhiều worker chỉ chứng minh parallel trên một máy, không chứng minh scale-out.

### Kịch bản incremental

- Ngày mới bình thường.
- Chạy lại cùng input.
- Request từng lỗi nay thành công.
- Hash raw đổi với cùng request ID.
- Parser version đổi.
- Late data ở ngày cũ.

Incremental đạt tính đúng khi output nghiệp vụ tương đương full rebuild trên cùng snapshot, đồng thời lineage và issue cũng tương đương.

## 7. Quy trình chạy tái lập

1. Chọn snapshot, bảo đảm SQLite không đang được ghi, tạo input manifest và hash.
2. Ghi commit/code archive, schema version, parser version và config.
3. Ghi máy, OS, CPU, RAM, disk, Java, Spark, Python, lxml, Delta và filesystem/storage.
4. Tạo output directory mới cho từng run; không ghi đè raw hay run trước.
5. Chạy correctness fixture và cổng validation.
6. Chạy warm-up có nhãn riêng.
7. Chạy các lượt đo lặp với thứ tự được luân phiên; ghi rõ cache không kiểm soát được.
8. Thu metrics process tree, Spark event/stage metrics, I/O và output manifest.
9. Đối chiếu output với baseline, lưu diff theo key/locator.
10. Viết kết luận giới hạn đúng phạm vi workload và môi trường.

Duyệt số lượt và ngưỡng trước đợt đo chính thức theo mục 11. Nếu cần thử thời lượng, tách riêng lượt đó. Không tự gọi một lượt chạy là benchmark đại diện.

## 8. Acceptance Criteria và Test Case thực nghiệm

| ID | Tiêu chí |
|---|---|
| AC-EXP-01 | P0 và P1 dùng cùng rule cho output tương đương hoặc mọi khác biệt có phân loại và evidence |
| AC-EXP-02 | Full và incremental tạo kết quả nghiệp vụ tương đương trên cùng snapshot |
| AC-EXP-03 | Replay cùng input không tăng observation hay daily_price |
| AC-EXP-04 | Late data chỉ thay đổi entity/partition và aggregate phụ thuộc theo contract |
| AC-EXP-05 | Run lỗi không làm serving đọc output từng phần |
| AC-EXP-06 | Mỗi điểm daily_price truy được về observation, request và raw locator |

| ID | Test Case |
|---|---|
| TC-EXP-01 | Chạy P0/P1 trên fixture JSON-LD/RSC/DOM và đối chiếu multiset |
| TC-EXP-02 | Append ngày mới rồi chạy lại cùng batch |
| TC-EXP-03 | Full rebuild và incremental trên E0 tách 08–13 và 14/12 |
| TC-EXP-04 | Thêm late request vào ngày cũ và kiểm tra impact |
| TC-EXP-05 | Đổi parser version riêng Hoàng Hà và kiểm tra replay scope |
| TC-EXP-06 | Ngắt tiến trình ở giai đoạn ghi/publish rồi phục hồi |
| TC-EXP-07 | So output Parquet/Delta theo schema, key, null, issue và lineage |
| TC-EXP-08 | Chạy X1–X4 và ghi CPU/RAM/I/O/throughput cùng correctness gate |

## 9. Artifact bắt buộc của mỗi run

- `input_manifest` và hash.
- Config đã resolve, phiên bản code/parser/schema/dependency.
- Metrics theo stage và system metrics.
- Output manifest, schema và row/file/byte counts theo grain.
- Validation report và diff report.
- Trạng thái `SUCCESS` hoặc `FAILED`, thời điểm và lỗi.
- Ghi chú warm/cold cache, retry, outlier và giới hạn.

## 10. Điều chưa được kết luận

- Lxml nhanh hoặc chính xác hơn parser hiện tại.
- Delta hiệu quả hơn Parquet cho workload dự án.
- Parallel nhanh hơn sequential ở mọi quy mô.
- Incremental giảm bao nhiêu thời gian/byte I/O.
- Máy đơn hay cluster là kiến trúc cuối cùng.
- DuckDB, Spark SQL hay database khác là serving engine cuối cùng.

Mọi kết luận trên chỉ được cập nhật sau khi thực nghiệm hoàn tất, có artifact và qua review.

## 11. Bộ tham số đề xuất để tái lập lần thử đầu

- E0 chia theo ngày thư mục. Dựng 08–13/12 rồi thêm 14/12. Đối chứng là toàn bộ 08–14/12. Thử dữ liệu muộn riêng bằng cách giữ lại request HTTP 200 đầu tiên của Hoàng Hà ngày 10/12 theo thứ tự request_id, sau đó bổ sung đúng khóa đó. Mỗi kịch bản khôi phục từ cùng mốc, không cộng dồn ảnh hưởng giữa các thử nghiệm.
- E1 chia đến hết 14/12 và ngày 15/12 cho cả ba thị trường. Dùng bộ lọc category từ requests.payload_json. Đầu vào kỳ vọng 15.797 request trước khi lọc lỗi. Nếu có sai khác với [kiểm kê](02-data.md), lưu chênh lệch và lập snapshot mới trước khi so.
- Mẫu gán nhãn đề xuất gồm 30 request HTTP 200 mỗi nguồn E0. Chọn theo thứ tự SHA-256 của chuỗi khóa request chuẩn hóa có tiền tố seed 20261215, bổ sung riêng ca khó chưa có. Hai người gán nhãn độc lập theo trường và vị trí gốc, ghi bất đồng rồi duyệt lại. Báo riêng mẫu chọn trước và nhóm bổ sung. Tính precision = số trường đúng trên số trường đã trả, recall = số trường đúng trên số trường kỳ vọng. Mẫu số bằng 0 ghi không áp dụng.
- Mốc thử local đề xuất dùng cùng phiên bản Spark cho A/B, một và bốn slot, cùng giới hạn bộ nhớ, cùng số partition và cùng cách nạp. Thử 1 lượt làm nóng riêng rồi 5 lần đo mỗi nhánh, đảo thứ tự A/B theo lượt, xoay thứ tự X1–X4. Báo từng lần, trung vị và khoảng min–max. Không loại lần lỗi. Nếu đổi cấu hình sau chạy thử, ghi phiên bản giao thức mới và đo lại cả hai.
- Ưu tiên so cùng Silver để tách chi phí lưu trữ, sau đó đo từ raw tới phiên bản công bố. Với incremental, ghi chi phí tạo mốc riêng và cả tổng chi phí tích lũy. Với X1/X2 dựng lại toàn bộ trạng thái cuối. Với X3/X4 khởi đầu từ cùng bản đã dựng, báo cả chi phí tìm phần thay đổi. Tách byte HTML thực sự parse khỏi byte vật lý đọc và ghi.
- Để kết luận, trước hết loại kết quả sai hợp đồng hoặc thiếu bằng chứng phục hồi. So theo từng thao tác thêm, sửa, replay, đọc, phục hồi. Nếu Delta chỉ giảm thời gian sửa muộn nhưng tốn thêm khi nạp mới, ghi cả hai và yêu cầu tần suất nghiệp vụ trước khi quyết định. Nếu kết quả chưa phân biệt được hoặc thiếu nhánh đối chứng, giữ D03 và D07 mở.

## 12. Mở rộng EXP-02 và EXP-03 theo D15 · Chưa đo

| Phép thử | Giữ cố định | Thay đổi và đo lường |
|---|---|---|
| EXP-02, đọc lại sau khi tắt ứng dụng | Cùng đầu ra E0 và công thức đối soát | Ghi một phiên bản riêng, kết thúc ứng dụng A, mở ứng dụng B độc lập, đọc qua manifest. So schema, đa tập và hash bằng chứng. Không cần cache của A |
| EXP-02, kho dùng chung | Cùng máy xử lý, format, connector tương ứng đã ghi phiên bản, dữ liệu và truy vấn | Đổi nơi lưu. Đo byte mạng, thời gian đọc, ghi, công bố, số yêu cầu tới kho, chi phí và lỗi. Báo riêng độ bền do nhà cung cấp mô tả và kết quả tự kiểm tra |
| EXP-03, phân tán tính toán | Cùng kho dùng chung, snapshot, định dạng, parser và tài nguyên tổng nếu so cùng ngân sách | So một máy 4 slot và hai máy mỗi máy 2 slot. Ghi vị trí driver, executor theo host, phần cứng, RAM, shuffle, byte mạng, thời gian và sai khác đầu ra. Đo tăng tài nguyên riêng với hai máy 4 slot mỗi máy |
| BD-06, phục hồi | Cùng bản công bố trước thử và lô mới | Trong môi trường thử tách biệt, mô phỏng mất một executor rồi thử riêng lỗi kết nối kho. Đo thời gian phục hồi, số task làm lại, bản đọc được và số dòng mất hoặc trùng. Không tác động kho gốc |

Chỉ kết luận xử lý đa máy khi có bằng chứng task chạy trên các máy khác nhau. Kho dùng chung cần kiểm chứng riêng cơ chế phân bố và dự phòng. Nếu chỉ có máy đơn, ghi phần đa máy là chưa thực hiện. Không đổi nơi lưu cùng lúc với phép so Parquet và Delta.
