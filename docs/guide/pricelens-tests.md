# PriceLens · Biên bản kiểm thử Full48

Kiểm thử ngày 28–29/12/2026 trên macOS, Python 3.12.13, DuckDB 2.0.1, FastAPI 0.168.5, Node.js 24.16.0, Chrome và Playwright 1.66.1. Nguồn là gói `Gold_Nhom9_Full48_20261228`, Silver `v000002`, con trỏ `full48_20261228T080609Z-421cf4218a1670e8`. Trạng thái `LOCAL_PREVIEW`.

## Kết quả chạy

| Phần kiểm tra | Kết quả |
|---|---|
| `check_dashboard_bundle.py` | Đạt. 8 bảng, 477 ảnh được xác minh, 0 giá hợp lệ thiếu ảnh |
| pytest toàn dự án | 21 ca đạt, gồm 16 ca PriceLens và 5 ca có sẵn |
| Ruff | Các tệp Python bổ sung đạt kiểm tra |
| npm ci, typecheck, ESLint, build Vite | Đạt. Build bao gồm font và Swagger UI cục bộ |
| Khởi động một lệnh | Đạt tại 8000. Thử thêm thư mục serving trống trên 18090, trang chủ, health, products, OpenAPI, tài nguyên Swagger trả 200 |
| Chrome 1440 × 900, 1366 × 768, 390 × 844 | Cả ba kích thước đạt. Đã thu 15 ảnh gồm trang chủ, chi tiết, phân tích, danh mục ngày khuyết và biểu đồ Samsung US |
| Công bố bản mới | Sai hash hoặc ngắt trước khi thay con trỏ giữ nguyên bản cũ. Thử 16 truy vấn với 4 luồng, chuyển sang bản sao kiểm thử, ghim phiên bản cũ và quay lại thành công |

## Đối chiếu dữ liệu

- Có 18.739 quan sát Silver, 17.100 dòng ngày, 11.289 giá hợp lệ và 449 khoảng giá. Tất cả `comparison_eligible` đều false, tất cả `price_rank` đều NULL.
- VN ngày 22/12 có 114 thẻ. So khớp toàn bộ bộ ba khóa model, offer và giá giữa hai trang API và macro `products_on`. Chrome xác nhận số kết quả, giá đầu danh sách, 20 thẻ trang đầu, lưới 5 cột desktop và 2 cột mobile.
- iPhone 17 256 GB Tím Oải Hương ngày 14/12 khớp SQL, API và trang chi tiết. Hoàng Hà 27.990.000 ₫, CellphoneS 28.990.000 ₫. FPT Shop 28.490.000 ₫ có network và preview_rank trống, hiển thị riêng. Ngày 30/11 có hai nguồn cùng hạng thử nghiệm 1.
- Ngày 26/11 tại VN không có quan sát. Q-01 mặc định trả 0 thẻ. Khi bật nội suy, 134 điểm đủ hai ngày liền kề cho 111 thẻ sản phẩm. iPhone 17 tại Hoàng Hà được ước tính 27.990.000 ₫. CellphoneS thiếu giá ngày 25/11 nên giữ trống. Ngày sau thiếu delta. Q-06 đối chiếu số ngày hợp lệ, min, max, trung bình, giá gần nhất của từng nguồn bằng SQL riêng. Khi cả kỳ thiếu giá, n bằng 0 và giá trị thống kê trống.
- Samsung US `sku:SM-S741ULGAXAA` có giá ngày 17/11 và 19/11 lần lượt 549,99 và 499,99 USD. Ngày 18/11 ước tính 524,99 USD. Kiểm tra được cả hai ID đầu vào ngay cả khi chọn duy nhất ngày 18/11. Ngày 19/11 vẫn có delta NULL. Đã kiểm tra trạng thái hết hàng, giá trả góp KR, khoảng giá Apple US/KR, truy vấn nhầm thị trường và việc tách đơn vị tiền.
- Trong 274 dòng ngày thiếu currency, 270 dòng ngừng bán và 4 dòng chưa xác định trạng thái. Đã kiểm tra truy vết ngày ngừng bán khi giá và tiền tệ trống.
- Kiểm tra đúng tập observation_id của tín hiệu theo từng cửa sổ 30 và 45 ngày so với SQL. Cả hai cửa sổ cùng cho 39 lượt trong bản này. Ngưỡng IQR bằng Q1 − 1,5 × (Q3 − Q1), tối thiểu 10 giá hợp lệ trong cửa sổ trước D, giá D dưới ngưỡng và thấp hơn trung vị ít nhất 10%. Nhãn theo Gold, bao gồm bước loại dữ liệu đáng ngờ trước khi xét giảm giá.

