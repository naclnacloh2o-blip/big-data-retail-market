# 11 · Giải thích các lựa chọn công nghệ

**Câu hỏi mở đầu khi bảo vệ** — “Cô chọn một điểm trên biểu đồ. Em có thể chỉ ra giá đó từ đâu, vì sao dùng giá đó và nếu xử lý lại thì kết quả có thay đổi không?”

Bắt đầu từ câu hỏi này để giải thích lần lượt ngôn ngữ, thư viện, nơi lưu và cách kiểm tra. [Sổ quyết định](10-decisions.md) ghi trạng thái từng lựa chọn. **Cô chưa được ghi nhận là đã duyệt phương án nào.** Những phép đo sau đây là kế hoạch.

## 1. Từ yêu cầu đến công cụ

| Việc cần làm | Cơ chế và lý do xét dùng | Phương án khác, giới hạn và cách kiểm tra |
|---|---|---|
| Thu và đọc HTML nhiều cấu trúc | Python có sẵn bộ đọc SQLite, gzip, JSON và hỗ trợ gọi lxml. Có thể tái dùng các hàm theo website, viết ca thử bằng HTML lưu sẵn | Java hoặc Scala có thể xử lý trên JVM. Chuyển ngôn ngữ phải viết và kiểm tra lại parser. Đo chi phí parse, truyền dữ liệu và RAM trước khi đề xuất chuyển |
| Lấy giá cuối ngày và tính thống kê | SQL biểu diễn trực tiếp nhóm, thứ tự, khóa nối và bộ lọc. Dùng cùng dữ liệu mẫu kiểm tra kết quả | DataFrame API của Spark cũng biểu diễn được các phép này. Vòng lặp Python dễ minh họa với ít dòng nhưng phải tự xử lý nhóm và thứ tự |
| Thu theo nguồn và ngày | SQLite hiện gom request, log, quan sát và nội dung nén vào một file, truy vấn lại theo khóa bằng SQL | File gzip rời dễ mở từng trang nhưng cần catalog nối metadata. Nhiều máy cần cách truy cập chung hoặc bước xuất dữ liệu |
| Trích xuất | HTMLParser đang nhận sự kiện thẻ. lxml dựng cây để XPath tìm đúng vùng, sau đó bộ giải mã JSON mới đọc đối tượng | Dựng cây có chi phí RAM. EXP-01 giữ nguyên quy tắc khi thay parser, đo phần bổ sung DOM riêng |
| Xử lý bảng | Spark chia công việc thành task và phân phối tới executor. Dùng chung engine để tách ảnh hưởng của cách quản lý bảng | PyArrow và DuckDB hiện là mốc tham khảo trên một máy. Spark phải trả chi phí khởi động và trao đổi dữ liệu. EXP-03 đo thực tế |
| Truy vấn phục vụ | Pilot dùng FastAPI nhận bộ lọc, DuckDB truy vấn bảng đã chuẩn bị. Có thể tách xử lý nặng khỏi lúc người xem mở trang | Đo riêng truy vấn trực tiếp Spark và chi phí chuẩn bị bản phục vụ nếu có đủ hai nhánh. D09 chưa chốt |
| Điều phối và đo | Các script theo ngày hiện tách từng công đoạn. Manifest giúp kiểm tra đầu vào, phiên bản và kết quả. Đồng hồ và bộ lấy mẫu tiến trình đo thời gian, tài nguyên | Công cụ điều phối tập trung chỉ đáng cân nhắc khi cần theo dõi phụ thuộc, thử lại và vận hành nhiều công việc. Phép lấy mẫu có thể bỏ sót đỉnh RAM ngắn |

Python viết logic điều khiển và hàm xử lý HTML. PySpark là giao diện Python gọi Spark. Spark SQL có thể thực hiện các phép lọc, nối và tổng hợp trong engine. Nếu gọi hàm Python qua mapPartitions, cần tính cả chi phí chuyển dữ liệu và RAM tiến trình Python. **Chọn PySpark chưa chứng minh việc parse HTML đã được phân tán.** [Bản thử Spark cũ](../code/phase1_spark_delta/README.md) đọc Parquet sau parse.

