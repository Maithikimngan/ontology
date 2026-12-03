# VerbaOnto demo paper: chấm lại lượt 5 (2026-12-03)

Một reviewer mới chấm bản working tree của `paper/1-demo-paper.md`, cùng thang generic-7 như các lượt trước.
Duyệt business owner ở tn9 là **giả lập** (Claude đóng vai), n=1.

## Điểm
- Điểm chung **5/10** (giữ nguyên), borderline nghiêng dưới.
- Chỉ xét nội dung: **6** (sát 6,5).

| Chiều | Điểm | Lên điểm khi |
|---|---|---|
| Novelty | 3 | Cổng câu trích chặn được mục trên đầu vào thật |
| Soundness | 4 | Hết commit `-dirty`; giải thích vì sao trần là 60 |
| Evidence | 4 | tn9 có người duyệt thật, n≥3 |
| Significance | 3 | Điều kiện a hơn b hoặc c |
| Clarity | 3 | Bản tiếng Anh 5 trang; bỏ các đoạn cũ |
| Reproducibility | 3 | Repo công khai, commit sạch, đủ khoá nguồn |
| Ethics/Limitations | 4 | Gỡ hết `[cần kiểm]` |

## Năm việc sửa, xếp theo tác động lên điểm
1. Bản tiếng Anh LNCS 5 trang.
2. tn9 với người duyệt thật, n≥3 (mục 4.3).
3. Sửa các đoạn cũ mâu thuẫn mục 4:
   - Dòng 163: số test.
   - Dòng 443: câu "chưa đo tỉ lệ bắt được".
   - Dòng 481–490: đoạn tn3 cũ.
   - Dòng 474: "YAML riêng", trong khi đã có xuất RDF.
   - Dòng 360: tn10.
   - Tóm tắt và mục 1 chưa nhắc kết quả của mục 4.
4. Sửa phần chạy lại được:
   - Ghi commit của các thí nghiệm mới.
   - Đưa số NLI và số "mục mới từ đoạn không đổi" vào `ket-qua/`.
   - Công khai repo.
5. Dòng 290: giải thích trần 60. Mặc định là 200, mà nền chỉ có 146 mục, nên lợi ích chỉ có khi ontology vượt trần. Kèm theo: gỡ 4 chỗ `[cần kiểm]` (dòng 484, 485, 542, 544).

## Số không khớp hoặc không có nguồn
- **Dòng 163:** bài ghi "456 test". Thực tế 567 test, qua đủ sau khi sửa `test_tn9::test_bo_cau_hoi`.
- **Dòng 318:** "0, 0, 1" và "7, 4, 1" không có khoá trong `ket-qua/`.
- **Dòng 356–359:** số NLI không có tệp trong `ket-qua/`.
- **Các số khớp tệp thô:** mọi số còn lại của tn11, tn12, tn9 và RDF.
