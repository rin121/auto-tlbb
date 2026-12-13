"""
XOAY VÒNG PHÓ BẢN: các tài khoản đang tích "Bật" ở tab Tài khoản, cứ SO_TAI_KHOAN_MOT_NHOM tài khoản liền nhau
là một nhóm (tài khoản đầu là trưởng nhóm). Mỗi nhóm chạy so_round round; round r dùng nhân vật thứ r theo quy tắc
tên (caychay10 -> caychay10, caychay100, caychay1000).

Một round:
    0. Tài khoản chưa có nhân vật của round thì tạo + nhận đồ tân thủ ngay trong game của nó (cả nhóm cùng lúc).
    1. Đăng nhập cả nhóm vào nhân vật của round (game đang mở thì về chọn máy chủ rồi vào nhân vật mới). Server chỉ
       cho 4 tài khoản online cùng lúc nên game ngoài nhóm bị tắt trước.
    2. Chụp túi đồ, máu dưới 50% thì hồi ở NPC Trị Liệu (Đại Lý), bật tự mời nhóm (trưởng nhóm = nhân vật của tài khoản đầu), chờ cả đội vào nhóm.
    3. Bật Auto + Phó bản cho cả đội; luồng của từng cửa sổ game (LuongNhanVat) tự đi PMP rồi Sát Tinh.
    4. Chờ trưởng nhóm xong (test: 1 lượt PMP; chỉ Sát Tinh: tới khi NPC báo hết lượt Sát Tinh;
       đủ PMP+ST: hết lượt PMP và Sát Tinh trong ngày trên nhân vật round đó).
    5. Tắt auto, cả đội về Đại Lý (ô về thành), đội viên giao dịch đồ mới nhặt cho trưởng nhóm.
Lúc đăng nhập / chụp túi / về thành / giao dịch, các game của nhóm do luồng này điều khiển (dang_dieu_khien),
LuongNhanVat không chen vào. Cửa sổ game giữ qua các round và dùng lại cho nhóm sau; hết danh sách thì tắt game.
Chạy lại ngày mới: qua 0h thì làm mới danh sách tài khoản và chạy lại từ nhóm 1 (bộ đếm phó bản tự về 0 khi sang
ngày); nhóm đang ở trong phó bản lúc 0h thì đi nốt vòng đó (không vào vòng mới), ra khỏi phó bản mới quay lại.
Hết danh sách trong ngày thì chờ qua 0h rồi đi lại.
"""
import math
import re
import threading
import time
import traceback
from datetime import date, datetime

import win32gui
import win32process

import bao_cao_giao_dich
import boss
import cau_hinh
import so_tui_do
from auto_chuyen_sinh import chuan_hoa
from cua_so_game import tim_cua_so_game, tim_hwnd_chinh_game_pid
from chien_dau import KY_NANG_VE_THANH, ma_dung_ky_nang_theo_dinh_nghia
from dang_nhap import (LoiDangNhap, LoiSaiRuleNhanVat, LuongDangNhap, _gan_pid_dang_nhap, cho_cua_so, co_nhan_vat,
                       con_chay, ds_ten_nhan_vat, giu_client, man_hinh_hien_tai, mo_game, tai_khoan_cua_pid, tat_game,
                       trong_cua_so, thoat_ve_chon_may_chu)
from game_api import Game
from giao_dich import (GIAY_GUI_LAI_VI_TRI, KHOANG_CACH_GIAO_DICH, GiaoDich, LoiGiaoDich, anh_tui_goc, doc_tui,
                       o_do_moi)
from giao_dich_ngay import bat_lai_auto, tam_dung_auto
from lua_game import LoiLua
from moi_nhom import doc_nhom
from nhan_vat_moi import (LuongTaoNhanVat, NhanDoTanThu, cac_ten_nhan_vat, da_san_sang_round_trong_game, da_xong,
                          san_sang_di_pho_ban, ten_sai_rule, ten_thuc)
from pho_ban_pmp import (GIAY_MOT_VONG, MA_DANG_THEO_DOI, MA_THEO_DOI, MAP_DAI_LY, MAP_LAC_DUONG, PhoBanPMP, cai_dat_pmp,
                         chuan_bi_ve_thanh, dang_chay_vong, dat_chan_vong_moi, dat_phien_xoay_vong, dong_y_theo_doi_popup,
                         hom_nay, la_dai_ly, la_dia_phu, la_lac_duong, la_map_trong_pho_ban, roi_dia_phu,
                         xoa_lich_su_pho_ban_hom_nay)
from su_kien_ac_tac import (MO_TA as MO_TA_AC_TAC, NPC_DI_CHUYEN, XY_DI_CHUYEN_DAI_LY, ac_tac_dang_bat,
                            cai_dat_ac_tac, khung_hien_tai, mo_ta_khung, nguoi_nhan_khung)

SO_TAI_KHOAN_MOT_NHOM = 4  # mặc định; số thật lấy từ cau_hinh.chung()["so_nguoi_mot_nhom"]
SO_NGUOI_MOT_NHOM_TOI_DA = 6
# Nhân vật user bấm tắt ô Auto (tab chính): xoay vòng không bật lại đến khi user bật Auto lại.
NV_USER_TAT_AUTO = set()


def dat_nv_user_tat_auto(ten, tat=True):
    k = chuan_hoa(ten)
    if not k:
        return
    if tat:
        NV_USER_TAT_AUTO.add(k)
    else:
        NV_USER_TAT_AUTO.discard(k)


def xoa_danh_dau_user_tat_auto():
    NV_USER_TAT_AUTO.clear()
# Gộp đồ cần ~2 client riêng: chỉ cho chạy song song XV khi mỗi nhóm ≤ số này (4+2 ≈ giới hạn server).
SO_NGUOI_CHO_PHEP_GOP_SONG_SONG = 4
SO_ROUND_TOI_DA = 3
# Luồng XV đang chạy — để gộp đồ biết hwnd nhóm cần giữ (không circular import giao_dien).
_luong_xv_hien_tai = None
SO_LAN_XEP_LAI_DANG_NHAP = 2
GIAY_CHO_VAO_NHOM = 5
GIAY_CHO_VE_DAI_LY = 20
GIAY_GIUA_HAI_LAN_VE_THANH = 15
GIAY_TAP_TRUNG = 5
# Tên map đổi sang Đại Lý trước khi nhân vật load xong: giao dịch ngay thì chưa thấy nhau trong danh sách quanh mình.
GIAY_CHO_LOAD_TRUOC_GIAO_DICH = 6
# Bấm "Giao dịch ngay" giữa phó bản: chờ luồng auto của nhân vật thoát vòng PMP / đánh trước khi gọi đội tới giao dịch.
GIAY_CHO_DUNG_AUTO_TRUOC_GIAO_DICH = 3
GIAY_CHO_RA_LAC_DUONG = 15
SO_LAN_THU_GIAO_DICH = 3
GIAY_GIUA_HAI_LAN_GIAO_DICH = 4
GIAY_KIEM_TRA = 3
# thong_tin() rỗng khi load map (VM chậm) — không coi là diss ngay nếu cửa sổ game còn.
GIAY_TV_CHO_THONG_TIN = 18


def tv_con_trong_game(tv, co_thong_tin, bay_gio):
    """Còn client / cửa sổ: thong_tin() có thể trống vài giây khi load (máy ảo chậm)."""
    if co_thong_tin:
        tv.xv_luc_thong_tin_fail = None
        return True
    if tv.hwnd and win32gui.IsWindow(tv.hwnd):
        luc = getattr(tv, "xv_luc_thong_tin_fail", None)
        if luc is None:
            tv.xv_luc_thong_tin_fail = bay_gio
            return True
        if bay_gio - luc < GIAY_TV_CHO_THONG_TIN:
            return True
    tv.xv_luc_thong_tin_fail = None
    return False


# Server reset lượt phó bản lúc 0h; chờ thêm chút phòng giờ máy lệch với server.
GIAY_CHO_SAU_NUA_DEM = 60
# Giao dịch lỗi / bị cắt khung giờ mà không còn xoay vòng: đứng yên chừng này thì bỏ giao, bật xoay vòng.
GIAY_DUNG_YEN_BAT_XOAY = 10 * 60
KHOA_CHUNG_NHOM = ("bat_moi_nhom", "truong_nhom", "bat_moi_nhan_vat_auto", "danh_sach_moi")


class _Dung(Exception):
    pass


def _so_tien_do_trang_thai(chu):
    """'3/9: tên' → 3. Trạng thái không phải tiến độ nhân vật → None."""
    dau = (chu or "").split(":", 1)[0].strip()
    if "/" not in dau:
        return None
    so = dau.split("/", 1)[0]
    if not so.isdigit():
        return None
    return int(so)


def cap_nhat_moc_loi_giao(luc_loi, moc, chu, bay_gio):
    """Giữ lúc bắt đầu chuỗi lỗi giao dịch.

    Sang nhân vật sau hoặc «Xong» thì xóa (đang có tiến triển).
    Lỗi rồi chạy lại đúng nhân vật đang kẹt thì giữ mốc — đủ 10 phút sẽ bỏ giao, xoay vòng.
    """
    chu = chu or ""
    if chu.startswith("Xong"):
        return None, None
    so = _so_tien_do_trang_thai(chu)
    if so is not None:
        if luc_loi is not None and (moc is None or so <= moc):
            return luc_loi, so if moc is None else moc
        if moc is None or so > moc:
            return None, so
        return luc_loi, moc
    if chu.startswith(("Dừng:", "Lỗi")):
        if luc_loi is None:
            return bay_gio, moc
        return luc_loi, moc
    return luc_loi, moc


def nen_bat_xoay_sau_dung_yen(giay_im, *, bat_tuy_chon, co_tai_khoan, dang_ban, nguoi_dung_xv, tung_co_viec,
                              nguong=GIAY_DUNG_YEN_BAT_XOAY):
    """Không còn giao dịch và không còn xoay vòng đủ lâu thì tự bật xoay vòng."""
    if dang_ban or nguoi_dung_xv or not bat_tuy_chon or not tung_co_viec or not co_tai_khoan:
        return False
    return giay_im >= nguong


def nen_bo_giao_vi_ket(giay, *, dang_giao, dang_xv, bat_tuy_chon, co_tai_khoan, nguoi_dung_xv,
                       nguong=GIAY_DUNG_YEN_BAT_XOAY):
    """Giao/gộp đang kẹt (lỗi lặp hoặc không log) trong khi xoay vòng không chạy."""
    if dang_xv or not dang_giao or nguoi_dung_xv or not bat_tuy_chon or not co_tai_khoan:
        return False
    return giay >= nguong


def khoa_sap_xep_tai_khoan(ten):
    """caychay9 < caychay10 < caychay24: so phần chữ rồi tới phần số."""
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", ten.lower())]


def cac_tai_khoan_dang_tich():
    ds = [tk for tk in cau_hinh.tai_khoan_pho_ban()
          if tk.get("bat") and tk.get("ten_dang_nhap") and tk.get("mat_khau")]
    return sorted(ds, key=lambda tk: khoa_sap_xep_tai_khoan(tk["ten_dang_nhap"]))


def bo_tich_tai_khoan(ten_dang_nhap):
    cai_dat = cau_hinh.doc_tai_khoan()
    for tk in cai_dat[cau_hinh.KHOA_TK_PHO_BAN]:
        if (tk.get("ten_dang_nhap") or "").lower() == ten_dang_nhap.lower():
            tk["bat"] = False
    cau_hinh.luu_tai_khoan(cai_dat)


def so_nguoi_mot_nhom():
    try:
        n = int(cau_hinh.chung().get("so_nguoi_mot_nhom", SO_TAI_KHOAN_MOT_NHOM))
    except (TypeError, ValueError):
        n = SO_TAI_KHOAN_MOT_NHOM
    return max(1, min(SO_NGUOI_MOT_NHOM_TOI_DA, n))


def co_the_gop_song_song_xv(so_nguoi=None):
    """True khi cấu hình số người/nhóm cho phép Gộp đồ chạy song song với xoay vòng."""
    n = so_nguoi_mot_nhom() if so_nguoi is None else so_nguoi
    try:
        n = int(n)
    except (TypeError, ValueError):
        n = SO_TAI_KHOAN_MOT_NHOM
    return 1 <= n <= SO_NGUOI_CHO_PHEP_GOP_SONG_SONG


def chia_nhom(ds):
    n = so_nguoi_mot_nhom()
    return [ds[i:i + n] for i in range(0, len(ds), n)]


def luong_xoay_vong_dang_chay():
    luong = _luong_xv_hien_tai
    return luong if luong is not None and luong.is_alive() else None


def hwnd_cua_nhom_xoay_vong():
    """hwnd client thuộc nhóm XV đang chạy — gộp đồ không được đăng xuất / chiếm."""
    luong = luong_xoay_vong_dang_chay()
    if luong is None:
        return set()
    giu = {h for h in (luong.cac_hwnd or []) if h}
    for tv in (luong.thanh_vien_dang_pb or []):
        if getattr(tv, "hwnd", None):
            giu.add(tv.hwnd)
    pids = set(luong.pid_dieu_khien or ())
    for con in list(luong.cac_luong_con or []):
        if getattr(con, "pid", None):
            pids.add(con.pid)
    if pids:
        for cua_so in tim_cua_so_game():
            if cua_so["pid"] in pids:
                giu.add(cua_so["hwnd"])
    return giu


def hwnd_gop_dang_chay():
    """Cửa sổ gộp đang chạy — không logout, không lấy làm client xoay vòng."""
    try:
        from gop_acc_chinh import hwnd_giu_khi_gop, luong_gop_dang_chay
        if luong_gop_dang_chay() is None:
            return set()
        return set(hwnd_giu_khi_gop())
    except Exception:
        return set()


def hwnd_giu_khi_xoay_vong():
    """Cửa sổ train / acc chính / gộp đồ — không tính là nhóm phó bản đang online."""
    from giao_acc_chinh import cai_dat as cd_giao_acc_chinh
    giu = set()
    tk_chinh = (cd_giao_acc_chinh().get("tai_khoan") or "").strip()
    if tk_chinh:
        hwnd = tim_hwnd_cua_tai_khoan(tk_chinh)
        if hwnd:
            giu.add(hwnd)
    for tk in cau_hinh.tai_khoan_train():
        ten = (tk.get("ten_dang_nhap") or "").strip()
        if not ten:
            continue
        hwnd = tim_hwnd_cua_tai_khoan(ten)
        if hwnd:
            giu.add(hwnd)
    try:
        from gop_acc_chinh import hwnd_giu_khi_gop
        giu |= hwnd_giu_khi_gop()
    except Exception:
        pass
    return giu


def tat_game_khac(giu_hwnd, in_log):
    """Tắt mọi game không nằm trong giu_hwnd (+ acc train / acc chính)."""
    giu = {h for h in giu_hwnd if h} | hwnd_giu_khi_xoay_vong()
    for cua_so in tim_cua_so_game():
        if cua_so["hwnd"] in giu:
            continue
        in_log(f"Tắt game ngoài nhóm: {cua_so['tieu_de'].split(' - ')[0]} (pid {cua_so['pid']})")
        tat_game(cua_so["pid"])


def game_ranh(giu_hwnd):
    """Mọi cửa sổ chưa gán cho nhóm (trừ gộp đang chạy): logout rồi đăng nhập acc xoay vòng."""
    giu = {h for h in giu_hwnd if h} | hwnd_gop_dang_chay()
    return [c["hwnd"] for c in tim_cua_so_game() if c["hwnd"] not in giu]


