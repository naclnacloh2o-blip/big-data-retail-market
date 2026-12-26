# 10 · Sổ quyết định và câu hỏi mở

Cập nhật 16/12/2026 theo trao đổi với chủ dự án. Trạng thái “đã chốt” chỉ áp dụng cho phần được nêu. Một quyết định về mục tiêu chưa xác nhận code đã đáp ứng. [Bản đề xuất tháng 11](../openspec/changes/reorganize-retail-platform/proposal.md) dùng để tra lịch sử. Với D03, chỉ dẫn gần nhất của chủ dự án là thử hai phương án rồi mới chọn.

**Cách đọc** — Cột trạng thái mô tả nội dung trao đổi với người dùng. Hai cột cuối ghi riêng phạm vi người dùng đã xác nhận và thông tin về việc cô duyệt. “Chưa xác nhận” nghĩa là chưa có thông tin từ người dùng về phản hồi của cô. Không suy ra đã trình hay bị từ chối. Chưa có quyết định nào được ghi nhận là cô đã duyệt.

| ID | Trạng thái | Nội dung và lý do | Phương án khác hoặc điều kiện xem lại | Người dùng xác nhận | Giảng viên duyệt |
|---|---|---|---|---|---|
| D01 | Đã chốt | Chứng minh lưu trữ, xử lý, tăng dần và chạy lại qua bài toán giá | Dashboard minh họa, không mở rộng thành sàn giao dịch | Mục tiêu | Chưa xác nhận |
| D02 | Đã chốt | Điện thoại, một model một mã. Chọn cấu hình rồi xem lịch sử từng cửa hàng | Không tạo thẻ riêng cho mỗi màu. Laptop giữ ở raw | Phạm vi | Chưa xác nhận |
| D03 | Chờ đo | Đánh giá A với Spark + Parquet và B với Spark + Delta. Cùng lớp nghiệp vụ | Chỉ kết luận sau EXP-02 và EXP-03. Chưa cam kết topology hay kiến trúc sản xuất | So sánh A/B, chưa chọn | Chưa xác nhận |
| D04 | Đã chốt cho thử nghiệm | Cùng Apache Spark để hạn chế khác biệt engine giữa A/B | Python và DuckDB hiện có là đối chứng bổ sung nếu cùng phạm vi | Engine cho A/B | Chưa xác nhận |
| D05 | Đã chốt hướng thử | lxml + XPath cho phép khoanh vùng và truy vấn lại cây HTML | So HTMLParser bằng EXP-01. Tách hiệu quả công cụ khỏi bổ sung quy tắc | Hướng thử | Chưa xác nhận |
| D06 | Đã chốt nguyên tắc | Đọc dữ liệu có cấu trúc, cho phép bổ sung từ đúng vùng bán. Giữ bằng chứng nghi vấn | Đọc DOM mọi trang hay khi thiếu vẫn cần đo. Không nhặt số tiền đầu tiên trong trang | Nguyên tắc | Chưa xác nhận |
| D07 | Chờ đo | Đo chi phí cập nhật và phục hồi bằng manifest Parquet so với log và MERGE của Delta | Cả hai phải hỗ trợ tăng dần. Delta không tự loại bỏ việc parse lại | So sánh, chưa chọn | Chưa xác nhận |
| D08 | Đề xuất | Tách việc chọn dữ liệu thay đổi và chia việc đồng thời | EXP-03 so bốn tổ hợp, chưa chốt số task hoặc cách nạp | Chưa chốt cách làm | Chưa xác nhận |
| D09 | Mở | Sáu truy vấn cần cùng bản dữ liệu ổn định | So DuckDB đọc snapshot với truy vấn Spark nếu đủ điều kiện, BD-05 | Chưa chọn | Chưa xác nhận |
| D10 | Mở | Cần trạng thái, chạy lại, khôi phục và lịch sử theo bước | Đánh giá runner đơn giản trước khi chọn công cụ điều phối. Giữ lịch crawl hiện hữu | Chưa chọn | Chưa xác nhận |
| D11 | Chờ duyệt giao thức | Đo tính đúng trước chi phí, ghi từng lần và lỗi | Duyệt môi trường, số lượt, bộ nhãn, giới hạn và ngưỡng trước khi đo | Chưa duyệt giao thức | Chưa xác nhận |
| D12 | Đã chốt | VN/VND, US/USD, KR/KRW để khai thác dữ liệu hiện có | Không xếp giá xuyên thị trường, chưa quy đổi và tính thuế | Thị trường | Chưa xác nhận |
| D13 | Đã chốt | Hai màn hình, ba UC, một biểu đồ, có ảnh và gợi ý cuối trang | Không thêm UC riêng cho bộ lọc, xếp hạng hay gợi ý | Phạm vi giao diện | Chưa xác nhận |
| D14 | Đã chốt ngày 16/12/2026 | Trình bày logic, dữ liệu và ví dụ trước từng phần. Chờ người dùng xác nhận và báo cô đã duyệt đúng phạm vi | Áp dụng [quy trình D14](#d14) cho cả thay đổi bổ sung | Quy trình | Chưa xác nhận |
| D15 | Đã duyệt phạm vi nghiên cứu ngày 16/12/2026 | Đánh giá riêng [lưu trữ và xử lý phân tán](07-design.md) để phân biệt chi phí đọc ghi với chi phí phân phối tính toán | HDFS là phương án tham khảo. Object Storage, nhà cung cấp, máy và chi phí đều chưa chốt. Xem [phép thử dự kiến](08-experiments.md) | Phạm vi nghiên cứu | Chưa xác nhận |

## Những điểm cần người dùng và giảng viên duyệt

| Ưu tiên | Câu hỏi | Mặc định đề xuất để kiểm thử | Tác động nếu thay đổi |
|---|---|---|---|
| 1 | Tính ngày theo nơi bán hay lịch chung? | Lưu UTC, thử Asia/Ho_Chi_Minh. So với ngày địa phương trên mẫu sát nửa đêm, cần xác định vùng cho nguồn Mỹ | BR-09, phân vùng, mọi Q và số ngày |
| 2 | Khi nào chấp nhận ghép nguồn? | Người phụ trách dữ liệu duyệt bằng chứng model, cấu hình, seller và khoảng hiệu lực. Tách ứng viên khỏi so sánh chính thức | DC-05, giá từ, số chuỗi |
| 3 | Xử lý giá mâu thuẫn, khuyến mại và ngừng bán thế nào? | Giữ ứng viên, tách điều kiện, không thay bằng giá cũ. Chỉ ẩn model khi có bằng chứng ngừng bán ở phạm vi tương ứng | BR-06, BR-07, DQ-07 |
| 4 | Biến động so với mốc nào? | Cùng offer ngày D−1. Thiếu một vế thì để trống | BR-08, thứ tự Q-01, dữ liệu đến muộn |
| 5 | Chọn ảnh, gợi ý và khoảng biểu đồ thế nào? | Ảnh đã xác nhận, tối đa 6 gợi ý trong ±20%, mặc định 30 ngày. Duyệt riêng việc tải ảnh | BR-10…12, Q-02, Q-04, Q-05 |
| 6 | Hạ tầng và tải mục tiêu? | Đo trên máy đơn trước, xác nhận giới hạn RAM/đĩa, phân trang, thời gian cập nhật, số người dùng và điều kiện dùng cluster | BD-02, BD-05, BD-06, EXP-02 và EXP-03 |

<a id="d14"></a>
## D14 · Quy trình duyệt từng phần và ghi lại kiến thức để bảo vệ

**Trước khi thực hiện một phần việc, cần cả xác nhận của bạn và thông tin từ bạn rằng cô đã duyệt đúng nội dung đó.** Áp dụng cho nghiệp vụ, tài liệu, công nghệ, code bổ sung, thay đổi dữ liệu, cài thư viện, crawler và thực nghiệm. Một lần duyệt chỉ bao phủ phạm vi và phiên bản đã trình. Khi thay đổi logic, trường, công cụ hay phép thử ngoài phạm vi đó, dừng phần phát sinh và trình lại.

1. **Chuẩn bị để trình.** Nêu vấn đề bằng một bản ghi cụ thể, mô tả từng bước từ đầu vào tới kết quả, đưa phương án khác, ví dụ code và cách phát hiện sai. Người dùng có thể hỏi lại hoặc yêu cầu sửa.
2. **Ghi nhận riêng hai ý kiến.** Người dùng xác nhận phạm vi. Người dùng trình cô và báo lại phản hồi. Chỉ ghi “Đã duyệt” cho cô khi người dùng xác nhận rõ. Ghi ngày và nội dung được duyệt nếu có. Nếu cô yêu cầu sửa, giữ phản hồi cũ, đánh phiên bản mới và trình lại. Không tự liên hệ cô.
3. **Kiểm tra trước khi làm.** Thiếu một xác nhận thì giữ trạng thái chờ. Duyệt đề tài, duyệt bản thảo và duyệt chạy thử là những phạm vi khác nhau. Ví dụ, đồng ý so A/B chưa cho phép dựng cluster hoặc thuê dịch vụ.
4. **Ghi kết quả.** Liên kết thay đổi thực tế, kết quả và giới hạn theo mẫu dưới đây. Sau đó luyện giải thích lại bằng lời của mình.

### Phiếu duyệt theo phần việc

| Phạm vi và phiên bản | ID liên quan | Người dùng | Phản hồi của cô do người dùng cung cấp | Căn cứ và bước tiếp theo |
|---|---|---|---|---|
| Soạn bản trình duyệt 0.2, chương 11–15 và quy trình D14 | D01–D15 | Đã yêu cầu soạn tài liệu | Chưa xác nhận | Yêu cầu trong cuộc trao đổi ngày 16/12/2026. Bản thảo chờ rà soát, chưa duyệt triển khai |
| Chạy so sánh HTMLParser và lxml | D05, D06, EXP-01 | Đồng ý hướng thử, chưa xác nhận chạy | Chưa xác nhận | Trình nhãn kỳ vọng, ví dụ đầu vào, mã và giao thức trước khi chạy |

Khi bổ sung dòng, ghi rõ phiên bản, ngày phản hồi, phạm vi và điểm cần sửa. Nếu chưa có ngày hoặc bằng chứng thì ghi “chưa có”. Không điền thay người duyệt.

### Nội dung trình bày trước khi viết code

| Nội dung | Điều người dùng cần giải thích được khi bảo vệ |
|---|---|
| Ngôn ngữ | Vì sao chọn ngôn ngữ này cho bước cụ thể? So với phương án khác, lợi ích và giới hạn về hiệu năng, tài nguyên, khả năng tích hợp là gì? |
| Từng thư viện | Tên, phiên bản đã kiểm tra, vai trò, cơ chế, hàm dùng và tham số chính, kiểu đầu vào và đầu ra. Vì sao chọn nó, có thể thay bằng gì, căn cứ nào từ tài liệu chính thức hoặc phép đo? |
| Từng trường đọc, tạo hoặc sửa | Tên, ý nghĩa, nguồn và vị trí, kiểu, đơn vị hoặc múi giờ, ví dụ, khóa và quan hệ, giá trị thiếu, quy tắc biến đổi, kiểm tra và truy vấn sử dụng. Liên kết [hợp đồng dữ liệu](05-data-contracts.md). |
| Code dự kiến | Tệp, hàm hoặc truy vấn, từng bước xử lý, đoạn minh họa, một ví dụ đầu vào → trung gian → đầu ra, ca lỗi, cách kiểm tra và chỉ số nếu đo hiệu năng. |

### Mẫu nhật ký bắt buộc cho mỗi phần bổ sung

Ghi trong tài liệu của phần tương ứng và liên kết từ sổ này. Khi dùng lại thư viện hoặc trường đã mô tả, trỏ đến giải thích hiện có và cập nhật phần thay đổi.

- Ngày, phạm vi đã xác nhận, quyết định liên quan và mục tiêu.
- Ngôn ngữ, từng thư viện, phương án thay thế, lý do và nguồn kiểm chứng. Phân biệt giả thuyết với kết quả đã đo.
- Tệp và hàm đã thêm hoặc sửa, luồng dữ liệu, bảng giải nghĩa từng trường và ví dụ trước/sau.
- AC, TC hoặc EXP liên quan, lệnh đã chạy, kết quả thực tế, bằng chứng và giới hạn. Ghi “chưa chạy” nếu chưa kiểm tra.
- Câu hỏi có thể gặp khi bảo vệ và câu trả lời ngắn dựa trên ví dụ vừa làm.

### Tài liệu dùng khi trình bày

Đọc [lý do chọn công nghệ](11-technology.md), tra [thư viện](12-libraries.md), [từng trường](13-fields.md) và [đường đi của dữ liệu trong code](14-walkthrough.md). Dùng [câu hỏi phản biện](15-defense.md) để tự kiểm tra. Sau thực nghiệm, ghi quyết định kiến trúc kèm phương án, số liệu, đường dẫn kết quả, chi phí, giới hạn và điều kiện xem lại.

### Nhật ký bản thảo 0.2

Ngày 16/12/2026, cập nhật quy trình và bổ sung năm chương phục vụ trình duyệt. Bản này chỉ giải thích code có sẵn, tài liệu hóa đề xuất và câu hỏi cần xác minh. Không có thay đổi code thực thi, schema, dữ liệu, hạ tầng hay kết quả EXP-01…03.
