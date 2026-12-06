# Nguồn của bộ dữ liệu D2

D2 là bộ thử dựng từ Odoo 17 Community, gồm 5 miền nghiệp vụ. Mỗi miền có tài liệu không cấu trúc (trang hướng dẫn của Odoo, chuyển sang markdown) và bảng database thật (schema Odoo sau khi cài module).

## Phần database

- Image Docker: `odoo:17.0` và `postgres:16`.
- Module cài trên database mới, không dữ liệu demo: `account, hr, sale_management, stock, purchase, purchase_requisition`.
- Xuất bằng `pg_dump --schema-only --no-owner --no-privileges`, chỉ lấy 52 bảng bên dưới. Script: `dung_schema.sh`. Kết quả: `odoo-schema.sql`.
- `studio.cau_truc.doc_sql` đọc ra 52 bảng, 1329 cột.
- Sau khi dump, script chèn phía database của các chỗ lệch cài sẵn (xem mục "Chỗ lệch cài sẵn"):
  - 4 ràng buộc `CONSTRAINT ck_<bảng>_state CHECK (state IN (...))` cho `account_move`, `sale_order`, `stock_scrap`, `purchase_order`;
  - đổi `hr_employee.pin` từ `character varying` thành `character varying(4)`.

  Odoo ORM không sinh `CHECK IN` cho trường Selection, nên 4 ràng buộc trên là do bộ dữ liệu thêm vào. Các giá trị lấy đúng mã Selection của Odoo 17, riêng `purchase_order.state` bỏ `to approve` và `done`.

### 52 bảng đã chọn và lý do

Chọn bảng nghiệp vụ chính mà tài liệu của miền nói tới. Bỏ bảng kỹ thuật (`ir_*`, `mail_*`), wizard tạm, bảng quan hệ nhiều-nhiều phụ.

| Miền | Bảng | Lý do |
|---|---|---|
| tai_chinh (10) | `account_account`, `account_bank_statement`, `account_bank_statement_line`, `account_journal`, `account_move`, `account_move_line`, `account_payment`, `account_payment_term`, `account_payment_term_line`, `account_tax` | Hệ thống tài khoản, sổ nhật ký ngân hàng/tiền mặt, hoá đơn và bút toán, điều khoản thanh toán |
| nhan_su (10) | `hr_department`, `hr_departure_reason`, `hr_employee`, `hr_employee_category`, `hr_employee_skill`, `hr_job`, `hr_resume_line`, `hr_skill`, `hr_skill_type`, `hr_work_location` | Hồ sơ nhân viên, phòng ban, vị trí công việc, lý lịch và kỹ năng, nơi làm việc, lý do nghỉ việc |
| ban_hang (6) | `sale_order`, `sale_order_line`, `sale_order_option`, `sale_order_template`, `sale_order_template_line`, `sale_order_template_option` | Báo giá/đơn bán, mẫu báo giá, sản phẩm tuỳ chọn |
| kho (10) | `stock_location`, `stock_lot`, `stock_move`, `stock_move_line`, `stock_picking`, `stock_picking_type`, `stock_quant`, `stock_scrap`, `stock_warehouse`, `stock_warehouse_orderpoint` | Kho, vị trí, phiếu nhập/xuất, lô/số sê-ri, huỷ hàng, quy tắc đặt hàng lại |
| mua_hang (5) | `purchase_order`, `purchase_order_line`, `purchase_requisition`, `purchase_requisition_line`, `purchase_requisition_type` | Yêu cầu báo giá/đơn mua, thoả thuận mua (blanket order) |
| chung (11) | `crm_team`, `crm_team_member`, `product_pricelist`, `product_pricelist_item`, `product_product`, `product_supplierinfo`, `product_template`, `res_company`, `res_currency`, `res_partner`, `uom_uom` | Dùng chung giữa nhiều miền: đối tác, công ty, tiền tệ, sản phẩm, bảng giá (bán và nhà cung cấp), đơn vị tính, nhóm bán hàng |

`dung_schema.sh` ghi `crm_team*` cạnh nhóm `sale_management` và `product_*` cạnh nhóm `chung`. Trong `dap_an_mien.json`, mọi bảng `res_*`, `product_*`, `uom_uom`, `crm_team*` đều là `chung`. Vì vậy miền `ban_hang` chỉ còn 6 bảng.

