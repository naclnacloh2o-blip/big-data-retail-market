# 15 · Câu hỏi bảo vệ và cách tự kiểm tra

**Cách luyện** — Che cột trả lời, nói lại bằng lời của mình rồi mở đúng bằng chứng. Khi cô hỏi tiếp, chỉ ra một ví dụ làm cách giải đơn giản nhất bị sai. Phân biệt điều đã quan sát, điều dự kiến và điều chưa đo.

## 1. Trình bày trong một phút

“Nhóm em theo dõi giá điện thoại theo ngày tại Việt Nam, Mỹ và Hàn Quốc. Người xem chọn một model, cấu hình và thị trường rồi xem lịch sử từng cửa hàng bằng nguyên tệ. Vấn đề khó là một trang có thể có nhiều giá hoặc chỉ còn giá của sản phẩm gợi ý. Em phải giữ bằng chứng của từng trường và phân biệt giá niêm yết với khả năng mua. Với dữ liệu đã lưu, nhóm dự kiến đo cách xử lý phần phát sinh, kiểm tra chạy lại và phục hồi. Hai phương án Spark dùng Parquet và Spark dùng Delta phải trả cùng kết quả trước khi nhóm so chi phí. Hiện chưa có kết luận chọn kiến trúc.”

## 2. Mỗi quyết định có thể bị hỏi gì?

