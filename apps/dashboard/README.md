# PriceLens · Dashboard lịch sử giá điện thoại

PriceLens chạy trên máy có gói Gold. FastAPI phục vụ giao diện đã build, API và Swagger qua cùng cổng. Trình duyệt dùng ảnh, font, biểu đồ và thư viện Swagger cục bộ. Sau khi cài đặt, phần demo chỉ cần máy chủ này. Liên kết mở cửa hàng cần Internet.

- [Schema, ERD và số NULL của từng cột](../../docs/guide/pricelens-schema.md)
- [Kết quả nghiệm thu và các lệnh kiểm thử](../../docs/guide/pricelens-tests.md)
- [Quy tắc của gói bàn giao](../../docs/guide/06-khanh-dashboard.md)

## Cài lần đầu trên Mac

Chạy từ thư mục gốc repository. Cần Python 3.12, uv, Node.js 22.13+ hoặc 24 và npm. Bản kiểm thử dùng Node.js 24.16.0. Máy chỉ xem website cần trình duyệt. Dashboard đọc trực tiếp DuckDB nên có thể để HDFS, Spark và crawler ở nguyên trạng thái hiện tại.

Nếu chưa giải nén, dùng lệnh sau cho gói trong Downloads. Cờ `-n` giữ nguyên tệp đã có.

```bash
mkdir -p .serving
unzip -n "$HOME/Downloads/Gold_Nhom9_Full48_20261228.zip" -d .serving
export GOLD_ROOT="$PWD/.serving/Gold_Nhom9_Full48_20261228"
```

Nếu đã giải nén ở nơi khác, đổi `GOLD_ROOT` thành đường dẫn tuyệt đối tới thư mục chứa `runs/`. Giữ cả `runs/gold_images/files/` và `runs/gold_local/full48_20261228T080609Z/`.

```bash
uv sync --frozen --extra dev --extra delta
uv run --frozen python scripts/check_dashboard_bundle.py "$GOLD_ROOT"
.venv/bin/python -m retail_lakehouse.serving.versions "$GOLD_ROOT"
(cd apps/dashboard && npm ci && npm run build)
```

## Mở demo bằng một lệnh

```bash
./scripts/pricelens
```

