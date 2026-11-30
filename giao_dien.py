"""
GIAO DIỆN AUTO CHUYỂN SINH.

Cách chạy: bấm đúp chay_auto.bat, hoặc
    .venv\\Scripts\\python giao_dien.py

- Danh sách trên cùng là mọi cửa sổ game đang mở. Bấm vào ô ☐ ở cột "Auto" để bật/tắt auto cho riêng nhân vật đó.
- Chọn một nhân vật để xem thông tin và chỉnh cài đặt riêng (nhớ bấm Lưu).
- Tab "Chuyển sinh": level chuyển sinh (dùng ô 1,1), tùy chọn dịch chuyển tới map trước khi chuyển sinh,
  các mốc level -> map -> hàng vật phẩm trong túi, tự cộng điểm tiềm năng / dùng Hộp Point (auto_cong_diem.py).
  Tab "Config": danh sách map dùng chung.
- Tab "Cài đặt": vào game thì tắt âm thanh, giảm đồ họa xuống thấp nhất (cai_dat_game.py).
- Mỗi cửa sổ game có một luồng riêng đọc game và dùng vật phẩm, nên nhân vật này đang chờ
  dịch chuyển không làm chậm nhân vật khác. Giao diện chỉ nhận tin qua hàng đợi, không gọi game trực tiếp.
- Tab "Tài khoản": hai bảng — phó bản (xoay vòng) và train (chỉ train). Mỗi tài khoản là một cửa sổ game.
  Nút Xóa chỉ xóa các dòng đang chọn trên bảng (Ctrl/Shift chọn nhiều), không xóa theo ô tick XV/Bật;
  «Xóa tất cả» mới xóa hết. Tài khoản không có cửa sổ (bị diss) thì auto tự mở game đăng nhập lại nếu được
  bật (dang_nhap.py). Nhiều tài khoản thì mở game theo từng đợt (vd. 2 game mỗi 2 giây), mở dồn một lúc thì
  client bị chặn. Mất kết nối thì game không tự tắt mà hiện hộp hỏi: auto bấm Duyệt / Đóng cho game tắt
  (mat_ket_noi.py).
- Tab "Tạo nhân vật": bấm Tạo nhân vật trong game thì auto tự nhập mã kiểm tra (tao_nhan_vat.py).
- Tab "Tiện ích": vứt rác (vut_rac.py), auto duyệt popup hỏi xác nhận (tu_duyet.py),
  tự mua và dùng Thiên Linh Đan / Càn Khôn Hồ khi hết hiệu ứng (tu_dung_vat_pham.py),
  tự dùng Phiếu KNB trong túi (tu_dung_phieu_knb.py), auto chat Thế giới
  (chat_the_gioi.py), auto click F1-F10 (auto_click.py, cài riêng nhân vật đang chọn).
- Tab "Chiến đấu": tự đánh quái, cài riêng cho nhân vật đang chọn (chien_dau.py).
- Tab "Phó bản": tự về Đại Lý và đi Phiêu Miễu Phong một mình hoặc tổ đội (đội trưởng dẫn các đội viên trong auto),
  cài riêng từng nhân vật (pho_ban_pmp.py).
- Kéo tên tab sang trái / phải, kéo dòng nhân vật lên / xuống để sắp xếp lại; thứ tự được nhớ cho lần mở sau.
- Bản dùng thử (dong_goi\\build_dung_thu.ps1) hết hạn thì không mở được và đang chạy cũng tự tắt (han_dung.py).
"""
import os

# numpy (OpenBLAS, kéo theo cv2 / onnxruntime / ddddocr) đặt trước bộ đệm cho mỗi luồng CPU lúc import: máy 16 luồng
# mất ~450 MB commit. Phải đặt trước mọi import có thể nạp numpy; 2 luồng giải mã kiểm tra vẫn nhanh như mặc định.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")

import ctypes
import ctypes.wintypes
import json
import queue
import socket
import re
import subprocess
import sys
import threading
import time
import unicodedata
import tkinter as tk
import traceback
from datetime import date, datetime
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

import psutil
import pywintypes
import win32gui

import cau_hinh
import auto_click
import cai_dat_game
import han_dung
import kich_hoat
from auto_cong_diem import CAC_CHI_SO, TuCongDiem
from auto_chuyen_sinh import cac_o_cua_viec, chuan_hoa, mo_ta_o, tim_cac_o, xu_ly_nhan_vat
from chat_the_gioi import GIAY_TOI_THIEU as GIAY_CHAT_TOI_THIEU, LoiChat, gui_the_gioi, ma_lua_chat
from chien_dau import (CAC_PHIM_SKILL, KY_NANG_VE_THANH, MAU_HET_AN_THAN, MON_PHAI_NGA_MY, PHIM_BUFF_DU_PHONG,
                       PHAN_TRAM_VE_TRI_LIEU, TEN_KY_NANG_AN_DON, TEN_KY_NANG_BUFF_MAU, ChienDau, LoiChienDau,
                       cai_dat_chien_dau, ma_dung_ky_nang_theo_dinh_nghia, nen_ve_tri_lieu)
from cua_so_game import (an_cua_so, bat_dpi_awareness, cac_cua_so_da_an, duy_tri_an, hien_cua_so,
                         hien_lai_cua_so_an_lan_truoc, tim_cua_so_game, tim_hwnd_chinh_game_pid)
from dang_nhap import LoiDangNhap, LuongDangNhap, chuoi_lua, client_dang_dang_nhap, con_chay
import dang_ky_tai_khoan
import proxy_mang
import proxy_broker_ui
from game_api import Game
from giao_acc_chinh import (LoiGiaoAccChinh, LuongGiaoAccChinh, cai_dat as cai_dat_giao_acc_chinh,
                            luu_cai_dat as luu_giao_acc_chinh, nen_bat_lai_sau_loi)
from gop_acc_chinh import (LuongGopAccChinh, cai_dat as cai_dat_gop_acc_chinh,
                           luu_cai_dat as luu_gop_acc_chinh, parse_danh_sach)
from rut_ngoc_tccn import (MANH_MOT_VIEN, SO_VIEN_TOI_DA, LuongRutNgoc, cai_dat as cai_dat_rut_ngoc,
                           dung_quy_doi_vien, liet_ke_tccn_cho_ui, luu_cai_dat as luu_rut_ngoc,
                           mon_tu_hien_thi, so_manh_can, so_luong_muc_tieu)
from nang_cap_vip import LuongNangCapVip
from giai_captcha import (GIAY_RANH_GIAI_PHONG_OCR, LoiGiaiCaptcha, giai_phong_ocr_neu_ranh, kiem_tra_ocr_win7,
                          lam_nong_ocr)
from lua_game import THONG_BAO_LOI, LoiLua, da_nap_dll
from boss import la_map_boss
from mat_ket_noi import XuLyMatKetNoi
from pho_ban_pmp import (MA_BO_THEO_DOI, MA_DANG_THEO_DOI, MAP_DAI_LY, MAP_LAC_DUONG, MAP_PMP, MO_TA as MO_TA_PHO_BAN, DoiPMP,
                         PhoBanPMP, cap_nhat_chay_gan_npc_co_dinh, cap_nhat_di_lac_duong_doi_vien,
                         cap_nhat_doi_vien_cho_sat_tinh, cap_nhat_doi_vien_toi_truong, cap_nhat_doi_vien_tu_lac_duong,
                         cap_nhat_hoi_mau_dai_ly, cap_nhat_trieu_tap_doi_vien,
                         cac_doan_hom_nay, chuan_bi_ve_thanh,
                         can_ve_khi_het_luot, cai_dat_pmp, con_sat_tinh, nen_ve_thanh_theo_doi,
                         dat_phien_xoay_vong, so_luot_hom_nay,
                         hom_nay, la_dai_ly, la_sat_tinh, npc_do_sat_tinh, pmp_dang_duoc_phep_chay, xoa_co_xoay_vong_luu_tat_ca,
                         la_lac_duong, la_map_pho_ban, la_map_trong_pho_ban, GIAY_RETRY_VE_THANH_THEO_DOI,
                         MAP_SAT_TINH, BAN_KINH_SAT_TINH)
from chien_dau import khoang_cach
from su_kien_ac_tac import (HUB_CUA_MAP as HUB_CUA_MAP_AC_TAC, MO_TA as MO_TA_AC_TAC, AcTacRunner, DoiAcTac, buoc_doi_vien,
                            ac_tac_dang_bat, bat_gia_lap_ac_tac, gia_lap_con_hieu_luc, huy_gia_lap_ac_tac,
                            ca_doi_trong_pho_ban_ac_tac, cac_map_da_chon, doi_vien_bi_bo_lai, cai_dat_ac_tac, cung_ten_map, khung_hien_tai,
                            la_pho_ban_ac_tac, luc_bat_dau_khung, luc_het_khung, mo_ta_khung, mo_ta_lich, nhan_khung,
                            gianh_khung,
                            ve_dai_ly_neu_ket_truoc_ac_tac,
                            nguoi_nhan_khung, phut_khung, ten_map_chuan, ve_thanh_neu_o_map_ac_tac)
import gauto_ac_tac
from giao_dich import anh_tui_goc
from giao_dich_ngay import (KHOA_MOC_GIAO_1, KHOA_MOC_GIAO_2, LuongGiaoDichNgay, cac_gio_giao_hang_ngay,
                            chon_moc_giao, chuoi_gio, het_khung_giao, het_gio_cho_pho_ban, khoa_moc_giao,
                            mo_ta_khung_giao, nhan_moc_giao, parse_gio_chu)
from moi_nhom import SO_NGUOI_TOI_DA, doc_nhom, doc_xung_quanh, xu_ly_nhom
from nhat_do import NhatDo
from nang_cap_nhan_vat import LuongNangCapOnline
from nhan_vat_moi import LuongTaoNhanVat, doc_danh_sach
from xoay_vong import (SO_NGUOI_CHO_PHEP_GOP_SONG_SONG, SO_NGUOI_MOT_NHOM_TOI_DA, SO_ROUND_TOI_DA, LuongXoayVong,
                       cac_tai_khoan_dang_tich, co_the_gop_song_song_xv, dat_nv_user_tat_auto, nhom_dang_online,
                       xoa_xv_tien_trinh)
from tao_nhan_vat import dang_hoi_ma_kiem_tra, giai_ma_kiem_tra
from tu_dung_vat_pham import TuDungCanKhonHo, TuDungX2
from tu_dung_phieu_knb import (CHE_DO_F, CHE_DO_TUI, LuongDungPhieuKNB, cai_dat as cai_dat_dung_phieu_knb,
                               ds_hien_thi_ui, liet_ke_phieu, luu_cai_dat as luu_dung_phieu_knb)
from tang_cap import GIAY_GIUA_MOI_LAN as GIAY_GIUA_MOI_LAN_TANG_CAP, thu_tang_cap
from tu_duyet import LoiTuDuyet, TuDuyet
from tran_thu import TuXuatChien
from vut_rac import LoiVutRac, vut_rac
from thu_muc import THU_MUC_APP
import bao_cao_telegram

O_BAT, O_TAT = "☑", "☐"
SO_DONG_LOG_TOI_DA = 500
MILI_GIAY_GIUA_HAI_LAN_DON_OCR = 60_000
# Hàng đợi Tk: nếu UI kẹt, luồng game vẫn put — gom/cắt để tránh phình RAM.
SO_TIN_HANG_DOI_TOI_DA = 3000
_LOAI_HANG_DOI_GOM_THEO_HWND = frozenset(("cap_nhat", "xung_quanh", "nhom"))
# File nhật ký trên đĩa (một ngày có thể rất dài nếu chạy 24/7).
SO_BYTE_NHAT_KY_TOI_DA = 5_000_000
NHAT_KY_CANH_EXE = os.path.join(THU_MUC_APP, "nhat_ky_auto.log")


def _chon_duong_dan_nhat_ky():
    """
    Ghi log cạnh AutoHoc.exe; nếu không được (máy ảo, ổ map Desktop từ host chỉ đọc) thì dùng
    %LOCALAPPDATA%\\AutoHoc\\nhat_ky_auto.log — luôn ghi được trong VM Windows.
    """
    for duong_dan in (NHAT_KY_CANH_EXE,):
        try:
            with open(duong_dan, "a", encoding="utf-8"):
                pass
            return duong_dan
        except OSError:
            pass
    local = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    duong_dan = os.path.join(local, "AutoHoc", "nhat_ky_auto.log")
    try:
        os.makedirs(os.path.dirname(duong_dan), exist_ok=True)
        with open(duong_dan, "a", encoding="utf-8"):
            pass
        return duong_dan
    except OSError:
        return NHAT_KY_CANH_EXE


DUONG_DAN_NHAT_KY = _chon_duong_dan_nhat_ky()
_MAU_NGAY_NHAT_KY = re.compile(r"^\[(\d{4}-\d{2}-\d{2})")


def _ngay_cuoi_trong_nhat_ky(duong_dan_log):
    """Ngày của dòng log cuối (nếu đọc được), dùng khi chưa có file .ngay."""
    try:
        with open(duong_dan_log, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            if size <= 0:
                return None
            f.seek(max(0, size - 16384))
            chunk = f.read().decode("utf-8", errors="ignore")
    except OSError:
        return None
    for dong in reversed(chunk.splitlines()):
        khop = _MAU_NGAY_NHAT_KY.match(dong.strip())
        if khop:
            return khop.group(1)
    return None


def _doc_ngay_nhat_ky_lan_truoc(duong_dan_log):
    marker = duong_dan_log + ".ngay"
    try:
        if os.path.isfile(marker):
            with open(marker, encoding="utf-8") as f:
                ngay = f.read().strip()
                if ngay:
                    return ngay
    except OSError:
        pass
    return _ngay_cuoi_trong_nhat_ky(duong_dan_log)


def _luu_ngay_nhat_ky(duong_dan_log, hom_nay):
    try:
        with open(duong_dan_log + ".ngay", "w", encoding="utf-8") as f:
            f.write(hom_nay)
    except OSError:
        pass


def don_nhat_ky_sang_ngay_moi(duong_dan_log):
    """
    Sang ngày mới (sau 00:00) thì xóa nhat_ky_auto.log: khi mở AutoHoc hoặc khi đang chạy qua 00:00.
    Trả về True nếu đã xóa file log.
    """
    hom_nay = time.strftime("%Y-%m-%d")
    ngay_cu = _doc_ngay_nhat_ky_lan_truoc(duong_dan_log)
    if ngay_cu is not None and ngay_cu >= hom_nay:
        return False
    da_xoa = False
    if ngay_cu is not None and ngay_cu < hom_nay:
        try:
            if os.path.isfile(duong_dan_log):
                os.remove(duong_dan_log)
                da_xoa = True
        except OSError:
            pass
    _luu_ngay_nhat_ky(duong_dan_log, hom_nay)
    return da_xoa


def _lam_sach_hang_doi(hang_doi):
    """
    Khi hàng đợi UI quá dài: giữ mọi tin quan trọng, gom cap_nhat/xung_quanh/nhom — chỉ giữ bản mới nhất theo hwnd.
    Trả về số tin đã bỏ.
    """
    try:
        n = hang_doi.qsize()
    except NotImplementedError:
        return 0
    if n <= SO_TIN_HANG_DOI_TOI_DA:
        return 0
    tam = []
    while True:
        try:
            tam.append(hang_doi.get_nowait())
        except queue.Empty:
            break
    moi_nhat = {}
    quan_trong = []
    for tin in tam:
        loai = tin[0]
        if loai in _LOAI_HANG_DOI_GOM_THEO_HWND and len(tin) >= 2:
            moi_nhat[(loai, tin[1])] = tin
        else:
            quan_trong.append(tin)
    ket = quan_trong + list(moi_nhat.values())
    if len(ket) > SO_TIN_HANG_DOI_TOI_DA:
        ket = ket[-SO_TIN_HANG_DOI_TOI_DA:]
    for tin in ket:
        hang_doi.put(tin)
    return n - len(ket)


def _cat_nhat_ky_file(duong_dan_log):
    """Cắt file log còn ~1.5 MB cuối nếu vượt SO_BYTE_NHAT_KY_TOI_DA (tránh đĩa/RAM khi đọc tail)."""
    try:
        size = os.path.getsize(duong_dan_log)
    except OSError:
        return False
    if size <= SO_BYTE_NHAT_KY_TOI_DA:
        return False
    giu = min(1_500_000, size)
    try:
        with open(duong_dan_log, "rb") as f:
            f.seek(max(0, size - giu))
            chunk = f.read().decode("utf-8", errors="ignore")
        if "\n" in chunk:
            chunk = chunk.split("\n", 1)[1]
        with open(duong_dan_log, "w", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] ... nhật ký file đã cắt (quá "
                    f"{SO_BYTE_NHAT_KY_TOI_DA // 1_000_000} MB) ...\n")
            f.write(chunk)
    except OSError:
        return False
    return True
# Tiêu đề ChickenAuto đặt khi đã nhận nhân vật, vd. "MỹNhânNgư (130) [Nga My] - ChickenAuto (ver.116)".
MAU_TIEU_DE_DA_VAO_GAME = re.compile(r"^(.*) \(\d+\) \[.*\] - ChickenAuto")
CAI_DAT_CHUNG = (
    ("giay_giua_moi_lan_kiem_tra", "Giây giữa mỗi lần kiểm tra"),
    ("giay_cho_toi_da", "Giây chờ tối đa sau khi dùng vật phẩm"),
    ("giay_nghi_sau_khi_toi_map", "Giây nghỉ sau khi tới map"),
    ("so_lan_thu_toi_da", "Thất bại bao nhiêu lần thì tạm dừng"),
    ("giay_cho_game_khoi_dong", "Giây chờ game mới mở khởi động xong"),
)
CAI_DAT_DANG_NHAP = (
    ("thu_muc_game", "Thư mục game", 44),
    ("may_chu", "Máy chủ", 18),
    ("ma_kiem_tra", "Mã kiểm tra", 8),
    ("giay_cho_truoc_khi_nap_dll", "Giây chờ game tải xong", 6),
    ("giay_toi_da_moi_buoc", "Giây tối đa mỗi bước", 6),
    ("so_lan_thu_toi_da", "Số lần thử", 6),
    ("so_game_mo_cung_luc", "Số game đăng nhập cùng lúc", 6),
    ("so_game_moi_dot", "Số game mỗi đợt", 6),
    ("giay_giua_moi_dot", "Giây giữa mỗi đợt", 6),
)
CAC_O_SO_DANG_NHAP = ("giay_cho_truoc_khi_nap_dll", "giay_toi_da_moi_buoc", "so_lan_thu_toi_da",
                      "so_game_mo_cung_luc", "so_game_moi_dot", "giay_giua_moi_dot")
GIAY_CHO_SAU_KHI_VAO_GAME = 60
GIAY_GIUA_MOI_LAN_XEM_POPUP = 0.3
MOI_NHAN_VAT_CHAT = "Mọi nhân vật đang bật Auto"
GIAY_GIUA_MOI_LAN_XEM_MAT_KET_NOI = 1.0
GIAY_GIUA_MOI_LUOT_DANH = 0.4
# Auto chuyển sinh đang dùng vật phẩm (Thổ Linh Châu phải vận công) hoặc nhân vật chết thì ngừng tự đánh.
MO_TA_TAM_DUNG_DANH = ("Dịch chuyển", "Đang chuyển sinh", "HP = 0", "Đã chết")
CAC_KHOA_CHIEN_DAU_CHUNG = ("ban_kinh", "dung_f1", "lua_quai", "so_quai_lua", "danh_theo_key", "ten_key",
                            "dung_skill_pet", "cac_phim_skill", "uu_tien_nguoi_choi", "xuong_thu", "nhat_do",
                            "an_don", "phan_tram_an_don", "xuat_chien_tran_thu", "hoan_hi_toi_thieu", "ve_tri_lieu")
CAC_O_TICH_CHIEN_DAU = ("bat", "quanh_diem", "dung_f1", "lua_quai", "danh_theo_key", "dung_skill_pet",
                        "uu_tien_nguoi_choi", "xuong_thu", "nhat_do", "buff_mau", "an_don", "xuat_chien_tran_thu",
                        "tu_tang_cap", "ve_tri_lieu")
# Thành viên hỏi mục tiêu của Key thì Key đọc mục tiêu của mình trong GIAY_KEY_DOC_MUC_TIEU giây tới;
# tin mục tiêu cũ hơn GIAY_TIN_KEY_CON_DUNG thì coi như không biết Key đang đánh gì.
GIAY_KEY_DOC_MUC_TIEU = 3
GIAY_TIN_KEY_CON_DUNG = 2
GIAY_DOC_LAI_NHOM_KHI_PK = 5
TIEU_DE = "AutoHoc - Chuyển sinh"
# Kích thước cửa sổ khi mở (đơn vị 96 DPI; nhân he_so trong px()).
RONG_CUA_SO_MAC_DINH = 680
CAO_CUA_SO_MAC_DINH = 520
RONG_CUA_SO_TOI_THIEU = 600
CAO_CUA_SO_TOI_THIEU = 400
DOAN_WRAP_GHI_CHU = 400
# Nút Bắt đầu/Dừng xoay vòng — palette tham khảo CTk demo (bo góc vẽ bằng Canvas)
MAU_XV_BAT_DAU = "#A8E6CF"
MAU_XV_BAT_DAU_HOVER = "#8FE0C2"
MAU_XV_BAT_DAU_PRESS = "#72D2B0"
MAU_XV_BAT_DAU_CHU = "#1B5E3C"
MAU_XV_BAT_DAU_VIEN = "#82D8B8"
MAU_XV_DUNG = "#FEEAA2"
MAU_XV_DUNG_HOVER = "#FDDF78"
MAU_XV_DUNG_PRESS = "#F8CF50"
MAU_XV_DUNG_CHU = "#7A5800"
MAU_XV_DUNG_VIEN = "#F5D365"
MAU_XV_GOC_BO = 12
MAU_XV_RONG = 130
MAU_XV_CAO = 42
# "Cài đặt chung" luôn ẩn (mở bằng cách khác); "Cài đặt" chứa ô ẩn / hiện tab nên không cho ẩn.
TAB_LUON_HIEN = ("Cài đặt", "Cài đặt chung")
GIAY_VE_LAI_KHI_CO_TIN = 0.5
GIAY_VE_LAI_TOI_DA = 1.0
GIAY_VE_LAI_BANG_PHU = 2.5
MILI_GIAY_GOP_CAP_NHAT_TAB = 30
MILI_GIAY_GIUA_MOI_LAN_XEM_HAN_DUNG = 10_000
SO_HANG_TUI_TOI_DA = 12
CAC_HANG_TUI = [str(hang) for hang in range(1, SO_HANG_TUI_TOI_DA + 1)]
CAI_DAT_GAME = (("tat_am_thanh", "Vào game thì tắt âm thanh", "đã tắt âm thanh"),
                ("giam_do_hoa", "Vào game thì giảm đồ họa + giới hạn FPS (hiệu ứng, profile, nền thấp hơn)",
                 "đã giảm đồ họa + giới hạn FPS"),
                ("tat_het_hieu_ung", "Tắt hết hiệu ứng trong game (skill, phát sáng trang phục/vũ khí…)",
                 "đã tắt hiệu ứng trong game"),
                ("scale_800x600", "Tự scale độ phân giải cửa sổ game (ô rộng × cao bên dưới)",
                 "đã scale cửa sổ / độ phân giải"))


def ten_trong_tieu_de(hwnd):
    khop = MAU_TIEU_DE_DA_VAO_GAME.search(win32gui.GetWindowText(hwnd))
    return khop.group(1) if khop else None


def doc_hang(chu, noi):
    """Hàng trong túi đồ đã chọn ở noi. Chưa chọn / sai thì báo ValueError."""
    if not str(chu).strip():
        raise ValueError(f"Chưa chọn hàng vật phẩm ở {noi}")
    hang = so_nguyen(chu, f"Hàng vật phẩm ở {noi}")
    if not 1 <= hang <= SO_HANG_TUI_TOI_DA:
        raise ValueError(f"Hàng vật phẩm ở {noi} phải từ 1 tới {SO_HANG_TUI_TOI_DA}")
    return hang


def giu_co_map_pk(cac_moc, cac_moc_cu):
    """Chép các mốc nhưng giữ "dang_dung_map_pk" riêng của từng nhân vật (theo level mốc)."""
    da_dung = {moc["level"] for moc in cac_moc_cu if moc.get("dang_dung_map_pk")}
    return [dict(moc, dang_dung_map_pk=moc["level"] in da_dung) if "map_khi_bi_pk" in moc else dict(moc)
            for moc in cac_moc]


def dat_o_bang(bang, iid, cot, gia_tri):
    """Ghi ô Treeview chỉ khi chữ đổi: ghi lại y nguyên vẫn bắt Tk vẽ lại bảng (vòng vẽ lại chạy mỗi giây, mỗi dòng)."""
    if str(bang.set(iid, cot)) != str(gia_tri):
        bang.set(iid, cot, gia_tri)


def dat_dong_bang(bang, iid, gia_tri):
    """Như dat_o_bang cho cả dòng."""
    if tuple(map(str, bang.item(iid, "values"))) != tuple(map(str, gia_tri)):
        bang.item(iid, values=gia_tri)


def _khoa_tt_bang(tt):
    """Khóa so sánh thông tin nhân vật — chỉ put cap_nhat khi cột bảng / chi tiết đổi."""
    if not tt:
        return None
    return (tt.get("ten"), tt.get("level"), tt.get("tai_khoan"), tt.get("map"),
            tt.get("hp"), tt.get("hp_toi_da"), tt.get("mp"), tt.get("mp_toi_da"),
            tt.get("x"), tt.get("y"))


def _khoa_xung_quanh(cac_ten):
    return tuple(sorted(chuan_hoa(t) for t in (cac_ten or [])))


def so_nguyen(chu, ten_o):
    try:
        return int(str(chu).strip())
    except ValueError:
        raise ValueError(f"{ten_o} phải là số nguyên") from None


class NutBatDungXoayVong(tk.Canvas):
    """Nút Bắt đầu/Dừng bo góc (tk.Canvas), hover/pressed giống demo pastel."""

    def __init__(self, master, command, px, he_so, nen):
        self._px = px
        self._command = command
        self._dang_chay = False
        self._hover = False
        self._nhan = False
        w, h = px(MAU_XV_RONG), px(MAU_XV_CAO)
        super().__init__(master, width=w, height=h, highlightthickness=0, bd=0, bg=nen, cursor="hand2")
        co = max(12, int(15 * he_so))
        self._font = ("Segoe UI", co, "bold")
        self.bind("<Button-1>", self._bam)
        self.bind("<ButtonRelease-1>", self._nha)
        self.bind("<Enter>", lambda _e: self._dat_hover(True))
        self.bind("<Leave>", lambda _e: (self._dat_hover(False), self._dat_nhan(False)))
        self._ve()

    def _bo_goc(self, x1, y1, x2, y2, r, **kwargs):
        r = min(r, (x2 - x1) // 2, (y2 - y1) // 2)
        pts = [
            x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y1 + r,
            x2, y2 - r, x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2,
            x1 + r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y2 - r,
            x1, y1 + r, x1, y1 + r, x1, y1, x1 + r, y1,
        ]
        return self.create_polygon(pts, smooth=True, **kwargs)

    def _mau(self):
        if self._dang_chay:
            if self._nhan:
                nen, vien, chu = MAU_XV_DUNG_PRESS, MAU_XV_DUNG_VIEN, MAU_XV_DUNG_CHU
            elif self._hover:
                nen, vien, chu = MAU_XV_DUNG_HOVER, MAU_XV_DUNG_VIEN, MAU_XV_DUNG_CHU
            else:
                nen, vien, chu = MAU_XV_DUNG, MAU_XV_DUNG_VIEN, MAU_XV_DUNG_CHU
        elif self._nhan:
            nen, vien, chu = MAU_XV_BAT_DAU_PRESS, MAU_XV_BAT_DAU_VIEN, MAU_XV_BAT_DAU_CHU
        elif self._hover:
            nen, vien, chu = MAU_XV_BAT_DAU_HOVER, MAU_XV_BAT_DAU_VIEN, MAU_XV_BAT_DAU_CHU
        else:
            nen, vien, chu = MAU_XV_BAT_DAU, MAU_XV_BAT_DAU_VIEN, MAU_XV_BAT_DAU_CHU
        return nen, vien, chu

    def _ve(self):
        self.delete("all")
        w, h = int(self.cget("width")), int(self.cget("height"))
        nen, vien, chu = self._mau()
        r = self._px(MAU_XV_GOC_BO)
        self._bo_goc(1, 1, w - 1, h - 1, r, fill=nen, outline=vien, width=2)
        chu_hien = "Dừng" if self._dang_chay else "Bắt đầu"
        self.create_text(w // 2, h // 2, text=chu_hien, fill=chu, font=self._font)

    def _dat_hover(self, hover):
        if self._hover != hover:
            self._hover = hover
            self._ve()

    def _dat_nhan(self, nhan):
        if self._nhan != nhan:
            self._nhan = nhan
            self._ve()

    def _bam(self, _e):
        self._dat_nhan(True)

    def _nha(self, _e):
        self._dat_nhan(False)
        if 0 <= _e.x <= int(self.cget("width")) and 0 <= _e.y <= int(self.cget("height")):
            self._command()

    def dat_trang_thai(self, dang_chay):
        self._dang_chay = dang_chay
        self._ve()


class LuongNhanVat(threading.Thread):
    """Luồng riêng của một cửa sổ game: đọc thông tin gửi lên giao diện, và chạy auto nếu nhân vật được bật."""

    def __init__(self, hwnd, hang_doi, lay_nhom, dang_tu_dang_nhap, dang_giao_acc_chinh, lay_cac_luong):
        super().__init__(daemon=True)
        self.hwnd = hwnd
        self.hang_doi = hang_doi
        self.lay_nhom = lay_nhom
        self.dang_tu_dang_nhap = dang_tu_dang_nhap
        self.dang_giao_acc_chinh = dang_giao_acc_chinh
        self.lay_cac_luong = lay_cac_luong
        self.game = Game(hwnd)
        # (khóa bật/tắt trong cài đặt chung, việc tự mua và dùng)
        self.tu_mua_dung = [("tu_dung_x2", TuDungX2(self.game.lua, self.in_log)),
                            ("tu_dung_can_khon_ho", TuDungCanKhonHo(self.game.lua, self.in_log))]
        self.tu_cong_diem = TuCongDiem(self.game, self.in_log)
        self.pho_ban = PhoBanPMP(self.game, self.in_log)
        # (x, y, bán kính) chỗ phó bản đang cần đánh, None nếu không đánh (luồng chiến đấu đọc)
        self.vung_pho_ban = None
        self.doi_pmp = None      # DoiPMP khi nhân vật này đang dẫn đội đi PMP
        self.truong_pmp = None   # DoiPMP của đội trưởng mà nhân vật này đang theo
        self.ac_tac = AcTacRunner(self.game, self.in_log)
        self.dang_ac_tac = False     # đang trong khung Ác Tặc (dẫn đội / một mình / theo đội trưởng)
        self.doi_ac_tac = None       # DoiAcTac khi nhân vật này đang đi Ác Tặc (đội trưởng hoặc một mình)
        self.truong_ac_tac = None    # DoiAcTac của đội trưởng mà nhân vật này đang theo
        self.ac_tac_state = {}
        self.luc_ve_thanh_theo_doi = 0.0
        self.luc_ve_tri_lieu = 0.0
        self.luc_log_ve_tri_lieu = 0.0
        self.luc_chay_gan_sat_tinh = 0.0
        self.luc_log_gan_sat_tinh = 0.0
        self.pmp_gom_state = {}
        self.pmp_di_ld_state = {}
        self.pmp_ld_chay_npc_state = {}
        self.pmp_trieu_tap_state = {}
        self.hoi_mau_dai_ly_state = {}
        self.trieu_tap_den = None  # (x, y, map, het_han) khi đội trưởng triệu tập
        self.da_bao_cho_truong = None
        self.luc_bao_truong_danh = 0.0
        self.dang_theo_doi = False
        self.trang_thai = {}
        self.trang_thai_nhom = {}
        self.yeu_cau_rac = None
        self.luc_vut_rac = 0.0
        self.luc_chat_the_gioi = 0.0
        self.loi_rac_cuoi = None
        self.loi_ma_cuoi = None
        self.ten = None
        self.tai_khoan = None
        # Túi lúc auto thấy nhân vật vào game (nút Giao dịch ngay so với ảnh này để biết đồ mới nhặt).
        self.anh_tui = None
        self.anh_tui_cua = None
        self.luc_tao = time.time()
        self.da_noi = False
        self.dang_trong_game = False
        self.map_hien_tai = None
        self.mo_ta_chien_dau = ""
        self.mo_ta_auto_click = ""
        self.duoc_theo_den = 0.0
        self.muc_tieu_key = None  # (id server quái đang chọn hoặc None, map, lúc đọc) khi nhân vật này là Key
        # (id server người chơi phe địch đang chọn hoặc None, map, lúc đọc) khi nhân vật này là trưởng nhóm lúc PK
        self.muc_tieu_nguoi = None
        self.duoc_hoi_nguoi_den = 0.0
        self.ke_danh = None  # (id server người chơi đang đánh mình, map, lúc đọc)
        self.thanh_vien_nhom = []
        self.luc_doc_nhom = 0.0
        self.mon_phai = None
        self.da_cai_dat_game = set()
        self._luc_ap_hieu_ung = 0.0
        self.dung = threading.Event()
        self._khoa_tt_bang = None
        self._khoa_xung_quanh = None

    def in_log(self, chu):
        self.hang_doi.put(("log", chu))

    def cai_dat_game(self, chung, ep_scale=False):
        """Vào game thì tắt âm thanh / giảm đồ họa / hiệu ứng / scale độ phân giải (tab Cài đặt)."""
        for khoa, _, da_lam in CAI_DAT_GAME:
            if not chung.get(khoa):
                self.da_cai_dat_game.discard(khoa)
                continue
            if khoa in self.da_cai_dat_game:
                continue
            try:
                if khoa == "tat_het_hieu_ung":
                    so_muc = cai_dat_game.ap_dung_hieu_ung(self.game.lua)
                elif khoa == "scale_800x600":
                    so_muc = cai_dat_game.ap_dung_do_phan_giai(
                        self.game.lua, self.hwnd, chung, ep=ep_scale)
                else:
                    so_muc = cai_dat_game.ap_dung(self.game.lua, khoa == "tat_am_thanh",
                                                  khoa == "giam_do_hoa", chung)
            except LoiLua:
                return
            self.da_cai_dat_game.add(khoa)
            if so_muc:
                if khoa == "scale_800x600":
                    rong, cao = cai_dat_game.do_phan_giai_tu_cau_hinh(chung)
                    da_lam = f"đã scale cửa sổ / độ phân giải {rong}x{cao}"
                self.in_log(f"{self.ten}: {da_lam} ({so_muc} mục)")

    def duy_tri_hieu_ung(self, chung, doi_map=False):
        """Client hay bật lại hiệu ứng sau đổi map — áp lại ViewSetup + View_* định kỳ."""
        if not chung.get("tat_het_hieu_ung") or not self.dang_trong_game:
            return
        bay = time.time()
        if not doi_map and bay - self._luc_ap_hieu_ung < cai_dat_game.GIAY_GIUA_AP_HIEU_UNG:
            return
        self._luc_ap_hieu_ung = bay
        try:
            cai_dat_game.ap_dung_hieu_ung(self.game.lua)
        except LoiLua:
            pass

    def nen_dung(self):
        return self.dung.is_set() or not cau_hinh.cua_nhan_vat(self.ten)["bat_auto"]

    def nen_dung_chuyen_sinh(self):
        cai_dat = cau_hinh.cua_nhan_vat(self.ten)
        return self.nen_dung() or not cai_dat["bat_chuyen_sinh"] \
            or (not self.dang_giao_acc_chinh() and (self.ac_tac_dang_chen(cai_dat) or self.dang_theo_ac_tac(cai_dat)))

    def nen_dung_pho_ban(self):
        # Đang tự đi mà đội trưởng bắt đầu dẫn mình thì dừng để theo đội trưởng; tới giờ Ác Tặc thì bỏ dở phó bản.
        cai_dat = cau_hinh.cua_nhan_vat(self.ten)
        return self.nen_dung() or self.dang_giao_acc_chinh() \
            or not pmp_dang_duoc_phep_chay(cai_dat) \
            or la_map_boss(self.map_hien_tai) \
            or self.ac_tac_dang_chen(cai_dat) or self.dang_theo_ac_tac(cai_dat) \
            or (self.doi_pmp is None and self.doi_theo_truong() is not None)

    def nen_dung_ac_tac(self):
        return self.nen_dung() or self.dang_giao_acc_chinh() or not ac_tac_dang_bat()

    def la_doi_truong_nhom_game(self):
        """Người đầu danh sách nhóm trong game (đội trưởng); không nhóm / một mình coi như trưởng."""
        try:
            thanh_vien = doc_nhom(self.game.lua)["thanh_vien"]
        except LoiLua:
            return True
        if not thanh_vien:
            return True
        return chuan_hoa(thanh_vien[0]) == chuan_hoa(self.ten)

    @staticmethod
    def truong_nhom_xoay_vong():
        """Trưởng nhóm xoay vòng đang mời PT (cài «Mời nhóm»), "" nếu không bật mời nhóm."""
        chung = cau_hinh.chung()
        return (chung.get("truong_nhom") or "").strip() if chung.get("bat_moi_nhom") else ""

    def dang_theo_ac_tac(self, cai_dat):
        """Đội viên: đội trưởng trong auto đang đi Ác Tặc (cài chung mac_dinh)."""
        if not cai_dat["bat_auto"] or not ac_tac_dang_bat():
            return False
        at = cai_dat_ac_tac()
        if khung_hien_tai(at) is None:
            return False
        truong, _ = self.truong_ac_tac_trong_auto()
        return truong is not None

    def ac_tac_dang_chen(self, cai_dat):
        """Bật Ác Tặc, đang trong khung giờ và chưa đi xong khung này: Ác Tặc được ưu tiên hơn PMP / Sát Tinh."""
        at = cai_dat_ac_tac()
        return bool(cai_dat["bat_auto"]) and ac_tac_dang_bat(at) and self.la_doi_truong_nhom_game() \
            and self.ac_tac.can_chen(at)

    def dat_vung_pho_ban(self, vung):
        self.vung_pho_ban = vung

    def vung_danh_pho_ban(self):
        """Vùng phó bản cần đánh: của chính mình, hoặc của đội trưởng đang theo (khi đã ở trong phó bản)."""
        if self.vung_pho_ban:
            return self.vung_pho_ban
        if self.dang_ac_tac:
            doi_at = self.truong_ac_tac
            return doi_at.vung_cho(self.map_hien_tai) if doi_at is not None else None
        doi = self.truong_pmp
        if doi and la_map_trong_pho_ban(self.map_hien_tai):
            return doi.vung
        return None

    def doi_dang_dan(self):
        """DoiPMP mà nhân vật này đang làm đội trưởng: của chính luồng, hoặc đội viên nào đang theo mình."""
        if self.doi_pmp is not None:
            return self.doi_pmp
        if not self.ten:
            return None
        khoa = chuan_hoa(self.ten)
        for luong in self.lay_cac_luong():
            for doi in (luong.doi_pmp, luong.truong_pmp):
                if doi is not None and chuan_hoa(doi.truong) == khoa:
                    return doi
        return None

    def _cap_nhat_danh_npc_do_sat_tinh(self, chien_dau):
        """Trong Lôi đài, có Sát Tinh (tên đỏ) thì bật đánh dù đội trưởng chưa tới bước đánh."""
        self.danh_npc_do_sat_tinh = False
        self._npc_do_vung = None
        # Đang đi Ác Tặc: đội trưởng / đội viên về Đại Lý gom đội, không đánh (đánh NPC làm cả đội rớt Theo đội).
        if getattr(self, "dang_ac_tac", False) or not la_sat_tinh(self.map_hien_tai) \
                or not self.da_noi or not self.dang_trong_game:
            self._da_log_npc_do_sat_tinh = False
            return
        # map_hien_tai chỉ cập nhật ở vòng auto chính; vòng chính đang chạy luồng dài (Ác Tặc, PMP) thì vẫn còn tên
        # Lôi đài cũ dù nhân vật đã Về thành — đọc map thật trước khi coi NPC quanh mình là Sát Tinh.
        try:
            tt = self.game.thong_tin()
            if not tt or not la_sat_tinh(tt.get("map")):
                self._da_log_npc_do_sat_tinh = False
                return
            canh = chien_dau._doc_quanh_minh()
        except (LoiChienDau, LoiLua, OSError):
            return
        npc = npc_do_sat_tinh(canh.cac_quai, canh.vi_tri)
        if npc is None:
            self._da_log_npc_do_sat_tinh = False
            return
        self.danh_npc_do_sat_tinh = True
        self._npc_do_vung = (npc.x, npc.y, BAN_KINH_SAT_TINH)
        self._bo_theo_de_danh_sat_tinh()

    def _bo_theo_de_danh_sat_tinh(self):
        """Đang Theo đội thì game không cho đánh. Bỏ theo khi Sát Tinh đã ra."""
        bay_gio = time.time()
        if bay_gio - getattr(self, "luc_bo_theo_sat_tinh", 0) < 3:
            return
        self.luc_bo_theo_sat_tinh = bay_gio
        try:
            dang_theo = self.game.lua.chay(MA_DANG_THEO_DOI) == b"1"
        except (LoiLua, OSError, AttributeError):
            return
        if not dang_theo:
            if not getattr(self, "_da_log_npc_do_sat_tinh", False):
                self._da_log_npc_do_sat_tinh = True
                self.in_log(f"{self.ten}: Sát Tinh có NPC chữ đỏ, đánh (không đứng yên)")
            return
        try:
            self.game.lua.chay(MA_BO_THEO_DOI)
        except (LoiLua, OSError, AttributeError):
            return
        if not getattr(self, "_da_log_npc_do_sat_tinh", False):
            self._da_log_npc_do_sat_tinh = True
            self.in_log(f"{self.ten}: Sát Tinh có NPC chữ đỏ, bỏ theo đội để đánh")

    def tam_dung_vi_pho_ban(self):
        """Chưa tới lúc đánh ải (đang chạy / nói chuyện NPC): không tự đánh, tránh chọn nhầm NPC chưa hóa quái."""
        # Trong lôi đài đã có Sát Tinh (tên đỏ): đánh dù đội trưởng còn đang gom ở thành.
        if getattr(self, "danh_npc_do_sat_tinh", False):
            return False
        if self.dang_ac_tac:
            # Ác Tặc: chỉ đánh khi đội trưởng (hoặc chính mình) đã ghi vùng quanh Ác Tặc, không đánh quái thường.
            return self.vung_danh_pho_ban() is None
        dan = self.doi_dang_dan()
        if dan is not None and dan.truong_dang_khong_danh():
            return True
        doi = self.doi_pmp or self.truong_pmp
        if doi is not None:
            return doi.giai_doan != "danh"
        return (self.trang_thai.get("mo_ta") or "").startswith(MO_TA_PHO_BAN) and self.vung_danh_pho_ban() is None

    def truong_pmp_phai_dung(self, cai_dat_nv):
        """
        Lưới an toàn cho "đội trưởng luôn cưỡi thú": là trưởng nhóm PMP, đang ở trong phó bản, đã bật tùy chọn và có
        đội viên trong auto cùng map thì không tự đánh dù không tìm thấy DoiPMP.
        """
        if self.da_bao_cho_truong != self.ten or chuan_hoa(self.map_hien_tai or "") != chuan_hoa(MAP_PMP) \
                or not cai_dat_pmp(cai_dat_nv)["truong_khong_danh"]:
            return False
        dan = self.doi_dang_dan()
        if dan is not None and dan.truong_vao_danh:
            return False
        khoa = chuan_hoa(self.ten)
        co_doi_vien = any(luong is not self and luong.ten and luong.map_hien_tai == self.map_hien_tai
                          and luong.da_bao_cho_truong and chuan_hoa(luong.da_bao_cho_truong) == khoa
                          for luong in self.lay_cac_luong())
        if co_doi_vien and time.time() - self.luc_bao_truong_danh >= 60:
            self.luc_bao_truong_danh = time.time()
            dan = self.doi_dang_dan()
            self.in_log(f"{self.ten}: đội trưởng PMP không tự đánh (doi_pmp={'có' if self.doi_pmp else 'không'}, "
                        f"cờ={'bật' if dan and dan.truong_khong_danh else 'tắt'}, "
                        f"đội viên={len(dan.cac_doi_vien) if dan else 0})")
        return co_doi_vien

    def tim_doi_pmp(self):
        """DoiPMP của đội trưởng (nhân vật khác trong auto) đang dẫn mình đi PMP, None nếu không có."""
        doi = self.doi_theo_truong()
        if doi is None:
            return None
        truong = self.tim_luong(doi.truong)
        if truong is not None and truong.doi_pmp is doi:
            return doi
        return None

    def doi_theo_truong(self):
        """
        Đội viên trong nhóm game: luôn trả DoiPMP của đội trưởng (cùng object khi trưởng đã chạy PMP)
        để tự về thành / Di Chuyển / chạy tới trưởng — không chờ đến khi được ghi trong cac_doi_vien.
        """
        try:
            thanh_vien = doc_nhom(self.game.lua)["thanh_vien"]
        except LoiLua:
            return None
        if not thanh_vien or chuan_hoa(thanh_vien[0]) == chuan_hoa(self.ten):
            return None
        if not cai_dat_pmp(cau_hinh.cua_nhan_vat(self.ten))["bat"]:
            return None
        ten_truong = thanh_vien[0]
        truong = self.tim_luong(ten_truong)
        if truong is None:
            return None
        if not cai_dat_pmp(cau_hinh.cua_nhan_vat(truong.ten))["bat"]:
            return None
        if truong.doi_pmp and chuan_hoa(truong.doi_pmp.truong) == chuan_hoa(ten_truong):
            return truong.doi_pmp
        return DoiPMP(ten_truong, {}, None)

    def lap_doi_pmp(self, cai_dat):
        """
        None: đi PMP một mình (không có nhóm trong game); False: là đội viên, chờ đội trưởng dẫn (đội viên không nói
        chuyện được với NPC vào phó bản); DoiPMP: là đội trưởng, dẫn các đội viên trong auto đã bật Auto + Phó bản.
        """
        try:
            thanh_vien = doc_nhom(self.game.lua)["thanh_vien"]
        except LoiLua:
            return False
        if not thanh_vien:
            return None
        if chuan_hoa(thanh_vien[0]) != chuan_hoa(self.ten):
            if self.da_bao_cho_truong != thanh_vien[0]:
                self.da_bao_cho_truong = thanh_vien[0]
                self.in_log(f"{self.ten}: PMP tổ đội — tự về thành và theo đội trưởng {thanh_vien[0]} "
                            f"(không train khi đang đi phó bản)")
            return False
        if self.da_bao_cho_truong != self.ten:
            self.in_log(f"{self.ten}: PMP đi tổ đội, là đội trưởng")
        self.da_bao_cho_truong = self.ten
        return DoiPMP(self.ten, self.chon_doi_vien_pmp(thanh_vien), self.doc_doi_vien_pmp)

    def chon_doi_vien_pmp(self, thanh_vien):
        """{tên: luồng} các đội viên (trừ đội trưởng) đang trong auto và đã bật Auto + Tự đi Phiêu Miễu Phong."""
        cac_doi_vien = {}
        for ten in thanh_vien[1:]:
            luong = self.tim_luong(ten)
            if luong is None:
                continue
            cai_dat_dv = cau_hinh.cua_nhan_vat(luong.ten)
            if cai_dat_dv["bat_auto"] and cai_dat_pmp(cai_dat_dv)["bat"]:
                cac_doi_vien[luong.ten] = luong
        return cac_doi_vien

    def doc_doi_vien_pmp(self):
        """Đọc lại nhóm trong game (đội trưởng gọi trong lúc gom đội), None nếu đọc lỗi."""
        try:
            return self.chon_doi_vien_pmp(doc_nhom(self.game.lua)["thanh_vien"])
        except LoiLua:
            return None

    def theo_doi_pmp(self, doi, tt, cai_dat):
        """
        Đội viên theo đội trưởng (Theo đội) suốt PMP; chỉ tự chạy tới đội trưởng khi đội trưởng đang gom ở Đại Lý.
        Trong Phiêu Miểu Phong / lôi đài: đánh theo vùng trưởng ghi.
        """
        if self.dang_giao_acc_chinh() or self.dang_ac_tac:
            return
        map_dang_o = tt["map"]
        bay_gio = time.time()
        pmp = cai_dat_pmp(cai_dat)
        dem = hom_nay(pmp)
        o_dai_ly = la_dai_ly(map_dang_o)
        o_lac_duong = la_lac_duong(map_dang_o)
        la_doi_vien = chuan_hoa(self.ten) != chuan_hoa(doi.truong)
        try:
            self.dang_theo_doi = self.game.lua.chay(MA_DANG_THEO_DOI) == b"1"
        except LoiLua:
            self.dang_theo_doi = False
        if self.dang_theo_doi:
            self.trieu_tap_den = None
        elif self.trieu_tap_den and time.time() >= self.trieu_tap_den[3]:
            self.trieu_tap_den = None
        if la_doi_vien and pmp["bat"]:
            cap_nhat_trieu_tap_doi_vien(self.game, self.trieu_tap_den, self.pmp_trieu_tap_state)
        if la_dai_ly(map_dang_o) and pmp["bat"]:
            cap_nhat_hoi_mau_dai_ly(self.game, map_dang_o, self.ten, self.in_log, self.hoi_mau_dai_ly_state,
                                    self.nen_dung)
        tu_ld = doi.npc_gom or doi.di_lac_duong
        if la_doi_vien and pmp["bat"] and o_dai_ly and not self.dang_theo_doi and not tu_ld:
            luong_tr = self.tim_luong(doi.truong)
            map_truong_ld = None
            if luong_tr:
                try:
                    tt_tr = luong_tr.game.thong_tin()
                    map_truong_ld = (tt_tr or {}).get("map") or luong_tr.map_hien_tai
                except (LoiLua, OSError, AttributeError):
                    map_truong_ld = luong_tr.map_hien_tai
            if la_lac_duong(map_truong_ld):
                tu_ld = True
        if la_doi_vien and pmp["bat"] and not self.dang_theo_doi and tu_ld:
            cap_nhat_doi_vien_tu_lac_duong(self.game, map_dang_o, pmp, dem, self.pmp_di_ld_state,
                                           self.pmp_ld_chay_npc_state)
        if la_doi_vien and o_lac_duong and pmp["bat"] and not self.dang_theo_doi and doi.npc_gom:
            map_gom, ten_gom, xy_gom = doi.npc_gom
            if la_lac_duong(map_gom):
                cap_nhat_chay_gan_npc_co_dinh(self.game, map_dang_o, ten_gom, xy_gom, self.pmp_ld_chay_npc_state)
        if la_doi_vien and getattr(doi, "cho_ve_sau_boss", None) and not la_dai_ly(map_dang_o):
            if la_lac_duong(map_dang_o):
                doi.cho_ve_sau_boss = None
            elif bay_gio - self.luc_ve_thanh_theo_doi >= GIAY_RETRY_VE_THANH_THEO_DOI:
                self.luc_ve_thanh_theo_doi = bay_gio
                self.in_log(f"{self.ten}: PMP — thử lại về {MAP_DAI_LY} (sau boss)")
                chuan_bi_ve_thanh(self.game, self.in_log, self.ten)
                self.game.lua.chay(ma_dung_ky_nang_theo_dinh_nghia(KY_NANG_VE_THANH))
                return
            else:
                return
        gom_truong = la_doi_vien and doi.gom_truong and not self.dang_theo_doi
        self.trang_thai["mo_ta"] = (f"{MO_TA_PHO_BAN}: chạy tới đội trưởng {doi.truong}" if gom_truong
                                    else f"{MO_TA_PHO_BAN}: theo đội trưởng {doi.truong}")
        if gom_truong and pmp["bat"]:
            cap_nhat_doi_vien_toi_truong(self.game, doi, self.tim_luong(doi.truong), map_dang_o, self.pmp_gom_state)
        if la_doi_vien and doi.di_lac_duong and o_dai_ly and pmp["bat"]:
            self.trang_thai["mo_ta"] = f"{MO_TA_PHO_BAN}: bị bỏ lại, tự Di Chuyển sang {MAP_LAC_DUONG}"
            cap_nhat_di_lac_duong_doi_vien(self.game, map_dang_o, self.pmp_di_ld_state)
        if la_doi_vien and o_lac_duong and pmp["bat"] and not self.dang_theo_doi \
                and dem["het_luot"] and con_sat_tinh(pmp, dem):
            cap_nhat_doi_vien_cho_sat_tinh(self.game, map_dang_o, self.pmp_gom_state)
        het_luot = can_ve_khi_het_luot(pmp, dem, map_dang_o)
        map_truong = None
        luong_tr = None
        if la_doi_vien:
            luong_tr = self.tim_luong(doi.truong)
            if luong_tr:
                try:
                    tt_tr = luong_tr.game.thong_tin()
                    map_truong = (tt_tr or {}).get("map") or luong_tr.map_hien_tai
                except (LoiLua, OSError, AttributeError, IndexError, ValueError):
                    map_truong = luong_tr.map_hien_tai
                # Flag het_luot lưu riêng từng acc; theo trưởng thì chỉ về thành khi TRƯỞNG hết lượt PMP.
                dem_tr = hom_nay(cai_dat_pmp(cau_hinh.cua_nhan_vat(luong_tr.ten)))
                if not dem_tr["het_luot"]:
                    het_luot = False
        can_ve, ly_do_ve = nen_ve_thanh_theo_doi(
            doi, map_dang_o, map_truong, het_luot, la_doi_vien and self.dang_theo_doi)
        if not can_ve or bay_gio - self.luc_ve_thanh_theo_doi < GIAY_RETRY_VE_THANH_THEO_DOI:
            return
        self.luc_ve_thanh_theo_doi = bay_gio
        self.in_log(f"{self.ten}: PMP — tự về {MAP_DAI_LY} ({ly_do_ve})")
        chuan_bi_ve_thanh(self.game, self.in_log, self.ten)
        self.game.lua.chay(ma_dung_ky_nang_theo_dinh_nghia(KY_NANG_VE_THANH))

    # ---------- Ác Tặc ----------

    def chon_doi_vien_ac_tac(self, thanh_vien):
        """{tên: luồng} các đội viên (trừ đội trưởng) đang trong auto (cài Ác Tặc chung trên đội trưởng)."""
        cac_doi_vien = {}
        for ten in thanh_vien[1:]:
            luong = self.tim_luong(ten)
            if luong is None:
                continue
            cai_dat_dv = cau_hinh.cua_nhan_vat(luong.ten)
            if cai_dat_dv["bat_auto"]:
                cac_doi_vien[luong.ten] = luong
        return cac_doi_vien

    def doc_doi_vien_ac_tac(self):
        try:
            return self.chon_doi_vien_ac_tac(doc_nhom(self.game.lua)["thanh_vien"])
        except LoiLua:
            return None

    def ca_doi_trong_pho_ban_ac_tac(self, tt):
        """Cả PT (đọc được map) còn trong ải Tặc Khấu — hết giờ GAuto vẫn chờ xong ải."""
        try:
            game = getattr(self, "game", None)
            thanh_vien = doc_nhom(game.lua)["thanh_vien"] if game else []
        except LoiLua:
            thanh_vien = []

        def map_nv(ten):
            if chuan_hoa(ten) == chuan_hoa(self.ten):
                return tt.get("map")
            luong = self.tim_luong(ten)
            if luong is None:
                return None
            try:
                return luong.game.thong_tin()["map"]
            except (LoiLua, AttributeError, OSError):
                return None

        return ca_doi_trong_pho_ban_ac_tac(tt.get("map"), thanh_vien, map_nv)

    def uu_tien_ac_tac(self, tt, cai_dat):
        """Ưu tiên Ác Tặc hơn PMP / chuyển sinh (kể cả sau hết phút GAuto nếu cả đội còn trong ải)."""
        if self.ca_doi_trong_pho_ban_ac_tac(tt):
            return True
        return self.ac_tac_dang_chen(cai_dat) or self.dang_theo_ac_tac(cai_dat)

    def truong_ac_tac_trong_auto(self):
        """Luồng của đội trưởng (người đầu nhóm trong game) nếu đội trưởng là nhân vật khác trong auto đã bật Ác Tặc."""
        try:
            thanh_vien = doc_nhom(self.game.lua)["thanh_vien"]
        except LoiLua:
            return None, []
        if not thanh_vien or chuan_hoa(thanh_vien[0]) == chuan_hoa(self.ten):
            return None, thanh_vien
        truong = self.tim_luong(thanh_vien[0])
        if truong is None or not truong.ten:
            return None, []
        cai_dat_tr = cau_hinh.cua_nhan_vat(truong.ten)
        if not (cai_dat_tr["bat_auto"] and ac_tac_dang_bat()):
            return None, []
        return truong, thanh_vien

    def xu_ly_ac_tac(self, tt, cai_dat):
        """
        Trong khung Ác Tặc: đội trưởng / đi một mình thì chạy AcTacRunner (chặn tới hết khung / đi hết map); đội viên
        theo đội trưởng trong auto. True nếu lượt này đã dành cho Ác Tặc (không đi PMP / chuyển sinh).
        """
        at = cai_dat_ac_tac()
        if at.get("dung_gauto"):
            return self.xu_ly_gauto_ac_tac(tt, cai_dat, at)
        truong, thanh_vien = self.truong_ac_tac_trong_auto()
        if truong is not None:
            khung = khung_hien_tai(at)
            if khung is not None and truong.ac_tac.khung_xong == khung:
                # Đội trưởng đã đi hết các map khung này: đội viên cũng thôi, quay lại PMP / Sát Tinh.
                self.ac_tac.khung_xong = khung
                self.ket_thuc_ac_tac(tt)
                return False
            self.dang_ac_tac = True
            self.doi_pmp = self.truong_pmp = None
            self.doi_ac_tac = None
            self.truong_ac_tac = truong.doi_ac_tac
            if self.truong_ac_tac is None:
                self.trang_thai["mo_ta"] = f"{MO_TA_AC_TAC}: chờ đội trưởng {truong.ten}"
                return True
            loai, gia_tri = buoc_doi_vien(self.game, self.truong_ac_tac, tt, self.ac_tac_state, at=at)
            if loai == "di":
                self.ac_tac.di_rieng(self.ten, cai_dat, self.trang_thai, self.nen_dung_ac_tac, gia_tri)
            else:
                self.trang_thai["mo_ta"] = f"{MO_TA_AC_TAC}: {gia_tri}"
            return True
        khung = khung_hien_tai(at)
        if khung is not None and not nhan_khung(khung, self.ten):
            self.ac_tac.khung_xong = khung
            self.in_log(f"{self.ten}: {MO_TA_AC_TAC} khung {mo_ta_khung(khung, at)} đã do nhóm "
                        f"{nguoi_nhan_khung(khung)} đi — nhóm này không đi, tiếp tục phó bản")
            self.ket_thuc_ac_tac(tt)
            return False
        self.dang_ac_tac = True
        self.doi_pmp = self.truong_pmp = None
        self.truong_ac_tac = None
        cac_doi_vien = self.chon_doi_vien_ac_tac(thanh_vien) if thanh_vien else {}
        bao_doi = tuple(sorted(cac_doi_vien))
        if cac_doi_vien and self.ac_tac_state.get("bao_doi") != bao_doi:
            self.ac_tac_state["bao_doi"] = bao_doi
            self.in_log(f"{self.ten}: {MO_TA_AC_TAC} đi tổ đội, là đội trưởng ({', '.join(cac_doi_vien)})")
        self.doi_ac_tac = DoiAcTac(self.ten, cac_doi_vien, self.doc_doi_vien_ac_tac)
        if time.time() < self.ac_tac.nghi_den:
            self.trang_thai["mo_ta"] = (f"{MO_TA_AC_TAC}: nghỉ sau lỗi, "
                                        f"thử lại sau {int(self.ac_tac.nghi_den - time.time())} giây")
            return True
        try:
            self.ac_tac.chay(self.ten, cai_dat, self.trang_thai, self.nen_dung_ac_tac, self.dat_vung_pho_ban,
                             self.doi_ac_tac)
        finally:
            self.doi_ac_tac = None
            self.vung_pho_ban = None
        if not self.ac_tac.can_chen(at):
            self.dang_ac_tac = False
        return True

    @staticmethod
    def _map_cua_luong(luong):
        try:
            return (luong.game.thong_tin() or {}).get("map")
        except (LoiLua, AttributeError, OSError):
            return None

    def xu_ly_gauto_ac_tac(self, tt, cai_dat, at):
        """
        AutoHoc đưa đội trưởng tới map Ác Tặc; khi đã tới map thì bật Ác Tặc GAuto chỉ cho đội trưởng (vd. caychay28).
        """
        truong, thanh_vien = self.truong_ac_tac_trong_auto()
        khung = khung_hien_tai(at) or self.ac_tac.gauto_khung
        if khung is None:
            if self.ca_doi_trong_pho_ban_ac_tac(tt):
                self.dang_ac_tac = True
                self.trang_thai["mo_ta"] = (
                    f"{MO_TA_AC_TAC} (GAuto): hết khung giờ, chờ cả đội xong ải [{tt.get('map') or 'Tặc Khấu'}]")
                return True
            return False
        maps = cac_map_da_chon(at)
        map_dich = maps[0] if maps else None
        gauto_dang_chay = bool(self.ac_tac.gauto_het_luc > time.time())
        if not gauto_dang_chay and not la_pho_ban_ac_tac(tt.get("map")) and getattr(self, "game", None) is not None:
            ve_dai_ly_neu_ket_truoc_ac_tac(self.game, tt.get("map"), self.ac_tac_state)

        if truong is not None:
            if truong.ac_tac.khung_xong == khung:
                if self.ca_doi_trong_pho_ban_ac_tac(tt):
                    ten_aoi = tt.get("map") or "Tặc Khấu doanh địa"
                    self.dang_ac_tac = True
                    self.trang_thai["mo_ta"] = f"{MO_TA_AC_TAC} (GAuto): chờ cả đội xong [{ten_aoi}]"
                    return True
                self.ket_thuc_ac_tac(tt)
                return False
            self.dang_ac_tac = True
            self.doi_pmp = self.truong_pmp = None
            self.doi_ac_tac = None
            bo_lai = doi_vien_bi_bo_lai(tt.get("map"), self._map_cua_luong(truong), map_dich, self.ac_tac_state)
            if bo_lai:
                loai, gia_tri = bo_lai
                if loai == "di":
                    self.in_log(f"{self.ten}: {MO_TA_AC_TAC} — bị bỏ lại ở {MAP_DAI_LY}, đội trưởng {truong.ten} "
                                f"đã ở {gia_tri}: tự đi tới")
                    self.ac_tac.di_rieng(self.ten, cai_dat, self.trang_thai, self.nen_dung_ac_tac, gia_tri)
                else:
                    self.trang_thai["mo_ta"] = f"{MO_TA_AC_TAC} (GAuto): {gia_tri}"
                return True
            if truong.ac_tac.gauto_het_luc > time.time():
                con = int(truong.ac_tac.gauto_het_luc - time.time())
                self.trang_thai["mo_ta"] = (f"{MO_TA_AC_TAC} (GAuto): theo đội trưởng, "
                                            f"còn {con // 60}p{con % 60:02d}s")
                return True
            if la_pho_ban_ac_tac(tt.get("map")):
                self.trang_thai["mo_ta"] = f"{MO_TA_AC_TAC} (GAuto): trong [{tt['map']}] cùng {truong.ten}"
                return True
            self.truong_ac_tac = truong.doi_ac_tac
            if self.truong_ac_tac is None:
                self.trang_thai["mo_ta"] = f"{MO_TA_AC_TAC}: chờ đội trưởng {truong.ten} ra map"
                return True
            loai, gia_tri = buoc_doi_vien(self.game, self.truong_ac_tac, tt, self.ac_tac_state, at=at)
            if loai == "di":
                self.ac_tac.di_rieng(self.ten, cai_dat, self.trang_thai, self.nen_dung_ac_tac, gia_tri)
            else:
                self.trang_thai["mo_ta"] = f"{MO_TA_AC_TAC}: {gia_tri}"
            return True

        self.dang_ac_tac = True
        self.doi_pmp = self.truong_pmp = None
        self.truong_ac_tac = None
        if self.ac_tac.khung_xong == khung:
            self.dang_ac_tac = False
            return False
        tr_nhom = self.truong_nhom_xoay_vong()
        if not thanh_vien and not self.ac_tac.gauto_het_luc and tr_nhom \
                and chuan_hoa(tr_nhom) != chuan_hoa(self.ten):
            # Trưởng mời đang online (hoặc không đọc được danh sách luồng): chờ vào PT.
            # Trưởng mời không có trong phiên này: tự ra map, không đứng yên cả khung.
            co_truong, _ = self._co_luong_ten(tr_nhom)
            if co_truong is not False:
                self.trang_thai["mo_ta"] = f"{MO_TA_AC_TAC} (GAuto): chờ vào PT của {tr_nhom}"
                return True
        if not self.ac_tac.gauto_het_luc and not nhan_khung(khung, self.ten):
            nguoi = nguoi_nhan_khung(khung)
            co, luong_nhan = self._co_luong_ten(nguoi)
            cung_phien = co is True and nguoi and chuan_hoa(nguoi) != chuan_hoa(self.ten)
            if cung_phien and not thanh_vien:
                dang_di = luong_nhan is not None and getattr(luong_nhan, "doi_ac_tac", None) is not None
                if not dang_di and tr_nhom and chuan_hoa(tr_nhom) == chuan_hoa(self.ten) \
                        and gianh_khung(khung, self.ten, nguoi):
                    pass  # Đồng đội nhận nhầm lúc chưa có PT: trưởng mời giành lại rồi ra map.
                else:
                    self.trang_thai["mo_ta"] = f"{MO_TA_AC_TAC}: {nguoi} đang đưa đội ra map, chờ vào nhóm"
                    return True
            else:
                self.ac_tac.khung_xong = khung
                self.dang_ac_tac = False
                self.in_log(f"{self.ten}: {MO_TA_AC_TAC} khung {mo_ta_khung(khung, at)} đã do nhóm "
                            f"{nguoi} đi — nhóm này không đi, tiếp tục phó bản")
                return False

        if self.ac_tac.gauto_het_luc and time.time() >= self.ac_tac.gauto_het_luc:
            if self.ca_doi_trong_pho_ban_ac_tac(tt):
                ten_aoi = tt.get("map") or "Tặc Khấu doanh địa"
                self.trang_thai["mo_ta"] = f"{MO_TA_AC_TAC} (GAuto): hết giờ khung, chờ cả đội xong [{ten_aoi}]"
                return True
            self.tat_gauto_ac_tac(at, khung)
            return False

        if not gauto_dang_chay:
            if la_pho_ban_ac_tac(tt.get("map")):
                # GAuto (bật tay hoặc đã bật) đã khiêu chiến, cả đội đang trong phó bản: không kéo về Đại Lý.
                self.doi_ac_tac = None
                self.trang_thai["mo_ta"] = f"{MO_TA_AC_TAC} (GAuto): đang đánh trong [{tt['map']}]"
                return True
            map_hien = ten_map_chuan(tt.get("map") or "")
            chua_toi_map = not map_dich or not map_hien or not cung_ten_map(map_hien, map_dich)
            if chua_toi_map:
                if self.doi_ac_tac is None:
                    cac_doi_vien = self.chon_doi_vien_ac_tac(thanh_vien) if thanh_vien else {}
                    bao_doi = tuple(sorted(cac_doi_vien))
                    if cac_doi_vien and self.ac_tac_state.get("bao_doi") != bao_doi:
                        self.ac_tac_state["bao_doi"] = bao_doi
                        self.in_log(f"{self.ten}: {MO_TA_AC_TAC} đi tổ đội tới map GAuto ({', '.join(cac_doi_vien)})")
                    self.doi_ac_tac = DoiAcTac(self.ten, cac_doi_vien, self.doc_doi_vien_ac_tac)
                self.trang_thai["mo_ta"] = f"{MO_TA_AC_TAC}: AutoHoc đi tới {map_dich or 'map'}"
                self.ac_tac.di_den_map_gauto(self.ten, cai_dat, self.trang_thai, self.nen_dung_ac_tac,
                                             map_dich, self.doi_ac_tac)
                return True
            self.doi_ac_tac = None
            if self.ac_tac.gauto_khung != khung:
                try:
                    hwnd_ql = gauto_ac_tac.tim_cua_so_quan_ly(at["duong_dan_gauto"])
                    tieu_de_ql = gauto_ac_tac.tom_tat_cua_so(hwnd_ql)
                    chi_so = gauto_ac_tac.tim_chi_so_dong_theo_ten(hwnd_ql, self.ten, self.ac_tac.gauto_dong_cache)
                    gauto_ac_tac.dat_cai_dat_ac_tac(
                        hwnd_ql, at, self.ten, chi_so, self.ac_tac.gauto_dong_cache, ten_map=map_dich,
                        in_log=lambda chu: self.in_log(f"{self.ten}: GAuto Ác Tặc: {chu}"))
                    self.ac_tac.gauto_khung = khung
                    self.ac_tac.khung = khung
                    self.ac_tac.gauto_chi_so = chi_so
                    self.ac_tac.gauto_het_luc = luc_het_khung(khung, at)
                    self.ac_tac.gauto_loi_cuoi = None
                    self.in_log(f"{self.ten}: {MO_TA_AC_TAC} — đã tới {map_dich}, bật GAuto tới "
                                f"{datetime.fromtimestamp(self.ac_tac.gauto_het_luc):%H:%M} (cửa sổ «{tieu_de_ql}»)")
                except gauto_ac_tac.LoiGautoAcTac as loi:
                    if getattr(loi, "da_thao_tac", False):
                        # Đã bấm vào GAuto: không làm lại cả chuỗi (bật / tắt nhiều lần); vẫn đếm giờ để tắt 1 lần.
                        self.ac_tac.gauto_khung = khung
                        self.ac_tac.khung = khung
                        self.ac_tac.gauto_chi_so = chi_so
                        self.ac_tac.gauto_het_luc = luc_het_khung(khung, at)
                        self.ac_tac.gauto_loi_cuoi = None
                        self.in_log(f"{self.ten}: GAuto Ác Tặc: {loi} — không thử lại khung này, kiểm tra GAuto "
                                    f"(vẫn tự tắt lúc {datetime.fromtimestamp(self.ac_tac.gauto_het_luc):%H:%M})")
                        return True
                    self._log_loi_gauto(loi)
                    self.trang_thai["mo_ta"] = f"{MO_TA_AC_TAC} (GAuto): {loi}"
                    return True

        if gauto_dang_chay and la_pho_ban_ac_tac(tt.get("map")):
            self._giu_auto_gauto_trong_pho_ban(at)
        con = max(0, int(self.ac_tac.gauto_het_luc - time.time()))
        self.trang_thai["mo_ta"] = f"{MO_TA_AC_TAC} (GAuto): đang chạy trên {map_dich or 'map'}, còn {con // 60}p{con % 60:02d}s"
        return True

    def _giu_auto_gauto_trong_pho_ban(self, at):
        """Vào Tặc Khấu thì GAuto hay bỏ ô auto. Tích lại nếu đang tắt; đang bật thì không bấm."""
        if self.ac_tac_state.get("lan_giu_gauto", 0) >= 3:
            return
        bay_gio = time.time()
        if bay_gio - self.ac_tac_state.get("luc_giu_gauto", 0) < 5:
            return
        self.ac_tac_state["luc_giu_gauto"] = bay_gio
        try:
            hwnd_ql = gauto_ac_tac.tim_cua_so_quan_ly(at["duong_dan_gauto"])
            if not gauto_ac_tac.bat_lai_auto_neu_tat(hwnd_ql, self.ten):
                return
            self.ac_tac_state["lan_giu_gauto"] = self.ac_tac_state.get("lan_giu_gauto", 0) + 1
            self.in_log(f"{self.ten}: GAuto Ác Tặc: vào phó bản làm tắt auto, tích lại ô đầu dòng «{self.ten}»")
        except gauto_ac_tac.LoiGautoAcTac as loi:
            self._log_loi_gauto(f"không tích lại auto được ({loi})")

    def _log_loi_gauto(self, loi):
        """Cùng một lỗi GAuto chỉ ghi lại mỗi phút, để khung 20 phút không im lặng khi cửa sổ game vẫn đè."""
        chu = str(loi)
        bay_gio = time.time()
        if chu != self.ac_tac.gauto_loi_cuoi or bay_gio - getattr(self.ac_tac, "luc_log_gauto_loi", 0) >= 60:
            self.in_log(f"{self.ten}: GAuto Ác Tặc: {chu}")
            self.ac_tac.luc_log_gauto_loi = bay_gio
        self.ac_tac.gauto_loi_cuoi = chu

    def tat_gauto_ac_tac(self, at, khung=None):
        """Hết giờ khung: bỏ tích Ác Tặc (và ô đầu dòng) của đội trưởng trên GAuto đúng một lần."""
        khung = khung or self.ac_tac.gauto_khung
        try:
            hwnd_ql = gauto_ac_tac.tim_cua_so_quan_ly(at["duong_dan_gauto"])
            gauto_ac_tac.tat_ac_tac(hwnd_ql, self.ten, self.ac_tac.gauto_chi_so, self.ac_tac.gauto_dong_cache,
                                    in_log=lambda chu: self.in_log(f"{self.ten}: GAuto Ác Tặc: {chu}"))
        except gauto_ac_tac.LoiGautoAcTac as loi:
            self.in_log(f"{self.ten}: GAuto Ác Tặc: không bỏ tích được Ác Tặc trên GAuto ({loi}) — bỏ tích tay")
        if khung is not None:
            self.ac_tac.khung_xong = khung
            if self.ac_tac.gauto_het_luc:
                self.ac_tac.dem_xong_khung(self.ten, khung)
        self.ac_tac.gauto_khung = None
        self.ac_tac.gauto_het_luc = 0.0
        self.ac_tac.gauto_chi_so = None
        self.dang_ac_tac = False
        self.in_log(f"{self.ten}: {MO_TA_AC_TAC} — hết khung "
                    f"{mo_ta_khung(khung, at) if khung else ''}, tắt Ác Tặc GAuto")

    def ket_thuc_ac_tac(self, tt):
        """Ra khỏi khung Ác Tặc: thôi chế độ Ác Tặc; còn đứng ở map Ác Tặc (đội viên) thì về Đại Lý."""
        at = cai_dat_ac_tac()
        if self.ac_tac.gauto_het_luc and time.time() >= self.ac_tac.gauto_het_luc:
            if self.ca_doi_trong_pho_ban_ac_tac(tt):
                self.dang_ac_tac = True
                return
            self.tat_gauto_ac_tac(at)
            self.dang_ac_tac = True
        if not self.dang_ac_tac:
            return
        if ac_tac_dang_bat(at) and self.ac_tac.can_chen(at):
            self.dang_ac_tac = False
            self.doi_ac_tac = self.truong_ac_tac = None
            self.ac_tac_state = {}
            return
        if ve_thanh_neu_o_map_ac_tac(self.game, tt, self.ac_tac_state, self.in_log, self.ten):
            return
        self.dang_ac_tac = False
        self.doi_ac_tac = self.truong_ac_tac = None
        self.ac_tac_state = {}

    def xu_ly_rac(self, chi_xem):
        self.luc_vut_rac = time.time()
        chung = cau_hinh.chung()
        sao_toi_thieu = chung["so_sao_toi_thieu"] if chung["vut_trang_bi_duoi_sao"] else 0
        try:
            rac = vut_rac(self.game.lua, self.ten, self.in_log, chi_xem, self.dung.is_set, sao_toi_thieu)
        except LoiVutRac as loi:
            if str(loi) != self.loi_rac_cuoi:
                self.in_log(f"{self.ten}: không vứt rác được: {loi}")
            self.loi_rac_cuoi = str(loi)
            return
        self.loi_rac_cuoi = None
        if chi_xem:
            self.in_log(f"{self.ten}: {len(rac)} món rác"
                        + (": " + ", ".join(f"{ten_mon} (ô {o + 1}, {ly_do})" for o, ten_mon, ly_do in rac)
                           if rac else ""))

    def nhap_ma_tao_nhan_vat(self):
        lua = self.game.lua
        if self.dang_tu_dang_nhap(lua.pid) or not dang_hoi_ma_kiem_tra(lua):
            return
        self.trang_thai["mo_ta"] = "Đang nhập mã kiểm tra tạo nhân vật"
        ten = f"Game {lua.pid}"
        try:
            giai_ma_kiem_tra(lua, lambda chu: self.in_log(f"{ten}: {chu}"), self.dung.is_set)
            self.loi_ma_cuoi = None
        except (LoiGiaiCaptcha, OSError, pywintypes.error) as loi:
            if str(loi) != self.loi_ma_cuoi:
                self.in_log(f"{ten}: không tự nhập được mã kiểm tra tạo nhân vật: {loi}")
            self.loi_ma_cuoi = str(loi)
        self.trang_thai["mo_ta"] = "Chờ nhân vật vào game"

    def chay_lai(self):
        self.trang_thai["so_lan_that_bai"] = 0
        self.trang_thai["viec_da_in"] = None
        self.trang_thai["mo_ta"] = ""

    def game_da_khoi_dong_xong(self, chung):
        """
        Nạp DLL lúc game đang khởi động (đang tải giao diện) làm game văng, nên chỉ nạp khi
        DLL đã có sẵn (vd. game do auto tự mở và đăng nhập), ChickenAuto đã nhận nhân vật
        (tiêu đề có level), hoặc game đã mở đủ lâu.
        """
        if ten_trong_tieu_de(self.hwnd):
            return True
        try:
            if da_nap_dll(self.game.lua.pid):
                return True
        except OSError:
            pass
        tuoi = time.time() - psutil.Process(self.game.lua.pid).create_time()
        return tuoi >= chung["giay_cho_game_khoi_dong"]

    def vong_tu_duyet(self):
        """Xem popup mỗi giây ở luồng phụ, không phải chờ vòng auto chính (có thể đang chờ dịch chuyển)."""
        tu_duyet = TuDuyet(self.game.lua, lambda chu: self.in_log(f"{self.ten or f'Game {self.game.lua.pid}'}: {chu}"))
        mat_ket_noi = XuLyMatKetNoi(self.game.lua,
                                    lambda chu: self.in_log(f"{self.ten or f'Game {self.game.lua.pid}'}: {chu}"))
        loi_cuoi = loi_mat_ket_noi_cuoi = None
        luc_xem_mat_ket_noi = luc_xem_tang_cap = 0.0
        cap_da_bam = None
        while not self.dung.is_set() and win32gui.IsWindow(self.hwnd):
            chung = cau_hinh.chung()
            if self.da_noi and self.ten and self.dang_trong_game \
                    and time.time() - luc_xem_tang_cap >= GIAY_GIUA_MOI_LAN_TANG_CAP \
                    and cai_dat_chien_dau(cau_hinh.cua_nhan_vat(self.ten))["tu_tang_cap"]:
                luc_xem_tang_cap = time.time()
                try:
                    cap = thu_tang_cap(self.game.lua)
                    if cap is not None and cap != cap_da_bam:
                        self.in_log(f"{self.ten}: đủ kinh nghiệm, tự tăng cấp {cap} -> {cap + 1}")
                    cap_da_bam = cap if cap is not None else cap_da_bam
                except LoiLua:
                    pass
            if self.da_noi and time.time() - luc_xem_mat_ket_noi >= GIAY_GIUA_MOI_LAN_XEM_MAT_KET_NOI \
                    and not self.dang_tu_dang_nhap(self.game.lua.pid):
                luc_xem_mat_ket_noi = time.time()
                try:
                    mat_ket_noi.kiem_tra(chung["tu_thoat_khi_mat_ket_noi"])
                    loi_mat_ket_noi_cuoi = None
                except LoiLua as loi:
                    if str(loi).startswith((THONG_BAO_LOI[2], THONG_BAO_LOI[3])) and str(loi) != loi_mat_ket_noi_cuoi:
                        self.in_log(f"{self.ten or f'Game {self.game.lua.pid}'}: không xem được hộp mất kết nối: {loi}")
                    loi_mat_ket_noi_cuoi = str(loi)
            if self.da_noi and chung["tu_duyet_popup"]:
                try:
                    tu_duyet.kiem_tra(chung["tu_nhan_ty_thi"])
                    loi_cuoi = None
                except (LoiLua, LoiTuDuyet) as loi:
                    # Game đang loading thì không phản hồi, lỗi đó vòng auto chính đã báo.
                    nen_bao = isinstance(loi, LoiTuDuyet) or str(loi).startswith((THONG_BAO_LOI[2], THONG_BAO_LOI[3]))
                    if nen_bao and str(loi) != loi_cuoi:
                        self.in_log(f"{self.ten or f'Game {self.game.lua.pid}'}: không tự duyệt được: {loi}")
                    loi_cuoi = str(loi)
            self.dung.wait(GIAY_GIUA_MOI_LAN_XEM_POPUP)

    def can_chat_the_gioi(self, chung):
        if not (chung["chat_the_gioi"] and chung["noi_dung_chat_the_gioi"].strip()
                and self.ten and self.dang_trong_game):
            return False
        chon = chung["nhan_vat_chat_the_gioi"]
        if chon:
            return chuan_hoa(chon) == chuan_hoa(self.ten)
        return cau_hinh.cua_nhan_vat(self.ten)["bat_auto"]

    def vong_chat_the_gioi(self):
        """Chat kênh Thế giới ở luồng phụ, đúng chu kỳ dù vòng auto chính đang bận đi phó bản / dịch chuyển."""
        loi_cuoi = None
        while not self.dung.is_set() and win32gui.IsWindow(self.hwnd):
            chung = cau_hinh.chung()
            if self.can_chat_the_gioi(chung) \
                    and time.time() - self.luc_chat_the_gioi >= max(chung["giay_chat_the_gioi"], GIAY_CHAT_TOI_THIEU):
                noi_dung = chung["noi_dung_chat_the_gioi"].strip()
                try:
                    gui_the_gioi(self.game.lua, noi_dung)
                    self.luc_chat_the_gioi = time.time()
                    loi_cuoi = None
                    self.in_log(f"{self.ten}: chat Thế giới: {noi_dung}")
                except (LoiLua, LoiChat) as loi:
                    if str(loi) != loi_cuoi:
                        self.in_log(f"{self.ten}: không chat Thế giới được: {loi}")
                    loi_cuoi = str(loi)
            self.dung.wait(1)

    def vong_chien_dau(self):
        """Tự đánh ở luồng phụ, mỗi lượt vài phần mười giây, không phải chờ vòng auto chính."""
        chien_dau = ChienDau(self.game.lua, lambda chu: self.in_log(f"{self.ten}: {chu}"))
        tran_thu = TuXuatChien(self.game.lua, lambda chu: self.in_log(f"{self.ten}: {chu}"))
        nhat_do = NhatDo(self.game.lua, lambda chu: self.in_log(f"{self.ten}: {chu}"))
        loi_cuoi = None
        while not self.dung.is_set() and win32gui.IsWindow(self.hwnd):
            try:
                if time.time() < self.duoc_theo_den and self.da_noi and self.dang_trong_game:
                    self.muc_tieu_key = (chien_dau.doc_muc_tieu_dang_chon(), self.map_hien_tai, time.time())
            except (LoiLua, LoiChienDau):
                self.muc_tieu_key = None
            try:
                if time.time() < self.duoc_hoi_nguoi_den and self.da_noi and self.dang_trong_game:
                    self.muc_tieu_nguoi = (chien_dau.doc_nguoi_dang_chon(), self.map_hien_tai, time.time())
            except (LoiLua, LoiChienDau):
                self.muc_tieu_nguoi = None
            cai_dat_nv = cau_hinh.cua_nhan_vat(self.ten) if self.ten else None
            cai_dat = cai_dat_chien_dau(cai_dat_nv) if cai_dat_nv else None
            vung = self.vung_danh_pho_ban()
            self._cap_nhat_danh_npc_do_sat_tinh(chien_dau)
            if self.danh_npc_do_sat_tinh and self._npc_do_vung:
                vung = self._npc_do_vung
            doi_pmp = self.doi_pmp or self.truong_pmp
            doi_at = (self.doi_ac_tac or self.truong_ac_tac) if self.dang_ac_tac else None
            if cai_dat and vung:
                cai_dat = dict(cai_dat, bat=True, quanh_diem=True, ban_kinh=vung[2], lua_quai=False,
                               danh_theo_key=False, uu_tien_nguoi_choi=False,
                               diem={"map": self.map_hien_tai, "x": vung[0], "y": vung[1]})
                chien_dau.khong_bo_qua_ten = True
                if doi_at is not None:
                    # Chưa có tên Ác Tặc (vùng vừa xóa) thì không đánh con nào, kẻo đánh quái thường quanh điểm.
                    chien_dau.chi_danh_ten = tuple(doi_at.quai_danh) or ("",)
                else:
                    chien_dau.chi_danh_ten = tuple(doi_pmp.quai_danh) if doi_pmp else ()
                chien_dau.ten_bo_qua.clear()
                chien_dau.lan_hong_theo_ten.clear()
            else:
                chien_dau.khong_bo_qua_ten = False
                chien_dau.chi_danh_ten = ()
            if self.danh_npc_do_sat_tinh:
                # Sát Tinh không có danh sách tên cố định. NPC cửa không được chọn.
                chien_dau.chi_danh_ten = ()
                chien_dau.ten_khong_danh = ("khô vinh",)
                chien_dau.khong_bo_qua_ten = True
            else:
                chien_dau.ten_khong_danh = ()
            try:
                mo_ta = None
                if self.can_an_don(cai_dat_nv, cai_dat):
                    mo_ta = chien_dau.an_don(cai_dat)
                if not mo_ta and self.can_buff_mau(cai_dat_nv, cai_dat):
                    dong_minh = {chuan_hoa(ten) for ten in cau_hinh.chung()["dong_minh"]}
                    mo_ta = chien_dau.buff_mau(cai_dat, self.doc_lai_nhom() | dong_minh)
                if not mo_ta and self.can_xuat_chien_tran_thu(cai_dat_nv, cai_dat):
                    mo_ta = tran_thu.buoc(cai_dat["hoan_hi_toi_thieu"])
            except (LoiLua, LoiChienDau):
                mo_ta = None
            if mo_ta:
                self.mo_ta_chien_dau = mo_ta
                self.dung.wait(GIAY_GIUA_MOI_LUOT_DANH)
                continue
            ten_acc_chinh_giao = (cai_dat_giao_acc_chinh().get("nhan_vat") or "").strip()
            dung_danh_giao = self.dang_giao_acc_chinh() and self.ten \
                and chuan_hoa(self.ten) == chuan_hoa(ten_acc_chinh_giao)
            if la_map_boss(self.map_hien_tai):
                # Map boss: đứng yên, không đánh quái và không đánh trả người đang PK.
                chien_dau.bo_muc_tieu()
                self.mo_ta_chien_dau = ""
                self.ke_danh = None
                self.dung.wait(GIAY_GIUA_MOI_LUOT_DANH)
                continue
            if not (cai_dat and cai_dat_nv["bat_auto"] and cai_dat["bat"] and self.da_noi and self.dang_trong_game) \
                    or (self.trang_thai.get("mo_ta") or "").startswith(MO_TA_TAM_DUNG_DANH) \
                    or self.tam_dung_vi_pho_ban() or dung_danh_giao:
                chien_dau.bo_muc_tieu()
                self.mo_ta_chien_dau = ""
                try:
                    if self.da_noi and self.dang_trong_game:
                        chien_dau.cap_nhat_bi_danh()
                        self.bao_ke_danh(chien_dau)
                    else:
                        self.ke_danh = None
                except LoiChienDau:
                    self.ke_danh = None
                self.dung.wait(GIAY_GIUA_MOI_LUOT_DANH)
                continue
            if self.truong_pmp_phai_dung(cai_dat_nv):
                chien_dau.bo_muc_tieu()
                self.mo_ta_chien_dau = ""
                self.dung.wait(GIAY_GIUA_MOI_LUOT_DANH)
                continue
            try:
                mo_ta = None
                if cai_dat["nhat_do"]:
                    diem = cai_dat["diem"]
                    tam = (diem["x"], diem["y"]) if cai_dat["quanh_diem"] and diem["map"] == self.map_hien_tai \
                        else None
                    mo_ta = nhat_do.buoc(chien_dau.bo_nho_game(), tam, cai_dat["ban_kinh"])
                else:
                    nhat_do.bo_tui()
                if mo_ta:
                    chien_dau.bo_muc_tieu()
                    self.mo_ta_chien_dau = mo_ta
                    self.dung.wait(GIAY_GIUA_MOI_LUOT_DANH)
                    continue
                theo_key, muc_tieu_key = self.tin_cua_key(cai_dat)
                pk = self.tin_pk() if cai_dat["uu_tien_nguoi_choi"] else None
                self.mo_ta_chien_dau = chien_dau.buoc(cai_dat, self.map_hien_tai, theo_key, muc_tieu_key, pk)
                self.bao_ke_danh(chien_dau)
                loi_cuoi = None
            except (LoiLua, LoiChienDau) as loi:
                self.mo_ta_chien_dau = ""
                # Game đang loading thì không phản hồi, lỗi đó vòng auto chính đã báo.
                nen_bao = isinstance(loi, LoiChienDau) or str(loi).startswith((THONG_BAO_LOI[2], THONG_BAO_LOI[3]))
                if nen_bao and str(loi) != loi_cuoi:
                    self.in_log(f"{self.ten}: không tự đánh được: {loi}")
                loi_cuoi = str(loi)
            self.dung.wait(GIAY_GIUA_MOI_LUOT_DANH)
        chien_dau.dong()

    def vong_auto_click(self):
        """Bấm các ô F1-F10 đã tích ở tab Tiện ích, luồng riêng để bấm đều tay, không chờ vòng auto chính."""
        loi_cuoi = None
        while not self.dung.is_set() and win32gui.IsWindow(self.hwnd):
            cai_dat_nv = cau_hinh.cua_nhan_vat(self.ten) if self.ten else None
            cai_dat = auto_click.cai_dat_auto_click(cai_dat_nv) if cai_dat_nv else None
            if not (cai_dat and cai_dat_nv["bat_auto"] and cai_dat["bat"] and cai_dat["cac_phim"]
                    and self.da_noi and self.dang_trong_game) \
                    or (self.trang_thai.get("mo_ta") or "").startswith(MO_TA_TAM_DUNG_DANH) \
                    or self.tam_dung_vi_pho_ban() or la_map_boss(self.map_hien_tai):
                self.mo_ta_auto_click = ""
                self.dung.wait(GIAY_GIUA_MOI_LUOT_DANH)
                continue
            try:
                self.game.lua.chay(auto_click.ma_bam_phim(cai_dat["cac_phim"]))
                self.mo_ta_auto_click = auto_click.mo_ta(cai_dat)
                loi_cuoi = None
            except LoiLua as loi:
                self.mo_ta_auto_click = ""
                # Game đang loading thì không phản hồi, lỗi đó vòng auto chính đã báo.
                if str(loi).startswith((THONG_BAO_LOI[2], THONG_BAO_LOI[3])) and str(loi) != loi_cuoi:
                    self.in_log(f"{self.ten}: không auto click được: {loi}")
                loi_cuoi = str(loi)
            self.dung.wait(cai_dat["giay"])

    def tim_luong(self, ten):
        khoa = chuan_hoa(ten)
        return next((luong for luong in self.lay_cac_luong() if luong.ten and chuan_hoa(luong.ten) == khoa), None)

    def _co_luong_ten(self, ten):
        """(đang online, luồng). None ở vế đầu nếu luồng giả không có danh sách (giữ hành vi cũ)."""
        if not ten:
            return False, None
        try:
            luong = self.tim_luong(ten)
        except AttributeError:
            return None, None
        return luong is not None, luong

    def bao_ke_danh(self, chien_dau):
        ke_danh = chien_dau.ke_danh_gan_day()
        self.ke_danh = None if ke_danh is None else (ke_danh, self.map_hien_tai, time.time())

    def doc_lai_nhom(self):
        """Tên (chuẩn hóa) người cùng nhóm trong game, đọc lại mỗi GIAY_DOC_LAI_NHOM_KHI_PK giây."""
        bay_gio = time.time()
        if bay_gio - self.luc_doc_nhom >= GIAY_DOC_LAI_NHOM_KHI_PK:
            self.luc_doc_nhom = bay_gio
            try:
                self.thanh_vien_nhom = doc_nhom(self.game.lua)["thanh_vien"]
            except LoiLua:
                pass
        return {chuan_hoa(ten) for ten in self.thanh_vien_nhom}

    def map_bi_cam_ve_tri_lieu(self, ten_map):
        """Đã ở Đại Lý, hoặc đang trong ải — không bấm Về thành giữa Lôi đài / PMP / Tặc Khấu."""
        return la_dai_ly(ten_map) or la_map_trong_pho_ban(ten_map) or la_pho_ban_ac_tac(ten_map)

    def xu_ly_ve_tri_lieu(self, tt, cai_dat):
        """
        Máu dưới 20% (tab Chiến đấu, mặc định bật): về Đại Lý rồi NPC Trị Liệu hồi. True nếu lượt này đang về thành
        (tạm ngừng đánh / PMP). Đội viên theo trưởng, Ác Tặc, trong ải thì không về.
        """
        if not nen_ve_tri_lieu(cai_dat, tt, self.map_bi_cam_ve_tri_lieu,
                               dang_theo_doi=self.truong_pmp is not None,
                               dang_ac_tac=self.dang_ac_tac):
            return False
        bay_gio = time.time()
        self.trang_thai["mo_ta"] = (f"Dịch chuyển: máu dưới {PHAN_TRAM_VE_TRI_LIEU}%, "
                                    f"về {MAP_DAI_LY} trị liệu")
        if bay_gio - self.luc_ve_tri_lieu < GIAY_RETRY_VE_THANH_THEO_DOI:
            return True
        self.luc_ve_tri_lieu = bay_gio
        hp, hp_max = tt.get("hp") or 0, tt.get("hp_toi_da") or 0
        if bay_gio - self.luc_log_ve_tri_lieu >= 60:
            self.luc_log_ve_tri_lieu = bay_gio
            self.in_log(f"{self.ten}: máu {hp}/{hp_max} dưới {PHAN_TRAM_VE_TRI_LIEU}%, "
                        f"về {MAP_DAI_LY} trị liệu")
        try:
            chuan_bi_ve_thanh(self.game, self.in_log, self.ten)
            if not self.game.lua.chay(ma_dung_ky_nang_theo_dinh_nghia(KY_NANG_VE_THANH)):
                self.in_log(f"{self.ten}: không có kỹ năng Quay về Đại Lý thành (trị liệu)")
        except LoiLua as loi:
            if str(loi) != getattr(self, "_loi_ve_tri_lieu", None):
                self.in_log(f"{self.ten}: không về {MAP_DAI_LY} trị liệu được: {loi}")
            self._loi_ve_tri_lieu = str(loi)
        return True

    def can_an_don(self, cai_dat_nv, cai_dat):
        """Bật "Ẩn độn khi bị PK" (tab Chiến đấu), đang ở trong game và không dịch chuyển / chuyển sinh."""
        return bool(cai_dat and cai_dat_nv["bat_auto"] and cai_dat["an_don"] and self.da_noi and self.dang_trong_game) \
            and not (self.trang_thai.get("mo_ta") or "").startswith(MO_TA_TAM_DUNG_DANH)

    def can_buff_mau(self, cai_dat_nv, cai_dat):
        """Nga My bật Buff máu (tab Chiến đấu), đang ở trong game và không dịch chuyển / chuyển sinh / đi phó bản."""
        return bool(cai_dat and cai_dat_nv["bat_auto"] and cai_dat["buff_mau"]
                    and self.mon_phai == MON_PHAI_NGA_MY and self.da_noi and self.dang_trong_game) \
            and not (self.trang_thai.get("mo_ta") or "").startswith(MO_TA_TAM_DUNG_DANH) \
            and not self.tam_dung_vi_pho_ban()

    def can_xuat_chien_tran_thu(self, cai_dat_nv, cai_dat):
        """Bật "Tự xuất chiến trân thú" (tab Chiến đấu), đang ở trong game và không dịch chuyển / chuyển sinh /
        đi phó bản."""
        return bool(cai_dat and cai_dat_nv["bat_auto"] and cai_dat["xuat_chien_tran_thu"]
                    and self.da_noi and self.dang_trong_game) \
            and not (self.trang_thai.get("mo_ta") or "").startswith(MO_TA_TAM_DUNG_DANH) \
            and not self.tam_dung_vi_pho_ban()

    def tin_pk(self):
        """
        {"ban_be": tên (chuẩn hóa) mọi nhân vật trong auto, người cùng nhóm, danh sách mời ở tab Nhóm và danh sách
         đồng minh ở tab Chiến đấu - không đánh,
         "ke_danh_nhom": id server kẻ đang đánh người cùng nhóm (nhân vật trong auto, cùng map), mới nhất trước,
         "muc_tieu_truong": id server người chơi trưởng nhóm (nhân vật trong auto, cùng map) đang chọn, hoặc None}.
        """
        bay_gio = time.time()
        trong_nhom = self.doc_lai_nhom()
        cac_luong = self.lay_cac_luong()
        ke_danh_nhom = sorted(
            ((luong.ke_danh[2], luong.ke_danh[0]) for luong in cac_luong
             if luong is not self and luong.ten and chuan_hoa(luong.ten) in trong_nhom and luong.ke_danh
             and luong.ke_danh[1] == self.map_hien_tai and bay_gio - luong.ke_danh[2] <= GIAY_TIN_KEY_CON_DUNG),
            reverse=True)
        muc_tieu_truong = None
        truong = self.tim_luong(self.thanh_vien_nhom[0]) if len(self.thanh_vien_nhom) > 1 else None
        if truong is not None and truong is not self:
            truong.duoc_hoi_nguoi_den = bay_gio + GIAY_KEY_DOC_MUC_TIEU
            tin = truong.muc_tieu_nguoi
            if tin and tin[1] == self.map_hien_tai and bay_gio - tin[2] <= GIAY_TIN_KEY_CON_DUNG:
                muc_tieu_truong = tin[0]
        chung = cau_hinh.chung()
        return {"ban_be": trong_nhom | {chuan_hoa(luong.ten) for luong in cac_luong if luong.ten}
                | {chuan_hoa(ten) for ten in chung["danh_sach_moi"] + chung["dong_minh"]},
                "ke_danh_nhom": [ma_id for _, ma_id in ke_danh_nhom],
                "muc_tieu_truong": muc_tieu_truong}

    def tin_cua_key(self, cai_dat):
        """
        (True, id server quái Key đang chọn hoặc None) nếu đang đánh theo Key; (False, None) nếu không bật, Key là
        chính mình, Key không có trong auto / chưa vào game / khác map - khi đó tự đánh như bình thường.
        """
        if not cai_dat["danh_theo_key"]:
            return False, None
        ten_key = cai_dat["ten_key"] or cau_hinh.chung()["truong_nhom"]
        key = self.tim_luong(ten_key) if ten_key else None
        if key is None or key is self:
            return False, None
        key.duoc_theo_den = time.time() + GIAY_KEY_DOC_MUC_TIEU
        tin = key.muc_tieu_key
        if tin is None or tin[1] != self.map_hien_tai or time.time() - tin[2] > GIAY_TIN_KEY_CON_DUNG:
            return False, None
        return True, tin[0]

    def _lam_moi_hwnd_neu_can(self):
        if win32gui.IsWindow(self.hwnd):
            return True
        if not self.da_noi or not self.game:
            return False
        try:
            pid = self.game.lua.pid
        except (LoiLua, OSError, AttributeError):
            return False
        if not pid or not con_chay(pid):
            return False
        hwnd = tim_hwnd_chinh_game_pid(pid)
        if not hwnd or not win32gui.IsWindow(hwnd):
            return False
        self.hwnd = hwnd
        try:
            self.game = Game(self.hwnd)
        except LoiLua:
            return False
        return True

    def vong_an_nguoi(self):
        from an_nguoi_choi import vong_an_nguoi_choi
        vong_an_nguoi_choi(self)

    def run(self):
        threading.Thread(target=self.vong_an_nguoi, daemon=True).start()
        threading.Thread(target=self.vong_tu_duyet, daemon=True).start()
        threading.Thread(target=self.vong_chien_dau, daemon=True).start()
        threading.Thread(target=self.vong_auto_click, daemon=True).start()
        threading.Thread(target=self.vong_chat_the_gioi, daemon=True).start()
        map_truoc = None
        while not self.dung.is_set():
            if not win32gui.IsWindow(self.hwnd) and not self._lam_moi_hwnd_neu_can():
                break
            chung = cau_hinh.chung()
            try:
                if not self.da_noi:
                    if not self.game_da_khoi_dong_xong(chung):
                        self.trang_thai["mo_ta"] = "Chờ game khởi động xong"
                        self.dung.wait(chung["giay_giua_moi_lan_kiem_tra"])
                        continue
                    self.da_noi = True

                tt = self.game.thong_tin()
                self.dang_trong_game = tt is not None
                if tt is None:
                    self.trang_thai["mo_ta"] = "Chờ nhân vật vào game"
                    self.hang_doi.put(("chua_vao_game", self.hwnd))
                    if chung["tu_nhap_ma_tao_nhan_vat"]:
                        self.nhap_ma_tao_nhan_vat()
                    self.dung.wait(chung["giay_giua_moi_lan_kiem_tra"])
                    continue
                ten_cu = self.ten
                ten_moi = tt["ten"]
                doi_nhan_vat = ten_cu is not None and chuan_hoa(ten_cu) != chuan_hoa(ten_moi)
                if doi_nhan_vat:
                    # Xoay vòng đăng nhập nhân vật khác trên cùng client: game hay reset 800×600, phải scale lại.
                    self.da_cai_dat_game.discard("scale_800x600")
                self.ten = ten_moi
                self.tai_khoan = tt["tai_khoan"] or None
                self.mon_phai = tt["mon_phai"]
                if self.anh_tui_cua != self.ten:
                    self.anh_tui, self.anh_tui_cua = anh_tui_goc(self.ten, self.game.lua), self.ten
                if map_truoc is not None and tt["map"] != map_truoc:
                    self.in_log(f"{self.ten} đã tới [{tt['map']}]")
                doi_map = map_truoc is not None and tt["map"] != map_truoc
                map_truoc = self.map_hien_tai = tt["map"]
                khoa_tt = _khoa_tt_bang(tt)
                if khoa_tt != self._khoa_tt_bang:
                    self._khoa_tt_bang = khoa_tt
                    self.hang_doi.put(("cap_nhat", self.hwnd, tt))
                if self.dang_tu_dang_nhap(self.game.lua.pid):
                    # Nhân vật mới đang nhận đồ tân thủ: không vứt rác / mời nhóm / chạy auto chen vào.
                    self.trang_thai["mo_ta"] = "Auto tạo nhân vật đang điều khiển"
                    self.dung.wait(chung["giay_giua_moi_lan_kiem_tra"])
                    continue
                self.cai_dat_game(chung, ep_scale=doi_nhan_vat)
                self.duy_tri_hieu_ung(chung, doi_map=doi_map)

                cai_dat = cau_hinh.cua_nhan_vat(self.ten)
                if cai_dat["bat_auto"] and tt["hp"] > 0:
                    cap_nhat_hoi_mau_dai_ly(self.game, tt["map"], self.ten, self.in_log, self.hoi_mau_dai_ly_state,
                                            self.nen_dung)

                xung_quanh = doc_xung_quanh(self.game.lua)
                khoa_xq = _khoa_xung_quanh(xung_quanh)
                if khoa_xq != self._khoa_xung_quanh:
                    self._khoa_xung_quanh = khoa_xq
                    self.hang_doi.put(("xung_quanh", self.hwnd, xung_quanh))
                nhom = self.lay_nhom()
                if nhom:
                    mo_ta, thanh_vien = xu_ly_nhom(
                        self.game.lua, self.ten, nhom, xung_quanh, self.trang_thai_nhom, self.in_log)
                    self.hang_doi.put(("nhom", self.hwnd, self.ten, mo_ta, thanh_vien))

                viec_rac, self.yeu_cau_rac = self.yeu_cau_rac, None
                if viec_rac is None and chung["bat_vut_rac"] \
                        and time.time() - self.luc_vut_rac >= chung["giay_giua_moi_lan_vut_rac"]:
                    viec_rac = "vut"
                if viec_rac:
                    self.xu_ly_rac(viec_rac == "xem")

                di_pho_ban = cai_dat_pmp(cai_dat)["bat"]
                for khoa, viec in self.tu_mua_dung:
                    # Nhân vật đi phó bản luôn giữ buff Càn Khôn Hồ như lúc tạo nhân vật mới.
                    if cai_dat["bat_auto"] and (chung[khoa] or (khoa == "tu_dung_can_khon_ho" and di_pho_ban)):
                        viec.kiem_tra(self.ten, self.nen_dung)
                if cai_dat["bat_auto"] and tt["hp"] > 0:
                    self.tu_cong_diem.kiem_tra(self.ten, cai_dat, self.nen_dung)
                # Đang đi phó bản (tự đi hoặc theo đội trưởng) thì chuyển sinh / mốc map train chờ đi xong mới chạy.
                khoa_giao = self.dang_giao_acc_chinh()
                # Giờ Ác Tặc được ưu tiên hơn PMP / Sát Tinh / chuyển sinh; chết thì để nhánh dưới Đầu thai trước.
                dang_at = not khoa_giao and self.uu_tien_ac_tac(tt, cai_dat)
                if dang_at and tt["hp"] > 0 and self.xu_ly_ac_tac(tt, cai_dat):
                    self.dung.wait(chung["giay_giua_moi_lan_kiem_tra"])
                    continue
                if not dang_at:
                    self.ket_thuc_ac_tac(tt)
                self.truong_pmp = self.doi_theo_truong() if cai_dat["bat_auto"] and not khoa_giao else None
                if khoa_giao:
                    self.doi_pmp = None
                pmp_nv = cai_dat_pmp(cai_dat)
                if not khoa_giao and not dang_at and cai_dat["bat_auto"] and tt["hp"] > 0 \
                        and self.xu_ly_ve_tri_lieu(tt, cai_dat):
                    self.dung.wait(chung["giay_giua_moi_lan_kiem_tra"])
                    continue
                if not khoa_giao and not dang_at and cai_dat["bat_auto"] and tt["hp"] > 0 \
                        and can_ve_khi_het_luot(pmp_nv, hom_nay(pmp_nv), tt["map"]) and not self.truong_pmp \
                        and not la_map_trong_pho_ban(tt["map"]):
                    self.trang_thai["mo_ta"] = f"{MO_TA_PHO_BAN}: hết lượt, về {MAP_DAI_LY}"
                    self.theo_doi_pmp(DoiPMP(self.ten, {}), tt, cai_dat)
                di_pmp = not khoa_giao and not dang_at and cai_dat["bat_auto"] and tt["hp"] > 0 \
                    and not self.truong_pmp and self.pho_ban.can_di(cai_dat)
                doi = self.lap_doi_pmp(cai_dat) if di_pmp else None
                if di_pmp and doi not in (None, False):
                    self.doi_pmp = doi
                elif not di_pmp:
                    self.doi_pmp = None
                if self.truong_pmp and tt["hp"] > 0:
                    self.theo_doi_pmp(self.truong_pmp, tt, cai_dat)
                elif tt["hp"] <= 0 and la_sat_tinh(tt["map"]):
                    self.trang_thai["mo_ta"] = (f"{MO_TA_PHO_BAN}: chết trong {MAP_SAT_TINH}, "
                                                "chờ sống lại (không Đầu thai)")
                elif di_pmp and doi is not False:
                    ten = self.ten
                    # Giữ đội giữa hai vòng (đội viên khỏi chạy đi train); không đi PMP nữa thì vòng sau xóa.
                    if doi and self.doi_pmp:
                        self.doi_pmp.cac_doi_vien, self.doi_pmp.doc_lai = doi.cac_doi_vien, doi.doc_lai
                        doi = self.doi_pmp
                    self.doi_pmp = doi
                    try:
                        self.pho_ban.chay(ten, cai_dat, self.trang_thai, self.nen_dung_pho_ban, self.dat_vung_pho_ban,
                                          lambda: self.hang_doi.put(("cai_dat_doi", ten)), doi)
                    except Exception:
                        self.doi_pmp = None
                        raise
                # Chết thì vẫn tự Đầu thai dù tắt chuyển sinh.
                elif cai_dat["bat_auto"] and (cai_dat["bat_chuyen_sinh"] or tt["hp"] <= 0):
                    ten = self.ten
                    if dang_at:
                        cai_dat = dict(cai_dat, bat_chuyen_sinh=False)
                    xu_ly_nhan_vat(self.game, ten, tt["level"], tt["map"], tt["hp"], cai_dat, chung,
                                   self.trang_thai, self.in_log,
                                   self.nen_dung_chuyen_sinh if cai_dat["bat_chuyen_sinh"] else self.nen_dung,
                                   lambda: self.hang_doi.put(("cai_dat_doi", ten)))
                elif cai_dat["bat_auto"]:
                    self.trang_thai.update(mo_ta="", da_in_chet=False, luc_hp_0=None)
                else:
                    self.trang_thai["mo_ta"] = "Chưa bật auto"
            except LoiLua as loi:
                self.hang_doi.put(("loi", self.hwnd, str(loi)))
            except Exception:
                self.in_log(f"Cửa sổ {self.hwnd}: lỗi không mong đợi\n{traceback.format_exc()}")
            self.dung.wait(chung["giay_giua_moi_lan_kiem_tra"])
        self.hang_doi.put(("mat", self.hwnd))

    def kiem_tra_tui(self):
        """Đọc ô (1,1) và các hàng đang dùng rồi ghi ra log, chạy ở luồng phụ để giao diện không bị đứng."""
        def lam():
            cai_dat = cau_hinh.cua_nhan_vat(self.ten)
            cs = cai_dat["chuyen_sinh"]
            can_xem = [(None, f"chuyển sinh (level {cs['level']})")]
            if cs.get("dich_chuyen_truoc_chuyen_sinh"):
                can_xem.append((cs["hang_vat_pham_truoc_chuyen_sinh"],
                                f"tới {cs['map_truoc_chuyen_sinh']} trước khi chuyển sinh"))
            for moc in cai_dat["moc_level"]:
                can_xem.append((moc["hang_vat_pham_dich_chuyen"], f"mốc level {moc['level']} tới {moc['map']}"))
                if moc.get("map_khi_bi_pk"):
                    can_xem.append((moc["hang_vat_pham_khi_bi_pk"],
                                    f"mốc level {moc['level']} bị PK tới {moc['map_khi_bi_pk']}"))
            try:
                for hang, viec in can_xem:
                    cac_o_dung, _ = tim_cac_o(self.game, cac_o_cua_viec(hang))
                    co_do = ", ".join(f"({h},{c}) {ten_vp}" for h, c, ten_vp in cac_o_dung) or "trống"
                    self.in_log(f"{self.ten} - {mo_ta_o(hang)} ({viec}): {co_do}")
            except LoiLua as loi:
                self.in_log(f"{self.ten}: không đọc được túi ({loi})")
        threading.Thread(target=lam, daemon=True).start()


class UngDung:
    def __init__(self, root):
        self.root = root
        self.hang_doi = queue.Queue()
        self._luc_mo_auto = time.time()
        self._luc_snapshot_tele = 0.0
        self.luong_bao_cao = None
        cau_hinh.dang_ky_thong_bao_sua_nv(lambda ten: self.hang_doi.put(("cai_dat_doi", ten)))
        self.cac_luong = {}
        self.thong_tin = {}
        self.loi = {}
        self.ten_dang_sua = None
        self.cac_luong_dang_nhap = {}
        self.luong_tao_nv = None
        self.luong_nang_cap_online = None
        self.luong_xoay_vong = None
        self.luong_giao_acc_chinh = None
        self.luong_gop_acc_chinh = None
        self.luong_rut_ngoc = None
        self.luong_dung_phieu_knb = None
        self._pknb_bien = {}
        self._pknb_gom = {}
        self.luong_nang_cap_vip = None
        self.vip_chon = {}
        self._vip_hang = []
        self.luong_giao_dich_ngay = None
        dat_phien_xoay_vong(False)
        self.tai_khoan_tam_dung = set()
        self.trang_thai_tai_khoan = {}
        self._nhat_ky_file_loi = False
        self._duong_dan_nhat_ky = DUONG_DAN_NHAT_KY
        self._nhat_ky_hom_nay = time.strftime("%Y-%m-%d")
        don_nhat_ky_sang_ngay_moi(self._duong_dan_nhat_ky)
        self.nhom_hien_tai = None
        self.trang_thai_nhom = {}
        self.doi_hinh_nhom = {}
        self.xung_quanh = {}
        self.ds_xung_quanh_dang_hien = None
        self.cac_ds_xung_quanh = []
        self.cac_ve_lai_ds = []
        self.dang_doi_tat_ca = False
        self.luc_vao_game = {}
        self.ds_tai_khoan_dang_hien = None
        self._luc_ve_lai = 0.0
        self._luc_ve_lai_phu = 0.0
        self._tai_khoan_dem = None
        self._tai_khoan_luc_sua = -1.0
        self._luc_sap_xep_bang = 0.0
        self.loi_giam_sat = None
        self.he_so = root.winfo_fpixels("1i") / 96

        root.title(TIEU_DE)
        root.report_callback_exception = lambda *loi: self.in_log(
            "Lỗi giao diện:\n" + "".join(traceback.format_exception(*loi)))
        ttk.Style().configure("Treeview", rowheight=int(22 * self.he_so))

        self.bien_thanh_trang_thai = tk.StringVar()
        ttk.Label(root, textvariable=self.bien_thanh_trang_thai, relief="sunken", padding=(6, 2)).pack(
            side="bottom", fill="x")
        self._tao_danh_sach()
        self._tao_cac_tab()
        self._tao_log()
        self._dat_kich_thuoc_cua_so()
        root.protocol("WM_DELETE_WINDOW", self.thoat)
        # Vẽ cửa sổ ngay; các tab dựng dần, xong mới đọc license, tìm cửa sổ game, chạy vòng cập nhật.
        self.dang_khoi_dong = True
        self.bien_thanh_trang_thai.set("Đang tải giao diện...")
        root.update()
        self._buoc_tao_tab = self._cac_buoc_tao_tab()
        root.after(0, self._tao_tab_tiep)

    def _chon_tab(self, ten_tab):
        so_tay = getattr(self, "so_tay", None)
        if not so_tay:
            return
        for tab in so_tay.tabs():
            if so_tay.tab(tab, "text") == ten_tab:
                try:
                    so_tay.select(tab)
                except tk.TclError:
                    pass
                return

    def _hoan_tat_khoi_dong(self):
        xoa_co_xoay_vong_luu_tat_ca()
        self.in_log("Mở auto. Bấm vào ô ☐ ở cột Auto để bật auto cho từng nhân vật "
                    "(bấm tiêu đề Auto để bật tất cả).")
        thong_bao_phuc_hoi = cau_hinh.cac_thong_bao_phuc_hoi()
        for dong in thong_bao_phuc_hoi:
            self.in_log(dong)
        if thong_bao_phuc_hoi:
            messagebox.showwarning("Phục hồi cấu hình", "\n\n".join(thong_bao_phuc_hoi), parent=self.root)
        if DUONG_DAN_NHAT_KY != NHAT_KY_CANH_EXE:
            self.in_log(f"Nhật ký file (máy ảo / thư mục không ghi được cạnh exe): {DUONG_DAN_NHAT_KY}")
        so_hien_lai = hien_lai_cua_so_an_lan_truoc()
        if so_hien_lai:
            self.in_log(f"Lần trước tắt auto lúc đang ẩn game, đã hiện lại {so_hien_lai} cửa sổ game")
        if han_dung.co_han_dung():
            self.in_log(f"Bản dùng thử, hết hạn lúc {han_dung.ngay_het_han()}")
            self.xem_han_dung()
        if kich_hoat.bat_buoc_kich_hoat():
            hop_le, mo_ta = kich_hoat.xac_thuc_license()
            self.in_log(f"Kích hoạt: {mo_ta}")
            if not hop_le:
                self.in_log("Chưa kích hoạt — mở tab Kích hoạt, gửi mã máy qua Zalo để nhận license.dat")
        canh_bao_ocr = kiem_tra_ocr_win7()
        if canh_bao_ocr:
            self.in_log(canh_bao_ocr)
        else:
            threading.Thread(target=lam_nong_ocr, daemon=True, name="lam-nong-ocr").start()
        self.luong_bao_cao = bao_cao_telegram.LuongBaoCao(
            bao_cao_telegram.doc, lambda chu: self.hang_doi.put(("log", chu)))
        self._bat_bao_cao_neu_can()
        self.quet_cua_so()
        self._chon_tab("Phó bản")
        self.xu_ly_hang_doi()
        self.giam_sat_dang_nhap()
        self.root.after(MILI_GIAY_GIUA_HAI_LAN_DON_OCR, self.don_ocr_ranh)

    def don_ocr_ranh(self):
        try:
            if giai_phong_ocr_neu_ranh():
                self.in_log(f"Giải phóng model OCR mã kiểm tra ({GIAY_RANH_GIAI_PHONG_OCR // 60} phút không dùng) "
                            "— lần giải mã sau tự nạp lại")
        except Exception as loi:
            self.in_log(f"Không giải phóng được model OCR: {loi}")
        self.root.after(MILI_GIAY_GIUA_HAI_LAN_DON_OCR, self.don_ocr_ranh)

    def xem_han_dung(self):
        giay = han_dung.giay_con_lai()
        if giay <= 0:
            self.in_log("Bản dùng thử đã hết hạn, tắt auto")
            messagebox.showerror("Hết hạn dùng thử", han_dung.THONG_BAO_HET_HAN)
            self.thoat()
            return
        self.root.title(f"{TIEU_DE} - Dùng thử ({han_dung.mo_ta_con_lai(giay)})")
        self.root.after(MILI_GIAY_GIUA_MOI_LAN_XEM_HAN_DUNG, self.xem_han_dung)

    def px(self, so):
        return int(so * self.he_so)

    @staticmethod
    def _vung_lam_viec():
        """(trái, trên, phải, dưới) của màn hình chính, đã trừ taskbar."""
        vung = ctypes.wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(vung), 0):  # SPI_GETWORKAREA
            return vung.left, vung.top, vung.right, vung.bottom
        return None

    def _dat_kich_thuoc_cua_so(self):
        """Chiều cao full vùng làm việc (trừ taskbar), chiều rộng gọn; không để trạng thái zoomed."""
        rong = self.px(RONG_CUA_SO_MAC_DINH)
        rong_min = self.px(RONG_CUA_SO_TOI_THIEU)
        cao_min = self.px(CAO_CUA_SO_TOI_THIEU)
        try:
            self.root.state("normal")
        except tk.TclError:
            pass
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        vung = self._vung_lam_viec() or (0, 0, sw, sh)
        user32 = ctypes.windll.user32
        # geometry chỉ tính phần ruột: trừ thanh tiêu đề + viền trên/dưới (SM_CYCAPTION, SM_CYSIZEFRAME, SM_CXPADDEDBORDER).
        vien = user32.GetSystemMetrics(4) + 2 * (user32.GetSystemMetrics(33) + user32.GetSystemMetrics(92))
        rong = min(rong, max(rong_min, vung[2] - vung[0]))
        cao = max(cao_min, vung[3] - vung[1] - vien)
        x = max(vung[0], vung[0] + (vung[2] - vung[0] - rong) // 2)
        self.root.minsize(rong_min, cao_min)
        self.root.geometry(f"{rong}x{cao}+{x}+{vung[1]}")

    # ---------- Tab cuộn được bằng chuột (màn hình laptop nhỏ) ----------

    def _tab_cuon(self, so_tay, ten):
        """Thêm một tab có thanh cuộn dọc vào so_tay, trả về khung để đặt nội dung."""
        ngoai = ttk.Frame(so_tay)
        so_tay.add(ngoai, text=ten)
        nen = ttk.Style().lookup("TFrame", "background") or "SystemButtonFace"
        canvas = tk.Canvas(ngoai, highlightthickness=0, borderwidth=0, background=nen,
                           yscrollincrement=self.px(20))
        thanh_cuon = ttk.Scrollbar(ngoai, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=thanh_cuon.set)
        tab = ttk.Frame(canvas, padding=8)
        cua_so = canvas.create_window((0, 0), window=tab, anchor="nw")
        canvas.pack(side="left", fill="both", expand=True)

        da_ve = {"cao": None, "rong": None, "toi_da": None}
        hen = {"id": None}

        def cap_nhat():
            hen["id"] = None
            cao = tab.winfo_reqheight()
            rong = tab.winfo_reqwidth()
            toi_da = self.chieu_cao_tab_toi_da()
            if (cao, rong, toi_da) != (da_ve["cao"], da_ve["rong"], da_ve["toi_da"]):
                da_ve.update(cao=cao, rong=rong, toi_da=toi_da)
                canvas.configure(scrollregion=(0, 0, rong, cao), width=rong, height=min(cao, toi_da))
            thua = canvas.winfo_height() > 1 and cao > canvas.winfo_height()
            if thua and not thanh_cuon.winfo_ismapped():
                thanh_cuon.pack(side="right", fill="y", before=canvas)
            elif not thua and thanh_cuon.winfo_ismapped():
                thanh_cuon.pack_forget()
                canvas.yview_moveto(0)

        def hen_cap_nhat(_su_kien=None):
            # Một lần sắp xếp lại sinh cả chuỗi <Configure>: gộp lại, chỉ tính một lần.
            if hen["id"] is None:
                hen["id"] = canvas.after(MILI_GIAY_GOP_CAP_NHAT_TAB, cap_nhat)

        def doi_co(su_kien):
            canvas.itemconfigure(cua_so, width=su_kien.width)
            hen_cap_nhat()
        tab.bind("<Configure>", hen_cap_nhat)
        canvas.bind("<Configure>", doi_co)
        self.cac_canvas_tab.add(canvas)
        self.cac_cap_nhat_tab.append(hen_cap_nhat)
        return tab

    def _tinh_cao_tab_toi_da(self):
        cao_cua_so = self.root.winfo_height()
        if cao_cua_so > 1:
            return max(self.px(160), cao_cua_so - self._khung_tren.winfo_reqheight() - self.px(130))
        return None

    def _lam_moi_cao_tab(self):
        self._cao_tab_toi_da = None
        for hen_cap_nhat in self.cac_cap_nhat_tab:
            hen_cap_nhat()

    def _keo_dai_duoc(self, bang, khoa, cha=None, khi_doi=None, **pack):
        """Thanh kéo dưới danh sách (Treeview / Listbox): giữ chuột kéo lên / xuống để đổi số dòng hiện, nhớ cho lần sau."""
        thanh = tk.Frame(cha or bang.master, height=self.px(8), cursor="sb_v_double_arrow")
        thanh.pack(fill="x", **pack)
        vach = ttk.Separator(thanh, orient="horizontal", cursor="sb_v_double_arrow")
        vach.place(relx=0.5, rely=0.5, relwidth=0.25, anchor="center")
        da_luu = cau_hinh.chung()["cao_bang"].get(khoa)
        if da_luu:
            bang.configure(height=da_luu)
        if isinstance(bang, ttk.Treeview):
            moi_dong = int(22 * self.he_so)
        else:
            moi_dong = tkfont.Font(font=bang.cget("font")).metrics("linespace") + 1
        luc_bat_dau = {}

        def bat_dau(su_kien):
            luc_bat_dau.update(y=su_kien.y_root, so_dong=int(bang.cget("height")))

        def keo(su_kien):
            if not luc_bat_dau:
                return
            so_dong = luc_bat_dau["so_dong"] + round((su_kien.y_root - luc_bat_dau["y"]) / moi_dong)
            so_dong = max(2, min(40, so_dong))
            if so_dong != int(bang.cget("height")):
                bang.configure(height=so_dong)

        def tha(_su_kien):
            if not luc_bat_dau:
                return
            luc_bat_dau.clear()
            cao_bang = cau_hinh.chung()["cao_bang"]
            cao_bang[khoa] = int(bang.cget("height"))
            cau_hinh.dat_chung({"cao_bang": cao_bang})
            if khi_doi:
                khi_doi()

        for w in (thanh, vach):
            w.bind("<ButtonPress-1>", bat_dau)
            w.bind("<B1-Motion>", keo)
            w.bind("<ButtonRelease-1>", tha)

    def chieu_cao_tab_toi_da(self):
        """Chiều cao tab: chừa chỗ cho danh sách nhân vật, ô log, thanh trạng thái (nhớ lại tới khi đổi cỡ cửa sổ)."""
        if self._cao_tab_toi_da is None:
            self._cao_tab_toi_da = self._tinh_cao_tab_toi_da()
        if self._cao_tab_toi_da is None:
            return max(self.px(160), self.px(CAO_CUA_SO_MAC_DINH - 200))
        return self._cao_tab_toi_da

    def _cua_so_doi_co(self, su_kien):
        """<Configure> của root nhận cả sự kiện của mọi widget con: chỉ xử lý khi chính cửa sổ đổi cỡ."""
        if su_kien.widget is not self.root:
            return
        moi = self._tinh_cao_tab_toi_da()
        if moi is not None and moi != self._cao_tab_toi_da:
            self._lam_moi_cao_tab()

    def _canvas_cua(self, w):
        """Canvas tab chứa widget w (nhớ theo đường dẫn widget để lăn chuột không phải dò lại cây)."""
        khoa = str(w)
        if khoa in self._canvas_theo_widget:
            return self._canvas_theo_widget[khoa]
        goc = w
        while goc is not None and goc not in self.cac_canvas_tab:
            goc = goc.master
        self._canvas_theo_widget[khoa] = goc
        return goc

    def _lan_chuot(self, su_kien):
        """Lăn chuột ở đâu trong một tab thì cuộn tab đó (trừ ô log / danh sách tự cuộn được)."""
        try:
            w = self.root.winfo_containing(su_kien.x_root, su_kien.y_root) or su_kien.widget
            if isinstance(w, str):
                w = self.root.nametowidget(w)
        except (KeyError, tk.TclError):
            return None
        if w is None or w.winfo_class() in ("Text", "Listbox", "Treeview"):
            return None
        canvas = self._canvas_cua(w)
        if canvas is not None and canvas.yview() != (0.0, 1.0):
            canvas.yview_scroll(-3 if su_kien.delta > 0 else 3, "units")
        return "break"

    # ---------- Danh sách nhân vật + khung thông tin ----------

    def _tao_danh_sach(self):
        tren = ttk.Frame(self.root, padding=(6, 6, 6, 0))
        tren.pack(fill="x")
        self._khung_tren = tren

        self.bang = ttk.Treeview(tren, columns=("bat", "an", "nhan_vat", "tai_khoan", "trang_thai"), show="headings",
                                 height=5, selectmode="browse")
        for cot, tieu_de, rong in (("bat", "Auto", 40), ("an", "Ẩn", 40), ("nhan_vat", "Nhân vật", 108),
                                   ("tai_khoan", "Tài khoản", 72), ("trang_thai", "Trạng thái", 118)):
            self.bang.heading(cot, text=tieu_de)
            self.bang.column(cot, width=self.px(rong), anchor="center" if cot in ("bat", "an") else "w",
                             stretch=cot not in ("bat", "an"))
        self.bang.heading("bat", command=self.bat_tat_ca_auto)
        self.bang.heading("an", command=self.an_hien_tat_ca)
        self.bang.pack(side="left", fill="both", expand=True)
        self.bang.bind("<Button-1>", self._bam_vao_bang)
        self.bang.bind("<<TreeviewSelect>>", self._chon_nhan_vat)
        self.dong_dang_keo = None
        self.bang.bind("<B1-Motion>", self._keo_dong_bang, add="+")
        self.bang.bind("<ButtonRelease-1>", self._tha_dong_bang, add="+")

        self.khung_nut_xoay_vong = ttk.Frame(tren, padding=(10, 4, 4, 0))
        self.khung_nut_xoay_vong.pack(side="left", fill="y")
        self._keo_dai_duoc(self.bang, "nhan_vat", cha=self.root, khi_doi=self._lam_moi_cao_tab, padx=6, after=tren)

    def _keo_dong_bang(self, su_kien):
        """Giữ chuột vào một dòng rồi kéo lên / xuống để đổi chỗ nhân vật trong danh sách."""
        dich = self.bang.identify_row(su_kien.y)
        if self.dong_dang_keo is None:
            self.dong_dang_keo = self.bang.identify_row(su_kien.y) or None
            return
        if dich and dich != self.dong_dang_keo and self.bang.exists(self.dong_dang_keo):
            self.bang.move(self.dong_dang_keo, "", self.bang.index(dich))

    def _tha_dong_bang(self, _su_kien):
        if self.dong_dang_keo is None:
            return
        self.dong_dang_keo = None
        dang_hien = []
        for iid in self.bang.get_children():
            luong = self.cac_luong.get(int(iid))
            if luong and luong.ten:
                dang_hien.append(luong.ten)
        cu = cau_hinh.chung()["thu_tu_nhan_vat"]
        moi = dang_hien + [ten for ten in cu if ten not in dang_hien]
        if moi != cu:
            cau_hinh.dat_chung({"thu_tu_nhan_vat": moi})

    def sap_xep_bang(self):
        """Xếp các dòng theo thứ tự đã kéo thả (theo tên nhân vật); dòng chưa biết tên / chưa xếp thì để cuối."""
        if self.dong_dang_keo is not None:
            return
        bay_gio = time.monotonic()
        if bay_gio - self._luc_sap_xep_bang < GIAY_VE_LAI_TOI_DA:
            return
        self._luc_sap_xep_bang = bay_gio
        thu_tu = {ten: i for i, ten in enumerate(cau_hinh.chung()["thu_tu_nhan_vat"])}
        hien_tai = list(self.bang.get_children())

        def khoa(cap):
            vi_tri, iid = cap
            luong = self.cac_luong.get(int(iid))
            return thu_tu.get(luong.ten if luong else None, len(thu_tu)), vi_tri
        moi = [iid for _, iid in sorted(enumerate(hien_tai), key=khoa)]
        if moi != hien_tai:
            for vi_tri, iid in enumerate(moi):
                self.bang.move(iid, "", vi_tri)

    def _bam_vao_bang(self, su_kien):
        """Bấm vào cột Auto thì bật/tắt auto của nhân vật ở dòng đó."""
        if self.bang.identify_region(su_kien.x, su_kien.y) != "cell" or self.bang.identify_column(su_kien.x) != "#1":
            return
        dong = self.bang.identify_row(su_kien.y)
        luong = self.cac_luong.get(int(dong)) if dong else None
        if luong is None or luong.ten is None:
            return
        self.dat_bat_auto(luong.ten, not cau_hinh.cua_nhan_vat(luong.ten)["bat_auto"])

    def _chan_neu_chua_kich_hoat(self):
        if not kich_hoat.bat_buoc_kich_hoat() or kich_hoat.da_kich_hoat():
            return False
        messagebox.showwarning(
            "Chưa kích hoạt",
            f"Auto chưa được kích hoạt trên máy này.\n\n"
            f"Mở tab Kích hoạt → sao chép mã máy (HWID) gửi Zalo {kich_hoat.LIEN_HE_ZALO}, "
            f"nhận file license.dat rồi chọn file hoặc đặt cạnh AutoHoc.exe.")
        return True

    def dat_bat_auto(self, ten, bat):
        if bat and self._chan_neu_chua_kich_hoat():
            return
        dat_nv_user_tat_auto(ten, tat=not bat)
        cai_dat = cau_hinh.cua_nhan_vat(ten)
        cai_dat["bat_auto"] = bat
        cau_hinh.dat_nhan_vat(ten, cai_dat)
        if bat:
            for luong in self.cac_luong.values():
                if luong.ten == ten:
                    luong.chay_lai()
        thong_them = ""
        if not bat and self.luong_xoay_vong and self.luong_xoay_vong.is_alive():
            thong_them = " (xoay vòng đang chạy — không tự bật lại đến khi anh bật Auto lại)"
        self.in_log(f"{'BẬT' if bat else 'TẮT'} auto cho {ten}{thong_them}")
        if bat:
            self._chon_tab("Phó bản")
        self.ve_lai_bang()

    def bat_tat_ca_auto(self):
        """Bấm tiêu đề Auto: bật auto cho mọi nhân vật; tất cả đã bật rồi thì tắt hết."""
        cac_ten = sorted({luong.ten for luong in self.cac_luong.values() if luong.ten})
        bat = not all(cau_hinh.cua_nhan_vat(ten)["bat_auto"] for ten in cac_ten)
        if bat and self._chan_neu_chua_kich_hoat():
            return
        for ten in cac_ten:
            if cau_hinh.cua_nhan_vat(ten)["bat_auto"] != bat:
                self.dat_bat_auto(ten, bat)

    def an_hien_tat_ca(self):
        """Bấm tiêu đề Ẩn/Hiện: ẩn mọi cửa sổ game (auto vẫn chạy), bấm lần nữa thì hiện lại đúng chỗ cũ."""
        if cac_cua_so_da_an():
            self.in_log(f"Hiện lại {hien_cua_so()} cửa sổ game")
        else:
            self.in_log(f"Ẩn {an_cua_so(list(self.cac_luong))} cửa sổ game, auto vẫn chạy. "
                        "Bấm tiêu đề Hiện để hiện lại (tắt AutoHoc cũng tự hiện lại)")
        self.ve_lai_bang()

    def dat_bat_chuyen_sinh(self, ten, bat):
        cai_dat = cau_hinh.cua_nhan_vat(ten)
        cai_dat["bat_chuyen_sinh"] = bat
        cau_hinh.dat_nhan_vat(ten, cai_dat)
        if bat:
            for luong in self.cac_luong.values():
                if luong.ten == ten:
                    luong.chay_lai()
        self.in_log(f"{'BẬT' if bat else 'TẮT'} auto chuyển sinh cho {ten}"
                    + (" - cần tích cả ô Auto thì mới chạy" if bat and not cai_dat["bat_auto"] else ""))
        if ten == self.ten_dang_sua and self.bien_bat_chuyen_sinh_nv.get() != bat:
            self.bien_bat_chuyen_sinh_nv.set(bat)
        self.ve_lai_bang()

    def _doi_bat_chuyen_sinh_nv(self):
        if self.ten_dang_sua is None:
            self.bien_bat_chuyen_sinh_nv.set(False)
            messagebox.showinfo("Chuyển sinh", "Chọn một nhân vật trong danh sách trước")
            return
        self.dat_bat_chuyen_sinh(self.ten_dang_sua, self.bien_bat_chuyen_sinh_nv.get())

    def _chon_nhan_vat(self, _su_kien=None):
        chon = self.bang.selection()
        luong = self.cac_luong.get(int(chon[0])) if chon else None
        if luong is None or luong.ten is None:
            return
        if luong.ten != self.ten_dang_sua:
            self.nap_form(luong.ten)
    def luong_dang_chon(self):
        for luong in self.cac_luong.values():
            if luong.ten is not None and luong.ten == self.ten_dang_sua:
                return luong
        return None

    # ---------- Tab cài đặt ----------

    def _tao_cac_tab(self):
        self.cac_canvas_tab = set()
        self.cac_cap_nhat_tab = []
        self._canvas_theo_widget = {}
        self._cao_tab_toi_da = None
        self.root.bind("<Configure>", self._cua_so_doi_co, add="+")
        so_tay = self.so_tay = ttk.Notebook(self.root)
        so_tay.pack(fill="both", expand=True, padx=6, pady=6)
        self.root.bind_all("<MouseWheel>", self._lan_chuot)
        # Lăn chuột lướt qua ô chọn thì cuộn tab, không đổi giá trị ô đó.
        for lop in ("TCombobox", "TSpinbox"):
            self.root.bind_class(lop, "<MouseWheel>", self._lan_chuot)

    def _cac_buoc_tao_tab(self):
        """
        Dựng từng tab theo thứ tự. Tạo mỗi widget ttk tốn vài ms nên dựng xen giữa các lượt vòng sự kiện
        (_tao_tab_tiep): cửa sổ hiện ngay, không treo vài giây lúc mở.
        """
        so_tay = self.so_tay
        return [lambda: self._tao_tab_chuyen_sinh(so_tay),
                lambda: self._tao_tab_kich_hoat(so_tay),
                lambda: self._tao_tab_config(so_tay),
                lambda: self._tao_tab_chien_dau(so_tay),
                lambda: self._tao_tab_pho_ban(so_tay),
                lambda: self._tao_tab_boss(so_tay),
                lambda: self._tao_tab_chung(so_tay),
                lambda: self._tao_tab_tai_khoan(so_tay),
                lambda: self._tao_tab_nhom(so_tay),
                lambda: self._tao_tab_tien_ich(so_tay),
                lambda: self._tao_tab_tao_nhan_vat(so_tay),
                lambda: self._tao_tab_cai_dat(so_tay),
                lambda: self._cho_keo_tha_tab(so_tay),
                lambda: self._tao_o_an_hien_tab(so_tay)]

    def _tao_tab_tiep(self):
        if self._buoc_tao_tab:
            self._buoc_tao_tab.pop(0)()
            self.root.after(1, self._tao_tab_tiep)
            return
        self.dang_khoi_dong = False
        self._hoan_tat_khoi_dong()

    def _tao_tab_chuyen_sinh(self, so_tay):
        tab = self._tab_cuon(so_tay, "Chuyển sinh")
        self.nhan_dang_sua = ttk.Label(tab, text="Chọn một nhân vật trong danh sách để chỉnh cài đặt",
                                       font=("Segoe UI", 9, "bold"))
        self.nhan_dang_sua.pack(anchor="w")

        dong = ttk.Frame(tab)
        dong.pack(fill="x", pady=(4, 2))
        self.bien_bat_chuyen_sinh_tat_ca = tk.BooleanVar()
        self.bien_tat_chuyen_sinh_tat_ca = tk.BooleanVar()
        self.chuyen_sinh_truoc_khi_doi = {}
        ttk.Checkbutton(dong, text="Bật auto chuyển sinh cho tất cả nhân vật",
                        variable=self.bien_bat_chuyen_sinh_tat_ca,
                        command=lambda: self.doi_chuyen_sinh_tat_ca(self.bien_bat_chuyen_sinh_tat_ca, True)
                        ).pack(side="left")
        ttk.Checkbutton(dong, text="Tắt auto chuyển sinh cho tất cả nhân vật",
                        variable=self.bien_tat_chuyen_sinh_tat_ca,
                        command=lambda: self.doi_chuyen_sinh_tat_ca(self.bien_tat_chuyen_sinh_tat_ca, False)
                        ).pack(side="left", padx=(16, 0))
        self.bien_bat_chuyen_sinh_nv = tk.BooleanVar()
        ttk.Checkbutton(tab, text="Bật auto chuyển sinh cho nhân vật này",
                        variable=self.bien_bat_chuyen_sinh_nv,
                        command=self._doi_bat_chuyen_sinh_nv).pack(anchor="w", pady=(0, 6), after=dong)

        self.cac_o_chon_map = []
        khung_cs = ttk.LabelFrame(tab, text="Chuyển sinh", padding=6)
        khung_cs.pack(fill="x")
        self.bien_cs_level = tk.StringVar()
        self.bien_cs_dich_chuyen_truoc = tk.BooleanVar()
        self.bien_cs_map_truoc = tk.StringVar()
        self.bien_cs_hang_truoc = tk.StringVar()
        dong = ttk.Frame(khung_cs)
        dong.pack(fill="x")
        ttk.Label(dong, text="Khi đạt level").pack(side="left")
        ttk.Entry(dong, textvariable=self.bien_cs_level, width=6).pack(side="left", padx=4)
        ttk.Label(dong, text="dùng ngay vật phẩm ở ô 1,1 trong túi đồ").pack(side="left")
        ttk.Checkbutton(khung_cs, text="Dịch chuyển tới map trước, tới nơi rồi mới dùng vật phẩm chuyển sinh",
                        variable=self.bien_cs_dich_chuyen_truoc,
                        command=lambda: self._luu_ngay(self.bien_cs_dich_chuyen_truoc, self._sua_dich_chuyen_truoc,
                                                       "dịch chuyển tới map trước khi chuyển sinh")).pack(
            anchor="w", pady=(6, 0))
        dong = ttk.Frame(khung_cs)
        dong.pack(fill="x", padx=(self.px(20), 0), pady=(2, 0))
        ttk.Label(dong, text="Map").pack(side="left")
        self._o_chon_map(dong, self.bien_cs_map_truoc).pack(side="left", padx=4)
        ttk.Label(dong, text="dùng vật phẩm ở hàng").pack(side="left")
        ttk.Combobox(dong, textvariable=self.bien_cs_hang_truoc, values=CAC_HANG_TUI, state="readonly",
                     width=4).pack(side="left", padx=4)
        ttk.Label(dong, text="trong túi").pack(side="left")
        ttk.Label(khung_cs, text="Không tích thì đứng ở map nào cũng dùng ô 1,1 ngay. Các config level / map / hàng "
                                 "ở ngay bên dưới.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(6, 0))

        khung_moc = ttk.LabelFrame(tab, text="Config dịch chuyển theo level", padding=6)
        khung_moc.pack(fill="x", pady=(6, 0))
        self.khung_cac_moc = ttk.Frame(khung_moc)
        self.khung_cac_moc.pack(fill="x")
        self.cac_moc = []
        ttk.Button(khung_moc, text="+ Thêm config", command=lambda: self.them_moc(
            {"level": 1, "map": "", "hang_vat_pham_dich_chuyen": 5})).pack(anchor="w", pady=(4, 0))
        ttk.Label(khung_moc, text="Đúng level thì auto kiểm tra map của dòng đó. Nếu đang ở đúng map rồi thì "
                                  "không dùng vật phẩm; chưa ở map đó thì auto dùng vật phẩm lần lượt ở các ô cột "
                                  "1 tới 5 của hàng đã chọn. Dòng \"Bị PK\" giữ nguyên như trước.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(4, 0))

        khung_diem = ttk.LabelFrame(tab, text="Tự cộng điểm tiềm năng (bảng Alt+C)", padding=6)
        khung_diem.pack(fill="x", pady=(6, 0))
        self.bien_cong_diem = tk.BooleanVar()
        self.bien_chi_so = {khoa: tk.BooleanVar() for khoa, _ in CAC_CHI_SO}
        self.bien_dung_hop_point = tk.BooleanVar()
        dong = ttk.Frame(khung_diem)
        dong.pack(fill="x")
        ttk.Checkbutton(dong, text="Có điểm tiềm năng thì tự cộng vào:", variable=self.bien_cong_diem,
                        command=lambda: self._luu_ngay(self.bien_cong_diem, self._sua_cong_diem,
                                                       "tự cộng điểm tiềm năng")).pack(side="left")
        for khoa, ten_chi_so in CAC_CHI_SO:
            ttk.Checkbutton(dong, text=ten_chi_so, variable=self.bien_chi_so[khoa],
                            command=lambda khoa=khoa, ten_chi_so=ten_chi_so: self._luu_ngay(
                                self.bien_chi_so[khoa], self._sua_cong_diem, f"cộng điểm vào {ten_chi_so}")).pack(
                side="left", padx=(6, 0))
        ttk.Checkbutton(khung_diem, text="Tự dùng Hộp Point (500 / 800) nhặt được trong túi",
                        variable=self.bien_dung_hop_point,
                        command=lambda: self._luu_ngay(self.bien_dung_hop_point, self._sua_cong_diem,
                                                       "tự dùng Hộp Point")).pack(anchor="w", pady=(4, 0))
        ttk.Label(khung_diem, text="Tích nhiều chỉ số thì chia đều: mỗi 1000 điểm cho lần lượt từng chỉ số (giống bấm "
                                   "\"+\" ở bảng Alt+C), còn dưới 1000 điểm thì chờ đủ. Dùng Hộp Point xong auto cộng "
                                   "luôn điểm nhận được.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(4, 0))

        nut = ttk.Frame(tab)
        nut.pack(fill="x", pady=(8, 0))
        ttk.Button(nut, text="Lưu", command=self.luu_form).pack(side="left")
        ttk.Button(nut, text="Áp dụng cho tất cả", command=self.ap_dung_tat_ca).pack(side="left", padx=4)
        ttk.Button(nut, text="Kiểm tra túi", command=self.kiem_tra_tui).pack(side="left")
        ttk.Button(nut, text="Chạy lại", command=self.chay_lai).pack(side="left", padx=4)

    def _tao_tab_chung(self, so_tay):
        tab_chung = ttk.Frame(so_tay, padding=8)
        so_tay.add(tab_chung, text="Cài đặt chung")
        so_tay.hide(tab_chung)
        self.bien_chung = {}
        gia_tri = cau_hinh.chung()
        for dong_so, (khoa, nhan) in enumerate(CAI_DAT_CHUNG):
            ttk.Label(tab_chung, text=nhan).grid(row=dong_so, column=0, sticky="w", pady=2)
            self.bien_chung[khoa] = tk.StringVar(value=str(gia_tri[khoa]))
            ttk.Spinbox(tab_chung, from_=1, to=600, textvariable=self.bien_chung[khoa], width=6).grid(
                row=dong_so, column=1, sticky="w", padx=8)
        ttk.Button(tab_chung, text="Lưu", command=self.luu_chung).grid(
            row=len(CAI_DAT_CHUNG), column=0, sticky="w", pady=(8, 0))

    def _cho_keo_tha_tab(self, so_tay):
        """Giữ chuột vào tên tab rồi kéo sang trái / phải để đổi chỗ; thứ tự lưu ở "thu_tu_tab" (theo tên tab)."""
        theo_ten = {so_tay.tab(tab, "text"): tab for tab in so_tay.tabs()}
        for vi_tri, ten in enumerate(ten for ten in cau_hinh.chung()["thu_tu_tab"] if ten in theo_ten):
            so_tay.insert(vi_tri, theo_ten[ten])
        dang_keo = {"tab": None}

        def tab_o(su_kien):
            if not so_tay.identify(su_kien.x, su_kien.y):
                return None
            try:
                return so_tay.index(f"@{su_kien.x},{su_kien.y}")
            except tk.TclError:
                return None

        def bam(su_kien):
            chi_so = tab_o(su_kien)
            dang_keo["tab"] = None if chi_so is None else so_tay.tabs()[chi_so]

        def keo(su_kien):
            chi_so = tab_o(su_kien)
            if dang_keo["tab"] is not None and chi_so is not None and so_tay.tabs()[chi_so] != dang_keo["tab"]:
                so_tay.insert(chi_so, dang_keo["tab"])

        def tha(_su_kien):
            if dang_keo["tab"] is None:
                return
            dang_keo["tab"] = None
            thu_tu = [so_tay.tab(tab, "text") for tab in so_tay.tabs()]
            if thu_tu != cau_hinh.chung()["thu_tu_tab"]:
                cau_hinh.dat_chung({"thu_tu_tab": thu_tu})

        so_tay.bind("<ButtonPress-1>", bam, add="+")
        so_tay.bind("<B1-Motion>", keo, add="+")
        so_tay.bind("<ButtonRelease-1>", tha, add="+")

    def _tao_o_an_hien_tab(self, so_tay):
        """Tab Cài đặt: mỗi tab một ô tích hiện / ẩn, lưu tên tab đang ẩn ở "tab_an". Tab Cài đặt luôn hiện."""
        tab_an = set(cau_hinh.chung()["tab_an"])
        cac_tab = [(so_tay.tab(tab, "text"), tab) for tab in so_tay.tabs()]
        cac_tab = [(ten, tab) for ten, tab in cac_tab if ten not in TAB_LUON_HIEN]
        self.bien_hien_tab = {}

        def doi(ten, tab):
            if self.bien_hien_tab[ten].get():
                so_tay.add(tab)
            else:
                so_tay.hide(tab)
            an = [t for t, _ in cac_tab if not self.bien_hien_tab[t].get()]
            cau_hinh.dat_chung({"tab_an": an})
            self.in_log(f"{'Hiện' if self.bien_hien_tab[ten].get() else 'Ẩn'} tab {ten}")

        khung = ttk.LabelFrame(self.tab_cai_dat, text="Ẩn / hiện tab", padding=6)
        khung.pack(fill="x", pady=(8, 0))
        for so, (ten, tab) in enumerate(cac_tab):
            self.bien_hien_tab[ten] = tk.BooleanVar(value=ten not in tab_an)
            ttk.Checkbutton(khung, text=ten, variable=self.bien_hien_tab[ten],
                            command=lambda ten=ten, tab=tab: doi(ten, tab)).grid(
                row=so // 3, column=so % 3, sticky="w", padx=(0, 16), pady=1)
            if ten in tab_an:
                so_tay.hide(tab)
        ttk.Label(khung, text="Bỏ tích để ẩn tab khỏi thanh tab (auto vẫn chạy như cũ, chỉ ẩn giao diện). "
                              "Tab Cài đặt luôn hiện.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").grid(
            row=len(cac_tab) // 3 + 1, column=0, columnspan=3, sticky="w", pady=(4, 0))

    def _tao_tab_kich_hoat(self, so_tay):
        tab = self._tab_cuon(so_tay, "Kích hoạt")
        ttk.Label(tab, text="Mã máy (HWID) — gửi cho admin qua Zalo để nhận file license.dat:",
                  wraplength=self.px(DOAN_WRAP_GHI_CHU)).pack(anchor="w")
        dong = ttk.Frame(tab)
        dong.pack(fill="x", pady=(6, 4))
        self.bien_hwid_kich_hoat = tk.StringVar(value=kich_hoat.doc_hwid())
        ttk.Entry(dong, textvariable=self.bien_hwid_kich_hoat, width=42, state="readonly").pack(side="left")
        ttk.Button(dong, text="Sao chép HWID", command=self._sao_chep_hwid_kich_hoat).pack(side="left", padx=(8, 0))
        ttk.Button(dong, text="Làm mới mã máy", command=self._lam_moi_hwid_kich_hoat).pack(side="left", padx=(4, 0))

        self.nhan_trang_thai_kich_hoat = ttk.Label(tab, text="", wraplength=self.px(DOAN_WRAP_GHI_CHU))
        self.nhan_trang_thai_kich_hoat.pack(anchor="w", pady=(8, 4))

        nut = ttk.Frame(tab)
        nut.pack(fill="x", pady=(4, 8))
        ttk.Button(nut, text="Chọn file license.dat…", command=self._chon_license_kich_hoat).pack(side="left")
        ttk.Button(nut, text="Kiểm tra lại", command=self._cap_nhat_trang_thai_kich_hoat).pack(side="left", padx=(8, 0))

        ttk.Label(
            tab,
            text=f"Sau khi nhận license.dat, đặt file cạnh AutoHoc.exe hoặc bấm «Chọn file».\n"
                 f"Liên hệ Zalo {kich_hoat.LIEN_HE_ZALO} (cùng số hỗ trợ bản dùng thử).",
            foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w")
        if not kich_hoat.bat_buoc_kich_hoat():
            ttk.Label(tab, text="Bản đang chạy từ code / không bắt buộc kích hoạt — vẫn có thể thử license tại đây.",
                      foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU)).pack(anchor="w", pady=(8, 0))
        self._cap_nhat_trang_thai_kich_hoat()

    def _sao_chep_hwid_kich_hoat(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.bien_hwid_kich_hoat.get())
        self.in_log(f"Đã sao chép HWID: {self.bien_hwid_kich_hoat.get()}")

    def _lam_moi_hwid_kich_hoat(self):
        self.bien_hwid_kich_hoat.set(kich_hoat.doc_hwid())

    def _cap_nhat_trang_thai_kich_hoat(self):
        hop_le, mo_ta = kich_hoat.xac_thuc_license()
        mau = "green" if hop_le and kich_hoat.bat_buoc_kich_hoat() else ("orange" if hop_le else "red")
        if not kich_hoat.bat_buoc_kich_hoat():
            mo_ta = f"{mo_ta} (bản này không bắt buộc kích hoạt khi bật Auto.)"
        self.nhan_trang_thai_kich_hoat.configure(text=mo_ta, foreground=mau)

    def _chon_license_kich_hoat(self):
        duong_dan = filedialog.askopenfilename(
            title="Chọn license.dat",
            filetypes=[("License", "*.dat"), ("Tất cả", "*.*")],
        )
        if not duong_dan:
            return
        ok, mo_ta = kich_hoat.luu_license_tu_file(duong_dan)
        if ok:
            self.in_log(f"Kích hoạt: {mo_ta}")
            messagebox.showinfo("Kích hoạt", mo_ta)
        else:
            messagebox.showerror("Kích hoạt", mo_ta)
        self._cap_nhat_trang_thai_kich_hoat()

    def _tao_tab_config(self, so_tay):
        tab = self._tab_cuon(so_tay, "Config")
        khung_map = ttk.LabelFrame(tab, text="Danh sách map (dùng chung cho mọi nhân vật)", padding=6)
        khung_map.pack(fill="x")
        self.ds_map = tk.Listbox(khung_map, height=4, exportselection=False)
        self.ds_map.pack(side="left", fill="x", expand=True)
        cot = ttk.Frame(khung_map)
        cot.pack(side="left", anchor="n", padx=(6, 0))
        self.bien_map_moi = tk.StringVar()
        ttk.Entry(cot, textvariable=self.bien_map_moi, width=22).pack(anchor="w")
        ttk.Button(cot, text="Thêm map", command=self.them_map).pack(anchor="w", pady=(4, 0))
        ttk.Button(cot, text="Xóa map đang chọn", command=self.xoa_map).pack(anchor="w", pady=(4, 0))
        self._keo_dai_duoc(self.ds_map, "ds_map", cha=tab, after=khung_map)
        self.nap_ds_map()

        self.nhan_config = ttk.Label(tab, text="Danh sách này dùng cho các ô chọn map ở tab Chuyển sinh",
                                     font=("Segoe UI", 9, "bold"))
        self.nhan_config.pack(anchor="w", pady=(8, 0))
        ttk.Label(tab, text="Thêm / xóa map ở đây để các ô chọn map trong tab Chuyển sinh có sẵn danh sách. "
                            "Các config level nằm ngay trong tab Chuyển sinh.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(4, 0))

    def cac_map(self):
        return cau_hinh.chung()["danh_sach_map"]

    def _o_chon_map(self, cha, bien):
        """Ô chọn map trong danh sách, vẫn gõ tay được tên map khác."""
        o = ttk.Combobox(cha, textvariable=bien, values=self.cac_map(), width=20)
        self.cac_o_chon_map.append(o)
        return o

    def nap_ds_map(self):
        cac_map = self.cac_map()
        self.ds_map.delete(0, "end")
        for ten_map in cac_map:
            self.ds_map.insert("end", ten_map)
        self.cac_o_chon_map = [o for o in self.cac_o_chon_map if o.winfo_exists()]
        for o in self.cac_o_chon_map:
            o.configure(values=cac_map)

    def them_map(self):
        ten_map = self.bien_map_moi.get().strip()
        if not ten_map:
            return
        cac_map = self.cac_map()
        if any(chuan_hoa(m) == chuan_hoa(ten_map) for m in cac_map):
            messagebox.showinfo("Thêm map", f"Đã có map {ten_map}")
            return
        cau_hinh.dat_chung({"danh_sach_map": cac_map + [ten_map]})
        self.bien_map_moi.set("")
        self.nap_ds_map()
        self.in_log(f"Đã thêm map {ten_map} vào danh sách")

    def xoa_map(self):
        chon = self.ds_map.curselection()
        if not chon:
            return
        cac_map = self.cac_map()
        ten_map = cac_map.pop(chon[0])
        cau_hinh.dat_chung({"danh_sach_map": cac_map})
        self.nap_ds_map()
        self.in_log(f"Đã xóa map {ten_map} khỏi danh sách (các mốc đang dùng map này vẫn giữ nguyên)")

    def _tao_tab_cai_dat(self, so_tay):
        tab = self.tab_cai_dat = self._tab_cuon(so_tay, "Cài đặt")
        chung = cau_hinh.chung()
        self.bien_cai_dat_game = {}
        for khoa, nhan, _ in CAI_DAT_GAME:
            self.bien_cai_dat_game[khoa] = tk.BooleanVar(value=chung[khoa])
            ttk.Checkbutton(tab, text=nhan, variable=self.bien_cai_dat_game[khoa],
                            command=lambda khoa=khoa: self.doi_cai_dat_game(khoa)).pack(anchor="w")
        khung_scale = ttk.Frame(tab)
        khung_scale.pack(anchor="w", pady=(2, 0))
        self.bien_scale = {
            "scale_rong": tk.StringVar(value=str(chung.get("scale_rong", 800))),
            "scale_cao": tk.StringVar(value=str(chung.get("scale_cao", 600))),
        }
        ttk.Label(khung_scale, text="Độ phân giải rộng").pack(side="left")
        sb_rong = ttk.Spinbox(
            khung_scale, from_=cai_dat_game.DO_PHAN_GIAI_RONG_MIN, to=cai_dat_game.DO_PHAN_GIAI_RONG_MAX,
            width=5, textvariable=self.bien_scale["scale_rong"], command=self.luu_cai_dat_scale)
        sb_rong.pack(side="left", padx=(4, 0))
        ttk.Label(khung_scale, text="× cao").pack(side="left", padx=(8, 0))
        sb_cao = ttk.Spinbox(
            khung_scale, from_=cai_dat_game.DO_PHAN_GIAI_CAO_MIN, to=cai_dat_game.DO_PHAN_GIAI_CAO_MAX,
            width=5, textvariable=self.bien_scale["scale_cao"], command=self.luu_cai_dat_scale)
        sb_cao.pack(side="left", padx=(4, 0))
        for sb in (sb_rong, sb_cao):
            sb.bind("<FocusOut>", lambda _e: self.luu_cai_dat_scale())
            sb.bind("<Return>", lambda _e: self.luu_cai_dat_scale())
        khung_fps = ttk.Frame(tab)
        khung_fps.pack(anchor="w", pady=(4, 0))
        self.bien_fps = {k: tk.StringVar(value=str(chung[k])) for k in ("fps_max", "fps_front", "fps_back")}
        nhan_fps = (("fps_max", "FPS tối đa"), ("fps_front", "FPS khi focus"), ("fps_back", "FPS khi nền / ẩn"))
        for cot, (khoa, nhan) in enumerate(nhan_fps):
            ttk.Label(khung_fps, text=nhan).grid(row=0, column=cot * 2, sticky="w", padx=(0 if cot == 0 else 8, 4))
            sb = ttk.Spinbox(
                khung_fps, from_=cai_dat_game.FPS_MIN, to=cai_dat_game.FPS_MAX, width=4,
                textvariable=self.bien_fps[khoa], command=self.luu_cai_dat_fps)
            sb.grid(row=0, column=cot * 2 + 1, sticky="w")
            sb.bind("<FocusOut>", lambda _e: self.luu_cai_dat_fps())
            sb.bind("<Return>", lambda _e: self.luu_cai_dat_fps())
        mac = cai_dat_game.FPS_MAC_DINH
        ttk.Label(
            tab,
            text=(
                f"Giới hạn: rộng {cai_dat_game.DO_PHAN_GIAI_RONG_MIN}–{cai_dat_game.DO_PHAN_GIAI_RONG_MAX}, "
                f"cao {cai_dat_game.DO_PHAN_GIAI_CAO_MIN}–{cai_dat_game.DO_PHAN_GIAI_CAO_MAX} "
                f"(mặc định {cai_dat_game.DO_PHAN_GIAI_RONG_MAC_DINH}×{cai_dat_game.DO_PHAN_GIAI_CAO_MAC_DINH}); "
                f"mỗi ô FPS {cai_dat_game.FPS_MIN}–{cai_dat_game.FPS_MAX} "
                f"(mặc định {mac['fps_max']} / {mac['fps_front']} / {mac['fps_back']}). "
                "Không cần nút Lưu: đổi số rồi Tab/click ra hoặc Enter — tự ghi cau_hinh.json; "
                "nếu đã bật «Tự scale…» hoặc «Giảm đồ họa + FPS» và nhân vật đang trong game thì áp lại ngay."
            ),
            foreground="gray",
            wraplength=self.px(DOAN_WRAP_GHI_CHU),
            justify="left",
        ).pack(anchor="w", pady=(2, 0))
        ttk.Label(tab, text="Âm thanh: như Duyệt Cài đặt âm thanh. Đồ họa: như Duyệt Thiết lập hiển thị (Thấp/Không, "
                            "tắt địa hình/nhân vật cao cấp, số mô hình) + các biến View_* (hiệu ứng, thời tiết…) "
                            "trong game và trong Bin/System.cfg, Accounts/*.pfc trước khi mở Game.exe; "
                            "System_MaxFPS* (FPS nền thấp khi mất focus hoặc ẩn cửa sổ AutoHoc). "
                            "Không đổi gamma, chất lượng màu 16 bit (yszl), đồng bộ dọc. "
                            "Scale độ phân giải: ô rộng × cao (vd 800×600, 1024×768); ghi View_Resoution + bỏ "
                            "FULLSCREEN (cfg trước khi mở game), áp Lua và thu cửa sổ client; độ phân giải render "
                            "đôi khi cần vào lại game. Cửa sổ nhỏ hơn = ít pixel vẽ hơn (nhẹ GPU/VRAM, tiết kiệm "
                            "một phần CPU khi nhiều cửa sổ). Tắt tùy chọn thì không tự bật lại. Game đang mở trước "
                            "khi bật: bật lại checkbox hoặc vào lại game. "
                            "Tắt hết hiệu ứng: ép áp lại ViewSetup + View_* mỗi ~10 giây và khi đổi map "
                            "(thần khí / trang phục gắn particle phía server có thể vẫn sáng nhẹ).",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(4, 0))
        self._tao_khung_telegram(tab)

    def _tao_khung_telegram(self, tab):
        kn = bao_cao_telegram.doc()
        ten_mac = kn["ten_may"] or socket.gethostname()[:40]
        khung = ttk.LabelFrame(tab, text="Báo cáo Telegram", padding=6)
        khung.pack(fill="x", pady=(8, 0))
        self.bien_tele_bat = tk.BooleanVar(value=kn["bat"])
        self.bien_tele_ten = tk.StringVar(value=ten_mac)
        self.bien_tele_dia_chi = tk.StringVar(value=kn["dia_chi"])
        self.bien_tele_ma = tk.StringVar(value=kn["ma_ket_noi"])
        ttk.Checkbutton(khung, text="Bật gửi báo cáo tới bot quản lý",
                        variable=self.bien_tele_bat,
                        command=lambda: self._luu_ket_noi_telegram(im_lang=False)).pack(anchor="w")
        o = ttk.Frame(khung)
        o.pack(fill="x", pady=(4, 0))
        self._o_tele = []
        for hang, (nhan, bien, an) in enumerate((
                ("Tên máy", self.bien_tele_ten, ""),
                ("Địa chỉ bot quản lý", self.bien_tele_dia_chi, ""),
                ("Mã bí mật", self.bien_tele_ma, "*"),
        )):
            ttk.Label(o, text=nhan).grid(row=hang, column=0, sticky="w", pady=1, padx=(0, 6))
            ent = ttk.Entry(o, textvariable=bien, width=42, show=an)
            ent.grid(row=hang, column=1, sticky="w")
            self._o_tele.append(ent)
        for ent in self._o_tele:
            ent.bind("<FocusOut>", lambda _e: self._luu_ket_noi_telegram(im_lang=False))
            ent.bind("<Return>", lambda _e: self._luu_ket_noi_telegram(im_lang=False))
        nut = ttk.Frame(khung)
        nut.pack(anchor="w", pady=(6, 0))
        ttk.Button(nut, text="Kết nối ngay", command=self.ket_noi_telegram_ngay).pack(side="left")
        if bao_cao_telegram.tim_chay_bot_quan_ly():
            ttk.Button(nut, text="Chạy bot quản lý (máy chủ)", command=self.chay_bot_quan_ly_tu_gui).pack(
                side="left", padx=(8, 0))
        ttk.Button(
            nut, text="Mã máy mới (clone VM)",
            command=self._lam_moi_id_may_telegram,
        ).pack(side="left", padx=(8, 0))
        ttk.Label(
            khung,
            text="Người dùng: điền 3 ô → bấm «Kết nối ngay» (tự bật gửi, lưu, gửi thử). "
                 "Clone/copy cấu hình sang VM khác: mỗi VM bấm «Mã máy mới» một lần rồi Kết nối ngay. "
                 "Địa chỉ do admin gửi (IP hoặc https://….trycloudflare.com); mã trùng trên máy chủ. "
                 "Máy chủ: bấm «Chạy bot quản lý» một lần, giữ cửa sổ CMD mở.",
            foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left",
        ).pack(anchor="w", pady=(4, 0))
        self.nhan_tele_da_luu = ttk.Label(khung, text="", foreground="gray")
        self.nhan_tele_da_luu.pack(anchor="w")

    def _doc_o_telegram(self):
        return bao_cao_telegram.doc_tu_dict({
            "bat": self.bien_tele_bat.get(),
            "ten_may": self.bien_tele_ten.get(),
            "dia_chi": self.bien_tele_dia_chi.get(),
            "ma_ket_noi": self.bien_tele_ma.get(),
        })

    def _cap_nhat_o_telegram_tu_cau(self, cau):
        if cau["dia_chi"] and cau["dia_chi"] != self.bien_tele_dia_chi.get():
            self.bien_tele_dia_chi.set(cau["dia_chi"])

    def _luu_ket_noi_telegram(self, im_lang=False):
        truoc = bao_cao_telegram.doc()
        cau = self._doc_o_telegram()
        self._cap_nhat_o_telegram_tu_cau(cau)
        if not cau["bat"]:
            ban = bao_cao_telegram.doc_tu_dict(cau)
            bao_cao_telegram.luu(ban)
            self._go_bao_doi_ten_may(truoc, ban)
            self._bat_bao_cao_neu_can()
            self.nhan_tele_da_luu.configure(text="Đã lưu (chưa bật gửi báo cáo).")
            return True
        try:
            cau = bao_cao_telegram.kiem_tra(cau)
        except ValueError as loi:
            if im_lang:
                messagebox.showerror("Báo cáo Telegram", str(loi), parent=self.root)
            else:
                self.nhan_tele_da_luu.configure(text=str(loi))
            return False
        bao_cao_telegram.luu(cau)
        self._go_bao_doi_ten_may(truoc, cau)
        self._bat_bao_cao_neu_can()
        goi_y = "Đã lưu — đang gửi báo cáo." if cau["bat"] else "Đã lưu."
        self.nhan_tele_da_luu.configure(text=goi_y)
        if im_lang:
            self.in_log(f"Báo cáo Telegram: {goi_y}")
        return True

    def _dam_bao_luong_bao_cao(self):
        if self.luong_bao_cao is None:
            self.luong_bao_cao = bao_cao_telegram.LuongBaoCao(
                bao_cao_telegram.doc, lambda chu: self.hang_doi.put(("log", chu)))
        return self.luong_bao_cao

    def _bat_bao_cao_neu_can(self):
        luong = self._dam_bao_luong_bao_cao()
        cau = bao_cao_telegram.doc()
        if not cau["bat"]:
            if luong.dang_chay():
                luong.dung()
            return
        try:
            bao_cao_telegram.kiem_tra(cau)
        except ValueError as loi:
            if luong.dang_chay():
                luong.dung()
            self.in_log(f"Báo cáo Telegram chưa bật: {loi}")
            return
        luong.cap_nhat_snapshot(self._dung_snapshot_telegram())
        if not luong.dang_chay():
            luong.bat()

    def ket_noi_telegram_ngay(self):
        """Một nút cho user: bật gửi, lưu, gửi thử, bật luồng báo cáo."""
        self.bien_tele_bat.set(True)
        cau = self._doc_o_telegram()
        if bao_cao_telegram.hub_dang_nghe(cau.get("dia_chi")) is False:
            goi_y = (
                "Máy chủ chưa chạy bot quản lý (không mở được cổng báo cáo).\n\n"
                "Nếu đây là máy chủ: bấm «Chạy bot quản lý» trước, rồi «Kết nối ngay» lại.\n"
                "Nếu là máy farm: hỏi admin địa chỉ + bảo admin bật bot trên máy chủ."
            )
            if not messagebox.askyesno("Báo cáo Telegram", goi_y + "\n\nVẫn thử gửi?", parent=self.root):
                return
        self.thu_ket_noi_telegram()

    def chay_bot_quan_ly_tu_gui(self):
        bat = bao_cao_telegram.tim_chay_bot_quan_ly()
        if not bat:
            messagebox.showerror(
                "Báo cáo Telegram",
                "Không thấy ChayBotQuanLy.bat — chỉ dùng trên máy chủ đã cài bot_quan_ly.",
                parent=self.root)
            return
        try:
            os.startfile(bat)
        except OSError as loi:
            messagebox.showerror("Báo cáo Telegram", f"Không mở được: {loi}", parent=self.root)
            return
        self.in_log("Đã mở bot quản lý Telegram (cửa sổ CMD — giữ mở).")
        self.nhan_tele_da_luu.configure(
            text="Đã mở bot quản lý. Chờ vài giây rồi bấm «Kết nối ngay».")

    def thu_ket_noi_telegram(self):
        if not self._luu_ket_noi_telegram(im_lang=True):
            return
        cau = bao_cao_telegram.doc()
        try:
            cau = bao_cao_telegram.kiem_tra(cau, bat_buoc=True)
        except ValueError as loi:
            messagebox.showerror("Báo cáo Telegram", str(loi), parent=self.root)
            return
        snap = self._dung_snapshot_telegram()
        snap["ten_may"] = cau["ten_may"]
        try:
            bao_cao_telegram.gui_bao_cao(cau["dia_chi"], cau["ma_ket_noi"], snap, timeout=10)
        except bao_cao_telegram.LoiGui as loi:
            messagebox.showerror(
                "Báo cáo Telegram",
                f"Không gửi được: {loi}\n\nMáy chủ phải đang chạy bot quản lý.",
                parent=self.root)
            return
        self._bat_bao_cao_neu_can()
        messagebox.showinfo(
            "Báo cáo Telegram",
            "Đã kết nối và gửi báo cáo.\nTrên Telegram (bot của admin) gõ: /ds hoặc /status",
            parent=self.root)

    def _lam_moi_id_may_telegram(self):
        if not messagebox.askyesno(
                "Mã máy mới",
                "Dùng khi clone VM / copy ket_noi_telegram.json — hub sẽ coi đây là máy riêng.\n\n"
                "Tiếp tục?",
                parent=self.root):
            return
        moi = bao_cao_telegram.lam_moi_id_may()
        self.in_log(f"Báo cáo Telegram: mã máy mới {moi[:8]}… — bấm Kết nối ngay")
        self.nhan_tele_da_luu.configure(text="Đã tạo mã máy mới — bấm «Kết nối ngay».")

    def _go_bao_doi_ten_may(self, truoc, moi):
        ten_cu = (truoc.get("ten_may") or "").strip()
        ten_moi = (moi.get("ten_may") or "").strip()
        if not ten_cu or not ten_moi or ten_cu == ten_moi:
            return
        if not moi.get("dia_chi") or not str(moi.get("ma_ket_noi") or "").strip():
            return
        snap = self._dung_snapshot_telegram(ten_may_cu=ten_cu)
        try:
            bao_cao_telegram.gui_bao_cao(moi["dia_chi"], moi["ma_ket_noi"], snap, timeout=8)
            self.in_log(f"Báo cáo Telegram: đổi tên «{ten_cu}» → «{ten_moi}» (đã gỡ tên cũ trên bot)")
        except bao_cao_telegram.LoiGui as loi:
            self.in_log(f"Báo cáo Telegram: không gỡ được tên cũ «{ten_cu}»: {loi}")

    def _dung_snapshot_telegram(self, tat=False, ten_may_cu=None):
        cau = bao_cao_telegram.doc()
        ten = (cau["ten_may"] or self.bien_tele_ten.get() or socket.gethostname())[:40]
        return bao_cao_telegram.hop_snapshot(
            ten,
            time.time() - self._luc_mo_auto,
            self._cua_so_telegram(),
            self._acc_telegram(),
            self._chu_xoay_vong(),
            tat=tat,
            id_may=cau["id_may"],
            ten_may_cu=ten_may_cu or "",
        )

    def _chu_xoay_vong(self):
        nhan = getattr(self, "nhan_xoay_vong", None)
        if nhan is None:
            return ""
        try:
            return nhan.cget("text") or ""
        except tk.TclError:
            return ""

    def _cua_so_telegram(self):
        ds = []
        for hwnd, luong in self.cac_luong.items():
            tt = self.thong_tin.get(hwnd) or {}
            loi = self.loi.get(hwnd) or ""
            co_tt = bool(luong.ten and tt)
            bat = False
            if luong.ten:
                try:
                    bat = self._cau_nv_cho_bang(luong.ten)[0]
                except (KeyError, TypeError):
                    bat = False
            mo_ta = bao_cao_telegram.mo_ta_auto(
                bool(loi), co_tt,
                (luong.trang_thai or {}).get("mo_ta", ""),
                getattr(luong, "mo_ta_chien_dau", "") or "",
                getattr(luong, "mo_ta_auto_click", "") or "",
                bat,
            )
            doi = self.doi_hinh_nhom.get(hwnd)
            thanh_vien = []
            if isinstance(doi, (list, tuple)) and len(doi) >= 2 and isinstance(doi[1], (list, tuple)):
                thanh_vien = [str(x) for x in doi[1] if x]
            luot = None
            if luong.ten:
                try:
                    luot = so_luot_hom_nay(cau_hinh.cua_nhan_vat(luong.ten))
                except (KeyError, TypeError):
                    luot = None
            ds.append(bao_cao_telegram.cua_so_bao_cao(
                ten=tt.get("ten") or luong.ten or "",
                tai_khoan=tt.get("tai_khoan") or luong.tai_khoan or "",
                map=tt.get("map") or "",
                hp=tt.get("hp") if tt else None,
                level=tt.get("level") if tt else None,
                mon_phai=tt.get("mon_phai") or getattr(luong, "mon_phai", "") or "",
                trong_game=bool(getattr(luong, "dang_trong_game", False)),
                mo_ta=mo_ta,
                loi=str(loi) if loi else "",
                nhom=thanh_vien,
                mo_ta_nhom=self.trang_thai_nhom.get(hwnd) or "",
                luot_hom_nay=luot,
            ))
        return ds

    def _luong_online_tai_khoan(self, ten, nhan_vat):
        theo_tk, theo_ten = {}, {}
        for luong in self.cac_luong.values():
            if luong.tai_khoan:
                theo_tk.setdefault(luong.tai_khoan.lower(), luong)
        for luong in self.cac_luong.values():
            if luong.tai_khoan:
                continue
            ten_cua = luong.ten or ten_trong_tieu_de(luong.hwnd)
            if ten_cua:
                theo_ten.setdefault(chuan_hoa(ten_cua), luong)
        return theo_tk.get((ten or "").lower()) or theo_ten.get(chuan_hoa(nhan_vat or ""))

    def _acc_telegram(self):
        cai = cau_hinh.doc_tai_khoan()
        acc = []
        for loai, khoa in (("pho_ban", cau_hinh.KHOA_TK_PHO_BAN), ("train", cau_hinh.KHOA_TK_TRAIN)):
            for tk in cai.get(khoa) or []:
                ten = (tk.get("ten_dang_nhap") or "").strip()
                if not ten:
                    continue
                luong = self._luong_online_tai_khoan(ten, tk.get("nhan_vat"))
                ten_online = ""
                if luong:
                    ten_online = luong.ten or ten_trong_tieu_de(luong.hwnd) or ten
                mo_ta_luong = self.trang_thai_tai_khoan.get(ten, "")
                acc.append(bao_cao_telegram.acc_bao_cao(
                    ten, loai, tk.get("nhan_vat") or "", bool(tk.get("bat")),
                    bao_cao_telegram.trang_thai_acc(
                        luong is not None, ten_online,
                        ten in self.cac_luong_dang_nhap, mo_ta_luong,
                        ten in self.tai_khoan_tam_dung, mo_ta_luong,
                        self._tu_dang_nhap_khi_diss(tk),
                    ),
                ))
        return acc

    def _cap_nhat_snapshot_telegram(self):
        luong = self.luong_bao_cao
        if luong is None or not luong.dang_chay():
            return
        bay_gio = time.monotonic()
        if bay_gio - self._luc_snapshot_tele < 5:
            return
        self._luc_snapshot_tele = bay_gio
        luong.cap_nhat_snapshot(self._dung_snapshot_telegram())

    def _gui_tat_telegram(self):
        luong = self.luong_bao_cao
        if luong is None:
            return
        try:
            snap = self._dung_snapshot_telegram(tat=True)
        except Exception as loi:
            self.in_log(f"Không dựng được báo cáo lúc tắt: {loi}")
            luong.dung()
            return
        luong.gui_tat(snap)

    def luu_cai_dat_fps(self):
        try:
            gia_tri = {k: so_nguyen(self.bien_fps[k].get(), k) for k in self.bien_fps}
        except ValueError as loi:
            messagebox.showerror("Cài đặt chưa đúng", str(loi))
            return False
        for k, v in gia_tri.items():
            if not cai_dat_game.FPS_MIN <= v <= cai_dat_game.FPS_MAX:
                messagebox.showerror(
                    "Cài đặt chưa đúng",
                    f"{k}: từ {cai_dat_game.FPS_MIN} tới {cai_dat_game.FPS_MAX}")
                return False
        cau_hinh.dat_chung(gia_tri)
        if cau_hinh.chung().get("giam_do_hoa"):
            thu_muc = (cau_hinh.doc_tai_khoan().get("thu_muc_game") or "").strip()
            if thu_muc and cau_hinh.la_thu_muc_game(thu_muc):
                try:
                    so = cai_dat_game.chuan_bi_thu_muc_game(thu_muc)
                    if so:
                        self.in_log(f"Đã cập nhật {so} dòng View_*/FPS trong cfg/pfc game")
                except OSError:
                    pass
            for luong in self.cac_luong.values():
                luong.da_cai_dat_game.discard("giam_do_hoa")
                if luong.ten and luong.dang_trong_game:
                    luong.cai_dat_game(cau_hinh.chung())
        return True

    def luu_cai_dat_scale(self):
        try:
            rong = so_nguyen(self.bien_scale["scale_rong"].get(), "Độ phân giải rộng")
            cao = so_nguyen(self.bien_scale["scale_cao"].get(), "Độ phân giải cao")
        except ValueError as loi:
            messagebox.showerror("Cài đặt chưa đúng", str(loi))
            return False
        if not cai_dat_game.DO_PHAN_GIAI_RONG_MIN <= rong <= cai_dat_game.DO_PHAN_GIAI_RONG_MAX:
            messagebox.showerror(
                "Cài đặt chưa đúng",
                f"Rộng: từ {cai_dat_game.DO_PHAN_GIAI_RONG_MIN} tới {cai_dat_game.DO_PHAN_GIAI_RONG_MAX}")
            return False
        if not cai_dat_game.DO_PHAN_GIAI_CAO_MIN <= cao <= cai_dat_game.DO_PHAN_GIAI_CAO_MAX:
            messagebox.showerror(
                "Cài đặt chưa đúng",
                f"Cao: từ {cai_dat_game.DO_PHAN_GIAI_CAO_MIN} tới {cai_dat_game.DO_PHAN_GIAI_CAO_MAX}")
            return False
        cau_hinh.dat_chung({"scale_rong": rong, "scale_cao": cao})
        self.bien_scale["scale_rong"].set(str(rong))
        self.bien_scale["scale_cao"].set(str(cao))
        if not cau_hinh.chung().get("scale_800x600"):
            return True
        thu_muc = (cau_hinh.doc_tai_khoan().get("thu_muc_game") or "").strip()
        if thu_muc and cau_hinh.la_thu_muc_game(thu_muc):
            try:
                so = cai_dat_game.chuan_bi_thu_muc_game(thu_muc)
                if so:
                    self.in_log(f"Đã cập nhật {so} dòng View_*/độ phân giải trong cfg/pfc game")
            except OSError:
                pass
        for luong in self.cac_luong.values():
            luong.da_cai_dat_game.discard("scale_800x600")
            if luong.ten and luong.dang_trong_game:
                luong.cai_dat_game(cau_hinh.chung())
        return True

    def doi_cai_dat_game(self, khoa):
        bat = self.bien_cai_dat_game[khoa].get()
        cau_hinh.dat_chung({khoa: bat})
        nhan = next(nhan for k, nhan, _ in CAI_DAT_GAME if k == khoa)
        self.in_log(f"{'BẬT' if bat else 'TẮT'}: {nhan}"
                    + (" (các game đang mở cũng làm ngay)" if bat else " (không tự bật lại những gì đã đổi)"))
        if bat:
            chung = cau_hinh.chung()
            if khoa in ("giam_do_hoa", "tat_het_hieu_ung", "scale_800x600"):
                thu_muc = (cau_hinh.doc_tai_khoan().get("thu_muc_game") or "").strip()
                if thu_muc and cau_hinh.la_thu_muc_game(thu_muc):
                    try:
                        so = cai_dat_game.chuan_bi_thu_muc_game(thu_muc, chung)
                        if so:
                            self.in_log(f"Đã cập nhật {so} dòng cfg/pfc game")
                    except OSError:
                        pass
            for luong in self.cac_luong.values():
                luong.da_cai_dat_game.discard(khoa)
                if luong.ten and luong.dang_trong_game:
                    luong.cai_dat_game(chung)
                    if khoa == "tat_het_hieu_ung":
                        luong.duy_tri_hieu_ung(chung, doi_map=True)

    def _tao_tab_chien_dau(self, so_tay):
        tab = self._tab_cuon(so_tay, "Chiến đấu")
        self.nhan_chien_dau = ttk.Label(tab, text="Chọn một nhân vật trong danh sách để chỉnh cài đặt",
                                        font=("Segoe UI", 9, "bold"))
        self.nhan_chien_dau.pack(anchor="w")
        khung = ttk.LabelFrame(tab, text="Tự đánh", padding=8)
        khung.pack(fill="x", pady=(4, 0))
        self.bien_cd = {khoa: tk.BooleanVar() for khoa in CAC_O_TICH_CHIEN_DAU}
        self.bien_cd.update({khoa: tk.StringVar()
                             for khoa in ("ban_kinh", "x", "y", "so_quai_lua", "ten_key", "phan_tram_buff",
                                          "phan_tram_an_don", "hoan_hi_toi_thieu")})
        self.map_diem_dang_sua = ""

        def o_tich(dong, khoa, chu):
            ttk.Checkbutton(khung, text=chu, variable=self.bien_cd[khoa], command=self.luu_chien_dau).grid(
                row=dong, column=0, sticky="w", pady=2)
            phu = ttk.Frame(khung)
            phu.grid(row=dong, column=1, sticky="w", padx=(8, 0))
            return phu

        phu = o_tich(0, "bat", "Tự động đánh")
        ttk.Label(phu, text="Bán kính").pack(side="left")
        ttk.Spinbox(phu, from_=1, to=60, textvariable=self.bien_cd["ban_kinh"], width=4).pack(side="left", padx=4)
        phu = o_tich(1, "quanh_diem", "Quanh")
        ttk.Label(phu, text="[").pack(side="left")
        ttk.Entry(phu, textvariable=self.bien_cd["x"], width=5).pack(side="left")
        ttk.Label(phu, text=",").pack(side="left")
        ttk.Entry(phu, textvariable=self.bien_cd["y"], width=5).pack(side="left")
        ttk.Label(phu, text="]").pack(side="left")
        self.nhan_map_diem = ttk.Label(phu, text="", foreground="gray")
        self.nhan_map_diem.pack(side="left", padx=4)
        ttk.Button(phu, text="Lấy vị trí hiện tại", command=self.lay_vi_tri_chien_dau).pack(side="left", padx=4)
        o_tich(2, "dung_f1", "Dùng F1")
        phu = o_tich(3, "lua_quai", "Lùa Quái")
        ttk.Label(phu, text="Gom").pack(side="left")
        ttk.Spinbox(phu, from_=1, to=20, textvariable=self.bien_cd["so_quai_lua"], width=4).pack(side="left", padx=4)
        ttk.Label(phu, text="con rồi mới đánh").pack(side="left")
        phu = o_tich(4, "danh_theo_key", "Đánh theo Key")
        ttk.Label(phu, text="Key").pack(side="left")
        self.chon_key = ttk.Combobox(phu, textvariable=self.bien_cd["ten_key"], width=18, state="readonly",
                                     postcommand=self._nap_ds_key)
        self.chon_key.pack(side="left", padx=4)
        self.chon_key.bind("<<ComboboxSelected>>", lambda _: self.luu_chien_dau())
        ttk.Label(phu, text="để trống = trưởng nhóm ở tab Nhóm", foreground="gray").pack(side="left", padx=4)
        o_tich(5, "dung_skill_pet", "Dùng Skill Pet")
        phu = o_tich(6, "xuong_thu", "Xuống thú cưỡi")
        ttk.Label(phu, text="khi bắt đầu đánh (thành thị không có quái nên không xuống)",
                  foreground="gray").pack(side="left")
        phu = o_tich(7, "nhat_do", "Tự nhặt túi đồ")
        ttk.Label(phu, text="khi không có buff Càn Khôn Hồ: chạy tới túi đồ trong bán kính đánh rồi nhặt",
                  foreground="gray").pack(side="left")
        khung_tu_danh = khung

        self.khung_buff = khung = ttk.LabelFrame(tab, text="Nga My - Buff máu", padding=8)
        dong = ttk.Frame(khung)
        dong.pack(anchor="w")
        ttk.Checkbutton(dong, text="Buff máu khi đồng đội / mình còn dưới", variable=self.bien_cd["buff_mau"],
                        command=self.luu_chien_dau).pack(side="left")
        o = ttk.Spinbox(dong, from_=1, to=99, textvariable=self.bien_cd["phan_tram_buff"], width=4,
                        command=self.luu_chien_dau)
        o.pack(side="left", padx=4)
        o.bind("<Return>", lambda _: self.luu_chien_dau())
        ttk.Label(dong, text="% máu").pack(side="left")
        ttk.Label(khung, text=f"Chọn người máu thấp nhất (người cùng nhóm hoặc trong danh sách đồng minh đang thấy "
                              f"được, hoặc mình) rồi dùng thẳng "
                              f"kỹ năng {TEN_KY_NANG_BUFF_MAU}; không có kỹ năng này thì bấm F{PHIM_BUFF_DU_PHONG}. "
                              "Chạy cả khi không bật Tự động đánh.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(4, 0))
        self.khung_tu_danh = khung_tu_danh

        khung = ttk.LabelFrame(tab, text="Trân thú", padding=8)
        khung.pack(fill="x", pady=(6, 0))
        dong = ttk.Frame(khung)
        dong.pack(anchor="w")
        ttk.Checkbutton(dong, text="Tự xuất chiến trân thú, hoan hỉ dưới",
                        variable=self.bien_cd["xuat_chien_tran_thu"], command=self.luu_chien_dau).pack(side="left")
        o = ttk.Spinbox(dong, from_=1, to=100, textvariable=self.bien_cd["hoan_hi_toi_thieu"], width=4,
                        command=self.luu_chien_dau)
        o.pack(side="left", padx=4)
        o.bind("<Return>", lambda _: self.luu_chien_dau())
        ttk.Label(dong, text="thì bấm Ăn").pack(side="left")
        ttk.Label(khung, text="Trân thú chưa xuất chiến thì gọi ra (có nhiều con thì gọi con cấp cao nhất). Hoan hỉ "
                              "dưới mức đặt thì bấm Ăn tới khi đủ (cả khi trân thú đang xuất chiến). Chạy cả khi "
                              "không bật Tự động đánh.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(4, 0))

        khung = ttk.LabelFrame(tab, text="Tăng cấp", padding=8)
        khung.pack(fill="x", pady=(6, 0))
        ttk.Checkbutton(khung, text="Tự Động Tăng Cấp", variable=self.bien_cd["tu_tang_cap"],
                        command=self.luu_chien_dau).pack(anchor="w")
        ttk.Label(khung, text="Đủ kinh nghiệm thì tự bấm Thăng cấp (như nút ở bảng nhân vật Alt+C). Mặc định bật cho "
                              "mọi nhân vật; chạy cả khi không tích ô Auto / không bật Tự động đánh.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(4, 0))

        khung = ttk.LabelFrame(tab, text="Hồi máu", padding=8)
        khung.pack(fill="x", pady=(6, 0))
        ttk.Checkbutton(khung, text=f"Máu dưới {PHAN_TRAM_VE_TRI_LIEU}% thì tự về Đại Lý trị liệu",
                        variable=self.bien_cd["ve_tri_lieu"], command=self.luu_chien_dau).pack(anchor="w")
        ttk.Label(khung, text="Còn sống mà máu dưới 20%: bấm kỹ năng Quay về Đại Lý thành, rồi tới NPC Trị Liệu "
                              "(163, 147) chọn «Trị liệu». Mặc định bật cho mọi nhân vật. Không về khi đang trong "
                              "phó bản (Phiêu Miểu Phong, Lôi đài sinh tử, Tặc Khấu) hoặc đang theo đội / đi Ác Tặc. "
                              "Đã ở Đại Lý thì chỉ trị liệu, không bấm Về thành.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(4, 0))

        khung = ttk.LabelFrame(tab, text="Khi bật PK đội / PK cá nhân", padding=8)
        khung.pack(fill="x", pady=(6, 0))
        ttk.Checkbutton(khung, text="Bật PK: có người chơi thì đánh người trước quái, cả nhóm đánh theo trưởng nhóm",
                        variable=self.bien_cd["uu_tien_nguoi_choi"], command=self.luu_chien_dau).pack(anchor="w")
        dong = ttk.Frame(khung)
        dong.pack(anchor="w", pady=(4, 0))
        ttk.Checkbutton(dong, text="Bị người chơi đánh mà máu mình dưới", variable=self.bien_cd["an_don"],
                        command=self.luu_chien_dau).pack(side="left")
        o = ttk.Spinbox(dong, from_=1, to=99, textvariable=self.bien_cd["phan_tram_an_don"], width=4,
                        command=self.luu_chien_dau)
        o.pack(side="left", padx=4)
        o.bind("<Return>", lambda _: self.luu_chien_dau())
        ttk.Label(dong, text=f"% thì dùng {TEN_KY_NANG_AN_DON}").pack(side="left")
        ttk.Label(khung, text=f"Đang ẩn thân thì không đánh / buff (sẽ bị lộ), chờ máu hồi tới "
                              f"{MAU_HET_AN_THAN * 100:.0f}% hoặc hết ẩn thân rồi đánh tiếp.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w")

        khung = ttk.LabelFrame(tab, text="Đồng minh - không PK (dùng chung cho mọi nhân vật)", padding=8)
        khung.pack(fill="x", pady=(6, 0))
        self._tao_ds_ten(khung, "dong_minh", "Đồng minh (white list)", "danh sách đồng minh không PK")

        khung = ttk.LabelFrame(tab, text="Tự dùng kỹ năng (ô trên thanh kỹ năng)", padding=8)
        khung.pack(fill="x", pady=(6, 0))
        self.bien_phim_skill = {phim: tk.BooleanVar() for phim in CAC_PHIM_SKILL}
        for cot, phim in enumerate(CAC_PHIM_SKILL):
            ttk.Checkbutton(khung, text=f"F{phim}", variable=self.bien_phim_skill[phim],
                            command=self.luu_chien_dau).grid(row=0, column=cot, sticky="w", padx=(0, 6))

        nut = ttk.Frame(tab)
        nut.pack(fill="x", pady=(8, 0))
        ttk.Button(nut, text="Lưu", command=self.luu_chien_dau).pack(side="left")
        ttk.Button(nut, text="Áp dụng cho tất cả", command=self.ap_dung_chien_dau_tat_ca).pack(side="left", padx=4)
        ttk.Label(tab, text="Chỉ đánh khi nhân vật được tích ô Auto trong danh sách phía trên. "
                            "Tự động đánh: chọn quái gần nhất trong bán kính rồi đánh, chết thì sang con khác. "
                            "Quanh [x,y]: chỉ đánh quái quanh điểm đó (cùng map), hết quái thì chạy về điểm. "
                            "Dùng F1 / Tự dùng kỹ năng: khi đang đánh, mỗi giây bấm một ô, lần lượt F1 rồi các ô "
                            "F2-F10 đã tích (game không cho biết kỹ năng hồi chưa, ô chưa hồi thì bỏ qua lượt đó). "
                            "Đánh theo Key: đánh đúng con quái mà "
                            "nhân vật Key (trưởng nhóm) đang chọn, không xét bán kính; Key chưa chọn quái thì đánh "
                            "nốt con đang đánh rồi chờ; Key không có trong auto hoặc khác map thì tự đánh như "
                            "thường. Lùa Quái: đánh mỗi con một cái cho chúng đuổi theo, gom đủ số con rồi mới "
                            "đánh (nên để kỹ năng đánh lan ở F1). Dùng Skill Pet: dùng kỹ năng của trân thú đang "
                            "xuất chiến. NPC bị bỏ qua. Khi bật PK: thấy người chơi là đánh người, ưu tiên người "
                            "trưởng nhóm đang đánh, rồi kẻ đang đánh mình, rồi kẻ đang đánh người cùng nhóm, rồi "
                            "người chơi gần nhất; không đánh người cùng nhóm, nhân vật trong auto, danh sách đồng "
                            "minh ở trên và danh sách mời ở tab Nhóm; không còn người chơi thì đánh quái như thường. "
                            "Auto tạm ngừng đánh lúc dịch chuyển / chuyển sinh. Nếu "
                            "ChickenAuto cũng đang tự đánh nhân vật này thì tắt bên đó để hai auto không giành "
                            "mục tiêu.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(8, 0))

    def nap_form_chien_dau(self, ten):
        cd = cai_dat_chien_dau(cau_hinh.cua_nhan_vat(ten))
        self.nhan_chien_dau.configure(text=f"Cài đặt chiến đấu cho: {ten}")
        for khoa in CAC_O_TICH_CHIEN_DAU:
            self.bien_cd[khoa].set(cd[khoa])
        for khoa in ("ban_kinh", "so_quai_lua", "ten_key", "phan_tram_buff", "phan_tram_an_don", "hoan_hi_toi_thieu"):
            self.bien_cd[khoa].set(str(cd[khoa]))
        for phim, bien in self.bien_phim_skill.items():
            bien.set(phim in cd["cac_phim_skill"])
        self.bien_cd["x"].set(str(cd["diem"]["x"]))
        self.bien_cd["y"].set(str(cd["diem"]["y"]))
        self.map_diem_dang_sua = cd["diem"]["map"]
        self.nhan_map_diem.configure(text=self.map_diem_dang_sua)
        self.hien_khung_buff()

    def hien_khung_buff(self):
        """Khung Buff máu chỉ hiện khi nhân vật đang chọn là Nga My (hoặc đã bật buff, để còn tắt được)."""
        luong = self.luong_dang_chon()
        hien = (luong is not None and luong.mon_phai == MON_PHAI_NGA_MY) \
            or (self.ten_dang_sua is not None and self.bien_cd["buff_mau"].get())
        if hien and not self.khung_buff.winfo_manager():
            self.khung_buff.pack(fill="x", pady=(6, 0), after=self.khung_tu_danh)
        elif not hien and self.khung_buff.winfo_manager():
            self.khung_buff.pack_forget()

    def _nap_ds_key(self):
        ds = sorted({luong.ten for luong in self.cac_luong.values() if luong.ten and luong.ten != self.ten_dang_sua},
                    key=chuan_hoa)
        hien_tai = self.bien_cd["ten_key"].get()
        if hien_tai and hien_tai not in ds:
            ds.insert(0, hien_tai)
        self.chon_key.configure(values=[""] + ds)

    def lay_vi_tri_chien_dau(self):
        luong = self.luong_dang_chon()
        tt = self.thong_tin.get(luong.hwnd) if luong else None
        if tt is None:
            messagebox.showinfo("Lấy vị trí", "Chọn một nhân vật đang ở trong game")
            return
        self.bien_cd["x"].set(str(tt["x"]))
        self.bien_cd["y"].set(str(tt["y"]))
        self.map_diem_dang_sua = tt["map"]
        self.nhan_map_diem.configure(text=tt["map"])

    def doc_form_chien_dau(self):
        """Đọc tab Chiến đấu thành cài đặt chiến đấu. Sai dữ liệu thì báo ValueError."""
        cd = cai_dat_chien_dau(cau_hinh.cua_nhan_vat(self.ten_dang_sua))
        for khoa in CAC_O_TICH_CHIEN_DAU:
            cd[khoa] = self.bien_cd[khoa].get()
        cd["ban_kinh"] = so_nguyen(self.bien_cd["ban_kinh"].get(), "Bán kính")
        if not 1 <= cd["ban_kinh"] <= 60:
            raise ValueError("Bán kính phải từ 1 tới 60")
        cd["so_quai_lua"] = so_nguyen(self.bien_cd["so_quai_lua"].get(), "Số quái lùa")
        if not 1 <= cd["so_quai_lua"] <= 20:
            raise ValueError("Số quái lùa phải từ 1 tới 20")
        cd["ten_key"] = self.bien_cd["ten_key"].get().strip()
        cd["phan_tram_buff"] = so_nguyen(self.bien_cd["phan_tram_buff"].get(), "Phần trăm máu để buff")
        if not 1 <= cd["phan_tram_buff"] <= 99:
            raise ValueError("Phần trăm máu để buff phải từ 1 tới 99")
        cd["phan_tram_an_don"] = so_nguyen(self.bien_cd["phan_tram_an_don"].get(), "Phần trăm máu để ẩn độn")
        if not 1 <= cd["phan_tram_an_don"] <= 99:
            raise ValueError("Phần trăm máu để ẩn độn phải từ 1 tới 99")
        cd["hoan_hi_toi_thieu"] = so_nguyen(self.bien_cd["hoan_hi_toi_thieu"].get(), "Hoan hỉ tối thiểu của trân thú")
        if not 1 <= cd["hoan_hi_toi_thieu"] <= 100:
            raise ValueError("Hoan hỉ tối thiểu của trân thú phải từ 1 tới 100")
        cd["cac_phim_skill"] = [phim for phim, bien in self.bien_phim_skill.items() if bien.get()]
        diem = {"map": self.map_diem_dang_sua, "x": so_nguyen(self.bien_cd["x"].get(), "Tọa độ x"),
                "y": so_nguyen(self.bien_cd["y"].get(), "Tọa độ y")}
        if cd["quanh_diem"] and not diem["map"]:
            luong = self.luong_dang_chon()
            tt = self.thong_tin.get(luong.hwnd) if luong else None
            if tt is None:
                raise ValueError("Bấm \"Lấy vị trí hiện tại\" để chọn điểm đánh quanh")
            diem["map"] = tt["map"]
        cd["diem"] = diem
        return cd

    def luu_chien_dau(self):
        if self.ten_dang_sua is None:
            for bien in list(self.bien_cd.values()) + list(self.bien_phim_skill.values()):
                if isinstance(bien, tk.BooleanVar):
                    bien.set(False)
            messagebox.showinfo("Chiến đấu", "Chọn một nhân vật trong danh sách trước")
            return
        try:
            cd = self.doc_form_chien_dau()
        except ValueError as loi:
            messagebox.showerror("Cài đặt chưa đúng", str(loi))
            return
        cai_dat = cau_hinh.cua_nhan_vat(self.ten_dang_sua)
        cu = cai_dat_chien_dau(cai_dat)
        cai_dat["chien_dau"] = cd
        cau_hinh.dat_nhan_vat(self.ten_dang_sua, cai_dat)
        self.nap_form_chien_dau(self.ten_dang_sua)
        if cd == cu:
            return
        if (cd["buff_mau"], cd["phan_tram_buff"]) != (cu["buff_mau"], cu["phan_tram_buff"]):
            self.in_log(f"{self.ten_dang_sua}: " + (f"BẬT buff máu khi đồng đội / mình dưới {cd['phan_tram_buff']}%"
                                                    if cd["buff_mau"] else "TẮT buff máu")
                        + (" - chưa tích ô Auto nên chưa buff" if cd["buff_mau"] and not cai_dat["bat_auto"] else ""))
        if (cd["an_don"], cd["phan_tram_an_don"]) != (cu["an_don"], cu["phan_tram_an_don"]):
            self.in_log(f"{self.ten_dang_sua}: " + (f"BẬT dùng {TEN_KY_NANG_AN_DON} khi bị PK mà máu dưới "
                                                    f"{cd['phan_tram_an_don']}%" if cd["an_don"]
                                                    else f"TẮT dùng {TEN_KY_NANG_AN_DON}"))
        if (cd["xuat_chien_tran_thu"], cd["hoan_hi_toi_thieu"]) != (cu["xuat_chien_tran_thu"], cu["hoan_hi_toi_thieu"]):
            self.in_log(f"{self.ten_dang_sua}: " + (f"BẬT tự xuất chiến trân thú, hoan hỉ dưới "
                                                    f"{cd['hoan_hi_toi_thieu']} thì cho ăn" if cd["xuat_chien_tran_thu"]
                                                    else "TẮT tự xuất chiến trân thú")
                        + (" - chưa tích ô Auto nên chưa chạy" if cd["xuat_chien_tran_thu"] and not cai_dat["bat_auto"]
                           else ""))
        if cd["tu_tang_cap"] != cu["tu_tang_cap"]:
            self.in_log(f"{self.ten_dang_sua}: {'BẬT' if cd['tu_tang_cap'] else 'TẮT'} tự động tăng cấp")
        if cd["ve_tri_lieu"] != cu["ve_tri_lieu"]:
            self.in_log(f"{self.ten_dang_sua}: {'BẬT' if cd['ve_tri_lieu'] else 'TẮT'} về Đại Lý trị liệu khi máu dưới "
                        f"{PHAN_TRAM_VE_TRI_LIEU}%")
        rieng = ("buff_mau", "phan_tram_buff", "an_don", "phan_tram_an_don", "xuat_chien_tran_thu",
                 "hoan_hi_toi_thieu", "tu_tang_cap", "ve_tri_lieu")
        if dict(cd, **{khoa: cu[khoa] for khoa in rieng}) == cu:
            return
        chi_tiet = [f"bán kính {cd['ban_kinh']}"]
        if cd["quanh_diem"]:
            chi_tiet.append(f"quanh [{cd['diem']['x']},{cd['diem']['y']}] ở {cd['diem']['map']}")
        if cd["dung_f1"]:
            chi_tiet.append("dùng F1")
        if cd["cac_phim_skill"]:
            chi_tiet.append("kỹ năng " + " ".join(f"F{phim}" for phim in cd["cac_phim_skill"]))
        if cd["lua_quai"]:
            chi_tiet.append(f"lùa {cd['so_quai_lua']} con")
        if cd["danh_theo_key"]:
            chi_tiet.append(f"đánh theo Key {cd['ten_key'] or '(trưởng nhóm)'}")
        if cd["dung_skill_pet"]:
            chi_tiet.append("dùng skill pet")
        if cd["uu_tien_nguoi_choi"]:
            chi_tiet.append("bật PK thì ưu tiên đánh người chơi")
        if cd["xuong_thu"]:
            chi_tiet.append("xuống thú cưỡi khi đánh")
        if cd["nhat_do"]:
            chi_tiet.append("tự nhặt túi đồ khi không có Càn Khôn Hồ")
        self.in_log(f"{self.ten_dang_sua}: {'BẬT' if cd['bat'] else 'TẮT'} tự đánh"
                    + (" (" + ", ".join(chi_tiet) + ")" if cd["bat"] else "")
                    + (" - chưa tích ô Auto nên chưa đánh" if cd["bat"] and not cai_dat["bat_auto"] else ""))

    def ap_dung_chien_dau_tat_ca(self):
        """Chép cách đánh (không gồm bật/tắt và điểm Quanh) cho mọi nhân vật và làm mặc định cho nhân vật mới."""
        if self.ten_dang_sua is None:
            return
        try:
            cd = self.doc_form_chien_dau()
        except ValueError as loi:
            messagebox.showerror("Cài đặt chưa đúng", str(loi))
            return
        chung = {khoa: cd[khoa] for khoa in CAC_KHOA_CHIEN_DAU_CHUNG}
        cai_dat = cau_hinh.cua_nhan_vat(self.ten_dang_sua)
        cai_dat["chien_dau"] = cd
        cau_hinh.dat_nhan_vat(self.ten_dang_sua, cai_dat)
        def chep(_ten, cai_dat):
            cai_dat["chien_dau"] = dict(cai_dat_chien_dau(cai_dat), **chung)
            return cai_dat
        cau_hinh.thay_tat_ca_nhan_vat(chep)
        mac_dinh = cau_hinh.mac_dinh()
        mac_dinh["chien_dau"] = dict(cai_dat_chien_dau({}), **chung)
        cau_hinh.dat_mac_dinh(mac_dinh)
        self.in_log("Đã áp dụng cách đánh cho tất cả nhân vật và làm mặc định cho nhân vật mới")

    def _tao_phan_auto_click(self, tab):
        khung = ttk.LabelFrame(tab, text="Auto click — tự bấm phím (ô trên thanh kỹ năng)", padding=8)
        khung.pack(fill="x", pady=(8, 0))
        self.nhan_auto_click = ttk.Label(khung, text="Chọn một nhân vật trong danh sách để chỉnh cài đặt",
                                         font=("Segoe UI", 9, "bold"))
        self.nhan_auto_click.grid(row=0, column=0, columnspan=len(auto_click.CAC_PHIM), sticky="w")
        self.bien_ac_bat = tk.BooleanVar()
        self.bien_ac_giay = tk.StringVar()
        self.bien_ac_phim = {phim: tk.BooleanVar() for phim in auto_click.CAC_PHIM}
        ttk.Checkbutton(khung, text="Bật auto click", variable=self.bien_ac_bat,
                        command=self.luu_auto_click).grid(row=1, column=0, columnspan=len(auto_click.CAC_PHIM),
                                                          sticky="w", pady=(4, 0))
        for cot, phim in enumerate(auto_click.CAC_PHIM):
            ttk.Checkbutton(khung, text=f"F{phim}", variable=self.bien_ac_phim[phim],
                            command=self.luu_auto_click).grid(row=2, column=cot, sticky="w", padx=(0, 6), pady=(6, 0))
        dong = ttk.Frame(khung)
        dong.grid(row=3, column=0, columnspan=len(auto_click.CAC_PHIM), sticky="w", pady=(6, 0))
        ttk.Label(dong, text="Bấm mỗi").pack(side="left")
        ttk.Spinbox(dong, from_=auto_click.GIAY_TOI_THIEU, to=auto_click.GIAY_TOI_DA, increment=0.1,
                    textvariable=self.bien_ac_giay, width=5).pack(side="left", padx=4)
        ttk.Label(dong, text="giây").pack(side="left")

        nut = ttk.Frame(khung)
        nut.grid(row=4, column=0, columnspan=len(auto_click.CAC_PHIM), sticky="w", pady=(8, 0))
        ttk.Button(nut, text="Lưu", command=self.luu_auto_click).pack(side="left")
        ttk.Button(nut, text="Áp dụng cho tất cả", command=self.ap_dung_auto_click_tat_ca).pack(side="left", padx=4)
        ttk.Label(khung, text="Chỉ bấm khi nhân vật được tích ô Auto trong danh sách phía trên. Mỗi lượt bấm tất cả "
                              "các ô đã tích, đứng yên hay đang đánh đều bấm; ô chưa hồi hoặc đang vận công thì game "
                              f"tự bỏ qua. Nhanh nhất {auto_click.GIAY_TOI_THIEU} giây một lượt. Tạm ngừng lúc dịch "
                              "chuyển / chuyển sinh / chết. Nếu tab Chiến đấu cũng tự dùng kỹ năng thì nên bỏ tích các "
                              "ô trùng ở một bên.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").grid(
            row=5, column=0, columnspan=len(auto_click.CAC_PHIM), sticky="w", pady=(8, 0))

    def _tao_tab_boss(self, so_tay):
        import boss as boss_mod
        tab = self._tab_cuon(so_tay, "Boss")
        chung = cau_hinh.chung()
        self.bien_bat_boss = tk.BooleanVar(value=bool(chung.get("bat_boss")))
        map_dang = chung.get("map_boss") or boss_mod.MAP_BOSS[0]
        if map_dang not in boss_mod.MAP_BOSS:
            map_dang = boss_mod.MAP_BOSS[0]
        self.bien_map_boss = tk.StringVar(value=map_dang)
        khung = ttk.LabelFrame(tab, text="Boss thế giới", padding=8)
        khung.pack(fill="x")
        ttk.Checkbutton(khung, text="Bật: xoay vòng đang chạy thì cả đội đi boss",
                        variable=self.bien_bat_boss, command=self._luu_boss).pack(anchor="w")
        ttk.Label(khung, text="Map (NPC Di Chuyển → Bản Đồ BOOS VIP)").pack(anchor="w", pady=(8, 2))
        for ten in boss_mod.MAP_BOSS:
            ttk.Radiobutton(khung, text=ten, value=ten, variable=self.bien_map_boss,
                            command=self._luu_boss).pack(anchor="w")
        dong = ttk.Frame(khung)
        dong.pack(anchor="w", pady=(8, 0))
        ttk.Button(dong, text="Test", command=self.test_boss).pack(side="left")
        ttk.Label(khung, text="Giờ boss: 00, 04, 08, 12, 16, 20. Trước 3 phút cả đội về Đại Lý. "
                              "Đội trưởng bấm Theo đội, nói chuyện NPC Di Chuyển, chọn Bản Đồ BOOS VIP "
                              "rồi map ở trên. Bị giết thì hồi sinh, nói chuyện Mạnh Bà, về Đại Lý, ra map lại. "
                              "Boss chết hoặc tới phút thứ 5 (ví dụ 4:05) thì về Đại Lý và xoay vòng phó bản tiếp. "
                              "Nút Test: nhóm đang đi phó bản đi thử ngay đường này, tới map thì về Đại Lý và đi tiếp.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(8, 0))

    def _luu_boss(self):
        cau_hinh.dat_chung({"bat_boss": self.bien_bat_boss.get(), "map_boss": self.bien_map_boss.get()})

    def test_boss(self):
        self._luu_boss()
        luong = self.luong_xoay_vong
        if not luong or not luong.is_alive():
            messagebox.showinfo("Boss", "Bắt đầu xoay vòng, đợi nhóm đi phó bản rồi bấm Test")
            return
        if not luong.test_boss():
            messagebox.showinfo("Boss", "Nhóm chưa đi phó bản (đang đăng nhập hoặc lập nhóm). Bấm Test lại khi đã vào phó bản")
            return
        self.in_log(f"[Boss test] Nhóm đang đi phó bản sẽ về Đại Lý, sang {self.bien_map_boss.get()}, rồi về và đi tiếp")

    def _tao_tab_pho_ban(self, so_tay):
        tab = self._tab_cuon(so_tay, "Phó bản")
        self.nhan_pho_ban = ttk.Label(tab, text="Chọn một nhân vật trong danh sách để chỉnh cài đặt Phiêu Miễu Phong",
                                      font=("Segoe UI", 9, "bold"))
        self.nhan_pho_ban.pack(anchor="w")
        khung = ttk.LabelFrame(tab, text="Xoay vòng tài khoản & Phiêu Miễu Phong", padding=8)
        khung.pack(fill="x", pady=(4, 0))
        xv_chung = cau_hinh.chung()
        dong = ttk.Frame(khung)
        dong.pack(fill="x")
        ttk.Label(dong, text="Số người mỗi nhóm").pack(side="left")
        self.bien_xv_so_nguoi = tk.StringVar(value=str(xv_chung.get("so_nguoi_mot_nhom", 4)))
        ttk.Spinbox(dong, from_=1, to=SO_NGUOI_MOT_NHOM_TOI_DA, textvariable=self.bien_xv_so_nguoi, width=4,
                    state="readonly").pack(side="left", padx=4)
        ttk.Label(dong, text="Số round mỗi nhóm").pack(side="left", padx=(8, 0))
        self.bien_xv_so_round = tk.StringVar(value=str(xv_chung.get("xv_so_round", 3)))
        ttk.Spinbox(dong, from_=1, to=SO_ROUND_TOI_DA, textvariable=self.bien_xv_so_round, width=4,
                    state="readonly").pack(side="left", padx=4)
        ttk.Separator(khung, orient="horizontal").pack(fill="x", pady=(8, 6))
        ttk.Label(khung, text="Phiêu Miễu Phong (cài theo nhân vật đang chọn ở danh sách trên)",
                  font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.bien_pmp_bat = tk.BooleanVar()
        self.bien_pmp_so_vong = tk.StringVar()
        self.bien_pmp_sat_tinh = tk.BooleanVar()
        ttk.Checkbutton(khung, text="Đi Phiêu Miễu Phong khi xoay vòng (chỉ chạy sau khi bấm Bắt đầu bên dưới)",
                        variable=self.bien_pmp_bat, command=self.luu_pho_ban).pack(anchor="w", pady=(4, 0))
        ttk.Checkbutton(khung, text="Hết lượt Phiêu Miễu Phong thì đi Thập Nhị Sát Tinh (NPC SÁT TINH ở Lạc Dương)",
                        variable=self.bien_pmp_sat_tinh, command=self.luu_pho_ban).pack(anchor="w")
        dong = ttk.Frame(khung)
        dong.pack(fill="x", pady=(6, 0))
        ttk.Label(dong, text="Số vòng mỗi ngày").pack(side="left")
        ttk.Spinbox(dong, from_=0, to=99, textvariable=self.bien_pmp_so_vong, width=5).pack(side="left", padx=4)
        ttk.Label(dong, text="(0 = đi tới khi game báo hết lượt)").pack(side="left")
        self.bien_pmp_truong_khong_danh = tk.BooleanVar()
        ttk.Checkbutton(khung, text="Đi tổ đội: đội trưởng luôn cưỡi thú, không đánh ở Phiêu Miễu Phong "
                                    "(chỉ đội viên đánh, đi ải nhanh hơn)",
                        variable=self.bien_pmp_truong_khong_danh, command=self.luu_pho_ban).pack(anchor="w",
                                                                                                 pady=(6, 0))
        nen = ttk.Style().lookup("TFrame", "background") or "SystemButtonFace"
        self.nhan_pmp_hom_nay = tk.Text(khung, height=3, width=60, relief="flat", borderwidth=0,
                                        highlightthickness=0, background=nen, font=("Segoe UI", 9),
                                        cursor="arrow", state="disabled")
        self.nhan_pmp_hom_nay.tag_configure("so", foreground="green", font=("Segoe UI", 9, "bold"))
        self.nhan_pmp_hom_nay.pack(anchor="w", pady=(6, 0))
        nut_pmp = ttk.Frame(khung)
        nut_pmp.pack(fill="x", pady=(4, 0))
        ttk.Button(nut_pmp, text="Lưu PMP", command=self.luu_pho_ban).pack(side="left")
        ttk.Button(nut_pmp, text="Áp dụng PMP cho tất cả", command=self.ap_dung_pho_ban_tat_ca).pack(side="left", padx=4)
        ttk.Button(nut_pmp, text="Đặt lại lượt hôm nay", command=self.dat_lai_pho_ban).pack(side="left")
        ttk.Separator(khung, orient="horizontal").pack(fill="x", pady=(8, 6))
        self.bien_xv_chi_sat_tinh = tk.BooleanVar(value=bool(xv_chung.get("xv_chi_sat_tinh")))
        ttk.Checkbutton(khung, text="Chỉ đi Sát Tinh (bỏ qua Phiêu Miễu Phong, vẫn xoay vòng tài khoản)",
                        variable=self.bien_xv_chi_sat_tinh,
                        command=self.luu_cai_dat_xoay_vong).pack(anchor="w")
        self.bien_xv_test = tk.BooleanVar(value=bool(xv_chung.get("xv_test")))
        ttk.Checkbutton(khung, text="Chế độ test (1 round, 1 lượt PMP — hoặc 1 lượt Sát Tinh nếu chỉ Sát Tinh — "
                                    "giao dịch rồi dừng)",
                        variable=self.bien_xv_test, command=self.luu_cai_dat_xoay_vong).pack(anchor="w", pady=(4, 0))
        self.bien_xv_chuyen_do = tk.BooleanVar(value=bool(xv_chung.get("xv_chuyen_do", True)))
        ttk.Checkbutton(khung, text="Đội viên giao dịch đồ mới nhặt cho trưởng nhóm khi xong phó bản\n"
                                    "(xong Sát Tinh thì giao dịch ở Lạc Dương, không chuyển tiền)",
                        variable=self.bien_xv_chuyen_do, command=self.luu_cai_dat_xoay_vong).pack(anchor="w")
        self.bien_xv_ngay_moi = tk.BooleanVar(value=bool(xv_chung.get("xv_ngay_moi", True)))
        ttk.Checkbutton(khung, text="Qua 0h: làm mới danh sách và chạy lại từ nhóm 1 (hết danh sách thì chờ 0h);\n"
                                    "nhóm đang trong phó bản thì đi nốt vòng đó, ra khỏi phó bản mới quay lại",
                        variable=self.bien_xv_ngay_moi, command=self.luu_cai_dat_xoay_vong).pack(anchor="w")
        self.bien_xv_so_nguoi.trace_add("write", lambda *_: self.luu_cai_dat_xoay_vong())
        self.bien_xv_so_round.trace_add("write", lambda *_: self.luu_cai_dat_xoay_vong())
        nen_xv = ttk.Style().lookup("TFrame", "background") or "SystemButtonFace"
        self.nut_xoay_vong = NutBatDungXoayVong(
            self.khung_nut_xoay_vong, self.bat_tat_xoay_vong, self.px, self.he_so, nen_xv)
        self.nut_xoay_vong.pack(anchor="n")
        dong_chinh = ttk.Frame(khung)
        dong_chinh.pack(fill="x", pady=(8, 0))
        self.nhan_xoay_vong = ttk.Label(dong_chinh, text="")
        self.nhan_xoay_vong.pack(side="left")
        dong_phu = ttk.Frame(khung)
        dong_phu.pack(fill="x", pady=(4, 0))
        ttk.Button(dong_phu, text="Chạy lại từ đầu", command=self.chay_lai_xoay_vong).pack(side="left")
        ttk.Button(dong_phu, text="Làm mới danh sách", command=self.lam_moi_danh_sach_xoay_vong).pack(side="left", padx=4)
        ttk.Button(dong_phu, text="Giao dịch ngay", command=self.giao_dich_ngay_xoay_vong).pack(side="left")
        ttk.Button(dong_phu, text="Nhóm tiếp theo", command=self.nhom_tiep_theo_xoay_vong).pack(side="left", padx=4)
        ttk.Button(dong_phu, text="Test nhóm online", command=self.test_nhom_online_xoay_vong).pack(side="left")
        ttk.Label(khung, text="Tích XV ở tab Tài khoản, cấu hình PMP (nên «Áp dụng cho tất cả»), rồi bấm Bắt đầu — "
                              "PMP/Sát Tinh không tự chạy khi chỉ bật ô Auto train.\n"
                              "Xoay vòng: N tài khoản XV là một nhóm (acc đầu là trưởng), mỗi nhóm chạy số round đã chọn; "
                              "mỗi round dùng caychay10 / 100 / 1000. Mỗi round đi PMP (nếu bật) rồi Sát Tinh tới hết lượt, "
                              "giao dịch ở Lạc Dương, sang round tiếp. Acc train và acc chính online không bị tắt game.\n"
                              "PMP: về Đại Lý → Di Chuyển → Trình Thanh Sương, 4 ải + boss; đội trưởng dẫn đội viên đã tích "
                              "Auto + Đi PMP. Hết PMP thì Sát Tinh tại NPC SÁT TINH.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(6, 0))

        self._tao_khung_ac_tac(tab)

        cd = cai_dat_giao_acc_chinh()
        khung = ttk.LabelFrame(tab, text="Giao dịch cho acc chính", padding=8)
        khung.pack(fill="x", pady=(8, 0))
        self.bien_gac = {}
        for hang, (khoa, nhan, an) in enumerate((("tai_khoan", "Tài khoản", False), ("mat_khau", "Mật khẩu", True),
                                                 ("nhan_vat", "Tên nhân vật", False))):
            ttk.Label(khung, text=nhan).grid(row=hang, column=0, sticky="w", pady=1)
            self.bien_gac[khoa] = tk.StringVar(value=cd[khoa])
            ttk.Entry(khung, textvariable=self.bien_gac[khoa], width=24,
                      show="*" if an else "").grid(row=hang, column=1, sticky="w", padx=4, pady=1)
        # Ô «Không giao» tạm ẩn. Xóa chữ không có tác dụng vì ô trống vẫn lấy danh sách mặc định.
        # ("loai_tru", "Không giao (cách nhau dấu phẩy)", False)
        self.bien_gac_hom_nay = tk.BooleanVar(value=cd["chi_hom_nay"])
        ttk.Checkbutton(khung, text="Chỉ nhân vật đã đi phó bản hôm nay (bỏ tích: mọi nhân vật round đã tạo)",
                        variable=self.bien_gac_hom_nay).grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.bien_gac_tat_ca_pb = tk.BooleanVar(value=cd.get("tat_ca_pho_ban", False))
        ttk.Checkbutton(khung, text="Tất cả acc phó bản (mọi tài khoản XV theo thứ tự bảng;\n"
                                    "một nhân vật/acc; không có NV thì bỏ qua; không đồ thì thoát sang acc sau)",
                        variable=self.bien_gac_tat_ca_pb).grid(row=4, column=0, columnspan=2, sticky="w", pady=(2, 0))
        xv_chung = cau_hinh.chung()
        moc_mac = cac_gio_giao_hang_ngay(xv_chung)
        self.bien_gac_moc_1 = tk.StringVar(value=xv_chung.get(KHOA_MOC_GIAO_1) or chuoi_gio(moc_mac[0]))
        self.bien_gac_moc_2 = tk.StringVar(value=xv_chung.get(KHOA_MOC_GIAO_2) or chuoi_gio(moc_mac[1]))
        khung_moc = ttk.Frame(khung)
        khung_moc.grid(row=5, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Label(khung_moc, text="Mốc 1 — tự Giao dịch ngay, xong bật Giao acc chính (HH:MM):").pack(side="left")
        ttk.Entry(khung_moc, textvariable=self.bien_gac_moc_1, width=6).pack(side="left", padx=(4, 12))
        ttk.Label(khung_moc, text="Mốc 2:").pack(side="left")
        ttk.Entry(khung_moc, textvariable=self.bien_gac_moc_2, width=6).pack(side="left", padx=(4, 0))
        self._gan_tu_dong_luu_giao_acc_chinh()
        dong = ttk.Frame(khung)
        dong.grid(row=6, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.nut_giao_acc_chinh = ttk.Button(dong, text="Bắt đầu", command=self.bat_tat_giao_acc_chinh)
        self.nut_giao_acc_chinh.pack(side="left")
        ttk.Button(dong, text="Làm lại từ đầu", command=self.dat_lai_giao_acc_chinh).pack(side="left", padx=4)
        self.nhan_giao_acc_chinh = ttk.Label(dong, text=self._mo_ta_tien_trinh_gac())
        self.nhan_giao_acc_chinh.pack(side="left", padx=8)
        ttk.Label(khung, text="Bấm Bắt đầu: mọi client đang trong game về chọn máy chủ (giữ client, không mở game mới). "
                              "Đăng nhập acc chính (đứng ở NPC Tân Thủ, Đại Lý), rồi lần lượt đăng nhập acc phó bản "
                              "(mặc định: chỉ trưởng nhóm; tích «Tất cả acc phó bản»: mọi tài khoản XV theo thứ tự bảng, "
                              "một nhân vật/acc). Kiểm tra túi Đạo cụ + Nguyên liệu: có đồ thì giao hết cho acc chính "
                              "(đồ khóa game không đưa được), không có đồ thì thoát game và sang acc tiếp (chế độ "
                              "tất cả acc). Túi acc chính còn dưới 5 ô trống thì cất vào Thiên Cơ Cẩm Nang / Thương khố. "
                              "Cả hai đầy thì dừng. Bấm Dừng rồi Bắt đầu đi tiếp nhân vật chưa xong (tiến trình theo ngày). "
                              f"Mỗi ngày trong khung {mo_ta_khung_giao(xv_chung)} (50 phút/mốc, chỉnh ở ô Mốc 1–2 bên trên): "
                              "tự bấm Giao dịch ngay, xong thì bật Giao dịch cho acc chính. "
                              "Hết khung thì dừng, nhân vật chưa giao để mốc sau.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").grid(row=7, column=0, columnspan=2,
                                                                                  sticky="w", pady=(6, 0))

        cd_gop = cai_dat_gop_acc_chinh()
        khung_gop = ttk.LabelFrame(tab, text="Gộp đồ về acc chính", padding=8)
        khung_gop.pack(fill="x", pady=(8, 0))
        self.bien_gop = {}
        for hang, (khoa, nhan, an) in enumerate((("tai_khoan", "Acc nhận — tài khoản", False),
                                                 ("mat_khau", "Mật khẩu", True),
                                                 ("nhan_vat", "Tên nhân vật", False))):
            ttk.Label(khung_gop, text=nhan).grid(row=hang, column=0, sticky="w", pady=1)
            self.bien_gop[khoa] = tk.StringVar(value=cd_gop.get(khoa, ""))
            ttk.Entry(khung_gop, textvariable=self.bien_gop[khoa], width=24,
                      show="*" if an else "").grid(row=hang, column=1, sticky="w", padx=4, pady=1)
        # ("loai_tru", "Không giao (cách nhau dấu phẩy)", False) — tạm ẩn, không lọc tên vật phẩm.
        ttk.Label(khung_gop, text="Acc nguồn (mỗi dòng: tài khoản, mật khẩu, tên nhân vật)").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))
        khung_text = ttk.Frame(khung_gop)
        khung_text.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(2, 0))
        thanh_cuon = ttk.Scrollbar(khung_text)
        thanh_cuon.pack(side="right", fill="y")
        self.o_gop_danh_sach = tk.Text(khung_text, height=6, width=58, yscrollcommand=thanh_cuon.set, wrap="none",
                                       font=("Segoe UI", 10))
        self.o_gop_danh_sach.pack(side="left", fill="both", expand=True)
        thanh_cuon.config(command=self.o_gop_danh_sach.yview)
        self.o_gop_danh_sach.insert("1.0", cd_gop.get("danh_sach") or "")
        self.bien_gop_xv_sau = tk.BooleanVar(value=bool(cd_gop.get("xoay_vong_sau_gop")))
        ttk.Checkbutton(
            khung_gop,
            text="Giao dịch xong thì tiếp tục xoay vòng Phó Bản",
            variable=self.bien_gop_xv_sau,
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self._gan_tu_dong_luu_gop_acc_chinh()
        dong_gop = ttk.Frame(khung_gop)
        dong_gop.grid(row=6, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.nut_gop_acc_chinh = ttk.Button(dong_gop, text="Bắt đầu", command=self.bat_tat_gop_acc_chinh)
        self.nut_gop_acc_chinh.pack(side="left")
        ttk.Button(dong_gop, text="Làm lại từ đầu", command=self.dat_lai_gop_acc_chinh).pack(side="left", padx=4)
        self.nhan_gop_acc_chinh = ttk.Label(dong_gop, text=self._mo_ta_tien_trinh_gop())
        self.nhan_gop_acc_chinh.pack(side="left", padx=8)
        ttk.Label(khung_gop, text="Gom đồ từ các acc nguồn về acc nhận. Mỗi acc nguồn về Đại Lý, mở Thiên Cơ Cẩm Nang "
                                  "(nhập 250, mỗi lần rút cách 3 giây) và Thương khố (cách 1 giây), rút hết đồ "
                                  "(kể cả Mảnh Vỡ Trang Bị, Thú Cưỡi, Thời Trang) rồi giao hết. "
                                  "Xong thì về chọn máy chủ. Không lấy danh sách từ xoay vòng. "
                                  "Xoay vòng đang chạy thì Bắt đầu sẽ dừng xoay vòng, đăng xuất acc đang online, "
                                  "rồi đăng nhập acc nhận và acc nguồn. Tích «tiếp tục xoay vòng Phó Bản»: "
                                  "gộp xong tự bật lại xoay vòng (cần tích XV tài khoản).\n"
                                  "Acc nhận / acc nguồn tự ghi vào cau_hinh.json khi sửa (không cần nút Lưu); "
                                  "Bắt đầu chỉ để chạy gộp đồ.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").grid(
            row=7, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self._tao_khung_rut_ngoc(tab)

    def _tao_khung_rut_ngoc(self, tab):
        cd = cai_dat_rut_ngoc()
        khung = ttk.LabelFrame(tab, text="Rút ngọc từ Thiên Cơ Cẩm Nang", padding=8)
        khung.pack(fill="x", pady=(8, 0))
        ttk.Label(khung, text="Nhân vật (đang trong game)").grid(row=0, column=0, sticky="w", pady=1)
        dong_nv = ttk.Frame(khung)
        dong_nv.grid(row=0, column=1, sticky="w", padx=4, pady=1)
        self.bien_rn_nhan_vat = tk.StringVar(value=cd.get("nhan_vat") or "")
        self.o_rn_nhan_vat = ttk.Combobox(dong_nv, textvariable=self.bien_rn_nhan_vat, width=22,
                                          postcommand=self._nap_ds_nhan_vat_rut_ngoc)
        self.o_rn_nhan_vat.pack(side="left")
        ttk.Button(dong_nv, text="Xóa", width=5, command=self._xoa_ten_nhan_vat_rut_ngoc).pack(side="left", padx=4)
        dong_doc = ttk.Frame(khung)
        dong_doc.grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Button(dong_doc, text="Đọc Thiên Cơ", command=self._doc_danh_sach_tccn_rut_ngoc).pack(side="left")
        self.nhan_rn_doc_tccn = ttk.Label(dong_doc, text="", foreground="gray")
        self.nhan_rn_doc_tccn.pack(side="left", padx=8)
        ttk.Label(khung, text="Món trong Thiên Cơ", anchor="nw").grid(row=2, column=0, sticky="nw", pady=(4, 1))
        kh_mon = ttk.Frame(khung)
        kh_mon.grid(row=2, column=1, sticky="nw", padx=4, pady=(4, 1))
        self.bien_rn_mon = tk.StringVar(value=cd.get("mon_tccn") or "")
        self.khung_rn_mon_radio = ttk.Frame(kh_mon)
        self.khung_rn_mon_radio.pack(anchor="w", fill="x")
        self._rn_mon_radio_nut = []
        self.nhan_rn_loai_so = ttk.Label(khung, text="Số ngọc / viên (×500 mảnh)")
        self.nhan_rn_loai_so.grid(row=3, column=0, sticky="w", pady=1)
        dong_so = ttk.Frame(khung)
        dong_so.grid(row=3, column=1, sticky="w", padx=4, pady=1)
        self.bien_rn_so_vien = tk.StringVar(value=str(cd.get("so_vien") or 1))
        ttk.Spinbox(dong_so, from_=1, to=SO_VIEN_TOI_DA, width=8, textvariable=self.bien_rn_so_vien).pack(side="left")
        self.nhan_rn_quy_doi = ttk.Label(dong_so, text="", foreground="gray")
        self.nhan_rn_quy_doi.pack(side="left", padx=6)
        ttk.Label(dong_so, text="Mỗi lần rút TCCN: 250", foreground="gray").pack(side="left", padx=(12, 0))
        self.bien_rn_so_vien.trace_add("write", lambda *_: self._cap_nhat_quy_doi_rut_ngoc())
        self.bien_rn_mon.trace_add("write", lambda *_: self._cap_nhat_quy_doi_rut_ngoc())
        self._cap_nhat_quy_doi_rut_ngoc()
        dong = ttk.Frame(khung)
        dong.grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.nut_rut_ngoc = ttk.Button(dong, text="Bắt đầu", command=self.bat_tat_rut_ngoc)
        self.nut_rut_ngoc.pack(side="left")
        self.nhan_rut_ngoc = ttk.Label(dong, text="")
        self.nhan_rut_ngoc.pack(side="left", padx=8)
        ttk.Label(khung, text="Chọn nhân vật → «Đọc Thiên Cơ» → chọn radio món cần rút. "
                              f"Mỗi lần bấm rút luôn nhập 250 vào Thiên Cơ (cách 3 giây như Gộp đồ). "
                              f"Mảnh/bảo thạch: nhập số viên ({MANH_MOT_VIEN} mảnh = 1 viên); lớn hơn tồn vẫn rút hết. "
                              "Túi đầy thì cất Thương khố (NPC Tân Thủ) rồi rút tiếp.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").grid(
            row=5, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self._luong_doc_tccn_rut_ngoc = None

    def _ten_nhan_vat_online(self):
        return sorted({luong.ten for luong in self.cac_luong.values() if getattr(luong, "ten", None)})

    def _nap_ds_nhan_vat_rut_ngoc(self):
        self.o_rn_nhan_vat.configure(values=self._ten_nhan_vat_online())

    def _xoa_ten_nhan_vat_rut_ngoc(self):
        self.bien_rn_nhan_vat.set("")
        luu_rut_ngoc(nhan_vat="")
        self.nhan_rn_doc_tccn.configure(text="")

    def _ve_radio_mon_tccn(self, ds):
        for nut in self._rn_mon_radio_nut:
            nut.destroy()
        self._rn_mon_radio_nut = []
        chon = self.bien_rn_mon.get().strip()
        hop = False
        for hien in ds:
            rb = ttk.Radiobutton(self.khung_rn_mon_radio, text=hien, value=hien, variable=self.bien_rn_mon)
            rb.pack(anchor="w")
            self._rn_mon_radio_nut.append(rb)
            if hien == chon:
                hop = True
        if ds and not hop:
            self.bien_rn_mon.set(ds[0])
        elif not ds:
            self.bien_rn_mon.set("")

    def _doc_danh_sach_tccn_rut_ngoc(self):
        if self._luong_doc_tccn_rut_ngoc and self._luong_doc_tccn_rut_ngoc.is_alive():
            return
        self._nap_ds_nhan_vat_rut_ngoc()
        ten = unicodedata.normalize("NFC", self.bien_rn_nhan_vat.get().strip())
        if not ten:
            messagebox.showinfo("Rút ngọc", "Chọn nhân vật đang trong game trước")
            return
        luong_nv = self._luong_nhan_vat_theo_ten(ten)
        if luong_nv is None:
            messagebox.showinfo("Rút ngọc", f"Không thấy {ten} trong game")
            return
        self.nhan_rn_doc_tccn.configure(text="Đang đọc Thiên Cơ...")

        def chay():
            try:
                ds = liet_ke_tccn_cho_ui(luong_nv.game)
            except LoiGiaoAccChinh as loi:
                self.root.after(0, lambda: self._ket_qua_doc_tccn([], f"Lỗi: {loi}"))
                return
            except (LoiLua, OSError) as loi:
                self.root.after(0, lambda: self._ket_qua_doc_tccn([], f"Lỗi game: {loi}"))
                return
            self.root.after(0, lambda: self._ket_qua_doc_tccn(ds, None))

        self._luong_doc_tccn_rut_ngoc = threading.Thread(target=chay, daemon=True)
        self._luong_doc_tccn_rut_ngoc.start()

    def _ket_qua_doc_tccn(self, ds, loi):
        self._luong_doc_tccn_rut_ngoc = None
        if loi:
            self.in_log(f"[Rút ngọc] {loi}")
            self.nhan_rn_doc_tccn.configure(text=loi)
            self._ve_radio_mon_tccn([])
            return
        self._ve_radio_mon_tccn(ds)
        self.nhan_rn_doc_tccn.configure(text=f"{len(ds)} loại" if ds else "Thiên Cơ trống")
        if ds:
            luu_rut_ngoc(mon_tccn=self.bien_rn_mon.get().strip())

    def _so_vien_rut_ngoc(self):
        try:
            return int(self.bien_rn_so_vien.get().strip())
        except (ValueError, tk.TclError):
            return 0

    def _cap_nhat_quy_doi_rut_ngoc(self):
        so_vien = self._so_vien_rut_ngoc()
        mon = mon_tu_hien_thi(self.bien_rn_mon.get())
        if dung_quy_doi_vien(mon):
            self.nhan_rn_loai_so.configure(text="Số ngọc / viên (×500 mảnh)")
            self.nhan_rn_quy_doi.configure(text=f"= {so_manh_can(so_vien)} mảnh" if so_vien > 0 else "")
        else:
            self.nhan_rn_loai_so.configure(text="Số lượng món")
            self.nhan_rn_quy_doi.configure(text=f"(mục tiêu {so_vien} trong túi)" if so_vien > 0 else "")

    def _luong_nhan_vat_theo_ten(self, ten):
        khoa = chuan_hoa(ten)
        return next((luong for luong in self.cac_luong.values()
                     if getattr(luong, "ten", None) and chuan_hoa(luong.ten) == khoa), None)

    def bat_tat_rut_ngoc(self):
        tieu_de = "Rút ngọc từ Thiên Cơ Cẩm Nang"
        if self.luong_rut_ngoc and self.luong_rut_ngoc.is_alive():
            self.luong_rut_ngoc.dung.set()
            self.nhan_rut_ngoc.configure(text="Đang dừng...")
            self.in_log("[Rút ngọc] Dừng theo yêu cầu")
            return
        ten = unicodedata.normalize("NFC", self.bien_rn_nhan_vat.get().strip())
        mon = self.bien_rn_mon.get().strip()
        so_vien = self._so_vien_rut_ngoc()
        if not ten:
            messagebox.showinfo(tieu_de, "Chọn nhân vật đang trong game")
            return
        if not mon:
            messagebox.showinfo(tieu_de, "Chọn món (bấm «Đọc Thiên Cơ» rồi chọn radio)")
            return
        if not 0 < so_vien <= SO_VIEN_TOI_DA:
            messagebox.showinfo(tieu_de, f"Nhập số lượng hợp lệ (1 – {SO_VIEN_TOI_DA})")
            return
        luong_nv = self._luong_nhan_vat_theo_ten(ten)
        if luong_nv is None:
            messagebox.showinfo(tieu_de, f"Không thấy {ten} trong game (nhân vật phải đang online)")
            return
        pid = luong_nv.game.lua.pid
        if self.dang_giao_acc_chinh() or (self.luong_xoay_vong and self.luong_xoay_vong.dang_dieu_khien(pid)):
            messagebox.showinfo(tieu_de, "Đang giao / gộp đồ hoặc xoay vòng đang điều khiển nhân vật này, "
                                         "chờ xong hoặc dừng trước")
            return
        luu_rut_ngoc(nhan_vat=ten, so_vien=so_vien, mon_tccn=mon)
        self.luong_rut_ngoc = LuongRutNgoc(self.hang_doi, luong_nv.game, ten, mon, so_vien)
        self.luong_rut_ngoc.start()
        self.nut_rut_ngoc.configure(text="Dừng")

    def _tao_khung_ac_tac(self, tab):
        khung = ttk.LabelFrame(tab, text="Sự kiện Ác Tặc (cài chung — chỉ đội trưởng trong nhóm game đi)", padding=8)
        khung.pack(fill="x", pady=(8, 0))
        self.bien_at_bat = tk.BooleanVar()
        self.bien_at_gauto = tk.BooleanVar()
        self.bien_at_duong_gauto = tk.StringVar()
        self.bien_at_route = tk.StringVar(value="moi")
        self.bien_at_pathpoints = tk.BooleanVar(value=False)
        self.bien_at_tu_tim = tk.BooleanVar(value=True)
        self.bien_at_cho_party = tk.BooleanVar(value=True)
        self.bien_at_ten_quai = tk.StringVar(value="Ác Tặc")
        self.bien_at_phut_gauto = tk.StringVar(value="30")
        self.at_thu_tu = list(cau_hinh.CAC_MAP_AC_TAC)
        self.at_da_chon = set(cau_hinh.CAC_MAP_AC_TAC)
        ttk.Checkbutton(khung, text="Đi Ác Tặc trong khung giờ (ưu tiên hơn PMP / Sát Tinh: tới giờ thì bỏ dở phó bản, "
                                    "về Đại Lý rồi đi Ác Tặc)",
                        variable=self.bien_at_bat, command=self.luu_ac_tac).pack(anchor="w")
        ttk.Checkbutton(khung, text="Đi Ác Tặc qua GAuto — tới giờ tự tích Ác Tặc trên cửa sổ GAuto, mỗi khung chạy",
                        variable=self.bien_at_gauto, command=self.luu_ac_tac).pack(anchor="w")
        dong_g = ttk.Frame(khung)
        dong_g.pack(fill="x", pady=(6, 0))
        ttk.Label(dong_g, text="Đường dẫn GAuto (.exe)").pack(side="left")
        ttk.Entry(dong_g, textvariable=self.bien_at_duong_gauto, width=42).pack(side="left", padx=4, fill="x", expand=True)
        ttk.Button(dong_g, text="Chọn...", command=self.chon_gauto).pack(side="left")
        dong_g3 = ttk.Frame(khung)
        dong_g3.pack(fill="x", pady=(2, 0))
        ttk.Button(dong_g3, text="Giả Lập Ác Tặc", command=self.gia_lap_ac_tac).pack(side="left")
        ttk.Button(dong_g3, text="Dừng giả lập", command=self.dung_gia_lap_ac_tac).pack(side="left", padx=(4, 0))
        ttk.Label(dong_g3, text="Phút / khung").pack(side="left", padx=(8, 0))
        ttk.Spinbox(dong_g3, from_=5, to=120, width=4, textvariable=self.bien_at_phut_gauto,
                    command=self.luu_ac_tac).pack(side="left", padx=4)
        ttk.Label(khung, text="GAuto: mở GAuto (GAuto_2025) và đăng nhập đội trưởng. Tới giờ AutoHoc đưa cả đội tới "
                              "map đầu tiên đang tích ☑, rồi tích Ác Tặc trên cửa sổ GAuto, mỗi khung chạy một lần. "
                              "GAuto tự chạy tìm hoặc pathpoints, gặp NPC thì khiêu chiến, cả đội vào Tặc Khấu doanh địa "
                              "đánh xong rồi đi tiếp. Hết «Phút / khung» (cả đội còn trong ải thì chờ ra) thì bỏ tích, "
                              "về Đại Lý, đi tiếp phó bản. GAuto tự nâng quyền Admin nên AutoHoc cũng phải chạy Admin. "
                              "Tắt «Đi Ác Tặc qua GAuto» thì AutoHoc tự đi, không mở GAuto. «Giả Lập Ác Tặc» chạy ngay "
                              "số phút đã chọn, không chờ khung giờ; «Dừng giả lập» kết thúc khung đó.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(2, 0))
        dong = ttk.Frame(khung)
        dong.pack(fill="x", pady=(6, 0))
        self.ds_at_map = tk.Listbox(dong, height=len(self.at_thu_tu), width=32, exportselection=False,
                                    activestyle="none")
        self.ds_at_map.pack(side="left")
        self.ds_at_map.bind("<Double-Button-1>", lambda _e: self.bat_tat_map_ac_tac())
        cot = ttk.Frame(dong)
        cot.pack(side="left", padx=6, anchor="n")
        ttk.Button(cot, text="Chọn / bỏ", command=self.bat_tat_map_ac_tac).pack(fill="x")
        ttk.Button(cot, text="Lên", command=lambda: self.doi_thu_tu_map_ac_tac(-1)).pack(fill="x", pady=(4, 0))
        ttk.Button(cot, text="Xuống", command=lambda: self.doi_thu_tu_map_ac_tac(1)).pack(fill="x", pady=(4, 0))
        self._ve_ds_map_ac_tac()
        nut = ttk.Frame(khung)
        nut.pack(fill="x", pady=(6, 0))
        ttk.Button(nut, text="Lưu Ác Tặc", command=self.luu_ac_tac).pack(side="left")
        ttk.Button(nut, text="Áp dụng Ác Tặc cho tất cả", command=self.ap_dung_ac_tac_tat_ca).pack(side="left", padx=4)
        ttk.Label(khung, text="Khung giờ: 02, 13, 15, 17, 19, 21h, mỗi khung đúng số «Phút / khung» (mặc định 30, ra map "
                              "trước 3 phút). Đi các map đã tích (☑) theo thứ tự trên xuống: về Đại Lý → NPC Di Chuyển "
                              "(Kính Hồ, Thái Hồ qua Tô Châu; Đôn Hoàng, Tung Sơn qua Lạc Dương, rồi chạy qua cổng map) "
                              "→ chạy tìm hoặc pathpoints. Hết Ác Tặc thì sang map sau; hết giờ hoặc đi hết map thì về "
                              "thành, đi tiếp PMP / Sát Tinh. Đội trưởng dẫn, đội viên bật Auto để theo và đánh. "
                              "3 phút không thấy NPC/quái trên một map thì tự sang map kế.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(6, 0))
        self.nap_form_ac_tac()

    def _ve_ds_map_ac_tac(self, chon=None):
        ds = self.ds_at_map
        ds.delete(0, "end")
        for ten in self.at_thu_tu:
            hub = HUB_CUA_MAP_AC_TAC.get(ten) or MAP_DAI_LY
            ds.insert("end", f"{O_BAT if ten in self.at_da_chon else O_TAT} {ten} ({hub})")
        if chon is not None:
            ds.selection_set(chon)
            ds.see(chon)

    def bat_tat_map_ac_tac(self):
        chon = self.ds_at_map.curselection()
        if not chon:
            return
        ten = self.at_thu_tu[chon[0]]
        if ten in self.at_da_chon:
            self.at_da_chon.discard(ten)
        else:
            self.at_da_chon.add(ten)
        self._ve_ds_map_ac_tac(chon[0])
        self.luu_ac_tac()

    def doi_thu_tu_map_ac_tac(self, buoc):
        chon = self.ds_at_map.curselection()
        if not chon:
            return
        i, j = chon[0], chon[0] + buoc
        if not 0 <= j < len(self.at_thu_tu):
            return
        self.at_thu_tu[i], self.at_thu_tu[j] = self.at_thu_tu[j], self.at_thu_tu[i]
        self._ve_ds_map_ac_tac(j)
        self.luu_ac_tac()

    def nap_form_ac_tac(self, cai_dat=None):
        at = cai_dat_ac_tac()
        self.bien_at_bat.set(bool(at["bat"]))
        self.bien_at_gauto.set(bool(at.get("dung_gauto")))
        self.bien_at_duong_gauto.set(at.get("duong_dan_gauto") or "")
        self.bien_at_route.set("cu" if at.get("route") == "cu" else "moi")
        self.bien_at_pathpoints.set(bool(at.get("chay_pathpoints")))
        self.bien_at_tu_tim.set(bool(at.get("tu_tim", True)))
        self.bien_at_cho_party.set(bool(at.get("cho_party", True)))
        self.bien_at_ten_quai.set(at.get("ten_quai") or "Ác Tặc")
        self.bien_at_phut_gauto.set(str(at.get("phut_gauto") or 30))
        thu_tu = [m for m in at.get("thu_tu_map") or () if m in cau_hinh.CAC_MAP_AC_TAC]
        self.at_thu_tu = list(dict.fromkeys(thu_tu + list(cau_hinh.CAC_MAP_AC_TAC)))
        self.at_da_chon = {m for m in at.get("map_uu_tien") or () if m in cau_hinh.CAC_MAP_AC_TAC}
        self._ve_ds_map_ac_tac()

    def doc_form_ac_tac(self):
        try:
            phut_g = int(self.bien_at_phut_gauto.get().strip() or "30")
        except ValueError:
            phut_g = 30
        phut_g = max(5, min(phut_g, 120))
        ten_quai = (self.bien_at_ten_quai.get() or "").strip() or "Ác Tặc"
        return {"bat": self.bien_at_bat.get(),
                "route": "cu" if self.bien_at_route.get() == "cu" else "moi",
                "ten_quai": ten_quai,
                "chay_pathpoints": bool(self.bien_at_pathpoints.get()),
                "cho_party": bool(self.bien_at_cho_party.get()),
                "tu_tim": bool(self.bien_at_tu_tim.get()),
                "dung_gauto": bool(self.bien_at_gauto.get()),
                "duong_dan_gauto": self.bien_at_duong_gauto.get().strip(),
                "phut_gauto": phut_g,
                "map_uu_tien": [m for m in self.at_thu_tu if m in self.at_da_chon],
                "thu_tu_map": list(self.at_thu_tu)}

    def luu_ac_tac(self):
        gia_tri = self.doc_form_ac_tac()
        cu = cai_dat_ac_tac()
        mac_dinh = cau_hinh.mac_dinh()
        mac_dinh["ac_tac"] = dict(cai_dat_ac_tac(), **gia_tri)
        cau_hinh.dat_mac_dinh(mac_dinh)
        if gia_tri["bat"] != cu["bat"]:
            self.in_log(f"{'BẬT' if gia_tri['bat'] else 'TẮT'} {MO_TA_AC_TAC} (đội trưởng trong nhóm game)"
                        + (f" ({mo_ta_lich(gia_tri)}; map: {', '.join(gia_tri['map_uu_tien']) or 'chưa chọn'})"
                           if gia_tri["bat"] else ""))
            if gia_tri["bat"] and not gia_tri["map_uu_tien"]:
                messagebox.showwarning("Ác Tặc", "Chưa tích map Ác Tặc nào")

    def ap_dung_ac_tac_tat_ca(self):
        self.luu_ac_tac()
        self.in_log("Đã lưu cài đặt Ác Tặc chung (đội trưởng)")

    def _mo_ta_tien_trinh_gac(self):
        tt = cai_dat_giao_acc_chinh().get("tien_trinh") or {}
        if tt.get("ngay") != date.today().isoformat() or not tt.get("da_xong"):
            return ""
        return f"Hôm nay đã giao xong: {', '.join(tt['da_xong'])}"

    def _mo_ta_tien_trinh_gop(self):
        tt = cai_dat_gop_acc_chinh().get("tien_trinh") or {}
        if tt.get("ngay") != date.today().isoformat() or not tt.get("da_xong"):
            return ""
        return f"Hôm nay đã gộp xong: {', '.join(tt['da_xong'])}"

    def _gan_tu_dong_luu_gop_acc_chinh(self):
        for bien in self.bien_gop.values():
            bien.trace_add("write", self._hen_luu_gop_acc_chinh)
        self.bien_gop_xv_sau.trace_add("write", self._hen_luu_gop_acc_chinh)
        self.o_gop_danh_sach.bind("<FocusOut>", lambda _e: self._luu_gop_acc_chinh())

    def _hen_luu_gop_acc_chinh(self, *_):
        job = getattr(self, "_job_luu_gop", None)
        if job is not None:
            self.root.after_cancel(job)
        self._job_luu_gop = self.root.after(500, self._luu_gop_acc_chinh)

    def _gan_tu_dong_luu_giao_acc_chinh(self):
        for bien in self.bien_gac.values():
            bien.trace_add("write", self._hen_luu_giao_acc_chinh)
        self.bien_gac_hom_nay.trace_add("write", self._hen_luu_giao_acc_chinh)
        self.bien_gac_tat_ca_pb.trace_add("write", self._hen_luu_giao_acc_chinh)
        self.bien_gac_moc_1.trace_add("write", self._hen_luu_giao_acc_chinh)
        self.bien_gac_moc_2.trace_add("write", self._hen_luu_giao_acc_chinh)

    def _hen_luu_giao_acc_chinh(self, *_):
        job = getattr(self, "_job_luu_gac", None)
        if job is not None:
            self.root.after_cancel(job)
        self._job_luu_gac = self.root.after(500, self._luu_giao_acc_chinh)

    def _luu_gop_acc_chinh(self):
        job = getattr(self, "_job_luu_gop", None)
        if job is not None:
            self.root.after_cancel(job)
            self._job_luu_gop = None
        luu_gop_acc_chinh(
            **{k: unicodedata.normalize("NFC", v.get().strip()) for k, v in self.bien_gop.items()},
            danh_sach=unicodedata.normalize("NFC", self.o_gop_danh_sach.get("1.0", "end").strip()),
            xoay_vong_sau_gop=bool(self.bien_gop_xv_sau.get()),
        )

    def dat_lai_gop_acc_chinh(self):
        if self.luong_gop_acc_chinh and self.luong_gop_acc_chinh.is_alive():
            messagebox.showinfo("Gộp đồ về acc chính", "Đang chạy, bấm Dừng trước")
            return
        if messagebox.askyesno("Gộp đồ về acc chính", "Xóa tiến trình hôm nay, lần sau bắt đầu lại từ acc nguồn đầu?"):
            luu_gop_acc_chinh(tien_trinh={})
            self.nhan_gop_acc_chinh.configure(text="")

    def _huy_hen_bat_lai(self, loai, tu_dong):
        """Bấm tay thì hủy lịch tự bấm. Lần tự bấm không hủy chính nó."""
        if tu_dong:
            return
        job = getattr(self, f"_job_bat_lai_{loai}", None)
        if job is not None:
            self.root.after_cancel(job)
            setattr(self, f"_job_bat_lai_{loai}", None)

    def _hen_bat_lai_sau_loi(self, loai):
        """Giao chưa xong mà lỗi: đợi luồng cũ tắt rồi tự bấm Bắt đầu."""
        if loai == "gop":
            luong = self.luong_gop_acc_chinh
            bat = lambda: self.bat_tat_gop_acc_chinh(tu_dong=True)
            nhan = "[Gộp acc chính]"
            khoa_lan = "_lan_tu_bat_gop"
        else:
            luong = self.luong_giao_acc_chinh
            bat = lambda: self.bat_tat_giao_acc_chinh(tu_dong=True)
            nhan = "[Giao acc chính]"
            khoa_lan = "_lan_tu_bat_giao"
        if luong and luong.is_alive():
            setattr(self, f"_job_bat_lai_{loai}", self.root.after(500, lambda: self._hen_bat_lai_sau_loi(loai)))
            return
        lan = getattr(self, khoa_lan, 0)
        chay_lai = bool(luong and getattr(luong, "chay_lai_khi_loi", False))
        if not nen_bat_lai_sau_loi("Lỗi", chay_lai, lan):
            setattr(self, khoa_lan, 0)
            return
        setattr(self, khoa_lan, lan + 1)
        self.in_log(f"{nhan} Chưa giao xong, tự bấm Bắt đầu ({lan + 1})")
        setattr(self, f"_job_bat_lai_{loai}", self.root.after(3000, bat))

    def bat_tat_gop_acc_chinh(self, tu_dong=False):
        self._huy_hen_bat_lai("gop", tu_dong)
        if not tu_dong:
            self._lan_tu_bat_gop = 0
        if self.luong_gop_acc_chinh and self.luong_gop_acc_chinh.is_alive():
            self.luong_gop_acc_chinh.dung.set()
            self.nhan_gop_acc_chinh.configure(text="Đang dừng...")
            self.in_log("[Gộp acc chính] Dừng theo yêu cầu")
            return
        try:
            self._luu_gop_acc_chinh()
            parse_danh_sach(cai_dat_gop_acc_chinh()["danh_sach"])
        except ValueError as loi:
            messagebox.showerror("Gộp đồ về acc chính", str(loi))
            return
        if not all(self.bien_gop[k].get().strip() for k in ("tai_khoan", "mat_khau", "nhan_vat")):
            messagebox.showinfo("Gộp đồ về acc chính", "Điền tài khoản, mật khẩu, tên nhân vật acc nhận")
            return
        if self.dang_giao_acc_chinh():
            messagebox.showinfo("Gộp đồ về acc chính", "Đang giao dịch cho acc chính (phó bản), chờ xong hoặc dừng trước")
            return
        if self.luong_rut_ngoc and self.luong_rut_ngoc.is_alive():
            messagebox.showinfo("Gộp đồ về acc chính", "Đang rút ngọc từ Thiên Cơ Cẩm Nang, chờ xong hoặc dừng trước")
            return
        if self._dang_nang_cap_vip():
            messagebox.showinfo("Gộp đồ về acc chính", "Đang nâng cấp VIP, chờ xong hoặc dừng trước")
            return
        if self.luong_tao_nv and self.luong_tao_nv.is_alive():
            messagebox.showinfo("Gộp đồ về acc chính", "Đang tạo nhân vật ở tab Tạo nhân vật, chờ xong hoặc dừng trước")
            return
        if getattr(self, "_cho_gop_sau_xv", False):
            return
        if self.luong_xoay_vong and self.luong_xoay_vong.is_alive():
            dat_phien_xoay_vong(False)
            self.luong_xoay_vong.dung.set()
            self.luong_xoay_vong.tat_pho_ban_ngay()
            self.nhan_xoay_vong.configure(text="Đang dừng...")
            self.nhan_gop_acc_chinh.configure(text="Đang dừng xoay vòng...")
            self._cho_gop_sau_xv = True
            self.in_log("[Gộp acc chính] Xoay vòng đang chạy — dừng, đăng xuất acc đang online, "
                        "rồi đăng nhập acc giao dịch")
            self._cho_dung_xv_roi_bat_gop()
            return
        self._khoi_dong_gop_acc_chinh()

    def _cho_dung_xv_roi_bat_gop(self):
        """Xoay vòng tắt hẳn rồi mới gộp: logout acc phó bản, đăng nhập acc nhận / acc nguồn."""
        if not getattr(self, "_cho_gop_sau_xv", False):
            return
        if self.luong_xoay_vong and self.luong_xoay_vong.is_alive():
            self.root.after(500, self._cho_dung_xv_roi_bat_gop)
            return
        self._cho_gop_sau_xv = False
        self._khoi_dong_gop_acc_chinh()

    def _khoi_dong_gop_acc_chinh(self):
        self.luong_gop_acc_chinh = LuongGopAccChinh(self.hang_doi)
        self.luong_gop_acc_chinh.start()
        # Gộp tự đăng nhập acc nhận / nguồn. Luồng tự mở lại (diss, phó bản) không được chiếm client.
        for luong in self.cac_luong_dang_nhap.values():
            luong.dung.set()
        self.nut_gop_acc_chinh.configure(text="Dừng")

    def _luu_giao_acc_chinh(self):
        luu_giao_acc_chinh(**{k: v.get().strip() for k, v in self.bien_gac.items()},
                           chi_hom_nay=self.bien_gac_hom_nay.get(),
                           tat_ca_pho_ban=self.bien_gac_tat_ca_pb.get())
        m1 = parse_gio_chu(self.bien_gac_moc_1.get())
        m2 = parse_gio_chu(self.bien_gac_moc_2.get())
        if m1 is None or m2 is None:
            return
        cau_hinh.dat_chung({KHOA_MOC_GIAO_1: chuoi_gio(m1), KHOA_MOC_GIAO_2: chuoi_gio(m2)})

    def dat_lai_giao_acc_chinh(self):
        if self.luong_giao_acc_chinh and self.luong_giao_acc_chinh.is_alive():
            messagebox.showinfo("Giao dịch cho acc chính", "Đang chạy, bấm Dừng trước")
            return
        if messagebox.askyesno("Giao dịch cho acc chính", "Xóa tiến trình hôm nay, lần sau bắt đầu lại từ trưởng "
                                                          "nhóm đầu tiên?"):
            luu_giao_acc_chinh(tien_trinh={})
            self.nhan_giao_acc_chinh.configure(text="")

    def bat_tat_giao_acc_chinh(self, tu_dong=False):
        self._huy_hen_bat_lai("giao", tu_dong)
        if not tu_dong:
            self._lan_tu_bat_giao = 0
        if self.luong_giao_acc_chinh and self.luong_giao_acc_chinh.is_alive():
            self.luong_giao_acc_chinh.dung.set()
            self.nhan_giao_acc_chinh.configure(text="Đang dừng...")
            self.in_log("[Giao acc chính] Dừng theo yêu cầu")
            return
        self._luu_giao_acc_chinh()
        if not all(self.bien_gac[k].get().strip() for k in ("tai_khoan", "mat_khau", "nhan_vat")):
            self._bao_gac(tu_dong, "Điền tài khoản, mật khẩu, tên nhân vật của acc chính")
            return False
        if self.luong_xoay_vong and self.luong_xoay_vong.is_alive():
            self._bao_gac(tu_dong, "Đang xoay vòng tài khoản, chờ xong hoặc dừng trước")
            return False
        if self.luong_tao_nv and self.luong_tao_nv.is_alive():
            self._bao_gac(tu_dong, "Đang tạo nhân vật ở tab Tạo nhân vật, chờ xong hoặc dừng trước")
            return False
        if self.luong_gop_acc_chinh and self.luong_gop_acc_chinh.is_alive():
            self._bao_gac(tu_dong, "Đang gộp đồ về acc chính, chờ xong hoặc dừng trước")
            return False
        if self.luong_rut_ngoc and self.luong_rut_ngoc.is_alive():
            self._bao_gac(tu_dong, "Đang rút ngọc từ Thiên Cơ Cẩm Nang, chờ xong hoặc dừng trước")
            return False
        if self._dang_nang_cap_vip():
            self._bao_gac(tu_dong, "Đang nâng cấp VIP, chờ xong hoặc dừng trước")
            return False
        self.luong_giao_acc_chinh = LuongGiaoAccChinh(self.hang_doi)
        self.luong_giao_acc_chinh.start()
        cac_tk = self.luong_giao_acc_chinh.cac_tai_khoan()
        for ten, luong in self.cac_luong_dang_nhap.items():
            if ten.lower() in cac_tk:
                luong.dung.set()
        self.nut_giao_acc_chinh.configure(text="Dừng")
        return True

    def _cd_acc_chinh_vip(self):
        """Acc chính nâng cấp VIP = acc nhận trong khung Gộp đồ về acc chính."""
        if getattr(self, "bien_gop", None):
            self._luu_gop_acc_chinh()
        return cai_dat_gop_acc_chinh()

    def nap_bang_nang_cap_vip(self):
        """Đổ nhân vật đã xong level 2 vào bảng chọn ở tab Tạo nhân vật."""
        if not getattr(self, "bang_vip", None):
            return
        import nang_cap_vip as vip
        from nang_cap_nhan_vat import da_lam
        cd = self._cd_acc_chinh_vip()
        hang = vip.dong_bang(
            cau_hinh.tat_ca_muc_tai_khoan(), cd.get("nhan_vat"), cd.get("tai_khoan"),
            da_lam, lambda ten: False, buoc_xong=vip.buoc_da_xong)
        self._vip_hang = hang
        bang = self.bang_vip
        bang.delete(*bang.get_children())
        for i, (tk, ten, trang, xong) in enumerate(hang):
            khoa = ((tk.get("ten_dang_nhap") or "").lower(), chuan_hoa(ten))
            if trang == "vip":
                self.vip_chon[khoa] = False
            elif khoa not in self.vip_chon:
                self.vip_chon[khoa] = True
            o = O_BAT if self.vip_chon.get(khoa) else O_TAT
            bang.insert("", "end", iid=str(i), values=(
                o, tk.get("ten_dang_nhap") or "", ten, vip.mo_ta_bang(xong)))

    def _doi_chon_vip(self, iid):
        tk, ten, trang, _xong = self._vip_hang[int(iid)]
        if trang == "vip":
            self.in_log(f"[Nâng cấp VIP] {ten} đã xong, không chọn lại")
            return
        khoa = ((tk.get("ten_dang_nhap") or "").lower(), chuan_hoa(ten))
        self.vip_chon[khoa] = not self.vip_chon.get(khoa, False)
        self.bang_vip.set(iid, "chon", O_BAT if self.vip_chon[khoa] else O_TAT)

    def _bam_bang_nang_cap_vip(self, su_kien):
        bang = self.bang_vip
        if bang.identify_region(su_kien.x, su_kien.y) != "cell" or bang.identify_column(su_kien.x) != "#1":
            return
        iid = bang.identify_row(su_kien.y)
        if not iid:
            return
        self._doi_chon_vip(iid)
        return "break"

    def _double_click_bang_vip(self, su_kien):
        """Double-click tài khoản / nhân vật: tích hoặc bỏ tích. Cột Chọn để click đơn xử lý."""
        bang = self.bang_vip
        if bang.identify_region(su_kien.x, su_kien.y) != "cell" or bang.identify_column(su_kien.x) == "#1":
            return
        iid = bang.identify_row(su_kien.y)
        if not iid:
            return
        self._doi_chon_vip(iid)
        return "break"

    def bat_tat_het_nang_cap_vip(self):
        """Bấm tiêu đề Chọn: chọn hết hoặc bỏ hết các dòng Level 2."""
        if not self._vip_hang:
            return
        dang_chon = [i for i, (tk, ten, trang, _xong) in enumerate(self._vip_hang)
                     if trang == "level2" and self.vip_chon.get(
                         ((tk.get("ten_dang_nhap") or "").lower(), chuan_hoa(ten)))]
        bat = len(dang_chon) < sum(1 for _, _, trang, _xong in self._vip_hang if trang == "level2")
        for i, (tk, ten, trang, _xong) in enumerate(self._vip_hang):
            if trang != "level2":
                continue
            khoa = ((tk.get("ten_dang_nhap") or "").lower(), chuan_hoa(ten))
            self.vip_chon[khoa] = bat
            self.bang_vip.set(str(i), "chon", O_BAT if bat else O_TAT)

    def _acc_vip_dang_chon(self):
        chon = []
        for tk, ten, trang, _xong in self._vip_hang:
            khoa = ((tk.get("ten_dang_nhap") or "").lower(), chuan_hoa(ten))
            if trang == "level2" and self.vip_chon.get(khoa):
                chon.append(dict(tk, nhan_vat=ten))
        return chon

    def _dang_nang_cap_vip(self):
        return self.luong_nang_cap_vip is not None and self.luong_nang_cap_vip.is_alive()

    def _dat_nut_vip(self, dang_chay=None):
        if getattr(self, "nut_nang_cap_vip", None):
            self.nut_nang_cap_vip.configure(text="Dừng" if dang_chay else "Bắt đầu", state="normal")
        for o in getattr(self, "o_buoc_vip", {}).values():
            o.configure(state="disabled" if dang_chay else "normal")

    def bat_tat_nang_cap_vip(self):
        if self._dang_nang_cap_vip():
            self.luong_nang_cap_vip.dung.set()
            self.nhan_nang_cap_vip.configure(text="Đang dừng...")
            self.in_log("[Nâng cấp VIP] Dừng theo yêu cầu")
            return
        cd = self._cd_acc_chinh_vip()
        if not all((cd.get(k) or "").strip() for k in ("tai_khoan", "mat_khau", "nhan_vat")):
            messagebox.showinfo("Nâng cấp VIP",
                                "Điền tài khoản, mật khẩu, tên nhân vật ở khung Gộp đồ về acc chính")
            return
        if self.luong_xoay_vong and self.luong_xoay_vong.is_alive():
            messagebox.showinfo("Nâng cấp VIP", "Đang xoay vòng, chờ xong hoặc dừng trước")
            return
        if self.dang_giao_acc_chinh():
            messagebox.showinfo("Nâng cấp VIP", "Đang giao hoặc gộp đồ, chờ xong hoặc dừng trước")
            return
        if self.luong_rut_ngoc and self.luong_rut_ngoc.is_alive():
            messagebox.showinfo("Nâng cấp VIP", "Đang rút ngọc, chờ xong hoặc dừng trước")
            return
        if self.luong_tao_nv and self.luong_tao_nv.is_alive():
            messagebox.showinfo("Nâng cấp VIP", "Đang tạo nhân vật, chờ xong hoặc dừng trước")
            return
        chon = self._acc_vip_dang_chon()
        if not chon:
            messagebox.showinfo("Nâng cấp VIP", "Chọn ít nhất một nhân vật Level 2 trong bảng")
            return
        import nang_cap_vip as vip
        cac_buoc = vip.buoc_chon(k for k, var in self.bien_buoc_vip.items() if var.get())
        if not cac_buoc:
            messagebox.showinfo("Nâng cấp VIP", "Tích ít nhất một bước: Kim Vương, thú cưỡi hoặc thời trang")
            return
        con, bo = [], []
        for tk in chon:
            xong_het = all(vip.da_xong_buoc(tk["nhan_vat"], k) for k in cac_buoc)
            (bo if xong_het else con).append(tk)
        if not con:
            messagebox.showinfo("Nâng cấp VIP", "Nhân vật đang chọn đã xong các bước được tích")
            return
        ten_buoc = ", ".join(self._nhan_nut_vip[k] for k in cac_buoc)
        mo_ta = "\n".join(self._mo_ta_buoc_vip[k] for k in cac_buoc)
        ten_chon = ", ".join(tk["nhan_vat"] for tk in con)
        extra = ("\n\nBỏ qua đã xong các bước này: " + ", ".join(tk["nhan_vat"] for tk in bo)) if bo else ""
        if not messagebox.askyesno(
                "Nâng cấp VIP",
                f"Acc chính {cd['nhan_vat']} rút mảnh rồi giao.\n\n{mo_ta}\n\n"
                f"Nhân vật nhận: {ten_chon}.{extra}\n\n"
                "Thiếu mảnh thì không rút. Giao hết tài khoản đang tích, hoặc thiếu mảnh, thì đăng xuất và xoay vòng."):
            return
        self.luong_nang_cap_vip = LuongNangCapVip(self.hang_doi, {
            "ten_dang_nhap": cd["tai_khoan"], "mat_khau": cd["mat_khau"], "nhan_vat": cd["nhan_vat"]},
            cac_tk=con, cac_buoc=cac_buoc)
        self.luong_nang_cap_vip.start()
        for ten, luong in self.cac_luong_dang_nhap.items():
            if ten.lower() in self.luong_nang_cap_vip.cac_tai_khoan():
                luong.dung.set()
        self._dat_nut_vip(True)
        self.in_log(f"[Nâng cấp VIP] {ten_buoc}: acc chính {cd['nhan_vat']} → {ten_chon}")

    def xoay_vong_sau_nang_cap_vip(self):
        """VIP xong danh sách hoặc thiếu mảnh: chờ luồng thoát (đã đăng xuất) rồi tự bấm xoay vòng."""
        if self._dang_nang_cap_vip():
            self.root.after(500, self.xoay_vong_sau_nang_cap_vip)
            return
        if self.luong_xoay_vong and self.luong_xoay_vong.is_alive():
            return
        if not cac_tai_khoan_dang_tich():
            self.in_log("[Nâng cấp VIP] Chưa tích XV tài khoản nào nên không tự xoay vòng")
            return
        self.in_log("[Nâng cấp VIP] Tự bắt đầu xoay vòng phó bản")
        self.bat_tat_xoay_vong()

    def _bao_gac(self, tu_dong, chu):
        if tu_dong:
            if getattr(self, "_bao_gac_cu", None) != chu:
                self._bao_gac_cu = chu
                self.in_log(f"[Giao acc chính] {chu}")
            return
        messagebox.showinfo("Giao dịch cho acc chính", chu)

    def xoay_vong_sau_giao_acc_chinh(self):
        """Giao acc chính xong: chờ luồng giao thoát hẳn (trả client, bật lại phó bản) rồi tự bấm Bắt đầu xoay vòng."""
        if self.luong_giao_acc_chinh and self.luong_giao_acc_chinh.is_alive():
            self.root.after(500, self.xoay_vong_sau_giao_acc_chinh)
            return
        if self.luong_xoay_vong and self.luong_xoay_vong.is_alive():
            return
        if not cac_tai_khoan_dang_tich():
            self.in_log("[Giao acc chính] Xong — chưa tích XV tài khoản nào nên không tự xoay vòng phó bản")
            return
        self.in_log("[Giao acc chính] Xong — tự bắt đầu lại xoay vòng phó bản")
        self.bat_tat_xoay_vong()

    def xoay_vong_sau_gop_acc_chinh(self):
        """Gộp đồ xong: nếu bật tùy chọn, chờ luồng gộp thoát rồi tự bấm Bắt đầu xoay vòng."""
        if not cai_dat_gop_acc_chinh().get("xoay_vong_sau_gop"):
            return
        if self.luong_gop_acc_chinh and self.luong_gop_acc_chinh.is_alive():
            self.root.after(500, self.xoay_vong_sau_gop_acc_chinh)
            return
        if self.luong_xoay_vong and self.luong_xoay_vong.is_alive():
            return
        if not cac_tai_khoan_dang_tich():
            self.in_log("[Gộp đồ] Xong — chưa tích XV tài khoản nào nên không tự xoay vòng phó bản")
            return
        self.in_log("[Gộp đồ] Xong — tự bắt đầu lại xoay vòng phó bản")
        self.bat_tat_xoay_vong()

    def luu_cai_dat_xoay_vong(self):
        """Ghi tab Xoay vòng vào cau_hinh.json (gọi khi đổi ô / checkbox và khi thoát AutoHoc)."""
        try:
            so_nguoi = int(self.bien_xv_so_nguoi.get().strip())
            so_round = int(self.bien_xv_so_round.get().strip())
            if not (1 <= so_nguoi <= SO_NGUOI_MOT_NHOM_TOI_DA and 1 <= so_round <= SO_ROUND_TOI_DA):
                return False
        except (ValueError, AttributeError):
            return False
        cau_hinh.dat_chung({"so_nguoi_mot_nhom": so_nguoi, "xv_so_round": so_round,
                            "xv_chi_sat_tinh": self.bien_xv_chi_sat_tinh.get(),
                            "xv_test": self.bien_xv_test.get(), "xv_chuyen_do": self.bien_xv_chuyen_do.get(),
                            "xv_ngay_moi": self.bien_xv_ngay_moi.get()})
        return True

    def chay_lai_xoay_vong(self):
        """Dừng xoay vòng đang chạy (nếu có), chờ dừng hẳn rồi bắt đầu lại từ tài khoản đầu tiên trong danh sách."""
        if not (self.luong_xoay_vong and self.luong_xoay_vong.is_alive()):
            xoa_xv_tien_trinh()
            self.in_log("[Xoay vòng] Chạy lại từ nhóm 1, tài khoản đầu tiên trong danh sách")
            self.bat_tat_xoay_vong(tu_nhom_1=True)
            return
        if not messagebox.askyesno("Xoay vòng", "Dừng xoay vòng đang chạy rồi bắt đầu lại từ nhóm 1, tài khoản đầu "
                                                "tiên trong danh sách? Nhân vật đã hết lượt hôm nay được bỏ qua."):
            return
        self.luong_xoay_vong.dung.set()
        self.luong_xoay_vong.tat_pho_ban_ngay()
        self.nhan_xoay_vong.configure(text="Đang dừng để chạy lại từ tài khoản đầu tiên...")
        self.in_log("[Xoay vòng] Chạy lại từ đầu: dừng luồng đang chạy, xong thì bắt đầu lại từ tài khoản đầu tiên")

        def cho_dung():
            if self.luong_xoay_vong and self.luong_xoay_vong.is_alive():
                self.root.after(500, cho_dung)
                return
            xoa_xv_tien_trinh()
            self.bat_tat_xoay_vong(tu_nhom_1=True)
        cho_dung()

    def lam_moi_danh_sach_xoay_vong(self):
        """Xóa bộ đếm phó bản hôm nay của mọi nhân vật (PMP, Sơ, Sát Tinh) rồi xoay vòng lại từ nhóm 1."""
        dang_chay = bool(self.luong_xoay_vong and self.luong_xoay_vong.is_alive())
        if not messagebox.askyesno("Xoay vòng", "Xóa toàn bộ lịch sử phó bản hôm nay (số vòng PMP, Sơ, Sát Tinh, "
                                                "hết lượt) của mọi nhân vật rồi bắt đầu lại từ nhóm 1?"
                                   + ("\nXoay vòng đang chạy sẽ dừng trước." if dang_chay else "")
                                   + "\nNhân vật thật sự đã hết lượt trong game thì NPC vẫn báo hết lượt."):
            return

        def xoa_va_chay():
            if self.luong_xoay_vong and self.luong_xoay_vong.is_alive():
                self.root.after(500, xoa_va_chay)
                return

            def xoa(cai_dat):
                pmp = cai_dat.get("pho_ban_pmp")
                if pmp:
                    pmp["hom_nay"] = {}
            ds = cau_hinh.cac_nhan_vat()
            cau_hinh.cap_nhat_tat_ca_nhan_vat(lambda cai_dat: xoa(cai_dat) or True)
            xoa_xv_tien_trinh()
            self.in_log(f"[Xoay vòng] Làm mới danh sách: đã xóa lịch sử phó bản hôm nay của {len(ds)} nhân vật, "
                        "bắt đầu lại từ nhóm 1")
            self.bat_tat_xoay_vong(tu_nhom_1=True)

        if dang_chay:
            self.luong_xoay_vong.dung.set()
            self.luong_xoay_vong.tat_pho_ban_ngay()
            self.nhan_xoay_vong.configure(text="Đang dừng để làm mới danh sách...")
            self.in_log("[Xoay vòng] Làm mới danh sách: dừng luồng đang chạy")
        xoa_va_chay()

    def nhom_tiep_theo_xoay_vong(self):
        """Round đang kẹt: đội viên giao đồ cho trưởng nhóm rồi xoay sang round / nhóm kế tiếp."""
        luong = self.luong_xoay_vong
        if not (luong and luong.is_alive()):
            messagebox.showinfo("Nhóm tiếp theo", "Xoay vòng chưa chạy")
            return
        if not messagebox.askyesno("Nhóm tiếp theo", "Kết thúc round đang đi: đội viên còn trong game giao đồ cho "
                                                     "trưởng nhóm, rồi xoay sang round / nhóm kế tiếp?"):
            return
        if not luong.nhom_tiep_theo():
            messagebox.showinfo("Nhóm tiếp theo", "Xoay vòng đang đăng nhập / tạo nhân vật / giao dịch cuối round, "
                                                  "bấm lại sau")
            return
        self.in_log("[Xoay vòng] Nhóm tiếp theo: kết thúc round đang đi, giao dịch cho trưởng nhóm rồi sang "
                    "round / nhóm kế tiếp")

    def giao_dich_ngay_xoay_vong(self):
        """
        Đội viên giao đồ mới nhặt cho trưởng nhóm ngay, không chờ xong phó bản. Xoay vòng đang chạy thì nhờ luồng xoay
        vòng làm (nó đang điều khiển nhóm); không thì tự tìm nhóm trong game của các nhân vật đang chạy trong auto.
        """
        luong = self.luong_xoay_vong
        if luong and luong.is_alive():
            if not luong.giao_dich_ngay():
                messagebox.showinfo("Giao dịch ngay", "Xoay vòng đang đăng nhập / lập nhóm / giao dịch cuối round, "
                                                      "bấm lại sau khi nhóm đã đi phó bản")
                return
            self.in_log("[Xoay vòng] Giao dịch ngay: nhóm đang đi phó bản sẽ tạm dừng, đội viên giao đồ cho trưởng "
                        "nhóm rồi đi tiếp")
            return
        if self.luong_giao_dich_ngay and self.luong_giao_dich_ngay.is_alive():
            messagebox.showinfo("Giao dịch ngay", "Đang giao dịch, chờ xong rồi bấm lại")
            return
        if self.luong_giao_acc_chinh and self.luong_giao_acc_chinh.is_alive():
            messagebox.showinfo("Giao dịch ngay", "Đang giao dịch cho acc chính, chờ xong hoặc dừng trước")
            return
        if self.luong_gop_acc_chinh and self.luong_gop_acc_chinh.is_alive():
            messagebox.showinfo("Giao dịch ngay", "Đang gộp đồ về acc chính, chờ xong hoặc dừng trước")
            return
        self.luong_giao_dich_ngay = LuongGiaoDichNgay(list(self.cac_luong.values()), self.hang_doi)
        self.luong_giao_dich_ngay.start()

    def test_nhom_online_xoay_vong(self):
        """Đi thử 1 lượt phó bản với các nhân vật đang trong game, không đăng xuất để ghép đúng nhóm xoay vòng."""
        if self.luong_xoay_vong and self.luong_xoay_vong.is_alive():
            messagebox.showinfo("Test nhóm online", "Xoay vòng đang chạy, bấm Dừng trước")
            return
        if self.luong_tao_nv and self.luong_tao_nv.is_alive():
            messagebox.showinfo("Test nhóm online", "Đang tạo nhân vật ở tab Tạo nhân vật, chờ xong hoặc dừng trước")
            return
        if self.luong_giao_acc_chinh and self.luong_giao_acc_chinh.is_alive():
            messagebox.showinfo("Test nhóm online", "Đang giao dịch cho acc chính, chờ xong hoặc dừng trước")
            return
        if self.luong_gop_acc_chinh and self.luong_gop_acc_chinh.is_alive():
            messagebox.showinfo("Test nhóm online", "Đang gộp đồ về acc chính, chờ xong hoặc dừng trước")
            return
        if self._chan_neu_chua_kich_hoat():
            return
        nhom = nhom_dang_online()
        if not nhom:
            messagebox.showinfo("Test nhóm online", "Không có nhân vật nào đang trong game (ngoài acc chính / acc train)")
            return
        chi_st = self.bien_xv_chi_sat_tinh.get()
        luot = "1 lượt Sát Tinh" if chi_st else "1 lượt PMP"
        if not messagebox.askyesno(
                "Test nhóm online",
                f"Đi thử {luot} với {len(nhom)} nhân vật đang trong game:\n{', '.join(tv.ten for tv in nhom)}\n\n"
                f"Trưởng nhóm: {nhom[0].ten}\n\nKhông đăng xuất / đăng nhập lại. Xong lượt thì về thành"
                f"{', đội viên giao đồ cho trưởng nhóm' if self.bien_xv_chuyen_do.get() else ''} rồi dừng."):
            return
        self.luong_xoay_vong = LuongXoayVong(self.hang_doi, 1, True, self.bien_xv_chuyen_do.get(), False, chi_st,
                                             nhom_online=nhom)
        dat_phien_xoay_vong(True)
        self.luong_xoay_vong.start()
        cac_tk = self.luong_xoay_vong.cac_tai_khoan()
        for ten, luong in self.cac_luong_dang_nhap.items():
            if ten.lower() in cac_tk:
                luong.dung.set()
        self._cap_nhat_nut_xoay_vong(True)

    def _cap_nhat_nut_xoay_vong(self, dang_chay):
        self.nut_xoay_vong.dat_trang_thai(dang_chay)

    def bat_tat_xoay_vong(self, tu_nhom_1=False):
        if self.luong_xoay_vong and self.luong_xoay_vong.is_alive():
            dat_phien_xoay_vong(False)
            self.luong_xoay_vong.dung.set()
            self.luong_xoay_vong.tat_pho_ban_ngay()
            self.nhan_xoay_vong.configure(text="Đang dừng...")
            self.in_log("[Xoay vòng] Dừng theo yêu cầu (tắt Phó bản nhóm đang đi)")
            return
        if self.luong_tao_nv and self.luong_tao_nv.is_alive():
            messagebox.showinfo("Xoay vòng", "Đang tạo nhân vật ở tab Tạo nhân vật, chờ xong hoặc dừng trước")
            return
        if self.luong_giao_acc_chinh and self.luong_giao_acc_chinh.is_alive():
            messagebox.showinfo("Xoay vòng", "Đang giao dịch cho acc chính, chờ xong hoặc dừng trước")
            return
        if self._dang_nang_cap_vip():
            messagebox.showinfo("Xoay vòng", "Đang nâng cấp VIP, chờ xong hoặc dừng trước")
            return
        if not cac_tai_khoan_dang_tich():
            messagebox.showinfo("Xoay vòng", "Chưa tích XV (xoay vòng) tài khoản phó bản nào ở tab Tài khoản")
            return
        if not self.luu_cai_dat_xoay_vong():
            messagebox.showerror("Xoay vòng",
                                 f"Số người mỗi nhóm (1–{SO_NGUOI_MOT_NHOM_TOI_DA}) và số round (1–{SO_ROUND_TOI_DA}) "
                                 "phải là số hợp lệ")
            return
        if self.luong_gop_acc_chinh and self.luong_gop_acc_chinh.is_alive():
            try:
                so_nguoi = int(self.bien_xv_so_nguoi.get().strip())
            except (ValueError, AttributeError):
                so_nguoi = None
            if not co_the_gop_song_song_xv(so_nguoi):
                messagebox.showinfo(
                    "Xoay vòng",
                    f"Đang gộp đồ về acc chính — chỉ xoay vòng song song khi "
                    f"≤ {SO_NGUOI_CHO_PHEP_GOP_SONG_SONG} người/nhóm (đang đặt {so_nguoi or '?'}). "
                    "Giảm số người mỗi nhóm hoặc dừng gộp trước.")
                return
            self.in_log(f"[Xoay vòng] Chạy song song gộp đồ (nhóm {so_nguoi} người)")
        if self._chan_neu_chua_kich_hoat():
            return
        self.luong_xoay_vong = LuongXoayVong(self.hang_doi, int(self.bien_xv_so_round.get()),
                                             self.bien_xv_test.get(), self.bien_xv_chuyen_do.get(),
                                             self.bien_xv_ngay_moi.get(), self.bien_xv_chi_sat_tinh.get(),
                                             tu_nhom_1=tu_nhom_1)
        dat_phien_xoay_vong(True)
        self.luong_xoay_vong.start()
        cac_tk = self.luong_xoay_vong.cac_tai_khoan()
        for ten, luong in self.cac_luong_dang_nhap.items():
            if ten.lower() in cac_tk:
                luong.dung.set()
        self._cap_nhat_nut_xoay_vong(True)

    def nap_form_pho_ban(self, ten):
        cai_dat = cau_hinh.cua_nhan_vat(ten)
        pmp = cai_dat_pmp(cai_dat)
        self.nhan_pho_ban.configure(text=f"Cài đặt phó bản cho: {ten}")
        self.bien_pmp_bat.set(pmp["bat"])
        self.bien_pmp_so_vong.set(str(pmp["so_vong"]))
        self.bien_pmp_sat_tinh.set(pmp["sat_tinh"])
        self.bien_pmp_truong_khong_danh.set(pmp["truong_khong_danh"])
        self.nap_form_ac_tac(cai_dat)
        self.hien_hom_nay(cai_dat)

    def hien_hom_nay(self, cai_dat):
        o = self.nhan_pmp_hom_nay
        o.configure(state="normal")
        o.delete("1.0", "end")
        for chu, la_so in cac_doan_hom_nay(cai_dat):
            o.insert("end", chu, ("so",) if la_so else ())
        o.configure(state="disabled")

    def doc_form_pho_ban(self):
        """Các ô của tab Phó bản (không gồm bộ đếm hôm nay), None nếu chưa chọn nhân vật / nhập sai."""
        if self.ten_dang_sua is None:
            self.bien_pmp_bat.set(False)
            messagebox.showinfo("Phó bản", "Chọn một nhân vật trong danh sách trước")
            return None
        try:
            so_vong = int(self.bien_pmp_so_vong.get().strip())
            if not 0 <= so_vong <= 99:
                raise ValueError
        except ValueError:
            messagebox.showerror("Cài đặt chưa đúng", "Số vòng mỗi ngày phải là số từ 0 tới 99")
            return None
        return {"bat": self.bien_pmp_bat.get(), "so_vong": so_vong, "sat_tinh": self.bien_pmp_sat_tinh.get(),
                "truong_khong_danh": self.bien_pmp_truong_khong_danh.get()}

    def ap_dung_pho_ban_tat_ca(self):
        gia_tri = self.doc_form_pho_ban()
        if gia_tri is None:
            return

        def sua(cai_dat):
            cai_dat["pho_ban_pmp"] = dict(cai_dat_pmp(cai_dat), **gia_tri)
            if gia_tri["bat"]:
                cai_dat["bat_chuyen_sinh"] = False
        cau_hinh.cap_nhat_tat_ca_nhan_vat(lambda cai_dat: sua(cai_dat) or True)
        if gia_tri["bat"]:
            self.ve_lai_bang()
            self.in_log("Bật phó bản cho tất cả nhân vật: đã TẮT auto chuyển sinh của mọi nhân vật")
        mac_dinh = cau_hinh.mac_dinh()
        mac_dinh["pho_ban_pmp"] = dict(cai_dat_pmp(mac_dinh), **gia_tri,
                                       hom_nay=dict(cau_hinh.MAC_DINH_PHO_BAN_PMP["hom_nay"]))
        cau_hinh.dat_mac_dinh(mac_dinh)
        self.nap_form_pho_ban(self.ten_dang_sua)
        self.in_log("Đã áp dụng cài đặt phó bản cho tất cả nhân vật và làm mặc định cho nhân vật mới")

    def luu_pho_ban(self):
        gia_tri = self.doc_form_pho_ban()
        if gia_tri is None:
            return
        bat = gia_tri["bat"]
        cu = cau_hinh.cua_nhan_vat(self.ten_dang_sua)
        tat_chuyen_sinh = bat and not cai_dat_pmp(cu)["bat"] and cu["bat_chuyen_sinh"]

        def sua(cai_dat):
            cai_dat["pho_ban_pmp"] = dict(cai_dat_pmp(cai_dat), **gia_tri)
            if tat_chuyen_sinh:
                cai_dat["bat_chuyen_sinh"] = False
        cau_hinh.sua_nhan_vat(self.ten_dang_sua, sua)
        moi = cau_hinh.cua_nhan_vat(self.ten_dang_sua)
        self.nap_form_pho_ban(self.ten_dang_sua)
        self.ve_lai_bang()
        if bat != cai_dat_pmp(cu)["bat"]:
            self.in_log(f"{'BẬT' if bat else 'TẮT'} tự đi Phiêu Miễu Phong cho {self.ten_dang_sua}"
                        + (", TẮT auto chuyển sinh" if tat_chuyen_sinh else "")
                        + (" - chạy khi bấm Bắt đầu xoay vòng (tab Phó bản)" if bat else ""))
        else:
            self.in_log(f"Đã lưu cài đặt phó bản của {self.ten_dang_sua}")

    def dat_lai_pho_ban(self):
        if self.ten_dang_sua is None:
            return

        def sua(cai_dat):
            cai_dat["pho_ban_pmp"] = dict(cai_dat_pmp(cai_dat), hom_nay=dict(cau_hinh.MAC_DINH_PHO_BAN_PMP["hom_nay"]))
        cau_hinh.sua_nhan_vat(self.ten_dang_sua, sua)
        for luong in self.cac_luong.values():
            if luong.ten == self.ten_dang_sua:
                luong.pho_ban.nghi_den = 0.0
        self.nap_form_pho_ban(self.ten_dang_sua)
        self.in_log(f"Đã đặt lại lượt Phiêu Miễu Phong và Sát Tinh hôm nay của {self.ten_dang_sua}")

    def nap_form_auto_click(self, ten):
        ac = auto_click.cai_dat_auto_click(cau_hinh.cua_nhan_vat(ten))
        self.nhan_auto_click.configure(text=f"Cài đặt auto click cho: {ten}")
        self.bien_ac_bat.set(ac["bat"])
        self.bien_ac_giay.set(f"{ac['giay']:g}")
        for phim, bien in self.bien_ac_phim.items():
            bien.set(phim in ac["cac_phim"])

    def doc_form_auto_click(self):
        """Đọc phần Auto click (tab Tiện ích). Sai dữ liệu thì báo ValueError."""
        try:
            giay = float(self.bien_ac_giay.get().strip().replace(",", "."))
        except ValueError:
            raise ValueError("Số giây phải là số, vd. 0.5") from None
        if not auto_click.GIAY_TOI_THIEU <= giay <= auto_click.GIAY_TOI_DA:
            raise ValueError(f"Số giây phải từ {auto_click.GIAY_TOI_THIEU} tới {auto_click.GIAY_TOI_DA:g}")
        return {"bat": self.bien_ac_bat.get(), "giay": giay,
                "cac_phim": [phim for phim, bien in self.bien_ac_phim.items() if bien.get()]}

    def luu_auto_click(self):
        if self.ten_dang_sua is None:
            self.bien_ac_bat.set(False)
            for bien in self.bien_ac_phim.values():
                bien.set(False)
            messagebox.showinfo("Auto click", "Chọn một nhân vật trong danh sách trước")
            return
        try:
            ac = self.doc_form_auto_click()
        except ValueError as loi:
            messagebox.showerror("Cài đặt chưa đúng", str(loi))
            return
        cai_dat = cau_hinh.cua_nhan_vat(self.ten_dang_sua)
        cu = auto_click.cai_dat_auto_click(cai_dat)
        cai_dat["auto_click"] = ac
        cau_hinh.dat_nhan_vat(self.ten_dang_sua, cai_dat)
        self.nap_form_auto_click(self.ten_dang_sua)
        if auto_click.cai_dat_auto_click(cai_dat) == cu:
            return
        phim = " ".join(f"F{p}" for p in ac["cac_phim"]) or "chưa tích phím nào"
        self.in_log(f"{self.ten_dang_sua}: {'BẬT' if ac['bat'] else 'TẮT'} auto click"
                    + (f" ({phim}, mỗi {ac['giay']:g} giây)" if ac["bat"] else "")
                    + (" - chưa tích ô Auto nên chưa bấm" if ac["bat"] and not cai_dat["bat_auto"] else ""))

    def ap_dung_auto_click_tat_ca(self):
        """Chép phím và số giây (không gồm bật/tắt) cho mọi nhân vật và làm mặc định cho nhân vật mới."""
        if self.ten_dang_sua is None:
            return
        try:
            ac = self.doc_form_auto_click()
        except ValueError as loi:
            messagebox.showerror("Cài đặt chưa đúng", str(loi))
            return
        chung = {"cac_phim": ac["cac_phim"], "giay": ac["giay"]}
        cai_dat = cau_hinh.cua_nhan_vat(self.ten_dang_sua)
        cai_dat["auto_click"] = ac
        cau_hinh.dat_nhan_vat(self.ten_dang_sua, cai_dat)
        def chep(_ten, cai_dat):
            cai_dat["auto_click"] = dict(auto_click.cai_dat_auto_click(cai_dat), **chung)
            return cai_dat
        cau_hinh.thay_tat_ca_nhan_vat(chep)
        mac_dinh = cau_hinh.mac_dinh()
        mac_dinh["auto_click"] = dict(auto_click.cai_dat_auto_click({}), **chung)
        cau_hinh.dat_mac_dinh(mac_dinh)
        self.in_log("Đã áp dụng phím auto click cho tất cả nhân vật và làm mặc định cho nhân vật mới")

    def _tao_tab_tien_ich(self, so_tay):
        tab = self._tab_cuon(so_tay, "Tiện ích")
        khung = ttk.LabelFrame(tab, text="Vứt rác", padding=8)
        khung.pack(fill="x")
        chung = cau_hinh.chung()
        self.bien_vut_rac = tk.BooleanVar(value=chung["bat_vut_rac"])
        ttk.Checkbutton(khung, text="Tự vứt rác cho mọi nhân vật trong auto", variable=self.bien_vut_rac,
                        command=self.luu_vut_rac).grid(row=0, column=0, columnspan=3, sticky="w")
        dong = ttk.Frame(khung)
        dong.grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Label(dong, text="Kiểm tra túi mỗi (giây)").pack(side="left")
        self.bien_giay_vut_rac = tk.StringVar(value=str(chung["giay_giua_moi_lan_vut_rac"]))
        ttk.Spinbox(dong, from_=10, to=3600, textvariable=self.bien_giay_vut_rac, width=6).pack(side="left", padx=8)
        dong = ttk.Frame(khung)
        dong.grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self.bien_vut_duoi_sao = tk.BooleanVar(value=chung["vut_trang_bi_duoi_sao"])
        ttk.Checkbutton(dong, text="Vứt cả trang bị dưới", variable=self.bien_vut_duoi_sao,
                        command=self.luu_vut_rac).pack(side="left")
        self.bien_so_sao = tk.StringVar(value=str(chung["so_sao_toi_thieu"]))
        ttk.Spinbox(dong, from_=1, to=9, textvariable=self.bien_so_sao, width=4).pack(side="left", padx=4)
        ttk.Label(dong, text="sao").pack(side="left")
        ttk.Button(dong, text="Lưu", command=self.luu_vut_rac).pack(side="left", padx=(8, 0))
        nut = ttk.Frame(khung)
        nut.grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Button(nut, text="Xem rác (ghi ra nhật ký)", command=lambda: self.gui_yeu_cau_rac("xem")).pack(side="left")
        ttk.Button(nut, text="Vứt rác ngay", command=lambda: self.gui_yeu_cau_rac("vut")).pack(side="left", padx=6)
        ttk.Label(khung, text="Rác là trang bị có dòng \"Chưa giám định\" khi rê chuột xem, và (nếu tích) trang bị "
                              "đã giám định có số sao ít hơn số đã chọn (vd. chọn 9 thì vứt 0-8 sao, giữ 9 sao). "
                              "Trang bị không có sao, Phi Hoàng Thạch và vật phẩm khác không bị đụng tới. "
                              "Vứt là tiêu hủy luôn, không lấy lại được - bấm \"Xem rác\" trước.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").grid(
            row=4, column=0, columnspan=3, sticky="w", pady=(8, 0))

        khung = ttk.LabelFrame(tab, text="Auto duyệt", padding=8)
        khung.pack(fill="x", pady=(8, 0))
        self.bien_tu_duyet = tk.BooleanVar(value=chung["tu_duyet_popup"])
        ttk.Checkbutton(khung, text="Auto duyệt: popup cần xác nhận hiện lên thì tự bấm Duyệt",
                        variable=self.bien_tu_duyet, command=self.luu_tu_duyet).pack(anchor="w")
        self.bien_nhan_ty_thi = tk.BooleanVar(value=chung["tu_nhan_ty_thi"])
        ttk.Checkbutton(khung, text="Nhận cả lời mời tỷ thí (tỷ thí có thể bị giết)",
                        variable=self.bien_nhan_ty_thi, command=self.luu_tu_duyet).pack(anchor="w", padx=(20, 0))
        ttk.Label(khung, text="Áp dụng cho mọi cửa sổ game: mang trang bị sẽ bị khóa, tiêu hủy vật phẩm, lời mời "
                              "vào nhóm / Kéo / cưỡi chung / kết bạn, và mọi hộp hỏi khác - kể cả thoát game, mất "
                              "kết nối (đóng game), phóng sinh trân thú, bỏ nhiệm vụ, rời bang. Tự duyệt được ghi "
                              "vào nhật ký.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(6, 0))

        khung = ttk.LabelFrame(tab, text="Tự mua và dùng vật phẩm", padding=8)
        khung.pack(fill="x", pady=(8, 0))
        self.bien_tu_mua_dung = {}
        for khoa, lop in (("tu_dung_x2", TuDungX2), ("tu_dung_can_khon_ho", TuDungCanKhonHo)):
            self.bien_tu_mua_dung[khoa] = tk.BooleanVar(value=chung[khoa])
            ttk.Checkbutton(khung, text=f"Hết {lop.TEN_HIEU_UNG} thì tự dùng {lop.TEN_VAT_PHAM}, "
                                        f"túi hết thì tự mua {lop.SO_MUA_MOI_LAN} cái",
                            variable=self.bien_tu_mua_dung[khoa],
                            command=lambda khoa=khoa, lop=lop: self.luu_tu_mua_dung(khoa, lop)).pack(anchor="w")
        ttk.Label(khung, text="Áp dụng cho nhân vật đang bật Auto, kiểm tra mỗi 30 giây; hết hiệu ứng thì dùng 1 cái. "
                              "Thời gian x2 đọc ở dòng cuối bảng nhiệm vụ (Alt+Q), Càn Khôn Hồ đọc ở buff trên nhân "
                              "vật. Mua ở Tiệm KNB (nút Nguyên Bảo trên minimap) mục Nhiệt Mại Thương Phẩm, chỉ mua "
                              "khi giá 0 KNB và ô \"Xác nhận mua\" không tích.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(6, 0))

        self._tao_khung_dung_phieu_knb(tab)

        self._tao_phan_auto_click(tab)

        khung = ttk.LabelFrame(tab, text="Auto chat Thế giới", padding=8)
        khung.pack(fill="x", pady=(8, 0))
        self.bien_chat = tk.BooleanVar(value=chung["chat_the_gioi"])
        ttk.Checkbutton(khung, text="Tự chat kênh Thế giới", variable=self.bien_chat,
                        command=self.luu_chat_the_gioi).pack(anchor="w")
        dong = ttk.Frame(khung)
        dong.pack(fill="x", pady=(4, 0))
        ttk.Label(dong, text="Nội dung").pack(side="left")
        self.bien_noi_dung_chat = tk.StringVar(value=chung["noi_dung_chat_the_gioi"])
        o_chat = ttk.Entry(dong, textvariable=self.bien_noi_dung_chat)
        o_chat.pack(side="left", fill="x", expand=True, padx=(8, 0))
        o_chat.bind("<Return>", lambda _su_kien: self.luu_chat_the_gioi())
        dong = ttk.Frame(khung)
        dong.pack(fill="x", pady=(4, 0))
        ttk.Label(dong, text="Chat mỗi (giây)").pack(side="left")
        self.bien_giay_chat = tk.StringVar(value=str(chung["giay_chat_the_gioi"]))
        ttk.Spinbox(dong, from_=GIAY_CHAT_TOI_THIEU, to=3600, textvariable=self.bien_giay_chat,
                    width=6).pack(side="left", padx=8)
        ttk.Label(dong, text="Nhân vật").pack(side="left")
        self.bien_nv_chat = tk.StringVar(value=chung["nhan_vat_chat_the_gioi"] or MOI_NHAN_VAT_CHAT)
        self.chon_nv_chat = ttk.Combobox(dong, textvariable=self.bien_nv_chat, width=28, state="readonly",
                                         postcommand=self._nap_ds_nv_chat)
        self.chon_nv_chat.pack(side="left", padx=6)
        ttk.Button(dong, text="Lưu", command=self.luu_chat_the_gioi).pack(side="left")
        ttk.Label(khung, text="Tích vào là gửi ngay một lần, sau đó cứ đủ số giây lại gửi lại. Chọn một nhân vật thì "
                              "chỉ nhân vật đó chat, không thì mọi nhân vật đang bật Auto cùng chat. Chat dồn quá "
                              "nhanh (vd. vừa chat tay) thì game báo \"không nên nói chuyện với tốc độ quá nhanh\" và "
                              "bỏ lượt đó.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(6, 0))

    def _tao_khung_dung_phieu_knb(self, tab):
        cd = cai_dat_dung_phieu_knb()
        khung = ttk.LabelFrame(tab, text="Dùng Phiếu KNB trong túi", padding=8)
        khung.pack(fill="x", pady=(8, 0))
        ttk.Label(khung, text="Nhân vật (đang trong game)").grid(row=0, column=0, sticky="w", pady=1)
        self.bien_pknb_nhan_vat = tk.StringVar(value=cd.get("nhan_vat") or "")
        self.o_pknb_nhan_vat = ttk.Combobox(khung, textvariable=self.bien_pknb_nhan_vat, width=24,
                                            postcommand=self._nap_ds_nhan_vat_pknb)
        self.o_pknb_nhan_vat.grid(row=0, column=1, sticky="w", padx=4, pady=1)
        dong_doc = ttk.Frame(khung)
        dong_doc.grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Button(dong_doc, text="Đọc túi", command=self._doc_tui_phieu_knb).pack(side="left")
        self.nhan_pknb_doc = ttk.Label(dong_doc, text="", foreground="gray")
        self.nhan_pknb_doc.pack(side="left", padx=8)
        ttk.Label(khung, text="Phiếu trong túi", anchor="nw").grid(row=2, column=0, sticky="nw", pady=(4, 1))
        self.khung_pknb_checkbox = ttk.Frame(khung)
        self.khung_pknb_checkbox.grid(row=2, column=1, sticky="nw", padx=4, pady=(4, 1))
        self._pknb_bien = {}
        dong_che_do = ttk.Frame(khung)
        dong_che_do.grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Label(dong_che_do, text="Cách dùng").pack(side="left")
        self.bien_pknb_che_do = tk.StringVar(value=cd.get("che_do") or CHE_DO_F)
        ttk.Radiobutton(dong_che_do, text="F1–F3 (nhanh, như gán phím tắt)", variable=self.bien_pknb_che_do,
                        value=CHE_DO_F, command=self._luu_che_do_phieu_knb).pack(side="left", padx=(8, 0))
        ttk.Radiobutton(dong_che_do, text="Túi (UseItem)", variable=self.bien_pknb_che_do, value=CHE_DO_TUI,
                        command=self._luu_che_do_phieu_knb).pack(side="left", padx=8)
        dong = ttk.Frame(khung)
        dong.grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.nut_dung_phieu_knb = ttk.Button(dong, text="Bắt đầu", command=self.bat_tat_dung_phieu_knb)
        self.nut_dung_phieu_knb.pack(side="left")
        self.nhan_dung_phieu_knb = ttk.Label(dong, text="")
        self.nhan_dung_phieu_knb.pack(side="left", padx=8)
        ttk.Label(khung, text="F1–F3: tự gán tối đa 3 loại phiếu tick (nhiều nhất trước) lên F1/F2/F3 rồi spam "
                              "DoAction như bấm phím tay. Có thể tự kéo phiếu lên F1–F3 trước — auto vẫn gán lại "
                              "lúc Bắt đầu. Tự dừng khi KNB đầy. Đóng Thương khố; bật Auto duyệt.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").grid(
            row=5, column=0, columnspan=2, sticky="w", pady=(6, 0))

    def _luu_che_do_phieu_knb(self):
        che = self.bien_pknb_che_do.get()
        if che in (CHE_DO_F, CHE_DO_TUI):
            luu_dung_phieu_knb(che_do=che)

    def _nap_ds_nhan_vat_pknb(self):
        self.o_pknb_nhan_vat.configure(values=self._ten_nhan_vat_online())

    def _ve_pknb_checkbox(self, gom):
        for nut in self.khung_pknb_checkbox.winfo_children():
            nut.destroy()
        self._pknb_bien = {}
        self._pknb_gom = dict(gom)
        da_chon = set(cai_dat_dung_phieu_knb().get("phieu_chon") or [])
        mac_dinh_chon = not da_chon
        for k in sorted(gom.keys(), key=lambda x: x):
            muc = gom[k]
            hien = f"{muc['ten']} × {muc['tong']}"
            var = tk.BooleanVar(value=mac_dinh_chon or k in da_chon)
            self._pknb_bien[k] = var
            ttk.Checkbutton(self.khung_pknb_checkbox, text=hien, variable=var).pack(anchor="w")

    def _doc_tui_phieu_knb(self):
        ten = unicodedata.normalize("NFC", self.bien_pknb_nhan_vat.get().strip())
        if not ten:
            messagebox.showinfo("Dùng Phiếu KNB", "Chọn nhân vật đang trong game")
            return
        luong_nv = self._luong_nhan_vat_theo_ten(ten)
        if luong_nv is None:
            messagebox.showinfo("Dùng Phiếu KNB", f"Không thấy {ten} trong game")
            return
        try:
            gom = liet_ke_phieu(luong_nv.game.lua)
        except (LoiLua, OSError) as loi:
            self.in_log(f"[Phiếu KNB] Lỗi đọc túi: {loi}")
            self.nhan_pknb_doc.configure(text="Lỗi đọc túi")
            return
        self._ve_pknb_checkbox(gom)
        if gom:
            self.nhan_pknb_doc.configure(text=ds_hien_thi_ui(gom)[0] if len(gom) == 1
                                       else f"{len(gom)} loại, {sum(m['tong'] for m in gom.values())} phiếu")
        else:
            self.nhan_pknb_doc.configure(text="Không có Phiếu KNB trong túi")
        luu_dung_phieu_knb(nhan_vat=ten)

    def _tap_phieu_pknb_da_chon(self):
        return [k for k, var in self._pknb_bien.items() if var.get()]

    def bat_tat_dung_phieu_knb(self):
        tieu_de = "Dùng Phiếu KNB"
        if self.luong_dung_phieu_knb and self.luong_dung_phieu_knb.is_alive():
            self.luong_dung_phieu_knb.dung.set()
            self.nhan_dung_phieu_knb.configure(text="Đang dừng...")
            self.in_log("[Phiếu KNB] Dừng theo yêu cầu")
            return
        ten = unicodedata.normalize("NFC", self.bien_pknb_nhan_vat.get().strip())
        if not ten:
            messagebox.showinfo(tieu_de, "Chọn nhân vật đang trong game")
            return
        tap = self._tap_phieu_pknb_da_chon()
        if not tap:
            messagebox.showinfo(tieu_de, "Bấm «Đọc túi» và tick ít nhất một loại phiếu")
            return
        luong_nv = self._luong_nhan_vat_theo_ten(ten)
        if luong_nv is None:
            messagebox.showinfo(tieu_de, f"Không thấy {ten} trong game")
            return
        pid = luong_nv.game.lua.pid
        if self.dang_giao_acc_chinh() or (self.luong_xoay_vong and self.luong_xoay_vong.dang_dieu_khien(pid)):
            messagebox.showinfo(tieu_de, "Đang giao / gộp đồ hoặc xoay vòng đang điều khiển nhân vật này")
            return
        che_do = self.bien_pknb_che_do.get() if hasattr(self, "bien_pknb_che_do") else CHE_DO_F
        if che_do not in (CHE_DO_F, CHE_DO_TUI):
            che_do = CHE_DO_F
        luu_dung_phieu_knb(nhan_vat=ten, phieu_chon=tap, che_do=che_do)
        self.luong_dung_phieu_knb = LuongDungPhieuKNB(self.hang_doi, luong_nv.game, ten, tap, che_do)
        self.luong_dung_phieu_knb.start()
        self.nut_dung_phieu_knb.configure(text="Dừng")

    def _nap_ds_nv_chat(self):
        ds = [luong.ten for luong in self.cac_luong.values() if luong.ten]
        hien_tai = self.bien_nv_chat.get()
        if hien_tai not in ds and hien_tai != MOI_NHAN_VAT_CHAT:
            ds.insert(0, hien_tai)
        self.chon_nv_chat.configure(values=[MOI_NHAN_VAT_CHAT] + ds)

    def luu_chat_the_gioi(self):
        chung = cau_hinh.chung()
        bat = self.bien_chat.get()
        noi_dung = self.bien_noi_dung_chat.get().strip()
        try:
            giay = so_nguyen(self.bien_giay_chat.get(), "Số giây giữa hai lần chat")
            if giay < GIAY_CHAT_TOI_THIEU:
                raise ValueError(f"Số giây giữa hai lần chat phải từ {GIAY_CHAT_TOI_THIEU} trở lên")
            if bat and not noi_dung:
                raise ValueError("Nhập nội dung chat trước khi bật")
            ma_lua_chat(noi_dung)
        except (ValueError, LoiChat) as loi:
            if bat and not chung["chat_the_gioi"]:
                self.bien_chat.set(False)
            messagebox.showerror("Cài đặt chưa đúng", str(loi))
            return
        nhan_vat = "" if self.bien_nv_chat.get() == MOI_NHAN_VAT_CHAT else self.bien_nv_chat.get()
        cau_hinh.dat_chung({"chat_the_gioi": bat, "noi_dung_chat_the_gioi": noi_dung, "giay_chat_the_gioi": giay,
                            "nhan_vat_chat_the_gioi": nhan_vat})
        if bat and not chung["chat_the_gioi"]:
            for luong in self.cac_luong.values():
                luong.luc_chat_the_gioi = 0.0
        self.in_log(f"{'BẬT' if bat else 'TẮT'} auto chat Thế giới"
                    + (f" mỗi {giay} giây ({nhan_vat or MOI_NHAN_VAT_CHAT.lower()}): {noi_dung}" if bat else ""))

    def luu_tu_mua_dung(self, khoa, lop):
        bat = self.bien_tu_mua_dung[khoa].get()
        cau_hinh.dat_chung({khoa: bat})
        self.in_log(f"{'BẬT' if bat else 'TẮT'} tự dùng {lop.TEN_VAT_PHAM} khi hết {lop.TEN_HIEU_UNG}")

    def luu_tu_duyet_tu_tab_tai_khoan(self):
        bat = self.bien_tu_duyet_popup_tk.get()
        cau_hinh.dat_chung({"tu_duyet_popup": bat})
        if hasattr(self, "bien_tu_duyet"):
            self.bien_tu_duyet.set(bat)
        self.in_log(f"{'BẬT' if bat else 'TẮT'} tự duyệt popup (mọi cửa sổ game)")

    def luu_tu_duyet(self):
        bat, ty_thi = self.bien_tu_duyet.get(), self.bien_nhan_ty_thi.get()
        cau_hinh.dat_chung({"tu_duyet_popup": bat, "tu_nhan_ty_thi": ty_thi})
        if hasattr(self, "bien_tu_duyet_popup_tk"):
            self.bien_tu_duyet_popup_tk.set(bat)
        self.in_log(f"{'BẬT' if bat else 'TẮT'} auto duyệt popup"
                    + (", nhận cả lời mời tỷ thí" if bat and ty_thi else ""))

    def luu_vut_rac(self):
        try:
            giay = so_nguyen(self.bien_giay_vut_rac.get(), "Số giây kiểm tra túi")
            if giay < 10:
                raise ValueError("Số giây kiểm tra túi phải từ 10 trở lên")
            so_sao = so_nguyen(self.bien_so_sao.get(), "Số sao")
            if not 1 <= so_sao <= 9:
                raise ValueError("Số sao phải từ 1 tới 9")
        except ValueError as loi:
            messagebox.showerror("Cài đặt chưa đúng", str(loi))
            return
        bat = self.bien_vut_rac.get()
        duoi_sao = self.bien_vut_duoi_sao.get()
        cau_hinh.dat_chung({"bat_vut_rac": bat, "giay_giua_moi_lan_vut_rac": giay,
                            "vut_trang_bi_duoi_sao": duoi_sao, "so_sao_toi_thieu": so_sao})
        self.in_log(f"{'BẬT' if bat else 'TẮT'} tự vứt rác" + (f", kiểm tra túi mỗi {giay} giây" if bat else "")
                    + (f", vứt cả trang bị dưới {so_sao} sao" if duoi_sao else ", chỉ vứt đồ Chưa giám định"))

    def gui_yeu_cau_rac(self, viec):
        cac_luong = [luong for luong in self.cac_luong.values() if luong.ten]
        if not cac_luong:
            messagebox.showinfo("Vứt rác", "Chưa có nhân vật nào trong game")
            return
        if viec == "vut" and not messagebox.askyesno(
                "Vứt rác", f"Tiêu hủy mọi trang bị Chưa giám định"
                           + (f" và trang bị dưới {cau_hinh.chung()['so_sao_toi_thieu']} sao"
                              if cau_hinh.chung()["vut_trang_bi_duoi_sao"] else "")
                           + f" trong túi của {len(cac_luong)} nhân vật?"):
            return
        for luong in cac_luong:
            luong.yeu_cau_rac = viec
        self.in_log(("Xem" if viec == "xem" else "Vứt") + " rác ở lượt kiểm tra tới của: "
                    + ", ".join(luong.ten for luong in cac_luong))

    def _tao_tab_tao_nhan_vat(self, so_tay):
        tab = self._tab_cuon(so_tay, "Tạo nhân vật")
        khung = ttk.LabelFrame(tab, text="Mã kiểm tra", padding=8)
        khung.pack(fill="x")
        self.bien_nhap_ma_tao_nv = tk.BooleanVar(value=cau_hinh.chung()["tu_nhap_ma_tao_nhan_vat"])
        ttk.Checkbutton(khung, text="Tự nhập mã kiểm tra khi bấm Tạo nhân vật", variable=self.bien_nhap_ma_tao_nv,
                        command=self.luu_nhap_ma_tao_nv).pack(anchor="w")
        ttk.Label(khung, text="Ở màn hình chọn nhân vật, bấm Tạo nhân vật trong game: hộp mã kiểm tra hiện lên thì "
                              "auto đọc 4 số trong ảnh và nhập giúp, đọc sai thì tự thử ảnh khác tới khi vào được "
                              "màn hình tạo nhân vật (thường 5-30 giây). Mã kiểm tra lúc đăng nhập chỉnh ở tab "
                              "Tài khoản.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(6, 0))

        tuy_chon = cau_hinh.doc_tai_khoan()["tao_nhan_vat_moi"]
        khung = ttk.LabelFrame(tab, text="Tài khoản mới: tạo nhân vật + nhận đồ tân thủ", padding=8)
        khung.pack(fill="x", pady=(8, 0))
        ttk.Label(khung, text="Mỗi dòng một tài khoản: tài_khoản mật_khẩu").pack(anchor="w")
        self.o_ds_tao_nv = tk.Text(khung, height=5, width=40, font=("Consolas", 9))
        self.o_ds_tao_nv.pack(fill="x", pady=(2, 0))
        self.o_ds_tao_nv.insert("1.0", tuy_chon["danh_sach"])

        dong = ttk.Frame(khung)
        dong.pack(fill="x", pady=(6, 0))
        ttk.Label(dong, text="Số nhân vật mỗi tài khoản").pack(side="left")
        self.bien_so_nv_moi = tk.StringVar(value=str(tuy_chon["so_nhan_vat"]))
        ttk.Spinbox(dong, from_=1, to=3, width=3, textvariable=self.bien_so_nv_moi).pack(side="left", padx=4)
        ttk.Label(dong, text="(vd. caychay10 -> caychay10, caychay100, caychay1000)",
                  foreground="gray").pack(side="left", padx=(8, 0))

        self.bien_nhan_do_tan_thu = tk.BooleanVar(value=tuy_chon["nhan_do_tan_thu"])
        ttk.Checkbutton(khung, text="Vào từng nhân vật nhận đồ tân thủ (Tiêu Dao, Vàng + ĐT, mang đồ, dùng Hộp "
                                    "Point, cộng Nội Lực)", variable=self.bien_nhan_do_tan_thu).pack(anchor="w",
                                                                                                    pady=(4, 0))
        dong = ttk.Frame(khung)
        dong.pack(fill="x", pady=(6, 0))
        self.nut_tao_nv = ttk.Button(dong, text="Bắt đầu", command=self.bat_tat_tao_nv)
        self.nut_tao_nv.pack(side="left")
        self.nut_nang_cap_online = ttk.Button(dong, text="Test nâng cấp NV", command=self.bat_tat_nang_cap_online)
        self.nut_nang_cap_online.pack(side="left", padx=(6, 0))
        self.nhan_tao_nv = ttk.Label(dong, text="", foreground="blue")
        self.nhan_tao_nv.pack(side="left", padx=8)
        ttk.Label(khung, text="Làm lần lượt từng tài khoản: mở game, đăng nhập (máy chủ, mã kiểm tra lấy ở tab Tài "
                              "khoản), tạo nhân vật nữ avatar đầu tiên. Nhân vật 1 tên là tên tài khoản, nhân vật 2 / 3 "
                              "lặp thêm 1 / 2 lần ký tự cuối của tên tài khoản; tên trùng thì thêm số ở cuối. Mỗi nhân vật: vào game nhận đồ "
                              "rồi về chọn máy chủ, tạo nhân vật tiếp theo; xong tài khoản thì tắt game. Nhân vật đã "
                              "nhận đồ được ghi lại, chạy lại không làm lại.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(6, 0))

        khung_vip = ttk.LabelFrame(tab, text="Nâng cấp VIP", padding=8)
        khung_vip.pack(fill="x", pady=(8, 0))
        self.bang_vip = ttk.Treeview(khung_vip, columns=("chon", "tai_khoan", "nhan_vat", "trang_thai"),
                                     show="headings", height=12, selectmode="browse")
        for cot, tieu_de, rong in (("chon", "Chọn", 46), ("tai_khoan", "Tài khoản", 120),
                                   ("nhan_vat", "Nhân vật", 140), ("trang_thai", "Trạng thái", 180)):
            self.bang_vip.heading(cot, text=tieu_de)
            self.bang_vip.column(cot, width=self.px(rong), anchor="center" if cot in ("chon", "trang_thai") else "w",
                                 stretch=cot == "nhan_vat")
        self.bang_vip.heading("chon", command=self.bat_tat_het_nang_cap_vip)
        self.bang_vip.pack(fill="x")
        self.bang_vip.bind("<Button-1>", self._bam_bang_nang_cap_vip)
        self.bang_vip.bind("<Double-1>", self._double_click_bang_vip)
        self.vip_chon = {}
        self._vip_hang = []
        dong_vip = ttk.Frame(khung_vip)
        dong_vip.pack(fill="x", pady=(6, 0))
        self._nhan_nut_vip = {
            "trang bi": "Kim Vương",
            "thu cuoi": "Thú cưỡi",
            "thoi trang": "Thời trang",
        }
        self._mo_ta_buoc_vip = {
            "trang bi": "Kim Vương: rút và giao 5000 Mảnh Vỡ Trang Bị, đổi 10 món, mang vào và vứt món vừa tháo.",
            "thu cuoi": "Thú cưỡi: rút và giao 500 Mảnh Vỡ Thú Cưỡi, đổi Ngọc Đoàn Đoàn VIP2, mang vào và vứt thú vừa tháo.",
            "thoi trang": "Thời trang: rút và giao 500 Mảnh Vỡ Thời Trang, đổi Áo Tắm VIP2, mang vào và vứt áo vừa tháo.",
        }
        self.bien_buoc_vip = {}
        self.o_buoc_vip = {}
        for khoa, chu in self._nhan_nut_vip.items():
            var = tk.BooleanVar(value=True)
            o = ttk.Checkbutton(dong_vip, text=chu, variable=var)
            o.pack(side="left", padx=(0, 8))
            self.bien_buoc_vip[khoa] = var
            self.o_buoc_vip[khoa] = o
        self.nut_nang_cap_vip = ttk.Button(dong_vip, text="Bắt đầu", command=self.bat_tat_nang_cap_vip)
        self.nut_nang_cap_vip.pack(side="left", padx=(4, 0))
        ttk.Button(dong_vip, text="Làm mới", command=self.nap_bang_nang_cap_vip).pack(side="left", padx=4)
        self.nhan_nang_cap_vip = ttk.Label(dong_vip, text="")
        self.nhan_nang_cap_vip.pack(side="left", padx=8)
        ttk.Label(khung_vip, text="Tích bước cần chạy rồi bấm Bắt đầu. Có thể tích một hoặc cả ba. "
                                  "Thứ tự: Kim Vương (5000 mảnh trang bị), thú cưỡi (500 mảnh thú), "
                                  "thời trang (500 mảnh áo). Mỗi tài khoản hiện ba nhân vật. "
                                  "Acc chính là acc nhận ở khung Gộp đồ về acc chính. "
                                  "Double-click tài khoản để tích hoặc bỏ tích. "
                                  "Giao hết tài khoản đang tích (tài khoản tích cuối) thì đăng xuất và tự xoay vòng. "
                                  "Thiếu mảnh của bước đang chạy thì không rút, đăng xuất và tự xoay vòng.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(6, 0))
        self.nap_bang_nang_cap_vip()

    def luu_tao_nv(self):
        """Lưu các ô của khung tạo nhân vật mới. Trả về (danh sách tài khoản, tùy chọn); sai thì báo ValueError."""
        chu = self.o_ds_tao_nv.get("1.0", "end").strip()
        ds = doc_danh_sach(chu)
        so_nv = so_nguyen(self.bien_so_nv_moi.get(), "Số nhân vật mỗi tài khoản")
        if not 1 <= so_nv <= 3:
            raise ValueError("Số nhân vật mỗi tài khoản từ 1 tới 3")
        tuy_chon = {"danh_sach": chu, "so_nhan_vat": so_nv,
                    "nhan_do_tan_thu": self.bien_nhan_do_tan_thu.get()}
        self._sua_tai_khoan(lambda cai_dat: cai_dat["tao_nhan_vat_moi"].update(tuy_chon))
        return ds, tuy_chon

    def bat_tat_tao_nv(self):
        if self.luong_tao_nv and self.luong_tao_nv.is_alive():
            self.luong_tao_nv.dung.set()
            self.nhan_tao_nv.configure(text="Đang dừng...")
            self.in_log("[Tạo nhân vật] Dừng theo yêu cầu (game đang mở sẽ được tắt)")
            return
        try:
            ds, tuy_chon = self.luu_tao_nv()
        except ValueError as loi:
            messagebox.showerror("Cài đặt chưa đúng", str(loi))
            return
        if not ds:
            messagebox.showinfo("Tạo nhân vật", "Nhập ít nhất một dòng: tài_khoản mật_khẩu")
            return
        cai_dat = cau_hinh.doc_tai_khoan()
        self.luong_tao_nv = LuongTaoNhanVat(ds, cai_dat, tuy_chon, self.hang_doi)
        self.luong_tao_nv.start()
        self.nut_tao_nv.configure(text="Dừng")
        self.in_log(f"[Tạo nhân vật] Bắt đầu {len(ds)} tài khoản ({', '.join(t['ten_dang_nhap'] for t in ds)}), "
                    f"mỗi tài khoản {tuy_chon['so_nhan_vat']} nhân vật"
                    + (", nhận đồ tân thủ" if tuy_chon["nhan_do_tan_thu"] else ""))

    def bat_tat_nang_cap_online(self):
        if self.luong_nang_cap_online and self.luong_nang_cap_online.is_alive():
            self.luong_nang_cap_online.dung.set()
            self.nhan_tao_nv.configure(text="Đang dừng...")
            self.in_log("[Nâng cấp NV] Dừng theo yêu cầu")
            return
        if not messagebox.askyesno("Test nâng cấp NV",
                                   "Nâng cấp ngay mọi nhân vật đang trong game chưa có trong danh sách đã nâng cấp "
                                   "(nang_cap_da_xong.json)?\n\nMỗi nhân vật: Bách Bảo 9 sao, mua Thần Khí + trứng "
                                   "trân thú, 4 giftcode, mang Hoàng Kim + vứt đồ cũ + dùng Hộp Point, rút 2 lần "
                                   "10.000.000 Nội Lực, cộng 10.000.000 Nội Lực (chưa max) rồi hết vào Thân Pháp.\n\n"
                                   "Bình thường auto tự nâng cấp mỗi khi đăng nhập nhân vật, nút này chỉ để test."):
            return
        self.luong_nang_cap_online = LuongNangCapOnline(self.hang_doi)
        self.luong_nang_cap_online.start()
        self.nut_nang_cap_online.configure(text="Dừng nâng cấp")
        self.in_log("[Nâng cấp NV] Bắt đầu nâng cấp các nhân vật đang online")

    def luu_nhap_ma_tao_nv(self):
        bat = self.bien_nhap_ma_tao_nv.get()
        cau_hinh.dat_chung({"tu_nhap_ma_tao_nhan_vat": bat})
        self.in_log(f"{'BẬT' if bat else 'TẮT'} tự nhập mã kiểm tra khi tạo nhân vật")

    def _tao_tab_nhom(self, so_tay):
        tab = self._tab_cuon(so_tay, "Nhóm")
        chung = cau_hinh.chung()
        self.bien_moi_nhom = tk.BooleanVar(value=chung["bat_moi_nhom"])
        ttk.Checkbutton(tab, text="Tự mời nhóm (ai đang làm trưởng nhóm thì mời, nhân vật trong auto tự đồng ý)",
                        variable=self.bien_moi_nhom, command=self.luu_nhom).pack(anchor="w")

        dong = ttk.Frame(tab)
        dong.pack(fill="x", pady=(6, 0))
        ttk.Label(dong, text="Trưởng nhóm").pack(side="left")
        self.bien_truong_nhom = tk.StringVar(value=chung["truong_nhom"])
        self.chon_truong_nhom = ttk.Combobox(dong, textvariable=self.bien_truong_nhom, width=20, state="readonly",
                                             postcommand=self._nap_ds_truong_nhom)
        self.chon_truong_nhom.pack(side="left", padx=6)
        ttk.Button(dong, text="Lưu", command=self.luu_nhom).pack(side="left")
        self.bien_moi_nhan_vat_auto = tk.BooleanVar(value=chung["bat_moi_nhan_vat_auto"])
        ttk.Checkbutton(tab, text="Mời mọi nhân vật đang chạy trong auto (bỏ tích thì chỉ mời người trong danh sách mời)",
                        variable=self.bien_moi_nhan_vat_auto, command=self.luu_nhom).pack(anchor="w", pady=(4, 0))

        khung = ttk.Frame(tab)
        khung.pack(fill="x", pady=(6, 0))
        self._tao_ds_ten(khung, "danh_sach_moi", "Danh sách mời (white list)", "danh sách mời nhóm")

        self.bang_nhom = ttk.Treeview(tab, columns=("nhan_vat", "trang_thai"), show="headings", height=4,
                                      selectmode="none")
        for cot, tieu_de, rong in (("nhan_vat", "Nhân vật", 130), ("trang_thai", "Trạng thái nhóm", 300)):
            self.bang_nhom.heading(cot, text=tieu_de)
            self.bang_nhom.column(cot, width=self.px(rong), anchor="w", stretch=cot == "trang_thai")
        self.bang_nhom.pack(fill="x", pady=(6, 0))
        self._keo_dai_duoc(self.bang_nhom, "nhom", cha=tab, after=self.bang_nhom)
        ttk.Label(tab, text=f"Nhóm tối đa {SO_NGUOI_TOI_DA} người. Ai đang làm trưởng nhóm trong game (kể cả khi trưởng "
                            "nhóm cũ bị diss và game chuyển quyền) sẽ mời nhân vật trong auto còn thiếu và người trong "
                            "danh sách mời đang ở gần. Trưởng nhóm chọn ở trên bị diss thì người khác làm trưởng tạm, "
                            "vào lại thì được mời và nhận lại quyền trưởng nhóm. Chưa ai có nhóm thì trưởng nhóm chọn "
                            "ở trên lập nhóm (để trống hoặc người đó không online thì nhân vật đầu tiên theo tên). "
                            "Có 2 nhóm thì nhóm nhỏ hơn tự nhập vào nhóm lớn.",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(4, 0))

    def _nap_ds_truong_nhom(self):
        ds = [luong.ten for luong in self.cac_luong.values() if luong.ten]
        hien_tai = self.bien_truong_nhom.get()
        if hien_tai and hien_tai not in ds:
            ds.insert(0, hien_tai)
        self.chon_truong_nhom.configure(values=[""] + ds)

    def luu_nhom(self):
        bat, truong = self.bien_moi_nhom.get(), self.bien_truong_nhom.get().strip()
        bat_nv_auto = self.bien_moi_nhan_vat_auto.get()
        if bat:
            trong_auto = {chuan_hoa(l.ten) for l in self.cac_luong.values() if l.ten}
            ds_moi = chung["danh_sach_moi"] if (chung := cau_hinh.chung()) else []
            if ds_moi and not any(chuan_hoa(t) in trong_auto for t in ds_moi) and not bat_nv_auto:
                bat_nv_auto = True
                self.bien_moi_nhan_vat_auto.set(True)
                self.in_log("Danh sách mời không khớp nhân vật đang online → bật «mời mọi nhân vật trong auto»")
        cau_hinh.dat_chung({"bat_moi_nhom": bat, "truong_nhom": truong, "bat_moi_nhan_vat_auto": bat_nv_auto})
        self.trang_thai_nhom.clear()
        self.cap_nhat_nhom()
        self.in_log(f"{'BẬT' if bat else 'TẮT'} tự mời nhóm" + (f", trưởng nhóm {truong}" if truong else ""))

    def _tao_ds_ten(self, khung, khoa, tieu_de, mo_ta):
        """
        Hai danh sách: người chơi xung quanh (trái) và danh sách tên lưu ở cài đặt chung khoa (phải), nút Thêm / Xóa
        và ô gõ tên. Dùng cho danh sách mời nhóm và danh sách đồng minh.
        """
        khung.columnconfigure(0, weight=1)
        khung.columnconfigure(2, weight=1)
        ttk.Label(khung, text="Người chơi xung quanh").grid(row=0, column=0, sticky="w")
        ttk.Label(khung, text=tieu_de).grid(row=0, column=2, sticky="w")
        xung_quanh = tk.Listbox(khung, height=5, selectmode="extended", exportselection=False)
        xung_quanh.grid(row=1, column=0, sticky="nsew")
        ds = tk.Listbox(khung, height=5, selectmode="extended", exportselection=False)
        ds.grid(row=1, column=2, sticky="nsew")
        bien_ten = tk.StringVar()

        def ve_lai():
            moi = list(cau_hinh.chung()[khoa])
            if list(ds.get(0, "end")) == moi:
                return
            ds.delete(0, "end")
            for ten in moi:
                ds.insert("end", ten)

        def them(cac_ten):
            hien_co = cau_hinh.chung()[khoa]
            da_co = {chuan_hoa(ten) for ten in hien_co}
            moi = []
            for ten in cac_ten:
                if ten and chuan_hoa(ten) not in da_co:
                    da_co.add(chuan_hoa(ten))
                    moi.append(ten)
            if moi:
                cau_hinh.dat_chung({khoa: hien_co + moi})
                ve_lai()
                self.in_log(f"Thêm vào {mo_ta}: {', '.join(moi)}")

        def them_go_tay():
            ten = bien_ten.get().strip()
            if not ten:
                return
            try:
                chuoi_lua(ten)
            except LoiDangNhap as loi:
                messagebox.showerror("Tên không hợp lệ", str(loi))
                return
            them([ten])
            bien_ten.set("")

        def xoa():
            bo = [ds.get(i) for i in ds.curselection()]
            if not bo:
                return
            khoa_bo = {chuan_hoa(ten) for ten in bo}
            cau_hinh.dat_chung({khoa: [ten for ten in cau_hinh.chung()[khoa] if chuan_hoa(ten) not in khoa_bo]})
            ve_lai()
            self.in_log(f"Xóa khỏi {mo_ta}: {', '.join(bo)}")

        nut_giua = ttk.Frame(khung)
        nut_giua.grid(row=1, column=1, padx=6)
        ttk.Button(nut_giua, text="Thêm >>",
                   command=lambda: them([xung_quanh.get(i) for i in xung_quanh.curselection()])).pack(pady=2)
        ttk.Button(nut_giua, text="<< Xóa", command=xoa).pack(pady=2)
        dong_nhap = ttk.Frame(khung)
        dong_nhap.grid(row=2, column=2, sticky="ew", pady=(4, 0))
        o_ten = ttk.Entry(dong_nhap, textvariable=bien_ten)
        o_ten.pack(side="left", fill="x", expand=True)
        o_ten.bind("<Return>", lambda _su_kien: them_go_tay())
        ttk.Button(dong_nhap, text="Thêm tên", command=them_go_tay).pack(side="left", padx=(4, 0))
        ve_lai()
        self.cac_ds_xung_quanh.append(xung_quanh)
        self.cac_ve_lai_ds.append(ve_lai)

    def ve_lai_xung_quanh(self):
        """Người chơi ở gần bất kỳ nhân vật nào trong auto, trừ chính các nhân vật trong auto."""
        trong_auto = {chuan_hoa(luong.ten) for luong in self.cac_luong.values() if luong.ten}
        cac_ten = sorted({ten for ds in self.xung_quanh.values() for ten in ds if chuan_hoa(ten) not in trong_auto})
        if cac_ten == self.ds_xung_quanh_dang_hien:
            return
        for o_ds in self.cac_ds_xung_quanh:
            dang_chon = {o_ds.get(i) for i in o_ds.curselection()}
            o_ds.delete(0, "end")
            for chi_so, ten in enumerate(cac_ten):
                o_ds.insert("end", ten)
                if ten in dang_chon:
                    o_ds.selection_set(chi_so)
        self.ds_xung_quanh_dang_hien = cac_ten

    def _acc_chinh_online(self):
        """Như ten_nhan_vat_acc_chinh_online nhưng đọc thông tin luồng game đã gửi lên, không gọi Lua từ giao diện."""
        cd = cai_dat_giao_acc_chinh()
        tk = (cd.get("tai_khoan") or "").strip().lower()
        ten = (cd.get("nhan_vat") or "").strip()
        if not tk or not ten:
            return None
        for tt in self.thong_tin.values():
            if (tt.get("tai_khoan") or "").lower() == tk and chuan_hoa(tt.get("ten") or "") == chuan_hoa(ten):
                return ten
        return None

    def cap_nhat_nhom(self):
        """Tính trên luồng giao diện; luồng game chỉ đọc self.nhom_hien_tai (thay cả dict, không sửa tại chỗ)."""
        chung = cau_hinh.chung()
        if not chung["bat_moi_nhom"]:
            self.nhom_hien_tai = None
            return
        khoa_uu_tien = chuan_hoa(chung["truong_nhom"])
        trong_auto = {chuan_hoa(luong.ten): luong.ten for luong in self.cac_luong.values() if luong.ten}
        khoa_ds_moi = {chuan_hoa(ten) for ten in chung["danh_sach_moi"]}
        moi_moi_nhan_vat_auto = chung["bat_moi_nhan_vat_auto"]
        # Xoay vòng tạm whitelist (round trước); không ai online trùng tên → mời mọi nhân vật đang auto.
        if not moi_moi_nhan_vat_auto and chung["danh_sach_moi"] \
                and not any(k in trong_auto for k in khoa_ds_moi):
            moi_moi_nhan_vat_auto = True
        if moi_moi_nhan_vat_auto:
            nhan_vat_auto = list(trong_auto.values())
        else:
            nhan_vat_auto = [ten for khoa, ten in trong_auto.items()
                             if khoa in khoa_ds_moi or khoa == khoa_uu_tien]
        acc_train = self._acc_chinh_online()
        if acc_train:
            khoa_train = chuan_hoa(acc_train)
            nhan_vat_auto = [ten for ten in nhan_vat_auto if chuan_hoa(ten) != khoa_train]
        khoa_nhan_vat = {chuan_hoa(ten) for ten in nhan_vat_auto}
        if khoa_uu_tien in khoa_nhan_vat:
            nguoi_lap = trong_auto[khoa_uu_tien]
        else:
            nguoi_lap = min(nhan_vat_auto, key=chuan_hoa, default="")
        cac_nhom = {chuan_hoa(ten): thanh_vien for ten, thanh_vien in self.doi_hinh_nhom.values()
                    if chuan_hoa(ten) in khoa_nhan_vat}
        nguoi_ngoai = [ten for ten in chung["danh_sach_moi"] if chuan_hoa(ten) not in trong_auto]
        if acc_train:
            nguoi_ngoai = [ten for ten in nguoi_ngoai if chuan_hoa(ten) != khoa_train]
        self.nhom_hien_tai = {"nhan_vat_auto": nhan_vat_auto, "nguoi_lap": nguoi_lap,
                              "truong_uu_tien": trong_auto[khoa_uu_tien] if khoa_uu_tien in khoa_nhan_vat else "",
                              "nguoi_ngoai": nguoi_ngoai,
                              "cac_nhom": cac_nhom}

    def ve_lai_bang_nhom(self):
        con = set()
        for hwnd, luong in self.cac_luong.items():
            if not luong.ten:
                continue
            iid = str(hwnd)
            con.add(iid)
            if self.nhom_hien_tai is None:
                mo_ta = "Tắt tự mời nhóm"
            else:
                mo_ta = self.trang_thai_nhom.get(hwnd, "Đang kiểm tra...")
            if self.bang_nhom.exists(iid):
                dat_dong_bang(self.bang_nhom, iid, (luong.ten, mo_ta))
            else:
                self.bang_nhom.insert("", "end", iid=iid, values=(luong.ten, mo_ta))
        for iid in self.bang_nhom.get_children():
            if iid not in con:
                self.bang_nhom.delete(iid)

    def _tao_tab_tai_khoan(self, so_tay):
        tab = self._tab_cuon(so_tay, "Tài khoản")
        cai_dat = cau_hinh.doc_tai_khoan()
        self.bien_mat_ket_noi = tk.BooleanVar(value=cau_hinh.chung()["tu_thoat_khi_mat_ket_noi"])
        ttk.Checkbutton(tab, text="Mất kết nối thì tự bấm Duyệt (kết nối lại), không được thì bấm Đóng cho game tắt",
                        variable=self.bien_mat_ket_noi, command=self.doi_mat_ket_noi).pack(anchor="w")
        self.bien_giai_ma_vao_game = tk.BooleanVar(value=cai_dat["giai_ma_kiem_tra"])
        ttk.Checkbutton(tab, text="Giải mã kiểm tra khi vào game (không nhập mã cố định ở ô Mã kiểm tra)",
                        variable=self.bien_giai_ma_vao_game, command=self.doi_giai_ma_vao_game).pack(anchor="w")

        khung = ttk.Frame(tab)
        khung.pack(fill="x", pady=(4, 0))
        self.bien_dang_nhap = {}
        for so, (khoa, nhan, rong) in enumerate(CAI_DAT_DANG_NHAP):
            dong, cot = (0, 0) if so == 0 else ((so + 1) // 2, (so + 1) % 2 * 2)
            ttk.Label(khung, text=nhan).grid(row=dong, column=cot, sticky="w", pady=1, padx=(12 if cot else 0, 4))
            self.bien_dang_nhap[khoa] = tk.StringVar(value=str(cai_dat[khoa]))
            ttk.Entry(khung, textvariable=self.bien_dang_nhap[khoa], width=rong).grid(
                row=dong, column=cot + 1, columnspan=3 if so == 0 else 1, sticky="w")
        ttk.Button(khung, text="Chọn...", command=self.chon_thu_muc_game).grid(row=0, column=4, sticky="w",
                                                                             padx=(4, 0))

        self.khoa_ds_tk_dang_chon = cau_hinh.KHOA_TK_PHO_BAN
        self.bang_tk = {}
        for khoa_ds, tieu_de_khung, cot_bat in (
                (cau_hinh.KHOA_TK_PHO_BAN, "Tài khoản phó bản (xoay vòng PMP / Sát Tinh)", "XV"),
                (cau_hinh.KHOA_TK_TRAIN, "Tài khoản train (chỉ train, không xoay vòng)", "Bật")):
            khung_tk = ttk.LabelFrame(tab, text=tieu_de_khung, padding=4)
            khung_tk.pack(fill="x", pady=(6, 0))
            bang = ttk.Treeview(khung_tk, columns=("bat", "ten_dang_nhap", "nhan_vat", "trang_thai"),
                                show="headings", height=4, selectmode="extended")
            for cot, tieu_de, rong in (("bat", cot_bat, 40), ("ten_dang_nhap", "Tài khoản", 110),
                                       ("nhan_vat", "Nhân vật", 110),
                                       ("trang_thai", "Trạng thái", 190)):
                bang.heading(cot, text=tieu_de)
                bang.column(cot, width=self.px(rong), anchor="center" if cot == "bat" else "w",
                            stretch=cot == "trang_thai")
            bang.heading("bat", command=lambda k=khoa_ds: self.bat_tat_ca_tai_khoan(k))
            bang.pack(fill="x")
            self._keo_dai_duoc(bang, f"tai_khoan_{khoa_ds}")
            bang.bind("<Button-1>", lambda e, k=khoa_ds: self._bam_vao_bang_tai_khoan(e, k))
            bang.bind("<Double-1>", lambda e, k=khoa_ds: self._double_click_bang_tai_khoan(e, k))
            bang.bind("<<TreeviewSelect>>", lambda e, k=khoa_ds: self._chon_tai_khoan(e, k))
            self.bang_tk[khoa_ds] = bang

        dong = ttk.Frame(tab)
        dong.pack(fill="x", pady=(4, 0))
        self.bien_tai_khoan = {khoa: tk.StringVar() for khoa in ("ten_dang_nhap", "mat_khau", "nhan_vat")}
        for khoa, nhan, rong, an in (("ten_dang_nhap", "Tài khoản", 14, ""), ("mat_khau", "Mật khẩu", 12, "●"),
                                     ("nhan_vat", "Nhân vật", 14, "")):
            ttk.Label(dong, text=nhan).pack(side="left", padx=(0 if khoa == "ten_dang_nhap" else 8, 2))
            ttk.Entry(dong, textvariable=self.bien_tai_khoan[khoa], width=rong, show=an).pack(side="left")
        dong = ttk.Frame(tab)
        dong.pack(fill="x", pady=(4, 0))
        self.bien_tu_dang_nhap_khi_diss = tk.BooleanVar(value=True)
        ttk.Checkbutton(dong, text="Tự mở lại khi diss",
                        variable=self.bien_tu_dang_nhap_khi_diss).pack(side="left")
        chung_tk = cau_hinh.chung()
        self.bien_tu_duyet_popup_tk = tk.BooleanVar(value=chung_tk.get("tu_duyet_popup", False))
        ttk.Checkbutton(dong, text="Tự duyệt popup",
                        variable=self.bien_tu_duyet_popup_tk,
                        command=self.luu_tu_duyet_tu_tab_tai_khoan).pack(side="left", padx=(8, 0))
        ttk.Label(dong, text="Thêm vào").pack(side="left", padx=(12, 2))
        self.bien_loai_tai_khoan = tk.StringVar(value="pho_ban")
        ttk.Radiobutton(dong, text="Phó bản", variable=self.bien_loai_tai_khoan, value="pho_ban").pack(side="left")
        ttk.Radiobutton(dong, text="Train", variable=self.bien_loai_tai_khoan, value="train").pack(side="left",
                                                                                                    padx=(4, 0))
        dong = ttk.Frame(tab)
        dong.pack(fill="x", pady=(4, 0))
        ttk.Label(dong, text="Đến TK").pack(side="left", padx=(0, 2))
        self.bien_tai_khoan_den = tk.StringVar()
        ttk.Entry(dong, textvariable=self.bien_tai_khoan_den, width=14).pack(side="left")
        ttk.Label(dong, text="(caychay10 → caychay100)", foreground="gray").pack(side="left", padx=(4, 8))

        nut = ttk.Frame(tab)
        nut.pack(fill="x", pady=(6, 0))
        ttk.Button(nut, text="Thêm / Sửa", command=self.them_sua_tai_khoan).pack(side="left")
        ttk.Button(nut, text="Thêm hàng loạt", command=self.them_tai_khoan_hang_loat).pack(side="left", padx=4)
        ttk.Button(nut, text="Xóa", command=self.xoa_tai_khoan).pack(side="left", padx=4)
        ttk.Button(nut, text="Xóa tất cả", command=self.xoa_tat_ca_tai_khoan).pack(side="left")
        ttk.Button(nut, text="Lưu cài đặt", command=self.luu_cai_dat_dang_nhap).pack(side="left", padx=4)

        khung_dk = ttk.LabelFrame(tab, text="Đăng ký tài khoản web (tlbbnhatkiem.online)", padding=4)
        khung_dk.pack(fill="x", pady=(8, 0))
        self.bien_dk_prefix = tk.StringVar()
        self.bien_dk_mk = tk.StringVar(value=dang_ky_tai_khoan.MAT_KHAU_MAC_DINH)
        self.bien_dk_tu = tk.StringVar(value="1")
        self.bien_dk_den = tk.StringVar(value="10")
        self._dung_dang_ky_web = threading.Event()
        dong_dk = ttk.Frame(khung_dk)
        dong_dk.pack(fill="x")
        ttk.Label(dong_dk, text="Tài khoản").pack(side="left")
        ttk.Entry(dong_dk, textvariable=self.bien_dk_prefix, width=14).pack(side="left", padx=(2, 8))
        ttk.Label(dong_dk, text="Mật khẩu").pack(side="left")
        ttk.Entry(dong_dk, textvariable=self.bien_dk_mk, width=12, show="●").pack(side="left", padx=(2, 8))
        ttk.Label(dong_dk, text="Từ").pack(side="left")
        ttk.Entry(dong_dk, textvariable=self.bien_dk_tu, width=5).pack(side="left", padx=(2, 4))
        ttk.Label(dong_dk, text="đến").pack(side="left")
        ttk.Entry(dong_dk, textvariable=self.bien_dk_den, width=5).pack(side="left", padx=(2, 8))
        self.nut_dang_ky_web = ttk.Button(dong_dk, text="Đăng ký", command=self.bat_dau_dang_ky_web)
        self.nut_dang_ky_web.pack(side="left")
        ttk.Button(dong_dk, text="Dừng", command=self.dung_dang_ky_web).pack(side="left", padx=4)
        self.nhan_dk_web = ttk.Label(khung_dk, text="sonoko + 1→3 = sonoko1, sonoko2, sonoko3. "
                                     "Mỗi tài khoản cách nhau 20 giây (web giới hạn tốc độ).",
                                     foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left")
        self.nhan_dk_web.pack(anchor="w", pady=(4, 0))

        ttk.Label(tab, text="Phó bản — cột XV: tham gia xoay vòng (chỉ mở game khi bấm Bắt đầu ở tab Phó bản). Train — "
                            "cột Bật: bật auto train. Double-click dòng tài khoản (không phải cột XV/Bật) để mở game và "
                            "đăng nhập ngay; nếu chưa có nhân vật thì tự chạy tạo nhân vật + nhận đồ / nâng cấp (tab Tạo "
                            "nhân vật). Mạng qua Proxifier + Proxy Broker bên dưới. Tự mở lại khi diss: bảng Train, "
                            "tích Bật + ô bên trên. Mỗi tài khoản chỉ nằm một bảng. Game train không bị tắt khi chạy xoay vòng "
                            "phó bản. Nhân vật để trống thì tới màn chọn nhân vật; vào game rồi thì tự ghi tên. Sửa tay "
                            "tai_khoan.json: tai_khoan_pho_ban / tai_khoan_train (mật khẩu chữ thường).",
                  foreground="gray", wraplength=self.px(DOAN_WRAP_GHI_CHU), justify="left").pack(anchor="w", pady=(4, 0))

        proxy_broker_ui.dam_bao_config()
        pb_cfg = proxy_broker_ui.doc_config()
        self.khung_pf = ttk.LabelFrame(tab, text="Proxifier + Proxy Broker", padding=4)
        self.khung_pf.pack(fill="x", pady=(8, 0))
        khung_pf = self.khung_pf
        self.bien_pf_exe = tk.StringVar(value=pb_cfg.get("proxifier_exe") or "")
        self.bien_pf_ppx = tk.StringVar(value=pb_cfg.get("profile_ppx") or "")
        self.bien_pf_log = tk.StringVar(value=pb_cfg.get("log_file") or "")
        if pb_cfg.get("proxifier_exe"):
            cap = proxy_broker_ui.phat_hien_tu_exe(pb_cfg["proxifier_exe"])
            if cap.get("profile_ppx") and not self.bien_pf_ppx.get().strip():
                self.bien_pf_ppx.set(cap["profile_ppx"])
            if cap.get("log_file") and not self.bien_pf_log.get().strip():
                self.bien_pf_log.set(cap["log_file"])
        proxy_broker_ui.dam_bao_log_broker()
        for hang, (nhan, bien, cmd) in enumerate((
                ("Proxifier.exe", self.bien_pf_exe, self.chon_pf_exe),
                ("Profile .ppx", self.bien_pf_ppx, self.chon_pf_ppx),
                ("Log Proxifier", self.bien_pf_log, self.chon_pf_log),
        )):
            ttk.Label(khung_pf, text=nhan).grid(row=hang, column=0, sticky="w", pady=1)
            ttk.Entry(khung_pf, textvariable=bien, width=58).grid(row=hang, column=1, sticky="ew", padx=4)
            ttk.Button(khung_pf, text="...", width=3, command=cmd).grid(row=hang, column=2)
        khung_pf.columnconfigure(1, weight=1)
        ttk.Label(
            khung_pf,
            text=f"Log Proxy Broker (tự tạo): {proxy_broker_ui.mo_ta_log_broker()} — "
                 "Log Proxifier: bật ghi log trong app Proxifier (Profile → Log), chọn file để broker đọc lỗi 10060…",
            foreground="gray",
            wraplength=self.px(520),
            justify="left",
        ).grid(row=3, column=0, columnspan=3, sticky="w", pady=(2, 0))
        dong_pf = ttk.Frame(khung_pf)
        dong_pf.grid(row=4, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Button(dong_pf, text="Lưu Proxifier", command=self.luu_proxy_broker).pack(side="left")
        self.nut_pf_tim_gan = ttk.Button(
            dong_pf, text="Tìm và gán proxy mới", command=self.tim_gan_proxy_moi)
        self.nut_pf_tim_gan.pack(side="left", padx=4)
        ttk.Button(dong_pf, text="Chạy Proxy Broker", command=self.chay_proxy_broker).pack(side="left", padx=4)
        ttk.Button(dong_pf, text="Dừng Broker", command=self.dung_proxy_broker).pack(side="left", padx=4)
        self.nhan_pf_broker_led = ttk.Label(khung_pf, text="○ Broker: chưa chạy", font=("Segoe UI", 9, "bold"))
        self.nhan_pf_broker_led.grid(row=5, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.nhan_pf_trang_thai = ttk.Label(khung_pf, text=proxy_broker_ui.mo_ta_state(), foreground="gray")
        self.nhan_pf_trang_thai.grid(row=6, column=0, columnspan=3, sticky="w", pady=(2, 0))
        self._proc_proxy_broker = None
        self._pf_broker_chay_truoc = False
        self._pf_health_truoc = None
        self._pf_gan_luc_da_login = None
        self._pf_failover_luc_truoc = None
        self._pf_dang_tim_gan = False
        self.root.after(500, self.cap_nhat_trang_thai_proxy_broker)
        self.root.after(2000, self._lap_cap_nhat_proxy_broker)

        self.nap_bang_tai_khoan()

    def them_moc(self, moc):
        khung = ttk.Frame(self.khung_cac_moc)
        khung.pack(fill="x", pady=(1, 4))
        bien = {"level": tk.StringVar(value=str(moc["level"])), "map": tk.StringVar(value=moc["map"]),
                "hang_vat_pham_dich_chuyen": tk.StringVar(value=str(moc.get("hang_vat_pham_dich_chuyen", ""))),
                "map_khi_bi_pk": tk.StringVar(value=moc.get("map_khi_bi_pk", "")),
                "hang_vat_pham_khi_bi_pk": tk.StringVar(value=str(moc.get("hang_vat_pham_khi_bi_pk", ""))),
                "dang_dung_map_pk": tk.BooleanVar(value=moc.get("dang_dung_map_pk", False))}
        dong = ttk.Frame(khung)
        dong.pack(fill="x")
        ttk.Label(dong, text="Từ level").pack(side="left")
        ttk.Entry(dong, textvariable=bien["level"], width=5).pack(side="left", padx=4)
        ttk.Label(dong, text="tới map").pack(side="left")
        self._o_chon_map(dong, bien["map"]).pack(side="left", padx=4)
        ttk.Label(dong, text="dùng hàng").pack(side="left")
        ttk.Combobox(dong, textvariable=bien["hang_vat_pham_dich_chuyen"], values=CAC_HANG_TUI,
                     state="readonly", width=4).pack(side="left", padx=4)
        muc = (khung, bien)
        ttk.Button(dong, text="X", width=3, command=lambda: self.xoa_moc(muc)).pack(side="left", padx=(4, 0))

        dong = ttk.Frame(khung)
        dong.pack(fill="x", pady=(1, 0))
        ttk.Label(dong, text="Bị PK thì tới").pack(side="left", padx=(self.px(24), 0))
        self._o_chon_map(dong, bien["map_khi_bi_pk"]).pack(side="left", padx=4)
        ttk.Label(dong, text="dùng hàng").pack(side="left")
        ttk.Combobox(dong, textvariable=bien["hang_vat_pham_khi_bi_pk"], values=[""] + CAC_HANG_TUI,
                     state="readonly", width=4).pack(side="left", padx=4)
        ttk.Checkbutton(dong, text="Đang dùng", variable=bien["dang_dung_map_pk"],
                        command=lambda: self._luu_ngay(
                            bien["dang_dung_map_pk"], lambda cai_dat: self._sua_dang_dung_map_pk(bien, cai_dat),
                            f"đứng ở map Bị PK của mốc level {bien['level'].get()}")).pack(side="left", padx=(6, 0))
        self.cac_moc.append(muc)

    def xoa_moc(self, muc):
        muc[0].destroy()
        self.cac_moc.remove(muc)

    def nap_form(self, ten):
        """Hiện cài đặt đã lưu của nhân vật lên tab Chuyển sinh và Config."""
        cai_dat = cau_hinh.cua_nhan_vat(ten)
        self.ten_dang_sua = ten
        self.nhan_dang_sua.configure(text=f"Cài đặt riêng cho: {ten}")
        self.nhan_config.configure(text=f"Danh sách map đang dùng cho: {ten}")

        self.bien_bat_chuyen_sinh_nv.set(cai_dat["bat_chuyen_sinh"])
        cs = cai_dat["chuyen_sinh"]
        self.bien_cs_level.set(str(cs["level"]))
        self.bien_cs_dich_chuyen_truoc.set(cs.get("dich_chuyen_truoc_chuyen_sinh", False))
        self.bien_cs_map_truoc.set(cs.get("map_truoc_chuyen_sinh", ""))
        self.bien_cs_hang_truoc.set(str(cs.get("hang_vat_pham_truoc_chuyen_sinh", 5)))

        for khung, _ in self.cac_moc:
            khung.destroy()
        self.cac_moc = []
        for moc in cai_dat["moc_level"]:
            self.them_moc(moc)

        cd = cai_dat.get("auto_cong_diem") or cau_hinh.MAC_DINH_CONG_DIEM
        self.bien_cong_diem.set(cd["bat"])
        for khoa, bien in self.bien_chi_so.items():
            bien.set(khoa in cd["cac_chi_so"])
        self.bien_dung_hop_point.set(cd["tu_dung_hop_point"])
        self.nap_form_chien_dau(ten)
        self.nap_form_auto_click(ten)
        self.nap_form_pho_ban(ten)

    def doc_form(self):
        """Đọc tab Chuyển sinh thành dict cài đặt. Sai dữ liệu thì báo ValueError."""
        cai_dat = cau_hinh.cua_nhan_vat(self.ten_dang_sua)

        cs = {
            "level": so_nguyen(self.bien_cs_level.get(), "Level chuyển sinh"),
            "dich_chuyen_truoc_chuyen_sinh": self.bien_cs_dich_chuyen_truoc.get(),
            "map_truoc_chuyen_sinh": self.bien_cs_map_truoc.get().strip(),
            "hang_vat_pham_truoc_chuyen_sinh": doc_hang(self.bien_cs_hang_truoc.get(),
                                                        "dịch chuyển trước khi chuyển sinh"),
        }
        if cs["dich_chuyen_truoc_chuyen_sinh"] and not cs["map_truoc_chuyen_sinh"]:
            raise ValueError("Chưa chọn map dịch chuyển tới trước khi chuyển sinh")
        cai_dat["chuyen_sinh"] = cs

        cai_dat["moc_level"] = []
        for _, bien in self.cac_moc:
            level = so_nguyen(bien["level"].get(), "Level của mốc")
            noi = f"mốc level {level}"
            if level >= cs["level"]:
                raise ValueError(f"Mốc level {level} không bao giờ chạy vì tới level {cs['level']} là chuyển sinh. "
                                 "Muốn tới map trước khi chuyển sinh thì tích ô đó ở tab Chuyển sinh.")
            moc = {"level": level, "map": bien["map"].get().strip(),
                   "hang_vat_pham_dich_chuyen": doc_hang(bien["hang_vat_pham_dich_chuyen"].get(), noi)}
            if not moc["map"]:
                raise ValueError(f"Chưa nhập tên map ở {noi}")
            map_pk = bien["map_khi_bi_pk"].get().strip()
            hang_pk = bien["hang_vat_pham_khi_bi_pk"].get().strip()
            if map_pk or hang_pk:
                if not map_pk:
                    raise ValueError(f"Chưa nhập tên map ở dòng Bị PK của {noi}")
                moc.update({"map_khi_bi_pk": map_pk,
                            "hang_vat_pham_khi_bi_pk": doc_hang(hang_pk, f"dòng Bị PK của {noi}"),
                            "dang_dung_map_pk": bien["dang_dung_map_pk"].get()})
            cai_dat["moc_level"].append(moc)
        if not cai_dat["moc_level"]:
            raise ValueError("Cần ít nhất một mốc map train")
        cai_dat["moc_level"].sort(key=lambda m: m["level"], reverse=True)

        cd = {"bat": self.bien_cong_diem.get(),
              "cac_chi_so": [khoa for khoa, _ in CAC_CHI_SO if self.bien_chi_so[khoa].get()],
              "tu_dung_hop_point": self.bien_dung_hop_point.get()}
        if cd["bat"] and not cd["cac_chi_so"]:
            raise ValueError("Bật tự cộng điểm tiềm năng thì cần tích ít nhất một chỉ số")
        cai_dat["auto_cong_diem"] = cd
        return cai_dat

    def luu_form(self):
        if self.ten_dang_sua is None:
            return
        try:
            cai_dat = self.doc_form()
        except ValueError as loi:
            messagebox.showerror("Cài đặt chưa đúng", str(loi))
            return
        cau_hinh.dat_nhan_vat(self.ten_dang_sua, cai_dat)
        self.nap_form(self.ten_dang_sua)
        self.in_log(f"Đã lưu cài đặt của {self.ten_dang_sua}")

    def _luu_ngay(self, bien, sua, mo_ta):
        """
        Tích / bỏ tích ô bien là lưu ngay vào cài đặt đã lưu của nhân vật đang sửa (không cần bấm Lưu, không đụng tới
        các ô khác đang sửa dở). sua(cai_dat) sửa cài đặt, báo ValueError thì trả ô về như cũ.
        """
        if self.ten_dang_sua is None:
            bien.set(not bien.get())
            messagebox.showinfo("Chuyển sinh", "Chọn một nhân vật trong danh sách trước")
            return
        cai_dat = cau_hinh.cua_nhan_vat(self.ten_dang_sua)
        try:
            sua(cai_dat)
        except ValueError as loi:
            bien.set(not bien.get())
            messagebox.showerror("Cài đặt chưa đúng", str(loi))
            return
        cau_hinh.dat_nhan_vat(self.ten_dang_sua, cai_dat)
        self.in_log(f"{self.ten_dang_sua}: {'BẬT' if bien.get() else 'TẮT'} {mo_ta}")

    def _sua_dich_chuyen_truoc(self, cai_dat):
        bat = self.bien_cs_dich_chuyen_truoc.get()
        map_truoc = self.bien_cs_map_truoc.get().strip()
        if bat and not map_truoc:
            raise ValueError("Chọn map dịch chuyển tới trước khi chuyển sinh rồi mới tích ô này")
        cai_dat["chuyen_sinh"] = dict(cai_dat["chuyen_sinh"], dich_chuyen_truoc_chuyen_sinh=bat,
                                      map_truoc_chuyen_sinh=map_truoc,
                                      hang_vat_pham_truoc_chuyen_sinh=doc_hang(self.bien_cs_hang_truoc.get(),
                                                                               "dịch chuyển trước khi chuyển sinh"))

    def _sua_cong_diem(self, cai_dat):
        cd = {"bat": self.bien_cong_diem.get(),
              "cac_chi_so": [khoa for khoa, _ in CAC_CHI_SO if self.bien_chi_so[khoa].get()],
              "tu_dung_hop_point": self.bien_dung_hop_point.get()}
        if cd["bat"] and not cd["cac_chi_so"]:
            raise ValueError("Bật tự cộng điểm tiềm năng thì cần tích ít nhất một chỉ số")
        cai_dat["auto_cong_diem"] = cd

    def _sua_dang_dung_map_pk(self, bien_moc, cai_dat):
        try:
            level = int(bien_moc["level"].get())
        except ValueError:
            raise ValueError("Level của dòng này chưa đúng, sửa rồi bấm Lưu") from None
        moc = next((moc for moc in cai_dat["moc_level"] if moc["level"] == level and "map_khi_bi_pk" in moc), None)
        if moc is None:
            raise ValueError(f"Dòng Bị PK của mốc level {level} chưa được lưu, bấm Lưu trước")
        moc["dang_dung_map_pk"] = bien_moc["dang_dung_map_pk"].get()

    def cap_nhat_co_map_pk(self, ten):
        """Luồng auto vừa đổi "dang_dung_map_pk" đã lưu: cập nhật ô "Đang dùng" trên form mà không xóa chỗ đang sửa dở."""
        if ten != self.ten_dang_sua:
            return
        co_theo_level = {moc["level"]: moc["dang_dung_map_pk"] for moc in cau_hinh.cua_nhan_vat(ten)["moc_level"]
                         if "dang_dung_map_pk" in moc}
        for _, bien in self.cac_moc:
            try:
                level = int(bien["level"].get())
            except ValueError:
                continue
            if level in co_theo_level and bien["map_khi_bi_pk"].get().strip():
                bien["dang_dung_map_pk"].set(co_theo_level[level])

    def ap_dung_tat_ca(self):
        """Chép cài đặt đang sửa cho mọi nhân vật và làm mặc định cho nhân vật mới (giữ nguyên bật/tắt của từng người)."""
        if self.ten_dang_sua is None:
            return
        try:
            cai_dat = self.doc_form()
        except ValueError as loi:
            messagebox.showerror("Cài đặt chưa đúng", str(loi))
            return
        cau_hinh.dat_nhan_vat(self.ten_dang_sua, cai_dat)
        cac_khoa_rieng = ("chien_dau", "auto_click", "pho_ban_pmp")
        cai_dat = {khoa: gia_tri for khoa, gia_tri in cai_dat.items() if khoa not in cac_khoa_rieng}
        def chep(_ten, cua_nguoi_do):
            moi = dict(cai_dat, bat_auto=cua_nguoi_do["bat_auto"], bat_chuyen_sinh=cua_nguoi_do["bat_chuyen_sinh"],
                       chi_in_khong_bam=cua_nguoi_do["chi_in_khong_bam"],
                       moc_level=giu_co_map_pk(cai_dat["moc_level"], cua_nguoi_do["moc_level"]))
            moi.update({khoa: cua_nguoi_do[khoa] for khoa in cac_khoa_rieng if khoa in cua_nguoi_do})
            return moi
        cau_hinh.thay_tat_ca_nhan_vat(chep)
        mac_dinh = dict(cai_dat, bat_auto=False, bat_chuyen_sinh=False, chi_in_khong_bam=False,
                        moc_level=giu_co_map_pk(cai_dat["moc_level"], []))
        mac_dinh_cu = cau_hinh.mac_dinh()
        mac_dinh.update({khoa: mac_dinh_cu[khoa] for khoa in cac_khoa_rieng if khoa in mac_dinh_cu})
        cau_hinh.dat_mac_dinh(mac_dinh)
        self.in_log("Đã áp dụng cài đặt cho tất cả nhân vật và làm mặc định cho nhân vật mới")

    def doi_chuyen_sinh_tat_ca(self, bien, bat):
        """
        Tích ô "Bật / Tắt auto chuyển sinh cho tất cả nhân vật": bật / tắt auto chuyển sinh của mọi nhân vật đang chạy.
        Bỏ tích: trả lại như lúc trước khi tích (không nhớ thì đổi ngược lại hết).
        """
        cac_ten = sorted({luong.ten for luong in self.cac_luong.values() if luong.ten})
        hien_tai = {ten: cau_hinh.cua_nhan_vat(ten)["bat_chuyen_sinh"] for ten in cac_ten}
        if bien.get():
            truoc = hien_tai
            moi = dict.fromkeys(cac_ten, bat)
        else:
            truoc = {}
            moi = {ten: self.chuyen_sinh_truoc_khi_doi.get(ten, not bat) for ten in cac_ten}
            if all(gia_tri == bat for gia_tri in moi.values()):
                moi = dict.fromkeys(cac_ten, not bat)
        self.dang_doi_tat_ca = True
        try:
            for ten in cac_ten:
                if moi[ten] != hien_tai[ten]:
                    self.dat_bat_chuyen_sinh(ten, moi[ten])
        finally:
            self.dang_doi_tat_ca = False
        self.chuyen_sinh_truoc_khi_doi = truoc
        self.ve_lai_bang()

    def kiem_tra_tui(self):
        luong = self.luong_dang_chon()
        if luong:
            luong.kiem_tra_tui()

    def chay_lai(self):
        luong = self.luong_dang_chon()
        if luong:
            luong.chay_lai()
            self.in_log(f"{luong.ten}: xóa đếm thất bại, auto sẽ thử lại")

    def luu_chung(self):
        try:
            gia_tri = {khoa: so_nguyen(self.bien_chung[khoa].get(), nhan) for khoa, nhan in CAI_DAT_CHUNG}
        except ValueError as loi:
            messagebox.showerror("Cài đặt chưa đúng", str(loi))
            return
        cau_hinh.dat_chung(gia_tri)
        self.in_log("Đã lưu cài đặt chung")

    # ---------- Tab Tài khoản ----------

    @staticmethod
    def _tu_dang_nhap_khi_diss(tai_khoan):
        if "tu_dang_nhap_khi_diss" in tai_khoan:
            return bool(tai_khoan["tu_dang_nhap_khi_diss"])
        return bool(tai_khoan.get("bat"))

    @staticmethod
    def _tai_khoan_tu_mo_lai_khi_diss(cai_dat):
        """Train đã bật + tích Tự mở lại khi diss (không bắt buộc trùng tab Giao acc chính)."""
        ds, da_co = [], set()
        for tk in cai_dat.get(cau_hinh.KHOA_TK_TRAIN, []):
            ten = (tk.get("ten_dang_nhap") or "").strip()
            if not ten or ten in da_co or not tk.get("mat_khau"):
                continue
            if not tk.get("bat") or not UngDung._tu_dang_nhap_khi_diss(tk):
                continue
            ds.append(tk)
            da_co.add(ten)
        return ds

    def _tai_khoan_pho_ban_mat_cua_so(self, cai_dat):
        """Phó bản đang chạy auto nhưng mất cửa sổ (thường do proxy die) — chỉ khi broker Proxifier bật."""
        ds = []
        for tk in cai_dat.get(cau_hinh.KHOA_TK_PHO_BAN, []):
            ten = (tk.get("ten_dang_nhap") or "").strip()
            if not ten or not tk.get("mat_khau"):
                continue
            tt = self.trang_thai_tai_khoan.get(ten) or ""
            if "PMP" not in tt and "Phó bản" not in tt:
                continue
            if self._co_cua_so_hoac_dang_mo(tk):
                continue
            ds.append(tk)
        return ds

    @staticmethod
    def _khoa_ds_tu_loai(loai):
        return cau_hinh.KHOA_TK_PHO_BAN if loai == "pho_ban" else cau_hinh.KHOA_TK_TRAIN

    @staticmethod
    def _iid_tai_khoan(khoa_ds, ten):
        return f"{khoa_ds}:{ten}"

    @staticmethod
    def _phan_tich_iid_tai_khoan(iid):
        if ":" in iid:
            khoa_ds, ten = iid.split(":", 1)
            return khoa_ds, ten
        return None, iid

    def nap_bang_tai_khoan(self, cai_dat=None):
        cai_dat = cai_dat or cau_hinh.doc_tai_khoan()
        for khoa_ds, bang in self.bang_tk.items():
            bang.delete(*bang.get_children())
            for tai_khoan in cai_dat[khoa_ds]:
                ten = tai_khoan.get("ten_dang_nhap", "")
                if not ten:
                    continue
                iid = self._iid_tai_khoan(khoa_ds, ten)
                if bang.exists(iid):
                    continue
                bang.insert("", "end", iid=iid, values=(
                    O_BAT if tai_khoan.get("bat") else O_TAT, ten, tai_khoan.get("nhan_vat", ""), ""))
        self.ds_tai_khoan_dang_hien = [
            (t.get("ten_dang_nhap"), t.get("nhan_vat"), bool(t.get("bat")), khoa)
            for khoa in (cau_hinh.KHOA_TK_PHO_BAN, cau_hinh.KHOA_TK_TRAIN)
            for t in cai_dat[khoa]]
        self.ve_lai_bang_tai_khoan()

    def _doc_tai_khoan_nhanh(self):
        """tai_khoan.json chỉ đọc lại khi file đổi (vòng vẽ lại giao diện gọi liên tục)."""
        try:
            luc_sua = os.path.getmtime(cau_hinh.DUONG_DAN_TAI_KHOAN)
        except OSError:
            luc_sua = None
        if luc_sua is None or luc_sua != self._tai_khoan_luc_sua:
            self._tai_khoan_dem = cau_hinh.doc_tai_khoan()
            try:
                self._tai_khoan_luc_sua = os.path.getmtime(cau_hinh.DUONG_DAN_TAI_KHOAN)
            except OSError:
                self._tai_khoan_luc_sua = None
        return self._tai_khoan_dem

    def ve_lai_bang_tai_khoan(self):
        theo_ten = {t["ten_dang_nhap"]: t for t in cau_hinh.tat_ca_muc_tai_khoan(self._doc_tai_khoan_nhanh())}
        # Cùng thứ tự ưu tiên như cua_so_cua_tai_khoan, nhưng duyệt cửa sổ (và đọc tiêu đề) một lần cho cả bảng.
        luong_theo_tk, luong_theo_tieu_de = {}, {}
        for luong in self.cac_luong.values():
            if luong.tai_khoan:
                luong_theo_tk.setdefault(luong.tai_khoan.lower(), luong)
        for luong in self.cac_luong.values():
            if not luong.tai_khoan:
                ten_cua_so = luong.ten or ten_trong_tieu_de(luong.hwnd)
                if ten_cua_so:
                    luong_theo_tieu_de.setdefault(chuan_hoa(ten_cua_so), luong)
        for khoa_ds, bang in self.bang_tk.items():
            for iid in bang.get_children():
                _, ten = self._phan_tich_iid_tai_khoan(iid)
                nhan_vat = chuan_hoa(bang.set(iid, "nhan_vat") or "")
                luong = luong_theo_tk.get((ten or "").lower()) \
                    or (luong_theo_tieu_de.get(nhan_vat) if nhan_vat else None)
                if luong:
                    trang_thai = f"Đang online ({luong.ten or ten_trong_tieu_de(luong.hwnd)})"
                elif ten in self.cac_luong_dang_nhap:
                    trang_thai = self.trang_thai_tai_khoan.get(ten, "Đang mở game")
                elif ten in self.tai_khoan_tam_dung:
                    trang_thai = self.trang_thai_tai_khoan.get(ten, "Tạm dừng")
                elif not self._tu_dang_nhap_khi_diss(theo_ten.get(ten, {})):
                    trang_thai = "Không tự mở lại khi diss"
                else:
                    trang_thai = "Chờ mở game"
                dat_o_bang(bang, iid, "trang_thai", trang_thai)

    def _sua_tai_khoan(self, sua):
        """Đọc tai_khoan.json, gọi sua(cai_dat) để đổi, rồi lưu và vẽ lại bảng."""
        cai_dat = cau_hinh.doc_tai_khoan()
        sua(cai_dat)
        cau_hinh.luu_tai_khoan(cai_dat)
        self.nap_bang_tai_khoan(cai_dat)

    def _bam_vao_bang_tai_khoan(self, su_kien, khoa_ds):
        bang = self.bang_tk[khoa_ds]
        if (bang.identify_region(su_kien.x, su_kien.y) != "cell"
                or bang.identify_column(su_kien.x) != "#1"):
            return
        iid = bang.identify_row(su_kien.y)
        if not iid:
            return
        _, ten = self._phan_tich_iid_tai_khoan(iid)
        loai = "phó bản" if khoa_ds == cau_hinh.KHOA_TK_PHO_BAN else "train"
        cot = "XV" if khoa_ds == cau_hinh.KHOA_TK_PHO_BAN else "Bật"

        def sua(cai_dat):
            for tai_khoan in cai_dat[khoa_ds]:
                if tai_khoan["ten_dang_nhap"] == ten:
                    tai_khoan["bat"] = not tai_khoan.get("bat")
                    self.in_log(f"{'BẬT' if tai_khoan['bat'] else 'TẮT'} {cot} ({loai}) cho tài khoản {ten}")
        self.tai_khoan_tam_dung.discard(ten)
        self._sua_tai_khoan(sua)

    def _double_click_bang_tai_khoan(self, su_kien, khoa_ds):
        """Double-click dòng (trừ cột XV/Bật) → mở client và đăng nhập tài khoản đó."""
        bang = self.bang_tk[khoa_ds]
        if bang.identify_region(su_kien.x, su_kien.y) != "cell":
            return
        if bang.identify_column(su_kien.x) == "#1":
            return
        iid = bang.identify_row(su_kien.y)
        if not iid:
            return
        _, ten = self._phan_tich_iid_tai_khoan(iid)
        tai_khoan, _ = cau_hinh.muc_tai_khoan(ten)
        if not tai_khoan:
            return
        nhan_vat = f" ({tai_khoan['nhan_vat']})" if tai_khoan.get("nhan_vat") else ""
        self._khoi_dong_luong_dang_nhap(
            tai_khoan,
            tu_dong_tao_neu_trong=True,
            ly_do_log=f"[Bấm tài khoản] Mở game và đăng nhập {ten}{nhan_vat}"
            + " (nếu chưa có nhân vật sẽ tự tạo + nhận đồ / nâng cấp)",
        )

    def _tuy_chon_tao_nv_tu_cau_hinh(self, cai_dat):
        t = cai_dat.get("tao_nhan_vat_moi") or {}
        return {"so_nhan_vat": int(t.get("so_nhan_vat") or 1),
                "nhan_do_tan_thu": bool(t.get("nhan_do_tan_thu", True)),
                "dung_ten": True}

    def _khoi_dong_tao_nv_sau_dang_nhap(self, luong, cai_dat):
        tk = luong.tai_khoan
        ten = (tk.get("ten_dang_nhap") or "").strip()
        if self.luong_tao_nv and self.luong_tao_nv.is_alive():
            self.in_log(f"{ten}: tab Tạo nhân vật đang chạy — không chuyển tự động sau đăng nhập")
            return
        hwnd = None
        if luong.pid and con_chay(luong.pid):
            hwnd = next((c["hwnd"] for c in tim_cua_so_game() if c["pid"] == luong.pid), None)
        tuy_chon = self._tuy_chon_tao_nv_tu_cau_hinh(cai_dat)
        ds = [{"ten_dang_nhap": ten, "mat_khau": tk.get("mat_khau") or ""}]
        self.trang_thai_tai_khoan[ten] = "Đang tạo nhân vật"
        self.in_log(
            f"[Bấm tài khoản] {ten}: chưa có nhân vật — tạo {tuy_chon['so_nhan_vat']} nhân vật"
            + (", nhận đồ tân thủ / nâng cấp" if tuy_chon["nhan_do_tan_thu"] else "")
        )
        self.luong_tao_nv = LuongTaoNhanVat(ds, cai_dat, tuy_chon, self.hang_doi, hwnd=hwnd, giu_game=False)
        self.luong_tao_nv.start()
        self.nut_tao_nv.configure(text="Dừng")

    def _khoi_dong_luong_dang_nhap(self, tai_khoan, cai_dat=None, ly_do_log=None, tu_dong_tao_neu_trong=False):
        """Một luồng LuongDangNhap (proxy qua dang_nhap.dieu_khien). Trả về True nếu đã start."""
        ten = (tai_khoan.get("ten_dang_nhap") or "").strip()
        if not ten:
            messagebox.showwarning("Đăng nhập", "Chưa có tên tài khoản")
            return False
        if not tai_khoan.get("mat_khau"):
            messagebox.showwarning("Đăng nhập", f"Tài khoản {ten} chưa có mật khẩu (Thêm / Sửa rồi Lưu)")
            return False
        if self._chan_neu_chua_kich_hoat():
            return False
        luong_cu = self.cac_luong_dang_nhap.get(ten)
        if luong_cu and luong_cu.is_alive():
            messagebox.showinfo("Đăng nhập", f"{ten} đang được mở game / đăng nhập")
            return False
        if self.cua_so_cua_tai_khoan(tai_khoan):
            messagebox.showinfo("Đăng nhập", f"{ten} đã có cửa sổ game (đang online hoặc đang auto)")
            return False
        cai_dat = cai_dat or cau_hinh.doc_tai_khoan()
        dang_mo = sum(1 for luong in self.cac_luong_dang_nhap.values() if luong.is_alive())
        if dang_mo >= cai_dat["so_game_mo_cung_luc"]:
            messagebox.showwarning(
                "Đăng nhập",
                f"Đã có {dang_mo} luồng mở game (giới hạn {cai_dat['so_game_mo_cung_luc']} — "
                "sửa ở ô Số game mở cùng lúc)",
            )
            return False
        self.tai_khoan_tam_dung.discard(ten)
        self.in_log(ly_do_log or f"Mở game và đăng nhập tài khoản {ten}")
        self.trang_thai_tai_khoan[ten] = "Đang mở game"
        self.cac_luong_dang_nhap[ten] = LuongDangNhap(tai_khoan, cai_dat, self.hang_doi)
        self.cac_luong_dang_nhap[ten].tu_dong_tao_neu_trong = tu_dong_tao_neu_trong
        self.cac_luong_dang_nhap[ten].start()
        return True

    def _chon_tai_khoan(self, _su_kien=None, khoa_ds=None):
        if khoa_ds is None:
            return
        self.khoa_ds_tk_dang_chon = khoa_ds
        bang = self.bang_tk[khoa_ds]
        chon = bang.selection()
        if not chon:
            return
        _, ten = self._phan_tich_iid_tai_khoan(chon[0])
        tai_khoan, _ = cau_hinh.muc_tai_khoan(ten)
        if not tai_khoan:
            return
        for khoa, bien in self.bien_tai_khoan.items():
            bien.set(tai_khoan.get(khoa, ""))
        self.bien_tu_dang_nhap_khi_diss.set(self._tu_dang_nhap_khi_diss(tai_khoan))
        self.bien_loai_tai_khoan.set("pho_ban" if khoa_ds == cau_hinh.KHOA_TK_PHO_BAN else "train")

    def doc_o_tai_khoan(self):
        return {"ten_dang_nhap": self.bien_tai_khoan["ten_dang_nhap"].get().strip(),
                "mat_khau": self.bien_tai_khoan["mat_khau"].get(),
                "nhan_vat": self.bien_tai_khoan["nhan_vat"].get().strip(),
                "tu_dang_nhap_khi_diss": self.bien_tu_dang_nhap_khi_diss.get()}

    def luu_tai_khoan_dang_sua(self):
        """Các ô tài khoản đang sửa một tài khoản đã có trong bảng (và khác với đã lưu) thì lưu luôn."""
        moi = self.doc_o_tai_khoan()
        cu, _ = cau_hinh.muc_tai_khoan(moi["ten_dang_nhap"])
        if cu and moi["mat_khau"] and any(cu.get(khoa, "") != gia_tri for khoa, gia_tri in moi.items()):
            self.them_sua_tai_khoan()

    def _tk_trung_danh_sach_khac(self, ten, bo_qua_khoa):
        cai_dat = cau_hinh.doc_tai_khoan()
        for khoa in (cau_hinh.KHOA_TK_PHO_BAN, cau_hinh.KHOA_TK_TRAIN):
            if khoa == bo_qua_khoa:
                continue
            if any(t["ten_dang_nhap"] == ten for t in cai_dat[khoa]):
                return khoa
        return None

    @staticmethod
    def _danh_sach_tk_theo_khoang(dau, cuoi):
        """caychay10 + caychay100 → caychay10..caychay100 (cùng prefix)."""
        m1, m2 = re.match(r"^(.+?)(\d+)$", dau.strip()), re.match(r"^(.+?)(\d+)$", cuoi.strip())
        if not m1 or not m2 or m1.group(1) != m2.group(1):
            raise ValueError("Tài khoản và Đến TK phải cùng kiểu (vd. caychay10 và caychay100)")
        a, b = int(m1.group(2)), int(m2.group(2))
        if a > b:
            a, b = b, a
        pre = m1.group(1)
        return [f"{pre}{i}" for i in range(a, b + 1)]

    def dung_dang_ky_web(self):
        self._dung_dang_ky_web.set()

    def bat_dau_dang_ky_web(self):
        tien_to = self.bien_dk_prefix.get().strip()
        mat_khau = self.bien_dk_mk.get()
        if not tien_to or not mat_khau:
            messagebox.showerror("Thiếu thông tin", "Cần nhập tài khoản (tiền tố) và mật khẩu")
            return
        try:
            tu = int(self.bien_dk_tu.get().strip())
            den = int(self.bien_dk_den.get().strip())
        except ValueError:
            messagebox.showerror("Sai số", "Từ và đến phải là số nguyên (vd. 1 và 21)")
            return
        if tu < 1 or den < tu:
            messagebox.showerror("Sai khoảng", "Cần 1 ≤ Từ ≤ Đến")
            return
        if den - tu + 1 > 200:
            messagebox.showerror("Quá nhiều", "Tối đa 200 tài khoản mỗi lần")
            return
        ds = dang_ky_tai_khoan.danh_sach_tai_khoan(tien_to, tu, den)
        if not messagebox.askyesno(
                "Đăng ký web",
                f"Đăng ký {len(ds)} tài khoản trên tlbbnhatkiem.online?\n"
                f"{ds[0]} … {ds[-1]}\nMỗi lần cách nhau {int(dang_ky_tai_khoan.GIAY_GIUA_LAN)} giây."):
            return
        self._dung_dang_ky_web.clear()
        self.nut_dang_ky_web.state(["disabled"])
        self.nhan_dk_web.configure(text=f"Đang đăng ký {ds[0]} … {ds[-1]}")

        def bao(chu):
            self.root.after(0, lambda c=chu: self._bao_dang_ky_web(c))

        def chay():
            ok = ton_tai = loi = 0
            try:
                for i, ten in enumerate(ds):
                    if self._dung_dang_ky_web.is_set():
                        bao(f"Đã dừng. OK={ok}, đã có={ton_tai}, lỗi={loi}")
                        return
                    bao(f"[{i + 1}/{len(ds)}] {ten}")
                    kq = dang_ky_tai_khoan.dang_ky_mot(dang_ky_tai_khoan.mo_trinh_duyet(), ten, mat_khau)
                    if kq.ok:
                        ok += 1
                        trang = "OK"
                    elif kq.skipped_exists:
                        ton_tai += 1
                        trang = "ĐÃ CÓ"
                    else:
                        loi += 1
                        trang = "LỖI"
                    bao(f"Đăng ký {ten}: {trang} — {kq.message}")
                    if i >= len(ds) - 1:
                        break
                    _, _, gioi_han = dang_ky_tai_khoan.phan_loai_thong_bao(kq.message)
                    cho = max(dang_ky_tai_khoan.GIAY_GIUA_LAN, 20.0) if gioi_han else dang_ky_tai_khoan.GIAY_GIUA_LAN
                    if dang_ky_tai_khoan.cho_giay(cho, self._dung_dang_ky_web.is_set):
                        bao(f"Đã dừng. OK={ok}, đã có={ton_tai}, lỗi={loi}")
                        return
                bao(f"Xong đăng ký: thành công={ok}, đã có={ton_tai}, lỗi={loi}")
            except Exception as exc:
                bao(f"Đăng ký web lỗi: {exc}")
            finally:
                self.root.after(0, lambda: self.nut_dang_ky_web.state(["!disabled"]))

        threading.Thread(target=chay, daemon=True, name="dang-ky-web").start()

    def _bao_dang_ky_web(self, chu):
        self.nhan_dk_web.configure(text=chu)
        self.in_log(chu)

    def them_tai_khoan_hang_loat(self):
        dau = self.bien_tai_khoan["ten_dang_nhap"].get().strip()
        cuoi = self.bien_tai_khoan_den.get().strip()
        mat_khau = self.bien_tai_khoan["mat_khau"].get()
        if not dau or not cuoi or not mat_khau:
            messagebox.showerror("Thiếu thông tin", "Cần Tài khoản (đầu), Đến TK (cuối) và Mật khẩu chung")
            return
        try:
            ds_ten = self._danh_sach_tk_theo_khoang(dau, cuoi)
        except ValueError as loi:
            messagebox.showerror("Sai định dạng", str(loi))
            return
        if len(ds_ten) > 500:
            messagebox.showerror("Quá nhiều", f"{len(ds_ten)} tài khoản — tối đa 500 mỗi lần")
            return
        if not messagebox.askyesno("Thêm hàng loạt",
                                   f"Thêm {len(ds_ten)} tài khoản ({ds_ten[0]} … {ds_ten[-1]}) "
                                   f"vào bảng {'phó bản' if self.bien_loai_tai_khoan.get() == 'pho_ban' else 'train'}?"):
            return
        mau = self.doc_o_tai_khoan()
        khoa_ds = self._khoa_ds_tu_loai(self.bien_loai_tai_khoan.get())
        them = 0

        def sua(cai_dat):
            nonlocal them
            for ten in ds_ten:
                if self._tk_trung_danh_sach_khac(ten, khoa_ds):
                    continue
                if any(t["ten_dang_nhap"] == ten for t in cai_dat[khoa_ds]):
                    continue
                muc = dict(mau, ten_dang_nhap=ten, mat_khau=mat_khau, nhan_vat="")
                cai_dat[khoa_ds].append(dict(muc, bat=True, tu_dang_nhap_khi_diss=muc["tu_dang_nhap_khi_diss"]))
                them += 1
        self.khoa_ds_tk_dang_chon = khoa_ds
        self._sua_tai_khoan(sua)
        self.in_log(f"Đã thêm hàng loạt {them}/{len(ds_ten)} tài khoản "
                    f"({'phó bản' if khoa_ds == cau_hinh.KHOA_TK_PHO_BAN else 'train'})")

    def them_sua_tai_khoan(self):
        moi = self.doc_o_tai_khoan()
        if not moi["ten_dang_nhap"] or not moi["mat_khau"]:
            messagebox.showerror("Thiếu thông tin", "Cần nhập tài khoản và mật khẩu (nhân vật có thể để trống)")
            return
        khoa_ds = self._khoa_ds_tu_loai(self.bien_loai_tai_khoan.get())
        khoa_khac = self._tk_trung_danh_sach_khac(moi["ten_dang_nhap"], khoa_ds)
        if khoa_khac:
            loai = "phó bản" if khoa_khac == cau_hinh.KHOA_TK_PHO_BAN else "train"
            messagebox.showerror("Trùng tài khoản",
                                 f"{moi['ten_dang_nhap']} đã có trong bảng {loai}. Xóa ở bảng kia trước khi chuyển.")
            return

        def sua(cai_dat):
            for tai_khoan in cai_dat[khoa_ds]:
                if tai_khoan["ten_dang_nhap"] == moi["ten_dang_nhap"]:
                    tai_khoan.update(moi)
                    self.in_log(f"Đã sửa tài khoản {moi['ten_dang_nhap']} ({'phó bản' if khoa_ds == cau_hinh.KHOA_TK_PHO_BAN else 'train'})")
                    return
            cai_dat[khoa_ds].append(dict(moi, bat=True, tu_dang_nhap_khi_diss=moi["tu_dang_nhap_khi_diss"]))
            self.in_log(f"Đã thêm tài khoản {moi['ten_dang_nhap']} ({'phó bản' if khoa_ds == cau_hinh.KHOA_TK_PHO_BAN else 'train'})")
        self.khoa_ds_tk_dang_chon = khoa_ds
        self.tai_khoan_tam_dung.discard(moi["ten_dang_nhap"])
        self._sua_tai_khoan(sua)

    @staticmethod
    def ten_tai_khoan_dang_chon(bang_tk):
        """Tên đăng nhập từ các dòng Treeview đang chọn (multi-select); không gồm chỉ đang tick XV/Bật."""
        xoa = set()
        for bang in bang_tk.values():
            for iid in bang.selection():
                _, ten = UngDung._phan_tich_iid_tai_khoan(iid)
                if ten:
                    xoa.add(ten)
        return xoa

    def xoa_tai_khoan(self):
        """Xóa các dòng đang chọn trên bảng (Ctrl/Shift chọn nhiều). Không xóa theo ô tick XV/Bật."""
        xoa = self.ten_tai_khoan_dang_chon(self.bang_tk)
        if not xoa:
            messagebox.showinfo("Xóa tài khoản", "Chọn một hoặc nhiều dòng trên bảng rồi bấm Xóa "
                                "(Ctrl+click / Shift+click để chọn nhiều).")
            return
        if not messagebox.askyesno("Xóa tài khoản",
                                   f"Xóa {len(xoa)} tài khoản đang chọn?\n" + ", ".join(sorted(xoa))):
            return

        def sua(cai_dat):
            for khoa in (cau_hinh.KHOA_TK_PHO_BAN, cau_hinh.KHOA_TK_TRAIN):
                cai_dat[khoa] = [t for t in cai_dat[khoa] if t["ten_dang_nhap"] not in xoa]
        self.tai_khoan_tam_dung.difference_update(xoa)
        self._sua_tai_khoan(sua)
        self.in_log(f"Đã xóa tài khoản {', '.join(sorted(xoa))}")

    def xoa_tat_ca_tai_khoan(self):
        cai_dat = cau_hinh.doc_tai_khoan()
        so = len(cai_dat[cau_hinh.KHOA_TK_PHO_BAN]) + len(cai_dat[cau_hinh.KHOA_TK_TRAIN])
        if not so or not messagebox.askyesno("Xóa tất cả tài khoản", f"Xóa cả {so} tài khoản (phó bản + train)?"):
            return

        def sua(cai_dat):
            cai_dat[cau_hinh.KHOA_TK_PHO_BAN] = []
            cai_dat[cau_hinh.KHOA_TK_TRAIN] = []
        self.tai_khoan_tam_dung.clear()
        self._sua_tai_khoan(sua)
        self.in_log(f"Đã xóa tất cả {so} tài khoản")

    def bat_tat_ca_tai_khoan(self, khoa_ds):
        """Bấm tiêu đề cột XV/Bật: còn tài khoản chưa bật thì bật hết, không thì tắt hết."""
        ket_qua = {}
        loai = "phó bản" if khoa_ds == cau_hinh.KHOA_TK_PHO_BAN else "train"
        cot = "XV" if khoa_ds == cau_hinh.KHOA_TK_PHO_BAN else "Bật"

        def sua(cai_dat):
            ds = cai_dat[khoa_ds]
            bat = not all(t.get("bat") for t in ds) if ds else False
            for tai_khoan in ds:
                tai_khoan["bat"] = bat
            ket_qua.update(bat=bat, so=len(ds))
        self._sua_tai_khoan(sua)
        if ket_qua.get("so"):
            if ket_qua["bat"]:
                self.tai_khoan_tam_dung.clear()
            self.in_log(f"{'BẬT' if ket_qua['bat'] else 'TẮT'} {cot} cho tất cả {ket_qua['so']} tài khoản {loai}")

    def doi_mat_ket_noi(self):
        bat = self.bien_mat_ket_noi.get()
        cau_hinh.dat_chung({"tu_thoat_khi_mat_ket_noi": bat})
        self.in_log(f"{'BẬT' if bat else 'TẮT'} tự xử lý hộp mất kết nối (Duyệt kết nối lại, không được thì Đóng game)"
                    + (" - tích \"Tự mở lại khi diss\" cho từng tài khoản ở tab Tài khoản để game tắt rồi được mở lại"
                       if bat else ""))

    def doi_giai_ma_vao_game(self):
        bat = self.bien_giai_ma_vao_game.get()

        def sua(cai_dat):
            cai_dat["giai_ma_kiem_tra"] = bat
        self._sua_tai_khoan(sua)
        self.in_log("Khi vào game: " + ("giải mã kiểm tra" if bat else "nhập mã kiểm tra cố định")
                    + " (áp dụng từ lần đăng nhập sau)")

    def gia_lap_ac_tac(self):
        """Chạy ngay luồng Ác Tặc (ra map, đội theo, khiêu chiến, đánh ải), không chờ khung giờ."""
        self.luu_ac_tac()
        at = self.doc_form_ac_tac()
        cac_map = at["map_uu_tien"]
        if not cac_map:
            messagebox.showwarning("Giả Lập Ác Tặc", "Chưa tích map Ác Tặc nào", parent=self.root)
            return
        if at.get("dung_gauto") and not (at.get("duong_dan_gauto") or "").strip():
            messagebox.showwarning("Giả Lập Ác Tặc", "Chưa chọn đường dẫn GAuto (.exe)", parent=self.root)
            return
        phut = at["phut_gauto"]
        if at.get("dung_gauto"):
            cach = f"đưa đội tới {cac_map[0]} rồi tích Ác Tặc trên GAuto trong {phut} phút"
        else:
            cach = f"đi Ác Tặc map {cac_map[0]} trong {phut} phút"
        if not messagebox.askyesno(
                "Giả Lập Ác Tặc",
                f"Nhân vật đang bật Auto sẽ {cach} ngay, không chờ khung giờ.\n"
                "Đội trưởng dẫn, đội viên theo sau. Tiếp tục?",
                parent=self.root):
            return
        khung = bat_gia_lap_ac_tac(phut)
        for luong in self.cac_luong.values():
            ac = getattr(luong, "ac_tac", None)
            if ac is None:
                continue
            ac.khung_xong = None
            ac.khung = None
            ac.gauto_khung = None
            ac.gauto_het_luc = 0.0
            ac.gauto_chi_so = None
        self.in_log(f"Giả Lập Ác Tặc: {mo_ta_khung(khung, at)} — {cach}")

    def dung_gia_lap_ac_tac(self):
        """Kết thúc khung giả lập ngay: các luồng đi đường hết giờ (về thành, đi tiếp phó bản)."""
        at = cai_dat_ac_tac()
        khung = khung_hien_tai(at) if gia_lap_con_hieu_luc() else None
        if not khung or khung[0] != "gia_lap":
            huy_gia_lap_ac_tac()
            messagebox.showinfo("Dừng giả lập", "Không có Giả Lập Ác Tặc đang chạy", parent=self.root)
            return
        mo_ta = mo_ta_khung(khung, at)
        huy_gia_lap_ac_tac()
        for luong in self.cac_luong.values():
            ac = getattr(luong, "ac_tac", None)
            if ac is not None:
                ac.dung_gia_lap(khung)
        self.in_log(f"Dừng Giả Lập Ác Tặc ({mo_ta}): về thành rồi đi tiếp phó bản")

    def chon_gauto(self):
        hien = self.bien_at_duong_gauto.get().strip()
        thu_muc = os.path.dirname(hien) if hien else ""
        duong = filedialog.askopenfilename(
            parent=self.root, title="Chọn GAuto (.exe)",
            initialdir=thu_muc if os.path.isdir(thu_muc) else None,
            filetypes=[("GAuto", "*.exe"), ("Tất cả", "*.*")])
        if not duong:
            return
        self.bien_at_duong_gauto.set(duong)
        self.luu_ac_tac()

    def chon_thu_muc_game(self):
        """Chọn file Game.exe của máy đang dùng; thư mục game là thư mục chứa Bin."""
        hien_tai = self.bien_dang_nhap["thu_muc_game"].get().strip()
        thu_muc_bin = os.path.join(hien_tai, "Bin")
        duong_dan = filedialog.askopenfilename(
            parent=self.root, title="Chọn file Game.exe (trong thư mục Bin của game)",
            initialdir=thu_muc_bin if os.path.isdir(thu_muc_bin) else hien_tai or None,
            filetypes=[("Game.exe", "Game.exe"), ("File chạy", "*.exe")])
        if not duong_dan:
            return
        thu_muc = os.path.dirname(os.path.normpath(duong_dan))
        if os.path.basename(thu_muc).lower() == "bin":
            thu_muc = os.path.dirname(thu_muc)
        if not cau_hinh.la_thu_muc_game(thu_muc):
            messagebox.showerror("Chưa đúng file", "Hãy chọn file Game.exe nằm trong thư mục Bin của game")
            return
        self.bien_dang_nhap["thu_muc_game"].set(thu_muc)
        self.luu_cai_dat_dang_nhap()

    def chon_pf_exe(self):
        duong = filedialog.askopenfilename(
            parent=self.root, title="Chọn Proxifier.exe", filetypes=[("Proxifier", "Proxifier.exe"), ("exe", "*.exe")])
        if duong:
            self.bien_pf_exe.set(duong)
            self._ap_dung_phat_hien_proxifier()

    def _ap_dung_phat_hien_proxifier(self, ghi_log=True):
        exe = self.bien_pf_exe.get().strip()
        if not exe:
            return
        ph = proxy_broker_ui.phat_hien_tu_exe(exe)
        if ph.get("profile_ppx"):
            self.bien_pf_ppx.set(ph["profile_ppx"])
        if ph.get("log_file"):
            self.bien_pf_log.set(ph["log_file"])
        if ghi_log and ph:
            self.in_log(
                "[Proxifier] Tự nhận: "
                + (f"profile {ph.get('profile_ppx', '—')}" if ph.get("profile_ppx") else "")
                + (f", log {ph.get('log_file')}" if ph.get("log_file") else " (chưa thấy log — bật ghi log trong Proxifier)")
            )

    def chon_pf_ppx(self):
        duong = filedialog.askopenfilename(
            parent=self.root, title="Chọn profile Proxifier", filetypes=[("Profile", "*.ppx"), ("Tất cả", "*.*")])
        if duong:
            self.bien_pf_ppx.set(duong)

    def chon_pf_log(self):
        duong = filedialog.askopenfilename(
            parent=self.root,
            title="Chọn file log Proxifier (không phải proxy_broker.log)",
            filetypes=[("Log", "*.txt"), ("Tất cả", "*.*")])
        if duong:
            self.bien_pf_log.set(duong)

    def luu_proxy_broker(self):
        try:
            cfg = proxy_broker_ui.doc_config()
        except (OSError, json.JSONDecodeError):
            cfg = {}
        exe = self.bien_pf_exe.get().strip()
        cfg = proxy_broker_ui.ap_dung_phat_hien_len_config(exe, cfg)
        cfg["profile_ppx"] = self.bien_pf_ppx.get().strip() or cfg.get("profile_ppx") or ""
        cfg["log_file"] = self.bien_pf_log.get().strip() or cfg.get("log_file") or ""
        self.bien_pf_ppx.set(cfg.get("profile_ppx") or "")
        self.bien_pf_log.set(cfg.get("log_file") or "")
        proxy_broker_ui.ghi_config(cfg)
        self.in_log("Đã lưu cấu hình Proxifier (proxy_broker.json)")

    def chay_proxy_broker(self):
        self._ap_dung_phat_hien_proxifier(ghi_log=False)
        self.luu_proxy_broker()
        if self._proc_proxy_broker and self._proc_proxy_broker.poll() is None:
            messagebox.showinfo("Proxy Broker", "Broker đang chạy")
            return
        try:
            self._proc_proxy_broker = proxy_broker_ui.chay_broker_daemon()
        except (OSError, RuntimeError) as loi:
            messagebox.showerror("Proxy Broker", str(loi))
            self.in_log(f"[Proxy Broker] Lỗi khởi chạy: {loi}")
            return
        con_chay, loi = proxy_broker_ui.kiem_tra_vua_chay(self._proc_proxy_broker)
        if not con_chay:
            self._proc_proxy_broker = None
            messagebox.showerror("Proxy Broker", loi)
            self.in_log(f"[Proxy Broker] Không chạy được — xem proxy_broker.log")
            for dong in loi.splitlines()[-5:]:
                if dong.strip():
                    self.in_log(f"  {dong}")
            return
        chay, pid = proxy_broker_ui.broker_dang_chay(self._proc_proxy_broker)
        self.in_log(
            f"[Proxy Broker] Đã khởi chạy nền (PID {pid}). "
            f"Theo dõi: dòng trạng thái xanh/vàng bên dưới + file proxy_broker.log"
        )
        self.cap_nhat_trang_thai_proxy_broker()

    def tim_gan_proxy_moi(self):
        if self._pf_dang_tim_gan:
            return
        self._ap_dung_phat_hien_proxifier(ghi_log=False)
        self.luu_proxy_broker()
        ppx = self.bien_pf_ppx.get().strip()
        exe = self.bien_pf_exe.get().strip()
        if not exe or not os.path.isfile(exe):
            messagebox.showwarning("Proxy Broker", "Chọn Proxifier.exe trước.")
            return
        if not ppx or not os.path.isfile(ppx):
            messagebox.showwarning("Proxy Broker", "Chọn Profile .ppx trước.")
            return
        self._pf_dang_tim_gan = True
        self.nut_pf_tim_gan.config(state="disabled")
        self.nhan_pf_broker_led.config(text="… Đang tìm proxy (ipify)…", foreground="#b8860b")
        self.in_log("[Proxy Broker] Đang tìm và gắn proxy mới (không cần vào game)...")

        def worker():
            try:
                ok, msg, khoi_dong_lai = proxy_broker_ui.chay_tim_gan_proxy_moi(
                    self._proc_proxy_broker
                )
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as loi:
                ok, msg, khoi_dong_lai = False, str(loi), False
            self.root.after(
                0, lambda: self._ket_thuc_tim_gan_proxy(ok, msg, khoi_dong_lai)
            )

        threading.Thread(target=worker, daemon=True).start()

    def _ket_thuc_tim_gan_proxy(self, ok, msg, khoi_dong_lai_daemon=False):
        self._pf_dang_tim_gan = False
        if getattr(self, "nut_pf_tim_gan", None):
            self.nut_pf_tim_gan.config(state="normal")
        if khoi_dong_lai_daemon:
            try:
                self._proc_proxy_broker = proxy_broker_ui.chay_broker_daemon()
                con_chay, loi = proxy_broker_ui.kiem_tra_vua_chay(self._proc_proxy_broker)
                if not con_chay:
                    self._proc_proxy_broker = None
                    self.in_log(f"[Proxy Broker] Không khởi động lại daemon — {loi[:120]}")
                else:
                    self.in_log("[Proxy Broker] Đã khởi động lại daemon sau tìm gán proxy.")
            except (OSError, RuntimeError) as loi:
                self._proc_proxy_broker = None
                self.in_log(f"[Proxy Broker] Không khởi động lại daemon: {loi}")
        self.cap_nhat_trang_thai_proxy_broker()
        if ok:
            self.in_log(f"[Proxy Broker] {msg.splitlines()[0]}")
            messagebox.showinfo("Proxy Broker", msg)
        else:
            self.in_log(f"[Proxy Broker] Không gắn được — {msg.splitlines()[0]}")
            messagebox.showerror("Proxy Broker", msg)

    def dung_proxy_broker(self):
        if proxy_broker_ui.dung_broker(self._proc_proxy_broker):
            self._proc_proxy_broker = None
            self.in_log("[Proxy Broker] Đã dừng")
            self.cap_nhat_trang_thai_proxy_broker()
            return
        self._proc_proxy_broker = None
        self.in_log("[Proxy Broker] Không thấy process đang chạy")
        self.cap_nhat_trang_thai_proxy_broker()

    def _lap_cap_nhat_proxy_broker(self):
        self.cap_nhat_trang_thai_proxy_broker()
        self.root.after(2000, self._lap_cap_nhat_proxy_broker)

    def cap_nhat_trang_thai_proxy_broker(self):
        if not getattr(self, "nhan_pf_trang_thai", None):
            return
        try:
            chuoi, mau, chay = proxy_broker_ui.mo_ta_hien_thi(self._proc_proxy_broker)
            dong = chuoi.split("\n", 1)
            self.nhan_pf_broker_led.config(text=dong[0], foreground=mau)
            self.nhan_pf_trang_thai.config(text=dong[1] if len(dong) > 1 else "")
            if getattr(self, "khung_pf", None):
                phu = " — broker đang chạy" if chay else ""
                self.khung_pf.config(text=f"Proxifier + Proxy Broker{phu}")
        except tk.TclError:
            pass
        st = proxy_broker_ui.doc_state()
        health = st.get("health")
        if chay and not self._pf_broker_chay_truoc:
            self.in_log(f"[Proxy Broker] Đang chạy — health={health or '—'}")
        if self._pf_broker_chay_truoc and not chay:
            self.in_log("[Proxy Broker] Đã tắt (process không còn). Xem proxy_broker.log nếu lỗi.")
        if health != self._pf_health_truoc and health and self._pf_health_truoc:
            tb = (st.get("thong_bao") or "").strip()
            self.in_log(f"[Proxy Broker] Health → {health}" + (f" — {tb}" if tb else ""))
        fo = st.get("failover_luc")
        if chay and fo and fo != self._pf_failover_luc_truoc:
            tb = (st.get("thong_bao") or "").strip()
            self.in_log(
                "[Proxy Broker] Đã đổi proxy khi game đang chạy — "
                + (tb if tb else "auto phó bản / train tiếp tục sau khi game nối lại mạng.")
            )
            self._pf_failover_luc_truoc = fo
        px = st.get("proxy_active") or {}
        gan_luc = px.get("gan_luc")
        if (
            chay
            and health == "healthy"
            and gan_luc
            and gan_luc != self._pf_gan_luc_da_login
            and proxy_broker_ui.doc_config().get("auto_login_sau_gan", True)
        ):
            self._proxy_broker_tu_dang_nhap(px, st)
            self._pf_gan_luc_da_login = gan_luc
        self._pf_broker_chay_truoc = chay
        self._pf_health_truoc = health
        if self._proc_proxy_broker and self._proc_proxy_broker.poll() is not None:
            self._proc_proxy_broker = None

    def _proxy_broker_tu_dang_nhap(self, proxy_active, state_broker):
        """Sau khi broker gắn proxy healthy — mở game tài khoản đầu tiên trong danh sách."""
        if not state_broker.get("cho_phep_login_them", True):
            self.in_log(
                "[Proxy Broker] Đã 4 game/IP — chờ slot trước khi tự đăng nhập thêm."
            )
            return False
        ip = proxy_active.get("host", "?")
        ms = proxy_active.get("latency_ms")
        phu = f"IP {ip}"
        if ms is not None:
            phu += f", ~{ms}ms"
        cai_dat = cau_hinh.doc_tai_khoan()
        for khoa in (cau_hinh.KHOA_TK_PHO_BAN, cau_hinh.KHOA_TK_TRAIN):
            for tk in cai_dat.get(khoa, []):
                if not (tk.get("ten_dang_nhap") or "").strip():
                    continue
                if not tk.get("mat_khau"):
                    continue
                ten = tk["ten_dang_nhap"].strip()
                ly_do = f"[Proxy Broker] Proxy đã gắn ({phu}) — tự mở game đăng nhập {ten}"
                if self._khoi_dong_luong_dang_nhap(tk, cai_dat, ly_do_log=ly_do):
                    return True
        self.in_log("[Proxy Broker] Không có tài khoản (có mật khẩu) để tự đăng nhập.")
        return False

    def luu_cai_dat_dang_nhap(self):
        self.luu_tai_khoan_dang_sua()
        try:
            gia_tri = {}
            for khoa, nhan, _ in CAI_DAT_DANG_NHAP:
                chu = self.bien_dang_nhap[khoa].get().strip()
                if khoa in CAC_O_SO_DANG_NHAP:
                    gia_tri[khoa] = so_nguyen(chu, nhan)
                    if gia_tri[khoa] < 1:
                        raise ValueError(f"{nhan} phải lớn hơn 0")
                elif not chu:
                    raise ValueError(f"Chưa nhập {nhan}")
                else:
                    gia_tri[khoa] = chu
            if not os.path.isfile(os.path.join(gia_tri["thu_muc_game"], "Bin", "Game.exe")):
                raise ValueError("Thư mục game phải chứa Bin\\Game.exe")
        except ValueError as loi:
            messagebox.showerror("Cài đặt chưa đúng", str(loi))
            return
        self._sua_tai_khoan(lambda cai_dat: cai_dat.update(gia_tri))
        px_cu = dict(cau_hinh.chung().get("proxy") or {})
        px_cu["bat"] = False
        cau_hinh.dat_chung({"proxy": px_cu})
        self.tai_khoan_tam_dung.clear()
        self.in_log("Đã lưu cài đặt tự đăng nhập")

    # ---------- Tự mở game và đăng nhập ----------

    def _co_cua_so_hoac_dang_mo(self, tai_khoan):
        if self.cua_so_cua_tai_khoan(tai_khoan):
            return True
        ten = tai_khoan.get("ten_dang_nhap")
        luong = self.cac_luong_dang_nhap.get(ten)
        if luong and luong.is_alive():
            return True
        from xoay_vong import tim_hwnd_cua_tai_khoan
        return bool(tim_hwnd_cua_tai_khoan(ten))

    def cua_so_cua_tai_khoan(self, tai_khoan):
        """
        Luồng của cửa sổ game đang dùng tài khoản này, None nếu không có. So theo tên tài khoản đọc trong game;
        cửa sổ chưa đọc được tài khoản thì so tên nhân vật (trên tiêu đề cửa sổ) với nhân vật ghi trong tài khoản.
        """
        ten = tai_khoan.get("ten_dang_nhap", "").lower()
        nhan_vat = chuan_hoa(tai_khoan.get("nhan_vat") or "")
        for luong in self.cac_luong.values():
            if luong.tai_khoan and luong.tai_khoan.lower() == ten:
                return luong
        for luong in self.cac_luong.values():
            ten_cua_so = luong.ten or ten_trong_tieu_de(luong.hwnd)
            if nhan_vat and not luong.tai_khoan and ten_cua_so and chuan_hoa(ten_cua_so) == nhan_vat:
                return luong
        return None

    def hoc_nhan_vat(self, tt):
        """Tài khoản chưa ghi tên nhân vật thì ghi tên nhân vật đang chơi, lần sau bị diss sẽ tự vào lại nhân vật đó."""
        tai_khoan = tt["tai_khoan"].lower()
        if not tai_khoan or not any(ten and ten.lower() == tai_khoan and not nhan_vat
                                    for ten, nhan_vat, _, _ in self.ds_tai_khoan_dang_hien or ()):
            return

        def sua(cai_dat):
            for khoa in (cau_hinh.KHOA_TK_PHO_BAN, cau_hinh.KHOA_TK_TRAIN):
                for muc in cai_dat[khoa]:
                    if muc.get("ten_dang_nhap", "").lower() == tai_khoan and not muc.get("nhan_vat"):
                        muc["nhan_vat"] = tt["ten"]
        self._sua_tai_khoan(sua)
        self.in_log(f"Tài khoản {tai_khoan} đang chơi nhân vật {tt['ten']}, đã ghi vào tai_khoan.json "
                    "(bị diss sẽ tự đăng nhập lại nhân vật này)")

    def da_nhan_ra_moi_cua_so(self):
        """
        Cửa sổ chưa đọc được tài khoản (mới mở auto, game mới mở, đang kết nối...) có thể chính là tài khoản cần
        tìm, nên chờ; quá lâu vẫn chưa đọc được mới coi như không phải, để không đăng nhập đè (đá nhân vật đang chơi).
        """
        giay_cho = cau_hinh.chung()["giay_cho_game_khoi_dong"] + GIAY_CHO_SAU_KHI_VAO_GAME
        game_dang_dang_nhap = {luong.pid for luong in self.cac_luong_dang_nhap.values()}
        if self.luong_tao_nv and self.luong_tao_nv.is_alive():
            game_dang_dang_nhap.add(self.luong_tao_nv.pid)
        for luong in self.cac_luong.values():
            if luong.tai_khoan or luong.game.lua.pid in game_dang_dang_nhap:
                continue
            if ten_trong_tieu_de(luong.hwnd) and time.time() - luong.luc_tao < GIAY_CHO_SAU_KHI_VAO_GAME:
                return False
            try:
                if time.time() - psutil.Process(luong.game.lua.pid).create_time() < giay_cho:
                    return False
            except psutil.Error:
                pass
        return True

    def dang_giao_acc_chinh(self):
        gac = self.luong_giao_acc_chinh is not None and self.luong_giao_acc_chinh.is_alive()
        gop = self.luong_gop_acc_chinh is not None and self.luong_gop_acc_chinh.is_alive()
        return gac or gop

    def dang_tu_dang_nhap(self, pid):
        """
        Game này đang có luồng tự đăng nhập / tạo nhân vật mới / xoay vòng (lúc đăng nhập, giao dịch) điều khiển
        (gọi từ luồng của cửa sổ game).
        """
        if client_dang_dang_nhap(pid):
            return True
        if self.luong_xoay_vong and self.luong_xoay_vong.dang_dieu_khien(pid):
            return True
        if self.luong_giao_acc_chinh and self.luong_giao_acc_chinh.dang_dieu_khien(pid):
            return True
        if self.luong_gop_acc_chinh and self.luong_gop_acc_chinh.dang_dieu_khien(pid):
            return True
        if self.luong_rut_ngoc and self.luong_rut_ngoc.dang_dieu_khien(pid):
            return True
        if self.luong_dung_phieu_knb and self.luong_dung_phieu_knb.dang_dieu_khien(pid):
            return True
        if self.luong_nang_cap_vip and self.luong_nang_cap_vip.dang_dieu_khien(pid):
            return True
        if self.luong_giao_dich_ngay and self.luong_giao_dich_ngay.dang_dieu_khien(pid):
            return True
        return any(luong.pid == pid and luong.is_alive()
                   for luong in list(self.cac_luong_dang_nhap.values()) + [self.luong_tao_nv] if luong)

    def giam_sat_dang_nhap(self):
        """Mỗi 3 giây xem có nhân vật nào trong tab Tài khoản bị diss không, có thì mở game đăng nhập lại."""
        try:
            self._giam_sat_dang_nhap()
            self.loi_giam_sat = None
        except Exception as loi:
            if str(loi) != self.loi_giam_sat:
                self.loi_giam_sat = str(loi)
                self.in_log(f"Lỗi tự đăng nhập (kiểm tra tai_khoan.json):\n{traceback.format_exc()}")
        try:
            self._lich_giao_hang_ngay()
        except Exception:
            self.in_log(f"Lỗi lịch giao dịch\n{traceback.format_exc()}")
        self.root.after(3000, self.giam_sat_dang_nhap)

    def _nhan_lich(self):
        return nhan_moc_giao(getattr(self, "_moc_lich", None) or (16, 0))

    def _dung_giao_het_khung(self, hom, moc):
        """Hết khung 50 phút: dừng giao dịch cho acc chính, không giao nốt nhân vật còn lại."""
        ket = moc[0] * 60 + moc[1] + 50
        h, phut = divmod(ket, 60)
        if h >= 24:
            h -= 24
        self.in_log(f"[{nhan_moc_giao(moc)}] Hết khung {moc[0]:02d}:{moc[1]:02d}–"
                    f"{h:02d}:{phut:02d}, dừng giao dịch")
        if self.luong_giao_acc_chinh and self.luong_giao_acc_chinh.is_alive():
            self.luong_giao_acc_chinh.dung.set()
        if self.luong_giao_dich_ngay and self.luong_giao_dich_ngay.is_alive():
            self.luong_giao_dich_ngay.dung.set()
        self._xong_lich_16h(hom)

    def _xong_lich_16h(self, hom):
        moc = getattr(self, "_moc_lich", None)
        if moc:
            cau_hinh.dat_chung({khoa_moc_giao(moc): hom})
        self._moc_lich = None
        self._buoc_16h = None
        self._da_log_cho_16h = False
        self._da_dung_xv_16h = False
        self._da_log_cho_gac_16h = False

    def _bo_moc_lich(self, hom, cac_moc, ly_do):
        if not cac_moc:
            return
        cau_hinh.dat_chung({khoa_moc_giao(moc): hom for moc in cac_moc})
        for moc in cac_moc:
            self.in_log(f"[{nhan_moc_giao(moc)}] {ly_do}")

    def _bat_giao_ngay_16h(self):
        """Bấm đúng nút Giao dịch ngay. False nếu xoay vòng chưa ở đoạn đi phó bản."""
        nhan = self._nhan_lich()
        xv = self.luong_xoay_vong
        if xv and xv.is_alive():
            if not xv.giao_dich_ngay():
                return False
            self.in_log(f"[{nhan}] Bấm Giao dịch ngay — nhóm đang đi phó bản tạm dừng, giao đồ cho trưởng nhóm")
            self._buoc_16h = "cho_xv"
            return True
        if self.luong_giao_acc_chinh and self.luong_giao_acc_chinh.is_alive():
            return None
        if self.luong_gop_acc_chinh and self.luong_gop_acc_chinh.is_alive():
            return None
        if self.luong_giao_dich_ngay and self.luong_giao_dich_ngay.is_alive():
            self._buoc_16h = "cho_luong"
            return True
        self.luong_giao_dich_ngay = LuongGiaoDichNgay(list(self.cac_luong.values()), self.hang_doi)
        self.luong_giao_dich_ngay.start()
        self.in_log(f"[{nhan}] Bấm Giao dịch ngay")
        self._buoc_16h = "cho_luong"
        return True

    def _lich_giao_hang_ngay(self):
        """Theo hai mốc trong cấu hình: Giao dịch ngay, thành công thì bật Giao dịch cho acc chính. Mỗi mốc một lần."""
        bay_gio = datetime.now()
        hom = bay_gio.date().isoformat()
        chung = cau_hinh.chung()
        cac_moc = cac_gio_giao_hang_ngay(chung)
        da_chay = {moc: chung.get(khoa_moc_giao(moc)) or "" for moc in cac_moc}
        buoc = getattr(self, "_buoc_16h", None)
        moc, bo_qua = chon_moc_giao(bay_gio, da_chay, getattr(self, "_moc_lich", None), buoc, cac_moc)
        if bo_qua:
            self._bo_moc_lich(hom, bo_qua, "Đã tới mốc sau, bỏ qua mốc này")
            if getattr(self, "_moc_lich", None) in bo_qua:
                self._moc_lich = None
                self._buoc_16h = None
                self._da_log_cho_16h = False
                buoc = None
        if moc is None:
            return
        self._moc_lich = moc
        if het_khung_giao(bay_gio, moc):
            self._dung_giao_het_khung(hom, moc)
            return
        nhan = self._nhan_lich()
        if buoc is None:
            ket = self._bat_giao_ngay_16h()
            if ket is None:
                if not getattr(self, "_da_log_cho_16h", False):
                    self._da_log_cho_16h = True
                    self.in_log(f"[{nhan}] Đang gộp hoặc giao acc chính, chờ xong rồi mới Giao dịch ngay")
                return
            if not ket:
                if het_gio_cho_pho_ban(bay_gio, moc):
                    self.in_log(f"[{nhan}] Chưa bấm được Giao dịch ngay, bỏ qua hôm nay")
                    self._xong_lich_16h(hom)
                elif not getattr(self, "_da_log_cho_16h", False):
                    self._da_log_cho_16h = True
                    self.in_log(f"[{nhan}] Chờ nhóm vào phó bản để Giao dịch ngay")
            return
        if buoc == "cho_xv":
            xv = self.luong_xoay_vong
            if xv and xv.is_alive() and not xv.giao_dich_ngay_xong.is_set():
                return
            if not xv or not getattr(xv, "_giao_ngay_ok", False):
                self.in_log(f"[{nhan}] Giao dịch ngay không xong, không bật Giao dịch cho acc chính")
                self._xong_lich_16h(hom)
                return
            self._buoc_16h = "dung_xv"
        elif buoc == "cho_luong":
            lg = self.luong_giao_dich_ngay
            if lg and lg.is_alive():
                return
            if not lg or not getattr(lg, "thanh_cong", False):
                self.in_log(f"[{nhan}] Giao dịch ngay không xong, không bật Giao dịch cho acc chính")
                self._xong_lich_16h(hom)
                return
            self._buoc_16h = "dung_xv"
        if self._buoc_16h != "dung_xv":
            return
        xv = self.luong_xoay_vong
        if xv and xv.is_alive():
            if not getattr(self, "_da_dung_xv_16h", False):
                self._da_dung_xv_16h = True
                self.in_log(f"[{nhan}] Giao dịch ngay xong, dừng xoay vòng rồi bật Giao dịch cho acc chính")
                self.bat_tat_xoay_vong()
            return
        if not all(self.bien_gac[k].get().strip() for k in ("tai_khoan", "mat_khau", "nhan_vat")):
            self.in_log(f"[{nhan}] Chưa điền acc chính, không bật Giao dịch cho acc chính")
            self._xong_lich_16h(hom)
            return
        if self.bat_tat_giao_acc_chinh(tu_dong=True):
            self.in_log(f"[{nhan}] Đã bật Giao dịch cho acc chính")
            self._xong_lich_16h(hom)
        elif not getattr(self, "_da_log_cho_gac_16h", False):
            self._da_log_cho_gac_16h = True
            self.in_log(f"[{nhan}] Chưa bật được Giao dịch cho acc chính, sẽ thử lại")

    def _giam_sat_dang_nhap(self):
        cai_dat = cau_hinh.doc_tai_khoan()
        for ten, luong in list(self.cac_luong_dang_nhap.items()):
            if luong.is_alive():
                continue
            if luong.chuyen_sang_tao_nv:
                self._khoi_dong_tao_nv_sau_dang_nhap(luong, cai_dat)
            elif luong.thanh_cong:
                self.luc_vao_game[ten] = time.time()
            elif not luong.dung.is_set():
                self.tai_khoan_tam_dung.add(ten)
                self.in_log(f"Tạm dừng tự đăng nhập tài khoản {ten} (lý do ở dòng log phía trên). "
                            "Sửa xong thì bấm Thêm / Sửa, Lưu cài đặt, hoặc tắt bật lại tài khoản để thử lại.")
            del self.cac_luong_dang_nhap[ten]

        ds = [(t.get("ten_dang_nhap"), t.get("nhan_vat"), bool(t.get("bat")), khoa)
              for khoa in (cau_hinh.KHOA_TK_PHO_BAN, cau_hinh.KHOA_TK_TRAIN)
              for t in cai_dat[khoa]]
        if ds != self.ds_tai_khoan_dang_hien:
            self.nap_bang_tai_khoan(cai_dat)
        if not self.da_nhan_ra_moi_cua_so():
            return
        # Gộp đồ sắp / đang chiếm client: không mở lại acc train hay phó bản vừa đăng xuất.
        if getattr(self, "_cho_gop_sau_xv", False) or (
                self.luong_gop_acc_chinh and self.luong_gop_acc_chinh.is_alive()):
            return

        xoay_vong = self.luong_xoay_vong.cac_tai_khoan() if self.luong_xoay_vong else set()
        if self.luong_giao_acc_chinh:
            xoay_vong |= self.luong_giao_acc_chinh.cac_tai_khoan()
        if self.luong_gop_acc_chinh:
            xoay_vong |= self.luong_gop_acc_chinh.cac_tai_khoan()
        broker_chay, _ = proxy_broker_ui.broker_dang_chay(self._proc_proxy_broker)
        for tai_khoan in self._tai_khoan_tu_mo_lai_khi_diss(cai_dat):
            if (tai_khoan.get("ten_dang_nhap") or "").lower() in xoay_vong:
                continue
            if (sum(not luong.cho_nguoi_choi for luong in self.cac_luong_dang_nhap.values())
                    >= cai_dat["so_game_mo_cung_luc"]):
                break
            ten = tai_khoan.get("ten_dang_nhap")
            if (not ten or not tai_khoan.get("mat_khau")
                    or ten in self.cac_luong_dang_nhap
                    or ten in self.tai_khoan_tam_dung or self._co_cua_so_hoac_dang_mo(tai_khoan)
                    or time.time() - self.luc_vao_game.get(ten, 0) < GIAY_CHO_SAU_KHI_VAO_GAME):
                continue
            nhan_vat = f" ({tai_khoan['nhan_vat']})" if tai_khoan.get("nhan_vat") else ""
            self._khoi_dong_luong_dang_nhap(
                tai_khoan,
                cai_dat=cai_dat,
                ly_do_log=f"Tài khoản {ten}{nhan_vat} không có cửa sổ game nào, tự mở game và đăng nhập",
            )

        if broker_chay:
            for tai_khoan in self._tai_khoan_pho_ban_mat_cua_so(cai_dat):
                ten = (tai_khoan.get("ten_dang_nhap") or "").strip()
                if (ten in self.cac_luong_dang_nhap or ten in self.tai_khoan_tam_dung
                        or time.time() - self.luc_vao_game.get(ten, 0) < GIAY_CHO_SAU_KHI_VAO_GAME):
                    continue
                if sum(not luong.cho_nguoi_choi for luong in self.cac_luong_dang_nhap.values()
                       ) >= cai_dat["so_game_mo_cung_luc"]:
                    break
                nhan_vat = f" ({tai_khoan['nhan_vat']})" if tai_khoan.get("nhan_vat") else ""
                self._khoi_dong_luong_dang_nhap(
                    tai_khoan,
                    cai_dat=cai_dat,
                    ly_do_log=(
                        f"[Proxy Broker] {ten}{nhan_vat} mất cửa sổ khi đang phó bản — "
                        "tự mở game đăng nhập lại (auto PMP tiếp tục sau vào game)"
                    ),
                )

    # ---------- Log ----------

    def _tao_log(self):
        khung = ttk.Frame(self.root, padding=(6, 0, 6, 6))
        # Xếp trước khung tab: cửa sổ thấp thì khung tab co lại (lăn chuột để xem), ô log vẫn hiện đủ.
        khung.pack(side="bottom", fill="both", expand=True, before=self.so_tay)
        self.o_log = tk.Text(khung, height=10, width=70, wrap="word", state="disabled", font=("Segoe UI", 9))
        thanh_cuon = ttk.Scrollbar(khung, command=self.o_log.yview)
        self.o_log.configure(yscrollcommand=thanh_cuon.set)
        thanh_cuon.pack(side="right", fill="y")
        self.o_log.pack(side="left", fill="both", expand=True)

    def _them_dong_log_ui(self, dong):
        self.o_log.configure(state="normal")
        self.o_log.insert("end", dong)
        so_dong = int(self.o_log.index("end-1c").split(".")[0])
        if so_dong > SO_DONG_LOG_TOI_DA:
            self.o_log.delete("1.0", f"{so_dong - SO_DONG_LOG_TOI_DA}.0")
        self.o_log.see("end")
        self.o_log.configure(state="disabled")

    def in_log(self, chu):
        dong_ui = f"[{time.strftime('%H:%M:%S')}] {chu}\n"
        hom_nay = time.strftime("%Y-%m-%d")
        if hom_nay != self._nhat_ky_hom_nay:
            self._nhat_ky_hom_nay = hom_nay
            if don_nhat_ky_sang_ngay_moi(self._duong_dan_nhat_ky):
                self._them_dong_log_ui(f"[{time.strftime('%H:%M:%S')}] Đã xóa nhật ký file (sang ngày mới).\n")
        if not self._nhat_ky_file_loi:
            try:
                _cat_nhat_ky_file(self._duong_dan_nhat_ky)
                with open(self._duong_dan_nhat_ky, "a", encoding="utf-8") as f:
                    f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {chu}\n")
            except OSError as loi:
                if self._duong_dan_nhat_ky == NHAT_KY_CANH_EXE:
                    moi = _chon_duong_dan_nhat_ky()
                    if moi != NHAT_KY_CANH_EXE:
                        self._duong_dan_nhat_ky = moi
                        don_nhat_ky_sang_ngay_moi(self._duong_dan_nhat_ky)
                        try:
                            with open(self._duong_dan_nhat_ky, "a", encoding="utf-8") as f:
                                f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {chu}\n")
                            self._them_dong_log_ui(
                                f"[{time.strftime('%H:%M:%S')}] Nhật ký file chuyển sang {self._duong_dan_nhat_ky} "
                                f"(thư mục exe không ghi được — thường gặp trên máy ảo).\n")
                            self._them_dong_log_ui(dong_ui)
                            return
                        except OSError:
                            pass
                self._nhat_ky_file_loi = True
                canh_bao = (f"[{time.strftime('%H:%M:%S')}] Không ghi được nhật ký file ({loi}) — "
                            "chỉ hiện trên giao diện. Đặt AutoHoc vào ổ C: trong VM hoặc tắt chia sẻ thư mục từ host.\n")
                self._them_dong_log_ui(canh_bao)
        self._them_dong_log_ui(dong_ui)

    # ---------- Vòng cập nhật ----------

    def quet_cua_so(self):
        """Mỗi 2 giây tìm cửa sổ game mới và tạo luồng cho nó."""
        for hwnd in list(self.cac_luong):
            if win32gui.IsWindow(hwnd):
                continue
            luong = self.cac_luong.get(hwnd)
            if luong:
                luong.dung.set()
            self.xoa_cua_so(hwnd)
        try:
            for cua_so in tim_cua_so_game():
                hwnd = cua_so["hwnd"]
                if hwnd in self.cac_luong:
                    continue
                try:
                    luong = LuongNhanVat(hwnd, self.hang_doi, lambda: self.nhom_hien_tai, self.dang_tu_dang_nhap,
                                         self.dang_giao_acc_chinh, lambda: list(self.cac_luong.values()))
                except LoiLua:
                    continue
                self.cac_luong[hwnd] = luong
                self.bang.insert("", "end", iid=str(hwnd),
                                 values=(O_TAT, "", cua_so["tieu_de"].split(" - ")[0], "", "Đang kết nối..."))
                luong.start()
        except Exception:
            self.in_log(f"Lỗi khi tìm cửa sổ game:\n{traceback.format_exc()}")
        try:
            self._dong_bo_o_tich()
        except Exception:
            self.in_log(f"Lỗi khi cập nhật ô tích:\n{traceback.format_exc()}")
        self.root.after(2000, self.quet_cua_so)

    def _dong_bo_o_tich(self):
        """Cài đặt bị luồng khác đổi (vd. xoay vòng bật Tự mời nhóm / Tự động đánh) thì cho ô tích hiện theo."""
        chung = cau_hinh.chung()
        for bien, khoa in ((self.bien_moi_nhom, "bat_moi_nhom"), (self.bien_moi_nhan_vat_auto, "bat_moi_nhan_vat_auto")):
            if bien.get() != chung[khoa]:
                bien.set(chung[khoa])
        try:
            focus = self.root.focus_get()
        except KeyError:
            focus = None
        if focus is not self.chon_truong_nhom and self.bien_truong_nhom.get() != chung["truong_nhom"]:
            self.bien_truong_nhom.set(chung["truong_nhom"])
        for ve_lai in self.cac_ve_lai_ds:
            ve_lai()
        if self.ten_dang_sua is not None:
            bat = cai_dat_chien_dau(cau_hinh.cua_nhan_vat(self.ten_dang_sua))["bat"]
            if self.bien_cd["bat"].get() != bat:
                self.bien_cd["bat"].set(bat)

    def xu_ly_hang_doi(self):
        bo = _lam_sach_hang_doi(self.hang_doi)
        if bo and not getattr(self, "_da_bao_cat_hang_doi", False):
            self._da_bao_cat_hang_doi = True
            self.in_log(f"Hàng đợi giao diện quá dài — đã gom/bỏ {bo} tin cập nhật cũ (tránh tốn RAM)")
        co_tin = False
        can_ve_tai_khoan = can_ve_nhom = can_ve_xung_quanh = False
        while True:
            try:
                tin = self.hang_doi.get_nowait()
            except queue.Empty:
                break
            co_tin = True
            loai, *noi_dung = tin
            if loai == "log":
                self.in_log(noi_dung[0])
            elif loai == "cap_nhat":
                hwnd, tt = noi_dung
                self.thong_tin[hwnd] = tt
                self.loi.pop(hwnd, None)
                self.hoc_nhan_vat(tt)
            elif loai == "chua_vao_game":
                self.thong_tin.pop(noi_dung[0], None)
                self.doi_hinh_nhom.pop(noi_dung[0], None)
                self.loi.pop(noi_dung[0], None)
            elif loai == "loi":
                hwnd, chu = noi_dung
                self.loi[hwnd] = chu
            elif loai == "mat":
                self.xoa_cua_so(noi_dung[0])
            elif loai == "trang_thai_tai_khoan":
                ten, mo_ta = noi_dung
                self.trang_thai_tai_khoan[ten] = mo_ta
            elif loai == "nap_bang_tai_khoan":
                self.nap_bang_tai_khoan()
                can_ve_tai_khoan = True
            elif loai == "trang_thai_xoay_vong":
                self.nhan_xoay_vong.configure(text=noi_dung[0])
                if not (self.luong_xoay_vong and self.luong_xoay_vong.is_alive()) \
                        or noi_dung[0] in ("Xong", "Đã dừng", "Lỗi, xem log"):
                    self._cap_nhat_nut_xoay_vong(False)
            elif loai == "trang_thai_giao_acc_chinh":
                self.nhan_giao_acc_chinh.configure(text=noi_dung[0])
                if not (self.luong_giao_acc_chinh and self.luong_giao_acc_chinh.is_alive()) \
                        or noi_dung[0].startswith(("Xong", "Đã dừng", "Dừng:", "Lỗi")):
                    self.nut_giao_acc_chinh.configure(text="Bắt đầu")
                if noi_dung[0].startswith("Xong"):
                    self._lan_tu_bat_giao = 0
                    self.xoay_vong_sau_giao_acc_chinh()
                elif noi_dung[0].startswith(("Dừng:", "Lỗi")):
                    self._hen_bat_lai_sau_loi("giao")
            elif loai == "trang_thai_gop_acc_chinh":
                self.nhan_gop_acc_chinh.configure(text=noi_dung[0])
                if not (self.luong_gop_acc_chinh and self.luong_gop_acc_chinh.is_alive()) \
                        or noi_dung[0].startswith(("Xong", "Đã dừng", "Dừng:", "Lỗi")):
                    self.nut_gop_acc_chinh.configure(text="Bắt đầu")
                if noi_dung[0].startswith("Xong"):
                    self._lan_tu_bat_gop = 0
                    self.xoay_vong_sau_gop_acc_chinh()
                elif noi_dung[0].startswith(("Dừng:", "Lỗi")):
                    self._hen_bat_lai_sau_loi("gop")
            elif loai == "trang_thai_nang_cap_vip":
                self.nhan_nang_cap_vip.configure(text=noi_dung[0])
                if not self._dang_nang_cap_vip() \
                        or noi_dung[0].startswith(("Xong", "Đã dừng", "Dừng:", "Lỗi", "Thiếu mảnh")):
                    self._dat_nut_vip(None)
                if noi_dung[0].startswith("Thiếu mảnh") or noi_dung[0].startswith("Xong — xoay"):
                    self.xoay_vong_sau_nang_cap_vip()
                if noi_dung[0].startswith(("Xong", "Thiếu mảnh", "Đã dừng", "Dừng:", "Lỗi")):
                    self.nap_bang_nang_cap_vip()
            elif loai == "trang_thai_rut_ngoc":
                self.nhan_rut_ngoc.configure(text=noi_dung[0])
                if not (self.luong_rut_ngoc and self.luong_rut_ngoc.is_alive()) \
                        or noi_dung[0].startswith(("Xong", "Đã dừng", "Dừng:", "Lỗi")):
                    self.nut_rut_ngoc.configure(text="Bắt đầu")
            elif loai == "trang_thai_dung_phieu_knb":
                self.nhan_dung_phieu_knb.configure(text=noi_dung[0])
                if not (self.luong_dung_phieu_knb and self.luong_dung_phieu_knb.is_alive()) \
                        or noi_dung[0].startswith(("Xong", "Đã dừng", "Dừng:", "Lỗi")):
                    self.nut_dung_phieu_knb.configure(text="Bắt đầu")
            elif loai == "trang_thai_tao_nv":
                self.nhan_tao_nv.configure(text=noi_dung[0])
                if not (self.luong_tao_nv and self.luong_tao_nv.is_alive()) or noi_dung[0] in ("Xong", "Đã dừng"):
                    self.nut_tao_nv.configure(text="Bắt đầu")
            elif loai == "trang_thai_nang_cap":
                self.nhan_tao_nv.configure(text=noi_dung[0])
                if noi_dung[0] in ("Xong", "Đã dừng"):
                    self.nut_nang_cap_online.configure(text="Test nâng cấp NV")
            elif loai == "nhom":
                hwnd, ten, mo_ta, thanh_vien = noi_dung
                self.trang_thai_nhom[hwnd] = mo_ta
                self.doi_hinh_nhom[hwnd] = (ten, thanh_vien)
                can_ve_nhom = True
            elif loai == "xung_quanh":
                hwnd, cac_ten = noi_dung
                self.xung_quanh[hwnd] = cac_ten
                can_ve_xung_quanh = True
            elif loai == "cai_dat_doi":
                self.cap_nhat_co_map_pk(noi_dung[0])
                if self.ten_dang_sua:
                    # Luồng auto có thể đã đổi cả đội (hết lượt: tắt phó bản, bật chuyển sinh).
                    cai_dat = cau_hinh.cua_nhan_vat(self.ten_dang_sua)
                    self.hien_hom_nay(cai_dat)
                    self.bien_pmp_bat.set(cai_dat_pmp(cai_dat)["bat"])
        # Vẽ lại cả giao diện tốn thời gian (Treeview, đọc cấu hình): có tin mới thì tối đa ~2 lần/giây,
        # không có tin thì 1 lần/giây cho cột trạng thái do luồng game tự đổi.
        bay_gio = time.monotonic()
        cach = bay_gio - self._luc_ve_lai
        if cach >= GIAY_VE_LAI_TOI_DA or (co_tin and cach >= GIAY_VE_LAI_KHI_CO_TIN):
            self._luc_ve_lai = bay_gio
            try:
                self.cap_nhat_nhom()
            except OSError:
                pass
            self.ve_lai_bang()
            self.hien_khung_buff()
            cach_phu = bay_gio - self._luc_ve_lai_phu
            if cach_phu >= GIAY_VE_LAI_BANG_PHU or can_ve_tai_khoan or can_ve_nhom or can_ve_xung_quanh:
                self._luc_ve_lai_phu = bay_gio
                if can_ve_tai_khoan or cach_phu >= GIAY_VE_LAI_BANG_PHU:
                    self.ve_lai_bang_tai_khoan()
                if can_ve_nhom or cach_phu >= GIAY_VE_LAI_BANG_PHU:
                    self.ve_lai_bang_nhom()
                if can_ve_xung_quanh or cach_phu >= GIAY_VE_LAI_BANG_PHU:
                    self.ve_lai_xung_quanh()
        self._cap_nhat_snapshot_telegram()
        self.root.after(300, self.xu_ly_hang_doi)

    def _cau_nv_cho_bang(self, ten):
        cd = cau_hinh.cua_nhan_vat(ten)
        return cd["bat_auto"], cd["bat_chuyen_sinh"]

    def xoa_cua_so(self, hwnd):
        luong = self.cac_luong.pop(hwnd, None)
        self.thong_tin.pop(hwnd, None)
        self.loi.pop(hwnd, None)
        self.trang_thai_nhom.pop(hwnd, None)
        self.doi_hinh_nhom.pop(hwnd, None)
        self.xung_quanh.pop(hwnd, None)
        if self.bang.exists(str(hwnd)):
            self.bang.delete(str(hwnd))
        if luong and luong.ten:
            self.in_log(f"Cửa sổ game của {luong.ten} đã đóng")

    def ve_lai_bang(self):
        if cac_cua_so_da_an():
            duy_tri_an()
        so_bat = so_chuyen_sinh = 0
        da_an = cac_cua_so_da_an()
        tieu_de_an = "Hiện" if da_an else "Ẩn"
        if self.bang.heading("an", "text") != tieu_de_an:
            self.bang.heading("an", text=tieu_de_an)
        for hwnd, luong in self.cac_luong.items():
            dat_o_bang(self.bang, str(hwnd), "an", "ẩn" if hwnd in da_an else "")
            tt = self.thong_tin.get(hwnd)
            if luong.ten is None or tt is None:
                trang_thai = "Chưa đọc được game" if hwnd in self.loi else luong.trang_thai.get("mo_ta", "Đang kết nối...")
                dat_o_bang(self.bang, str(hwnd), "trang_thai", trang_thai)
                continue
            bat, bat_cs = self._cau_nv_cho_bang(luong.ten)
            so_bat += bat
            so_chuyen_sinh += bat and bat_cs
            trang_thai = "Chưa đọc được game" if hwnd in self.loi else " | ".join(
                chu for chu in (luong.trang_thai.get("mo_ta", ""), luong.mo_ta_chien_dau, luong.mo_ta_auto_click)
                if chu) \
                or ("Đang auto" if bat else "")
            dat_dong_bang(self.bang, str(hwnd), (O_BAT if bat else O_TAT, "ẩn" if hwnd in da_an else "",
                                                 f"{tt['ten']} ({tt['level']})", tt["tai_khoan"], trang_thai))
        self.sap_xep_bang()
        if not self.dang_doi_tat_ca:
            cac_ten = {luong.ten for luong in self.cac_luong.values() if luong.ten}
            cac_bat = [self._cau_nv_cho_bang(ten)[1] for ten in cac_ten]
            bat_het = bool(cac_bat) and all(cac_bat)
            tat_het = bool(cac_bat) and not any(cac_bat)
            if not (bat_het or tat_het):
                self.chuyen_sinh_truoc_khi_doi = {}
            for bien, gia_tri in ((self.bien_bat_chuyen_sinh_tat_ca, bat_het),
                                  (self.bien_tat_chuyen_sinh_tat_ca, tat_het)):
                if bien.get() != gia_tri:
                    bien.set(gia_tri)
            if self.ten_dang_sua in cac_ten:
                cs_nv = self._cau_nv_cho_bang(self.ten_dang_sua)[1]
                if self.bien_bat_chuyen_sinh_nv.get() != cs_nv:
                    self.bien_bat_chuyen_sinh_nv.set(cs_nv)
        self.bien_thanh_trang_thai.set(
            f"Đang theo dõi {len(self.cac_luong)} cửa sổ game - {so_bat} nhân vật bật auto, "
            f"{so_chuyen_sinh} bật chuyển sinh" + (f" - đang ẩn {len(da_an)} cửa sổ game" if da_an else ""))

    def thoat(self):
        hien_cua_so()
        if not self.dang_khoi_dong:
            self.luu_cai_dat_xoay_vong()
        if getattr(self, "bien_gop", None):
            self._luu_gop_acc_chinh()
        if getattr(self, "bien_gac", None):
            self._luu_giao_acc_chinh()
        for luong in self.cac_luong.values():
            luong.dung.set()
        for luong in self.cac_luong_dang_nhap.values():
            luong.dung.set()
        if self.luong_tao_nv:
            self.luong_tao_nv.dung.set()
        if self.luong_nang_cap_online:
            self.luong_nang_cap_online.dung.set()
        if self.luong_xoay_vong:
            self.luong_xoay_vong.luu_tien_trinh_ngay()
            self.luong_xoay_vong.dung.set()
        if self.luong_giao_acc_chinh:
            self.luong_giao_acc_chinh.dung.set()
        if self.luong_gop_acc_chinh:
            self.luong_gop_acc_chinh.dung.set()
        if self.luong_rut_ngoc:
            self.luong_rut_ngoc.dung.set()
        if self.luong_dung_phieu_knb:
            self.luong_dung_phieu_knb.dung.set()
        if self.luong_giao_dich_ngay and self.luong_giao_dich_ngay.is_alive():
            # Chờ luồng bật lại auto đã tạm tắt, kẻo cau_hinh.json lưu nhân vật ở trạng thái tắt auto.
            self.luong_giao_dich_ngay.dung.set()
            self.luong_giao_dich_ngay.join(10)
        if not self.dang_khoi_dong:
            self._gui_tat_telegram()
        self.root.destroy()


_FILE_LOI_CHET_CUNG = None


def _bat_ghi_loi_chet_cung():
    """AutoHoc chết cứng (access violation trong tk86t.dll…) không kịp ghi nhật ký: faulthandler ghi stack ra file."""
    global _FILE_LOI_CHET_CUNG
    import faulthandler
    duong = os.path.join(os.path.dirname(DUONG_DAN_NHAT_KY), "loi_chet_cung.log")
    try:
        _FILE_LOI_CHET_CUNG = open(duong, "a", encoding="utf-8")
        _FILE_LOI_CHET_CUNG.write(f"\n===== Mở AutoHoc {time.strftime('%Y-%m-%d %H:%M:%S')} =====\n")
        _FILE_LOI_CHET_CUNG.flush()
        faulthandler.enable(file=_FILE_LOI_CHET_CUNG, all_threads=True)
    except (OSError, RuntimeError):
        _FILE_LOI_CHET_CUNG = None


def main():
    _bat_ghi_loi_chet_cung()
    bat_dpi_awareness()
    root = tk.Tk()
    # Windows đang để locale hệ thống cp936 (game). Tk đọc phím Unikey qua bảng mã đó nên chữ có dấu
    # trong ô Text bị sai, tên nhân vật không khớp. utf-8 để ô nhập nhận đúng Unicode.
    root.tk.call("encoding", "system", "utf-8")
    icon = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "icon.ico")
    if os.path.exists(icon):
        root.iconbitmap(default=icon)
    if han_dung.co_han_dung():
        han_dung.dong_bo_gio_mang()
        if han_dung.giay_con_lai() <= 0:
            root.withdraw()
            messagebox.showerror("Hết hạn dùng thử", han_dung.THONG_BAO_HET_HAN)
            root.destroy()
            return
    app = UngDung(root)
    dung_runtime = threading.Event()
    threading.Thread(target=_vong_runtime, args=(app, dung_runtime), daemon=True).start()
    try:
        root.mainloop()
    finally:
        dung_runtime.set()


def _vong_runtime(app, dung_runtime):
    """Luồng nền: không gọi app.in_log (ghi ô Text Tk) — Tk gọi từ luồng phụ làm tk86t.dll access violation."""
    from gioi_han_client import vong_dong_hop_runtime
    vong_dong_hop_runtime(lambda chu: app.hang_doi.put(("log", chu)), dung_runtime.is_set)


if __name__ == "__main__":
    main()
