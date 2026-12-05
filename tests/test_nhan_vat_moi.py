import unittest
from unittest.mock import MagicMock, patch

from dang_nhap import LoiDangNhap, LoiSaiRuleNhanVat
import nang_cap_nhan_vat as ncnv
from nhan_vat_moi import (CHUA_VAO_PHAI, DONG_TIEU_DAO, MA_TRANG_BI_TAN_THU, MA_TUI_BACH_BAO,
                          MON_PHAI_TIEU_DAO, LuongTaoNhanVat, NhanDoTanThu, buoc_truoc_pho_ban_xong,
                          da_gia_nhap_phai, da_san_sang_round_trong_game, la_loi_ten_da_ton_tai,
                          san_sang_di_pho_ban)
from pho_ban_pmp import LoiPhoBan

MA_KHOI_HOANG_KIM = next(iter(ncnv.MA_HOANG_KIM))  # Hoàng Kim - Khôi
MA_KHOI_TAN_THU = 10162420


def _lua_mac(ma_khoi=MA_KHOI_HOANG_KIM, da_mang=True):
    """Mock lua.chay: mũ đang mang + cờ đã mang."""

    def chay(ma):
        if "GetDefineID" in ma:
            return str(ma_khoi).encode()
        return b"1" if da_mang else b"0"

    return chay


# Thứ tự cứng trong NhanDoTanThu.chay() — không được bỏ / đảo bước.
THU_TU_NHAN_DO_TAN_THU = (
    "vao_tieu_dao",
    "nhan_vang",
    "mang_tui_bach_bao",
    "nhan_trang_bi",
    "mang_trang_bi_tan_thu",
    "dung_hop_point",
    "cong_noi_luc",
    "roi_cong_point",
    "can_khon_ho",
    "thu_cuoi",
    "hoi_mau",
)


class TestNhanVatMoiHoiThoai(unittest.TestCase):
    def test_dong_tieu_dao_theo_ten_hien_thi(self):
        self.assertEqual(DONG_TIEU_DAO, ("Tiêu Dao",))

    def test_dong_hien_theo_chu(self):
        nc = NhanDoTanThu.__new__(NhanDoTanThu)
        ht = ("npc", [
            ("0", 0, 320, "Tinh Túc"),
            ("0", 0, 321, "Tiêu Dao"),
            ("0", 0, 327, "Võ Đang"),
        ])
        nc._hoi_thoai = lambda: ht
        self.assertTrue(nc._dong_hien_trong_hoi_thoai(DONG_TIEU_DAO))
        self.assertFalse(nc._dong_hien_trong_hoi_thoai(("Cái Bang",)))

    def test_da_co_phai_thi_bo_gia_nhap(self):
        self.assertFalse(da_gia_nhap_phai(-1))
        self.assertTrue(da_gia_nhap_phai(3))
        self.assertTrue(da_gia_nhap_phai(MON_PHAI_TIEU_DAO))
        self.assertFalse(da_gia_nhap_phai(9))
        self.assertFalse(da_gia_nhap_phai(None))
        nc = NhanDoTanThu.__new__(NhanDoTanThu)
        nc.ten = "azumi44"
        nc.in_log = lambda _: None
        goi = []
        nc._noi_chuyen = lambda *a: goi.append(a)
        nc._vao_tieu_dao({"mon_phai": 3})
        nc._vao_tieu_dao({"mon_phai": MON_PHAI_TIEU_DAO})
        self.assertEqual(goi, [])
        nc._cho = lambda *a, **k: True
        nc._chu_hoi_thoai = lambda: ""
        nc._vao_tieu_dao({"mon_phai": -1})
        nc._vao_tieu_dao({"mon_phai": 9})
        self.assertEqual(len(goi), 2)

    def test_am_mot_van_nhan_tien(self):
        nc = NhanDoTanThu.__new__(NhanDoTanThu)
        nc.ten = "azumi44"
        log = []
        nc.in_log = log.append
        nc._tt_on_dinh = lambda: {"map": "Đại Lý", "x": 160, "y": 166, "mon_phai": -1}
        nc._tt = lambda: {"map": "Đại Lý", "x": 160, "y": 166, "mon_phai": MON_PHAI_TIEU_DAO}
        goi = []
        nc._vao_tieu_dao = lambda tt: goi.append("vao")
        nc._nhan_vang = lambda: goi.append("vang")
        nc._mang = lambda *_: None
        nc._nhan_trang_bi = lambda: None
        nc._dung_hop_point = lambda: None
        nc._cong_noi_luc = lambda: None
        nc.roi_cong_point = lambda: None
        nc._can_khon_ho = lambda: None
        nc._thu_cuoi = lambda: None
        nc.hoi_mau = lambda: None
        nc.game = MagicMock()
        nc.game.lua.chay.return_value = b"1"
        nc.game.diem_tiem_nang.return_value = 0
        nc._so_luong = lambda *_: 0
        nc.chay()
        self.assertEqual(goi[:2], ["vao", "vang"])
        self.assertFalse(any("bỏ qua nhận đồ" in d for d in log))

    def test_san_sang_khi_da_mac_va_nang_cap(self):
        game = MagicMock()
        game.thong_tin.return_value = {"map": "Đại Lý", "mon_phai": MON_PHAI_TIEU_DAO}
        game.lua.chay.side_effect = _lua_mac(MA_KHOI_HOANG_KIM)
        with patch("nhan_vat_moi.nang_cap_nhan_vat.da_lam", return_value=True), \
                patch("nhan_vat_moi.roi_dia_phu", return_value=True), \
                patch("nhan_vat_moi.NhanDoTanThu") as lop:
            self.assertTrue(buoc_truoc_pho_ban_xong(game, "anhzero11"))
            self.assertTrue(san_sang_di_pho_ban(game, "anhzero11", "anhzero11", lambda *_: None, lambda: False))
            lop.assert_not_called()

    def test_chua_mac_do_thi_chua_cho_di_pho_ban(self):
        game = MagicMock()
        game.thong_tin.return_value = {"map": "Đại Lý", "mon_phai": MON_PHAI_TIEU_DAO}
        game.lua.chay.side_effect = _lua_mac(0, da_mang=False)
        log = []
        with patch("nhan_vat_moi.nang_cap_nhan_vat.da_lam", return_value=False), \
                patch("nhan_vat_moi.roi_dia_phu", return_value=True), \
                patch("nhan_vat_moi.NhanDoTanThu") as lop:
            lop.return_value.chay.side_effect = RuntimeError("chưa mang")
            self.assertFalse(san_sang_di_pho_ban(game, "anhzero111", "anhzero11", log.append, lambda: False))
            lop.return_value.chay.assert_called_once()
        self.assertTrue(any("chưa cho đi phó bản" in d or "chưa xong trước phó bản" in d for d in log))