## 2. So sánh ba kiến trúc bằng một tình huống

Giả sử sau 40 ngày cô yêu cầu bổ sung màu máy mà parser cũ bỏ sót. Nếu Silver còn SKU gắn màu và bằng chứng đủ rõ, có thể sửa ánh xạ từ Silver. Nếu chỉ HTML có màu, cần đọc lại phần raw bị ảnh hưởng. Tên kiến trúc không khôi phục được thông tin đã bỏ mất.

| Cách tổ chức | Áp dụng vào bài toán | Điều cần tự chứng minh |
|---|---|---|
| Data Warehouse | Mô hình phân tích gồm bảng sự kiện giá theo ngày và các chiều thời gian, cấu hình, cửa hàng. Có thể giữ raw riêng để tái xử lý | Khóa nối đúng, không nhân bản số tiền khi nối nhiều ảnh, truy vấn theo thời gian đáp ứng yêu cầu |
| Data Lake | Lưu HTML gzip, dữ liệu có cấu trúc, log và file cột cùng catalog chỉ rõ nguồn, phiên bản | Không đọc lẫn hai lần ghi, cập nhật an toàn bộ file và truy được nguồn |
| Data Lakehouse | Quản lý bảng trên kho file hoặc đối tượng với schema, giao dịch và phiên bản. Delta là ứng viên cho lớp bảng | Chi phí quản lý log, khả năng cập nhật và khôi phục trong môi trường đã chọn |

Bronze, Silver, Gold mô tả mức xử lý. Raw giữ bằng chứng, Silver giữ trường đã trích xuất, Gold trả lời câu hỏi nghiệp vụ. Có thể tổ chức Gold theo mô hình sự kiện và chiều trong cả hai nhánh. EXP-02 so hai cách quản lý bảng trên Spark. Kết quả không đại diện cho mọi Warehouse hay Lakehouse.

## 3. Phân biệt nơi lưu, định dạng và engine

