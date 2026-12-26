# Retail Market Big Data · Hồ sơ duyệt đặc tả

**Bản thảo 0.2 ngày 16/12/2026 · Chưa có xác nhận giảng viên duyệt · Chưa triển khai theo bản này**

Một người xem chọn điện thoại, xem cửa hàng nào còn bán đúng cấu hình và theo dõi giá theo ngày. Đồ án dùng hành trình này để đánh giá cách lưu trữ và cập nhật lịch sử mà không phải xử lý lại toàn kho. Chưa chọn kiến trúc thắng cuộc.

**Trước mỗi phần việc** — Xem [D14 · Quy trình duyệt và ghi lại kiến thức để bảo vệ](10-decisions.md#d14). Trình bày phương án, chờ bạn xác nhận và báo cô đã duyệt đúng phạm vi, sau đó ghi lại từng phần đã làm.

**Đọc nhanh** — Bắt đầu từ [ba nghiệp vụ](03-business.md), thử đối chiếu [ví dụ sáu truy vấn](04-queries.md) rồi xem [những quyết định còn mở](10-decisions.md). Nếu muốn kiểm tra lý do thử lxml và Delta, đọc chương 07–08.

| Chương | Câu hỏi chính |
|---|---|
| [01 · Mục tiêu và phạm vi](01-overview.md) | Đồ án cần chứng minh điều gì? |
| [02 · Kiểm kê dữ liệu](02-data.md) | Đang có gì, đếm thế nào, còn thiếu ở đâu? |
| [03 · Đặc tả nghiệp vụ](03-business.md) | Người xem làm gì và kết quả nào được chấp nhận? |
| [04 · Danh mục truy vấn](04-queries.md) | Mỗi bộ lọc, nút chọn và biểu đồ cần dữ liệu nào? |
| [05 · Hợp đồng dữ liệu](05-data-contracts.md) | Mỗi dòng có nghĩa gì và nối lịch sử bằng khóa nào? |
| [06 · Yêu cầu Big Data](06-requirements.md) | Khi nào cần xử lý lại và làm sao kiểm tra phục hồi? |
| [07 · Thiết kế kỹ thuật](07-design.md) | Cách đọc HTML, xử lý và ghi kết quả nào đáng thử? |
| [08 · Kế hoạch thực nghiệm](08-experiments.md) | Làm sao so sánh công bằng và tái lập phép đo? |
| [09 · Ma trận truy vết](09-traceability.md) | Khi đổi quy tắc cần kiểm tra lại những gì? |
| [10 · Sổ quyết định](10-decisions.md) | Điều gì đã chốt và điều gì cần duyệt? |

## Học để bảo vệ

| Chương | Khi cô hỏi |
|---|---|
| [11 · Công nghệ và kiến trúc](11-technology.md) | Vì sao chọn Python, SQL, Spark và vì sao còn so sánh hai cách lưu? |
| [12 · Thư viện và API](12-libraries.md) | Hàm nào làm gì, nhận tham số và trả kiểu nào? |
| [13 · Từ điển trường dữ liệu](13-fields.md) | Trường này đến từ đâu, nếu thiếu hoặc sai thì xử lý thế nào? |
| [14 · Đọc code theo luồng xử lý](14-walkthrough.md) | Dữ liệu đi qua những hàm nào, kiểm tra lỗi ở đâu? |
| [15 · Câu hỏi bảo vệ](15-defense.md) | Có bằng chứng nào cho câu trả lời và giới hạn kết luận là gì? |

**Cách tự học** — Chọn một mức giá, lần từ biểu đồ về trang HTML, giải thích từng khóa rồi thử đổi điều kiện bán hoặc ngày thu. Dùng [phiếu duyệt](10-decisions.md#d14) ghi phần đã trình và phản hồi của cô.

## Cách quản lý bản đặc tả

- [Thay đổi OpenSpec](../../openspec/changes/specify-phone-price-history/proposal.md) ghi các hành vi và tình huống nghiệm thu chính. Chương 03–06 mô tả chi tiết. Đồng bộ cả hai khi hành vi thay đổi. [Bản cũ](../openspec/changes/reorganize-retail-platform/proposal.md) và [bộ truy vết tháng 11](../documents/truy_vet_speckit_20261117/01_giai_thich_tu_dau.md) là nguồn lịch sử.
- Chương 02 dùng mốc ngày thư mục tới 15/12/2026. Phân biệt số request, số nội dung đã tải và số giá đủ điều kiện. Chưa đóng băng manifest thực nghiệm.
- Quyết định phạm vi theo chương 10. Quy tắc chưa duyệt, ví dụ giả định, mẫu code và tham số chạy là đề xuất. Ca kiểm thử là kỳ vọng. Kết quả cũ chỉ có giá trị trong phạm vi đã đo.
- Bản duyệt này không thay đổi crawler, raw, lịch chạy, database hay API. Hoàn tất duyệt toàn bộ tài liệu và ví dụ từng phần trước khi viết code triển khai.

## Tra mã

UC là tình huống sử dụng, FR là yêu cầu chức năng, BR là quy tắc nghiệp vụ, AC là điều kiện nghiệm thu, TC là ca kiểm thử. Q chỉ truy vấn, QC chỉ yêu cầu kiểm tra truy vấn. DC là hợp đồng dữ liệu, OBS là vấn đề quan sát được, DQR là quy tắc từ kiểm kê, DQ là phép kiểm hợp đồng. BD là yêu cầu hệ thống, EXP là thực nghiệm, D là quyết định.
