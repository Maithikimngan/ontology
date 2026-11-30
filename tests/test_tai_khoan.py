import json
import multiprocessing
import os

import pytest

from studio import tai_khoan as tk

MK = "mat-khau-du-dai-1"
MK2 = "mat-khau-moi-dai-2"


def _file(data):
    return data / "nguoi-dung.json"


# --- thêm, đọc, ràng buộc ---

def test_them_va_doc(data):
    tk.them("an", MK, "duyet", ten_hien_thi="Anh An")
    t = tk.lay("an")
    assert t.ten == "an" and t.ten_hien_thi == "Anh An" and t.vai_tro == "duyet"
    assert t.khoa is False and t.phien_so == 0 and t.tao_luc
    assert set(tk.doc()) == {"an"}
    assert tk.lay("khong-co") is None


def test_doc_khi_chua_co_file(data):
    assert tk.doc() == {}
    assert tk.lay("an") is None


def test_bam_argon2id_khong_chua_mat_khau(data):
    tk.them("an", MK, "xem")
    tho = _file(data).read_text(encoding="utf-8")
    assert MK not in tho
    assert tk.lay("an").mat_khau_bam.startswith("$argon2id$")


def test_file_chi_chu_doc_duoc(data):
    tk.them("an", MK, "xem")
    assert (os.stat(_file(data)).st_mode & 0o077) == 0


@pytest.mark.parametrize("ten", ["", "a", "An", "-an", ".an", "an hai", "an/../x", "á", "a" * 42, "an\n"])
def test_ten_khong_hop_le(data, ten):
    with pytest.raises(ValueError):
        tk.them(ten, MK, "xem")


@pytest.mark.parametrize("ten", ["an", "a1", "nguyen.van-an_2", "0x", "a" * 41])
def test_ten_hop_le(data, ten):
    tk.them(ten, MK, "xem")
    assert tk.lay(ten)


def test_mat_khau_ngan_bi_tu_choi(data):
    with pytest.raises(ValueError):
        tk.them("an", "a" * 11, "xem")
    tk.them("an", "a" * 12, "xem")
    with pytest.raises(ValueError):
        tk.doi_mat_khau("an", "ngan")


@pytest.mark.parametrize("vt", ["", "admin", "Xem", "quantri", None])
def test_vai_tro_khong_hop_le(data, vt):
    with pytest.raises(ValueError):
        tk.them("an", MK, vt)


def test_them_trung_ten(data):
    tk.them("an", MK, "xem")
    with pytest.raises(ValueError):
        tk.them("an", MK2, "duyet")
    assert tk.lay("an").vai_tro == "xem"


def test_sua_tai_khoan_khong_co(data):
    for f, args in ((tk.doi_mat_khau, (MK,)), (tk.doi_vai_tro, ("xem",)), (tk.khoa, (True,))):
        with pytest.raises(ValueError):
            f("khong-co", *args)


def test_hang_so():
    assert tk.VAI_TRO == ("xem", "duyet", "quan_tri")
    assert tk.CAP == {"xem": 1, "duyet": 2, "quan_tri": 3}


# --- mật khẩu ---

def test_kiem_mat_khau(data):
    tk.them("an", MK, "xem")
    assert tk.kiem_mat_khau("an", MK).ten == "an"
    assert tk.kiem_mat_khau("an", MK2) is None
    assert tk.kiem_mat_khau("an", "") is None
    assert tk.kiem_mat_khau("khong-co", MK) is None


def test_ten_khong_co_van_verify_bam_hang(data, monkeypatch):
    goi = []
    goc = tk._ph

    class Theo:
        hash = staticmethod(goc.hash)

        @staticmethod
        def verify(h, m):
            goi.append(h)
            return goc.verify(h, m)

    monkeypatch.setattr(tk, "_ph", Theo())
    assert tk.kiem_mat_khau("khong-co", MK) is None
    assert tk.kiem_mat_khau("TEN SAI!", MK) is None
    assert len(goi) == 2 and all(h.startswith("$argon2id$") for h in goi)


