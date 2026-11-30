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
    monkeypatch.setenv("ONTO_INIT_ADMIN_PASSWORD_FILE", str(_mk_file(tmp_path, MK + "\n\n")))
    assert tk.tao_quan_tri_dau_tien() is True
    assert tk.kiem_mat_khau("qt", MK) is None
    assert tk.kiem_mat_khau("qt", MK + "\n")


def test_tao_quan_tri_dau_tien_thieu_file(data, tmp_path, monkeypatch):
    monkeypatch.setenv("ONTO_INIT_ADMIN_USER", "qt")
    monkeypatch.setenv("ONTO_INIT_ADMIN_PASSWORD_FILE", str(tmp_path / "khong-co.txt"))
    with pytest.raises(ValueError):
        tk.tao_quan_tri_dau_tien()


# --- hai tiến trình (Review Focus 4) ---

def _them_nhieu(tien_to, so, ket_qua):
    try:
        for i in range(so):
            tk.them(f"{tien_to}{i}", MK, "xem")
        ket_qua.put(None)
    except BaseException as e:  # noqa: BLE001
        ket_qua.put(repr(e))


def test_hai_tien_trinh_cung_them(data):
    tk.them("qt", MK, "quan_tri")  # tạo thư mục, khởi động file
    ctx = multiprocessing.get_context("spawn")
    q = ctx.Queue()
    ps = [ctx.Process(target=_them_nhieu, args=(p, 50, q)) for p in ("a", "b")]
    for p in ps:
        p.start()
    loi = [q.get(timeout=300) for _ in ps]
    for p in ps:
        p.join(timeout=60)
    assert loi == [None, None]
    tho = json.loads(_file(data).read_text(encoding="utf-8"))
    assert tho  # file đọc được
    ds = tk.doc()
    assert len(ds) == 101
    assert {f"a{i}" for i in range(50)} | {f"b{i}" for i in range(50)} | {"qt"} == set(ds)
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
