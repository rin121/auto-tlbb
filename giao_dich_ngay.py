"""
Nút "Giao dịch ngay" khi không chạy xoay vòng: nhân vật đang chạy trong auto cùng nhóm game với một trưởng nhóm cũng
đang trong auto, túi có đồ mới nhặt (so với ảnh túi gốc trong ngày, giao_dich.anh_tui_goc) thì tạm dừng auto, chạy tới
trưởng nhóm giao đồ, xong bật lại auto như cũ. Không ai có đồ mới thì bỏ qua, không tạm dừng auto.
"""
import re
import threading
import traceback

import bao_cao_giao_dich
import cau_hinh
from auto_chuyen_sinh import chuan_hoa
from giao_dich import GiaoDich, LoiGiaoDich, o_do_moi
from lua_game import LoiLua
from moi_nhom import doc_nhom
from pho_ban_pmp import cai_dat_pmp

GIAY_CHO_DUNG_AUTO = 3
SO_LAN_THU = 3
GIAY_GIUA_HAI_LAN = 5
# Mỗi mốc: khung 50 phút — bấm Giao dịch ngay, xong thì bật Giao dịch cho acc chính.
# Giờ đọc từ cau_hinh.json (tab Giao acc chính); mặc định 16:00 và 00:00.
PHUT_KHUNG_GIAO = 50
PHUT_CHO_VAO_PHO_BAN = 20
KHOA_MOC_GIAO_1 = "gac_moc_giao_1"
KHOA_MOC_GIAO_2 = "gac_moc_giao_2"
MAC_DINH_MOC_GIAO = ((16, 0), (0, 0))
CAC_GIO_GIAO_HANG_NGAY = MAC_DINH_MOC_GIAO
GIO_GIAO_HANG_NGAY = MAC_DINH_MOC_GIAO[0]


_RE_HH_MM = re.compile(r"^(\d{1,2}):(\d{2})$")


def hop_le_hh_mm(chu):
    """Ô nhập UI: bắt buộc HH:MM (vd. 16:00). Chuỗi trống → None (tắt lịch)."""
    chu = (chu or "").strip()
    if not chu:
        return None
    khop = _RE_HH_MM.match(chu)
    if not khop:
        return None
    try:
        h, m = int(khop.group(1)), int(khop.group(2))
    except ValueError:
        return None
    if not (0 <= h < 24 and 0 <= m < 60):
        return None
    return h, m


def chuoi_gio_nhap_dang_go(chu):
    """Chuẩn hóa đang gõ trong ô HH:MM: `0000` → `00:00`, `2330` → `23:30`."""
    chu = (chu or "").strip()
    if not chu:
        return ""
    if ":" in chu:
        phan = chu.split(":", 1)
        h = re.sub(r"\D", "", phan[0])[:2]
        m = re.sub(r"\D", "", phan[1] if len(phan) > 1 else "")[:2]
        if not h and not m:
            return ""
        if not m:
            return h
        return f"{h}:{m}"
    chu_so = re.sub(r"\D", "", chu)[:4]
    if len(chu_so) <= 2:
        return chu_so
    return f"{chu_so[:2]}:{chu_so[2:]}"


def parse_gio_chu(chu):
    """'16:00', '16', '0:00' → (giờ, phút) hoặc None."""
    chu = (chu or "").strip().replace(".", ":")
    if not chu:
        return None
    if ":" not in chu:
        try:
            h = int(chu)
        except ValueError:
            return None
        return (h, 0) if 0 <= h < 24 else None
    phan = chu.split(":", 1)
    if len(phan) != 2:
        return None
    try:
        h, m = int(phan[0]), int(phan[1])
    except ValueError:
        return None
    if not (0 <= h < 24 and 0 <= m < 60):
        return None
    return h, m


def chuoi_gio(gio):
    return f"{gio[0]:02d}:{gio[1]:02d}"


def cac_gio_giao_hang_ngay(chung=None):
    """Hai mốc lịch giao hàng ngày (giờ, phút) từ cấu hình chung."""
    if chung is None:
        chung = cau_hinh.chung()
    out = []
    for k, mac in ((KHOA_MOC_GIAO_1, MAC_DINH_MOC_GIAO[0]), (KHOA_MOC_GIAO_2, MAC_DINH_MOC_GIAO[1])):
        parsed = parse_gio_chu(chung.get(k))
        out.append(parsed if parsed is not None else mac)
    return tuple(out)