class TestThuTuNhanDoTanThu(unittest.TestCase):
    """NC-13: nhận đồ tân thủ chạy đúng thứ tự từng bước, không bỏ bước."""

    def _nc(self, mon_phai_dau, mon_phai_cuoi=MON_PHAI_TIEU_DAO):
        nc = NhanDoTanThu.__new__(NhanDoTanThu)
        nc.ten = "anhzero111"
        nc.in_log = lambda *_: None
        nc.game = MagicMock()
        nc.game.lua.chay.return_value = b"1"
        nc.game.diem_tiem_nang.return_value = 0
        nc._tt_on_dinh = lambda: {"map": "Đại Lý", "x": 160, "y": 166, "mon_phai": mon_phai_dau}
        nc._tt = lambda: {"map": "Đại Lý", "x": 160, "y": 166, "mon_phai": mon_phai_cuoi}
        nc._so_luong = lambda *_: 0
        goi = []
        nc._vao_tieu_dao = lambda tt: goi.append("vao_tieu_dao")

        def mang(cac_ma):
            if cac_ma is MA_TUI_BACH_BAO or cac_ma == MA_TUI_BACH_BAO:
                goi.append("mang_tui_bach_bao")
            elif cac_ma is MA_TRANG_BI_TAN_THU or cac_ma == MA_TRANG_BI_TAN_THU:
                goi.append("mang_trang_bi_tan_thu")
            else:
                goi.append(("mang", cac_ma))

        nc._mang = mang
        for ten, khoa in (
            ("_nhan_vang", "nhan_vang"),
            ("_nhan_trang_bi", "nhan_trang_bi"),
            ("_dung_hop_point", "dung_hop_point"),
            ("_cong_noi_luc", "cong_noi_luc"),
            ("roi_cong_point", "roi_cong_point"),
            ("_can_khon_ho", "can_khon_ho"),
            ("_thu_cuoi", "thu_cuoi"),
            ("hoi_mau", "hoi_mau"),
        ):
            setattr(nc, ten, lambda khoa=khoa: goi.append(khoa))
        return nc, goi

    def test_chua_vao_phai_thi_chay_du_thu_tu(self):
        nc, goi = self._nc(CHUA_VAO_PHAI)
        nc.chay()
        self.assertEqual(tuple(goi), THU_TU_NHAN_DO_TAN_THU)

    def test_ma_am_mot_van_chay_du_thu_tu(self):
        nc, goi = self._nc(-1)
        nc.chay()
        self.assertEqual(tuple(goi), THU_TU_NHAN_DO_TAN_THU)

    def test_da_tieu_dao_van_nhan_tien_do_du_thu_tu(self):
        nc, goi = self._nc(MON_PHAI_TIEU_DAO)
        nc.chay()
        self.assertEqual(tuple(goi), THU_TU_NHAN_DO_TAN_THU)

    def test_phai_khac_van_nhan_tien_do_khong_bo_buoc(self):
        """Đã vào phái khác: vẫn nhận tiền / đồ theo đúng thứ tự; checklist cuối báo chưa Tiêu Dao."""
        nc, goi = self._nc(3, mon_phai_cuoi=3)
        with self.assertRaises(LoiPhoBan) as bat:
            nc.chay()
        self.assertIn("chưa vào Tiêu Dao", str(bat.exception))
        self.assertEqual(tuple(goi), THU_TU_NHAN_DO_TAN_THU)

    def test_loi_giua_chung_thi_dung_khong_nhay_buoc_sau(self):
        nc, goi = self._nc(CHUA_VAO_PHAI)

        def loi_trang_bi():
            goi.append("nhan_trang_bi")
            raise LoiPhoBan("chưa nhận được đồ")

        nc._nhan_trang_bi = loi_trang_bi
        with self.assertRaises(LoiPhoBan):
            nc.chay()
        self.assertEqual(goi, [
            "vao_tieu_dao", "nhan_vang", "mang_tui_bach_bao", "nhan_trang_bi",
        ])
        self.assertNotIn("mang_trang_bi_tan_thu", goi)
        self.assertNotIn("dung_hop_point", goi)
        self.assertNotIn("hoi_mau", goi)


