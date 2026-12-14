import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gauto_giam_sat as gs  # noqa: E402


class TestThieuNhanVat(unittest.TestCase):
    def test_du_so(self):
        self.assertFalse(gs.thieu_nhan_vat(3, 3))
        self.assertFalse(gs.thieu_nhan_vat(2, 3))

    def test_thieu(self):
        self.assertTrue(gs.thieu_nhan_vat(3, 0))
        self.assertTrue(gs.thieu_nhan_vat(3, 2))
        self.assertTrue(gs.thieu_nhan_vat(1, 0))

    def test_khong_client_hoac_chua_san_sang(self):
        self.assertFalse(gs.thieu_nhan_vat(0, 0))
        self.assertFalse(gs.thieu_nhan_vat(3, None))
        self.assertFalse(gs.thieu_nhan_vat(0, None))


class TestKiemTraKhoiDong(unittest.TestCase):
    def test_can_hai_lan_lien_tiep(self):
        trang = {"so_lan_thieu": 0, "luc_cho_toi": 0.0}
        logs = []
        with patch.object(gs, "tim_hwnd_gauto", return_value=7), \
                patch.object(gs, "dem_client_game", return_value=3), \
                patch.object(gs, "dem_nhan_vat_gauto", return_value=1), \
                patch.object(gs, "khoi_dong_lai_gauto") as mo:
            self.assertFalse(gs.kiem_tra_va_khoi_dong_neu_can(trang, in_log=logs.append))
            mo.assert_not_called()
            self.assertEqual(trang["so_lan_thieu"], 1)
            self.assertTrue(gs.kiem_tra_va_khoi_dong_neu_can(trang, in_log=logs.append))
            mo.assert_called_once()
            self.assertEqual(trang["so_lan_thieu"], 0)
            self.assertGreater(trang["luc_cho_toi"], 0)

    def test_du_so_reset_dem(self):
        trang = {"so_lan_thieu": 1, "luc_cho_toi": 0.0}
        with patch.object(gs, "tim_hwnd_gauto", return_value=7), \
                patch.object(gs, "dem_client_game", return_value=3), \
                patch.object(gs, "dem_nhan_vat_gauto", return_value=3), \
                patch.object(gs, "khoi_dong_lai_gauto") as mo:
            self.assertFalse(gs.kiem_tra_va_khoi_dong_neu_can(trang))
            mo.assert_not_called()
            self.assertEqual(trang["so_lan_thieu"], 0)

    def test_cho_sau_khoi_dong(self):
        trang = {"so_lan_thieu": 0, "luc_cho_toi": 9e12}
        with patch.object(gs, "tim_hwnd_gauto") as tim, \
                patch.object(gs, "khoi_dong_lai_gauto") as mo:
            self.assertFalse(gs.kiem_tra_va_khoi_dong_neu_can(trang))
            tim.assert_not_called()
            mo.assert_not_called()


if __name__ == "__main__":
    unittest.main()