def test_tai_khoan_bi_khoa_khong_dang_nhap_duoc(data):
    tk.them("qt", MK, "quan_tri")
    tk.them("an", MK, "xem")
    tk.khoa("an", True)
    assert tk.kiem_mat_khau("an", MK) is None
    tk.khoa("an", False)
    assert tk.kiem_mat_khau("an", MK).ten == "an"


def test_doi_mat_khau(data):
    tk.them("an", MK, "xem")
    tk.doi_mat_khau("an", MK2)
    assert tk.kiem_mat_khau("an", MK) is None
    assert tk.kiem_mat_khau("an", MK2).ten == "an"
    assert tk.lay("an").doi_mat_khau_luc


# --- phien_so ---

def test_phien_so_tang(data):
    tk.them("qt", MK, "quan_tri")
    tk.them("an", MK, "xem")
    so = lambda: tk.lay("an").phien_so  # noqa: E731
    tk.doi_mat_khau("an", MK2)
    assert so() == 1
    tk.khoa("an", True)
    assert so() == 2
    tk.khoa("an", False)
    assert so() == 3
    tk.doi_vai_tro("an", "duyet")
    assert so() == 4
    assert tk.lay("qt").phien_so == 0


# --- quản trị cuối cùng (Review Focus 5) ---

def test_khong_khoa_quan_tri_cuoi_cung(data):
    tk.them("qt", MK, "quan_tri")
    with pytest.raises(ValueError):
        tk.khoa("qt", True)
    assert tk.lay("qt").khoa is False and tk.lay("qt").phien_so == 0


def test_khong_ha_vai_tro_quan_tri_cuoi_cung(data):
    tk.them("qt", MK, "quan_tri")
    for vt in ("duyet", "xem"):
        with pytest.raises(ValueError):
            tk.doi_vai_tro("qt", vt)
    assert tk.lay("qt").vai_tro == "quan_tri"


def test_quan_tri_bi_khoa_khong_tinh_la_dang_hoat_dong(data):
    tk.them("qt", MK, "quan_tri")
    tk.them("qt2", MK, "quan_tri")
    tk.khoa("qt2", True)
    with pytest.raises(ValueError):
        tk.khoa("qt", True)
    with pytest.raises(ValueError):
        tk.doi_vai_tro("qt", "xem")
    # Hạ vai trò một quản trị đang bị khoá thì được.
    tk.doi_vai_tro("qt2", "xem")


def test_co_hai_quan_tri_thi_khoa_mot_duoc(data):
    tk.them("qt", MK, "quan_tri")
    tk.them("qt2", MK, "quan_tri")
    tk.khoa("qt2", True)
    assert tk.lay("qt2").khoa is True
    tk.khoa("qt2", False)
    tk.doi_vai_tro("qt2", "duyet")
    assert tk.lay("qt2").vai_tro == "duyet"


# --- quản trị đầu tiên ---

def _mk_file(tmp_path, noi_dung):
    p = tmp_path / "mk.txt"
    p.write_text(noi_dung, encoding="utf-8")
    return p


def test_tao_quan_tri_dau_tien(data, tmp_path, monkeypatch):
    monkeypatch.setenv("ONTO_INIT_ADMIN_USER", "qt")
    monkeypatch.setenv("ONTO_INIT_ADMIN_PASSWORD_FILE", str(_mk_file(tmp_path, MK + "\n")))
    assert tk.tao_quan_tri_dau_tien() is True
    assert tk.lay("qt").vai_tro == "quan_tri"
    assert tk.kiem_mat_khau("qt", MK)  # bỏ một dấu xuống dòng cuối
    # Chạy lần hai: đã có tài khoản thì bỏ qua, không đổi mật khẩu.
    monkeypatch.setenv("ONTO_INIT_ADMIN_PASSWORD_FILE", str(_mk_file(tmp_path, MK2)))
    assert tk.tao_quan_tri_dau_tien() is False
    assert tk.kiem_mat_khau("qt", MK)


