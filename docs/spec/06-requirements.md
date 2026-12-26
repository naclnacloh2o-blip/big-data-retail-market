# 06 · Yêu cầu lưu trữ, xử lý và truy vấn

Mỗi dòng là một yêu cầu kiểm chứng được của bản dự thảo. **Tất cả ca dưới đây chưa chạy theo spec mới.** Các ngưỡng về thời gian và tải cần duyệt sau khi đo mốc ban đầu. Điều kiện về tính đúng áp dụng cho cả A và B.

## Tiêu chí nghiệm thu hệ thống

| ID | Yêu cầu và phép thử | Tiêu chí nghiệm thu | Bằng chứng cần giữ |
|---|---|---|---|
| BD-01 · Lưu trữ | TC-BD-01. Lập danh mục đầu vào, chạy trên bản chỉ đọc, đổi thư mục gốc trên bản sao và đọc lại | AC-BD-01. Hash đầu vào không đổi, không đếm hai lần hard link, tìm lại được mọi raw đã có và ghi rõ lý do thiếu. Đo riêng dung lượng gzip, SQLite, dữ liệu dẫn xuất, log và file tạm | Manifest trước/sau, byte từng lớp, kiểm tra locator |
| BD-02 · Xử lý | TC-BD-02. Đưa vào một trang hợp lệ, một redirect, một body hỏng, một trang nhiều SKU, sau đó tăng tới toàn bộ smartphone trong snapshot | AC-BD-02. Mỗi request có một trạng thái cuối, tổng theo trạng thái bằng đầu vào, không mất các SKU hợp lệ. Hoàn thành trong giới hạn tài nguyên công bố, ghi lần hết bộ nhớ nếu có | Đếm theo nguồn, nhật ký parser, RAM cực đại, dung lượng tạm, thời gian từng bước |
| BD-03 · Tăng dần | TC-BD-03. Dựng 08–13/12, nạp 14/12, chạy lại, bổ sung muộn và thay parser một nguồn | AC-BD-03. Kết quả mỗi bước bằng lần dựng toàn bộ tương ứng. Khi đầu vào và phiên bản không đổi, không parse lại request thành công, không tạo thêm quan sát | Danh sách khóa đã đọc/parse/ghi, số dòng chênh hai chiều và lịch sử phiên bản |
| BD-04 · Chất lượng | TC-BD-04. Chạy bộ DQ-01…09 và truy ngược các điểm giá được công bố | AC-BD-04. Không có giá đủ điều kiện thiếu bằng chứng, sai tiền tệ, ghép cấu hình sai theo nhãn kiểm tra hoặc thuộc sản phẩm gợi ý. Mọi trường hợp loại có lý do | Bộ nhãn, bảng sai lệch, mẫu truy từ điểm giá đến locator và hash |
| BD-05 · Truy vấn | TC-BD-05. Chạy Q-01…06 trên cùng một bản công bố khi rảnh và khi đang cập nhật | AC-BD-05. Kết quả khớp bộ kỳ vọng, mỗi lượt đọc nhất quán một phiên bản, không trộn thị trường. Báo độ trễ, lỗi và độ mới theo từng truy vấn | Tham số cố định, kết quả đối chứng, log độ trễ, phiên bản phục vụ |
| BD-06 · Mở rộng và phục hồi | TC-BD-06. Tăng số ngày và số task riêng từng yếu tố. Ngắt sau ghi tạm, sau ghi dữ liệu trước cập nhật trạng thái và trước công bố | AC-BD-06. Bản cũ vẫn đọc được, chạy tiếp không mất hoặc trùng dữ liệu, kết quả khớp dựng sạch. Có số đo chi phí phục hồi và giới hạn quy mô đã thử | Lịch sử sự cố, số file bị viết lại, thời gian phục hồi và kiểm tra sau khôi phục |

## Xác định phạm vi phải xử lý lại

Đầu vào được ghi nhận theo nguồn, thị trường, ngày và phiên bản. Chỉ tin dấu hoàn thành khi bộ đầu ra đã kiểm tra còn tồn tại. Danh sách file mới hoặc thay đổi lấy từ đợt thu, đối soát lại danh mục định kỳ để bắt dữ liệu đến muộn. Mốc ngày lớn nhất không đủ để phát hiện các ngày bị bỏ sót.

