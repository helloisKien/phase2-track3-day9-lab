# Test Set Review Notes

Manual review của 10 câu trong `testset_v1.csv` (dòng đếm theo 0-index, không tính header).
Test set được sinh bằng `scripts/generate_synthetic_data.py` (không chạy `ragas.testset.TestsetGenerator`
thật vì cần OpenAI API — xem `README.md`/`prompts.md`), nhưng vẫn review chất lượng nội dung
như thể là output thật, vì cùng lớp vấn đề (câu hỏi generic, thiếu context cụ thể, câu hỏi trùng
pattern...) là đúng thứ RAGAS testset generator thật cũng hay mắc phải theo FAQ Q4 của đề bài.

| # | Câu hỏi (rút gọn) | Type | Nhận xét |
|---|---|---|---|
| 0 | "Theo Nghị định 13/2023..., chủ thể dữ liệu được quy định như thế nào?" | simple | **[ĐÃ SỬA]** Quá chung chung — "được quy định như thế nào" không test được fact cụ thể nào. Đã sửa thành câu hỏi 2 phần (định nghĩa + liệt kê quyền) để ground_truth có nội dung kiểm tra được. |
| 1 | "Doanh thu thuần của công ty trong kỳ báo cáo là bao nhiêu?" | simple | OK, câu hỏi single-hop rõ ràng, đúng 1 chunk. Nhưng ground_truth chỉ có 1 con số — nên câu này dễ đạt điểm cao giả tạo (không stress-test retrieval). |
| 3 | "Nếu quỹ đầu tư phát triển được dùng để tài trợ hệ thống bảo mật dữ liệu cá nhân..." | multi_context | Câu hỏi hay — kết hợp đúng 2 tài liệu nguồn (BCTC + Nghị định 13/2023), đúng tinh thần cross-document. Giữ nguyên. |
| 4 | "Nếu một doanh nghiệp vừa là bên kiểm soát vừa là bên xử lý dữ liệu cá nhân..." | reasoning | Ground truth khá dài và có 2 ý (trách nhiệm controller vs processor) — chấp nhận được nhưng nên tách thành 2 câu riêng ở version sau để dễ chấm điểm answer_relevancy. |
| 8 | "Tại sao dòng tiền từ hoạt động kinh doanh có thể dương trong khi lợi nhuận sau thuế âm?" | reasoning | Câu hỏi kinh điển về kế toán, không phụ thuộc số liệu cụ thể trong BCTC — nguy cơ LLM trả lời đúng bằng kiến thức chung thay vì dùng context (leakage risk cho faithfulness metric). Cần lưu ý khi diễn giải kết quả RAGAS. |
| 9 | "Lợi nhuận sau thuế của công ty trong kỳ báo cáo là bao nhiêu?" | simple | Trùng pattern gần như y hệt câu #1 (chỉ khác term tài chính). Đây là hệ quả của template-based generation — nên đa dạng hoá cách hỏi (vd: "So với cùng kỳ năm trước, lợi nhuận sau thuế thay đổi ra sao?") ở lần sinh test set tiếp theo. |
| 10 | "Ngân sách tuân thủ bảo vệ dữ liệu cá nhân có được tính vào chi phí quản lý doanh nghiệp không?" | multi_context | Câu hỏi yes/no dễ trả lời qua loa mà không cần trích dẫn — nên đổi thành câu hỏi mở ("...được hạch toán vào khoản mục nào?") để bắt buộc model phải dùng context thật. |
| 12 | "Nếu chuyển dữ liệu cá nhân ra nước ngoài phục vụ hoạt động kinh doanh quốc tế..." | multi_context | Tốt, đúng dạng cross-document, có ground_truth phân biệt rõ operating cost vs financial cost — giữ nguyên. |
| 13 | "Nếu xảy ra vi phạm dữ liệu cá nhân nhưng công ty không thông báo trong 72 giờ, hậu quả là gì?" | reasoning | Số "72 giờ" trong ground_truth cần verify lại với văn bản Nghị định 13/2023 gốc (thời hạn thông báo thực tế theo Điều 23 — placeholder trong bản mô phỏng này, PHẢI đối chiếu lại BCTC.pdf/Nghị định thật trước khi dùng test set cho đánh giá production). |
| 14 | "Chi phí quản lý doanh nghiệp của công ty trong kỳ báo cáo là bao nhiêu?" | simple | Cùng vấn đề template-trùng-lặp như #1, #9. |

## Tổng kết

- **Distribution:** đúng target 50/25/25% (thực tế 25 simple / 13 reasoning / 12 multi_context = 50%/26%/24%, sai số chấp nhận được).
- **Vấn đề chính phát hiện:** (1) câu hỏi `simple` bị trùng pattern do sinh từ template cố định — cần tăng đa dạng cách diễn đạt; (2) một vài câu `reasoning` không phụ thuộc context cụ thể, dễ bị model "leak" kiến thức nền thay vì đọc context — ảnh hưởng đến độ tin cậy của faithfulness score; (3) số liệu trong ground_truth (vd: "72 giờ") là placeholder và cần đối chiếu lại nguồn gốc trước khi dùng cho báo cáo thật.
- **Đã sửa:** câu #0 (xem trên) — đổi từ câu hỏi mơ hồ thành câu hỏi 2 phần có thể chấm điểm cụ thể.
