# 04 — Catalog truy vấn phục vụ tra cứu giá điện thoại

**Trạng thái:** hợp đồng truy vấn logic để review trước khi chọn database phục vụ và viết API. SQL trong tài liệu chỉ là ví dụ biểu đạt ý định, chưa phải code triển khai hoặc benchmark đã đo.

## 1. Mục tiêu và nguyên tắc

Catalog gồm sáu truy vấn phục vụ trực tiếp UC-01, UC-02 và UC-03. Mỗi truy vấn phải:

- nhận `market` và ngày/phạm vi rõ ràng;
- không trộn tiền tệ;
- chỉ dùng giá có eligibility phù hợp với mục đích;
- giữ trạng thái thiếu dữ liệu thay vì điền giá;
- trả ID và trạng thái đủ để truy vết;
- sử dụng phân trang và thứ tự ổn định khi trả danh sách.

## 2. Mô hình bảng logic phụ thuộc

Tên bảng dưới đây mô tả hợp đồng logic. [Hợp đồng dữ liệu](05-data-contracts.md) quy định trường gốc. Bảng dưới là các trường sau phép chiếu phục vụ, có tên rút gọn.

- Dùng source làm source_id, display_name làm canonical_name, price_kind làm price_type, sale_condition làm condition, comparison_eligible làm eligible và ruleset_version làm rule_version. storage và ram định dạng từ số GB. identity_status của cấu hình lấy từ verification_status. Trạng thái bán chuyển sang chữ thường trong JSON.
- Nối nguồn, locator và tiền tệ từ bằng chứng và giá ngày. is_primary là cờ chọn ảnh theo BR-11. lifecycle_status tính cho thị trường/ngày đang xem, không loại cả model khi chỉ một cửa hàng ngừng bán.
- source_map chiếu entity_type, source_key, target_id, match_status, evidence_id. issue tách entity_ref thành loại và ID, dùng rule_id làm issue_code, status theo phiên bản xử lý. eligible của observation là kết quả kiểm tra trước khi chọn giá ngày.

| Bảng logic | Grain | Trường tối thiểu dùng cho catalog |
|---|---|---|
| `product` | Một model nội bộ | `product_id`, `canonical_name`, `brand`, `category`, `lifecycle_status` |
| `variant` | Một cấu hình của model | `variant_id`, `product_id`, `storage`, `color`, `ram`, `identity_status` |
| `offer` | Một chào bán theo nguồn/cửa hàng và cấu hình | `offer_id`, `variant_id`, `source_id`, `market`, `currency`, `price_type`, `condition`, `identity_status` |
| `observation` | Một lần quan sát offer | `observation_id`, `offer_id`, `observed_at_utc`, `price_amount`, `availability`, `eligible`, `request_id` |
| `daily_price` | Một offer trong một ngày nghiệp vụ và phiên bản quy tắc | `offer_id`, `business_date`, `observation_id`, `price_amount`, `availability`, `eligible`, `rule_version` |
| `product_image` | Một URL ảnh có bằng chứng | `image_id`, `product_id`, `variant_id`, `image_url`, `source_id`, `is_primary`, `evidence_locator` |
| `source_map` | Một định danh nguồn ánh xạ tới entity nội bộ | `source_id`, `source_entity_type`, `source_entity_id`, `internal_id`, `mapping_status`, `evidence` |
| `issue` | Một vấn đề dữ liệu/entity/run | `issue_id`, `entity_type`, `entity_id`, `issue_code`, `severity`, `status` |

### Quy ước ngày và tiền tệ

`observed_at_utc` luôn giữ UTC. `business_date` đang được **đề xuất** tính theo `Asia/Ho_Chi_Minh` cho cả Việt Nam, Mỹ và Hàn Quốc để đồng nhất lịch vận hành. Đây là câu hỏi mở cần review vì ngày địa phương của nguồn có thể khác.

Các truy vấn danh sách và so sánh luôn giới hạn trong một `market` và một `currency`. Phiên bản đầu không quy đổi tiền.

## 3. Q-01 — Tìm và liệt kê model theo ngày

| Thuộc tính | Nội dung |
|---|---|
| Use case | UC-01 |
| Input | `q?`, `business_date`, `market`, `brand?`, `source_id?`, `min_price?`, `max_price?`, `availability?`, `sort`, `page`, `page_size` |
| Output | Một dòng mỗi `product_id`, ảnh đại diện, tên, “giá từ”, `variant_id`, cấu hình, nguồn, tiền tệ, trạng thái và biến động |
| Phụ thuộc | `product`, `variant`, `offer`, `daily_price`, `product_image`, `issue` |

