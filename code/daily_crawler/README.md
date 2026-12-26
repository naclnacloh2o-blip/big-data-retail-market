# Crawler hằng ngày thống nhất

Thư mục này là điểm chạy chung cho CellphoneS, Samsung Mỹ, Samsung Hàn, Apple Mỹ, Apple Hàn, FPT Shop, Hoàng Hà Mobile và Tiki. Mỗi lần chạy đọc danh sách URL sản phẩm đã thành công trước đây từ `sources.json`, kiểm tra `robots.txt`, rồi lưu toàn bộ dữ liệu của mỗi cửa hàng trong đúng **một file SQLite mỗi ngày**.

Các thành phần chính: `run_daily.py` điều phối theo nguồn, `collector.py` tải HTML và trích dữ liệu, `sources.json` chứa URL, `generate_sources.py` tạo danh sách URL từ lịch sử, và `export_csv.py` xuất dữ liệu khi cần. Bộ `test_*.py` kiểm tra runner và collector.

## Chạy

Kiểm tra kế hoạch mà không gọi mạng hoặc ghi dữ liệu:

```bash
python3 run_daily.py --dry-run
```

Chạy toàn bộ danh sách cho một ngày:

```bash
python3 run_daily.py --date 2026-11-04
```

Chạy một hoặc vài nguồn, hoặc thử ít URL trước:

```bash
python3 run_daily.py --date 2026-11-04 --source fptshop --source hoangha --limit 5
```

Dữ liệu mới được ghi vào `retail_market/data/<nguồn>/<YYYY-MM-DD>/daily.sqlite3`. Ví dụ FPT ngày 04/11 ghi vào `data/fptshop/2026-11-04/daily.sqlite3`. File này chứa HTML gzip, request, sản phẩm, giá, sự kiện chạy trùng và tóm tắt lượt chạy trong các bảng riêng.

Chạy lại cùng nguồn, URL và ngày đã thành công sẽ ghi sự kiện `duplicate_skipped`, không gửi request lần nữa. Request lỗi mạng, 401/403/429/5xx hoặc challenge vẫn được lưu vào cùng file nhưng nhả khóa idempotency để lần chạy thủ công sau có thể thử lại. Mỗi URL được ghi bằng một transaction SQLite đầy đủ: raw, request và kết quả parse cùng thành công hoặc cùng rollback.

## Xuất CSV khi cần

Crawler không tự tạo thêm CSV hằng ngày. Khi cần mở giá bằng Excel, chạy thủ công:

```bash
python3 export_csv.py ../../data/fptshop/2026-11-04/daily.sqlite3 fptshop-2026-11-04.csv
```

Mặc định lệnh xuất bảng `observations` (giá). Có thể thêm `--table requests` hoặc `--table products`. HTML thô nén nằm trong cột `requests.raw_gzip` của SQLite và không được đưa vào CSV.

Riêng Hoàng Hà, có thể xuất tồn kho theo cửa hàng từ khối `Địa chỉ còn hàng` trong HTML:

```bash
python3 export_store_stock.py ../../data/hoangha/2026-11-04/daily.sqlite3 ../../data/hoangha/2026-11-04/store_stock.csv
```

Công cụ chỉ xuất dòng nằm trong `data-store-stock` và `data-store-list`, có cả `data-sku-available`, địa chỉ và bằng chứng `Đang sẵn hàng`. Danh sách cửa hàng chung không gắn SKU không được coi là tồn kho.

`row_hidden` ghi lại thuộc tính `hidden` của từng dòng HTML. Giá trị `false` không chứng minh dòng thực sự hiển thị hoặc SKU đang được chọn; cần kiểm tra giao diện và biến thể trước khi coi là tồn kho có thể mua.

Để giải nén HTML thành các file `.html` có thể mở hoặc phân tích trực tiếp, xem [hướng dẫn xuất HTML](EXPORT_HTML.md). Mỗi file đi kèm một dòng URL trong `html_manifest.csv`.

## Cập nhật danh sách URL

Sau khi nhập thêm dữ liệu lịch sử vào `retail_market/data`, tạo lại danh sách bằng:

```bash
python3 generate_sources.py
```

Script chỉ lấy URL HTTPS đúng hostname và đường dẫn sản phẩm từ observation/request HTTP 200 hiện có. Query string được giữ nguyên vì Samsung Hàn dùng `modelCode` để chỉ biến thể. `sources.json` là danh mục lịch sử đã biết; runner không tự khám phá sản phẩm mới.

