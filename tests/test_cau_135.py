import os
import tempfile
import unittest
from unittest.mock import patch

import cau_hinh
import cau_135


class TestCau135(unittest.TestCase):
    def _tao_thu_muc_135(self, tmp):
        os.makedirs(os.path.join(tmp, "Bin"), exist_ok=True)
        os.makedirs(os.path.join(tmp, "Patch"), exist_ok=True)
        with open(os.path.join(tmp, "(version)"), "w", encoding="ascii") as f:
            f.write("1.00.135\n")
        with open(os.path.join(tmp, "Patch", "LoginServer.txt"), "w", encoding="utf-8") as f:
            f.write("127.0.0.131:27381\n")
        with open(os.path.join(tmp, "Launch.exe"), "wb") as f:
            f.write(b"MZ")

    def test_can_cau_135_dung_patch(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._tao_thu_muc_135(tmp)
            self.assertTrue(cau_135.can_cau_135(tmp))

    def test_can_cau_135_sai_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._tao_thu_muc_135(tmp)
            with open(os.path.join(tmp, "(version)"), "w", encoding="ascii") as f:
                f.write("1.00.134\n")
            self.assertFalse(cau_135.can_cau_135(tmp))

    def test_can_cau_135_ip_that(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._tao_thu_muc_135(tmp)
            with open(os.path.join(tmp, "Patch", "LoginServer.txt"), "w", encoding="utf-8") as f:
                f.write("222.255.184.131:7384\n")
            self.assertFalse(cau_135.can_cau_135(tmp))

    @patch.object(cau_135, "cong_cau_dang_nghe", return_value=True)
    @patch.object(cau_135, "_thu_muc_launch_background")
    def test_dam_bao_da_co_cau(self, mock_bg, _mock_cong):
        with tempfile.TemporaryDirectory() as tmp:
            self._tao_thu_muc_135(tmp)
            mock_bg.return_value = os.path.normcase(tmp)
            with patch.object(cau_135.subprocess, "Popen") as popen:
                self.assertTrue(cau_135.dam_bao_cau_135(tmp))
                popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()