def mo_ta_khung_giao(chung=None, phut_khung=PHUT_KHUNG_GIAO):
    """Ví dụ: «16:00–16:50 và 00:00–00:50»."""
    cac = []
    for gio in cac_gio_giao_hang_ngay(chung):
        bat = gio[0] * 60 + gio[1]
        ket = bat + phut_khung
        h2, m2 = divmod(ket, 60)
        if h2 >= 24:
            h2 -= 24
        cac.append(f"{gio[0]:02d}:{gio[1]:02d}–{h2:02d}:{m2:02d}")
    return " và ".join(cac)


def _phut(bay_gio):
    return bay_gio.hour * 60 + bay_gio.minute


def trong_khung_giao(bay_gio, gio=GIO_GIAO_HANG_NGAY, phut_khung=PHUT_KHUNG_GIAO):
    """Khung [giờ bắt đầu, giờ bắt đầu + 50 phút). 16:00–16:50, 23:30–00:20."""
    bat = gio[0] * 60 + gio[1]
    ket = bat + phut_khung
    p = _phut(bay_gio)
    if ket <= 24 * 60:
        return bat <= p < ket
    sang = ket - 24 * 60
    return p >= bat or p < sang


def het_khung_giao(bay_gio, gio=GIO_GIAO_HANG_NGAY, phut_khung=PHUT_KHUNG_GIAO):
    bat = gio[0] * 60 + gio[1]
    ket = bat + phut_khung
    p = _phut(bay_gio)
    if ket <= 24 * 60:
        return p >= ket
    sang = ket - 24 * 60
    return sang <= p < bat


def trong_khung_lam_moi_0h_xv(bay_gio, phut_khung=PHUT_KHUNG_GIAO):
    """0h00–0h49: làm mới danh sách xoay vòng (độc lập mốc giao 23h / 16h)."""
    return bay_gio.hour == 0 and bay_gio.minute < phut_khung


def nen_cho_moc_giao_0h_truoc_xoay(chung, bay_gio, buoc_lich):
    """
    True nếu mốc Giao dịch ngay 0h hôm nay chưa xong và vẫn trong khung chờ nhóm vào phó bản.
    Khi đó chưa tự bật xoay vòng sau «làm mới danh sách» — chờ Giao dịch ngay / Giao acc chính.
    """
    if buoc_lich:
        return True
    hom = bay_gio.date().isoformat()
    moc = (0, 0)
    if moc not in cac_gio_giao_hang_ngay(chung):
        return False
    if chung.get(khoa_moc_giao(moc)) == hom:
        return False
    if not trong_khung_giao(bay_gio, moc):
        return False
    return not het_gio_cho_pho_ban(bay_gio, moc)


def den_gio_giao_hang_ngay(bay_gio, ngay_da_chay, gio=GIO_GIAO_HANG_NGAY):
    """True khi đang trong khung giờ và hôm nay chưa chạy mốc này."""
    if ngay_da_chay == bay_gio.date().isoformat():
        return False
    return trong_khung_giao(bay_gio, gio)


def het_gio_cho_pho_ban(bay_gio, gio=GIO_GIAO_HANG_NGAY, phut_cho=PHUT_CHO_VAO_PHO_BAN):
    """Xoay vòng mãi chưa vào phó bản thì thôi chờ."""
    return _phut(bay_gio) >= gio[0] * 60 + gio[1] + phut_cho


def khoa_moc_giao(gio):
    h, m = gio
    if m:
        return f"ngay_giao_{h:02d}h{m:02d}"
    return f"ngay_giao_{h:02d}h"


def nhan_moc_giao(gio):
    if gio[1]:
        return f"{gio[0]}h{gio[1]:02d}"
    return f"{gio[0]}h"


