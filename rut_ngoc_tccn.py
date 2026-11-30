"""
RÚT ĐỒ TỪ THIÊN CƠ CẨM NANG (tab Giao dịch).

Chọn nhân vật đang trong game, chọn loại món từ danh sách Thiên Cơ, nhập số lượng (hoặc số viên với mảnh/ngọc).
Rút bằng Packet_Temporary_Select + g_EveryNum như Gộp đồ. Yêu cầu lớn hơn TCCN có thì rút hết rồi dừng.
"""
import re
import threading
import traceback

import cau_hinh
from dang_nhap import bo_dau
from giao_acc_chinh import (GIAY_GIUA_RUT_TCCN, MA_DONG_CUA_SO, MA_LIET_KE_TCCN, MA_MO_TCCN, MA_RUT_TCCN_SO,
                            MA_TCCN_DANG_MO, SO_RUT_TCCN, GiaoAccChinhEngine, LoiGiaoAccChinh, _Dung)
from giao_dich import doc_tui
from lua_game import LoiLua
from nhan_vat_moi import NPC_TAN_THU

KHOA_CAI_DAT = "rut_ngoc_tccn"
MAC_DINH = {"nhan_vat": "", "so_vien": 1, "mon_tccn": ""}
MANH_MOT_VIEN = 500
SO_VIEN_TOI_DA = 10000
# Mã khi Thiên Cơ chỉ trả chuỗi số (vd. Mảnh Vỡ Bảo Thạch VIP).
MA_BAO_THACH_VIP = 30503236
MA_MON_TCCN_BIET = {MA_BAO_THACH_VIP: "Mảnh Vỡ Bảo Thạch VIP"}
LAN_CHO_TUI = 24
GIAY_CHO_TUI = 0.15
# Thiên Cơ / liệt kê sau nhiều lần rút 250 thường > 3s; treo tạm thì thử lại thay vì dừng hẳn.
GIAY_CHO_LUA_TCCN = 12
SO_LAN_THU_LOI_GAME = 4


def cai_dat():
    gia_tri = dict(MAC_DINH)
    gia_tri.update(cau_hinh.chung().get(KHOA_CAI_DAT) or {})
    return gia_tri


def luu_cai_dat(**thay_doi):
    cau_hinh.dat_chung({KHOA_CAI_DAT: dict(cai_dat(), **thay_doi)})


def _ten_sach(ten):
    return bo_dau(re.sub(r"#[-0-9a-fA-F]*", "", ten or "")).strip()


def _ten_hien(ten):
    return re.sub(r"#[-0-9a-fA-F]*", "", ten or "").strip()


def _ma_tu_ten(ten):
    chu = (ten or "").strip()
    try:
        return int(float(chu))
    except (TypeError, ValueError):
        return None


def khop_ten_mon(ten_vat, mon_chon):
    """True nếu ô TCCN/túi là đúng món user chọn (tên hoặc mã)."""
    if not (ten_vat and mon_chon):
        return False
    ma_vat = _ma_tu_ten(ten_vat)
    ma_chon = _ma_tu_ten(mon_chon)
    if ma_vat is not None and ma_chon is not None:
        return ma_vat == ma_chon
    if ma_vat is not None and ma_vat in MA_MON_TCCN_BIET:
        if _ten_sach(mon_chon) == _ten_sach(MA_MON_TCCN_BIET[ma_vat]):
            return True
    k_vat = _ten_sach(ten_vat)
    k_chon = _ten_sach(mon_chon)
    if not k_vat or not k_chon:
        return False
    return k_vat == k_chon or k_vat.startswith(k_chon) or k_chon.startswith(k_vat)


def dung_quy_doi_vien(ten_mon):
    """Mảnh/ngọc/bảo thạch: ô nhập là số viên (×500)."""
    k = _ten_sach(ten_mon)
    if "bao thach" in k:
        return True
    return "manh" in k and "ngoc" in k