Quy tắc

- “Giá từ” lấy `min(price_amount)` trong offer giá thường, còn hàng và đủ điều kiện theo BR-02.
- Nếu `source_id` được chọn, chỉ xét nguồn đó.
- Model hết hàng có thể xuất hiện nhưng không có `starting_price_amount` dùng cho xếp giá rẻ.
- Tìm kiếm không được biến hai `product_id` chưa có mapping xác minh thành một model.

Đề xuất lọc khoảng giá gồm cả hai biên trên giá từ của model sau lọc nguồn. Khi chọn trùng giá, lấy cặp đại diện đầu tiên theo source_id, variant_id và offer_id. Biến động đề xuất bằng 100 × (giá D − giá D−1) / giá D−1 trên cùng offer đại diện ở ngày D. Trả null nếu mẫu số thiếu, bằng 0 hoặc không đủ điều kiện. Hai mức giá từ của hai cấu hình khác nhau không tạo thành một cặp. Với mọi kiểu sắp xếp, giá trị thiếu xếp cuối, trường hợp hòa dùng tên và ID để phân trang ổn định.

Giá trị `sort`

| Giá trị | Thứ tự |
|---|---|
| `price_asc` | Giá từ tăng dần, `null` cuối; tie-break `canonical_name`, `product_id`. |
| `price_desc` | Giá từ giảm dần, `null` cuối. |
| `change_asc` | Phần trăm biến động tăng dần, chỉ trên cặp giá hợp lệ theo BR-08. |
| `change_desc` | Phần trăm biến động giảm dần, chỉ trên cặp giá hợp lệ theo BR-08. |
| `name_asc` | Tên chuẩn hóa, rồi `product_id`. |

Ví dụ input

```json
{
  "q": "iphone 17",
  "business_date": "2026-12-14",
  "market": "VN",
  "sort": "price_asc",
  "page": 1,
  "page_size": 24
}
```

Ví dụ output rút gọn

```json
{
  "rows": [
    {
      "product_id": "P001",
      "name": "iPhone 17",
      "image_url": "https://example.invalid/image.jpg",
      "starting_price_amount": 23990000,
      "currency": "VND",
      "starting_variant": {"storage": "256GB", "color": "Đen"},
      "source_id": "cellphones",
      "availability": "in_stock",
      "change_percent": -2.04
    }
  ],
  "as_of_date": "2026-12-14",
  "market": "VN"
}
```

Giá trị chỉ minh họa hợp đồng, không phải kết quả đã xác minh.

Ca biên cần kiểm thử

- Giá thấp nhất là offer hết hàng.
- Hai model cùng tên nhưng chưa xác minh mapping.
- Một model có giá USD và KRW ở hai thị trường.
- `change_percent` thiếu một vế so sánh.
- Nhiều sản phẩm bằng giá cần phân trang ổn định.

## 4. Q-02 — Lấy chi tiết model và lựa chọn cấu hình

| Thuộc tính | Nội dung |
|---|---|
| Use case | UC-02 |
| Input | `product_id`, `business_date`, `market` |
| Output | Model, ảnh đại diện, các variant, tổ hợp lựa chọn hợp lệ và trạng thái dữ liệu |
| Phụ thuộc | `product`, `variant`, `product_image`, `source_map`, `issue` |

Truy vấn trả từng `variant_id` độc lập. UI có thể xây dựng các nút dung lượng/màu từ tập variant, nhưng chỉ cho phép tổ hợp thực sự tồn tại. Variant `identity_status=unclear` vẫn có thể được trả với cảnh báo và không được trộn vào variant khác.

Ví dụ output rút gọn

```json
{
  "product_id": "P001",
  "name": "iPhone 17",
  "primary_image_url": "https://example.invalid/image.jpg",
  "variants": [
    {"variant_id": "V001", "storage": "256GB", "color": "Đen", "ram": null},
    {"variant_id": "V002", "storage": "512GB", "color": "Đen", "ram": null}
  ],
  "warnings": []
}
```

Ca biên cần kiểm thử