class TestThuTuTruocPhoBan(unittest.TestCase):
    """Trước phó bản: nhận đồ tân thủ rồi nâng cấp, pass hết mới True."""

    def test_san_sang_chay_nhan_do_roi_nang_cap(self):
        game = MagicMock()
        game.thong_tin.return_value = {"map": "Đại Lý", "mon_phai": MON_PHAI_TIEU_DAO}
        game.lua.chay.side_effect = _lua_mac(0, da_mang=False)
        goi = []
        da_lam = {"xong": False}

        def chay():
            goi.append("nhan_do")
            game.lua.chay.side_effect = _lua_mac(MA_KHOI_TAN_THU)

        def nang_cap(*_a, **_k):
            goi.append("nang_cap")
            da_lam["xong"] = True
            game.lua.chay.side_effect = _lua_mac(MA_KHOI_HOANG_KIM)

        with patch("nhan_vat_moi.roi_dia_phu", return_value=True), \
                patch("nhan_vat_moi.nang_cap_nhan_vat.da_lam", side_effect=lambda *_: da_lam["xong"]), \
                patch("nhan_vat_moi.nang_cap_nhan_vat.nang_cap", side_effect=nang_cap), \
                patch("nhan_vat_moi.NhanDoTanThu") as lop, \
                patch("nhan_vat_moi.ghi_da_xong") as ghi:
            lop.return_value.chay.side_effect = chay
            self.assertTrue(san_sang_di_pho_ban(
                game, "anhzero111", "anhzero11", lambda *_: None, lambda: False))
            ghi.assert_called_once_with("anhzero11", "anhzero111")
        self.assertEqual(goi, ["nhan_do", "nang_cap"])

    def test_co_co_nang_cap_nhung_con_mu_tan_thu_thi_lam_lai(self):
        """anhzero111: cờ da_lam sẵn nhưng còn mũ Tân Thủ → xóa cờ, chạy nâng cấp (giftcode, thần khí…)."""
        game = MagicMock()
        game.thong_tin.return_value = {"map": "Đại Lý", "mon_phai": MON_PHAI_TIEU_DAO}
        game.lua.chay.side_effect = _lua_mac(MA_KHOI_TAN_THU)
        goi = []
        log = []
        da_lam = {"xong": True}

        def nang_cap(*_a, **_k):
            goi.append("nang_cap")
            da_lam["xong"] = True
            game.lua.chay.side_effect = _lua_mac(MA_KHOI_HOANG_KIM)

        with patch("nhan_vat_moi.roi_dia_phu", return_value=True), \
                patch("nhan_vat_moi.nang_cap_nhan_vat.da_lam", side_effect=lambda *_: da_lam["xong"]), \
                patch("nhan_vat_moi.nang_cap_nhan_vat.bo_danh_dau",
                      side_effect=lambda *_: da_lam.update(xong=False) or True) as bo, \
                patch("nhan_vat_moi.nang_cap_nhan_vat.nang_cap", side_effect=nang_cap), \
                patch("nhan_vat_moi._thieu_nhan_tien_do", return_value=False), \
                patch("nhan_vat_moi.NhanDoTanThu") as lop:
            self.assertTrue(san_sang_di_pho_ban(
                game, "anhzero111", "anhzero11", log.append, lambda: False))
            lop.assert_not_called()
            bo.assert_called_once_with("anhzero111")
        self.assertEqual(goi, ["nang_cap"])
        self.assertTrue(any("làm lại nâng cấp" in d for d in log))

    def test_vip_3_mang_kim_vuong_khong_nhap_giftcode(self):
        """cosato1: cờ nâng cấp có, mũ đã là Kim Vương — không xóa cờ, không nhập giftcode."""
        game = MagicMock()
        game.thong_tin.return_value = {"map": "Đại Lý", "mon_phai": MON_PHAI_TIEU_DAO}
        game.lua.chay.side_effect = _lua_mac(ncnv.MA_KHOI_KIM_VUONG)
        log = []
        with patch("nhan_vat_moi.roi_dia_phu", return_value=True), \
                patch("nhan_vat_moi.nang_cap_nhan_vat.da_lam", return_value=True), \
                patch("nhan_vat_moi.nang_cap_nhan_vat.bo_danh_dau") as bo, \
                patch("nhan_vat_moi.nang_cap_nhan_vat.nang_cap") as nang, \
                patch("nhan_vat_moi.NhanDoTanThu") as lop:
            self.assertTrue(san_sang_di_pho_ban(
                game, "cosato1", "cosato1", log.append, lambda: False))
            lop.assert_not_called()
            bo.assert_not_called()
            nang.assert_not_called()
        self.assertTrue(any("đã VIP 3, không nhập giftcode" in d for d in log))
        self.assertFalse(any("làm lại nâng cấp" in d for d in log))

    def test_so_vip_3_khong_nhap_giftcode_du_con_mu_tan_thu(self):
        game = MagicMock()
        game.thong_tin.return_value = {"map": "Đại Lý", "mon_phai": MON_PHAI_TIEU_DAO}
        game.lua.chay.side_effect = _lua_mac(MA_KHOI_TAN_THU)
        log = []
        with patch("nhan_vat_moi.roi_dia_phu", return_value=True), \
                patch("nang_cap_vip.da_xong", return_value=True), \
                patch("nhan_vat_moi.nang_cap_nhan_vat.da_lam", return_value=True), \
                patch("nhan_vat_moi.nang_cap_nhan_vat.bo_danh_dau") as bo, \
                patch("nhan_vat_moi.nang_cap_nhan_vat.nang_cap") as nang:
            self.assertTrue(san_sang_di_pho_ban(
                game, "cosato1", "cosato1", log.append, lambda: False))
            bo.assert_not_called()
            nang.assert_not_called()
        self.assertTrue(any("đã VIP 3, không nhập giftcode" in d for d in log))

    def test_chi_nhan_do_chua_nang_cap_thi_chua_di_pho_ban(self):
        game = MagicMock()
        game.thong_tin.return_value = {"map": "Đại Lý", "mon_phai": MON_PHAI_TIEU_DAO}
        game.lua.chay.side_effect = _lua_mac(MA_KHOI_TAN_THU)
        log = []
        with patch("nhan_vat_moi.roi_dia_phu", return_value=True), \
                patch("nhan_vat_moi.nang_cap_nhan_vat.da_lam", return_value=False), \
                patch("nhan_vat_moi.nang_cap_nhan_vat.nang_cap"), \
                patch("nhan_vat_moi._thieu_nhan_tien_do", return_value=False), \
                patch("nhan_vat_moi.NhanDoTanThu") as lop:
            self.assertFalse(san_sang_di_pho_ban(
                game, "anhzero111", "anhzero11", log.append, lambda: False))
            lop.assert_not_called()
        self.assertTrue(any("chưa cho đi phó bản" in d for d in log))