def cac_moc_den_gio(bay_gio, da_chay, cac_moc=None):
    """Các mốc đã tới giờ và hôm nay chưa chạy. da_chay: {(giờ, phút): 'YYYY-MM-DD'}."""
    if cac_moc is None:
        cac_moc = cac_gio_giao_hang_ngay()
    return [gio for gio in cac_moc if den_gio_giao_hang_ngay(bay_gio, da_chay.get(gio, ""), gio)]


def _moc_sau_trong_ngay(truoc, sau, cac_moc):
    """Mốc «sau» theo thứ tự Mốc 1 → Mốc 2 (không so tuple giờ: 0:00 < 16:00)."""
    try:
        return cac_moc.index(sau) > cac_moc.index(truoc)
    except ValueError:
        return sau > truoc


def chon_moc_giao(bay_gio, da_chay, moc_dang_cho=None, buoc=None, cac_moc=None):
    """Mốc sẽ chạy, và các mốc sớm hơn cần đánh dấu bỏ qua.

    Chuỗi đang dở (đã bấm Giao dịch ngay) thì chạy nốt mốc đó.
    Chưa bấm mà đã tới mốc sau thì bỏ mốc trước, chỉ chạy mốc mới nhất.
    """
    if cac_moc is None:
        cac_moc = cac_gio_giao_hang_ngay()
    due = cac_moc_den_gio(bay_gio, da_chay, cac_moc)
    if moc_dang_cho is not None and buoc:
        return moc_dang_cho, []
    if moc_dang_cho is not None and not any(_moc_sau_trong_ngay(moc_dang_cho, gio, cac_moc) for gio in due):
        return moc_dang_cho, []
    if not due:
        return None, []
    return due[-1], due[:-1]


def tam_dung_auto(cac_ten):
    """Tắt Auto + Phó bản (giữ nguyên bộ đếm hôm nay); trả về {tên: (bat_auto, bat phó bản)} để bật lại."""
    da_luu = {}
    for ten in cac_ten:
        def sua(cai_dat, ten=ten):
            da_luu[ten] = (cai_dat["bat_auto"], cai_dat_pmp(cai_dat)["bat"])
            cai_dat["bat_auto"] = False
            cai_dat["pho_ban_pmp"] = dict(cai_dat_pmp(cai_dat), bat=False)
        cau_hinh.sua_nhan_vat(ten, sua)
    return da_luu


def bat_lai_auto(da_luu):
    for ten, (bat_auto, bat_pho_ban) in da_luu.items():
        def sua(cai_dat, bat_auto=bat_auto, bat_pho_ban=bat_pho_ban):
            cai_dat["bat_auto"] = bat_auto
            cai_dat["pho_ban_pmp"] = dict(cai_dat_pmp(cai_dat), bat=bat_pho_ban)
        cau_hinh.sua_nhan_vat(ten, sua)


def chia_doi(cac_luong, doc_thanh_vien):
    """
    [(trưởng nhóm, [đội viên])] theo nhóm trong game; chỉ tính trưởng nhóm và đội viên đều có trong cac_luong.
    doc_thanh_vien(luong) -> tên các thành viên nhóm (trưởng nhóm đứng đầu), rỗng / None nếu không có nhóm.
    """
    theo_ten = {chuan_hoa(luong.ten): luong for luong in cac_luong}
    cac_doi = {}
    for luong in cac_luong:
        ds = doc_thanh_vien(luong)
        if not ds:
            continue
        khoa = chuan_hoa(ds[0])
        truong = theo_ten.get(khoa)
        if truong is None or truong is luong:
            continue
        cac_doi.setdefault(khoa, (truong, []))[1].append(luong)
    return list(cac_doi.values())