`stock_warehouse_orderpoint` (quy tắc đặt hàng lại) có bảng nhưng không có trang tài liệu: trang "Reordering rules" dài 27 nghìn ký tự nên không đưa vào (xem bên dưới).

## Phần tài liệu

- Nguồn: repo `github.com/odoo/documentation`, nhánh `17.0`, thư mục `content/applications/`.
- Giấy phép: CC BY-SA 4.0. Văn bản tiếng Anh giữ nguyên như bản gốc, trừ 10 chỗ sửa có chủ ý ghi ở mục "Chỗ lệch cài sẵn".
- Commit của repo documentation dùng cho 16 tệp nhân sự, bán hàng, kho, mua hàng: `fbf3e3a6ef0bda7c30b28f213848deca17c2a872` (ngày commit 2026-10-23).
- Ngày tải: 2026-12-03.
- Người làm:
  - 4 tệp `tai_chinh-*` do agent Gemini Carbon chuyển. Agent này không ghi lại commit đã dùng. Khi đối chiếu với bản tự chuyển từ commit `fbf3e3a`, chữ trùng khớp, chỉ khác dòng trống trong khối trích dẫn và các chỗ cài lệch L01, L02.
  - 16 tệp còn lại do agent Claude chuyển.
- Cách chuyển `.rst` sang markdown (script riêng, không nằm trong repo):
  - giữ tiêu đề, đoạn văn, danh sách, bảng `list-table`;
  - `:guilabel:` và `:menuselection:` thành chữ đậm;
  - `:ref:`, `:doc:` chỉ giữ chữ của liên kết;
  - bỏ `image`, `figure`, `seealso`, `toctree`, `spoiler`, `exercise`, icon;
  - khối `note`, `tip`, `important`, `example` thành khối trích dẫn `> **Note:** ...`.

Đường dẫn bên dưới tính từ `https://github.com/odoo/documentation/blob/<commit>/content/applications/`.