def thoat_game_khac(giu_hwnd, in_log, nen_dung=None):
    """
    Server giới hạn số tài khoản online cùng lúc: nhân vật không thuộc nhóm xoay vòng thì về chọn máy chủ
    (giữ client để đăng nhập acc trong nhóm, khỏi mở game mới). Gộp đang chạy thì không đụng. Không về được thì mới tắt.
    """
    giu = {h for h in giu_hwnd if h} | hwnd_gop_dang_chay()
    for cua_so in tim_cua_so_game():
        if cua_so["hwnd"] in giu:
            continue
        # Tiêu đề còn «Thien Long Bat Bo» là client đang đăng nhập / chọn máy chủ, chưa gắn tên nhân vật.
        if ten_trong_tieu_de(cua_so["hwnd"]) is None:
            continue
        try:
            game = Game(cua_so["hwnd"])
            dang_choi = bool(game.thong_tin()) or man_hinh_hien_tai(game.lua) == "vao_game"
        except (LoiLua, OSError):
            continue
        if not dang_choi:
            continue
        in_log(f"Game ngoài nhóm: {cua_so['tieu_de'].split(' - ')[0]} về chọn máy chủ (giữ client)")
        thoat_ve_chon_may_chu(cua_so["pid"], in_log, nen_dung)


def ten_round(tk, r):
    """Nhân vật chơi round r của tài khoản tk (tên theo quy tắc, hoặc tên đã tạo thay khi trùng tên)."""
    return ten_thuc(tk, cac_ten_nhan_vat(tk, SO_ROUND_TOI_DA)[r])


def tai_khoan_trung_ten_nv_khac(tk, ds, so_round=SO_ROUND_TOI_DA):
    """
    Tên đăng nhập của tk trùng tên nhân vật (quy tắc) của tài khoản khác — ví dụ acc bacmori22 trùng NV
    round 2 của bacmori2 (caychay10 -> caychay100). Trả về (ten_tk_goc, round) hoặc (None, None).
    """
    ten = (tk.get("ten_dang_nhap") if isinstance(tk, dict) else str(tk or "")).strip()
    if not ten:
        return None, None
    khoa, ten_tk = ten.lower(), chuan_hoa(ten)
    for other in ds:
        ot = (other.get("ten_dang_nhap") or "")
        if not ot or ot.lower() == khoa:
            continue
        for r in range(so_round):
            if chuan_hoa(ten_round(ot, r)) == ten_tk:
                return ot, r
    return None, None


def _hang_cho_mac_dinh(ds, so_round):
    return [list(ds) for _ in range(so_round)]


def _hang_cho_thanh_chuoi(hang_cho):
    return [[tk["ten_dang_nhap"] for tk in hang] for hang in hang_cho]


def _map_tk_theo_ten(ds):
    return {(tk["ten_dang_nhap"] or "").lower(): tk for tk in ds}


def _hang_cho_tu_chuoi(ds, chuoi_hang_cho, so_round):
    ds_map = _map_tk_theo_ten(ds)
    hang_cho = []
    for r in range(so_round):
        hang = []
        for ten in (chuoi_hang_cho[r] if r < len(chuoi_hang_cho) else []):
            tk = ds_map.get((ten or "").lower())
            if tk and tk not in hang:
                hang.append(tk)
        hang_cho.append(hang)
    return hang_cho


def _khoa_xv_tien_trinh(che_do_test, chi_sat_tinh, so_round):
    return [date.today().isoformat(), bool(che_do_test), bool(chi_sat_tinh), int(so_round)]


def xoa_xv_tien_trinh():
    """Xóa tiến trình xoay vòng đã lưu (chạy lại từ nhóm 1 / làm mới danh sách)."""
    if cau_hinh.chung().get("xv_tien_trinh"):
        cau_hinh.dat_chung({"xv_tien_trinh": {}})


def doc_xv_tien_trinh(ds, che_do_test, chi_sat_tinh, so_round):
    """Đọc hàng chờ và số nhóm đã đi nếu cùng ngày và cùng chế độ."""
    tt = cau_hinh.chung().get("xv_tien_trinh") or {}
    if not tt:
        return None
    if tt.get("khoa") != _khoa_xv_tien_trinh(che_do_test, chi_sat_tinh, so_round):
        return None
    hang_cho = _hang_cho_tu_chuoi(ds, tt.get("hang_cho") or [], so_round)
    if not any(hang_cho):
        return None
    dang_round = tt.get("dang_round")
    r_dang = None
    if dang_round is not None:
        _hoan_tac_dang_round(hang_cho, dang_round, _map_tk_theo_ten(ds))
        try:
            r_dang = int(dang_round["r"])
        except (KeyError, TypeError, ValueError):
            r_dang = None
    return {"so_nhom": int(tt.get("so_nhom") or 0), "hang_cho": hang_cho, "r_dang": r_dang,
            "dang_round": dang_round, "thu_lai": dict(tt.get("thu_lai") or {})}


def chon_round_online(ds, ten_online, so_round, da_xong=None, ten_cua=None):
    """
    Bấm Bắt đầu lại khi nhóm vẫn trong game: (r, [tài khoản]) của round có nhiều nhân vật đang online và chưa hết
    lượt hôm nay nhất (bằng nhau thì round cao hơn). Mỗi tài khoản chỉ tính một round — round cao nhất mà tên nhân
    vật khớp cửa sổ đang mở (tránh cosato11 vừa là round 1 vừa trùng tên round 2). Không có thì (None, []).
    """
    da_xong = da_xong or da_xong_hom_nay
    ten_cua = ten_cua or ten_round
    khoa = {chuan_hoa(t) for t in ten_online if t}
    theo_r = {}
    for tk in ds:
        ten_dang = tk["ten_dang_nhap"]
        r_tk = None
        for r in range(so_round):
            ten = ten_cua(ten_dang, r)
            if chuan_hoa(ten) in khoa and not da_xong(ten):
                r_tk = r
        if r_tk is not None:
            theo_r.setdefault(r_tk, []).append(tk)
    if not theo_r:
        return None, []
    r = max(theo_r, key=lambda r: (len(theo_r[r]), r))
    return r, theo_r[r]


def dua_len_dau_hang(hang, cac_tk):
    """Đưa cac_tk lên đầu hàng chờ (giữ thứ tự cac_tk); chưa có trong hàng thì thêm vào."""
    for tk in reversed(cac_tk):
        if tk in hang:
            hang.remove(tk)
        hang.insert(0, tk)


def _hoan_tac_dang_round(hang_cho, dang_round, ds_map):
    """Round dở khi dừng/tắt app: đưa acc đã pop về đầu hàng chờ round đó."""
    if not dang_round:
        return
    try:
        r = int(dang_round["r"])
    except (KeyError, TypeError, ValueError):
        return
    if r < 0 or r >= len(hang_cho):
        return
    for ten in reversed(dang_round.get("thanh_vien") or []):
        tk = ds_map.get((ten or "").lower())
        if tk and tk not in hang_cho[r]:
            hang_cho[r].insert(0, tk)


def bo_sung_hang_cho(hang_cho, ds, so_round, sai_rule, thu_lai, da_xong_fn=None):
    """
    Tài khoản đang tích Bật mà nhân vật round chưa hết lượt hôm nay và chưa nằm trong hàng chờ thì thêm vào cuối.
    Nhờ đó hết một nhóm là đi nhóm kế, không dừng khi tiến trình lưu bị thiếu acc.
    """
    da_xong_fn = da_xong_fn or da_xong_hom_nay
    them = []
    for tk in ds:
        ten = (tk.get("ten_dang_nhap") or "").lower()
        if not ten or ten in sai_rule:
            continue
        for r in range(min(so_round, len(hang_cho))):
            if thu_lai.get(f"{ten}|{r}", 0) >= SO_LAN_XEP_LAI_DANG_NHAP:
                continue
            nv = ten_round(tk["ten_dang_nhap"], r)
            if da_xong_fn(nv):
                continue
            if any((x.get("ten_dang_nhap") or "").lower() == ten for x in hang_cho[r]):
                continue
            hang_cho[r].append(tk)
            them.append(nv)
    return them


def bo_tk_nhom_lien_ke_tab(ds, tk_on, r, n_mot_nhom, da_xong=None):
    """
    Một nhóm = N acc liền nhau trong tab (thứ tự tăng dần). Bổ sung acc còn thiếu trong cùng khối
    với tk_on (vd. cosato10+cosato12 → cosato13, không cosato1).
    """
    da_xong = da_xong or da_xong_hom_nay
    if not tk_on or len(tk_on) >= n_mot_nhom:
        return []
    sap = sorted(ds, key=lambda tk: khoa_sap_xep_tai_khoan(tk["ten_dang_nhap"]))
    idx = [sap.index(t) for t in tk_on if t in sap]
    if not idx:
        return []
    k = min(idx) // n_mot_nhom
    block = sap[k * n_mot_nhom:(k + 1) * n_mot_nhom]
    khoa = {(t["ten_dang_nhap"] or "").lower() for t in tk_on}
    bo = []
    for tk in block:
        if len(tk_on) + len(bo) >= n_mot_nhom:
            break
        ten_d = tk["ten_dang_nhap"]
        kl = ten_d.lower()
        if kl in khoa:
            continue
        if da_xong(ten_round(ten_d, r)):
            continue
        bo.append(tk)
        khoa.add(kl)
    return bo


def bo_tk_nhom_online_thieu(ds, tk_on, r, them_nv, n_mot_nhom, hang_r=None, da_xong=None):
    """
    Tiếp tục nhóm dở: ưu tiên khối N acc liền nhau trong tab; them_nv chỉ dùng khi khớp acc trong khối.
    """
    bo = bo_tk_nhom_lien_ke_tab(ds, tk_on, r, n_mot_nhom, da_xong)
    if bo:
        return bo
    da_xong = da_xong or da_xong_hom_nay
    if not tk_on or len(tk_on) >= n_mot_nhom:
        return []
    khoa = {(t["ten_dang_nhap"] or "").lower() for t in tk_on}
    for nv in them_nv or []:
        if len(tk_on) + len(bo) >= n_mot_nhom:
            break
        for tk in ds:
            ten_d = tk["ten_dang_nhap"]
            if chuan_hoa(ten_round(ten_d, r)) != chuan_hoa(nv):
                continue
            k = ten_d.lower()
            if k in khoa or da_xong(nv):
                break
            bo.append(tk)
            khoa.add(k)
            break
    return bo


def xep_lai_dang_nhap_loi(hang, cac_tk, r, thu_lai):
    """
    Tài khoản đăng nhập lỗi (mã kiểm tra, mạng, game treo...) không bỏ hẳn: xếp lại cuối hàng chờ round r để thử lại
    sau các nhóm khác, mỗi acc×round tối đa SO_LAN_XEP_LAI_DANG_NHAP lần trong ngày (đếm trong thu_lai).
    Trả về các tài khoản đã xếp lại.
    """
    xep = []
    for tk in cac_tk:
        khoa = f"{tk['ten_dang_nhap'].lower()}|{r}"
        if tk in hang or thu_lai.get(khoa, 0) >= SO_LAN_XEP_LAI_DANG_NHAP:
            continue
        thu_lai[khoa] = thu_lai.get(khoa, 0) + 1
        hang.append(tk)
        xep.append(tk)
    return xep


def luu_xv_tien_trinh(so_nhom, hang_cho, che_do_test, chi_sat_tinh, so_round, dang_round=None, thu_lai=None):
    if not any(hang_cho):
        xoa_xv_tien_trinh()
        return
    cau_hinh.dat_chung({
        "xv_tien_trinh": {
            "khoa": _khoa_xv_tien_trinh(che_do_test, chi_sat_tinh, so_round),
            "so_nhom": int(so_nhom),
            "hang_cho": _hang_cho_thanh_chuoi(hang_cho),
            "dang_round": dang_round,
            "thu_lai": dict(thu_lai or {}),
        }
    })


def da_xong_hom_nay(ten):
    """
    Nhân vật đã đi hết phó bản hôm nay. Sát Tinh đi sau PMP và khi hết lượt thì ghi st_het cho cả đội (đội viên không
    có het_luot PMP đáng tin), nên chỉ xét st_het.
    """
    return hom_nay(cai_dat_pmp(cau_hinh.cua_nhan_vat(ten)))["st_het"]


MAU_TIEU_DE_DA_VAO_GAME = re.compile(r"^(.*) \(\d+\) \[.*\] - ChickenAuto")


def ten_trong_tieu_de(hwnd):
    khop = MAU_TIEU_DE_DA_VAO_GAME.search(win32gui.GetWindowText(hwnd))
    return khop.group(1) if khop else None


def tim_hwnd_theo_nhan_vat(ten_nhan_vat, gan_tk=None):
    """Cửa sổ đang chơi nhân vật này (đọc trong game hoặc tiêu đề), None nếu không thấy."""
    khoa = chuan_hoa(ten_nhan_vat or "")
    if not khoa:
        return None
    for cua_so in tim_cua_so_game():
        hwnd = cua_so["hwnd"]
        try:
            tt = Game(cua_so["hwnd"]).thong_tin()
        except (LoiLua, OSError):
            tt = None
        except Exception:
            tt = None
        if tt and chuan_hoa(tt["ten"]) == khoa:
            tk = (tt.get("tai_khoan") or "").strip()
            if tk:
                _gan_pid_dang_nhap(tk, cua_so["pid"])
            elif gan_tk:
                _gan_pid_dang_nhap(gan_tk, cua_so["pid"])
            return hwnd
        ten_td = ten_trong_tieu_de(hwnd)
        if ten_td and chuan_hoa(ten_td) == khoa:
            if gan_tk:
                _gan_pid_dang_nhap(gan_tk, cua_so["pid"])
            return hwnd
    return None


def tim_hwnd_cho_thanh_vien(tk, ten_nhan_vat=None):
    """Game của tài khoản hoặc nhân vật round (khi ACCOUNTNAME trong game chưa đọc được)."""
    hwnd = tim_hwnd_cua_tai_khoan(tk)
    if hwnd:
        return hwnd
    return tim_hwnd_theo_nhan_vat(ten_nhan_vat, gan_tk=tk)


def tim_hwnd_cua_tai_khoan(ten_dang_nhap):
    """hwnd game của tài khoản: đã vào game hoặc đang mở/đăng nhập."""
    from dang_nhap import hwnd_dang_dang_nhap
    return tim_game_cua_tai_khoan(ten_dang_nhap) or hwnd_dang_dang_nhap(ten_dang_nhap)


def tim_game_cua_tai_khoan(ten_dang_nhap):
    """hwnd của game đang trong game bằng tài khoản này, None nếu không thấy."""
    for cua_so in tim_cua_so_game():
        try:
            tt = Game(cua_so["hwnd"]).thong_tin()
        except (LoiLua, OSError):
            continue
        except Exception:
            continue
        if tt and (tt["tai_khoan"] or "").lower() == ten_dang_nhap.lower():
            return cua_so["hwnd"]
    return None