def test_tao_quan_tri_dau_tien_bo_qua_khi_da_co_tai_khoan(data, tmp_path, monkeypatch):
    tk.them("an", MK, "xem")
    monkeypatch.setenv("ONTO_INIT_ADMIN_USER", "qt")
    monkeypatch.setenv("ONTO_INIT_ADMIN_PASSWORD_FILE", str(_mk_file(tmp_path, MK)))
    assert tk.tao_quan_tri_dau_tien() is False
    assert tk.lay("qt") is None


def test_tao_quan_tri_dau_tien_khong_cau_hinh(data, monkeypatch):
    monkeypatch.delenv("ONTO_INIT_ADMIN_USER", raising=False)
    monkeypatch.delenv("ONTO_INIT_ADMIN_PASSWORD_FILE", raising=False)
    assert tk.tao_quan_tri_dau_tien() is False
    assert tk.doc() == {}


def test_tao_quan_tri_dau_tien_mat_khau_ngan(data, tmp_path, monkeypatch):
    monkeypatch.setenv("ONTO_INIT_ADMIN_USER", "qt")
    # 11 ký tự + xuống dòng: chỉ bỏ một dấu xuống dòng nên vẫn ngắn.
    monkeypatch.setenv("ONTO_INIT_ADMIN_PASSWORD_FILE", str(_mk_file(tmp_path, "a" * 11 + "\n")))
    with pytest.raises(ValueError):
        tk.tao_quan_tri_dau_tien()
    assert tk.doc() == {}


def test_tao_quan_tri_dau_tien_chi_bo_mot_dong(data, tmp_path, monkeypatch):
    monkeypatch.setenv("ONTO_INIT_ADMIN_USER", "qt")
    # Chỉ bỏ một dấu xuống dòng cuối; dấu còn lại làm mật khẩu chứa xuống dòng → bị từ chối.
    monkeypatch.setenv("ONTO_INIT_ADMIN_PASSWORD_FILE", str(_mk_file(tmp_path, MK + "\n\n")))
    with pytest.raises(ValueError):
        tk.tao_quan_tri_dau_tien()
    assert tk.doc() == {}


def test_tao_quan_tri_dau_tien_thieu_file(data, tmp_path, monkeypatch):
    monkeypatch.setenv("ONTO_INIT_ADMIN_USER", "qt")
    monkeypatch.setenv("ONTO_INIT_ADMIN_PASSWORD_FILE", str(tmp_path / "khong-co.txt"))
    with pytest.raises(ValueError):
        tk.tao_quan_tri_dau_tien()


# --- hai tiến trình (Review Focus 4) ---

def _them_nhieu(thu_muc, tien_to, so, ket_qua):
    # Tiến trình con nhận thư mục dữ liệu tường minh, không dựa vào biến môi trường thừa kế.
    os.environ["ONTO_DATA"] = thu_muc
    try:
        for i in range(so):
            tk.them(f"{tien_to}{i}", MK, "xem")
        ket_qua.put(None)
    except BaseException as e:  # noqa: BLE001
        ket_qua.put(repr(e))


def test_hai_tien_trinh_cung_them(data):
    # Bắt đầu từ thư mục trống (chưa có thư mục, chưa có file) để phủ cả cuộc đua tạo file lần đầu.
    assert not data.exists()
    ctx = multiprocessing.get_context("spawn")
    q = ctx.Queue()
    ps = [ctx.Process(target=_them_nhieu, args=(str(data), p, 50, q)) for p in ("a", "b")]
    for p in ps:
        p.start()
    loi = [q.get(timeout=300) for _ in ps]
    for p in ps:
        p.join(timeout=60)
    assert loi == [None, None]
    tho = json.loads(_file(data).read_text(encoding="utf-8"))
    assert len(tho["tai_khoan"]) == 100  # file đọc được
    ds = tk.doc()
    assert len(ds) == 100
    assert {f"a{i}" for i in range(50)} | {f"b{i}" for i in range(50)} == set(ds)
    assert not [f for f in os.listdir(data) if f.endswith(".tmp")]


# --- CLI ---

def _getpass(monkeypatch, *tra_loi):
    it = iter(tra_loi)
    monkeypatch.setattr(tk.getpass, "getpass", lambda prompt="": next(it))