| Tệp | Nguồn | Byte | Đã cắt |
|---|---|---|---|
| `tai_chinh-bank-accounts.md` | `finance/accounting/bank.rst` | 5511 | Không cắt nội dung chữ |
| `tai_chinh-chart-of-accounts.md` | `finance/accounting/get_started/chart_of_accounts.rst` | 5408 | Không cắt; có sửa L02 |
| `tai_chinh-customer-invoices.md` | `finance/accounting/customer_invoices.rst` | 5083 | Không cắt; có chèn L01 |
| `tai_chinh-payment-terms.md` | `finance/accounting/customer_invoices/payment_terms.rst` | 5022 | Không cắt nội dung chữ |
| `nhan_su-new-employee.md` | `hr/employees/new_employee.rst` | 7548 | Ví dụ về Job Position; ở tab Work Information bỏ Location, Approvers, Schedule, Planning và hai khối Important/Note lặp; ở tab Private Information bỏ Private Contact, đoạn Field of Study/School, Work Permit, Citizenship; ở tab HR Settings bỏ ghi chú tạo user, Payroll, Application Settings; bỏ mục Documents. Tab Resumé tách sang tệp riêng. Có sửa L04 |
| `nhan_su-resume-skills.md` | `hr/employees/new_employee.rst` (mục "Resumé tab") | 5956 | Không cắt; tiêu đề nâng cấp (`### Resumé tab` thành `# Resumé tab`) |
| `nhan_su-departments.md` | `hr/employees/departments.rst` | 6330 | Không cắt; có sửa L03 |
| `nhan_su-offboarding.md` | `hr/employees/offboarding.rst` | 4694 | Không cắt |
| `ban_hang-create-quotations.md` | `sales/sales/send_quotations/create_quotations.rst` | 7581 | Mục Quotation settings, Quotations dashboard; hai đoạn về Catalog; phần Delivery, Invoicing, Tracking của tab Other Info; tab Notes; câu dẫn sang tài liệu hoá đơn. Có chèn L05 |
| `ban_hang-quotation-templates.md` | `sales/sales/send_quotations/quote_template.rst` | 7459 | Mẹo tạo email template; các đoạn Online Signature/Payment; đoạn tìm sản phẩm bằng Search More và mẹo sản phẩm sự kiện; tab PDF Quote Builder; phần thiết kế trang ở mục Use quotation templates. Có sửa L06 |
| `ban_hang-optional-products.md` | `sales/sales/send_quotations/optional_products.rst` | 4655 | Không cắt |
| `ban_hang-pricelists.md` | `sales/sales/products_prices/prices/pricing.rst` | 7813 | Mục Pricing strategy options; khối Important về thứ tự bảng giá; tiểu mục Advanced price rules trong tab Price Rules; tab Recurring Prices, Rental rules; phần Website/Country Groups; mục Customer pricelist application, Multiple prices per product, Discounts; đoạn lặp đầu mục Advanced price rules; một mẹo và một ví dụ về làm tròn |
| `kho-warehouses.md` | `inventory_and_mrp/inventory/warehouses_storage/inventory_management/warehouses.rst` | 2660 | Không cắt; có sửa L08 |
| `kho-receipts-deliveries.md` | `inventory_and_mrp/inventory/shipping_receiving/daily_operations/receipts_delivery_one_step.rst` | 3963 | Không cắt |
| `kho-lots.md` | `inventory_and_mrp/inventory/product_management/product_tracking/lots.rst` | 7682 | Phần Import lots; Add property; mục Manage lots for different operations types; mục Traceability |
| `kho-scrap.md` | `inventory_and_mrp/inventory/warehouses_storage/inventory_management/scrap_inventory.rst` | 4266 | Không cắt; có chèn L07 |
| `mua_hang-rfq-purchase-orders.md` | `inventory_and_mrp/purchase/manage_deals/rfq.rst` | 6741 | Không cắt; có chèn L09 |
| `mua_hang-vendor-pricelists.md` | `inventory_and_mrp/purchase/products/pricelist.rst` | 3275 | Các bước Export pricelist; mục External ID; ví dụ tệp nhập (Formatting import file) và liên kết tệp mẫu. Giữ bảng Common fields và mục Import records |
| `mua_hang-blanket-orders.md` | `inventory_and_mrp/purchase/manage_deals/blanket_orders.rst` | 7912 | Không cắt; có sửa L10 |
| `mua_hang-calls-for-tenders.md` | `inventory_and_mrp/purchase/manage_deals/calls_for_tenders.rst` | 7733 | Mục Link new RfQ to existing quotations |

Trang không đưa vào:
- `inventory_and_mrp/inventory/warehouses_storage/replenishment/reordering_rules.rst`: quá dài; giới hạn 4 trang mỗi miền đã dùng cho kho, nhập/xuất, lô, huỷ hàng;
- `inventory_and_mrp/inventory/warehouses_storage/inventory_management/use_locations.rst`: cùng lý do.

## Đáp án

Mọi đáp án do agent soạn bằng cách đọc tài liệu, không gọi app, và chưa có người kiểm.

- `dap_an_mien.json`: miền của 20 tệp tài liệu (mỗi miền 4 tệp) và của 52 bảng.
- `dap_an_anh_xa.json`: 100 cặp khái niệm ↔ cột, mỗi miền 20 cặp (tính theo tệp tài liệu). Cột có thể thuộc bảng `chung`, ví dụ `product_template.tracking` trích từ tài liệu kho. Không có cặp nào dùng câu trích của chỗ lệch cài sẵn. Sau đó thêm 10 cặp (khoá `nguon: "lech_cai_san Lxx"`), mỗi chỗ lệch một cặp: câu cài lệch ↔ cột của nó. Lý do: rà lệch chỉ đọc quanh câu trích của ánh xạ, nên nếu đáp án ánh xạ không có các câu này thì số "bắt được lệch" chỉ đo việc hệ thống tình cờ ánh xạ đúng câu đó. Thêm trước mọi lượt chạy thật; tổng 110 cặp.
- `lech_cai_san.json`: 10 chỗ lệch.
- `../sao-mai/dap_an_anh_xa.json`: 33 cặp cho bộ mẫu Sao Mai (`paper/tai-lieu-mau/*.md` ↔ `he-thong-cu.sql`).

### Chỗ lệch cài sẵn