Mở [PriceLens](http://127.0.0.1:8000/), [phân tích](http://127.0.0.1:8000/?tab=analysis), [Swagger](http://127.0.0.1:8000/docs), [OpenAPI JSON](http://127.0.0.1:8000/openapi.json) hoặc [tình trạng dịch vụ](http://127.0.0.1:8000/api/health). Dừng bằng Ctrl+C trong Terminal đang chạy lệnh. Nếu cổng đã có PriceLens, mở trang trực tiếp. Có thể chọn cổng khác bằng `PRICELENS_PORT=8001 ./scripts/pricelens`.

Script dùng phiên bản đã công bố. Lần đầu khi chưa có con trỏ, script nhận `GOLD_ROOT` hoặc đường dẫn mặc định ở trên. Khi thiếu `dist/index.html`, script cài dependency và build. Sau khi sửa giao diện chạy lại `(cd apps/dashboard && npm run build)` rồi tải lại trang. Khi phát triển, để backend ở 8000 và chạy `(cd apps/dashboard && npm run dev)` trong Terminal khác để dùng Vite với proxy `/api`.

### Kịch bản trình bày

1. Mở trang chủ VN ngày 22/12/2026. Đổi màu hoặc dung lượng của Galaxy Z Fold8 Ultra để xem giá và lịch sử thay đổi.
2. Mở [iPhone 17 Tím Oải Hương ngày 14/12](http://127.0.0.1:8000/?day=2026-12-14&product=p_426320f91b13f21e61c14d6d&variant=v_d6b3f0c293eecde628a69b10). Đối chiếu ba nguồn. FPT Shop thiếu mạng nên được tách riêng. Bấm tên cửa hàng trên chú giải biểu đồ để ẩn hoặc hiện đường giá.
3. Xem [ngày 26/11](http://127.0.0.1:8000/?day=2026-11-26) và chọn máy có nhãn **Ước tính**. Mở **Quan sát theo ngày** để xem hai giá dùng tính trung bình. Bỏ chọn **Hiện điểm ước tính** để xem các khoảng đứt trên biểu đồ.
4. Sang **Phân tích biến động**, thử lọc hãng, nguồn, thay cửa sổ 30/45 và bấm **Truy vết dữ liệu**. Chọn Hoa Kỳ hoặc Hàn Quốc để xem tiền tệ và khoảng giá Apple.

## Xem từ Windows qua Tailscale hoặc LAN

Mặc định máy chủ chỉ lắng nghe trên `127.0.0.1`. API demo chưa có đăng nhập. Chỉ mở trên địa chỉ riêng của mạng nhóm tin cậy trong lúc trình bày. Có thể giữ demo local ở 8000 và mở thêm phiên dưới đây trên cổng 8001.

**Tailscale**. Kết nối hai máy vào cùng tailnet. Chạy trong Terminal ở gốc dự án trên Mac.

```bash
IP=$(/Applications/Tailscale.app/Contents/MacOS/Tailscale ip -4)
echo "$IP"
PRICELENS_HOST="$IP" PRICELENS_PORT=8001 ./scripts/pricelens
```

Trên Windows mở `http://100.85.95.37:8001/` nếu IP in ra vẫn là `100.85.95.37`. Nếu IP thay đổi, dùng IP mới. Bổ sung `/docs` để xem Swagger.

**LAN**. Cho hai máy vào cùng mạng. Trên Mac, tìm địa chỉ IPv4 của Wi-Fi trong Cài đặt hệ thống → Mạng. Với giao diện Wi-Fi `en0` có thể dùng các lệnh sau.

```bash
IP=$(ipconfig getifaddr en0)
echo "$IP"
PRICELENS_HOST="$IP" PRICELENS_PORT=8001 ./scripts/pricelens
```

Mở `http://<IPv4-của-Mac>:8001/` trên Windows. Nếu không vào được, kiểm tra URL `/api/health` bằng chính IP đó trên Mac. Từ PowerShell dùng `Test-NetConnection 100.85.95.37 -Port 8001` với đúng IP vừa chọn. Kiểm tra quyền kết nối đến của ứng dụng Python trên Mac và quyền truy cập giữa hai máy trong tailnet hoặc LAN. Dừng phiên chia sẻ bằng Ctrl+C.

## Thiết kế và hợp đồng API

- DuckDB 2.0.1 mở bằng `read_only=True` theo từng request đồng bộ. [queries.py](../../src/retail_lakehouse/serving/queries.py) dùng tham số SQL và danh sách sắp xếp cố định. [api.py](../../src/retail_lakehouse/serving/api.py) dùng FastAPI, Pydantic và Uvicorn. Mã truy vấn tận dụng các bảng Gold đã tính sẵn.
- React + TypeScript, Vite và Tailwind CSS phục vụ hai tab. TanStack Query dùng khóa gồm bộ lọc và phiên bản. ECharts cho biểu đồ nhiều chuỗi, tooltip, bật tắt và điểm bấm truy vết. Be Vietnam Pro và Lucide cài qua npm. Vite chia riêng thư viện biểu đồ khỏi mã ứng dụng.
- Ngày theo ISO `YYYY-MM-DD`. Mặc định lấy ngày cuối của thị trường. VN dùng VND và Asia/Ho_Chi_Minh, US dùng USD và America/New_York, KR dùng KRW và Asia/Seoul. Khoảng ngày bao gồm hai đầu, tối đa 366 ngày và nằm trong kỳ của thị trường. Giá chưa đủ điều kiện là `null`.
- Lỗi tham số trả 422. ID hoặc phiên bản chỉ định không tồn tại trả 404. Chưa có phiên bản hiện hành trả 503. Đọc `X-Data-Version` từ phản hồi JSON hoặc `data_version` ở meta. Gửi lại `version` khi muốn nhất quán giữa nhiều request.

| GET | Chức năng và tham số chính |
|---|---|
| `/api/products` | Q-01. `market`, `business_date`, `q`, `brand`, `source`, `storage`, `ram`, `color`, `network`, `availability`, `min_price`, `max_price`, `sort`, `page`, `page_size` từ 1 đến 100. Lọc nguồn trước khi lấy giá từ, áp hai biên sau đó. |
| `/api/products/{id}` | Q-02. Dùng `local_product_id`, trả ảnh và tổ hợp quan sát. Thiếu ngày thì giữ cấu hình và bỏ giá của ngày khác. |
| `/api/variants/{id}/offers` | Q-03. Dùng `selection_id`, tức ứng viên hoặc `offer_id` riêng. `items` chứa các chào bán của lựa chọn. `unranked` liệt kê riêng nguồn thiếu mạng để tham khảo. |
| `/api/products/{id}/related` | Q-04. Tối đa 4 model khác trong ±20% giá cùng ngày, thị trường và tiền tệ. Ưu tiên cùng hãng. Thiếu giá tham chiếu trả danh sách trống. |
| `/api/variants/{id}/history` | Q-05. `date_from`, `date_to`, `source` lặp được, `window_days` 30 hoặc 45. Trục ngày liên tục, chuỗi tách theo offer. `NO_OBSERVATION` đánh dấu ngày khuyết. |
| `/api/variants/{id}/stats` | Q-06. Cùng phạm vi Q-05. Mỗi chuỗi có ngày đầu/cuối thực, số điểm hợp lệ, giá gần nhất, min, max và trung bình. Nếu n bằng 0 thì `reason=NO_VALID_PRICE`. |
| `/api/anomalies` | Nhãn `ANOMALY_DROP` của Gold, theo thị trường, ngày, nguồn, hãng và cửa sổ. `total` đếm lượt, `affected` đếm offer riêng. |
| `/api/evidence/{observation_id}` | Tham chiếu Silver gồm ID yêu cầu, SHA-256 nội dung, locator, URL, ngày và phiên bản parser. `raw_available=false` vì gói không kèm HTML gốc. |
| `/api/meta` | Phiên bản, thị trường, tiền tệ, lịch ngày có thật, giá trị bộ lọc. |
| `/api/health` | Tình trạng đọc DuckDB, số dòng ngày, phiên bản và chế độ. |

Ảnh được lấy bằng `/api/images/{sha}` theo danh sách tệp đã xác minh. Không nhận đường dẫn từ trình duyệt. Danh mục loại các trang thiếu dòng máy và liên kết có cờ `offer_url_mismatch`. Khoảng giá từ `dashboard_ranges` và trả góp nhà mạng được gắn nhãn riêng. Bộ lọc khoảng tiền áp dụng cho giá hiển thị, gồm giá ước tính khi bật nội suy.

### Xử lý trường thiếu

- Trang tra cứu và gợi ý gửi `include_estimates=true` tới Q-01. Để đối chiếu macro Gold, bỏ tham số này. Q-02, Q-03 và Q-05 luôn trả trường `estimate` riêng. Khi thiếu quan sát ở ngày D, hệ thống tính `(giá D−1 + giá D+1) / 2` bằng hai giá thường hợp lệ trên cùng chuỗi, cùng nguồn, người bán, cấu hình, thị trường và đồng tiền. Truy vấn đọc hai ngày kề trong toàn bộ phiên bản, kể cả khi người xem chỉ chọn D.
- `estimate.price` chứa kết quả. `previous_price`, `next_price`, `previous_id`, `next_id` cho phép kiểm tra hai đầu vào. Dấu ≈, hình thoi và nét đứt phân biệt giá ước tính. Có thể tắt các điểm này ở phần lịch sử. Ngày giá theo thị trường có thể khác ngày thu thập. Hộp truy vết hiển thị cả hai.
- Giá quan sát, mã quan sát và hạng tại ngày thiếu vẫn là NULL. Giá thực tế luôn được ưu tiên khi lấy đại diện. Giá ước tính không xác nhận còn hàng và không tham gia xếp hạng, thống kê giá thực, biến động ngày hoặc phát hiện bất thường. Đây là nội suy hồi cứu có sử dụng ngày tiếp theo.
- Không nội suy khi thiếu liên tiếp, thiếu một đầu vào, đã có quan sát bị loại, hết hàng, ngừng bán, đặt trước, trả góp hay chỉ có khoảng giá. Các thông số RAM, bộ nhớ, mạng và màu thiếu được đánh dấu chưa rõ trong chi tiết. Thiếu định danh cấu hình thì giữ chuỗi riêng theo offer. Chỉ có thể bổ sung các thuộc tính đó khi có bằng chứng xác minh.

**Giới hạn bản LOCAL_PREVIEW**. `comparison_eligible=false`, `price_rank=NULL`. `preview_rank` biểu thị so sánh thử nghiệm trên ứng viên. Chưa có `source_map VERIFIED` để kết luận giá rẻ nhất thị trường. Ảnh ở cấp model nên có thể khác màu chọn. Các tín hiệu giảm giá là kết quả thống kê. Đường dẫn cửa hàng phản ánh trang hiện tại, bằng chứng lịch sử nằm ở kho gốc của nhóm.

## Công bố bản mới và quay lại bản trước

Giữ riêng mỗi gói đã giải nén trong thư mục bất biến. [versions.py](../../src/retail_lakehouse/serving/versions.py) kiểm tra SHA-256 theo manifest và ảnh, tên bảng, số dòng, khóa, điều kiện giá và mạng. Khi đạt, chương trình ghi `versions/<mã>-<16 ký tự đầu SHA-256 DuckDB>/_VALIDATED` và dùng `os.replace` thay `current_version.json` trong `SERVING_DIR` (mặc định `.serving/`). Bản cũ vẫn cần tồn tại tại đường dẫn đã công bố. Giao diện ghim phiên bản tới khi tải lại trang.

```bash
# Gói mới phải có cùng hợp đồng LOCAL_PREVIEW và thư mục runs/gold_local/<mã>
.venv/bin/python -m retail_lakehouse.serving.versions "$NEW_GOLD_ROOT" --version "$NEW_GOLD_VERSION"
# Quay lại gói Full48 đã kiểm tra
.venv/bin/python -m retail_lakehouse.serving.versions "$GOLD_ROOT" --version full48_20261228T080609Z
```

Chạy `scripts/check_dashboard_bundle.py` cho đúng bản Full48 bàn giao vì script có mã băm cố định. Gói khác phải có manifest tương ứng. Không ghi dữ liệu vào Git. Giữ `.serving/`, ảnh chụp, tệp ZIP, DuckDB, `node_modules/` và `dist/` ngoài phần commit.
