# Nhà cung cấp model (Claude API, DeepSeek) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bước "Đề xuất ontology" gọi được Claude qua API key và DeepSeek (API của DeepSeek hoặc tự host), không chỉ `claude -p` trên máy; người dùng thấy tài liệu sẽ được gửi tới đâu trước khi bấm.

**Architecture:** Mô-đun mới `studio/models.py` gom mọi cách gọi model sau một chữ ký duy nhất `Runner = Callable[[str], str]` mà `extract.propose(..., runner=...)` đã nhận sẵn (`studio/extract.py:152`). Chọn nhà cung cấp bằng biến môi trường lúc chạy app (một triển khai, một nhà cung cấp). Phần kiểm câu trích chống bịa trong `extract.verify` giữ nguyên cho mọi nhà cung cấp.

**Tech Stack:** Python ≥3.12; gói `anthropic` (SDK chính thức) cho Claude; gói `openai` cho DeepSeek (API kiểu OpenAI, cũng dùng cho máy chủ tự host như vLLM, Ollama).

**Spec:** Không có spec riêng; PO giao ngày 30/11/2026 ("gọi model claude deepseek") và để Claude quyết cách làm. Mục đích: FDE triển khai ở dự án khách, nơi không có `claude` CLI đăng nhập tài khoản cá nhân; là điều kiện của dự án "server nhiều người dùng".

## Global Constraints

- Mặc định giữ hành vi cũ: không đặt biến môi trường nào thì vẫn gọi `claude -p` như hiện nay.
- Khoá API chỉ đọc từ biến môi trường, không bao giờ ghi vào file, log, JSON trả về hay giao diện.
- Mọi lỗi cấu hình (nhà cung cấp sai tên, `ONTO_EFFORT` sai, thiếu khoá) và lỗi gọi model ném `RuntimeError` có thông điệp tiếng Việt; không bao giờ nối nguyên `str(exc)` của SDK vào thông điệp (có thể chứa một phần khoá hoặc URL nội bộ); `jobs.py` hiện lỗi đó lên giao diện.
- Cấu hình sai không được làm hỏng các màn khác: chỉ khi bấm Đề xuất mới báo lỗi.
- Test không gọi mạng thật: thay client bằng đồ giả.
- `uv run pytest -q` pass toàn bộ.

## Quyết định của plan

- Biến môi trường:
  | Biến | Ý nghĩa | Mặc định |
  |---|---|---|
  | `ONTO_MODEL_PROVIDER` | `claude_cli` \| `anthropic` \| `deepseek` | `claude_cli` |
  | `ONTO_CLAUDE_MODEL` | model cho `claude_cli` (đã có) và `anthropic` | CLI: để CLI tự chọn; API: `claude-opus-5-5` |
  | `ANTHROPIC_API_KEY` | khoá cho `anthropic` (SDK tự đọc; SDK cũng nhận `ant auth login`) | — |
  | `ONTO_EFFORT` | độ sâu suy nghĩ cho `anthropic`: `low`/`medium`/`high`/`xhigh`/`max` | `high` |
  | `DEEPSEEK_API_KEY` | khoá cho `deepseek` | — (bắt buộc khi base URL là của DeepSeek) |
  | `ONTO_DEEPSEEK_BASE_URL` | đổi sang máy chủ tự host kiểu OpenAI | `https://api.deepseek.com` |
  | `ONTO_DEEPSEEK_MODEL` | tên model | `deepseek-v4-pro` |