class LuongVaoNhanVat(LuongDangNhap):
    """
    Đăng nhập tài khoản vào nhân vật tai_khoan["nhan_vat"]. Có hwnd (game của round / nhóm trước) thì dùng lại game
    đó: đang trong game bằng nhân vật khác thì về chọn máy chủ rồi đăng nhập lại; game đã tắt thì mở game mới.
    """
    ve_chon_may_chu = LuongTaoNhanVat.ve_chon_may_chu

    def __init__(self, tai_khoan, cai_dat, hang_doi, hwnd=None, kiem_tra_rule_ten=True):
        super().__init__(tai_khoan, cai_dat, hang_doi)
        self.chi_co_mot_may_chu_thi_chon = True
        self.hwnd = hwnd
        self.game = None
        if hwnd:
            try:
                if not win32gui.IsWindow(hwnd) or not giu_client(
                        win32process.GetWindowThreadProcessId(hwnd)[1], self):
                    self.hwnd = None
            except (OSError, ValueError):
                self.hwnd = None
        # Quy tắc tên (caychay10 -> caychay100...) chỉ áp cho acc phó bản, không áp cho acc chính.
        self.kiem_tra_rule_ten = kiem_tra_rule_ten
        self.tao_khi_thieu = kiem_tra_rule_ten

    def kiem_tra_ds_nhan_vat(self, cac_ten):
        if not self.kiem_tra_rule_ten:
            return
        sai = ten_sai_rule(self.tai_khoan["ten_dang_nhap"], cac_ten)
        if sai:
            raise LoiSaiRuleNhanVat(sai)

    def dang_nhap_mot_lan(self, lan, so_lan):
        hwnd, self.hwnd = self.hwnd, None
        if hwnd is None:
            hwnd = tim_hwnd_theo_nhan_vat(self.tai_khoan.get("nhan_vat"),
                                          gan_tk=self.tai_khoan["ten_dang_nhap"])
        game = None
        if hwnd:
            try:
                game = Game(hwnd)
                game.lua.ket_noi()
                if not con_chay(game.lua.pid):
                    game = None
            except (LoiLua, OSError) as loi:
                self.in_log(f"Client cũ không dùng được ({loi}), mở game khác")
                game = None
        if game is None:
            super().dang_nhap_mot_lan(lan, so_lan)
            self.game = Game(next(c["hwnd"] for c in tim_cua_so_game() if c["pid"] == self.pid))
            return
        self.pid, self.game = game.lua.pid, game
        giu_client(self.pid, self)
        cua_toi = tai_khoan_cua_pid(self.pid) == self.tai_khoan["ten_dang_nhap"].lower()
        _gan_pid_dang_nhap(self.tai_khoan["ten_dang_nhap"], self.pid)
        tt = game.thong_tin()
        if tt and chuan_hoa(tt["ten"]) == chuan_hoa(self.tai_khoan["nhan_vat"]):
            self.in_log(f"Đã vào game nhân vật {tt['ten']}, bỏ qua đăng nhập")
            return
        man = man_hinh_hien_tai(game.lua)
        ten_khoa = chuan_hoa(self.tai_khoan["nhan_vat"])
        ten_td = ten_trong_tieu_de(hwnd)
        if ten_td and chuan_hoa(ten_td) == ten_khoa:
            self.in_log(f"Đã vào game nhân vật {ten_td} (tiêu đề), bỏ qua đăng nhập")
            return
        man_dang_nhap = {"", "chon_may_chu", "dang_nhap", "chon_nhan_vat", "ma_kiem_tra", "thong_bao", "su_kien"}
        if cua_toi and man in man_dang_nhap:
            if man == "chon_nhan_vat":
                cac_ten = ds_ten_nhan_vat(game.lua)
                if cac_ten and not co_nhan_vat(self.tai_khoan["nhan_vat"], cac_ten):
                    self.in_log("Game đang ở màn chọn nhân vật của tài khoản khác, quay lại đăng nhập")
                    game.lua.chay(trong_cua_so("LoginSelectRole", "SelectRole_Return()"))
                    het_han = time.time() + 15
                    while time.time() < het_han and man_hinh_hien_tai(game.lua) == "chon_nhan_vat":
                        time.sleep(0.5)
        elif man == "vao_game":
            if cua_toi:
                het = time.time() + 12
                while time.time() < het:
                    tt = game.thong_tin()
                    if tt and chuan_hoa(tt["ten"]) == ten_khoa:
                        self.in_log(f"Đã vào game nhân vật {tt['ten']}, bỏ qua đăng nhập")
                        return
                    ten_td = ten_trong_tieu_de(hwnd)
                    if ten_td and chuan_hoa(ten_td) == ten_khoa:
                        self.in_log(f"Đã vào game nhân vật {ten_td} (tiêu đề), bỏ qua đăng nhập")
                        return
                    time.sleep(0.4)
                tt = game.thong_tin()
                ten_td = ten_trong_tieu_de(hwnd)
                if (tt and chuan_hoa(tt.get("ten") or "") == ten_khoa) or (
                        ten_td and chuan_hoa(ten_td) == ten_khoa):
                    self.in_log(f"Đã vào game nhân vật {ten}, bỏ qua đăng nhập")
                    return
            if not cua_toi or not (
                    tt and chuan_hoa(tt.get("ten") or "") == ten_khoa):
                self.ve_chon_may_chu(game)
        elif tt:
            self.ve_chon_may_chu(game)
        elif man == "chon_nhan_vat" and not cua_toi:
            # Client dùng lại còn ở màn chọn nhân vật của tài khoản khác: phải về đăng nhập, kẻo đọc nhầm danh sách.
            self.in_log("Game đang ở màn chọn nhân vật của tài khoản khác, quay lại đăng nhập")
            game.lua.chay(trong_cua_so("LoginSelectRole", "SelectRole_Return()"))
            het_han = time.time() + 15
            while time.time() < het_han and man_hinh_hien_tai(game.lua) == "chon_nhan_vat":
                time.sleep(0.5)
        if self.dieu_khien(game) != "vao_game":
            raise LoiDangNhap(f"chưa vào được game bằng {self.tai_khoan['nhan_vat']}")


class ThanhVien:
    """Một tài khoản trong nhóm và game / nhân vật của nó ở round đang chạy."""

    def __init__(self, tai_khoan):
        self.tai_khoan = tai_khoan
        self.tk = tai_khoan["ten_dang_nhap"]
        self.hwnd = None
        self.game = None
        self.ten = None
        self.anh_tui = None

    @property
    def pid(self):
        return self.game.lua.pid if self.game else None


def nhom_dang_online():
    """
    Nút "Test nhóm online": các nhân vật đang trong game (bỏ acc chính / acc train), mỗi nhân vật một ThanhVien đã gắn
    game. Trưởng nhóm là trưởng PT trong game nếu có ai đang cùng PT, không thì tài khoản số nhỏ nhất.
    Tối đa SO_NGUOI_MOT_NHOM_TOI_DA người (ưu tiên người trong PT của trưởng).
    """
    theo_tk = {(tk.get("ten_dang_nhap") or "").lower(): tk for tk in cau_hinh.tai_khoan_pho_ban()}
    giu = hwnd_giu_khi_xoay_vong()
    ds = []
    for cua_so in tim_cua_so_game():
        if cua_so["hwnd"] in giu:
            continue
        try:
            game = Game(cua_so["hwnd"])
            tt = game.thong_tin()
        except (LoiLua, OSError):
            continue
        if not tt or not tt["tai_khoan"]:
            continue
        tv = ThanhVien(theo_tk.get(tt["tai_khoan"].lower()) or {"ten_dang_nhap": tt["tai_khoan"]})
        tv.game, tv.hwnd, tv.ten = game, cua_so["hwnd"], tt["ten"]
        ds.append(tv)
    if not ds:
        return []
    ds.sort(key=lambda tv: khoa_sap_xep_tai_khoan(tv.tk))
    theo_ten = {chuan_hoa(tv.ten): tv for tv in ds}
    pt = []
    for tv in ds:
        try:
            pt = [chuan_hoa(t) for t in doc_nhom(tv.game.lua)["thanh_vien"]]
        except (LoiLua, OSError, ValueError):
            pt = []
        if len(pt) > 1 and pt[0] in theo_ten:
            break
        pt = []
    dau = [theo_ten[t] for t in pt if t in theo_ten]
    return (dau + [tv for tv in ds if tv not in dau])[:SO_NGUOI_MOT_NHOM_TOI_DA]


