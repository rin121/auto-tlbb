import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bang_ma_viscii import ma_hoa
import tu_dung_phieu_knb as dpknb  # noqa: E402


class TestPhieuKNB(unittest.TestCase):
    def test_gom_va_chon(self):
        raw = b"3\t5\t" + ma_hoa("Phiếu KNB 20K") + b"\n"
        raw += b"7\t10\t" + ma_hoa("Phiếu KNB 100") + b"\n"
        raw += b"12\t2\t" + ma_hoa("Phiếu KNB 20K") + b"\n"
        ds = dpknb._phan_tich_tui(raw)
        self.assertEqual(len(ds), 3)
        gom = dpknb.gom_theo_loai(ds)
        k20 = dpknb.ten_khoa("Phiếu KNB 20K")
        self.assertEqual(gom[k20]["tong"], 7)
        self.assertEqual(dpknb.o_dung_tiep(gom, {k20}), (3, 5, "Phiếu KNB 20K"))
        self.assertIn(dpknb.ten_khoa("Phiếu KNB 100"), gom)
        tiep = dpknb.o_dung_tiep(gom, {k20, dpknb.ten_khoa("Phiếu KNB 100")})
        self.assertEqual(tiep[0], 3)

    def test_bo_qua_khong_phai_phieu(self):
        raw = b"1\t1\t" + ma_hoa("Càn Khôn Hồ") + b"\n"
        self.assertEqual(dpknb._phan_tich_tui(raw), [])

    def test_ma_spam_phim(self):
        ma = dpknb._ma_spam_phims([1, 2, 3], 3)
        self.assertIn("Button_Action1", ma)
        self.assertIn("Button_Action2", ma)
        self.assertIn("DoAction", ma)
        self.assertEqual(ma.count("n1:DoAction") + ma.count("n2:DoAction") + ma.count("n3:DoAction"), 3)

    def test_dem_nhieu_o(self):
        ma = dpknb._ma_dem_nhieu_o([3, 7])
        self.assertIn('EnumItem("base", 3)', ma)
        self.assertIn('EnumItem("base", 7)', ma)


if __name__ == "__main__":
    unittest.main()