def hien_thi_mon_tccn(ten, tong):
    ten_s = _ten_hien(ten) or str(ten)
    return f"{ten_s} × {int(tong)}"


def mon_tu_hien_thi(hien):
    """«Tên × 123» → tên (không mã màu)."""
    if not hien:
        return ""
    i = hien.rfind(" × ")
    return hien[:i].strip() if i > 0 else hien.strip()


def gom_danh_sach_tccn(bang):
    """Gom theo tên hiển thị, trả list chuỗi cho combobox."""
    if not isinstance(bang, list):
        return []
    gom = {}
    for _, ten, so in bang:
        try:
            n = int(so)
        except (TypeError, ValueError):
            n = 0
        k = _ten_sach(ten) or str(ten)
        if k not in gom:
            gom[k] = {"ten": _ten_hien(ten), "tong": 0}
        gom[k]["tong"] += max(0, n)
    return [hien_thi_mon_tccn(v["ten"], v["tong"]) for _, v in sorted(gom.items(), key=lambda x: x[1]["ten"])]


def ton_mon_tccn(bang, mon_chon):
    if not isinstance(bang, list):
        return None
    tong, co = 0, False
    for _, ten, so in bang:
        if not khop_ten_mon(ten, mon_chon):
            continue
        co = True
        try:
            tong += int(so)
        except (TypeError, ValueError):
            pass
    return tong if co else 0


def o_dau_mon_tccn(bang, mon_chon, so_rut=SO_RUT_TCCN):
    if not isinstance(bang, list):
        return None, 0, ""
    duong = []
    for o, ten, so in bang:
        if not khop_ten_mon(ten, mon_chon):
            continue
        try:
            n = int(so)
        except (TypeError, ValueError):
            n = 0
        duong.append((int(o), n, ten))
    if not duong:
        return None, 0, ""
    o, n, ten = max(duong, key=lambda x: x[1])
    if n < 1:
        n = so_rut
    return o, n, ten


def ket_luan_rut(truoc, sau, tccn_truoc, tccn_sau):
    if sau > truoc:
        return "xong"
    if tccn_truoc is None or tccn_sau is None or tccn_sau < tccn_truoc:
        return "cho"
    return "rut_lai"


def so_manh_can(so_vien):
    try:
        return max(0, int(so_vien)) * MANH_MOT_VIEN
    except (TypeError, ValueError):
        return 0


def so_luong_muc_tieu(so_nhap, ten_mon):
    if dung_quy_doi_vien(ten_mon):
        return so_manh_can(so_nhap)
    try:
        return max(0, int(so_nhap))
    except (TypeError, ValueError):
        return 0


def so_manh_lan_rut(con_lai, trong_o=None):
    """Luôn nhập SO_RUT_TCCN (250) vào Thiên Cơ mỗi lần bấm rút (trừ lần cuối còn ít hơn)."""
    del trong_o
    return max(0, min(SO_RUT_TCCN, con_lai))


def mo_ta_luong(so, theo_vien=True):
    if theo_vien:
        vien, du = divmod(max(0, so), MANH_MOT_VIEN)
        return f"{so} mảnh ({vien} viên" + (f" + {du} mảnh" if du else "") + ")"
    return f"{so} món"


def ma_rut_tccn(chi_so, so):
    return MA_RUT_TCCN_SO.replace("{i}", str(int(chi_so))).replace("{so}", str(int(so)))


class _DocTccn(GiaoAccChinhEngine):
    """Đọc Thiên Cơ không cần luồng rút."""

    def __init__(self, game):
        self.chinh = game
        self.dung = threading.Event()
        self.tk_chinh = {}

    def _lua(self, ma_lua):
        return self.chinh.lua.chay(ma_lua, giay_cho=GIAY_CHO_LUA_TCCN)

    def doc_bang_tccn(self):
        for lan in range(4):
            if lan:
                self.dung.wait(0.8)
                try:
                    self._lua(MA_DONG_CUA_SO)
                except (LoiLua, OSError):
                    pass
                if self._lua(MA_TCCN_DANG_MO) != b"true":
                    self._lua(MA_MO_TCCN)
                    self.dung.wait(0.8)
            if not self._mo_tccn(self.chinh):
                continue
            bang = self._liet_ke_vat(self.chinh, MA_LIET_KE_TCCN)
            if bang not in ("dong", "khong"):
                return bang
        raise LoiGiaoAccChinh("không liệt kê được Thiên Cơ Cẩm Nang")


