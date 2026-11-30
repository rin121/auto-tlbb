"""Rút đồ từ Thiên Cơ: chọn món, rút từng lần ≤ 250, túi đầy thì cất Thương khố."""
import os
import queue
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import giao_acc_chinh as gac  # noqa: E402
import rut_ngoc_tccn as rn  # noqa: E402


class TestQuyDoi(unittest.TestCase):
    def test_vien_ra_manh(self):
        self.assertEqual(rn.MANH_MOT_VIEN, 500)
        self.assertEqual(rn.so_manh_can(3), 1500)
        self.assertEqual(rn.so_luong_muc_tieu(3, "Mảnh Vỡ Bảo Thạch VIP"), 1500)

    def test_so_moi_lan_rut(self):
        self.assertEqual(rn.so_manh_lan_rut(1500), 250)
        self.assertEqual(rn.so_manh_lan_rut(1500, trong_o=80), 250)

    def test_mo_ta(self):
        self.assertEqual(rn.mo_ta_luong(1000, True), "1000 mảnh (2 viên)")

    def test_khop_ten_mon(self):
        self.assertTrue(rn.khop_ten_mon("Mảnh Vỡ Bảo Thạch VIP", "Mảnh Vỡ Bảo Thạch VIP"))
        self.assertTrue(rn.khop_ten_mon("30503236", "Mảnh Vỡ Bảo Thạch VIP"))
        self.assertTrue(rn.khop_ten_mon("#-09Mảnh Vỡ Bảo Thạch VIP", "Mảnh Vỡ Bảo Thạch VIP"))
        self.assertFalse(rn.khop_ten_mon("Phiếu KNB 100", "Mảnh Vỡ Bảo Thạch VIP"))

    def test_gom_danh_sach(self):
        bang = [(0, "Mảnh Vỡ Bảo Thạch VIP", 100), (3, "#-09Mảnh Vỡ Bảo Thạch VIP", 50)]
        ds = rn.gom_danh_sach_tccn(bang)
        self.assertEqual(ds, ["Mảnh Vỡ Bảo Thạch VIP × 150"])

    def test_mon_tu_hien_thi(self):
        self.assertEqual(rn.mon_tu_hien_thi("ABC × 99"), "ABC")

    def test_dung_quy_doi_vien(self):
        self.assertTrue(rn.dung_quy_doi_vien("Mảnh Vỡ Bảo Thạch VIP"))
        self.assertFalse(rn.dung_quy_doi_vien("Phiếu KNB 100"))

    def test_o_dau_mon(self):
        bang = [(1, "Mảnh Vỡ Bảo Thạch VIP", 10), (2, "Mảnh Vỡ Bảo Thạch VIP", 500)]
        o, so, _ = rn.o_dau_mon_tccn(bang, "Mảnh Vỡ Bảo Thạch VIP")
        self.assertEqual((o, so), (2, 500))

    def test_lenh_rut_co_so_luong(self):
        ma = rn.ma_rut_tccn(3, 120)
        self.assertIn("setupvalue(sel, i, 120)", ma)
        self.assertIn("sel(3)", ma)


class _GameGia:
    def __init__(self, tccn, suc_chua=10 ** 9, ruong_day=False):
        self.tccn, self.tui, self.ruong = tccn, 0, 0
        self.suc_chua, self.ruong_day = suc_chua, ruong_day
        self.cac_lan_rut = []
        self.so_lan_cat = 0


def _luong(game_gia, so_vien, mon="Mảnh Vỡ Bảo Thạch VIP"):
    r = rn.LuongRutNgoc(queue.Queue(), MagicMock(), "GaoDẻLâu", mon, so_vien)

    def o_dau():
        if game_gia.tccn:
            return 1, game_gia.tccn, mon
        return None, 0, ""

    r._o_dau_mon_tccn = o_dau
    r._ton_mon_tccn_hien = lambda: game_gia.tccn
    r._tong_mon_tui = lambda: game_gia.tui

    def rut(chi_so, so):
        game_gia.cac_lan_rut.append(so)
        lay = max(0, min(so, game_gia.tccn, game_gia.suc_chua - game_gia.tui))
        game_gia.tccn -= lay
        game_gia.tui += lay

    def cat_ruong():
        game_gia.so_lan_cat += 1
        if not game_gia.ruong_day:
            game_gia.ruong += game_gia.tui
            game_gia.tui = 0

    r._rut_mot_lan = rut
    r._cat_ruong = cat_ruong
    r._o_trong = lambda: {"base": 0 if game_gia.tui >= game_gia.suc_chua else 5, "material": 0}
    return r


class TestLuongRutNgoc(unittest.TestCase):
    def setUp(self):
        for p in (patch.object(rn, "GIAY_GIUA_RUT_TCCN", 0), patch.object(rn, "LAN_CHO_TUI", 0)):
            p.start()
            self.addCleanup(p.stop)

    def test_rut_du_so_vien(self):
        g = _GameGia(tccn=5000)
        r = _luong(g, 2)
        r._chay()
        self.assertEqual(r.da_rut, 1000)

    def test_yeu_cau_lon_hon_tccn_van_rut_het(self):
        g = _GameGia(tccn=300)
        r = _luong(g, 2)
        r._chay()
        self.assertEqual(r.da_rut, 300)

    def test_tui_day_thi_cat_ruong_roi_rut_tiep(self):
        g = _GameGia(tccn=5000, suc_chua=600)
        r = _luong(g, 2)
        r._chay()
        self.assertEqual(r.da_rut, 1000)
        self.assertGreaterEqual(g.so_lan_cat, 1)

    def test_cat_roi_van_khong_rut_duoc_thi_dung(self):
        g = _GameGia(tccn=5000, suc_chua=500, ruong_day=True)
        r = _luong(g, 2)
        with self.assertRaises(gac.LoiGiaoAccChinh):
            r._chay()

    def test_thieu_mon(self):
        r = rn.LuongRutNgoc(queue.Queue(), MagicMock(), "X", "", 1)
        with self.assertRaises(gac.LoiGiaoAccChinh):
            r._chay()

    def test_loi_game_thu_lai_roi_rut_tiep(self):
        """Treo tạm sau vài lần rút: thử lại, giữ tiến trình đã rút."""
        g = _GameGia(tccn=10_000)
        r = _luong(g, 10)
        goi = {"n": 0}

        def rut_dot(con, vua_cat):
            goi["n"] += 1
            if goi["n"] == 3:
                from lua_game import LoiLua
                raise LoiLua("Game không phản hồi (đang loading hoặc bị treo?)")
            return r.__class__._rut_mot_dot(r, con, vua_cat)

        r._rut_mot_dot = rut_dot
        with patch.object(rn, "SO_LAN_THU_LOI_GAME", 5):
            r._chay()
        self.assertEqual(r.da_rut, 5000)
        self.assertGreaterEqual(goi["n"], 11)


if __name__ == "__main__":
    unittest.main()