def test_cli_add_va_list(data, monkeypatch, capsys):
    _getpass(monkeypatch, MK, MK)
    assert tk.main(["add", "qt", "--vai-tro", "quan_tri", "--ten-hien-thi", "Quản trị"]) == 0
    assert tk.lay("qt").ten_hien_thi == "Quản trị"
    capsys.readouterr()
    assert tk.main(["list"]) == 0
    out = capsys.readouterr().out
    assert "qt" in out and "quan_tri" in out
    assert "$argon2" not in out and MK not in out


def test_cli_add_mat_khau_khong_khop(data, monkeypatch, capsys):
    _getpass(monkeypatch, MK, MK2)
    assert tk.main(["add", "an", "--vai-tro", "xem"]) != 0
    assert tk.lay("an") is None
    cap = capsys.readouterr()
    assert MK not in cap.out + cap.err and MK2 not in cap.out + cap.err


def test_cli_add_mat_khau_ngan(data, monkeypatch, capsys):
    _getpass(monkeypatch, "ngan", "ngan")
    assert tk.main(["add", "an", "--vai-tro", "xem"]) != 0
    assert tk.lay("an") is None
    assert "ngan" not in capsys.readouterr().out


def test_cli_passwd_role_lock_unlock(data, monkeypatch):
    tk.them("qt", MK, "quan_tri")
    tk.them("an", MK, "xem")
    _getpass(monkeypatch, MK2, MK2)
    assert tk.main(["passwd", "an"]) == 0
    assert tk.kiem_mat_khau("an", MK2)
    assert tk.main(["role", "an", "duyet"]) == 0
    assert tk.lay("an").vai_tro == "duyet"
    assert tk.main(["lock", "an"]) == 0
    assert tk.lay("an").khoa is True
    assert tk.main(["unlock", "an"]) == 0
    assert tk.lay("an").khoa is False


def test_cli_tu_choi_quan_tri_cuoi_cung(data, capsys):
    tk.them("qt", MK, "quan_tri")
    assert tk.main(["lock", "qt"]) != 0
    assert tk.main(["role", "qt", "xem"]) != 0
    assert "quản trị" in capsys.readouterr().err
    t = tk.lay("qt")
    assert t.khoa is False and t.vai_tro == "quan_tri"


def test_cli_vai_tro_sai(data, monkeypatch):
    _getpass(monkeypatch, MK, MK)
    with pytest.raises(SystemExit):
        tk.main(["add", "an", "--vai-tro", "admin"])
    assert tk.lay("an") is None


# --- sửa theo review ---

class _Theo:
    """Bọc PasswordHasher (có __slots__ nên không monkeypatch thẳng được) để ghi lại các lần verify."""

    def __init__(self, goc):
        self.goc, self.goi = goc, []

    def hash(self, m):
        return self.goc.hash(m)

    def verify(self, h, m):
        self.goi.append((h, m))
        return self.goc.verify(h, m)


@pytest.mark.parametrize("ten", ["an", "khong-co"])
def test_dang_nhap_mat_khau_qua_dai_khong_dua_vao_argon2(data, monkeypatch, ten):
    tk.them("an", MK, "xem")
    theo = _Theo(tk._ph)
    monkeypatch.setattr(tk, "_ph", theo)
    assert tk.kiem_mat_khau(ten, "x" * 1_000_000) is None
    # Vẫn chạy verify đúng một lần (thời gian như nhau) nhưng trên chuỗi rỗng.
    assert len(theo.goi) == 1 and theo.goi[0][1] == ""


def test_dang_nhap_mat_khau_dung_toi_da_van_duoc(data):
    mk = "y" * 1024
    tk.them("an", mk, "xem")
    assert tk.kiem_mat_khau("an", mk).ten == "an"