def liet_ke_tccn_cho_ui(game):
    doc = _DocTccn(game)
    try:
        bang = doc.doc_bang_tccn()
        return gom_danh_sach_tccn(bang)
    finally:
        try:
            game.lua.chay(MA_DONG_CUA_SO)
        except (LoiLua, OSError, AttributeError):
            pass


class LuongRutNgoc(threading.Thread, GiaoAccChinhEngine):
    def __init__(self, hang_doi, game, ten, mon_chon, so_nhap):
        super().__init__(daemon=True)
        self.hang_doi = hang_doi
        self.dung = threading.Event()
        self.chinh = game
        self.ten = ten
        self.tk_chinh = {"ten_dang_nhap": "", "mat_khau": "", "nhan_vat": ten}
        self.mon_chon = mon_tu_hien_thi(mon_chon) or (mon_chon or "").strip()
        self.theo_vien = dung_quy_doi_vien(self.mon_chon)
        self.so_nhap = so_nhap
        self.can = so_luong_muc_tieu(so_nhap, self.mon_chon)
        self.da_rut = 0
        self.luc_cat = 0.0

    def dang_dieu_khien(self, pid):
        return self.is_alive() and pid == self.chinh.lua.pid

    def in_log(self, chu):
        self.hang_doi.put(("log", f"[Rút ngọc] {chu}"))

    def bao_trang_thai(self, chu):
        self.hang_doi.put(("trang_thai_rut_ngoc", chu))

    def run(self):
        try:
            self._chay()
        except _Dung:
            self.in_log(f"{self.ten}: đã dừng, đã rút {mo_ta_luong(self.da_rut, self.theo_vien)}")
            self.bao_trang_thai("Đã dừng")
        except LoiGiaoAccChinh as loi:
            self.in_log(f"{self.ten}: dừng: {loi} — đã rút {mo_ta_luong(self.da_rut, self.theo_vien)}")
            self.bao_trang_thai(f"Dừng: {loi}")
        except (LoiLua, OSError) as loi:
            self.in_log(f"{self.ten}: dừng vì lỗi game ({loi}) — đã rút {mo_ta_luong(self.da_rut, self.theo_vien)}")
            self.bao_trang_thai("Dừng: lỗi game, xem log")
        except Exception:
            self.in_log(f"Lỗi không mong đợi\n{traceback.format_exc()}")
            self.bao_trang_thai("Lỗi, xem log")
        finally:
            try:
                self.chinh.lua.chay(MA_DONG_CUA_SO)
            except (LoiLua, OSError, AttributeError):
                pass

    def _tong_mon_tui(self):
        return sum(
            so for (_, _), (ma, so, ten) in doc_tui(self.chinh.lua).items()
            if khop_ten_mon(ten, self.mon_chon) or khop_ten_mon(str(ma), self.mon_chon)
        )

    def _cho_tong_tang(self, truoc):
        sau = self._tong_mon_tui()
        for _ in range(LAN_CHO_TUI):
            if sau > truoc:
                break
            self.dung.wait(GIAY_CHO_TUI)
            sau = self._tong_mon_tui()
        return sau

    def _lua_tccn(self, ma_lua):
        return self.chinh.lua.chay(ma_lua, giay_cho=GIAY_CHO_LUA_TCCN)

    def _rut_mot_lan(self, chi_so, so):
        kq = self._lua_tccn(ma_rut_tccn(chi_so, so))
        if kq in (b"dong", b"khong"):
            raise LoiGiaoAccChinh(f"Thiên Cơ Cẩm Nang không rút được ({kq.decode()})")

    def _doc_bang_tccn(self):
        return _DocTccn(self.chinh).doc_bang_tccn()

    def _o_dau_mon_tccn(self):
        bang = self._doc_bang_tccn()
        o, so, ten = o_dau_mon_tccn(bang, self.mon_chon)
        if o is not None:
            return o, so, ten
        if bang:
            xem = ", ".join(f"ô {i} {t} x{s}" for i, t, s in bang[:8])
            self.in_log(f"{self.ten}: Thiên Cơ có {len(bang)} ô, không thấy «{self.mon_chon}» (vd: {xem})")
        return None, 0, ""

    def _ton_mon_tccn_hien(self):
        return ton_mon_tccn(self._doc_bang_tccn(), self.mon_chon)

    def _cat_ruong(self):
        game, ten = self.chinh, self.ten
        self.bao_trang_thai("Túi đầy — cất đồ vào Thương khố")
        game.lua.chay(MA_DONG_CUA_SO)
        self._ve_dai_ly(game, ten)
        self._chay_toi(game, ten, NPC_TAN_THU[1])
        cac_o = [o for o, (_, _, ten_vat) in sorted(self._tui_chinh().items())
                 if khop_ten_mon(ten_vat, self.mon_chon)]
        if cac_o:
            self.in_log(f"{ten}: túi hết chỗ, cất {len(cac_o)} ô {self.mon_chon} vào Thương khố")
            kho_day = self._cat_kho(cac_o=cac_o)
        else:
            self.in_log(f"{ten}: túi hết chỗ, cất mọi ô vào Thương khố")
            kho_day = self._cat_kho(cat_het=True)
        if kho_day and max(self._o_trong().values()) == 0:
            raise LoiGiaoAccChinh("túi và Thương khố đều đầy")

    def _rut_mot_dot(self, con_lai, vua_cat):
        chi_so, trong_o, ten_vat = self._o_dau_mon_tccn()
        if chi_so is None:
            return False, vua_cat
        so = so_manh_lan_rut(con_lai, trong_o)
        truoc = self._tong_mon_tui()
        ton_truoc = self._ton_mon_tccn_hien()
        try:
            self._rut_mot_lan(chi_so, so)
        except (LoiLua, OSError) as loi:
            self.in_log(f"{ten_vat}: lệnh rút Thiên Cơ lỗi ({loi}), thử lại sau khi chờ")
            self.dung.wait(GIAY_GIUA_RUT_TCCN)
            raise
        lan_cho = lan_khong_doi = 0
        sau = truoc
        while lan_cho < 30:
            self._kiem_tra_dung()
            self.dung.wait(GIAY_GIUA_RUT_TCCN)
            try:
                sau = self._cho_tong_tang(truoc)
            except (LoiLua, OSError) as loi:
                lan_cho += 1
                self.in_log(f"{self.ten}: đọc túi lỗi ({loi}), chờ ({lan_cho})")
                continue
            if sau > truoc:
                break
            # Chỉ mở Thiên Cơ lại khi cần phân biệt lag vs rút trượt — không liệt kê mỗi 3 giây.
            ton_sau = ton_truoc if lan_cho < 2 else self._ton_mon_tccn_hien()
            quyet = ket_luan_rut(truoc, sau, ton_truoc, ton_sau)
            lan_cho += 1
            if quyet == "cho":
                lan_khong_doi = 0
                self.in_log(f"{ten_vat}: server lag, chờ ({lan_cho})")
                continue
            lan_khong_doi += 1
            if lan_khong_doi < 3:
                continue
            self.in_log(f"{ten_vat}: túi chưa tăng sau {lan_cho} lần chờ (ô {chi_so}, nhập {so})")
            break
        if sau <= truoc:
            if vua_cat:
                raise LoiGiaoAccChinh(f"đã cất Thương khố mà túi vẫn không nhận thêm {self.mon_chon}")
            self.in_log(f"{ten_vat}: rút mà túi không tăng — cất Thương khố")
            self._cat_ruong()
            return True, True
        tang = sau - truoc
        self.in_log(f"{self.ten}: rút {tang} {self.mon_chon} (nhập {so}), tổng {mo_ta_luong(self.da_rut + tang, self.theo_vien)}")
        self.da_rut += tang
        return True, False

    def _chay(self):
        ten, mon = self.ten, self.mon_chon
        if not mon:
            raise LoiGiaoAccChinh("chưa chọn loại món trong Thiên Cơ")
        if self.can <= 0:
            raise LoiGiaoAccChinh("số lượng phải lớn hơn 0")
        yeu_cau = (f"{self.so_nhap} viên" if self.theo_vien else f"{self.so_nhap} món")
        self.in_log(f"{ten}: rút «{mon}» — mục tiêu {yeu_cau} ({self.can} trong túi sau cộng dồn)")
        vua_cat = False
        loi_lien_tiep = 0
        while self.da_rut < self.can:
            self._kiem_tra_dung()
            muc = yeu_cau if self.theo_vien else f"{self.can}"
            self.bao_trang_thai(f"{ten}: đã rút {mo_ta_luong(self.da_rut, self.theo_vien)} / {muc}")
            if not vua_cat and max(self._o_trong().values()) == 0:
                self._cat_ruong()
                vua_cat = True
            try:
                ok, vua_cat = self._rut_mot_dot(self.can - self.da_rut, vua_cat)
            except (LoiLua, OSError) as loi:
                loi_lien_tiep += 1
                if loi_lien_tiep >= SO_LAN_THU_LOI_GAME:
                    raise
                self.in_log(f"{ten}: lỗi game ({loi}), chờ {GIAY_GIUA_RUT_TCCN}s rồi rút tiếp "
                            f"({loi_lien_tiep}/{SO_LAN_THU_LOI_GAME}) — đã rút "
                            f"{mo_ta_luong(self.da_rut, self.theo_vien)}")
                self.dung.wait(GIAY_GIUA_RUT_TCCN)
                try:
                    self._lua_tccn(MA_DONG_CUA_SO)
                except (LoiLua, OSError):
                    pass
                continue
            loi_lien_tiep = 0
            if not ok:
                self.in_log(f"{ten}: Thiên Cơ hết «{mon}»")
                break
        self.chinh.lua.chay(MA_DONG_CUA_SO)
        if self.da_rut >= self.can:
            self.in_log(f"{ten}: xong, đã rút {mo_ta_luong(self.da_rut, self.theo_vien)}")
            self.bao_trang_thai(f"Xong: {mo_ta_luong(self.da_rut, self.theo_vien)}")
        else:
            self.in_log(f"{ten}: xong (TCCN hết), đã rút {mo_ta_luong(self.da_rut, self.theo_vien)} / "
                        f"mục tiêu {mo_ta_luong(self.can, self.theo_vien)}")
            self.bao_trang_thai(f"Xong (hết TCCN): {mo_ta_luong(self.da_rut, self.theo_vien)}")


def la_manh_ngoc(ten):
    k = _ten_sach(ten)
    if not k:
        return False
    if "bao thach" in k and "vip" in k:
        return True
    if "ngoc" not in k or "manh" not in k:
        return False
    if any(x in k for x in ("trang bi", "thu cuoi", "thoi trang", "tran thu", "thien ngoai", "kim cuong")):
        return False
    return True


mo_ta_manh = lambda so: mo_ta_luong(so, theo_vien=True)
o_dau_ngoc_tccn = lambda bang, so_rut=SO_RUT_TCCN: o_dau_mon_tccn(bang, "Mảnh Ngọc", so_rut)
ton_ngoc_tccn = lambda bang: ton_mon_tccn(bang, "Mảnh Ngọc")