Có 3 loại lệch:
- `gia_tri`: tài liệu nêu trạng thái khác danh sách `CHECK IN`;
- `bat_buoc`: tài liệu và cột nói ngược nhau về bắt buộc, theo cả hai chiều;
- `dinh_dang`: tài liệu nêu độ dài mà kiểu cột không chứa nổi.

| id | loại | tệp:dòng | cột | sửa gì |
|---|---|---|---|---|
| L01 | gia_tri | `tai_chinh-customer-invoices.md:40` | `account_move.state` | Chèn câu liệt kê 5 giá trị (thêm `pending_approval`, `disputed`); CHECK chỉ có draft, posted, cancel |
| L02 | bat_buoc | `tai_chinh-chart-of-accounts.md:17` | `account_account.code` | Tài liệu nói Code không bắt buộc; cột NOT NULL |
| L03 | bat_buoc | `nhan_su-departments.md:9` | `hr_department.name` | Tài liệu nói Department Name tuỳ chọn; cột NOT NULL |
| L04 | dinh_dang | `nhan_su-new-employee.md:80` | `hr_employee.pin` | Tài liệu nói PIN sáu chữ số; cột `character varying(4)` |
| L05 | gia_tri | `ban_hang-create-quotations.md:77` | `sale_order.state` | Chèn danh sách trạng thái có Locked; CHECK là draft, sent, sale, cancel |
| L06 | bat_buoc | `ban_hang-quotation-templates.md:25` | `sale_order_template.name` | Tài liệu nói tên mẫu tuỳ chọn; cột NOT NULL |
| L07 | gia_tri | `kho-scrap.md:25` | `stock_scrap.state` | Chèn trạng thái Cancelled; CHECK là draft, done |
| L08 | dinh_dang | `kho-warehouses.md:14` | `stock_warehouse.code` | "maximum five characters" thành "maximum eight characters"; cột `character varying(5)` |
| L09 | gia_tri | `mua_hang-rfq-purchase-orders.md:91` | `purchase_order.state` | Chèn To Approve, Locked; CHECK là draft, sent, purchase, cancel |
| L10 | bat_buoc | `mua_hang-blanket-orders.md:21` | `purchase_requisition.vendor_id` | Tài liệu nói Vendor bắt buộc; cột cho phép rỗng (chiều ngược) |

Bản gốc trước khi sửa nằm ở trường `ban_goc` của từng mục trong `lech_cai_san.json`. Trường `dong_cau_truc_mong_doi` là dòng mà `studio.cau_truc.van_ban` sinh ra cho cột đó sau khi sửa. Dòng này lấy trực tiếp từ code, không gõ tay.

### Lệch có sẵn trong Odoo (không tính vào 10 chỗ trên)

Tài liệu gốc của Odoo đã lệch với schema ở vài chỗ. Bộ kiểm có thể báo các chỗ này; khi chấm cần tách chúng khỏi 10 chỗ cài sẵn:
- `kho-warehouses.md`: Address ghi `(*required field*)`, nhưng `stock_warehouse.partner_id` cho phép rỗng.
- `mua_hang-vendor-pricelists.md`: nói Vendor là "the only required field", nhưng `product_supplierinfo.min_qty` và `product_supplierinfo.price` cũng NOT NULL (có giá trị mặc định).
- `nhan_su-new-employee.md`: Employee's Name nằm trong "Required fields", nhưng `hr_employee.name` cho phép rỗng (Odoo lấy tên qua `resource_id`).

## Kết quả kiểm câu trích

Script kiểm (không nằm trong repo) chạy ngày 2026-12-03 trên các tệp đã ghi:
- `dap_an_anh_xa.json` (D2): `studio.sources.locate` tìm thấy 110/110 câu trích trong tệp tương ứng; 110/110 cột có trong cấu trúc đọc từ `odoo-schema.sql`.
- `sao-mai/dap_an_anh_xa.json`: tìm thấy 33/33 câu trích; 33/33 cột có trong `he-thong-cu.sql`.
- `lech_cai_san.json`: 10/10 câu trích tìm thấy đúng dòng ghi trong `dong`; 10/10 `dong_cau_truc_mong_doi` trùng với dòng `van_ban` thực tế.
- `cau_truc.doc_sql` trên `odoo-schema.sql`: 52 bảng, 1329 cột.