Giả sử cần đọc giá 30 ngày cho một cấu hình. Kho lưu trữ giữ các byte. Parquet bố trí dữ liệu theo cột để engine có thể chỉ đọc các cột cần thiết. Nếu thống kê file và bộ lọc phù hợp, engine còn có thể bỏ qua một phần dữ liệu. Bản thân cột raw_gzip vẫn là byte nén. Muốn tìm giá bên trong phải giải nén và parse hoặc đọc giá đã trích ra trước đó. [Cấu trúc Parquet](https://parquet.apache.org/docs/overview/).

| Câu hỏi | A · Spark + Parquet | B · Spark + Delta Lake |
|---|---|---|
| Bản hiện hành gồm file nào? | Manifest của nhóm chỉ rõ tập file đã kiểm tra | Nhật ký giao dịch xác định phiên bản và file của từng bảng |
| Nạp ngày mới | Ghi dữ liệu mới rồi công bố manifest mới | Thêm dữ liệu bằng giao dịch của bảng |
| Sửa giá ngày cũ | Dựng lại đủ dữ liệu thuộc phần phải thay, tái dùng file giữ nguyên | Dùng điều kiện khớp khóa và MERGE khi phù hợp. Có thể vẫn phải đọc và ghi lại file chứa dòng đổi |
| Parser mới bỏ một giá gợi ý từng nhận nhầm | Thay tập quan sát cũ trong phạm vi đã xử lý lại | Phải loại bản ghi hết hiệu lực trong đúng phạm vi. MERGE chỉ thêm dòng sẽ để sót giá sai |
| Công bố nhiều bảng | Kiểm tra đầy đủ rồi đổi tham chiếu bản phục vụ | Vẫn cần công bố tập phiên bản bảng nhất quán cho dashboard |

[Delta MERGE](https://docs.delta.io/delta-update/) hỗ trợ diễn đạt cập nhật theo khóa. Mức tiết kiệm phụ thuộc dữ liệu, điều kiện khớp, kích thước file và phạm vi sửa. Muốn chứng minh lợi ích, giữ cùng storage và quy tắc, đo byte đọc/ghi, thời gian, số file thay và công sức phục hồi. Thử cả trường hợp chỉ thêm mới lẫn sửa dữ liệu cũ.

## 4. Khi nào cần nhiều máy?

[Kiểm kê đến 15/12](02-data.md) ghi nhận khoảng 16,13 GB nội dung điện thoại daily sau giải nén. Đây là tổng byte qua nhiều ngày. RAM cực đại phụ thuộc số trang đang giải nén đồng thời, kích thước cây HTML, bộ đệm và các bước nối, sắp xếp. Giữ một lô nhỏ cho phép thử trên một máy trước. [sqlite3.fetchmany](https://docs.python.org/3/library/sqlite3.html#sqlite3.Cursor.fetchmany) giới hạn số hàng trả về mỗi lần, không đặt trần số byte.

- **Song song** thay đổi số task chạy cùng lúc. **Tăng dần** thay đổi tập dữ liệu cần xử lý. Thử riêng từng yếu tố bằng X1–X4.
- **Tính toán phân tán** cần bằng chứng task chạy trên các host khác nhau. [Spark Driver và Executor](https://spark.apache.org/docs/4.0.1/cluster-overview.html) điều phối và thực hiện công việc. Có thể cùng đọc một kho dùng chung.
- **Lưu trữ phân tán** cần biết cơ chế phân bố dữ liệu và dự phòng khi node lưu trữ hỏng. Một thư mục mạng có thể chỉ có một máy chủ. Cache Spark phục vụ ứng dụng đang chạy, cần ghi kết quả ra kho bền vững để ứng dụng khác đọc lại.

### Các lựa chọn đang mở theo D15

| Ứng viên | Điểm đáng thử | Câu hỏi phải trả lời trước khi chọn |
|---|---|---|
| Ổ local, thư mục mạng NFS | Mốc một máy hoặc thử đọc chung đơn giản | Worker có đọc được cùng đường dẫn và cùng phiên bản? Có điểm lỗi tập trung không? |
| HDFS | Block, bản sao và khả năng đặt công việc gần dữ liệu | Có hạ tầng Hadoop hay nhu cầu nghiên cứu tính cục bộ đủ bù chi phí vận hành không? |
| Ceph, MinIO tự quản lý | Học cách vận hành kho đối tượng và phân phối dữ liệu | Phiên bản nào còn được hỗ trợ? Có đủ máy, đĩa, mạng và người vận hành để thử lỗi thật không? |
| S3, R2, Google Cloud Storage | Tách compute khỏi kho do nhà cung cấp quản lý | Kiểm tra connector, semantics ghi, vùng, hạn mức, phí thao tác, truyền dữ liệu và quyền trước khi thử |

Dung lượng HTML nén chỉ là một phần chi phí. Cộng thêm file trung gian, phiên bản, ảnh nếu có, thao tác liệt kê và bản sao. Chưa chọn dịch vụ, tài khoản hoặc nhà cung cấp. Xem [mục 10 của thiết kế](07-design.md) để tra cấu hình dự kiến và ví dụ.

## 5. Cách bảo vệ một lựa chọn

Ví dụ D05. “Trang Hoàng Hà có thể thông báo ngừng kinh doanh nhưng vẫn có số tiền trong thẻ gợi ý. Em muốn thử XPath để giới hạn việc tìm giá trong vùng bán đã kiểm chứng. Em so với HTMLParser trên cùng trang và quy tắc, đo sai giá, tỷ lệ tìm đúng, RAM và thời gian. Nếu chỉ thêm quy tắc DOM mới làm kết quả tốt lên thì em ghi lợi ích đó cho quy tắc.” Xem [API](12-libraries.md), [ví dụ đi qua code](14-walkthrough.md) và [EXP-01](08-experiments.md).
