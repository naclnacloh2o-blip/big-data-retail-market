# 03 — Đặc tả nghiệp vụ tra cứu và lịch sử giá điện thoại

**Trạng thái:** bản đặc tả để người dùng rà soát và trình giảng viên duyệt theo [D14](10-decisions.md#d14) trước khi triển khai.  
**Phạm vi:** điện thoại tại Việt Nam, Mỹ và Hàn Quốc. Giá được hiển thị bằng nguyên tệ của thị trường, chưa quy đổi tỷ giá, thuế hoặc vận chuyển.  
**Mục tiêu:** cung cấp hai màn hình và ba use case tập trung vào tìm sản phẩm, xem giá theo cấu hình/cửa hàng và theo dõi lịch sử giá theo ngày.

## 1. Thuật ngữ và trạng thái bằng chứng

| Thuật ngữ | Nghĩa dùng trong đặc tả |
|---|---|
| Model | Dòng sản phẩm người dùng nhận biết, ví dụ iPhone 17. Một model là một trang chi tiết và có một `product_id` nội bộ. |
| Cấu hình | Biến thể của model, tối thiểu phân biệt dung lượng và màu; RAM được lưu và dùng đối chiếu khi cả hai nguồn cùng có. |
| Offer | Một chào bán của một cửa hàng, gắn với cấu hình, điều kiện mua và thị trường. |
| Observation | Một lần quan sát giá hoặc trạng thái hàng tại một thời điểm. |
| Daily price | Giá đại diện trong ngày của cùng offer, được chọn theo BR-03. |
| Đủ điều kiện | Bản ghi đã xác định đủ cấu hình, cửa hàng, loại giá và tiền tệ để tham gia hiển thị hoặc so sánh tương ứng. |

Việc “mỗi model có một mã” là hợp đồng nghiệp vụ mục tiêu. Dữ liệu hiện tại chưa có mapping liên nguồn đã được xác minh đầy đủ. Hệ thống không được tự ghép chỉ dựa trên tên gần giống.

## 2. Actor và màn hình

### ACT-01 — Người xem giá

Người xem có quyền đọc, muốn tìm điện thoại, xem giá tại một ngày, chọn cấu hình và theo dõi lịch sử giá. Phiên bản đầu chưa đặc tả đăng nhập, lưu danh sách yêu thích hoặc nhận thông báo.

### Hai màn hình

| ID | Màn hình | Nội dung chính |
|---|---|---|
| UI-01 | Danh sách sản phẩm | Tìm kiếm, lọc, chọn ngày, sắp xếp và các thẻ model. |
| UI-02 | Chi tiết sản phẩm | Ảnh, thông tin model, lựa chọn cấu hình, giá theo cửa hàng, biểu đồ lịch sử, thống kê và sản phẩm liên quan. |

## 3. Use case

### UC-01 — Tìm kiếm và duyệt sản phẩm theo ngày

| Thuộc tính | Nội dung |
|---|---|
| Actor | ACT-01 |
| Mục tiêu | Tìm được model điện thoại và biết mức “giá từ” hợp lệ tại ngày đã chọn. |
| Điểm bắt đầu | Người dùng mở UI-01. |
| Điều kiện trước | Có snapshot phục vụ đã được publish cho ít nhất một thị trường/ngày. |
| Kết quả | Danh sách model khớp điều kiện được hiển thị, mỗi model xuất hiện một lần. |

Luồng chính

1. Hệ thống chọn ngày có dữ liệu đã publish gần nhất làm mặc định.
2. Người dùng nhập tên hoặc model, rồi chọn thị trường, thương hiệu, cửa hàng, khoảng giá hay ngày.
3. Người dùng chọn sắp xếp theo giá hoặc mức biến động.
4. Hệ thống chỉ xét các giá đủ điều kiện trong cùng thị trường, ngày và tiền tệ.
5. Mỗi model được hiển thị một lần với ảnh đại diện, tên, “giá từ”, cấu hình/cửa hàng tương ứng, biến động so với ngày trước và trạng thái hàng.
6. Người dùng chọn một thẻ để mở UI-02.

Ngoại lệ và trường hợp biên

- Không có giá đủ điều kiện trong ngày thì vẫn có thể hiện model với nhãn “Chưa có giá hợp lệ”, nếu model thuộc catalog đã publish.
- Model chỉ có offer hết hàng không tham gia xếp hạng giá rẻ. Thẻ có thể hiện “Hết hàng”.
- Ngày không có snapshot được hiển thị là không có dữ liệu. Hệ thống không dùng giá ngày khác để lấp.
- Các tiền tệ không được trộn trong một phép sắp xếp. Người dùng phải ở trong một thị trường/tiền tệ cụ thể.
- Nếu không có cặp giá hợp lệ của ngày chọn và ngày trước thì biến động là “Chưa đủ dữ liệu”.

### UC-02 — Xem chi tiết và chọn cấu hình

| Thuộc tính | Nội dung |
|---|---|
| Actor | ACT-01 |
| Mục tiêu | Xem đúng cấu hình, ảnh và giá theo từng cửa hàng tại ngày đã chọn. |
| Điểm bắt đầu | Người dùng chọn một model từ UI-01 hoặc mở đường dẫn chi tiết. |
| Điều kiện trước | `product_id` tồn tại trong snapshot phục vụ. |
| Kết quả | UI-02 thể hiện cấu hình và offer mà dữ liệu có thể chứng minh, cùng cảnh báo cho phần chưa rõ. |

Luồng chính

1. Hệ thống hiển thị tên model và ảnh đại diện.
2. Hệ thống hiển thị các lựa chọn dung lượng, màu và RAM nếu có.
3. Người dùng chọn một tổ hợp cấu hình hợp lệ.
4. Hệ thống liệt kê giá theo từng cửa hàng tại ngày đã chọn, kèm trạng thái hàng và loại giá.
5. Khi người dùng đổi cấu hình hoặc ngày, giá và lịch sử phía dưới được truy vấn lại theo cùng lựa chọn.
6. Cuối trang, hệ thống hiển thị 4–6 sản phẩm liên quan khi đủ dữ liệu.

Ngoại lệ và trường hợp biên

- Tổ hợp cấu hình không tồn tại bị vô hiệu hóa hoặc không xuất hiện.
- Thiếu màu, dung lượng hoặc RAM được ghi “Chưa rõ”; không tự gộp với cấu hình đã biết.
- Nhiều giá có điều kiện khác nhau được hiển thị riêng và có nhãn điều kiện.
- Giá DOM chỉ được dùng khi thuộc vùng bán của đúng sản phẩm và đã xác định cấu hình, loại giá, tiền tệ.
- URL ảnh hỏng không làm hỏng trang. Hệ thống dùng ảnh dự phòng và giữ URL gốc để kiểm tra.
- Không có sản phẩm liên quan thì ẩn khu vực này.

### UC-03 — Theo dõi lịch sử giá

| Thuộc tính | Nội dung |
|---|---|
| Actor | ACT-01 |
| Mục tiêu | Quan sát giá của đúng cấu hình theo ngày và cửa hàng. |
| Điểm bắt đầu | Người dùng đang ở UI-02 và đã chọn cấu hình. |
| Điều kiện trước | Cấu hình tồn tại trong danh mục. Khoảng trống hoàn toàn vẫn là kết quả hợp lệ. |
| Kết quả | Biểu đồ và bảng lịch sử phản ánh các ngày có dữ liệu, khoảng trống, trạng thái hàng và thống kê. |

Luồng chính

1. Hệ thống mặc định chọn 30 ngày kết thúc tại ngày đang xem.
2. Người dùng chọn 7 ngày, 30 ngày, toàn bộ hoặc một khoảng tùy chọn.
3. Người dùng chọn một hoặc nhiều cửa hàng thuộc cùng thị trường.
4. Hệ thống trả daily price của đúng cấu hình, offer và cửa hàng.
5. Mỗi cửa hàng được biểu diễn thành một chuỗi riêng; ngày thiếu dữ liệu để trống.
6. Người dùng xem giá gần nhất, thấp nhất, cao nhất và trung bình của từng chuỗi cấu hình–cửa hàng–loại giá trên các điểm còn hàng, đủ điều kiện.
7. Mỗi điểm giá có thể truy về observation và bằng chứng gốc qua chức năng kiểm tra dữ liệu nội bộ.

Ngoại lệ và trường hợp biên

- Hết hàng được biểu diễn là trạng thái trên lịch sử. Giá niêm yết kèm hết hàng không được dùng để gọi là giá mua hiện tại, xếp giá rẻ hoặc tính thống kê giá.
- Ngừng kinh doanh giữ lịch sử cũ và không sinh giá giả cho ngày sau.
- Ngày crawl lỗi, HTTP lỗi hoặc parser không tìm được giá được ghi là thiếu dữ liệu hoặc issue theo nguyên nhân.
- Nhiều observation trong ngày của cùng offer dùng observation hợp lệ gần nhất theo BR-03. Các observation gốc vẫn được giữ.
- Không đủ dữ liệu để tính một thống kê thì trả `null` cùng trạng thái giải thích, không trả số 0.

## 4. Functional requirements

| ID | Use case | Yêu cầu |
|---|---|---|
| FR-01.01 | UC-01 | Hệ thống phải tìm model theo tên hoặc model token. |
| FR-01.02 | UC-01 | Hệ thống phải lọc theo ngày, thị trường, thương hiệu, cửa hàng và khoảng giá. |
| FR-01.03 | UC-01 | Hệ thống phải sắp xếp giá tăng/giảm và biến động tăng/giảm trong cùng tiền tệ. |
| FR-01.04 | UC-01 | Hệ thống phải hiển thị một thẻ cho mỗi model, gồm ảnh, “giá từ”, cấu hình, cửa hàng và trạng thái. |
| FR-02.01 | UC-02 | Hệ thống phải hiển thị thông tin và ảnh đại diện của model. |
| FR-02.02 | UC-02 | Hệ thống phải cho chọn các tổ hợp cấu hình thực sự tồn tại. |
| FR-02.03 | UC-02 | Hệ thống phải hiển thị giá theo cửa hàng, ngày, trạng thái và điều kiện mua. |
| FR-02.04 | UC-02 | Hệ thống phải hiển thị sản phẩm liên quan khi đủ dữ liệu. |
| FR-03.01 | UC-03 | Hệ thống phải trả chuỗi daily price theo khoảng thời gian và cửa hàng. |
| FR-03.02 | UC-03 | Hệ thống phải biểu diễn rõ ngày thiếu dữ liệu và không forward-fill. |
| FR-03.03 | UC-03 | Hệ thống phải tính riêng từng chuỗi cấu hình–cửa hàng–loại giá gồm giá gần nhất, thấp nhất, cao nhất và trung bình trên các điểm còn hàng, đủ điều kiện. |
| FR-03.04 | UC-03 | Hệ thống phải giữ liên kết từ điểm giá về observation và raw evidence. |

## 5. Business rules

| ID | Quy tắc | Trạng thái |
|---|---|---|
| BR-01 | Mỗi model có một `product_id` nội bộ duy nhất. Mapping liên nguồn chỉ được publish sau khi có bằng chứng xác minh; cấu hình có `variant_id` riêng. | Đã chốt mục tiêu, mapping cần triển khai/xác minh. |
| BR-02 | “Giá từ” là giá thấp nhất còn hàng, đủ điều kiện trong ngày/thị trường, kèm cấu hình và cửa hàng tương ứng. | Đã chốt. |
| BR-03 | Lấy trạng thái xác minh gần nhất của cùng offer trong ngày, kể cả chuyển sang hết hàng. Chỉ xét giá còn hàng sau bước này. Giữ mọi lần gốc. | Đã chốt lấy lần gần nhất. Cách xử lý chuyển trạng thái trong ngày chờ duyệt. |
| BR-04 | Ngày thiếu dữ liệu để trống, không forward-fill và không suy giá. | Đã chốt. |
| BR-05 | Sản phẩm hết hàng vẫn có thể hiển thị nhưng bị loại khỏi xếp hạng giá rẻ. Giá 0 kèm hết hàng giữ làm bằng chứng, không coi là giá bán hợp lệ. | Đã chốt. |
| BR-06 | Model ngừng kinh doanh giữ lịch sử và mặc định ẩn khỏi danh sách đang bán. | Đề xuất cần review. |
| BR-07 | Giá mua thông thường được ưu tiên. Giá thu cũ đổi mới, trả góp, kèm gói hoặc có điều kiện được tách và gắn nhãn. | Đề xuất cần review chi tiết theo nguồn. |
| BR-08 | Biến động được tính giữa cùng cấu hình, cùng cửa hàng, cùng loại giá và daily price của ngày chọn với ngày lịch liền trước (D−1); thiếu một vế thì không tính. | Đề xuất cần review. |
| BR-09 | Timestamp lưu UTC. Ngày nghiệp vụ được đề xuất tính theo `Asia/Ho_Chi_Minh` cho cả ba thị trường để vận hành thống nhất; quyết định này cần thí nghiệm/duyệt vì có thể lệch ngày địa phương Mỹ và Hàn Quốc. | Đề xuất mở. |
| BR-10 | Sản phẩm liên quan ưu tiên cùng phân khúc giá ±20%, sau đó cùng thương hiệu; chỉ so trong cùng thị trường và tiền tệ. | Đề xuất cần review. |
| BR-11 | Một ảnh đại diện được chọn cho model; đổi theo màu khi có mapping ảnh–variant đủ tin cậy. URL ảnh và nguồn bằng chứng được lưu. | Đã chốt hướng, thuật toán chọn còn mở. |
| BR-12 | Biểu đồ mặc định 30 ngày kết thúc tại ngày được chọn. | Đề xuất cần duyệt. |

## 6. Acceptance criteria và test cases

### AC-01.01 — Tìm và hiển thị model một lần

**Given** catalog có một model được ánh xạ tới nhiều cấu hình và offer đủ điều kiện  
**When** người dùng tìm theo một phần tên model tại một ngày/thị trường  
**Then** kết quả có đúng một thẻ cho model  
**And** “giá từ” là mức thấp nhất còn hàng trong tập đủ điều kiện  
**And** thẻ nêu cấu hình và cửa hàng tạo ra mức giá đó.

### AC-01.02 — Sắp xếp theo giá và biến động

**Given** có ít nhất hai model cùng tiền tệ với giá hợp lệ trong ngày  
**When** người dùng chọn sắp xếp giá tăng dần  
**Then** danh sách tăng theo `starting_price_amount`.  

**Given** một model thiếu daily price hợp lệ của ngày trước  
**When** người dùng chọn sắp xếp giảm nhiều nhất  
**Then** model không được gán biến động giả và nằm sau các model có cặp so sánh hợp lệ.

### AC-02.01 — Đổi cấu hình cập nhật đúng giá

**Given** một model có bản 256 GB và 512 GB  
**When** người dùng chuyển từ 256 GB sang 512 GB  
**Then** giá cửa hàng và lịch sử được truy vấn bằng `variant_id` của bản 512 GB  
**And** không có giá của bản 256 GB trong kết quả.

### AC-02.02 — Hiển thị giá có điều kiện

**Given** cùng cấu hình có giá thường và giá thu cũ đổi mới  
**When** người dùng xem giá theo cửa hàng  
**Then** hai giá có nhãn riêng  
**And** “giá từ” mặc định chỉ dùng giá thường đủ điều kiện.

### AC-03.01 — Giá đại diện trong ngày

**Given** cùng offer có giá 20.000.000 VND lúc 09:00 và 19.500.000 VND lúc 15:00 trong cùng ngày nghiệp vụ  
**When** người dùng xem lịch sử  
**Then** điểm trong ngày là 19.500.000 VND  
**And** hai observation gốc vẫn tồn tại và truy vết được.

### AC-03.02 — Ngày thiếu dữ liệu

**Given** có giá ngày 10/12 và 12/12, không có observation hợp lệ ngày 11/12  
**When** người dùng xem biểu đồ  
**Then** ngày 11/12 là khoảng trống  
**And** không dùng giá 10/12 hoặc 12/12 để điền.

### AC-03.03 — Chạy lại không làm trùng lịch sử

**Given** observation đã được publish thành daily price  
**When** cùng input và phiên bản quy tắc được chạy lại  
**Then** số observation nghiệp vụ và số daily price không tăng  
**And** kết quả truy vấn tương đương lần chạy trước.

### AC-02.03 — Ảnh và gợi ý
Khi xem một model, nếu chưa có ảnh đúng màu, dùng ảnh model đã xác nhận hoặc ảnh giữ chỗ. Không lặp model hiện tại trong gợi ý. Chỉ hiển thị ứng viên cùng thị trường và ẩn phần gợi ý khi tập rỗng.

### AC-03.04 — Thống kê theo chuỗi
Với mỗi cấu hình và chào bán, chỉ tính trên điểm ngày còn hàng đủ điều kiện. Nếu không có điểm như vậy, trả số điểm bằng 0 và các giá trị thống kê bằng null. Nếu có, ghi ngày của giá gần nhất.

### AC-03.05 — Truy vết
Khi người vận hành tra mã của một điểm giá, phải xác định được quan sát, request, vị trí và hash của bằng chứng. Giao diện công khai không trả đường dẫn nội bộ.

| Test case | AC | Dữ liệu kiểm thử | Kết quả cần chứng minh |
|---|---|---|---|
| TC-01.01 | AC-01.01 | Một model, ba variant, ba cửa hàng, một offer hết hàng | Một thẻ; giá thấp nhất còn hàng; đúng cấu hình/cửa hàng. |
| TC-01.02 | AC-01.02 | Ba model cùng VND, một model thiếu ngày trước | Thứ tự giá/biến động đúng; model thiếu cặp không có biến động giả. |
| TC-01.03 | AC-01.01 | Cùng tên nhưng mapping model chưa xác minh | Không tự gộp thành một model đã xác nhận. |
| TC-02.01 | AC-02.01 | Model có 256 GB và 512 GB | Đổi lựa chọn không trộn giá/lịch sử. |
| TC-02.02 | AC-02.02 | Giá thường và giá có điều kiện | Nhãn và eligibility đúng. |
| TC-02.03 | AC-02.01 | Variant thiếu màu hoặc RAM | Hiển thị “Chưa rõ”; không tự gộp. |
| TC-02.04 | AC-02.03 | Không có sản phẩm cùng phân khúc | Ẩn khu vực liên quan, trang vẫn hoạt động. |
| TC-03.01 | AC-03.01 | Hai observation cùng offer trong ngày | Daily price dùng observation gần nhất; giữ hai bản gốc. |
| TC-03.02 | AC-03.02 | Thiếu một ngày giữa hai ngày có giá | Có khoảng trống, không forward-fill. |
| TC-03.03 | AC-03.03 | Chạy lại cùng input | Không tăng số dòng nghiệp vụ. |
| TC-03.04 | AC-03.04 | Toàn bộ giá trong khoảng đều hết hàng | Thống kê giá mua trả `null` và trạng thái giải thích. |
| TC-03.05 | AC-03.05 | Chọn một điểm trên biểu đồ | Truy về đúng observation, request, raw locator và hash. |

### Ca bổ sung cho bản duyệt

| Test case | AC | Dữ liệu kiểm thử | Kết quả cần chứng minh |
|---|---|---|---|
| TC-01.04 | AC-01.01 | Một model có offer VN và US. Lọc VN, cửa hàng A, ngày D và khoảng giá chứa đúng giá A ở biên trên | Chỉ trả giá A bằng VND, không có giá US |
| TC-02.05 | AC-02.03 | Thiếu ảnh màu, có ảnh model và 7 ứng viên hợp lệ ngoài model đang xem | Ảnh model, tối đa 6 gợi ý đúng thứ tự Q-04, không lặp chính nó |
| TC-03.06 | AC-03.04 | Cửa hàng A có giá 20, 18 triệu, sau đó hết hàng. B có giá 15 triệu | A có 2 điểm, min 18, max 20, trung bình 19, gần nhất 18 kèm ngày. B tính riêng |
| TC-03.07 | AC-03.01 | Cùng offer còn hàng lúc 09h và hết hàng lúc 15h | Lịch có trạng thái hết hàng, giá 09h không lọt xếp hạng cuối ngày |

## 7. Ngoài phạm vi phiên bản đầu

- Laptop và các nhóm sản phẩm công nghệ khác.
- Quy đổi USD/KRW sang VND, thuế và chi phí vận chuyển quốc tế.
- Cảnh báo giá, tài khoản, yêu thích và đặt mua.
- Tự động khẳng định hai SKU liên nguồn chỉ bằng tên gần giống.
- Dự báo giá hoặc khuyến nghị thời điểm mua.