class LuongGiaoDichNgay(threading.Thread):
    """cac_luong: LuongNhanVat của các cửa sổ game (cần .ten, .dang_trong_game, .game, .anh_tui, .anh_tui_cua)."""

    def __init__(self, cac_luong, hang_doi):
        super().__init__(daemon=True)
        self.cac_luong = [luong for luong in cac_luong if luong.ten and luong.dang_trong_game]
        self.hang_doi = hang_doi
        self.dung = threading.Event()
        self.thanh_cong = False
        self.pid_dieu_khien = set()

    def in_log(self, chu):
        self.hang_doi.put(("log", f"[Giao dịch ngay] {chu}"))

    def dang_dieu_khien(self, pid):
        return self.is_alive() and pid in self.pid_dieu_khien

    def run(self):
        try:
            self._chay()
            self.thanh_cong = not self.dung.is_set()
        except Exception:
            self.thanh_cong = False
            self.in_log(f"Lỗi không mong đợi\n{traceback.format_exc()}")

    @staticmethod
    def _doc_thanh_vien(luong):
        try:
            return doc_nhom(luong.game.lua)["thanh_vien"]
        except (LoiLua, OSError, ValueError):
            return None

    def _co_do_moi(self, dv):
        """Xem túi trước khi tạm dừng auto: đội viên có đồ mới (so với ảnh túi gốc trong ngày) không."""
        if dv.anh_tui is None or dv.anh_tui_cua != dv.ten:
            self.in_log(f"{dv.ten}: auto chưa chụp túi lúc vào game, chưa biết đồ nào mới nhặt — bỏ qua")
            return False
        try:
            cac_o = o_do_moi(dv.game.lua, dv.anh_tui)
        except (LoiLua, OSError):
            return False
        if not cac_o:
            self.in_log(f"{dv.ten}: không có đồ mới trong túi, khỏi giao dịch")
        return bool(cac_o)

    def _chay(self):
        cac_doi = chia_doi(self.cac_luong, self._doc_thanh_vien)
        if not cac_doi:
            self.in_log("Không có đội viên nào đang cùng nhóm (trong game) với trưởng nhóm cũng đang chạy trong auto")
            return
        cac_doi = [(truong, [dv for dv in doi_vien if self._co_do_moi(dv)]) for truong, doi_vien in cac_doi]
        cac_doi = [(truong, doi_vien) for truong, doi_vien in cac_doi if doi_vien]
        if not cac_doi:
            self.in_log("Không đội viên nào có đồ mới trong túi, bỏ qua (không tạm dừng auto)")
            return
        thanh_vien = [luong for truong, doi_vien in cac_doi for luong in [truong, *doi_vien]]
        self.in_log("Tạm dừng auto để giao dịch: " + "; ".join(
            f"{', '.join(dv.ten for dv in doi_vien)} → {truong.ten}" for truong, doi_vien in cac_doi))
        da_luu = tam_dung_auto([luong.ten for luong in thanh_vien])
        self.pid_dieu_khien = {luong.game.lua.pid for luong in thanh_vien}
        try:
            self.dung.wait(GIAY_CHO_DUNG_AUTO)
            for truong, doi_vien in cac_doi:
                for dv in doi_vien:
                    if self.dung.is_set():
                        return
                    self._chuyen_do(dv, truong)
        finally:
            self.pid_dieu_khien = set()
            bat_lai_auto(da_luu)
            self.in_log("Xong, bật lại auto như trước khi giao dịch")

    def _chuyen_do(self, dv, truong):
        for lan in range(1, SO_LAN_THU + 1):
            try:
                cac_o = o_do_moi(dv.game.lua, dv.anh_tui)
                if not cac_o:
                    if lan == 1:
                        self.in_log(f"{dv.ten}: không có đồ mới nhặt, khỏi giao dịch")
                    return
                self.in_log(f"{dv.ten}: có {len(cac_o)} ô đồ mới, giao dịch cho {truong.ten}")
                gd = GiaoDich(dv.game, truong.game, dv.ten, truong.ten, self.in_log, self.dung.is_set)
                try:
                    gd.chuyen(cac_o)
                finally:
                    bao_cao_giao_dich.ghi_va_bao(self.in_log, f"Giao dịch ngay (nhóm {truong.ten})", dv.ten,
                                                 truong.ten, gd.chi_tiet)
                return
            except (LoiGiaoDich, LoiLua, OSError) as loi:
                if self.dung.is_set():
                    return
                if lan >= SO_LAN_THU:
                    self.in_log(f"{dv.ten}: giao dịch cho {truong.ten} thất bại: {loi}")
                    return
                self.in_log(f"{dv.ten}: giao dịch cho {truong.ten} lỗi ({loi}), thử lại lần {lan + 1}")
            self.dung.wait(GIAY_GIUA_HAI_LAN)