- Ảnh chỉ gắn model và ảnh gắn đúng màu.
- Cấu hình thiếu màu hoặc dung lượng.
- Mapping liên nguồn còn `candidate`.
- Model đã ngừng kinh doanh nhưng có lịch sử.

## 5. Q-03 — Lấy giá theo cửa hàng của một cấu hình

| Thuộc tính | Nội dung |
|---|---|
| Use case | UC-02 |
| Input | `variant_id`, `business_date`, `market`, `price_type?` |
| Output | Các offer/daily price theo cửa hàng, tiền tệ, loại giá, điều kiện, trạng thái hàng và cảnh báo |
| Phụ thuộc | `variant`, `offer`, `daily_price`, `observation`, `issue` |

Mỗi offer/loại giá là một dòng. Giá thường và giá có điều kiện không được gộp. Kết quả mặc định ưu tiên giá thường còn hàng, rồi tên nguồn và `offer_id` để ổn định thứ tự.

Ca biên cần kiểm thử

- Hai giá cùng số tiền nhưng khác điều kiện mua.
- Giá bằng 0 kèm hết hàng.
- Giá thiếu tiền tệ hoặc cấu hình chưa chắc chắn.
- Cùng offer có nhiều observation trong ngày.

## 6. Q-04 — Lấy sản phẩm liên quan

| Thuộc tính | Nội dung |
|---|---|
| Use case | UC-02 |
| Input | `product_id`, `business_date`, `market`, `limit` mặc định 6 |
| Output | Thẻ model tương tự Q-01, không chứa chính model đang xem |
| Phụ thuộc | Kết quả Q-01 hoặc view tương đương, `product`, `daily_price`, `product_image` |

Thuật toán hiện là **đề xuất** theo BR-10:

1. Lấy “giá từ” hợp lệ của model đang xem.
2. Xét model khác trong cùng thị trường/tiền tệ với giá từ trong ±20%.
3. Ưu tiên cùng thương hiệu, sau đó khoảng cách giá tuyệt đối, tên và `product_id`.
4. Nếu model gốc không có giá hợp lệ, chỉ xét cùng thương hiệu và đánh dấu cơ sở gợi ý.

Ca biên cần kiểm thử

- Không đủ 4 model trong khoảng ±20%.
- Model nguồn thiếu giá hợp lệ.
- Không trộn USD, KRW và VND.
- Không trả model ngừng kinh doanh mặc định.

## 7. Q-05 — Lấy lịch sử giá theo ngày

| Thuộc tính | Nội dung |
|---|---|
| Use case | UC-03 |
| Input | `variant_id`, `market`, `source_ids[]`, `date_from`, `date_to`, `price_type` mặc định `regular` |
| Output | Chuỗi theo cửa hàng gồm ngày, giá, tiền tệ, trạng thái, `observation_id`, eligibility và issue summary |
| Phụ thuộc | `offer`, `daily_price`, `observation`, `issue` |

Quy tắc

- Mỗi offer có tối đa một daily price cho một `business_date` và `rule_version` hiện hành.
- Không sinh dòng giá cho ngày không có daily price. API nên trả `coverage` hoặc dải ngày để UI tạo khoảng trống.
- Nhiều cửa hàng được trả thành các chuỗi riêng. Tách theo offer_id nếu cùng cửa hàng có nhiều seller hoặc điều kiện. Với nhiều chuỗi, missing_dates thuộc từng chuỗi.
- Observation gần nhất trong ngày chỉ được chọn khi cùng offer và đủ điều kiện theo BR-03.
- Mỗi điểm trả `observation_id` để truy vết.

Ví dụ output rút gọn

```json
{
  "variant_id": "V001",
  "currency": "VND",
  "date_from": "2026-12-10",
  "date_to": "2026-12-12",
  "series": [
    {
      "source_id": "fptshop",
      "points": [
        {"date": "2026-12-10", "price_amount": 20000000, "availability": "in_stock", "observation_id": "O10"},
        {"date": "2026-12-12", "price_amount": 19000000, "availability": "in_stock", "observation_id": "O12"}
      ]
    }
  ],
  "missing_dates": ["2026-12-11"]
}
```

Ca biên cần kiểm thử

- Thiếu ngày giữa hai điểm.
- Giá niêm yết nhưng hết hàng.
- Một offer thay đổi giá nhiều lần trong ngày.
- Bổ sung dữ liệu muộn cho ngày cũ.
- `date_from > date_to` hoặc khoảng vượt giới hạn API.