class TestDangKyKhongDuoc(unittest.TestCase):
    def test_khong_co_nhan_vat_thi_logout_roi_login_lai(self):
        luong = LuongTaoNhanVat.__new__(LuongTaoNhanVat)
        luong.da_qua_ma = False
        lenh = []

        def chay(self, ma):
            lenh.append(ma if isinstance(ma, str) else str(ma))
            self.da_bam = True

        lua_moi = type("L", (), {"da_bam": False, "chay": chay})()
        luong.game = type("G", (), {"lua": lua_moi})()
        luong.in_log = lambda *_: None
        luong.bao_trang_thai = lambda *_: None
        thu = []
        luong.toi_chon_nhan_vat = lambda _g: thu.append("login")

        def hien(lua, ten):
            return ten == "LoginCreateRole" and getattr(lua, "da_bam", False)

        dong_ho = {"t": 0.0}

        def bay_gio():
            dong_ho["t"] += 20
            return dong_ho["t"]

        with patch("nhan_vat_moi.dang_hien", side_effect=hien), \
                patch("nhan_vat_moi.ds_nhan_vat", return_value=[]), \
                patch("nhan_vat_moi.time.time", side_effect=bay_gio), \
                patch("nhan_vat_moi.time.sleep"):
            lua = type("L", (), {"chay": lambda self, _m: None})()
            self.assertFalse(luong.mo_man_tao(lua))
        self.assertEqual(thu, ["login"])
        self.assertTrue(any("SelectRole_Return" in m for m in lenh))


