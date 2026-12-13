"""
Client TLBB Nhật Kiếm 1.00.135: login qua cầu Launch.exe --background (127.0.0.131:27381).
AutoHoc gọi trước khi mở Game.exe và khi khởi động cùng Windows.
"""
import os
import socket
import subprocess
import time

import psutil

import cau_hinh

PHIEN_BAN_CAU = "1.00.135"
DIA_CHI_CAU = "127.0.0.131"
CONG_LOGIN_CAU = 27381
_CRA_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _doc_version(thu_muc):
    duong = os.path.join(thu_muc, "(version)")
    if not os.path.isfile(duong):
        return ""
    try:
        with open(duong, encoding="ascii", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


def _loginserver_dung_cau(thu_muc):
    duong = os.path.join(thu_muc, "Patch", "LoginServer.txt")
    if not os.path.isfile(duong):
        return False
    try:
        with open(duong, encoding="utf-8", errors="replace") as f:
            noi = f.read()
    except OSError:
        return False
    return f"{DIA_CHI_CAU}:{CONG_LOGIN_CAU}" in noi


def can_cau_135(thu_muc_game):
    thu_muc = cau_hinh.chuan_hoa_thu_muc_game(thu_muc_game or "")
    if not thu_muc:
        return False
    if _doc_version(thu_muc) != PHIEN_BAN_CAU:
        return False
    if not _loginserver_dung_cau(thu_muc):
        return False
    return os.path.isfile(os.path.join(thu_muc, "Launch.exe"))


def cong_cau_dang_nghe():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.settimeout(0.4)
        sock.connect((DIA_CHI_CAU, CONG_LOGIN_CAU))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def _thu_muc_launch_background(thu_muc_game):
    """Thư mục game của Launch.exe --background đang chạy, hoặc None."""
    muc_tieu = os.path.normcase(os.path.normpath(cau_hinh.chuan_hoa_thu_muc_game(thu_muc_game or "")))
    for proc in psutil.process_iter(["name", "exe", "cmdline"]):
        try:
            if (proc.info.get("name") or "").lower() != "launch.exe":
                continue
            cmd = proc.info.get("cmdline") or []
            if "--background" not in cmd:
                continue
            exe = proc.info.get("exe") or ""
            if not exe:
                continue
            thu_muc = os.path.normcase(os.path.normpath(os.path.dirname(exe)))
            if muc_tieu and thu_muc == muc_tieu:
                return thu_muc
            if not muc_tieu:
                return thu_muc
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return None


def dam_bao_cau_135(thu_muc_game, in_log=None, giay_cho=12):
    """
    Bật Launch.exe --background nếu client 135 + LoginServer 127.0.0.131:27381.
    Không chặn nếu không cần cầu (bản cũ / IP thật trong patch).
    """
    thu_muc = cau_hinh.chuan_hoa_thu_muc_game(thu_muc_game or "")
    if not can_cau_135(thu_muc):
        return False
    launch = os.path.join(thu_muc, "Launch.exe")
    if cong_cau_dang_nghe() and _thu_muc_launch_background(thu_muc):
        return True
    if cong_cau_dang_nghe():
        khac = _thu_muc_launch_background("")
        goi_y = f" ({khac})" if khac else ""
        from dang_nhap import LoiDangNhap

        raise LoiDangNhap(
            f"Cổng {DIA_CHI_CAU}:{CONG_LOGIN_CAU} đang bị Launch folder khác giữ{goi_y}. "
            f"Tắt hết Launch.exe rồi thử lại."
        )
    if in_log:
        in_log(f"Đang bật cầu login 135 (Launch.exe --background): {thu_muc}")
    subprocess.Popen(
        [launch, "--background"],
        cwd=thu_muc,
        creationflags=_CRA_NO_WINDOW,
    )
    het = time.time() + giay_cho
    while time.time() < het:
        if cong_cau_dang_nghe() and _thu_muc_launch_background(thu_muc):
            if in_log:
                in_log("Cầu login 135 đã sẵn sàng.")
            return True
        time.sleep(0.25)
    from dang_nhap import LoiDangNhap

    raise LoiDangNhap(
        f"Không mở được cầu {DIA_CHI_CAU}:{CONG_LOGIN_CAU} sau {giay_cho}s. "
        f"Chạy thử Launch.exe trong thư mục game hoặc xem log "
        f"%LocalAppData%\\NhatKiem\\NhatKiemInstall135R2\\bridge-*.log"
    )