## 8. Q-06 — Tính thống kê lịch sử

| Thuộc tính | Nội dung |
|---|---|
| Use case | UC-03 |
| Input | Cùng bộ lọc với Q-05 |
| Output | Theo từng chuỗi offer/cửa hàng gồm giá gần nhất, thấp nhất, cao nhất, trung bình, số điểm hợp lệ và khoảng thời gian thực tế |
| Phụ thuộc | Tập daily price hợp lệ của Q-05 |

Quy tắc

- Thống kê và so sánh riêng từng chuỗi cấu hình–offer/cửa hàng–loại giá. Phiên bản đầu không gộp các cửa hàng thành một chuỗi thống kê.
- Chỉ daily price còn hàng và đủ điều kiện được tính. Điểm hết hàng vẫn xuất hiện trong lịch sử Q-05 với trạng thái và observation gốc.
- `average_price = sum(price_amount) / valid_point_count`; giữ tổng và số lượng trong xử lý tăng dần để tránh cộng trung bình đã làm tròn.
- “Giá gần nhất” dùng điểm có `business_date` lớn nhất, rồi observation mới nhất nếu cần phân giải.
- Không có điểm hợp lệ thì các giá trị trả `null`, `valid_point_count=0` và lý do.
- Median hoặc dự báo giá chưa nằm trong phiên bản đầu.

Ca biên cần kiểm thử

- Khoảng chỉ có một điểm.
- Toàn bộ điểm hết hàng hoặc không đủ điều kiện.
- Hai nguồn cùng ngày và cùng giá.
- Dữ liệu muộn làm thay đổi min, max hoặc latest.

## Bộ dữ liệu kiểm tra liên truy vấn

Ví dụ giả định, đơn vị triệu VND. P1 có V1 đen 256 GB và V2 trắng 512 GB, ảnh A1. Tại ngày D, cửa hàng A bán V1 giá 20, hôm trước 25. B báo V1 hết hàng dù niêm yết 18. V2 ở A có giá 24. P2 cùng hãng giá 22, P3 giá 30. Giả sử mọi liên kết đã duyệt, giá thường và còn hàng trừ trường hợp nêu rõ.

| Lời gọi | Kết quả mong đợi |
|---|---|
| Q-01 tại VN, ngày D, giá tăng dần | P1 từ 20 ở A, giảm 20%, rồi P2 giá 22, P3 giá 30 |
| Q-02 với P1 | Ảnh A1, hai cấu hình V1 và V2. Không có bản đen 512 GB |
| Q-03 với V1 ngày D | A giá 20, B hết hàng. Không xếp 18 là giá mua |
| Q-04 với P1 | Chỉ P2 trong khoảng 16–24, loại chính P1 |
| Q-05 với V1 tại A từ D−1 đến D | Hai điểm 25 rồi 20, mỗi điểm có ID quan sát |
| Q-06 cùng tham số | Hai điểm, gần nhất 20, thấp nhất 20, cao nhất 25, trung bình 22,5 |

## 9. Tiêu chí nghiệm thu catalog truy vấn

| ID | Tiêu chí |
|---|---|
| QC-01 | Q-01 đến Q-06 có test fixture với output dự kiến ở mức multiset và thứ tự khi có `ORDER BY`. |
| QC-02 | Mỗi giá hiển thị từ Q-01, Q-03 và Q-05 truy được về `observation_id`, request và raw evidence. |
| QC-03 | Kết quả full processing và incremental processing tương đương trên cùng snapshot, rule version và input. |
| QC-04 | Chạy lại cùng input không tăng số dòng logic của `observation` hoặc `daily_price`. |
| QC-05 | Query không trộn tiền tệ và không forward-fill ngày thiếu. |
| QC-06 | Benchmark chỉ được báo sau khi chốt snapshot, môi trường, cache/warm-up, concurrency và tính đúng đầu ra. |

## 10. Câu hỏi mở trước khi thiết kế API vật lý

1. BR-09 dùng ngày Việt Nam cho mọi thị trường hay dùng ngày địa phương từng nguồn?
2. BR-08 so biến động với ngày lịch liền trước hay observation hợp lệ gần nhất trước đó?
3. Giới hạn tối đa cho khoảng lịch sử và kích thước trang là bao nhiêu?
4. Khi model có mapping liên nguồn chưa duyệt, UI ẩn hay hiển thị candidate kèm cảnh báo?