class TestTenDaTonTai(unittest.TestCase):
    def test_nhan_loi_ten_da_ton_tai(self):
        self.assertTrue(la_loi_ten_da_ton_tai("Tên nhân vật đã tồn tại"))
        self.assertFalse(la_loi_ten_da_ton_tai("Kiểm tra chưa được duyệt"))

    def test_ten_da_ton_tai_dung_ten_thi_dung_nv_co_san_khong_sai_rule(self):
        luong = LuongTaoNhanVat.__new__(LuongTaoNhanVat)
        luong.tuy_chon = {"dung_ten": True}
        luong.da_qua_ma = False
        luong.in_log = lambda *_: None
        luong.bao_trang_thai = lambda *_: None
        luong.mo_man_tao = lambda _lua: True
        luong.cho_tao_xong = lambda _lua, _ten: "Tên nhân vật đã tồn tại"
        luong.ve_chon_nhan_vat = lambda _lua: None
        lua = MagicMock()
        with patch("nhan_vat_moi.KHOA_TAO"), \
                patch("nhan_vat_moi.ds_nhan_vat", return_value=["cosato32"]), \
                patch("nhan_vat_moi.time.sleep"):
            self.assertEqual(luong.tao_nhan_vat(lua, "cosato32", []), "cosato32")

    def test_ten_da_ton_tai_nhung_ds_trong_thi_loi_dang_nhap_khong_sai_rule(self):
        luong = LuongTaoNhanVat.__new__(LuongTaoNhanVat)
        luong.tuy_chon = {"dung_ten": True}
        luong.da_qua_ma = False
        luong.in_log = lambda *_: None
        luong.bao_trang_thai = lambda *_: None
        luong.mo_man_tao = lambda _lua: True
        luong.cho_tao_xong = lambda _lua, _ten: "Tên nhân vật đã tồn tại"
        luong.ve_chon_nhan_vat = lambda _lua: None
        lua = MagicMock()
        with patch("nhan_vat_moi.KHOA_TAO"), \
                patch("nhan_vat_moi.ds_nhan_vat", return_value=[]), \
                patch("nhan_vat_moi.time.sleep"):
            try:
                luong.tao_nhan_vat(lua, "cosato32", [])
            except LoiSaiRuleNhanVat:
                self.fail("không được coi tên đã tồn tại là sai rule")
            except LoiDangNhap:
                return
            self.fail("cần LoiDangNhap để đăng nhập lại")


    def test_xu_ly_dung_ten_chi_nhan_do_nv_trong_phien_round(self):
        """Round 1 (so_nhan_vat=1): không kéo cosato133 nhận đồ khi chỉ cần cosato13."""
        luong = LuongTaoNhanVat.__new__(LuongTaoNhanVat)
        luong.tai_khoan = {"ten_dang_nhap": "cosato13", "nhan_vat": ""}
        luong.tuy_chon = {"so_nhan_vat": 1, "nhan_do_tan_thu": True, "dung_ten": True}
        luong.toi_chon_nhan_vat = lambda _g: None
        luong.kiem_tra_ds_nhan_vat = lambda _ds: None
        luong._nhan_ten_thuc = lambda *_: None
        da_vao = []
        da_xong_tk = []

        def nhan_do(_g, ten):
            da_vao.append(ten)
            da_xong_tk.append(ten)

        luong.nhan_do = nhan_do
        luong.in_log = lambda *_: None
        game = MagicMock()
        with patch("nhan_vat_moi.ds_nhan_vat", return_value=["cosato13", "cosato133"]), \
                patch("nhan_vat_moi.dong_bo_da_xong", return_value=[]), \
                patch("nhan_vat_moi.da_xong", side_effect=lambda _tk: list(da_xong_tk)):
            luong.xu_ly(game)
        self.assertEqual(da_vao, ["cosato13"])

    def test_xu_ly_dung_ten_khong_keo_nv_round_sau_du_co_tren_server(self):
        luong = LuongTaoNhanVat.__new__(LuongTaoNhanVat)
        luong.tai_khoan = {"ten_dang_nhap": "cosato13", "nhan_vat": ""}
        luong.tuy_chon = {"so_nhan_vat": 1, "nhan_do_tan_thu": True, "dung_ten": True}
        luong.toi_chon_nhan_vat = lambda _g: None
        luong.kiem_tra_ds_nhan_vat = lambda _ds: None
        luong._nhan_ten_thuc = lambda *_: None
        luong.in_log = lambda *_: None
        luong.nhan_do = MagicMock()
        game = MagicMock()
        with patch("nhan_vat_moi.ds_nhan_vat", return_value=["cosato13", "cosato133"]), \
                patch("nhan_vat_moi.dong_bo_da_xong", return_value=[]), \
                patch("nhan_vat_moi.da_xong", return_value=["cosato13"]):
            luong.xu_ly(game)
        luong.nhan_do.assert_not_called()

    def test_xu_ly_trong_game_da_du_khong_ve_chon_may_chu(self):
        luong = LuongTaoNhanVat.__new__(LuongTaoNhanVat)
        luong.tai_khoan = {"ten_dang_nhap": "cosato13"}
        luong.tuy_chon = {"so_nhan_vat": 2, "nhan_do_tan_thu": True, "dung_ten": True}
        luong.in_log = lambda *_: None
        game = MagicMock()
        ve = []
        luong.ve_chon_may_chu = lambda g: ve.append(g)
        with patch.object(luong, "_dang_trong_game", return_value=True), \
                patch.object(luong, "_ten_dang_choi", return_value="cosato133"), \
                patch.object(luong, "_da_du_tan_thu_khong_can_nhan_lai", return_value=True), \
                patch("nhan_vat_moi.da_xong", return_value=[]), \
                patch("nhan_vat_moi.ghi_da_xong") as ghi:
            luong.xu_ly(game)
            self.assertEqual(len(ghi.call_args_list), 1)
        self.assertEqual(ve, [])

    def test_nhan_do_trong_game_da_du_giu_trong_game(self):
        luong = LuongTaoNhanVat.__new__(LuongTaoNhanVat)
        luong.tai_khoan = {"ten_dang_nhap": "cosato13"}
        luong.in_log = lambda *_: None
        game = MagicMock()
        ve = []
        luong.ve_chon_may_chu = lambda g: ve.append(g)
        with patch.object(luong, "_da_du_tan_thu_khong_can_nhan_lai", return_value=True), \
                patch("nhan_vat_moi.ghi_da_xong"):
            luong.nhan_do(game, "cosato133", trong_game=True)
        self.assertEqual(ve, [])