def test_file_mat_khau_quan_tri_khong_phai_utf8(data, tmp_path, monkeypatch):
    bi_mat = b"BI-MAT-\xff\xfe-mat-khau"
    p = tmp_path / "mk.bin"
    p.write_bytes(bi_mat)
    monkeypatch.setenv("ONTO_INIT_ADMIN_USER", "qt")
    monkeypatch.setenv("ONTO_INIT_ADMIN_PASSWORD_FILE", str(p))
    with pytest.raises(ValueError) as e:
        tk.tao_quan_tri_dau_tien()
    assert type(e.value) is ValueError
    assert e.value.__suppress_context__ and e.value.__cause__ is None
    assert "BI-MAT" not in str(e.value) and "BI-MAT" not in repr(e.value.args)


def test_file_mat_khau_quan_tri_la_thu_muc(data, tmp_path, monkeypatch):
    monkeypatch.setenv("ONTO_INIT_ADMIN_USER", "qt")
    monkeypatch.setenv("ONTO_INIT_ADMIN_PASSWORD_FILE", str(tmp_path))
    with pytest.raises(ValueError) as e:
        tk.tao_quan_tri_dau_tien()
    assert type(e.value) is ValueError and e.value.__suppress_context__


@pytest.mark.parametrize("bien", ["ONTO_INIT_ADMIN_USER", "ONTO_INIT_ADMIN_PASSWORD_FILE"])
def test_tao_quan_tri_dau_tien_thieu_mot_bien(data, tmp_path, monkeypatch, bien):
    monkeypatch.setenv("ONTO_INIT_ADMIN_USER", "qt")
    monkeypatch.setenv("ONTO_INIT_ADMIN_PASSWORD_FILE", str(_mk_file(tmp_path, MK)))
    monkeypatch.delenv(bien)
    with pytest.raises(ValueError) as e:
        tk.tao_quan_tri_dau_tien()
    con_lai = ({"ONTO_INIT_ADMIN_USER", "ONTO_INIT_ADMIN_PASSWORD_FILE"} - {bien}).pop()
    assert bien in str(e.value) and con_lai in str(e.value)
    assert tk.doc() == {}


_BAN_GHI_DUNG = {"ten": "an", "ten_hien_thi": "", "vai_tro": "xem", "mat_khau_bam": "$argon2id$x", "phien_so": 0,
                 "khoa": False, "tao_luc": "2026-11-30T00:00:00+00:00", "doi_mat_khau_luc": ""}


def _hong(**sua):
    r = dict(_BAN_GHI_DUNG, **sua)
    for k, v in list(r.items()):
        if v is _XOA:
            del r[k]
    return json.dumps({"tai_khoan": {"an": r}}).encode()


_XOA = object()

_FILE_HONG = [
    b"{",
    b"\xff\xfe\x00{}",
    b"[]",
    b'{"tai_khoan": []}',
    b'{"tai_khoan": {"an": 5}}',
    b'{"tai_khoan": {"an": {}}}',
    _hong(vai_tro=_XOA),
    _hong(mat_khau_bam=_XOA),
    _hong(mat_khau_bam=5),
    _hong(vai_tro="admin"),
    _hong(phien_so="1"),
    _hong(phien_so=True),
    _hong(khoa="false"),
    _hong(ten="khac"),
    _hong(ten_hien_thi=None),
]


@pytest.mark.parametrize("tho", _FILE_HONG)
def test_file_tai_khoan_hong(data, tho, capsys):
    data.mkdir(parents=True)
    _file(data).write_bytes(tho)
    for goi in (tk.doc, lambda: tk.lay("an"), lambda: tk.them("moi", MK, "xem"), lambda: tk.khoa("an", True),
                lambda: tk.kiem_mat_khau("an", MK)):
        with pytest.raises(ValueError) as e:
            goi()
        assert type(e.value) is ValueError
        assert e.value.__suppress_context__ or e.value.__context__ is None
        assert "File tài khoản" in str(e.value)
    assert tk.main(["list"]) == 1
    cap = capsys.readouterr()
    assert "Lỗi: File tài khoản" in cap.err and "Traceback" not in cap.err
    assert _file(data).read_bytes() == tho  # không ghi đè file hỏng
    assert not [f for f in os.listdir(data) if f.endswith(".tmp")]


