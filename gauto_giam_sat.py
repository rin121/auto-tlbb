"""
Giám sát GAuto TLBB: đang có N client Game.exe nhưng bảng nhân vật GAuto ít hơn N
(hoặc trống / không có tên) → tắt GAuto rồi mở lại (bản đã patch tự Đăng nhập sẽ vào lại).
"""
import os
import subprocess
import time

import psutil
import win32gui
import win32process

import cau_hinh
import gauto_ac_tac
from cua_so_game import tim_cua_so_game

GIAY_KIEM_TRA = 10
# Hai lần kiểm tra liên tiếp đều thiếu mới restart — tránh GAuto đang nạp lại bảng.
SO_LAN_THIEU_LIEN_TIEP = 2
# Sau khi mở lại, chờ GAuto login + gắn client rồi mới soi tiếp.
GIAY_CHO_SAU_KHOI_DONG = 60


def dem_client_game():
    """Số tiến trình Game.exe có cửa sổ (kể cả đang ẩn)."""
    return len({c["pid"] for c in tim_cua_so_game()})


def dem_nhan_vat_gauto(hwnd):
    """Số dòng bảng nhân vật GAuto có tên (MSAA). Không thấy bảng → None (đang login / chưa sẵn sàng)."""
    if not hwnd or not win32gui.IsWindow(hwnd):
        return None
    if not gauto_ac_tac._bang_nhan_vat(hwnd, bat_buoc=False):
        return None
    try:
        return len(gauto_ac_tac.danh_sach_nhan_vat(hwnd))
    except gauto_ac_tac.LoiGautoAcTac:
        return None
    except OSError:
        return None


def thieu_nhan_vat(so_client, so_nv_gauto):
    """True khi có client game mà GAuto nhận ít hơn (kèm tên)."""
    if so_client <= 0 or so_nv_gauto is None:
        return False
    return so_nv_gauto < so_client


def duong_exe_gauto(hwnd=None):
    """Đường dẫn .exe để mở lại: cấu hình Ác Tặc, không có thì lấy từ process cửa sổ GAuto."""
    cau = (cau_hinh.duong_dan_gauto() or "").strip()
    if cau:
        try:
            return gauto_ac_tac._chuan_hoa_duong_dan(cau)
        except gauto_ac_tac.LoiGautoAcTac:
            pass
    if hwnd:
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            exe = gauto_ac_tac._exe_cua_pid(pid)
            if exe and os.path.isfile(exe):
                return exe
        except (OSError, win32gui.error):
            pass
    return ""


def tim_hwnd_gauto():
    """Cửa sổ GAuto đang mở (ưu tiên đúng đường cấu hình)."""
    duong = (cau_hinh.duong_dan_gauto() or "").strip() or "GAuto_2025.exe"
    try:
        return gauto_ac_tac.tim_cua_so_quan_ly(duong)
    except gauto_ac_tac.LoiGautoAcTac:
        return None


def tat_gauto(hwnd):
    """Tắt process GAuto của cửa sổ. Trả về True nếu đã gửi lệnh tắt."""
    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
    except (OSError, win32gui.error):
        return False
    try:
        proc = psutil.Process(pid)
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return False
    try:
        proc.terminate()
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return False
    try:
        proc.wait(timeout=8)
    except psutil.TimeoutExpired:
        try:
            proc.kill()
            proc.wait(timeout=5)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.TimeoutExpired):
            pass
    return True


def mo_gauto(duong_exe):
    if not duong_exe or not os.path.isfile(duong_exe):
        raise gauto_ac_tac.LoiGautoAcTac(f"không mở được GAuto: {duong_exe or '(trống)'}")
    subprocess.Popen(
        [duong_exe],
        cwd=os.path.dirname(duong_exe) or None,
        creationflags=0,
    )


def khoi_dong_lai_gauto(hwnd, in_log=None):
    """Tắt rồi mở lại GAuto. Trả về đường exe đã mở."""
    duong = duong_exe_gauto(hwnd)
    if not duong:
        raise gauto_ac_tac.LoiGautoAcTac("không biết đường dẫn GAuto để mở lại — đặt ô «Đường dẫn GAuto» ở Ác Tặc")
    so_client = dem_client_game()
    so_nv = dem_nhan_vat_gauto(hwnd)
    if in_log:
        in_log(f"[GAuto] Client game={so_client}, GAuto nhận={so_nv if so_nv is not None else '?'} "
               f"— tắt và mở lại {duong}")
    tat_gauto(hwnd)
    time.sleep(1.5)
    mo_gauto(duong)
    if in_log:
        in_log("[GAuto] Đã mở lại — chờ tự Đăng nhập và gắn lại nhân vật")
    return duong


def kiem_tra_va_khoi_dong_neu_can(trang_thai, in_log=None):
    """
    Một nhịp giám sát. trang_thai dict giữ: so_lan_thieu, luc_cho_toi.
    Trả về True nếu vừa khởi động lại GAuto.
    """
    bay_gio = time.time()
    if bay_gio < float(trang_thai.get("luc_cho_toi") or 0):
        return False
    hwnd = tim_hwnd_gauto()
    if not hwnd:
        trang_thai["so_lan_thieu"] = 0
        return False
    so_client = dem_client_game()
    so_nv = dem_nhan_vat_gauto(hwnd)
    if not thieu_nhan_vat(so_client, so_nv):
        trang_thai["so_lan_thieu"] = 0
        return False
    trang_thai["so_lan_thieu"] = int(trang_thai.get("so_lan_thieu") or 0) + 1
    if trang_thai["so_lan_thieu"] < SO_LAN_THIEU_LIEN_TIEP:
        return False
    try:
        khoi_dong_lai_gauto(hwnd, in_log=in_log)
    except gauto_ac_tac.LoiGautoAcTac as loi:
        if in_log:
            in_log(f"[GAuto] Không khởi động lại được: {loi}")
        trang_thai["so_lan_thieu"] = 0
        trang_thai["luc_cho_toi"] = bay_gio + GIAY_KIEM_TRA
        return False
    except OSError as loi:
        if in_log:
            in_log(f"[GAuto] Lỗi tắt/mở lại: {loi}")
        trang_thai["so_lan_thieu"] = 0
        trang_thai["luc_cho_toi"] = bay_gio + GIAY_KIEM_TRA
        return False
    trang_thai["so_lan_thieu"] = 0
    trang_thai["luc_cho_toi"] = bay_gio + GIAY_CHO_SAU_KHOI_DONG
    return True


def vong_giam_sat_gauto(in_log, nen_dung=None):
    """Luồng nền: định kỳ so client game ↔ bảng GAuto. nen_dung không đụng Tk."""
    trang = {"so_lan_thieu": 0, "luc_cho_toi": 0.0}
    while True:
        if nen_dung is not None:
            try:
                if nen_dung():
                    return
            except Exception:
                nen_dung = None
        try:
            kiem_tra_va_khoi_dong_neu_can(trang, in_log=in_log)
        except Exception:
            pass
        time.sleep(GIAY_KIEM_TRA)