| Sự kiện | Việc tối thiểu | Cách phát hiện làm thừa hoặc làm thiếu |
|---|---|---|
| Ngày mới | Đọc request mới, tính giá ngày cho các offer liên quan, cập nhật chỉ số và giá hiện hành | So log parse với chênh lệch manifest. Đối chiếu Gold với full |
| Cùng nội dung nhưng khác ngày | Tạo quan sát mới. Nếu tái dùng kết quả parse phải chứng minh cùng ngữ cảnh URL, nguồn, phiên bản, hash và gắn đúng thời gian mới | Hai ngày có hai quan sát dù số tiền giống nhau |
| Thiếu ngày D, nay bổ sung | Tính lại ngày D, thay đổi ngày D và D+1, cửa sổ N ngày kết thúc từ D tới D+N−1 nếu đã vật hóa. Xét lại giá mới nhất nếu cần | Không tự sinh giá cho ngày vẫn thiếu |
| Sửa parser một nguồn | Thay tập bằng chứng những request bị ảnh hưởng, xóa hiệu lực đầu ra lỗi trong bản mới, tính lại khóa cũ và mới | Không parse nguồn khác khi logic dùng chung không đổi |
| Sửa ánh xạ hoặc công thức | Dựng lại từ bằng chứng đủ trường. Tính lại nhóm bị tách/gộp, xếp hạng và ảnh liên quan | Không đọc lại HTML nếu bằng chứng đủ. Đổi giao diện thuần túy không chạy ETL |
| Thay quy tắc chung làm mất khả năng đối chiếu | Cho phép dựng toàn bộ trên phiên bản tách biệt, ghi lý do và phạm vi | Chỉ chuyển phục vụ sau khi đối chiếu và duyệt |

## Kiểm tra đúng trước khi đo nhanh

**Đối soát** — Cố định cùng snapshot, phiên bản, quy tắc, múi giờ và ánh xạ. So schema, số dòng theo nguồn/ngày, khóa trùng, null, lỗi, bằng chứng, giá ngày và kết quả sáu truy vấn. So cả số lần xuất hiện mỗi dòng bằng phép trừ đa tập theo hai chiều. Chỉ bỏ trường kỹ thuật của lần chạy như thời lượng và đường dẫn tạm, lưu danh sách đã bỏ. Cùng sai ở hai nhánh vẫn có thể qua phép so này, vì vậy cần mẫu gán nhãn độc lập.

**Công bố** — Ghi vào phiên bản riêng, kiểm tra từng bảng và liên kết giữa bảng, tạo manifest công bố chứa toàn bộ tham chiếu phiên bản. Chỉ đổi con trỏ phiên bản khi đã đạt kiểm tra. Khi thất bại giữ con trỏ cũ, đánh dấu lần chạy lỗi, thử lại từ phần đã xác minh. Đề xuất một tiến trình công bố ở bản local. Kiểm tra phục hồi từ bản sao độc lập, ghi rõ phạm vi chưa chứng minh nếu chưa có bản sao.

**Phép đo Q-01…06 đề xuất** — Chốt tập tham số từ bộ mẫu đã kiểm tra gồm có kết quả, hết hàng, không khớp và thiếu ngày. Giữ thứ tự có seed, mỗi truy vấn chạy thử 5 lượt rồi đo 100 lượt ở từng mức 1 và 4 người dùng mô phỏng trên máy thử. Lặp lại khi đổi phiên bản. Ghi p50/p95, số lỗi, timeout, lượt/giây, tuổi dữ liệu từ thời điểm quan sát và độ trễ từ thu đến công bố. Tách đo engine, API và trình duyệt. Chỉ đo API khi đã có phiên bản được duyệt, không gửi tải đến website bán hàng. Đây là cấu hình đề xuất, chưa phải cam kết hiệu năng.

**Bảo vệ dữ liệu** — Người xem chỉ đọc trường nghiệp vụ. Hash, đường dẫn nội bộ, nội dung HTML và log chẩn đoán dành cho người vận hành. Không công bố cookie, thông tin xác thực hoặc dữ liệu cá nhân trong mẫu thử. Phân biệt thời điểm quan sát, thời điểm xử lý và thời điểm công bố.