## Kiểm kê và loại trùng URL

Xem số URL duy nhất theo nguồn mà không ghi file:

```bash
python3 inventory_urls.py
```

Xuất danh mục theo nguồn và ngày để kiểm toán:

```bash
python3 inventory_urls.py --output ../../data/url_inventory.csv
```

Sau khi dữ liệu đã được sắp xếp, tạo một danh mục ngay trong từng ngày:

```bash
python3 inventory_urls.py --per-day
```

Mỗi dòng là một bộ `source + day + full URL`; query như `modelCode` và `spid` được giữ nguyên. Ngày được tính theo `Asia/Ho_Chi_Minh` từ thời điểm request, nên một run có tên UTC cuối ngày có thể thuộc ngày kế tiếp tại Việt Nam. Cột `successful_html` chỉ đúng khi log ghi HTTP 200, không có lỗi/challenge, có tham chiếu raw và kích thước raw lớn hơn 0. `evidence` giữ vị trí log hoặc SQLite hiện tại; `raw_references` giữ nguyên tham chiếu raw do crawler ghi, có thể là đường dẫn lịch sử trước khi dữ liệu được chuyển. Công cụ không xóa raw và không gộp hai URL khác nhau được cho là cùng sản phẩm.

## Quy tắc an toàn

- Chờ tối thiểu 3 giây giữa các request cùng hostname; CLI không cho đặt dưới 2 giây.
- Dừng riêng nguồn khi không đọc được robots, robots không cho phép URL, có 401/403/429, lỗi mạng, HTTP bất thường hoặc dấu hiệu CAPTCHA/challenge.
- `robots_http_status:<mã>` là lỗi HTTP khi tải robots, khác với `robots_disallowed` khi quy tắc robots từ chối URL. Request robots dùng cùng User-Agent với crawler.
- Chế độ daily không đi theo redirect. Response 3xx làm nguồn dừng để tránh truy cập URL đích chưa được kiểm tra `robots.txt`.
- Lệnh trả exit code `1` nếu bất kỳ nguồn nào phải dừng, giúp cron/CI nhận biết lượt crawl chưa hoàn tất. Ngày mặc định được tính theo `Asia/Ho_Chi_Minh`.
- Không xử lý CAPTCHA, không dùng proxy, không đăng nhập và không vượt cơ chế bảo vệ.
- Raw gzip, event, log, sản phẩm và giá nằm trong cùng file SQLite. SQLite dùng transaction và `synchronous=FULL`; file dữ liệu không bị ghi đè.
- Giới hạn request cùng hostname được chia sẻ trong một tiến trình chạy chung. Không chạy đồng thời hai lệnh `run_daily.py`; SQLite vẫn bảo vệ dữ liệu/idempotency nhưng hai tiến trình độc lập không chia sẻ đồng hồ rate-limit.
- Giá trích từ trang là bằng chứng trang tại thời điểm crawl, chưa phải giá checkout hoặc xác nhận tồn kho.

Parser chung đọc JSON-LD Product/Offer và các Product trong ProductGroup. Với Samsung Hàn, query `modelCode` được giữ nhưng một HTML có thể chứa nhiều biến thể; parser chưa xác thực binding giữa `modelCode`, biến thể và Offer. Không mặc định xem mọi observation là giá của biến thể được chọn hoặc tự động gộp theo SKU.

Apple Mỹ/Hàn: các trang iPhone đã lưu HTML nhưng parser hiện chưa trích được giá offer. Các kết quả chọn cửa hàng theo ZIP thử bằng trình duyệt là quan sát thủ công, không phải tính năng tự động của crawler; không suy tồn kho chi nhánh từ trạng thái giao hàng chung.

Trong tóm tắt lượt chạy, `completed` đếm phản hồi HTML HTTP 200 không phải challenge, không đảm bảo đã trích được sản phẩm hay giá. Xem `parser_errors` trong `requests.payload_json` và các bảng `products`, `observations` để kiểm tra kết quả parse. Parser mới chỉ áp dụng cho lần thu thập sau khi khởi động lại tiến trình; chạy lại cùng ngày sẽ bỏ qua URL đã lưu thành công, không tự parse lại dữ liệu cũ.

Hoàng Hà và các nguồn khác vẫn có giới hạn về quyền lưu/tái sử dụng dữ liệu được mô tả trong báo cáo gốc. Runner này chỉ thống nhất kỹ thuật thu thập; nó không tạo thêm quyền sử dụng nội dung.

## Kiểm thử

```bash
python3 -m unittest -v
```