class TestDaSanSangRoundTrongGame(unittest.TestCase):
    def test_vip3_trong_game_ghi_so_bo_qua_tao(self):
        game = MagicMock()
        with patch("nhan_vat_moi.Game", return_value=game), \
                patch("nhan_vat_moi.man_hinh_hien_tai", return_value="vao_game"), \
                patch.object(game, "thong_tin", return_value={"ten": "cosato133", "mon_phai": 8, "map": "Lạc Dương"}), \
                patch("nhan_vat_moi.da_xong", return_value=[]), \
                patch("nhan_vat_moi.LuongTaoNhanVat._da_du_tan_thu_khong_can_nhan_lai", return_value=True), \
                patch("nhan_vat_moi.ghi_da_xong") as ghi:
            self.assertTrue(da_san_sang_round_trong_game("cosato13", "cosato133", 12345))
            ghi.assert_called_once()


class TestDissKhiTaoNhanVat(unittest.TestCase):
    """Game diss / cửa sổ đóng giữa lúc tạo + nhận đồ: mở game mới làm tiếp, không trừ lần thử."""

    def _luong(self, so_lan=3):
        import nhan_vat_moi as nvm
        luong = LuongTaoNhanVat.__new__(LuongTaoNhanVat)
        luong.cai_dat = {"so_lan_thu_toi_da": so_lan}
        luong.dung = MagicMock()
        luong.dung.is_set.return_value = False
        luong.giu_game = True
        luong.pid = None
        luong.game = None
        luong.log = []
        luong.in_log = luong.log.append
        luong.sai_tai_khoan = luong.sai_rule = None
        self.so_mo = 0
        self.song = set()

        def mo(_lan, _so_lan):
            self.so_mo += 1
            luong.pid = 100 + self.so_mo
            self.song.add(luong.pid)
            luong.game = MagicMock()
            luong.game.lua.hwnd = luong.pid

        luong.mo_game_moi = mo
        self.nvm = nvm
        return luong

    def _chay(self, luong, xu_ly):
        luong.xu_ly = xu_ly
        p = [patch.object(self.nvm, "con_chay", side_effect=lambda pid: pid in self.song),
             patch.object(self.nvm.win32gui, "IsWindow", side_effect=lambda h: h in self.song),
             patch.object(self.nvm, "tim_hwnd_chinh_game_pid", return_value=None),
             patch.object(self.nvm, "tat_game", side_effect=lambda pid: self.song.discard(pid)),
             patch.object(self.nvm, "nha_cac_client"),
             patch.object(self.nvm, "thoat_ve_chon_may_chu"),
             patch.object(self.nvm, "GIAY_CHO_SAU_DISS", 0)]
        for x in p:
            x.start()
        try:
            return luong.lam_tai_khoan()
        finally:
            for x in p:
                x.stop()

    def test_diss_lan_cuoi_van_mo_lai_va_xong(self):
        luong = self._luong(so_lan=3)
        lan = {"n": 0}

        def xu_ly(_game):
            lan["n"] += 1
            if lan["n"] <= 3:
                self.song.discard(luong.pid)
                raise self.nvm.LoiLua("cửa sổ game đã đóng (Invalid window handle.)")

        self.assertEqual(self._chay(luong, xu_ly), "xong")
        self.assertEqual(self.so_mo, 4)
        self.assertTrue(any("diss" in d and "không tính lần thử" in d for d in luong.log))

    def test_process_con_ma_mat_cua_so_thi_tat_roi_mo_moi(self):
        luong = self._luong(so_lan=1)
        lan = {"n": 0}

        def xu_ly(_game):
            lan["n"] += 1
            if lan["n"] == 1:
                luong.game.lua.hwnd = -1
                raise self.nvm.LoiLua("cửa sổ game đã đóng")

        self.assertEqual(self._chay(luong, xu_ly), "xong")
        self.assertEqual(self.so_mo, 2)
        self.assertNotIn(101, self.song)

    def test_diss_qua_gioi_han_thi_that_bai(self):
        luong = self._luong(so_lan=1)

        def xu_ly(_game):
            self.song.discard(luong.pid)
            raise self.nvm.LoiLua("cửa sổ game đã đóng")

        self.assertEqual(self._chay(luong, xu_ly), "thất bại")
        self.assertEqual(self.so_mo, self.nvm.SO_LAN_MO_LAI_KHI_DISS + 1)

    def test_loi_trong_game_con_song_van_tinh_lan_thu(self):
        luong = self._luong(so_lan=2)

        def xu_ly(_game):
            raise LoiPhoBan("dùng Hộp Point không được")

        self.assertEqual(self._chay(luong, xu_ly), "thất bại")
        self.assertEqual(self.so_mo, 1)
        self.assertFalse(any("diss" in d for d in luong.log))


if __name__ == "__main__":
    unittest.main()