- Claude API: model mặc định `claude-opus-5-5` (model Opus hiện hành). Prompt tới ~60.000 ký tự nên gọi dạng stream rồi lấy `get_final_message()`, `max_tokens=64000`, `thinking={"type": "adaptive"}`, `output_config={"effort": ONTO_EFFORT}` (Opus 5.5 mặc định `medium`, nên đặt rõ). Bật dự phòng khi bị từ chối: `client.beta.messages.stream(..., betas=["server-side-fallback-2026-07-01"], fallbacks="default")`. Sau khi có kết quả: `stop_reason == "refusal"` → `RuntimeError("Claude từ chối xử lý tài liệu này (...).")`; `stop_reason == "max_tokens"` → `RuntimeError` báo kết quả bị cắt, đề nghị chia tài liệu nhỏ hơn. Ghép mọi khối `type == "text"`. Lỗi SDK bắt theo chuỗi từ cụ thể tới chung: `AuthenticationError` → "Khoá Claude API sai hoặc thiếu."; `RateLimitError` → "Claude đang giới hạn lượt gọi, thử lại sau."; `APIStatusError`; `APIConnectionError` → "Không nối được tới Claude API." SDK tự thử lại 2 lần với lỗi tạm.
- DeepSeek: `openai.OpenAI(base_url=..., api_key=...)`, `chat.completions.create(model=..., messages=[{"role": "user", "content": prompt}], response_format={"type": "json_object"}, timeout=900)`. Prompt hiện đã đòi đúng một JSON (`studio/extract.py:20`), hợp với chế độ JSON. Lấy `choices[0].message.content`; rỗng → `RuntimeError`. Base URL khác mặc định mà không có khoá thì dùng khoá `"khong-can"` (máy chủ tự host thường không kiểm).
- DeepSeek, lỗi: base URL là `api.deepseek.com` mà thiếu `DEEPSEEK_API_KEY` → `RuntimeError("Thiếu khoá DEEPSEEK_API_KEY cho DeepSeek API.")` trước khi gọi. Bắt theo chuỗi `openai.AuthenticationError` → "Khoá DeepSeek sai hoặc thiếu."; `openai.RateLimitError` → "DeepSeek đang giới hạn lượt gọi, thử lại sau."; `openai.APITimeoutError`, `openai.APIConnectionError` → "Không nối được tới {gui_toi}."; `openai.APIStatusError` → "DeepSeek báo lỗi {status_code}.".
- Tên model đã đối chiếu ngày 30/11/2026: `claude-opus-5-5` theo tài liệu Claude API hiện hành; `deepseek-v4-pro` và `deepseek-flash` theo https://api-docs.deepseek.com/quick_start/pricing (trang ghi `deepseek-chat`, `deepseek-reasoner` đã ngừng). Gọi thẳng `api.anthropic.com`, `api.deepseek.com`, không qua proxy.
- `fallbacks`: sau `uv add anthropic`, kiểm `"fallbacks" in inspect.signature(anthropic.Anthropic(api_key="x").beta.messages.stream).parameters`. Có thì truyền `fallbacks="default"`; không có (SDK cũ hơn tài liệu) thì truyền qua `extra_body={"fallbacks": "default"}` và ghi chú trong code. Test `test_sdk_that_nhan_tham_so` kiểm điều này trên SDK thật (không gọi mạng).
- `ONTO_EFFORT` ngoài `low`/`medium`/`high`/`xhigh`/`max` → `RuntimeError` liệt kê giá trị hợp lệ, trước khi gọi API.
- `extract.verify` ghi `proposed_by` theo nhà cung cấp (`models.ten_hien_tai()`, ví dụ `"anthropic:claude-opus-5-5"`) thay cho chữ `"claude"` cứng.
- Vì sao DeepSeek dùng gói `openai` chứ không dùng đường `https://api.deepseek.com/anthropic`: gói `openai` nói được với cả DeepSeek lẫn máy chủ tự host (vLLM, Ollama), là lý do chính để có DeepSeek ở dự án khách.
- `thong_tin() -> dict` trả `{"nha_cung_cap", "model", "gui_toi", "loi"}` để giao diện hiện; `gui_toi` là `host[:port]` lấy bằng `urllib.parse.urlsplit` (bỏ user, mật khẩu, đường dẫn, query), ví dụ `api.anthropic.com`, `api.deepseek.com`, `127.0.0.1:8000`, hoặc `"Claude qua claude CLI trên máy này"`. Không bao giờ có khoá. **Không bao giờ ném lỗi**: cấu hình sai thì trả `loi` là câu tiếng Việt (ví dụ "ONTO_MODEL_PROVIDER='openai' không hợp lệ; chọn claude_cli, anthropic hoặc deepseek."), các khoá khác để `""`; `loi` rỗng khi cấu hình đúng.

## Review Focus

