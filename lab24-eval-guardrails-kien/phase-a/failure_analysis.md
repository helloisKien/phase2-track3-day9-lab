# Failure Cluster Analysis

> Numbers in this file are read directly from `ragas_results.csv` (synthetic scores,
> see `scripts/generate_synthetic_data.py` and `README.md` for why).

## Bottom 10 Questions

| # | Question (truncated) | Type | F | AR | CP | CR | Avg | Cluster |
|---|---|---|---|---|---|---|---|---|
| 1 | "Chi phi thuc hien danh gia tac dong xu ly du lieu ca nhan (DPIA) duoc..." | multi_context | 0.324 | 0.357 | 0.157 | 0.243 | 0.270 | C1 |
| 2 | "Vi sao mot cong ty co bien phap bao ve du lieu ca nhan tot co the co dinh gia..." | multi_context | 0.380 | 0.425 | 0.163 | 0.306 | 0.319 | C1 |
| 3 | "Tai sao dong tien tu hoat dong kinh doanh co the duong trong khi loi nhuan..." | reasoning | 0.283 | 0.575 | 0.143 | 0.331 | 0.333 | C2 |
| 4 | "Vi sao faithfulness thap du context precision cao co the xay ra?" | reasoning | 0.430 | 0.419 | 0.239 | 0.324 | 0.353 | C2 |
| 5 | "Neu chuyen du lieu ca nhan ra nuoc ngoai phuc vu hoat dong kinh doanh..." | multi_context | 0.364 | 0.470 | 0.277 | 0.399 | 0.378 | C1 |
| 6 | "Neu ty le no phai tra tren tong tai san vuot 70%, dieu nay anh huong..." | reasoning | 0.485 | 0.461 | 0.347 | 0.356 | 0.412 | C2 |
| 7 | "Neu mot doanh nghiep vua la ben kiem soat vua la ben xu ly du lieu ca nhan..." | reasoning | 0.432 | 0.517 | 0.294 | 0.439 | 0.420 | C2 |
| 8 | "Neu cong ty bi phat vi vi pham Nghi dinh 13/2023 ve bao ve du lieu..." | multi_context | 0.625 | 0.720 | 0.440 | 0.427 | 0.553 | C1 |
| 9 | "Vi sao cau hoi multi-context (ket hop BCTC va Nghi dinh 13/2023)..." | multi_context | 0.734 | 0.635 | 0.387 | 0.650 | 0.602 | C1 |
| 10 | "Ngan sach tuan thu bao ve du lieu ca nhan co duoc tinh vao chi phi..." | multi_context | 0.674 | 0.689 | 0.502 | 0.557 | 0.606 | C1 |

## Clusters Identified

### Cluster C1: Cross-document retrieval gaps (BCTC + Nghị định 13/2023)

**Pattern:** 6/10 bottom questions đều là `multi_context` — câu hỏi cần kết hợp facts từ cả BCTC.pdf (tài chính) và Nghị định 13/2023 (pháp lý). `context_precision` trung bình của nhóm này chỉ ~0.32, thấp hơn hẳn `context_recall` (~0.43) — retriever không lấy đúng, đủ cả 2 nguồn.

**Examples:**
- "Chi phí thực hiện DPIA được hạch toán vào khoản mục nào trong báo cáo tài chính?"
- "Nếu công ty bị phạt vì vi phạm Nghị định 13/2023, khoản phạt này ảnh hưởng thế nào đến lợi nhuận sau thuế?"

**Root cause:** Retriever chỉ lấy top-3 chunk từ index chung, và do 2 tài liệu nguồn khác miền (tài chính vs pháp lý) nên similarity search có xu hướng ưu tiên 1 tài liệu có điểm tương đồng cao nhất, bỏ sót tài liệu còn lại.

**Proposed fix:**
- Tăng `top_k` từ 3 → 6-8 khi phát hiện câu hỏi có entity thuộc nhiều domain (financial + legal keyword overlap).
- Thêm re-ranker (Cohere Rerank / cross-encoder, đã có scaffold ở Lab 18 `src/m3_rerank.py`) để ưu tiên diversity giữa các nguồn thay vì chỉ similarity.
- Cân nhắc route theo domain: chạy 2 lần retrieval riêng cho mỗi tài liệu rồi merge context, thay vì 1 lần retrieval chung.

### Cluster C2: Multi-hop financial/legal reasoning failures

**Pattern:** 4/10 bottom questions là `reasoning` — cần suy luận nhiều bước (vd: liên hệ dòng tiền vs lợi nhuận kế toán, hoặc trách nhiệm pháp lý kép của một entity vừa là controller vừa là processor). `faithfulness` trung bình nhóm này ~0.41 — thấp nhất trong 4 metrics, cho thấy LLM đang suy diễn vượt quá context thay vì trích dẫn đúng.

**Examples:**
- "Tại sao dòng tiền từ hoạt động kinh doanh có thể dương trong khi lợi nhuận sau thuế âm?"
- "Nếu một doanh nghiệp vừa là bên kiểm soát vừa là bên xử lý dữ liệu cá nhân, trách nhiệm tuân thủ khác nhau như thế nào?"

**Root cause:** Câu hỏi reasoning không có câu trả lời trực tiếp trong 1 chunk — pipeline hiện tại (Lab 18 baseline) trả context đầu tiên làm "answer" thay vì thực sự generate qua LLM (`src/pipeline.py:69`), nên với câu hỏi cần tổng hợp nhiều ý, answer gần như chắc chắn thiếu hoặc sai lệch so với ground truth.

**Proposed fix:**
- Bật generation thật qua LLM (bỏ comment trong `run_query()` ở `src/pipeline.py`) thay vì trả `contexts[0]`.
- Thêm chain-of-thought / decomposition step cho câu hỏi reasoning: tách thành sub-questions trước khi retrieve.
- Áp dụng self-consistency check (sample 2-3 lần, so khớp) cho các câu có độ tin cậy thấp trước khi trả lời.
