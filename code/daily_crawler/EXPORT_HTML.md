# Xuất HTML từ SQLite

File `daily.sqlite3` giữ nguyên phản hồi HTML trong cột `requests.raw_gzip`; SQLite chỉ đóng gói HTML, log và dữ liệu parse vào cùng một file.

Để xuất HTML của một nguồn/ngày thành các file mở trực tiếp bằng trình duyệt hoặc BeautifulSoup:

```bash
python3 export_html.py ../../data/fptshop/2026-11-04/daily.sqlite3 ../../data/fptshop/2026-11-04/html_export
```

Thư mục kết quả có một `.html` cho mỗi response đã lưu và `html_manifest.csv` nối tên file với URL, thời gian, HTTP status và SHA-256. Lệnh kiểm tra gzip và SHA-256 trước khi ghi, đồng thời từ chối ghi vào thư mục đã có nội dung để tránh ghi đè.