1. `ONTO_MODEL_PROVIDER` gõ sai (`Anthropic`, `openai`) → lỗi tiếng Việt liệt kê giá trị hợp lệ khi bấm Đề xuất, app vẫn chạy và các màn khác vẫn mở (Task 1).
2. Thiếu khoá → lỗi rõ khi bấm Đề xuất, không lỗi lúc khởi động app (Task 1).
3. Claude từ chối hoặc kết quả bị cắt vì `max_tokens` → `RuntimeError` tiếng Việt, không nhét chuỗi dở vào `parse` (Task 1).
4. DeepSeek trả JSON bọc trong ```` ``` ```` hoặc kèm chữ → `extract.parse` sẵn có vẫn xử lý; test giữ điều này (Task 1).
5. Khoá API không xuất hiện trong `thong_tin()`, `GET /api/{domain}`, thông điệp lỗi (Task 1, Task 2).

## Bảng task và phân công

Bậc model: Hydrogen < Neon < Carbon. Claude viết thì `agy / carbon` review; `agy` viết thì Claude review.

| Task | Worktree | Phạm vi file | Lệnh xác nhận xong | Agent | Lý do |
|---|---|---|---|---|---|
| 1 | `nha-cung-cap` | `studio/models.py`, `studio/extract.py`, `pyproject.toml`, `uv.lock`, `tests/test_models.py`, `README.md` | `uv run pytest -q` | `claude`, review `agy / carbon` | Gọi API trả tiền, giữ khoá bí mật, xử lý từ chối và lỗi: sai khó thấy bằng test |
| 2 | `hien-model` | `studio/app.py`, `studio/ui/index.html`, `tests/test_api.py` | `uv run pytest -q` + xem trình duyệt | `agy / hydrogen` | Thêm một khoá vào API và một dòng chữ cạnh nút Đề xuất, theo kiểu có sẵn |

Đợt chạy: Task 1 → gộp → Task 2.

---

### Task 1: `studio/models.py`

**Files:**
- Create: `studio/models.py`, `tests/test_models.py`
- Modify: `tests/conftest.py` (xoá biến môi trường model), `studio/extract.py` (bỏ `run_claude` khỏi đây, `propose` dùng `models.chon()` khi không truyền `runner`), `pyproject.toml`/`uv.lock` (`uv add anthropic openai`), `README.md` (mục "Cách máy đề xuất": bảng biến môi trường)

**Interfaces:**
- Produces:
  - `Runner = Callable[[str], str]`
  - `NHA_CUNG_CAP = ("claude_cli", "anthropic", "deepseek")`
  - `chon(ten: str | None = None) -> Runner`: `ten` bỏ trống thì đọc `ONTO_MODEL_PROVIDER`; sai tên → `RuntimeError` liệt kê `NHA_CUNG_CAP`. Không tạo client mạng lúc gọi `chon` (tạo khi chạy runner), để thiếu khoá chỉ lỗi lúc đề xuất.
  - `chay_claude_cli(prompt) -> str`: chính là `extract.run_claude` hiện nay, chuyển sang đây.
  - `chay_anthropic(prompt, *, client=None) -> str`, `chay_deepseek(prompt, *, client=None) -> str`: `client` để test truyền đồ giả.
  - `thong_tin() -> dict` như mục Quyết định.
- `extract.run_claude` giữ làm tên cũ trỏ tới `models.chay_claude_cli` để `tests/test_api.py:35` (monkeypatch `extract.run_claude`) vẫn chạy; `propose` dùng `runner or _mac_dinh()`: nếu `extract.run_claude is not models.chay_claude_cli` (test đã thay nó) thì trả `extract.run_claude`; ngược lại trả `models.chon()`. `tests/conftest.py` thêm `monkeypatch.delenv` cho `ONTO_MODEL_PROVIDER`, `ONTO_EFFORT`, `ONTO_CLAUDE_MODEL`, `ONTO_DEEPSEEK_*`, `DEEPSEEK_API_KEY` để biến môi trường ngoài shell không làm lệch test.
  - `ten_hien_tai() -> str` cho `proposed_by`.

- [ ] **Step 1:** `uv add anthropic openai`.
- [ ] **Step 2: Viết test thất bại** `tests/test_models.py` (đồ giả cho client, không mạng):
  - `test_chon_mac_dinh_la_claude_cli`; `test_chon_sai_ten` (Review Focus 1).
  - `test_anthropic_goi_dung_tham_so`: đồ giả ghi lại tham số; kiểm `model == "claude-opus-5-5"` (hoặc `ONTO_CLAUDE_MODEL`), có `thinking={"type": "adaptive"}`, `output_config["effort"] == "high"`, có `fallbacks`, prompt nằm trong `messages[0]`; ghép đúng nhiều khối text, bỏ khối thinking.
  - `test_anthropic_tu_choi_va_bi_cat` (Review Focus 3).
  - `test_anthropic_loi_khoa`: đồ giả ném `anthropic.AuthenticationError` → `RuntimeError` tiếng Việt, thông điệp không chứa giá trị `ANTHROPIC_API_KEY` đã đặt (Review Focus 2, 5).
  - `test_deepseek_goi_dung_tham_so`: `response_format == {"type": "json_object"}`, `model == "deepseek-v4-pro"`, base URL mặc định; `ONTO_DEEPSEEK_BASE_URL=http://127.0.0.1:8000/v1` không có khoá vẫn tạo được client.
  - `test_deepseek_rong` → `RuntimeError`.
  - `test_deepseek_loi_khoa_va_mang`: thiếu `DEEPSEEK_API_KEY` với base URL mặc định → `RuntimeError` trước khi gọi; đồ giả ném `openai.AuthenticationError` (thông điệp chứa `sk-bi-mat`) → `RuntimeError` không chứa `sk-bi-mat`; `openai.APIConnectionError` → thông điệp có `gui_toi`.
  - `test_effort_sai` → `RuntimeError` liệt kê giá trị hợp lệ.
  - `test_thong_tin_khong_nem_loi`: `ONTO_MODEL_PROVIDER=openai` → `thong_tin()` trả `loi` khác rỗng, không ném; base URL `http://u:mat-khau@10.0.0.5:8000/v1?api_key=xyz` → `gui_toi == "10.0.0.5:8000"`.
  - `test_sdk_that_nhan_tham_so`: theo mục `fallbacks` ở trên, trên SDK đã cài.
  - `test_proposed_by_theo_nha_cung_cap`.
  - `test_propose_qua_deepseek` (Review Focus 4): `extract.propose(bo, runner=<runner deepseek với đồ giả trả "```json\n{...}\n```">)` thêm được mục có câu trích thật.
  - `test_thong_tin_khong_lo_khoa` (Review Focus 5): với mỗi nhà cung cấp, `thong_tin()` đúng `gui_toi` và chuỗi JSON của nó không chứa khoá đã đặt.
