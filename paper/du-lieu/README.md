# Dữ liệu thí nghiệm

Đáp án do agent soạn (Gemini Carbon và Claude), chưa người kiểm.

Thư mục này chứa các bộ thử cho thí nghiệm ánh xạ tài liệu ↔ database (tn15) và route theo owner (tn14). Các đáp án được soạn và lưu trước khi chạy thí nghiệm. Prompt của bộ kiểm không được đọc các tệp đáp án.

## `d2/`: bộ D2 từ Odoo 17 Community

Bộ có 5 miền: `tai_chinh` (account), `nhan_su` (hr), `ban_hang` (sale_management), `kho` (stock), `mua_hang` (purchase).

| Tệp | Nội dung |
|---|---|
| `dung_schema.sh` | Dựng lại `odoo-schema.sql` bằng Docker (`odoo:17.0` + `postgres:16`). Script cài module, dump schema của 52 bảng, rồi chèn phía database của các chỗ lệch cài sẵn |
| `odoo-schema.sql` | Schema-only dump của 52 bảng (1329 cột) |
| `tai-lieu/<mien>-<chu-de>.md` | 20 trang hướng dẫn của Odoo (4 trang mỗi miền), chuyển từ `.rst` sang markdown, mỗi trang không quá khoảng 8000 ký tự. Văn bản tiếng Anh, giấy phép CC BY-SA 4.0 |
| `nguon.md` | Nguồn từng tệp (đường dẫn, commit của repo documentation), những gì đã cắt, danh sách bảng và lý do chọn, kết quả kiểm câu trích |
| `dap_an_mien.json` | `{"tai_lieu": {tệp: miền}, "bang": {bảng: miền}}`. Bảng dùng chung (`res_*`, `product_*`, `uom_uom`, `crm_team*`) có miền là `chung` |
| `dap_an_anh_xa.json` | 110 cặp `{khai_niem, tep, cau_trich, cot}`: 100 cặp soạn trước (mỗi miền 20) và 10 cặp lấy từ câu cài lệch (có thêm khoá `nguon`). `cau_trich` là câu có nguyên văn trong `tep`. `cot` có dạng `bang` hoặc `bang.cot` và có trong `odoo-schema.sql` |
| `lech_cai_san.json` | 10 chỗ tài liệu ↔ database lệch do bộ dữ liệu cài vào, mỗi miền 2 chỗ, thuộc 3 loại `gia_tri`, `bat_buoc`, `dinh_dang`. Mỗi mục có: tệp, dòng, câu trích sau khi sửa, cột, dòng cấu trúc mong đợi, bản gốc trước khi sửa, mô tả |

## `sao-mai/`: bộ mẫu Sao Mai

| Tệp | Nội dung |
|---|---|
| `dap_an_anh_xa.json` | 33 cặp khái niệm ↔ cột, cùng định dạng với D2. Tài liệu lấy từ `paper/tai-lieu-mau/*.md`, cột lấy từ `paper/tai-lieu-mau/he-thong-cu.sql` |

## Cách kiểm

Mọi `cau_trich` phải được `studio.sources.locate(văn_bản_tệp, cau_trich)` tìm thấy. Mọi `cot` phải có trong cấu trúc do `studio.cau_truc.doc_sql` đọc ra. Với `lech_cai_san.json`, `dong_cau_truc_mong_doi` phải trùng một dòng của `studio.cau_truc.van_ban`. Kết quả lần kiểm ngày 2026-12-03 ghi trong `d2/nguon.md`.
