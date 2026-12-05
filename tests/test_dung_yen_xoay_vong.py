"""Đứng yên 10 phút sau giao dịch lỗi thì bỏ giao và bật xoay vòng."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import xoay_vong as xv  # noqa: E402


class TestMocLoiGiao(unittest.TestCase):
    def test_loi_roi_chay_lai_dung_nhan_vat_giu_moc(self):
        luc, moc = xv.cap_nhat_moc_loi_giao(None, None, "1/9: cosato1", 100)
        self.assertEqual((luc, moc), (None, 1))
        luc, moc = xv.cap_nhat_moc_loi_giao(luc, moc, "Dừng: không thấy ở gần", 200)
        self.assertEqual((luc, moc), (200, 1))
        luc, moc = xv.cap_nhat_moc_loi_giao(luc, moc, "1/9: cosato1", 250)
        self.assertEqual((luc, moc), (200, 1))
        luc, moc = xv.cap_nhat_moc_loi_giao(luc, moc, "Lỗi, xem log", 400)
        self.assertEqual((luc, moc), (200, 1))

    def test_sang_nhan_vat_sau_thi_xoa_moc(self):
        luc, moc = xv.cap_nhat_moc_loi_giao(200, 1, "2/9: cosato2", 500)
        self.assertEqual((luc, moc), (None, 2))

    def test_xong_xoa_moc(self):
        self.assertEqual(xv.cap_nhat_moc_loi_giao(200, 3, "Xong", 900), (None, None))
        self.assertEqual(xv.cap_nhat_moc_loi_giao(200, 3, "Xong (không còn nhân vật)", 900), (None, None))

    def test_loi_truoc_khi_co_tien_do_khong_bi_1_9_xoa(self):
        luc, moc = xv.cap_nhat_moc_loi_giao(None, None, "Dừng: túi đầy", 10)
        luc, moc = xv.cap_nhat_moc_loi_giao(luc, moc, "1/4: azumi", 20)
        self.assertEqual((luc, moc), (10, 1))


class TestNenBatXoaySauDungYen(unittest.TestCase):
    def _ok(self, giay, **them):
        mac = dict(bat_tuy_chon=True, co_tai_khoan=True, dang_ban=False, nguoi_dung_xv=False, tung_co_viec=True)
        mac.update(them)
        return xv.nen_bat_xoay_sau_dung_yen(giay, **mac)

    def test_du_10_phut_thi_bat(self):
        self.assertFalse(self._ok(xv.GIAY_DUNG_YEN_BAT_XOAY - 1))
        self.assertTrue(self._ok(xv.GIAY_DUNG_YEN_BAT_XOAY))
        self.assertEqual(xv.GIAY_DUNG_YEN_BAT_XOAY, 600)

    def test_khong_bat_khi_con_viec_hoac_chua_bat_tuy_chon(self):
        self.assertFalse(self._ok(600, dang_ban=True))
        self.assertFalse(self._ok(600, bat_tuy_chon=False))
        self.assertFalse(self._ok(600, co_tai_khoan=False))
        self.assertFalse(self._ok(600, nguoi_dung_xv=True))
        self.assertFalse(self._ok(600, tung_co_viec=False))


class TestNenBoGiaoViKet(unittest.TestCase):
    def test_giao_ket_10_phut_khi_khong_xoay_vong(self):
        self.assertFalse(xv.nen_bo_giao_vi_ket(
            599, dang_giao=True, dang_xv=False, bat_tuy_chon=True, co_tai_khoan=True, nguoi_dung_xv=False))
        self.assertTrue(xv.nen_bo_giao_vi_ket(
            600, dang_giao=True, dang_xv=False, bat_tuy_chon=True, co_tai_khoan=True, nguoi_dung_xv=False))

    def test_khong_cat_khi_xoay_vong_dang_chay_hoac_khong_giao(self):
        self.assertFalse(xv.nen_bo_giao_vi_ket(
            600, dang_giao=True, dang_xv=True, bat_tuy_chon=True, co_tai_khoan=True, nguoi_dung_xv=False))
        self.assertFalse(xv.nen_bo_giao_vi_ket(
            600, dang_giao=False, dang_xv=False, bat_tuy_chon=True, co_tai_khoan=True, nguoi_dung_xv=False))
        self.assertFalse(xv.nen_bo_giao_vi_ket(
            600, dang_giao=True, dang_xv=False, bat_tuy_chon=False, co_tai_khoan=True, nguoi_dung_xv=False))