| Mã | Câu hỏi của cô | Ý trả lời và bằng chứng cần mở |
|---|---|---|
| D01 | Đồ án Big Data nằm ở đâu nếu giao diện chỉ có hai màn hình? | Giao diện tạo sáu truy vấn thực tế. Phần cần đánh giá là khối lượng phải đọc lại, khả năng mở rộng, độ trễ và phục hồi đúng. Mở [BD-01…06](06-requirements.md) |
| D02 | Vì sao một mã model chưa đủ để vẽ biểu đồ? | Hai bản 256 và 512 GB dùng chung product_id nhưng khác variant_id. Giá còn phụ thuộc cửa hàng, seller và điều kiện của offer. Xem [DC-03…08](05-data-contracts.md) |
| D03 | Vì sao chưa chọn Lakehouse? | Cần so mốc chỉ thêm mới với mốc có sửa cũ và phục hồi trên cùng dữ liệu. Chỉ phân tầng Bronze/Silver/Gold chưa chứng minh tính giao dịch. Mở [chương 11](11-technology.md) |
| D04 | Python xử lý được theo lô, dùng Spark để làm gì? | Python hiện giúp đọc SQLite và bóc HTML. Spark cho phép thay đổi số tác vụ và phân phối xử lý. Phải đo cả thời gian khởi động và truyền dữ liệu. Với lô nhỏ có thể chậm hơn. Xem [X1–X4](08-experiments.md) |
| D05 | XPath có biến HTML thành JSON không? | lxml dựng cây. XPath tìm nội dung script. JSON-LD đã có trong trang. json.loads giải mã chuỗi đó. Chỉ ra từng kiểu dữ liệu trong [chương 12](12-libraries.md) |
| D06 | Tại sao không lấy mọi chuỗi kết thúc bằng “đ”? | Trong 245 lượt Hoàng Hà của mẫu E0, 112 trang thiếu giá qua parser hiện tại có thông báo ngừng kinh doanh. Giá ở vùng gợi ý có thể thuộc máy khác. Xem [ví dụ nguồn](02-data.md) |
| D07 | Dùng Delta thì khỏi parse lại tất cả phải không? | Manifest và phiên bản quyết định trang nào phải parse. MERGE chỉ hỗ trợ cập nhật bảng. Khi parser bỏ một giá sai, thao tác chỉ thêm mới vẫn để lại dòng sai. Xem [thiết kế A/B](07-design.md) |
| D08 | Chạy song song có đồng nghĩa chạy ít việc hơn? | Chia 580 trang cho bốn task vẫn có thể đọc 580 trang. Tăng dần mới chọn phần phát sinh. Đo số request đã parse độc lập với số task. Xem [EXP-03](08-experiments.md) |
| D09 | Vì sao có Spark rồi còn thử DuckDB? | Thời gian xử lý theo lô khác độ trễ tra một model. So cùng Q-01…06 trên cùng phiên bản, tính thêm chi phí cập nhật bản phục vụ. [Q-05 và Q-06](04-queries.md) |
| D10 | Nếu máy tắt sau khi ghi file thì sao? | Bản dự kiến dùng đầu ra tạm và manifest. Khi chưa xác nhận đầy đủ, người xem đọc bản trước. Sau khởi động, kiểm tra phần đã ghi và thử lại an toàn. Cần chạy TC-BD-06 mới xác nhận được |
| D11 | Kết quả thử tháng 11 đã đủ chọn engine chưa? | Chưa. Spark đọc 580 request đã qua parse, hai đường đo khác công việc và thứ tự truy vấn. Mở [báo cáo gốc](../documents/reports/ket_qua_thu_spark_delta_duckdb_20261115.md) |
| D12 | Cùng model ở Mỹ và Việt Nam có gọi giá thấp nhất chung được không? | Bản đầu lọc thị trường và nguyên tệ riêng. Chưa có đối chiếu phiên bản quốc tế, tỷ giá, thuế và phí. Xem [Q-01](04-queries.md) |
| D13 | Nếu thẻ hiển thị giá từ, khi bấm vào thấy giá cao hơn thì giải thích sao? | Thẻ cần nêu cấu hình và nguồn tạo giá. Kiểm tra xem người xem đã đổi màu, dung lượng, ngày hay cửa hàng chưa. Nếu mọi điều kiện giống nhau thì đối chiếu hai truy vấn trên cùng snapshot |
| D14 | Em đã được duyệt đến bước nào? | Chỉ nêu phần có căn cứ trong [phiếu duyệt](10-decisions.md#d14). Hướng thử, quyền chạy và kết quả nghiệm thu được ghi riêng |
| D15 | Chạy bốn executor trên Mac có chứng minh cluster nhiều máy không? | Cần log host thực hiện task, vị trí dữ liệu và cấu hình vật lý. Đọc lại sau khi dừng Spark chứng minh khả năng lưu bền trong phép thử, chưa chứng minh dự phòng khi mất máy lưu trữ. Xem [phép đo mở rộng](08-experiments.md) |

## 3. Ba bài tập lần theo dữ liệu

### A. Cùng giá, khác ngày

Giả lập hai request R1 và R2 cùng cửa hàng, đúng cấu hình, cùng hash, cùng giá 20 triệu ở hai ngày liên tiếp. Sau đó nạp lại R2 một lần với cùng phiên bản đã xử lý thành công.

1. Có bao nhiêu lần thu gốc, quan sát và điểm biểu đồ nếu mỗi request chỉ có một giá đủ điều kiện?
2. Nếu dùng hash làm khóa duy nhất sẽ sai ở đâu?
3. Nếu lần thu R2 hôm sau hết hàng thì điều gì phải đổi?

**Tự chấm** — Hai lần thu, hai quan sát, hai điểm trong ví dụ ban đầu. Nạp lại R2 không thêm quan sát. Khóa hash duy nhất sẽ làm mất một ngày. Ở biến thể hết hàng, giữ quan sát và trạng thái nhưng không xếp giá mua của R2. Nội dung có thể đổi hash khi trạng thái thay đổi. Tra [request_key và raw_sha256](13-fields.md).

### B. Từ giá thô đến giá xuất hiện trên thẻ

Mẫu HONOR 400 tại CellphoneS ghi giá 11.490.000 VND kèm OutOfStock. Hãy chỉ ra hàm giải nén, hàm kiểm tra hash, vị trí trường giá trong HTML, khóa để nối ngày và điều kiện đưa vào xếp hạng.

**Tự chấm** — Lần theo [chương 14](14-walkthrough.md) từ requests.raw_gzip đến gzip.decompress rồi SHA-256 của body. Giá JSON-LD ở offers.price, tình trạng ở offers.availability. Giữ locator và giá gốc. Hiển thị hết hàng và loại khỏi giá từ. Nếu không chứng minh được cấu hình hoặc seller thì giữ trạng thái nghi vấn. Mã phụ thuộc request của pilot chưa đủ để khẳng định cùng offer qua nhiều ngày.

### C. Đọc báo cáo đo lường

Dữ liệu **giả định để luyện tính**. Cùng tập cuối, chạy toàn bộ một slot mất 120 giây, bốn slot mất 45 giây. Chạy tăng dần bốn slot từ mốc đã có mất 9 giây.

| Câu hỏi | Cách tính |
|---|---|
| Tăng tốc nhờ song song ở nhánh full? | 120 / 45 ≈ 2,67 lần |
| Hiệu suất theo bốn slot? | 2,67 / 4 ≈ 66,7% |
| Tiết kiệm thời gian nhờ incremental ở bốn slot? | (45 − 9) / 45 = 80% cho lần cập nhật, chưa tính chi phí dựng mốc |
| Nếu so 120 với 9 thì sao? | Hai yếu tố cùng đổi. Không thể gán toàn bộ chênh lệch cho Spark hay incremental |
| Nếu kết quả 9 giây thiếu một ngày? | Không đạt đối soát. Tìm chênh lệch theo khóa, số lần xuất hiện, lỗi và bằng chứng trước khi kết luận |

## 4. Câu hỏi đào sâu về giới hạn

- **16,13 GB lớn hơn 16 GiB RAM chưa?** 16.130.805.502 byte tương đương khoảng 15,02 GiB. Tổng byte HTML điện thoại chưa vượt 16 GiB. Tổng mọi nhóm daily khoảng 21,06 GB lớn hơn 16 GiB, nhưng xử lý theo lô vẫn có thể khả thi. Cần đo RAM cực đại, cả tiến trình Python và JVM, để kết luận.
- **Tại sao riêng Samsung KR có nhiều quan sát?** Một tài liệu có thể chứa nhiều biến thể. [Bảng kiểm kê](02-data.md) có 89.893 dòng quan sát cũ và 2.543 body cho nguồn này. Chưa thể suy ra từng ấy máy duy nhất.
- **Làm sao biết hai parser cùng trả lời sai?** Có bộ nhãn độc lập, kiểm tra cả giá đúng cấu hình và trạng thái. Hai chương trình đồng ý chỉ chứng minh tính nhất quán giữa chúng.
- **Nếu thiếu ngày D−1 có tính phần trăm bằng 0 không?** Theo BR-08 đang đề xuất thì trả thiếu dữ liệu. 0% chỉ phù hợp khi có hai giá hợp lệ bằng nhau. Duyệt cả ngày nghiệp vụ BR-09 trước khi đo.
- **Nếu cô hỏi chi phí cloud?** Mở số byte nén, cộng dự toán file dẫn xuất, ảnh, bản sao, phiên bản, lượt đọc ghi và truyền dữ liệu. Kiểm tra điều kiện giá tại thời điểm chọn. Chưa có dự toán được duyệt hay nhà cung cấp được chọn.

## 5. Phiếu tự kiểm tra trước khi trình

Chọn ngẫu nhiên một trường trong [chương 13](13-fields.md) và một ca trong [ma trận](09-traceability.md). Tự giải thích trong 90 giây với bốn tiêu chí sau.

- [ ] Chỉ ra dữ liệu đến từ đâu, kiểu, đơn vị và trường hợp thiếu.
- [ ] Nêu được hàm, tham số, kết quả trung gian và một cách làm khác.
- [ ] Đưa ra ví dụ khiến cách làm đơn giản bị sai, cùng ca kiểm tra tương ứng.
- [ ] Chỉ ra bằng chứng đã có, phần chưa đo và điều kiện để thay đổi lựa chọn.

Nếu chưa trả lời được mục nào, ghi câu hỏi và ví dụ cần bổ sung vào phiếu D14 trước khi đề nghị duyệt phần đó.
