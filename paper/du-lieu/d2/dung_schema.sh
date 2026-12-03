#!/usr/bin/env bash
# Dựng paper/du-lieu/d2/odoo-schema.sql từ Odoo 17 Community + PostgreSQL 16 trên Docker.
# Cách chạy (từ gốc repo): bash paper/du-lieu/d2/dung_schema.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_SQL="$SCRIPT_DIR/odoo-schema.sql"

NET_NAME="verbaonto_d2_net"
PG_CONTAINER="verbaonto_d2_pg"
DB_NAME="odoo_d2"

PG_IMAGE="postgres:16"
ODOO_IMAGE="odoo:17.0"

# 52 bảng nghiệp vụ chính của 5 miền + bảng dùng chung (bỏ ir_*, mail_*, wizard tạm và bảng quan hệ m2m phụ).
TABLES=(
  # tai_chinh -> account (10 bảng)
  account_account
  account_bank_statement
  account_bank_statement_line
  account_journal
  account_move
  account_move_line
  account_payment
  account_payment_term
  account_payment_term_line
  account_tax
  # nhan_su -> hr + hr_skills tự cài kèm hr (10 bảng)
  hr_department
  hr_departure_reason
  hr_employee
  hr_employee_category
  hr_employee_skill
  hr_job
  hr_resume_line
  hr_skill
  hr_skill_type
  hr_work_location
  # ban_hang -> sale_management (8 bảng)
  crm_team
  crm_team_member
  sale_order
  sale_order_line
  sale_order_option
  sale_order_template
  sale_order_template_line
  sale_order_template_option
  # kho -> stock (10 bảng)
  stock_location
  stock_lot
  stock_move
  stock_move_line
  stock_picking
  stock_picking_type
  stock_quant
  stock_scrap
  stock_warehouse
  stock_warehouse_orderpoint
  # mua_hang -> purchase + purchase_requisition (5 bảng)
  purchase_order
  purchase_order_line
  purchase_requisition
  purchase_requisition_line
  purchase_requisition_type
  # chung -> base, product, uom (9 bảng dùng chung giữa các miền)
  product_pricelist
  product_pricelist_item
  product_product
  product_supplierinfo
  product_template
  res_company
  res_currency
  res_partner
  uom_uom
)

cleanup() {
  docker rm -f "$PG_CONTAINER" >/dev/null 2>&1 || true
  docker network rm "$NET_NAME" >/dev/null 2>&1 || true
}
trap cleanup EXIT

cleanup
docker network create "$NET_NAME" >/dev/null
docker run -d \
  --name "$PG_CONTAINER" \
  --network "$NET_NAME" \
  --network-alias db \
  -e POSTGRES_USER=odoo \
  -e POSTGRES_PASSWORD=odoo \
  -e POSTGRES_DB=postgres \
  "$PG_IMAGE" >/dev/null

for _ in $(seq 1 30); do
  if docker exec "$PG_CONTAINER" pg_isready -U odoo >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

# Cài các module của 5 miền trên database mới (không nạp dữ liệu demo).
# purchase_requisition là module con chuẩn của Purchase trong Odoo 17 Community cho Blanket Orders.
docker run --rm \
  --network "$NET_NAME" \
  -e HOST=db \
  -e USER=odoo \
  -e PASSWORD=odoo \
  "$ODOO_IMAGE" \
  odoo -d "$DB_NAME" --db_host=db --db_user=odoo --db_password=odoo \
  -i account,hr,sale_management,stock,purchase,purchase_requisition \
  --stop-after-init --without-demo=all

DUMP_ARGS=()
for tbl in "${TABLES[@]}"; do
  DUMP_ARGS+=(-t "public.$tbl")
done

# Lọc dòng meta-command \restrict / \unrestrict của pg_dump 16.16+ để tệp là SQL thuần và ổn định qua các lần chạy.
docker exec "$PG_CONTAINER" pg_dump \
  -U odoo -d "$DB_NAME" \
  --schema-only --no-owner --no-privileges \
  "${DUMP_ARGS[@]}" \
  | grep -v -E '^\\(un)?restrict ' > "$OUT_SQL"

# Chèn phía database của các chỗ lệch cài sẵn trong lech_cai_san.json (L01, L05, L07, L09: CHECK IN; L04: độ dài PIN).
# Odoo ORM không sinh CHECK IN cho trường Selection ở tầng PostgreSQL, nên các ràng buộc này là do bộ dữ liệu thêm vào.
python3 - "$OUT_SQL" <<'PY'
import re
import sys
from pathlib import Path

p = Path(sys.argv[1])
sql = p.read_text(encoding="utf-8")

# (bảng, cột, giá trị cho phép) — giá trị lấy đúng mã Selection của Odoo 17 nhưng bỏ bớt một số trạng thái
# (purchase_order bỏ 'to approve' và 'done') để tài liệu và database lệch nhau có chủ đích.
CHECKS = [
    ("account_move", "state", ["draft", "posted", "cancel"]),                # L01
    ("sale_order", "state", ["draft", "sent", "sale", "cancel"]),            # L05
    ("stock_scrap", "state", ["draft", "done"]),                             # L07
    ("purchase_order", "state", ["draft", "sent", "purchase", "cancel"]),    # L09
]


def them_check(text: str, bang: str, cot: str, gia_tri: list[str]) -> str:
    m = re.search(rf"^CREATE TABLE public\.{bang} \(\n(.*?)\n\);", text, flags=re.MULTILINE | re.DOTALL)
    if not m:
        raise RuntimeError(f"Không thấy CREATE TABLE {bang}")
    ds = ", ".join(f"'{v}'" for v in gia_tri)
    than = m.group(1) + f",\n    CONSTRAINT ck_{bang}_{cot} CHECK ({cot} IN ({ds}))"
    return text[: m.start(1)] + than + text[m.end(1):]


for bang, cot, gia_tri in CHECKS:
    sql = them_check(sql, bang, cot, gia_tri)

# L04: hr_employee.pin giới hạn 4 ký tự (Odoo để không giới hạn); tài liệu ghi PIN sáu chữ số.
sql, n = re.subn(r"(CREATE TABLE public\.hr_employee \(\n(?:.*?\n)*?    pin )character varying,",
                 r"\1character varying(4),", sql, count=1, flags=re.MULTILINE)
if n != 1:
    raise RuntimeError("Không thấy cột hr_employee.pin")

p.write_text(sql, encoding="utf-8")
PY

echo "Đã xuất cấu trúc ra: $(basename "$OUT_SQL")"