def test_viec_khong_doi_gi_thi_khong_ghi_file(data, monkeypatch):
    tk.them("qt", MK, "quan_tri")
    tk.them("an", MK, "xem")
    ghi = []
    goc = tk._ghi
    monkeypatch.setattr(tk, "_ghi", lambda p, ds: ghi.append(1) or goc(p, ds))
    tk.doi_vai_tro("an", "xem")
    tk.khoa("an", False)
    tk.doi_vai_tro("qt", "quan_tri")
    assert ghi == []
    assert tk.lay("an").phien_so == 0 and tk.lay("qt").phien_so == 0
    tk.khoa("an", True)
    assert ghi == [1]


def test_tao_quan_tri_dau_tien_bo_qua_trong_khoa_khong_ghi(data, tmp_path, monkeypatch):
    # Mô phỏng tiến trình khác vừa tạo tài khoản sau lần kiểm đầu: nhánh bỏ qua trong khoá không được ghi.
    tk.them("an", MK, "xem")
    monkeypatch.setenv("ONTO_INIT_ADMIN_USER", "qt")
    monkeypatch.setenv("ONTO_INIT_ADMIN_PASSWORD_FILE", str(_mk_file(tmp_path, MK)))
    monkeypatch.setattr(tk, "doc", lambda: {})
    ghi = []
    monkeypatch.setattr(tk, "_ghi", lambda p, ds: ghi.append(1))
    assert tk.tao_quan_tri_dau_tien() is False
    assert ghi == []


@pytest.mark.parametrize("mk", [MK + "\n", "\n" + MK, "mat-khau\ndai-du-roi", "mat-khau\rdai-du-roi"])
def test_mat_khau_chua_xuong_dong_bi_tu_choi(data, mk):
    with pytest.raises(ValueError):
        tk.them("an", mk, "xem")
    tk.them("an", MK, "xem")
    with pytest.raises(ValueError):
        tk.doi_mat_khau("an", mk)


def test_mat_khau_qua_dai_bi_tu_choi_khi_tao(data):
    with pytest.raises(ValueError):
        tk.them("an", "z" * 1025, "xem")
    tk.them("an", "z" * 1024, "xem")


def test_bam_gia_tinh_san_luc_import():
    assert isinstance(tk._BAM_GIA, str) and tk._BAM_GIA.startswith("$argon2id$")


@pytest.mark.parametrize("ten_ht", ["x" * 101, "An\nHai", "An\tHai", "An\x00", "An\x7f", "An\x85", "An‮"])
def test_ten_hien_thi_khong_hop_le(data, ten_ht):
    with pytest.raises(ValueError):
        tk.them("an", MK, "xem", ten_hien_thi=ten_ht)
    assert tk.lay("an") is None


def test_ten_hien_thi_tieng_viet_duoc(data):
    tk.them("an", MK, "xem", ten_hien_thi="Nguyễn Văn Ân")
    assert tk.lay("an").ten_hien_thi == "Nguyễn Văn Ân"


def test_repr_str_khong_lo_bam(data):
    t = tk.them("an", MK, "xem")
    for s in (repr(t), str(t), repr(tk.lay("an")), repr(tk.doc())):
        assert "$argon2" not in s and MK not in s


def test_cli_loi_in_ra_stderr_khong_lo_mat_khau(data, monkeypatch, capsys):
    tk.them("qt", MK, "quan_tri")
    _getpass(monkeypatch, MK, MK2)
    assert tk.main(["add", "an", "--vai-tro", "xem"]) == 1
    cap = capsys.readouterr()
    assert "không khớp" in cap.err and cap.out == ""
    _getpass(monkeypatch, "ngan-qua", "ngan-qua")
    assert tk.main(["passwd", "qt"]) == 1
    cap = capsys.readouterr()
    assert "12 ký tự" in cap.err and "ngan-qua" not in cap.out + cap.err
    _getpass(monkeypatch, MK2, MK2)
    assert tk.main(["add", "qt", "--vai-tro", "xem"]) == 1
    cap = capsys.readouterr()
    assert "đã có" in cap.err
    assert tk.main(["lock", "khong-co"]) == 1
    assert "Không có tài khoản" in capsys.readouterr().err
    for s in (MK, MK2):
        assert s not in cap.out + cap.err