| Thị trường | Khoảng ngày nghiệp vụ | Ngày có quan sát | Giá hợp lệ | Lượt giảm bất thường 30 ngày | Chuỗi bị ảnh hưởng |
|---|---|---:|---:|---:|---:|
| VN · VND | 04/11–22/12 | 48 | 7.659 | 35 | 16 |
| US · USD | 04/11–21/12 | 39 | 1.642 | 4 | 2 |
| KR · KRW | 04/11–22/12 | 48 | 1.988 | 0 | 0 |

Mỗi màn hình phân tích dùng một thị trường. Tổng 39 lượt thuộc 18 chuỗi trên cả ba thị trường.

## Kiểm tra dữ liệu thiếu

So sánh phép nối hai ngày cách nhau đúng 2 ngày với truy vấn độc lập dùng `lead` trên `daily_price` theo `offer_id`. Toàn bộ 1.019 kết quả khớp về mã chuỗi, ngày, giá và hai ID bằng chứng. VN có 297 điểm, US có 612 và KR có 110. Số này đếm điểm giá ước tính theo chuỗi, không phải số ngày lịch. Giá ước tính không thay đổi 39 tín hiệu đã kiểm tra.

Trong 11.289 dòng giá hợp lệ, 5.705 dòng thiếu RAM, 7.133 thiếu mạng, 122 thiếu dung lượng và 1.710 thiếu màu. Các tập có thể giao nhau. Có 8.393 dòng chưa có mã ứng viên. Cả 11.289 dòng đều có ảnh, request_id, raw_sha256 và evidence_locator. Xem [từ điển theo bảng](pricelens-schema.md) để phân biệt các số trên với số NULL của toàn bộ dữ liệu.

## Trình duyệt và ảnh chụp

Kiểm tra tìm kiếm có gợi ý và điều hướng bằng bàn phím, lọc Apple/FPT Shop, quay lại danh sách, chọn màu và bộ nhớ Galaxy Z Fold8 Ultra, giá iPhone, xem bằng chứng, chuyển kỳ 7 ngày và toàn kỳ, lọc nguồn và chuyển cửa sổ phân tích. Kiểm tra thêm lịch bị khuyết, máy hết hàng, khoảng giá và đổi thị trường. Chrome mở đủ 10 thao tác API trong Swagger. Trong các luồng đã chạy, không ghi nhận lỗi console, lỗi trang, phản hồi HTTP từ 400 trở lên hoặc phụ thuộc HTTP khác origin. Ảnh trong các màn hình chụp giải mã được, trang không tràn ngang.

Sau khi xem ảnh đã chỉnh chiều cao banner laptop, cách chọn sản phẩm trên banner, bố cục bảng thống kê trên mobile, cách ghi mức giảm so trung vị và phân biệt ngày khuyết với hết hàng. Chạy lại kiểm thử trên bản đã build.

Ảnh nằm trong `.serving/screenshots/` với tên `catalog-<rộng>x<cao>.png`, `detail-<rộng>x<cao>.png` `analysis-<rộng>x<cao>.png`, `estimates-<rộng>x<cao>.png` và `samsung-<rộng>x<cao>.png`. Trang chủ và danh mục ngày thiếu chụp đúng khung nhìn. Chi tiết và phân tích chụp toàn trang. Ảnh Samsung chụp riêng phần lịch sử. Ảnh có nội dung sản phẩm nên được lưu cục bộ ngoài Git.

## Lặp lại

Hoàn thành [cài đặt](../../apps/dashboard/README.md). Chạy ở thư mục gốc, điều chỉnh GOLD_ROOT nếu giải nén ở vị trí khác.

```bash
export GOLD_ROOT="$PWD/.serving/Gold_Nhom9_Full48_20261228"
uv run --frozen python scripts/check_dashboard_bundle.py "$GOLD_ROOT"
uv run --frozen --extra dev --extra delta pytest -q
uvx ruff check src/retail_lakehouse/serving/{api,queries,versions}.py tests/test_pricelens.py
(cd apps/dashboard && npm ci && npm run typecheck && npm run lint && npm run build)
./scripts/pricelens
```

Trong Terminal thứ hai, với Google Chrome đã cài trên Mac, chạy từ thư mục gốc.

```bash
(cd apps/dashboard && npm run test:e2e)
```

Có thể đặt `DEMO_URL=http://127.0.0.1:8001/` cho cổng khác. Các ca tích hợp cần gói Full48, pytest bỏ qua các ca phụ thuộc dữ liệu nếu không tìm thấy thư mục gói. Ca chuyển phiên bản dùng bản sao của cùng dữ liệu trong thư mục tạm. Chưa thử một đợt Gold mới có nội dung khác.

**Phạm vi xác minh**. Đã thử Chrome với ba kích thước khung nhìn trên Mac. Chưa kiểm tra kết nối từ Windows thực tế hoặc thiết bị di động vật lý. Gói không có kho HTML gốc để đối chiếu lại nội dung thô. API trả mã băm và vị trí bằng chứng theo Silver.