- [ ] **Step 3:** `uv run pytest -q tests/test_models.py` → FAIL.
- [ ] **Step 4:** Viết `studio/models.py`, sửa `extract.py`.
- [ ] **Step 5:** `uv run pytest -q` → toàn bộ PASS (gồm test cũ của `extract` và `api`).
- [ ] **Step 6:** README: bảng biến môi trường; một câu cảnh báo "tài liệu được gửi nguyên văn tới nhà cung cấp đã chọn".
- [ ] **Step 7:** Commit `feat(models): gọi Claude API và DeepSeek bên cạnh claude CLI`.

### Task 2: Cho người dùng thấy tài liệu gửi tới đâu

**Files:**
- Modify: `studio/app.py` (`board` thêm khoá `model: models.thong_tin()`), `studio/ui/index.html` (tab Tài liệu, ngay trên nút "Đề xuất ontology"), `tests/test_api.py`

- [ ] **Step 1: Test thất bại** `test_board_co_model`: `GET /api/{domain}` có `model` với đủ `nha_cung_cap`, `model`, `gui_toi`, `loi`; đặt `ONTO_MODEL_PROVIDER=deepseek`, `DEEPSEEK_API_KEY=sk-bi-mat` → chuỗi trả về không chứa `sk-bi-mat`. `test_board_khi_provider_sai`: `ONTO_MODEL_PROVIDER=openai` → `GET /api/{domain}` vẫn 200, `model.loi` khác rỗng.
- [ ] **Step 2:** Thêm khoá.
- [ ] **Step 3:** Giao diện: một dòng chữ nhỏ trên nút "Đề xuất ontology": "Máy đề xuất: {model}. Tài liệu sẽ được gửi tới {gui_toi}." kèm icon; lời lẽ đời thường, theo kiểu `.agent-state` đang có. `model.loi` khác rỗng → dòng cảnh báo màu vàng hiện `loi`, nút Đề xuất vẫn bấm được (bấm thì lỗi hiện như lỗi đề xuất khác).
- [ ] **Step 3b:** Bỏ chữ "Claude" cứng: chân sidebar (`studio/ui/index.html:322`) thành "Tài liệu được gửi tới nhà cung cấp model để đề xuất…"; gợi ý khi đề xuất lỗi (`:374`) thành câu trung lập nêu `gui_toi` ("Kiểm tra cấu hình model và mạng tới {gui_toi}, rồi bấm Đề xuất lại.").
- [ ] **Step 4:** `uv run pytest -q` → PASS; chạy app ở cổng 8031 với `ONTO_DATA` tạm, chụp tab Tài liệu ở 3 cấu hình (mặc định, `anthropic`, `deepseek` với base URL tự host) vào `.ai/anh-chup/`.
- [ ] **Step 5:** Commit `feat(ui): cho biết tài liệu gửi tới nhà cung cấp model nào`.