class LuongXoayVong(threading.Thread):
    def __init__(self, hang_doi, so_round, che_do_test, chuyen_do, chay_lai_ngay_moi=True, chi_sat_tinh=False,
                 nhom_online=None, tu_nhom_1=False):
        super().__init__(daemon=True)
        self.hang_doi = hang_doi
        # tu_nhom_1: Làm mới danh sách / Chạy lại từ đầu / qua 0h — đi từ nhóm 1 round 1, không giữ nhóm đang online.
        self.tu_nhom_1 = tu_nhom_1
        self.so_round = max(1, min(SO_ROUND_TOI_DA, so_round))
        # nhom_online: [ThanhVien đã trong game] — đi thử 1 lượt với các nhân vật đó, không đăng xuất / đăng nhập.
        self.nhom_online = nhom_online
        self.che_do_test = che_do_test or bool(nhom_online)
        self.chuyen_do = chuyen_do
        self.chay_lai_ngay_moi = chay_lai_ngay_moi and not nhom_online
        self.chi_sat_tinh = chi_sat_tinh
        self.dung = threading.Event()
        self.yeu_cau_giao_dich = threading.Event()
        self.yeu_cau_nhom_tiep = threading.Event()
        self.yeu_cau_test_boss = threading.Event()
        self.giao_dich_ngay_xong = threading.Event()
        self._giao_ngay_ok = False
        self._ma_giao_ngay = 0
        self._dang_cho_du_nhom = False
        self.ds_tai_khoan = [tv.tai_khoan for tv in nhom_online] if nhom_online else cac_tai_khoan_dang_tich()
        self.pid_dieu_khien = set()
        self.cac_luong_con = []
        self.cac_hwnd = []  # game của nhóm trước, dùng lại cho nhóm sau
        self.chung_cu = None
        self.so_round_da_chay = 0
        self.tk_sai_rule = set()
        self._tv_theo_tk = {}
        self._ngay_luot = date.today()
        # Nhóm đang bật Auto + Phó bản (để tắt ngay khi bấm Dừng xoay vòng).
        self.thanh_vien_dang_pb = None
        self._xv_hang_cho = None
        self._xv_so_nhom = 0
        self._xv_dang_round = None
        self._xv_thu_lai = {}
        self._bo_dang_nhap = []
        self._xv_ds_map = {}

    def tat_pho_ban_ngay(self):
        """Tắt Auto + Phó bản cho nhóm đang đi — luồng nhân vật sẽ dừng pho_ban.chay() sau vài giây."""
        if self.thanh_vien_dang_pb:
            self._tat_auto(self.thanh_vien_dang_pb)

    # ---------- dùng từ giao diện ----------

    def giao_dich_ngay(self):
        """
        Nút "Giao dịch ngay": nhóm đang đi phó bản tạm dừng để đội viên giao đồ mới nhặt cho trưởng nhóm, xong đi tiếp.
        False nếu chưa có nhóm nào đang trong lúc đi phó bản (đang đăng nhập / lập nhóm / chuyển round).
        """
        if not self.is_alive() or not self.thanh_vien_dang_pb:
            return False
        self.giao_dich_ngay_xong.clear()
        self._giao_ngay_ok = False
        self._ma_giao_ngay += 1
        self.yeu_cau_giao_dich.set()
        return True

    def nhom_tiep_theo(self):
        """
        Nút "Nhóm tiếp theo": round đang kẹt (chờ lập nhóm / đang đi phó bản) thì kết thúc luôn — đội viên đang trong
        game giao đồ cho trưởng nhóm — rồi xoay sang round / nhóm kế tiếp như khi đi xong.
        False nếu không ở giai đoạn đó (đang đăng nhập / tạo nhân vật / giao dịch cuối round).
        """
        if not self.is_alive() or not (self.thanh_vien_dang_pb or self._dang_cho_du_nhom):
            return False
        self.yeu_cau_nhom_tiep.set()
        return True

    def test_boss(self):
        """Nút Test: nhóm đang đi phó bản đi thử đường boss ngay, tới map rồi về Đại Lý, xoay vòng đi tiếp."""
        if not self.is_alive() or not self.thanh_vien_dang_pb:
            return False
        self.yeu_cau_test_boss.set()
        return True

    def cac_tai_khoan(self):
        """Tên đăng nhập (chữ thường) các tài khoản luồng này điều khiển, luồng tự đăng nhập bỏ qua."""
        return {tk["ten_dang_nhap"].lower() for tk in self.ds_tai_khoan} if self.is_alive() else set()

    def dang_dieu_khien(self, pid):
        if not self.is_alive():
            return False
        return pid in self.pid_dieu_khien or any(l.pid == pid and l.is_alive() for l in list(self.cac_luong_con))

    # ---------- chung ----------

    def in_log(self, chu):
        self.hang_doi.put(("log", f"[Xoay vòng] {chu}"))

    def bao_trang_thai(self, chu):
        self.hang_doi.put(("trang_thai_xoay_vong", chu))

    def _kiem_tra_dung(self):
        if self.dung.is_set():
            raise _Dung()

    def _cho(self, dieu_kien, giay, buoc=1.0):
        het_han = time.time() + giay
        while True:
            self._kiem_tra_dung()
            ket_qua = dieu_kien()
            if ket_qua or time.time() > het_han:
                return ket_qua
            self.dung.wait(buoc)

    def run(self):
        global _luong_xv_hien_tai
        _luong_xv_hien_tai = self
        try:
            self._chay()
            self.bao_trang_thai("Xong")
        except _Dung:
            self.tat_pho_ban_ngay()
            self._luu_xv_tien_trinh_neu_can()
            self.in_log("Đã dừng (tiến trình đã lưu, bấm Bắt đầu để đi tiếp nhóm đang dở)")
            self.bao_trang_thai("Đã dừng")
        except Exception:
            self._luu_xv_tien_trinh_neu_can()
            self.in_log(f"Lỗi không mong đợi\n{traceback.format_exc()}")
            self.bao_trang_thai("Lỗi, xem log")
        finally:
            dat_phien_xoay_vong(False)
            dat_chan_vong_moi(False)
            self.tat_pho_ban_ngay()
            self.thanh_vien_dang_pb = None
            for luong in self.cac_luong_con:
                luong.dung.set()
            self.pid_dieu_khien.clear()
            self._xv_hang_cho = None
            self._xv_dang_round = None
            if self.chung_cu is not None:
                cau_hinh.dat_chung(self.chung_cu)
                self.chung_cu = None
            if _luong_xv_hien_tai is self:
                _luong_xv_hien_tai = None
            xoa_danh_dau_user_tat_auto()

    def luu_tien_trinh_ngay(self):
        """Gọi từ luồng giao diện khi tắt app (trước khi dừng luồng xoay vòng)."""
        self._luu_xv_tien_trinh_neu_can()

    def _luu_xv_tien_trinh_neu_can(self):
        hang_cho = self._xv_hang_cho
        if hang_cho is None:
            return
        # Giữ dang_round khi lưu: Bắt đầu lại phải đi tiếp đúng round / nhóm đang dở, không mở nhóm mới từ round 1
        # (round dở bị bỏ lại đầu hàng chờ rồi bị ghép chen vào nhóm sau).
        dang_round = self._xv_dang_round
        if dang_round:
            _hoan_tac_dang_round(hang_cho, dang_round, self._xv_ds_map)
            self._xv_dang_round = None
        luu_xv_tien_trinh(self._xv_so_nhom, hang_cho, self.che_do_test, self.chi_sat_tinh, self.so_round,
                          dang_round=dang_round, thu_lai=self._xv_thu_lai)

    def _chay_nhom_online(self):
        thanh_vien = self.nhom_online
        self.chung_cu = {k: cau_hinh.chung()[k] for k in KHOA_CHUNG_NHOM}
        cau_hinh.dat_chung({"bat_moi_nhom": False})
        self._tv_theo_tk = {tv.tk.lower(): tv for tv in thanh_vien}
        mo_ta = "Test nhóm online"
        luot = "1 lượt Sát Tinh" if self.chi_sat_tinh else "1 lượt PMP"
        self.in_log(f"{mo_ta}: {len(thanh_vien)} nhân vật đang trong game ({', '.join(tv.ten for tv in thanh_vien)}), "
                    f"trưởng nhóm {thanh_vien[0].ten}, không đăng xuất / đăng nhập lại — đi {luot}, "
                    f"{'giao dịch rồi ' if self.chuyen_do else ''}dừng")
        self.bao_trang_thai(f"{mo_ta}: trưởng nhóm {thanh_vien[0].ten}")
        con = self._di_round(mo_ta, thanh_vien)
        if con:
            self.so_round_da_chay += 1
        self.in_log(f"{mo_ta}: xong, dừng (game vẫn mở)")

    def _chay(self):
        if self.nhom_online:
            self._chay_nhom_online()
            return
        if not self.ds_tai_khoan:
            self.in_log("Không có tài khoản nào đang tích Bật ở tab Tài khoản")
            return
        self.chung_cu = {k: cau_hinh.chung()[k] for k in KHOA_CHUNG_NHOM}
        while True:
            ngay = date.today()
            self.so_round_da_chay = 0
            qua_ngay = self._mot_luot(ngay)
            if not qua_ngay and self._con_luot_sat_tinh() and self.so_round_da_chay:
                self.ds_tai_khoan = cac_tai_khoan_dang_tich()
                if self.ds_tai_khoan:
                    self.in_log("Hết danh sách, còn nhân vật chưa hết lượt Sát Tinh: quay lại nhóm 1")
                    continue
            if self.che_do_test or not self.chay_lai_ngay_moi:
                break
            if not qua_ngay:
                self._tat_cac_game()
                self._cho_ngay_moi(ngay)
            self.ds_tai_khoan = cac_tai_khoan_dang_tich()
            if not self.ds_tai_khoan:
                self.in_log("Ngày mới: không còn tài khoản nào đang tích Bật ở tab Tài khoản, dừng")
                break
            self.in_log("Ngày mới: số lượt phó bản đã reset, quay lại nhóm 1")
        self._tat_cac_game()

    def _con_luot_sat_tinh(self):
        """Chế độ chỉ Sát Tinh: còn nhân vật round nào chưa hết lượt hôm nay thì đi lại từ nhóm 1 trong ngày."""
        if not self.chi_sat_tinh or self.che_do_test:
            return False
        return any(not da_xong_hom_nay(ten_round(tk["ten_dang_nhap"], r))
                   for tk in self.ds_tai_khoan for r in range(self.so_round))

    def _cho_ngay_moi(self, ngay):
        self.in_log(f"Hết danh sách tài khoản, chờ qua 0h (thêm {GIAY_CHO_SAU_NUA_DEM} giây) để đi lại từ nhóm 1")
        self.bao_trang_thai("Chờ qua 0h để đi lại từ nhóm 1")
        self._cho(lambda: date.today() != ngay, 2 * 86400, 10)
        self._xu_ly_qua_ngay(ngay)

    def _xu_ly_qua_ngay(self, ngay_cu):
        self.bao_trang_thai(f"Qua 0h, chờ {GIAY_CHO_SAU_NUA_DEM} giây cho server reset lượt")
        self._cho(lambda: False, GIAY_CHO_SAU_NUA_DEM)
        self.ds_tai_khoan = cac_tai_khoan_dang_tich()
        xoa_lich_su_pho_ban_hom_nay()
        xoa_xv_tien_trinh()
        self.tu_nhom_1 = True
        self.in_log(f"Qua 0h: làm mới danh sách ({len(self.ds_tai_khoan)} tài khoản phó bản), chạy lại từ nhóm 1")

    def _neu_qua_ngay(self, ngay):
        """True nếu đã sang ngày mới — dừng lượt hiện tại để quay lại nhóm 1."""
        if date.today() == ngay:
            return False
        if self.chay_lai_ngay_moi and not self.che_do_test:
            self._xu_ly_qua_ngay(ngay)
            return True
        return False

    @staticmethod
    def _ten_dang_online():
        """Tên các nhân vật đang trong game (bỏ acc chính / acc train)."""
        giu = hwnd_giu_khi_xoay_vong()
        ds = []
        for cua_so in tim_cua_so_game():
            if cua_so["hwnd"] in giu:
                continue
            try:
                tt = Game(cua_so["hwnd"]).thong_tin()
            except (LoiLua, OSError):
                continue
            except Exception:
                continue
            if tt and tt["ten"]:
                ds.append(tt["ten"])
        return ds

    def _tat_cac_game(self):
        for hwnd in list(self.cac_hwnd):
            try:
                if win32gui.IsWindow(hwnd):
                    tat_game(win32process.GetWindowThreadProcessId(hwnd)[1])
            except (OSError, win32gui.error):
                pass
        self.cac_hwnd = []

    def _mo_du_client(self, can):
        """Đủ cửa sổ thì dùng lại. Chỉ mở Game.exe khi số cửa sổ hiện có (trừ gộp đang chạy) chưa đủ nhóm."""
        try:
            giu_ngoai = hwnd_gop_dang_chay()
            dang_co = sum(1 for c in tim_cua_so_game() if c["hwnd"] not in giu_ngoai)
        except OSError:
            return
        thieu = can - dang_co
        if thieu <= 0:
            self.in_log(f"Đã có {dang_co} cửa sổ game, cần {can} — logout người ngoài nhóm rồi đăng nhập, "
                        f"không mở game mới")
            return
        cd = cau_hinh.doc_tai_khoan()
        thu_muc = cd.get("thu_muc_game") or ""
        self.in_log(f"Đang có {dang_co} cửa sổ game, cần {can} — mở thêm {thieu} client")
        pids = []
        for _ in range(thieu):
            self._kiem_tra_dung()
            try:
                pids.append(mo_game(thu_muc))
            except LoiDangNhap as loi:
                self.in_log(f"Không mở thêm được client: {loi}")
                break
        giay = cd.get("giay_cho_truoc_khi_nap_dll") or cd.get("giay_cho_game_khoi_dong") or 90
        for pid in pids:
            try:
                hwnd = cho_cua_so(pid, giay, self.dung.is_set)
            except LoiDangNhap as loi:
                self.in_log(f"Client mới (pid {pid}) không vào được: {loi}")
                continue
            if hwnd and hwnd not in self.cac_hwnd:
                self.cac_hwnd.append(hwnd)
        self.in_log(f"Đã có {len(tim_cua_so_game())} client, đăng nhập acc tiếp theo")

    def _mot_luot(self, ngay):
        """
        Đi lần lượt theo số tài khoản tăng dần; mỗi nhóm đi round 1, 2, 3, mỗi round ghép N acc đầu tiên còn phải đi
        round đó (bỏ nhân vật đã xong hôm nay / tài khoản sai rule) nên nhóm luôn đủ N người. Qua 0h thì làm mới
        danh sách và quay lại nhóm 1; hết danh sách trong ngày thì False.
        """
        # Tới lúc cả đội vào game mới bật lại, kẻo nhóm cũ (có người ngoài đội) mời nhân vật của đội vào.
        cau_hinh.dat_chung({"bat_moi_nhom": False})
        self._ngay_luot = ngay
        ds = self.ds_tai_khoan
        n_mot_nhom = so_nguoi_mot_nhom()
        luot_test = "1 lượt Sát Tinh" if self.chi_sat_tinh else "1 lượt PMP"
        che_do = f"TEST (1 round, {luot_test}, giao dịch rồi dừng)" if self.che_do_test else f"{self.so_round} round"
        if self.chi_sat_tinh and not self.che_do_test:
            che_do += ", chỉ Sát Tinh"
        self.in_log(f"Bắt đầu từ tài khoản đầu tiên: {len(ds)} tài khoản (mỗi nhóm {n_mot_nhom} acc theo số tăng "
                    f"dần, ghép lại đủ người mỗi round), {che_do}. Nhân vật đã hết lượt Sát Tinh hôm nay được bỏ "
                    "qua, không đăng nhập. " + ", ".join(tk["ten_dang_nhap"] for tk in ds))
        so_round = 1 if self.che_do_test else self.so_round
        if not self.che_do_test:
            for r in range(so_round):
                het = [ten_round(tk["ten_dang_nhap"], r) for tk in ds if da_xong_hom_nay(ten_round(tk["ten_dang_nhap"], r))]
                if het:
                    self.in_log(f"Round {r + 1} bỏ qua {len(het)} nhân vật đã hết lượt hôm nay: {', '.join(het)}")
        # Mỗi round một hàng chờ tài khoản theo số tăng dần; mỗi nhóm lấy N acc đầu hàng còn phải đi round đó, nên
        # acc đã xong / bị loại (sai rule) không chiếm chỗ, nhóm luôn ghép đủ N người.
        # tu_nhom_1: giao dịch 0h / làm mới / chạy lại từ đầu — bỏ nhóm đang dở, đi từ nhóm 1.
        reset_nhom = self.tu_nhom_1
        if reset_nhom:
            self.tu_nhom_1 = False
            tt = None
            self.in_log("Reset nhóm: bắt đầu lại từ nhóm 1, không tiếp nhóm đang dở")
        else:
            tt = doc_xv_tien_trinh(ds, self.che_do_test, self.chi_sat_tinh, so_round)
        r_dau = None
        r_luu = None
        giu_so_nhom = False
        if tt:
            hang_cho = tt["hang_cho"]
            so_nhom = tt["so_nhom"]
            self._xv_thu_lai = tt["thu_lai"]
            con_lai = sum(len(h) for h in hang_cho)
            self.in_log(f"Tiếp tục tiến trình đã lưu: đã đi {so_nhom} nhóm, còn {con_lai} lượt acc×round trong hàng chờ")
            if tt.get("r_dang") is not None and 0 <= tt["r_dang"] < so_round:
                r_luu = tt["r_dang"]
                r_dau, giu_so_nhom = r_luu, so_nhom > 0
        else:
            hang_cho = _hang_cho_mac_dinh(ds, so_round)
            so_nhom = 0
            self._xv_thu_lai = {}
        hop_le = [tk for tk in ds if tk["ten_dang_nhap"].lower() not in self.tk_sai_rule]
        dang_saved = tt.get("dang_round") if tt else None
        if reset_nhom:
            r_on, tk_on = None, []
        elif dang_saved and dang_saved.get("thanh_vien"):
            try:
                r_saved = int(dang_saved["r"])
            except (KeyError, TypeError, ValueError):
                r_saved = None
            ds_map = _map_tk_theo_ten(hop_le)
            tk_saved = [ds_map[t.lower()] for t in dang_saved["thanh_vien"]
                        if t and (t or "").lower() in ds_map]
            if r_saved is not None and 0 <= r_saved < so_round and tk_saved:
                r_on, tk_on = r_saved, tk_saved[:n_mot_nhom]
                self.in_log(f"Tiếp tục nhóm dở đã lưu (round {r_on + 1}): "
                            f"{', '.join(ten_round(tk['ten_dang_nhap'], r_on) for tk in tk_on)} "
                            f"— không theo nhân vật online lệch round")
            else:
                r_on, tk_on = None, []
        else:
            # Nhóm = N acc liền nhau trong tab theo hàng chờ, không kéo acc đang online (cosato10…) lên đầu.
            r_on, tk_on = None, []
        phuc_hoi_tu_online = False
        if not tk_on and not reset_nhom and tt and so_nhom > 0:
            nhom_on = nhom_dang_online()
            ten_on = [tv.ten for tv in nhom_on if tv.ten]
            if ten_on:
                r_phuc, tk_phuc = chon_round_online(hop_le, ten_on, so_round)
                if tk_phuc:
                    r_on, tk_on = r_phuc, tk_phuc[:n_mot_nhom]
                    phuc_hoi_tu_online = True
                    self.in_log(
                        f"Phục hồi từ nhân vật đang trong game (round {r_on + 1}): "
                        f"{', '.join(ten_round(tk['ten_dang_nhap'], r_on) for tk in tk_on)} "
                        f"— tiếp tục nhóm {so_nhom}, không nhảy nhóm kế")
        if tk_on:
            tk_on = tk_on[:n_mot_nhom]
            tiep_nhom_da_luu = (bool(dang_saved and dang_saved.get("thanh_vien") and r_on == r_luu)
                                or phuc_hoi_tu_online)
            bo = bo_tk_nhom_lien_ke_tab(hop_le, tk_on, r_on, n_mot_nhom)
            if bo:
                tk_on = tk_on + bo[:n_mot_nhom - len(tk_on)]
            dua_len_dau_hang(hang_cho[r_on], tk_on)
            if len(tk_on) < n_mot_nhom and (tiep_nhom_da_luu or (tt and so_nhom > 0)):
                them_truoc = bo_sung_hang_cho(hang_cho, hop_le, so_round, self.tk_sai_rule, self._xv_thu_lai)
                bo = bo_tk_nhom_online_thieu(hop_le, tk_on, r_on, them_truoc, n_mot_nhom)
                if bo:
                    self.in_log(
                        f"Nhóm dở thiếu {n_mot_nhom - len(tk_on)} người — ghép thêm "
                        f"{', '.join(ten_round(t['ten_dang_nhap'], r_on) for t in bo)}, không lấy acc kế hàng chờ")
                    dua_len_dau_hang(hang_cho[r_on], bo)
                if not tiep_nhom_da_luu:
                    giu_so_nhom = so_nhom > 0
            if tiep_nhom_da_luu:
                giu_so_nhom = so_nhom > 0
            elif r_on != r_dau:
                giu_so_nhom = False
            r_dau = r_on if tiep_nhom_da_luu else (r_luu if r_luu is not None else 0)
            if tiep_nhom_da_luu and dang_saved and not phuc_hoi_tu_online:
                self.in_log(f"Tiếp tục nhóm dở round {r_on + 1}: "
                            f"{', '.join(ten_round(tk['ten_dang_nhap'], r_on) for tk in tk_on)}")
        elif tt and so_nhom > 0:
            giu_so_nhom = True
            self.in_log(f"Tiếp tục nhóm {so_nhom} (không còn dang_round lưu), không nhảy sang nhóm {so_nhom + 1}")
        self._xv_ds_map = _map_tk_theo_ten(ds)
        self._xv_hang_cho = hang_cho
        self._xv_so_nhom = so_nhom
        self._xv_dang_round = None
        tv_theo_tk = self._tv_theo_tk = {}
        while True:
            if self._neu_qua_ngay(ngay):
                return True
            self.ds_tai_khoan = cac_tai_khoan_dang_tich()
            self._xv_ds_map = _map_tk_theo_ten(self.ds_tai_khoan)
            them = bo_sung_hang_cho(hang_cho, self.ds_tai_khoan, so_round, self.tk_sai_rule, self._xv_thu_lai)
            if them:
                self.in_log(f"Còn {len(them)} nhân vật chưa hết lượt, đi tiếp: {', '.join(them[:12])}"
                            + ("..." if len(them) > 12 else ""))
            if not any(hang_cho):
                break
            if not giu_so_nhom:
                so_nhom += 1
            giu_so_nhom = False
            self._xv_so_nhom = so_nhom
            con_cho = sum(len(h) for h in hang_cho)
            self.in_log(f"Nhóm {so_nhom}: còn {con_cho} lượt acc trong hàng chờ, "
                        f"dùng cửa sổ đang mở (chỉ mở thêm khi chưa đủ {n_mot_nhom}) rồi đăng nhập")
            self._mo_du_client(n_mot_nhom)
            ca_nhom = []
            r_bat_dau, r_dau = r_dau or 0, None
            for r in range(r_bat_dau, so_round):
                if self._neu_qua_ngay(ngay):
                    return True
                choi = self._lay_thanh_vien_nhom(hang_cho, r, ca_nhom, n_mot_nhom)
                self._them_acc_tu_hang_cho(hang_cho, r, choi, n_mot_nhom, tv_theo_tk)
                if not choi:
                    continue
                ca_nhom += [tv for tv in choi if tv not in ca_nhom]
                self.in_log(f"Nhóm {so_nhom} round {r + 1}: ghép {', '.join(ten_round(tv.tk, r) for tv in choi)}")
                self._chuan_bi(so_nhom, r, choi)
                choi = self._bo_sai_rule(choi)
                # Acc vừa bị loại (sai rule / mật khẩu / trùng tên): lấy thêm từ hàng chờ cho đủ N.
                while hang_cho[r] and len(choi) < n_mot_nhom:
                    truoc = len(choi)
                    them = []
                    self._them_acc_tu_hang_cho(hang_cho, r, them, n_mot_nhom - len(choi), tv_theo_tk)
                    if not them:
                        break
                    self.in_log(f"Nhóm {so_nhom} round {r + 1}: thiếu người, bù thêm "
                                f"{', '.join(ten_round(tv.tk, r) for tv in them)}")
                    self._chuan_bi(so_nhom, r, them)
                    choi = self._bo_sai_rule(choi + them)
                    if len(choi) == truoc:
                        break
                ca_nhom += [tv for tv in choi if tv not in ca_nhom]
                if self._neu_qua_ngay(ngay):
                    return True
                self._xv_dang_round = {"r": r, "thanh_vien": [tv.tk.lower() for tv in choi]}
                luu_xv_tien_trinh(so_nhom, hang_cho, self.che_do_test, self.chi_sat_tinh, so_round,
                                 dang_round=self._xv_dang_round, thu_lai=self._xv_thu_lai)
                self._bo_dang_nhap = []
                con = self._round(so_nhom, r, choi) if choi else []
                self._xv_dang_round = None
                if con:
                    self.so_round_da_chay += 1
                self._xep_lai_dang_nhap_loi(hang_cho, r)
                luu_xv_tien_trinh(so_nhom, hang_cho, self.che_do_test, self.chi_sat_tinh, so_round,
                                  thu_lai=self._xv_thu_lai)
                if self._neu_qua_ngay(ngay):
                    return True
                if self.che_do_test:
                    self.in_log("Chế độ test: xong 1 round, dừng để kiểm tra (game vẫn mở)")
                    self.cac_hwnd = []
                    return False
            cu = [h for h in self.cac_hwnd if h and win32gui.IsWindow(h)]
            moi = list(dict.fromkeys(tv.hwnd for tv in ca_nhom if tv.hwnd and win32gui.IsWindow(tv.hwnd)))
            self.cac_hwnd = moi + [h for h in dict.fromkeys(cu) if h not in moi]
        if self._neu_qua_ngay(ngay):
            return True
        self.in_log("Hết tài khoản chưa hết lượt hôm nay, dừng phó bản")
        if not self.chay_lai_ngay_moi:
            self.in_log("Tắt game")
        xoa_xv_tien_trinh()
        self._xv_hang_cho = None
        return False

    def _xep_lai_dang_nhap_loi(self, hang_cho, r):
        loi = [self._xv_ds_map[tv.tk.lower()] for tv in self._bo_dang_nhap
               if tv.tk.lower() in self._xv_ds_map and tv.tk.lower() not in self.tk_sai_rule]
        self._bo_dang_nhap = []
        if self.che_do_test or not loi:
            return
        xep = xep_lai_dang_nhap_loi(hang_cho[r], loi, r, self._xv_thu_lai)
        if xep:
            self.in_log(f"Round {r + 1}: xếp lại cuối hàng chờ để đăng nhập lại sau "
                        f"{', '.join(ten_round(tk['ten_dang_nhap'], r) for tk in xep)}")
        het = [tk for tk in loi if tk not in xep]
        if het:
            self.in_log(f"Round {r + 1}: đã thử lại {SO_LAN_XEP_LAI_DANG_NHAP} lần vẫn đăng nhập lỗi, bỏ hôm nay "
                        f"{', '.join(ten_round(tk['ten_dang_nhap'], r) for tk in het)}")

    # ---------- chuẩn bị nhân vật ----------

    @staticmethod
    def _hwnd_cua(tv, hwnd):
        """hwnd còn mở và không phải client đang đăng nhập tài khoản khác."""
        if not (hwnd and win32gui.IsWindow(hwnd)):
            return False
        chu = tai_khoan_cua_pid(win32process.GetWindowThreadProcessId(hwnd)[1])
        return chu in (None, tv.tk.lower())

    def _gan_game(self, thanh_vien, r=None, giu_them=()):
        """
        Chọn game cho từng thành viên (tv.hwnd): game đang dùng của chính tài khoản, không có thì game của nhóm trước
        (hoặc client rảnh bất kỳ) chưa ai dùng, không nữa thì None (mở game mới). Không tắt client: game được dùng lại
        tự về chọn máy chủ rồi đăng nhập tài khoản mới; game dư ngoài nhóm cũng chỉ về chọn máy chủ.
        """
        da_gan = set()
        for tv in thanh_vien:
            ten_nv = tv.ten or (ten_round(tv.tk, r) if r is not None else None)
            if not self._hwnd_cua(tv, tv.hwnd):
                tv.hwnd = tim_hwnd_cho_thanh_vien(tv.tk, ten_nv)
                if tv.hwnd and ten_nv:
                    try:
                        pid = win32process.GetWindowThreadProcessId(tv.hwnd)[1]
                        _gan_pid_dang_nhap(tv.tk, pid)
                    except OSError:
                        pass
            # Hai thành viên chung một client thì đăng nhập đè nhau, đọc nhầm danh sách nhân vật của nhau.
            if tv.hwnd in da_gan:
                tv.hwnd = None
            if tv.hwnd:
                da_gan.add(tv.hwnd)
        con_trong = []
        for h in self.cac_hwnd + game_ranh(da_gan):
            if h and h not in da_gan and h not in con_trong and win32gui.IsWindow(h):
                con_trong.append(h)
        for tv in thanh_vien:
            if tv.hwnd is None and con_trong:
                tv.hwnd = con_trong.pop(0)
        for tv in thanh_vien:
            if tv.hwnd:
                for khac in self._tv_theo_tk.values():
                    if khac is not tv and khac.hwnd == tv.hwnd:
                        khac.hwnd = None
        giu = {tv.hwnd for tv in thanh_vien} - {None}
        giu |= {h for h in giu_them if h}
        thoat_game_khac(giu, self.in_log, self.dung.is_set)

    def _chuan_bi(self, so_nhom, r, thanh_vien):
        """
        Tài khoản chưa có nhân vật của round r (đã nhận đồ tân thủ) thì tạo + nhận đồ ngay trong game của nó, cả nhóm
        cùng lúc; xong để game ở màn hình chọn nhân vật cho bước đăng nhập round vào luôn. Tài khoản đã có nhân vật
        thì vào game luôn trong lúc chờ, để cả nhóm mở game cùng lúc.
        """
        self._gan_game(thanh_vien, r)
        thieu = []
        for tv in thanh_vien:
            ten_nv = ten_round(tv.tk, r)
            if any(chuan_hoa(ten_nv) == chuan_hoa(x) for x in da_xong(tv.tk)):
                continue
            if da_san_sang_round_trong_game(tv.tk, ten_nv, tv.hwnd, self.in_log):
                continue
            thieu.append(tv)
        if not thieu:
            return
        ds = ", ".join(cac_ten_nhan_vat(tv.tk, SO_ROUND_TOI_DA)[r] for tv in thieu)
        self.bao_trang_thai(f"Nhóm {so_nhom} round {r + 1}: tạo nhân vật {ds}")
        self.in_log(f"Nhóm {so_nhom} round {r + 1}: tạo + nhận đồ tân thủ cho {ds}")
        cai_dat = cau_hinh.doc_tai_khoan()
        cac_luong = [(tv, LuongTaoNhanVat([tv.tai_khoan], cai_dat, {"so_nhan_vat": r + 1, "nhan_do_tan_thu": True, "dung_ten": True},
                                          self.hang_doi, hwnd=tv.hwnd, giu_game=True)) for tv in thieu]
        cac_luong += [(tv, LuongVaoNhanVat(dict(tv.tai_khoan, nhan_vat=ten_round(tv.tk, r)), cai_dat, self.hang_doi,
                                           tv.hwnd)) for tv in thanh_vien if tv not in thieu]
        for _, luong in cac_luong:
            self.cac_luong_con.append(luong)
            luong.start()
        while any(l.is_alive() for _, l in cac_luong):
            if self.dung.is_set():
                for _, l in cac_luong:
                    l.dung.set()
            # Game đã vào xong vẫn giữ lại (không cho luồng auto chạy) tới lúc round bắt đầu.
            self.pid_dieu_khien |= {l.pid for _, l in cac_luong if l.pid}
            time.sleep(1)
        for tv, luong in cac_luong:
            self.cac_luong_con.remove(luong)
            tv.hwnd = luong.game.lua.hwnd if luong.pid and luong.game and con_chay(luong.pid) else None
            if luong.sai_rule:
                self._danh_dau_sai_rule(tv.tk, luong.sai_rule)
                self._nha_client(tv, tv.hwnd)
            elif luong.sai_tai_khoan:
                self._loai_tai_khoan(tv.tk, "game báo sai tài khoản/mật khẩu")
                self._nha_client(tv, tv.hwnd)
        self._kiem_tra_dung()

    def _danh_dau_sai_rule(self, tk, cac_ten):
        self._loai_tai_khoan(tk, f"có nhân vật sai rule ({', '.join(cac_ten)})")

    def _loai_tai_khoan(self, tk, ly_do):
        """Tài khoản không dùng được (sai rule tên / sai mật khẩu): bỏ tích XV, không đi xoay vòng nữa."""
        khoa = tk.lower()
        if khoa in self.tk_sai_rule:
            return
        self.tk_sai_rule.add(khoa)
        bo_tich_tai_khoan(tk)
        self.ds_tai_khoan = [t for t in self.ds_tai_khoan if t["ten_dang_nhap"].lower() != khoa]
        self.in_log(f"{tk}: {ly_do}, bỏ tích khỏi danh sách phó bản")
        self.hang_doi.put(("nap_bang_tai_khoan",))

    def _loai_neu_trung_ten_nv(self, tk):
        """Acc có tên đăng nhập trùng NV quy tắc của acc khác → bỏ tích, không ghép nhóm."""
        tk_khac, r = tai_khoan_trung_ten_nv_khac(tk, self.ds_tai_khoan or cac_tai_khoan_dang_tich())
        if not tk_khac:
            return False
        ten = tk["ten_dang_nhap"] if isinstance(tk, dict) else tk
        self._loai_tai_khoan(ten, f"tên đăng nhập trùng nhân vật round {r + 1} của {tk_khac}")
        return True

    def _them_acc_tu_hang_cho(self, hang_cho, r, choi, n_mot_nhom, tv_theo_tk):
        """Lấy acc tiếp theo trong hàng chờ round r cho đủ nhóm; bỏ qua acc trùng tên / hết lượt."""
        while hang_cho[r] and len(choi) < n_mot_nhom:
            tk = hang_cho[r].pop(0)
            ten = tk["ten_dang_nhap"]
            if ten.lower() in self.tk_sai_rule:
                continue
            if self._loai_neu_trung_ten_nv(tk):
                continue
            if not self.che_do_test and da_xong_hom_nay(ten_round(ten, r)):
                continue
            choi.append(tv_theo_tk.setdefault(ten.lower(), ThanhVien(tk)))
        return choi

    def _lay_thanh_vien_nhom(self, hang_cho, r, ca_nhom, n_mot_nhom):
        """
        Round sau của cùng một nhóm: lấy đúng các tài khoản nhóm đã đi round trước (theo thứ tự nhóm), không để acc
        còn dở ở đầu hàng chờ (vd. round 3 của nhóm trước) chen vào. Thiếu người thì người gọi bù từ đầu hàng chờ.
        """
        choi = []
        for tv in ca_nhom:
            if len(choi) >= n_mot_nhom:
                break
            tk = next((t for t in hang_cho[r] if t["ten_dang_nhap"].lower() == tv.tk.lower()), None)
            if tk is None:
                continue
            hang_cho[r].remove(tk)
            if tv.tk.lower() in self.tk_sai_rule:
                continue
            if not self.che_do_test and da_xong_hom_nay(ten_round(tk["ten_dang_nhap"], r)):
                continue
            choi.append(tv)
        return choi

    def _bo_sai_rule(self, thanh_vien):
        return [tv for tv in thanh_vien if tv.tk.lower() not in self.tk_sai_rule]

    # ---------- một round ----------

    def _bo_acc_chinh_train(self, thanh_vien):
        """Tách acc chính đang online train ra khỏi nhóm đi phó bản."""
        from giao_acc_chinh import ten_nhan_vat_acc_chinh_online, tk_acc_chinh_bo_pho_ban
        khoa_tk = tk_acc_chinh_bo_pho_ban()
        if not khoa_tk:
            return thanh_vien
        pb = [tv for tv in thanh_vien if tv.tk.lower() != khoa_tk]
        if len(pb) < len(thanh_vien):
            self.in_log(f"Acc chính {ten_nhan_vat_acc_chinh_online()} đang online, không đưa vào nhóm phó bản")
        return pb

    def _danh_sach_moi_nhom(self, thanh_vien):
        from giao_acc_chinh import ten_nhan_vat_acc_chinh_online
        acc = ten_nhan_vat_acc_chinh_online()
        khoa_acc = chuan_hoa(acc) if acc else ""
        return [tv.ten for tv in thanh_vien if chuan_hoa(tv.ten) != khoa_acc]

    def _round(self, so_nhom, r, thanh_vien):
        """Trả về các thành viên còn dùng được (bỏ tài khoản đăng nhập thất bại)."""
        mo_ta = f"Nhóm {so_nhom} round {r + 1}"
        for tv in thanh_vien:
            tv.ten = ten_round(tv.tk, r)
        thanh_vien = self._bo_acc_chinh_train(thanh_vien)
        if not thanh_vien:
            self.in_log(f"{mo_ta}: không còn ai đi phó bản (acc chính đang train)")
            return []
        self.bao_trang_thai(f"{mo_ta}: đăng nhập {', '.join(tv.ten for tv in thanh_vien)}")
        self.in_log(f"{mo_ta}: đăng nhập {', '.join(tv.ten for tv in thanh_vien)}")
        # Giữ đủ danh sách đã xếp (vd 4). Đăng nhập hỏng / diss không rút xuống 3 người rồi đi phó bản.
        self._dang_nhap(thanh_vien)
        if not any(getattr(tv, "game", None) for tv in thanh_vien):
            return []
        return self._di_round(mo_ta, thanh_vien)

    def _di_round(self, mo_ta, thanh_vien):
        """Cả nhóm đã trong game (tv.game, tv.ten): lập nhóm, đi phó bản, về thành, giao dịch."""
        truong = next((tv for tv in thanh_vien if getattr(tv, "game", None)), None)
        if truong is None:
            self.in_log(f"{mo_ta}: không có ai trong game, bỏ round")
            return []
        chua = [tv for tv in thanh_vien if not getattr(tv, "game", None)
                or not san_sang_di_pho_ban(tv.game, tv.ten, tv.tk, self.in_log, self.dung.is_set)]
        if chua:
            self.in_log(f"{mo_ta}: {', '.join(tv.ten for tv in chua)} chưa nhận tiền / nhận đồ / nâng cấp "
                        "hoặc còn ở Địa Phủ, chưa bật phó bản")
            co = {tv.tk.lower() for tv in self._bo_dang_nhap}
            for tv in thanh_vien:
                if tv.tk.lower() not in co:
                    self._bo_dang_nhap.append(tv)
                    co.add(tv.tk.lower())
            return []
        doi_vien = [tv for tv in thanh_vien if tv is not truong]
        self._ghi_truong_nhom(truong)
        for tv in thanh_vien:
            so_tui_do.ghi_chua_ro(tv.tk, tv.ten)
        self.pid_dieu_khien = {tv.pid for tv in thanh_vien}
        khoa_doi = [chuan_hoa(tv.ten) for tv in thanh_vien]
        for tv in thanh_vien:
            if not getattr(tv, "game", None):
                continue
            self._cho(lambda: self._doc(tv), 60)
            tv.anh_tui = anh_tui_goc(tv.ten, tv.game.lua)
            self._roi_nhom_neu_sai(tv, khoa_doi, self.in_log)
            if la_dai_ly((self._doc(tv) or {}).get("map")):
                NhanDoTanThu(tv.game, tv.ten, self.in_log, self.dung.is_set, lambda _: None).hoi_mau()
        self._tat_auto(thanh_vien)
        self._lam_moi_cau_hinh_moi_nhom(truong, thanh_vien)
        self.pid_dieu_khien = set()

        self.bao_trang_thai(f"{mo_ta}: chờ {truong.ten} mời nhóm")
        if not self._cho_du_nhom_truoc_pb(mo_ta, truong, thanh_vien, khoa_doi):
            self.in_log(f"{mo_ta}: chưa lập được nhóm {len(thanh_vien)} người, bỏ qua round")
            self._ghi_so_tui(thanh_vien, mo_ta)
            return [tv for tv in thanh_vien if tv.game]

        dich = self._bat_pho_ban(thanh_vien, truong)
        self.thanh_vien_dang_pb = thanh_vien
        self.bao_trang_thai(f"{mo_ta}: đang đi phó bản (trưởng nhóm {truong.ten})")
        if self.che_do_test:
            che_do_pb = f"chờ xong lượt {'Sát Tinh' if self.chi_sat_tinh else 'PMP'} thứ {dich}"
        elif self.chi_sat_tinh:
            che_do_pb = "đi Sát Tinh tới khi NPC báo hết lượt rồi sang round tiếp"
        else:
            che_do_pb = "chờ hết lượt PMP và Sát Tinh"
        self.in_log(f"{mo_ta}: bật Auto + Phó bản, trưởng nhóm {truong.ten}, {che_do_pb}")
        try:
            bo_qua = self._cho_xong_pho_ban(thanh_vien, truong, dich, mo_ta)
        finally:
            self.thanh_vien_dang_pb = None

        self.pid_dieu_khien = {tv.pid for tv in thanh_vien if tv.pid}
        self._tat_auto(thanh_vien)
        dat_chan_vong_moi(False)
        co_sat_tinh = self.chi_sat_tinh or not self.che_do_test
        if co_sat_tinh and self._o_lac_duong(thanh_vien):
            # Round kết thúc bằng Sát Tinh: game trả cả đội ra Lạc Dương cạnh NPC, giao dịch luôn ở đó, khỏi về thành.
            self.in_log(f"{mo_ta}: cả đội đang ở {MAP_LAC_DUONG}, không về {MAP_DAI_LY}")
        else:
            self.bao_trang_thai(f"{mo_ta}: về {MAP_DAI_LY}")
            self._ve_dai_ly(thanh_vien)
        doi_giao = self._doi_vien_giao_khi_bo_qua(mo_ta, truong, thanh_vien) if bo_qua else doi_vien
        if (self.chuyen_do or bo_qua) and doi_giao:
            doi_giao = self._doi_vien_co_do(doi_giao, mo_ta)
        if (self.chuyen_do or bo_qua) and doi_giao:
            self.bao_trang_thai(f"{mo_ta}: chuyển đồ cho {truong.ten}")
            self.dung.wait(GIAY_CHO_LOAD_TRUOC_GIAO_DICH)
            self._kiem_tra_dung()
            self._tap_trung(doi_giao, truong, mo_ta)
            for tv in doi_giao:
                self._chuyen_do(tv, truong, mo_ta)
        self._ghi_so_tui(thanh_vien, mo_ta)
        self.in_log(f"{mo_ta}: xong")
        return thanh_vien

    def _ghi_so_tui(self, thanh_vien, mo_ta):
        """Sổ túi đồ cho Giao dịch cho acc chính: số ô đồ còn lại của từng người sau khi giao cho trưởng nhóm."""
        co_do = []
        for tv in thanh_vien:
            if not (tv.game and tv.ten):
                continue
            try:
                muc = so_tui_do.ghi_so_o(tv.tk, tv.ten, doc_tui(tv.game.lua))
            except (LoiLua, OSError):
                continue
            if muc.get("so_o"):
                co_do.append(f"{tv.ten} {muc['so_o']} ô")
        if co_do:
            self.in_log(f"{mo_ta}: sổ túi đồ ghi còn đồ giao cho acc chính: {', '.join(co_do)}")

    @staticmethod
    def _ghi_truong_nhom(truong):
        """Nhóm có người bù vào thì trưởng nhóm không cố định: ghi lại để Giao dịch cho acc chính tìm đến."""
        ds = cau_hinh.chung()["xv_truong_nhom"]
        if [truong.tk, truong.ten] not in ds:
            cau_hinh.dat_chung({"xv_truong_nhom": ds + [[truong.tk, truong.ten]]})

    def _doc(self, tv):
        try:
            return tv.game.thong_tin()
        except (LoiLua, OSError, IndexError, ValueError):
            return None

    def _dang_nhap(self, thanh_vien, giu_them=()):
        cai_dat = cau_hinh.doc_tai_khoan()
        self._gan_game(thanh_vien, giu_them=giu_them)
        for tv in thanh_vien:
            if tv.hwnd and tv.ten:
                try:
                    tt = Game(tv.hwnd).thong_tin()
                except (LoiLua, OSError):
                    tt = None
                if tt and chuan_hoa(tt["ten"]) == chuan_hoa(tv.ten):
                    self.in_log(f"{tv.ten}: dùng lại client đang online, không đăng nhập lại")
        cac_luong = self._chay_luong_vao(thanh_vien, cai_dat)
        thieu = [(tv, l) for tv, l in cac_luong if not l.thanh_cong and l.thieu_nhan_vat is not None]
        if thieu:
            self._tao_nhan_vat_thieu(thieu)
            lai = dict(self._chay_luong_vao([tv for tv, _ in thieu], cau_hinh.doc_tai_khoan()))
            cac_luong = [(tv, lai.get(tv, l)) for tv, l in cac_luong]
        con = []
        for tv, luong in cac_luong:
            if luong.thanh_cong and luong.game:
                tv.game, tv.hwnd = luong.game, luong.game.lua.hwnd
                con.append(tv)
            else:
                if luong.sai_rule:
                    self._danh_dau_sai_rule(tv.tk, luong.sai_rule)
                elif luong.sai_tai_khoan:
                    self._loai_tai_khoan(tv.tk, "game báo sai tài khoản/mật khẩu")
                elif luong.thieu_nhan_vat is not None and self._loai_neu_trung_ten_nv(tv.tai_khoan):
                    pass
                else:
                    self.in_log(f"Bỏ tài khoản {tv.tk}: đăng nhập {tv.ten} thất bại nhiều lần (xem log Đăng nhập)")
                    self._bo_dang_nhap.append(tv)
                    if luong.pid:
                        thoat_ve_chon_may_chu(luong.pid, self.in_log, self.dung.is_set)
                tv.game = None
                # Client vẫn mở (đã về chọn máy chủ) thì giữ hwnd để tài khoản khác dùng lại.
                self._nha_client(tv, next((c["hwnd"] for c in tim_cua_so_game()
                                           if luong.pid and c["pid"] == luong.pid), None))
        return con

    def _chay_luong_vao(self, thanh_vien, cai_dat):
        """Đăng nhập cùng lúc các thành viên vào nhân vật round của họ; trả về [(thành viên, luồng đã xong)]."""
        cac_luong = []
        for tv in thanh_vien:
            luong = LuongVaoNhanVat(dict(tv.tai_khoan, nhan_vat=tv.ten), cai_dat, self.hang_doi, tv.hwnd)
            cac_luong.append((tv, luong))
            self.cac_luong_con.append(luong)
            luong.start()
        while any(l.is_alive() for _, l in cac_luong):
            if self.dung.is_set():
                for _, l in cac_luong:
                    l.dung.set()
            time.sleep(1)
        for _, luong in cac_luong:
            self.cac_luong_con.remove(luong)
        self._kiem_tra_dung()
        return cac_luong

    def _tao_nhan_vat_thieu(self, thieu):
        """
        Sổ ghi đã tạo nhưng tài khoản không có nhân vật round (bị xóa / server reset): tạo lại + nhận đồ tân thủ ngay
        trên client đó (giữ game ở màn chọn nhân vật cho lần đăng nhập lại).
        """
        cai_dat = cau_hinh.doc_tai_khoan()
        cac_luong = []
        for tv, luong_vao in thieu:
            ten = cac_ten_nhan_vat(tv.tk, SO_ROUND_TOI_DA)
            r = next((i for i in range(SO_ROUND_TOI_DA) if chuan_hoa(ten_round(tv.tk, i)) == chuan_hoa(tv.ten)), 0)
            self.in_log(f"{tv.tk}: không có nhân vật {tv.ten} (đang có: "
                        f"{', '.join(luong_vao.thieu_nhan_vat) or 'không có nhân vật nào'}) — tạo {', '.join(ten[:r + 1])} "
                        "+ nhận đồ tân thủ")
            hwnd = next((c["hwnd"] for c in tim_cua_so_game() if luong_vao.pid and c["pid"] == luong_vao.pid), tv.hwnd)
            luong = LuongTaoNhanVat([tv.tai_khoan], cai_dat, {"so_nhan_vat": r + 1, "nhan_do_tan_thu": True,
                                                                "dung_ten": True},
                                    self.hang_doi, hwnd=hwnd, giu_game=True)
            cac_luong.append((tv, luong))
            self.cac_luong_con.append(luong)
            luong.start()
        while any(l.is_alive() for _, l in cac_luong):
            if self.dung.is_set():
                for _, l in cac_luong:
                    l.dung.set()
            self.pid_dieu_khien |= {l.pid for _, l in cac_luong if l.pid}
            time.sleep(1)
        for tv, luong in cac_luong:
            self.cac_luong_con.remove(luong)
            tv.hwnd = luong.game.lua.hwnd if luong.pid and luong.game and con_chay(luong.pid) else None
            if luong.sai_rule:
                self._danh_dau_sai_rule(tv.tk, luong.sai_rule)
        self._kiem_tra_dung()

    def _nha_client(self, tv, hwnd):
        """Thành viên bị bỏ: client (nếu còn) đưa vào danh sách dùng lại, thành viên không giữ nó nữa."""
        tv.hwnd = None
        if hwnd and hwnd not in self.cac_hwnd:
            self.cac_hwnd.append(hwnd)

    def _tat_auto(self, thanh_vien):
        def sua(cai_dat):
            cai_dat["bat_auto"] = False
            cai_dat["bat_chuyen_sinh"] = False
            cai_dat["pho_ban_pmp"] = dict(cai_dat_pmp(cai_dat), bat=False, xoay_vong=False)
        for tv in thanh_vien:
            cau_hinh.sua_nhan_vat(tv.ten, sua)

    def _du_nhom(self, truong, thanh_vien):
        if not getattr(truong, "game", None):
            return False
        try:
            trong = [chuan_hoa(t) for t in doc_nhom(truong.game.lua)["thanh_vien"]]
        except (LoiLua, OSError, ValueError):
            return False
        can = len(thanh_vien)
        return bool(trong) and len(trong) == can and trong[0] == chuan_hoa(truong.ten) \
            and all(chuan_hoa(tv.ten) in trong for tv in thanh_vien) \
            and all(self._tv_dang_choi(tv) for tv in thanh_vien)

    @staticmethod
    def _roi_nhom_neu_sai(tv, khoa_doi, in_log=None):
        """Rời nhóm cũ / nhóm một mình không phải đội round này."""
        try:
            nhom_cu = [chuan_hoa(t) for t in doc_nhom(tv.game.lua)["thanh_vien"]]
        except (LoiLua, OSError, ValueError):
            return
        if not nhom_cu:
            return
        if nhom_cu[0] != khoa_doi[0] or any(t not in khoa_doi for t in nhom_cu):
            if in_log:
                in_log(f"{tv.ten}: rời nhóm cũ ({', '.join(nhom_cu)})")
            tv.game.lua.chay("Player:LeaveTeam()")

    def _thieu_nhom(self, truong, thanh_vien):
        try:
            da_pt = {chuan_hoa(t) for t in doc_nhom(truong.game.lua)["thanh_vien"]}
        except (LoiLua, OSError, ValueError):
            return list(thanh_vien)
        return [tv for tv in thanh_vien if chuan_hoa(tv.ten) not in da_pt]

    def _lam_moi_cau_hinh_moi_nhom(self, truong, thanh_vien):
        cau_hinh.dat_chung({"bat_moi_nhom": True, "truong_nhom": truong.ten, "bat_moi_nhan_vat_auto": False,
                            "danh_sach_moi": self._danh_sach_moi_nhom(thanh_vien)})

    def _dam_bao_nhom_pb(self, mo_ta, truong, thanh_vien, khoa_doi):
        """Giữa chừng phó bản: acc diss / vào lại thì ghép lại PT với trưởng nhóm round."""
        if len(thanh_vien) <= 1 or not self._tv_dang_choi(truong):
            return
        # Đọc danh sách PT một lần: đọc nhiều lần lúc đang chuyển map (vd GAuto vào Tặc Khấu doanh địa) thì lần đầu
        # có thể trống, lần sau đủ — báo «nhóm chưa đúng» sai.
        try:
            ds = doc_nhom(truong.game.lua)["thanh_vien"]
        except (LoiLua, OSError, ValueError):
            return
        trong = [chuan_hoa(t) for t in ds]
        if trong and trong[0] == chuan_hoa(truong.ten) and all(chuan_hoa(tv.ten) in trong for tv in thanh_vien):
            return
        thieu = [tv for tv in thanh_vien if chuan_hoa(tv.ten) not in trong]
        bay_gio = time.time()
        if bay_gio - getattr(self, "_luc_log_thieu_nhom", 0) >= 30:
            self._luc_log_thieu_nhom = bay_gio
            if thieu:
                ten_thieu = ", ".join(tv.ten for tv in thieu)
                self.in_log(f"{mo_ta}: nhóm chưa đủ, thiếu {ten_thieu} — bật mời lại")
            else:
                self.in_log(f"{mo_ta}: nhóm chưa đúng (trưởng PT {ds[0] if ds else '?'}, cần {truong.ten}) "
                            "— rời PT để ghép lại")
        for tv in thanh_vien:
            if self._tv_dang_choi(tv):
                self._roi_nhom_neu_sai(tv, khoa_doi, self.in_log)
        self._lam_moi_cau_hinh_moi_nhom(truong, thanh_vien)

    def _cap_nhat_hwnd_tv(self, tv):
        """Client còn process nhưng hwnd cũ (GAuto ẩn / đổi handle) — gắn lại, tránh coi là đã tắt."""
        pid = None
        if tv.game:
            try:
                pid = tv.game.lua.pid
            except (LoiLua, OSError, AttributeError):
                pid = None
        if pid and con_chay(pid):
            if tv.hwnd and win32gui.IsWindow(tv.hwnd):
                return True
            hwnd = tim_hwnd_chinh_game_pid(pid)
            if hwnd:
                tv.hwnd = hwnd
                try:
                    tv.game = Game(hwnd)
                except (LoiLua, OSError):
                    pass
                return True
        hwnd = tim_hwnd_cho_thanh_vien(tv.tk, tv.ten)
        if hwnd and win32gui.IsWindow(hwnd):
            tv.hwnd = hwnd
            try:
                tv.game = Game(hwnd)
            except (LoiLua, OSError):
                return False
            return True
        return bool(tv.pid and con_chay(tv.pid) and tv.hwnd and win32gui.IsWindow(tv.hwnd))

    def _tv_dang_choi(self, tv):
        if not self._cap_nhat_hwnd_tv(tv):
            tv.xv_luc_thong_tin_fail = None
            return False
        try:
            co_tt = bool(self._doc(tv))
        except (LoiLua, OSError):
            co_tt = False
        return tv_con_trong_game(tv, co_tt, time.time())

    def _cho_du_nhom_truoc_pb(self, mo_ta, truong, thanh_vien, khoa_doi):
        """Chờ đủ N người trong nhóm trước khi bật phó bản; acc diss thì đăng nhập lại."""
        can = len(thanh_vien)
        if can <= 1:
            return True
        self.in_log(f"{mo_ta}: cần {can} người trong nhóm trước khi đi phó bản")
        self._dang_cho_du_nhom = True
        try:
            return self._cho_du_nhom(mo_ta, truong, thanh_vien, khoa_doi, can)
        finally:
            self._dang_cho_du_nhom = False

    def _cho_du_nhom(self, mo_ta, truong, thanh_vien, khoa_doi, can):
        lan_dn = 0
        while not self.dung.is_set():
            if self.yeu_cau_nhom_tiep.is_set():
                self.yeu_cau_nhom_tiep.clear()
                self.in_log(f"{mo_ta}: bấm Nhóm tiếp theo khi đang chờ lập nhóm — bỏ round này")
                return False
            if self._du_nhom(truong, thanh_vien):
                try:
                    ds = doc_nhom(truong.game.lua)["thanh_vien"]
                    self.in_log(f"{mo_ta}: nhóm đủ {len(ds)} người ({', '.join(ds)})")
                except (LoiLua, OSError, ValueError):
                    self.in_log(f"{mo_ta}: nhóm đủ {len(thanh_vien)} người")
                return True
            offline = [tv for tv in thanh_vien if not self._tv_dang_choi(tv)]
            if offline and lan_dn % 4 == 0:
                self.in_log(f"{mo_ta}: thiếu {len(offline)}/{can} trong game "
                            f"({', '.join(tv.ten for tv in offline)}), đăng nhập lại")
                con = self._dang_nhap(offline, giu_them=[tv.hwnd for tv in thanh_vien])
                for tv in con:
                    self._cho(lambda t=tv: self._doc(t), 60)
                    tv.anh_tui = anh_tui_goc(tv.ten, tv.game.lua)
                    self._roi_nhom_neu_sai(tv, khoa_doi, self.in_log)
                if con:
                    self._lam_moi_cau_hinh_moi_nhom(truong, thanh_vien)
                if con:
                    truong = next((tv for tv in thanh_vien if tv in con), truong)
            lan_dn += 1
            self.dung.wait(GIAY_KIEM_TRA)
        return False

    def _bat_pho_ban(self, thanh_vien, truong):
        """Bật Auto + Phó bản cho cả đội. Trả về số lượt PMP của trưởng nhóm cần đạt (chế độ test), None nếu chờ hết lượt."""
        dich = None
        dem_truong = hom_nay(cai_dat_pmp(cau_hinh.cua_nhan_vat(truong.ten)))
        if self.che_do_test:
            # Test + chỉ Sát Tinh: 1 vòng Sát Tinh; test thường: 1 vòng PMP.
            dich = dem_truong["st_vong" if self.chi_sat_tinh else "so_vong"] + 1
        chi_st = self.chi_sat_tinh
        sat_tinh = self.chi_sat_tinh or not self.che_do_test
        for tv in thanh_vien:
            def sua(cai_dat, la_truong=tv is truong, ten_nv=tv.ten):
                # xoay_vong: hết lượt thì luồng PMP không bật chuyển sinh (kẻo dịch chuyển đi trước khi giao dịch).
                pmp = dict(cai_dat_pmp(cai_dat), bat=True, sat_tinh=sat_tinh, chi_sat_tinh=chi_st, xoay_vong=True)
                if not chi_st and not self.che_do_test:
                    dem = hom_nay(pmp)
                    if dem["het_luot"] and dem.get("st_vong", 0) > 0 and not dem.get("st_het"):
                        hn = dict(pmp.get("hom_nay") or dem)
                        hn["het_luot"] = False
                        pmp["hom_nay"] = hn
                        if la_truong:
                            self.in_log(
                                f"[Xoay vòng] {tv.ten}: bỏ cờ hết lượt PMP thường ({dem['so_vong']} vòng PMP, "
                                f"{dem['st_vong']} vòng ST) — ưu tiên PMP trước Sát Tinh"
                            )
                pmp["so_vong"] = dich if (la_truong and dich and not chi_st) else 0
                cai_dat["pho_ban_pmp"] = pmp
                cai_dat["bat_auto"] = chuan_hoa(ten_nv) not in NV_USER_TAT_AUTO
                cai_dat["bat_chuyen_sinh"] = False
                cai_dat["chien_dau"] = dict(cai_dat.get("chien_dau") or {}, bat=True)
            cau_hinh.sua_nhan_vat(tv.ten, sua)
        return dich

    def _dat_chay_pb(self, thanh_vien, bat):
        """Bật / tắt Auto + Phó bản, giữ bộ đếm và cờ xoay vòng (tạm dừng khi thiếu người)."""
        def sua(cai_dat, ten_nv):
            cai_dat["pho_ban_pmp"] = dict(cai_dat_pmp(cai_dat), bat=bat)
            if not bat:
                cai_dat["bat_auto"] = False
            elif chuan_hoa(ten_nv) in NV_USER_TAT_AUTO:
                cai_dat["bat_auto"] = False
            else:
                cai_dat["bat_auto"] = True
        for tv in thanh_vien:
            if tv.ten:
                cau_hinh.sua_nhan_vat(tv.ten, lambda c, t=tv.ten: sua(c, t))

    def _xong_pho_ban(self, truong, dich):
        pmp = cai_dat_pmp(cau_hinh.cua_nhan_vat(truong.ten))
        dem = hom_nay(pmp)
        if dich and self.chi_sat_tinh:
            return dem["st_vong"] >= dich or dem["st_het"]
        if dich:
            return dem["so_vong"] >= dich or dem["het_luot"]
        if self.chi_sat_tinh:
            # Chỉ sang round tiếp khi NPC báo hết lượt Sát Tinh hôm nay (đủ 20 vòng).
            return dem["st_het"]
        # Hết lượt PMP/Sát Tinh thì luồng PMP tự tắt Phó bản (_xong_pho_ban_hom_nay).
        return not pmp["bat"] and (dem["st_het"] or dem["het_luot"])

    def _cho_xong_pho_ban(self, thanh_vien, truong, dich, mo_ta):
        """True nếu dừng giữa chừng vì bấm Nhóm tiếp theo."""
        dang_vao_lai = {}
        khoa_doi = [chuan_hoa(tv.ten) for tv in thanh_vien]
        qua_ngay = {}
        khung_at_da_bao = None
        bo_qua = False
        self._pb_dung_vi_thieu = False
        while not self._xong_pho_ban(truong, dich):
            self._kiem_tra_dung()
            if self.yeu_cau_nhom_tiep.is_set():
                self.yeu_cau_nhom_tiep.clear()
                self.in_log(f"{mo_ta}: bấm Nhóm tiếp theo — dừng phó bản, giao dịch cho {truong.ten} rồi sang "
                            "round / nhóm kế tiếp")
                bo_qua = True
                break
            if self._dung_pb_vi_qua_ngay(mo_ta, truong, qua_ngay):
                break
            if self.yeu_cau_giao_dich.is_set():
                self.yeu_cau_giao_dich.clear()
                self._giao_dich_giua_chung(thanh_vien, truong, mo_ta)
            test_boss = self.yeu_cau_test_boss.is_set()
            if test_boss:
                self.yeu_cau_test_boss.clear()
            self._xu_ly_boss(thanh_vien, truong, mo_ta, test=test_boss)
            # Khung Ác Tặc: luồng nhân vật tự bỏ dở phó bản đi Ác Tặc rồi quay lại, ở đây chỉ chờ (không tính kẹt).
            at = cai_dat_ac_tac()
            khung_at = khung_hien_tai(at)
            nhom_at = nguoi_nhan_khung(khung_at) if khung_at is not None else None
            if khung_at is not None and ac_tac_dang_bat(at) and nhom_at and khung_at != khung_at_da_bao:
                khung_at_da_bao = khung_at
                if chuan_hoa(nhom_at) == chuan_hoa(truong.ten):
                    self.in_log(f"{mo_ta}: khung {MO_TA_AC_TAC} {mo_ta_khung(khung_at, at)} — nhóm đi "
                                f"{MO_TA_AC_TAC}, hết giờ thì đi tiếp phó bản")
                else:
                    self.in_log(f"{mo_ta}: khung {MO_TA_AC_TAC} {mo_ta_khung(khung_at, at)} đã do nhóm "
                                f"{nhom_at} đi — nhóm này tiếp tục phó bản")
            self._dam_bao_nhom_pb(mo_ta, truong, thanh_vien, khoa_doi)
            # Diss / tắt game / kẹt màn đăng nhập: mở client và đăng nhập lại, không đi tiếp khi thiếu người.
            for tv in thanh_vien:
                luong = dang_vao_lai.get(tv.tk)
                if luong is not None:
                    if luong.is_alive():
                        continue
                    del dang_vao_lai[tv.tk]
                    self.cac_luong_con.remove(luong)
                    if luong.thanh_cong and luong.game:
                        tv.game, tv.hwnd = luong.game, luong.game.lua.hwnd
                        self.in_log(f"{mo_ta}: {tv.ten} đã vào lại game")
                        self._roi_nhom_neu_sai(tv, khoa_doi, self.in_log)
                        self._lam_moi_cau_hinh_moi_nhom(truong, thanh_vien)
                    continue
                if self._tv_dang_choi(tv):
                    continue
                self.in_log(f"{mo_ta}: {tv.ten} không còn trong game, mở lại và đăng nhập")
                luong = LuongVaoNhanVat(dict(tv.tai_khoan, nhan_vat=tv.ten), cau_hinh.doc_tai_khoan(),
                                        self.hang_doi, tv.hwnd)
                dang_vao_lai[tv.tk] = luong
                self.cac_luong_con.append(luong)
                luong.start()
            offline = [tv for tv in thanh_vien if not self._tv_dang_choi(tv)]
            if offline:
                if not self._pb_dung_vi_thieu:
                    self._pb_dung_vi_thieu = True
                    self.in_log(f"{mo_ta}: thiếu {len(offline)}/{len(thanh_vien)} "
                                f"({', '.join(tv.ten for tv in offline)}) — tạm dừng phó bản đến khi đủ người")
                    self._dat_chay_pb(thanh_vien, False)
            elif self._pb_dung_vi_thieu and self._du_nhom(truong, thanh_vien):
                self._pb_dung_vi_thieu = False
                self.in_log(f"{mo_ta}: đủ {len(thanh_vien)} người, đi tiếp phó bản")
                self._dat_chay_pb(thanh_vien, True)
            self.dung.wait(GIAY_KIEM_TRA)
        self.yeu_cau_giao_dich.clear()
        self.yeu_cau_nhom_tiep.clear()
        self.yeu_cau_test_boss.clear()
        for luong in dang_vao_lai.values():
            luong.dung.set()
        return bo_qua

    def _doi_vien_giao_khi_bo_qua(self, mo_ta, truong, thanh_vien):
        """Bấm Nhóm tiếp theo: kiểm tra đủ thành viên trong game; chỉ đội viên còn trong game giao đồ cho trưởng nhóm."""
        if not self._tv_dang_choi(truong):
            self.in_log(f"{mo_ta}: trưởng nhóm {truong.ten} không còn trong game, bỏ qua giao dịch")
            return []
        doi_vien = [tv for tv in thanh_vien if tv is not truong]
        con = [tv for tv in doi_vien if self._tv_dang_choi(tv)]
        thieu = [tv.ten for tv in doi_vien if tv not in con]
        if thieu:
            self.in_log(f"{mo_ta}: {len(con) + 1}/{len(thanh_vien)} thành viên trong game, thiếu {', '.join(thieu)} — "
                        f"chỉ người còn trong game giao dịch cho {truong.ten}")
        else:
            self.in_log(f"{mo_ta}: đủ {len(thanh_vien)}/{len(thanh_vien)} thành viên, giao dịch cho {truong.ten}")
        return con

    @staticmethod
    def _tam_dung_auto(thanh_vien):
        return tam_dung_auto([tv.ten for tv in thanh_vien])

    @staticmethod
    def _bat_lai_auto(da_luu):
        bat_lai_auto(da_luu)

    def _nen_dung_boss(self):
        if self.dung.is_set():
            raise _Dung()
        return False

    def _tv_chet(self, tv):
        tt = self._doc(tv)
        if tt and tt["hp"] <= 0:
            return True
        try:
            return tv.game.lua.chay('return tostring(IsWindowShow("Relive"))') == b"true"
        except (LoiLua, OSError, AttributeError):
            return False

    def _hoi_sinh_roi_dia_phu(self, tv):
        """Chết: Đầu thai (về Địa Phủ) rồi Mạnh Bà chọn Đại Lý."""
        if not self._tv_chet(tv):
            if la_dia_phu((self._doc(tv) or {}).get("map")):
                roi_dia_phu(tv.game, tv.ten, self.in_log, self.dung.is_set)
            return
        self.in_log(f"[Boss] {tv.ten} bị giết, bấm hồi sinh rồi về {MAP_DAI_LY}")
        try:
            tv.game.lua.chay("Player:SendReliveMessage_OutGhost()")
        except (LoiLua, OSError):
            return
        self._cho(lambda: (self._doc(tv) or {}).get("hp", 0) > 0 or la_dia_phu((self._doc(tv) or {}).get("map")), 30)
        if la_dia_phu((self._doc(tv) or {}).get("map")):
            roi_dia_phu(tv.game, tv.ten, self.in_log, self.dung.is_set)

    def _pb_boss(self, truong):
        pb = PhoBanPMP(truong.game, self.in_log)
        pb.ten = truong.ten
        pb.nen_dung = self._nen_dung_boss
        pb.het_han_vong = time.time() + 180
        pb.che_do = "ac_tac"
        return pb

    def _dang_theo(self, tv):
        try:
            return tv.game.lua.chay(MA_DANG_THEO_DOI) == b"1"
        except (LoiLua, OSError, AttributeError):
            return False

    def _bam_theo_doi_boss(self, thanh_vien, truong):
        try:
            truong.game.lua.chay(MA_THEO_DOI)
        except (LoiLua, OSError):
            pass
        for tv in thanh_vien:
            if tv is not truong and getattr(tv, "game", None):
                dong_y_theo_doi_popup(tv.game)

    def _cho_ca_doi_theo_boss(self, thanh_vien, truong, giay=45):
        """Mời Theo đội đến khi mọi đội viên đang ở Đại Lý, còn sống và đang theo. Trả về người chưa theo."""
        het = time.time() + giay
        luc_moi = 0.0
        while True:
            self._kiem_tra_dung()
            chua = []
            for tv in thanh_vien:
                if tv is truong or not getattr(tv, "game", None):
                    continue
                tt = self._doc(tv)
                o_dai_ly = bool(tt) and la_dai_ly(tt.get("map")) and (tt.get("hp") or 0) > 0
                if not o_dai_ly or not self._dang_theo(tv):
                    chua.append(tv)
                    dong_y_theo_doi_popup(tv.game)
            if not chua:
                self.in_log(f"[Boss] cả đội đang theo {truong.ten}")
                return []
            if time.time() - luc_moi >= 3:
                luc_moi = time.time()
                self._bam_theo_doi_boss(thanh_vien, truong)
                self.in_log(f"[Boss] {truong.ten} mời Theo đội, chưa theo: {', '.join(tv.ten for tv in chua)}")
            if time.time() >= het:
                return chua
            self.dung.wait(1)

    def _thieu_map_boss(self, thanh_vien, ten_map, bo_qua_khi_chua_doc=False):
        thieu = []
        for tv in thanh_vien:
            if not getattr(tv, "game", None):
                continue
            tt = self._doc(tv)
            if not tt or not tt.get("map"):
                if not bo_qua_khi_chua_doc:
                    thieu.append(tv)
                continue
            if not boss.cung_ten_map(tt.get("map"), ten_map):
                thieu.append(tv)
        return thieu

    def _chon_dong_boss(self, pb, dong):
        pb._chon(dong)
        self.dung.wait(0.6)

    def _dua_toi_map_boss(self, thanh_vien, truong, ten_map):
        """Về Đại Lý, chờ cả đội Theo đội, rồi đội trưởng mới chọn map. True khi cả đội đã sang."""
        for lan in range(2):
            self._kiem_tra_dung()
            self._ve_dai_ly(thanh_vien)
            chua = self._cho_ca_doi_theo_boss(thanh_vien, truong)
            if chua:
                self.in_log(f"[Boss] {', '.join(tv.ten for tv in chua)} chưa Theo đội, "
                            f"{'mời lại' if lan == 0 else 'không chọn map một mình'}")
                if lan == 0:
                    continue
                return False
            self.in_log(f"[Boss] {truong.ten} nói chuyện {NPC_DI_CHUYEN}, Bản Đồ BOOS VIP, rồi {ten_map}")
            pb = self._pb_boss(truong)
            pb._mo_hoi_thoai(NPC_DI_CHUYEN, XY_DI_CHUYEN_DAI_LY, (-1, -1), dan_doi=False, giu_theo=True)
            self._bam_theo_doi_boss(thanh_vien, truong)
            ht = pb._hoi_thoai()
            cac = ht[1] if ht else []
            if boss.dong_map_boss(cac, ten_map):
                self._chon_dong_boss(pb, boss.dong_map_boss(cac, ten_map))
            else:
                menu = boss.dong_menu_boss(cac)
                if not menu:
                    ds = [c[3] for c in cac if c[3]]
                    raise boss.LoiBoss(f"không thấy Bản Đồ BOOS VIP ({', '.join(ds[:6])})")
                self._chon_dong_boss(pb, menu)
                ht = pb._hoi_thoai()
                cac = ht[1] if ht else []
                dong = boss.dong_map_boss(cac, ten_map)
                if not dong and boss.dong_tiep(cac):
                    self._chon_dong_boss(pb, boss.dong_tiep(cac))
                    ht = pb._hoi_thoai()
                    cac = ht[1] if ht else []
                    dong = boss.dong_map_boss(cac, ten_map)
                if not dong:
                    ds = [c[3] for c in cac if c[3]]
                    raise boss.LoiBoss(f"không thấy map {ten_map} ({', '.join(ds[:6])})")
                self._chon_dong_boss(pb, dong)
            if not self._cho(lambda: boss.cung_ten_map((self._doc(truong) or {}).get("map"), ten_map), 60):
                raise boss.LoiBoss(f"chọn {ten_map} mà {truong.ten} chưa sang map")
            self._cho(lambda: not self._thieu_map_boss(thanh_vien, ten_map), 45)
            thieu = self._thieu_map_boss(thanh_vien, ten_map)
            if not thieu:
                self.in_log(f"[Boss] cả đội đang ở {ten_map}")
                return True
            self.in_log(f"[Boss] {', '.join(tv.ten for tv in thieu)} chưa sang {ten_map}, "
                        f"về {MAP_DAI_LY} mời Theo đội rồi đi lại")
        return False

    def _boss_chet(self, pb, ten_map, da_thay):
        try:
            bao = pb._doc_thong_bao()
        except (LoiLua, OSError):
            bao = []
        if boss.thong_bao_boss_chet(bao, ten_map):
            return True, da_thay
        try:
            quanh = [(ten, getattr(d, "hp", 1)) for ten, d in pb._quanh()]
        except Exception:
            quanh = []
        chet, thay = boss.boss_bien_mat(da_thay, quanh, ten_map)
        return chet, thay or da_thay

    def _cho_xong_boss(self, thanh_vien, truong, ten_map, moc):
        pb = self._pb_boss(truong)
        da_thay = False
        while True:
            self._kiem_tra_dung()
            if boss.den_luc_roi_boss(datetime.now(), moc):
                self.in_log(f"[Boss] tới phút thứ {boss.PHUT_ROI}, về {MAP_DAI_LY} rồi xoay vòng tiếp")
                return
            chet_ai = [tv for tv in thanh_vien if getattr(tv, "game", None) and (
                self._tv_chet(tv) or la_dia_phu((self._doc(tv) or {}).get("map")))]
            lech = [] if chet_ai else self._thieu_map_boss(thanh_vien, ten_map, bo_qua_khi_chua_doc=True)
            if chet_ai or lech:
                for tv in chet_ai:
                    self._hoi_sinh_roi_dia_phu(tv)
                if boss.den_luc_roi_boss(datetime.now(), moc):
                    self.in_log(f"[Boss] tới phút thứ {boss.PHUT_ROI}, về {MAP_DAI_LY} rồi xoay vòng tiếp")
                    return
                if lech and not chet_ai:
                    self.in_log(f"[Boss] {', '.join(tv.ten for tv in lech)} không ở {ten_map}, "
                                f"{truong.ten} về {MAP_DAI_LY} dắt cả đội lên lại")
                self._dua_toi_map_boss(thanh_vien, truong, ten_map)
                pb = self._pb_boss(truong)
                da_thay = False
                continue
            chet, da_thay = self._boss_chet(pb, ten_map, da_thay)
            if chet:
                self.in_log(f"[Boss] boss ở {ten_map} đã chết, về {MAP_DAI_LY} rồi xoay vòng tiếp")
                return
            self.dung.wait(1)

    def _xu_ly_boss(self, thanh_vien, truong, mo_ta, test=False):
        """Trong cửa sổ boss: tạm dừng phó bản, đi boss, rồi bật lại xoay vòng. Test thì đi ngay, tới map là về."""
        cd = boss.cai_dat_boss(cau_hinh.chung())
        bay = datetime.now()
        if not test and not boss.nen_di_boss(bay, cd["moc_da_xong"], cd["bat"]):
            return
        khung = None if test else boss.khung_boss(bay)
        if (not test and khung is None) or not getattr(truong, "game", None):
            return
        moc = bay.replace(second=0, microsecond=0) if test else khung[0]
        khoa = boss.khoa_moc_boss(moc)
        if test:
            self.in_log(f"{mo_ta}: [Boss test] đi thử {cd['map']} — về Đại Lý, Theo đội, Di Chuyển, tới map rồi về")
        else:
            self.in_log(f"{mo_ta}: [Boss] tới giờ {moc.strftime('%H:%M')}, map {cd['map']}")
        self.bao_trang_thai(f"{mo_ta}: {'test boss' if test else 'đi boss'} {cd['map']}")
        self.pid_dieu_khien = {tv.pid for tv in thanh_vien if getattr(tv, "pid", None)}
        self._dat_chay_pb(thanh_vien, False)
        try:
            self._ve_dai_ly(thanh_vien)
            self._dua_toi_map_boss(thanh_vien, truong, cd["map"])
            if test:
                self.in_log(f"{mo_ta}: [Boss test] đã tới {cd['map']}, về {MAP_DAI_LY} rồi xoay vòng tiếp")
            else:
                self._cho_xong_boss(thanh_vien, truong, cd["map"], moc)
            self._ve_dai_ly(thanh_vien)
            if not test:
                cau_hinh.dat_chung({"moc_boss_da_xong": khoa})
                self.in_log(f"{mo_ta}: [Boss] xong mốc {moc.strftime('%H:%M')}, tiếp tục xoay vòng phó bản")
            self._boss_loi = None
        except _Dung:
            raise
        except Exception as loi:
            chu = str(loi)
            if chu != getattr(self, "_boss_loi", None):
                self._boss_loi = chu
                self.in_log(f"{mo_ta}: [Boss] lỗi ({chu}), lát nữa thử lại")
        finally:
            self.pid_dieu_khien = set()
            if not self.dung.is_set():
                self._dat_chay_pb(thanh_vien, True)
                self.bao_trang_thai(f"{mo_ta}: đang đi phó bản (trưởng nhóm {truong.ten})")

    def _giao_dich_giua_chung(self, thanh_vien, truong, mo_ta):
        """Nút "Giao dịch ngay": tạm dừng phó bản, đội viên giao đồ mới nhặt cho trưởng nhóm rồi bật lại đi tiếp."""
        ma = self._ma_giao_ngay
        try:
            self._giao_dich_giua_chung_that(thanh_vien, truong, mo_ta)
            xong = True
        except BaseException:
            xong = False
            raise
        finally:
            if ma == self._ma_giao_ngay:
                self._giao_ngay_ok = xong
                self.giao_dich_ngay_xong.set()

    def _giao_dich_giua_chung_that(self, thanh_vien, truong, mo_ta):
        doi_vien = [tv for tv in thanh_vien if tv is not truong and self._tv_dang_choi(tv)]
        if not doi_vien or not self._tv_dang_choi(truong):
            self.in_log(f"{mo_ta}: giao dịch ngay — trưởng nhóm / đội viên chưa ở trong game, bỏ qua")
            return
        doi_vien = self._doi_vien_co_do(doi_vien, mo_ta)
        if not doi_vien:
            self.in_log(f"{mo_ta}: giao dịch ngay — không đội viên nào có đồ mới trong túi, bỏ qua (phó bản đi tiếp)")
            return
        self.in_log(f"{mo_ta}: giao dịch ngay — tạm dừng phó bản, "
                    f"{', '.join(tv.ten for tv in doi_vien)} giao đồ mới nhặt cho {truong.ten}")
        self.bao_trang_thai(f"{mo_ta}: giao dịch ngay cho {truong.ten}")
        da_luu = self._tam_dung_auto(thanh_vien)
        self.pid_dieu_khien = {tv.pid for tv in thanh_vien if tv.pid}
        try:
            self.dung.wait(GIAY_CHO_DUNG_AUTO_TRUOC_GIAO_DICH)
            self._kiem_tra_dung()
            self._tap_trung(doi_vien, truong, mo_ta)
            for tv in doi_vien:
                self._chuyen_do(tv, truong, f"{mo_ta} (giao dịch ngay)")
        finally:
            self.pid_dieu_khien = set()
            self._bat_lai_auto(da_luu)
        self.in_log(f"{mo_ta}: giao dịch ngay xong, bật lại phó bản đi tiếp")
        self.bao_trang_thai(f"{mo_ta}: đang đi phó bản (trưởng nhóm {truong.ten})")

    def _dung_pb_vi_qua_ngay(self, mo_ta, truong, qua_ngay):
        """
        Qua 0h: trưởng nhóm đang trong phó bản thì chặn vòng mới, đi nốt vòng đang dở; không ở trong phó bản / đi
        xong vòng thì True để tắt auto, giao dịch rồi làm mới danh sách và chạy lại từ nhóm 1.
        """
        if not self.chay_lai_ngay_moi or self.che_do_test or date.today() == self._ngay_luot:
            return False
        if "luc" not in qua_ngay:
            qua_ngay["luc"] = time.time()
            dat_chan_vong_moi(True)
            if dang_chay_vong(truong.ten) and la_map_trong_pho_ban((self._doc(truong) or {}).get("map")):
                self.in_log(f"{mo_ta}: qua 0h, nhóm đang trong phó bản — đi nốt vòng này rồi làm mới danh sách, "
                            "chạy lại từ nhóm 1")
                self.bao_trang_thai(f"{mo_ta}: qua 0h, đi nốt vòng phó bản đang dở")
                return False
            self.in_log(f"{mo_ta}: qua 0h, nhóm không ở trong phó bản — dừng, làm mới danh sách, chạy lại từ nhóm 1")
            return True
        if dang_chay_vong(truong.ten) and time.time() - qua_ngay["luc"] < GIAY_MOT_VONG + 60:
            return False
        self.in_log(f"{mo_ta}: đã ra khỏi phó bản sau 0h — làm mới danh sách, chạy lại từ nhóm 1")
        return True

    def _o_lac_duong(self, thanh_vien):
        """Chờ tối đa GIAY_CHO_RA_LAC_DUONG cho cả đội ra Lạc Dương (vừa xong Sát Tinh). True nếu cả đội đã ở đó."""
        het_han = time.time() + GIAY_CHO_RA_LAC_DUONG
        while True:
            self._kiem_tra_dung()
            if all(la_lac_duong((self._doc(tv) or {}).get("map")) for tv in thanh_vien):
                return True
            if time.time() >= het_han:
                return False
            self.dung.wait(1)

    def _ve_dai_ly(self, thanh_vien):
        luc_ve = {}
        het_han = time.time() + GIAY_CHO_VE_DAI_LY
        while time.time() < het_han:
            self._kiem_tra_dung()
            chua = []
            for tv in thanh_vien:
                tt = self._doc(tv)
                if tt and la_dai_ly(tt["map"]):
                    continue
                if tt and la_dia_phu(tt["map"]):
                    roi_dia_phu(tv.game, tv.ten, self.in_log, self.dung.is_set)
                    if la_dai_ly((self._doc(tv) or {}).get("map")):
                        continue
                    chua.append(tv)
                    continue
                chua.append(tv)
                if tt and time.time() - luc_ve.get(tv.tk, 0) >= GIAY_GIUA_HAI_LAN_VE_THANH:
                    luc_ve[tv.tk] = time.time()
                    try:
                        chuan_bi_ve_thanh(tv.game)
                        tv.game.lua.chay(ma_dung_ky_nang_theo_dinh_nghia(KY_NANG_VE_THANH))
                    except LoiLua:
                        pass
            if not chua:
                return
            self.dung.wait(1)
        self.in_log(f"Sau {GIAY_CHO_VE_DAI_LY} giây vẫn chưa về {MAP_DAI_LY}: "
                    + ", ".join(tv.ten for tv in thanh_vien if not la_dai_ly((self._doc(tv) or {}).get("map"))))

    def _tap_trung(self, doi_vien, truong, mo_ta):
        """Trưởng nhóm gửi vị trí cho cả đội; đội viên ở xa cùng lúc tự chạy tới (gửi lại định kỳ) để giao dịch."""
        het_han = time.time() + GIAY_TAP_TRUNG
        da_bao = False
        o_xa = []
        while time.time() < het_han:
            self._kiem_tra_dung()
            vt = self._doc(truong)
            if not vt:
                self.dung.wait(1)
                continue
            o_xa = []
            for tv in doi_vien:
                tt = self._doc(tv) if tv.game else None
                if not tt or tt["map"] != vt["map"]:
                    continue
                if math.hypot(tt["x"] - vt["x"], tt["y"] - vt["y"]) <= KHOANG_CACH_GIAO_DICH:
                    continue
                o_xa.append(tv)
                try:
                    tv.game.lua.chay(f"AutoRunToTarget({int(vt['x']) + 1}, {int(vt['y'])})")
                except (LoiLua, OSError):
                    pass
            if not o_xa:
                return
            if not da_bao:
                da_bao = True
                self.in_log(f"{mo_ta}: {truong.ten} gửi vị trí ({int(vt['x'])}, {int(vt['y'])}), "
                            f"{', '.join(tv.ten for tv in o_xa)} chạy tới để giao dịch")
            self.dung.wait(GIAY_GUI_LAI_VI_TRI)
        self.in_log(f"{mo_ta}: sau {GIAY_TAP_TRUNG} giây {', '.join(tv.ten for tv in o_xa)} vẫn chưa tới gần "
                    f"{truong.ten}")

    def _doi_vien_co_do(self, doi_vien, mo_ta):
        """Xem túi trước khi gọi đội tới giao dịch: chỉ giữ đội viên có đồ mới (so với ảnh túi gốc trong ngày)."""
        co_do = []
        for tv in doi_vien:
            if not tv.game:
                continue
            if tv.anh_tui is None and tv.ten:
                try:
                    tv.anh_tui = anh_tui_goc(tv.ten, tv.game.lua)
                except (LoiLua, OSError):
                    pass
            try:
                cac_o = o_do_moi(tv.game.lua, tv.anh_tui) if tv.anh_tui is not None else []
            except (LoiLua, OSError):
                cac_o = []
            if cac_o:
                co_do.append(tv)
            else:
                self.in_log(f"{mo_ta}: {tv.ten} không có đồ mới trong túi, khỏi giao dịch")
        if co_do:
            self.in_log(f"{mo_ta}: {', '.join(tv.ten for tv in co_do)} có đồ mới, giao dịch")
        return co_do

    def _chuyen_do(self, tv, truong, mo_ta):
        for lan in range(1, SO_LAN_THU_GIAO_DICH + 1):
            try:
                cac_o = o_do_moi(tv.game.lua, tv.anh_tui)
                if not cac_o:
                    if lan == 1:
                        self.in_log(f"{tv.ten}: không nhặt được đồ mới, khỏi giao dịch")
                    return
                self.in_log(f"{tv.ten}: có {len(cac_o)} ô đồ mới, giao dịch cho {truong.ten}")
                gd = GiaoDich(tv.game, truong.game, tv.ten, truong.ten, self.in_log, self.dung.is_set)
                try:
                    gd.chuyen(cac_o)
                finally:
                    bao_cao_giao_dich.ghi_va_bao(self.in_log, mo_ta, tv.ten, truong.ten, gd.chi_tiet)
                return
            except (LoiGiaoDich, LoiLua, OSError) as loi:
                self._kiem_tra_dung()
                if lan >= SO_LAN_THU_GIAO_DICH:
                    self.in_log(f"{tv.ten}: giao dịch cho {truong.ten} thất bại: {loi}")
                    return
                self.in_log(f"{tv.ten}: giao dịch cho {truong.ten} lỗi ({loi}), thử lại lần {lan + 1}")
            self.dung.wait(GIAY_GIUA_HAI_LAN_GIAO_DICH)
            self._kiem_tra_dung()
            self._tap_trung([tv], truong, mo_ta)
