"""
TỰ DÙNG PHIẾU KNB (tab Tiện ích).

Chế độ F1–F3 (mặc định): gán phiếu lên F1/F2/F3 (SetActionItem) rồi luân phiên DoAction hàng loạt
trong một lượt Lua — gần giống kéo phiếu lên F rồi spam tay.
Chế độ túi: PlayerPackage:UseItem từng ô.
"""
import re
import threading
import traceback

import cau_hinh
from auto_chuyen_sinh import chuan_hoa
from bang_ma_viscii import giai_ma
from dang_nhap import bo_dau, trong_cua_so
from giao_acc_chinh import MA_DONG_CUA_SO, la_phieu_knb
from lua_game import LoiLua

KHOA_CAI_DAT = "tu_dung_phieu_knb"
CHE_DO_F = "f"
CHE_DO_TUI = "tui"
MAC_DINH = {"nhan_vat": "", "phieu_chon": [], "che_do": CHE_DO_F}
SO_PHIM_F = 3
GIAY_GIUA_MOI_LAN = 0.02
GIAY_GIUA_F = 0.0
SO_LAN_SPAM_MOI_VONG = 30
SO_CUM_SPAM = 4
CAC_GIAY_CHO_DEM = (0.0, 0.02, 0.04, 0.08)
LAN_THAT_BAI_CUNG_O = 6
LAN_LOI_LIEN_TIEP_TOI_DA = 25
LAN_THAT_BAI_PHIM = 8
MOI_LAN_DONG_BO_TUI = 120

MA_SO_O = lambda o: (
    f'local a = PlayerPackage:EnumItem("base", {o}) '
    f'if not a or a:GetID() == 0 then return "trong" end return tostring(a:GetNum())'
)
MA_USE_O = lambda o: (
    f'if IsWindowShow("Bank") then return "kho_mo" end '
    f'local a = PlayerPackage:EnumItem("base", {o}) '
    f'if not a or a:GetID() == 0 then return "trong" end '
    f'PlayerPackage:UseItem({o}) return "ok"'
)
MA_CHU_THONG_BAO = (
    'local s = "" '
    'if IsWindowShow("MessageBox_Self") then '
    'local ok, chu = pcall(function() return MessageBox_Self_Text:GetText() end) '
    'if ok and chu then s = tostring(chu) end end return s'
)

MA_DS_TUI = ('local s = "" for i = 0, 99 do local a = PlayerPackage:EnumItem("base", i) '
             'if a and a:GetID() ~= 0 then s = s .. i .. "\\t" .. a:GetNum() .. "\\t" .. a:GetName() .. "\\n" end end '
             'return s')


def cai_dat():
    gia_tri = dict(MAC_DINH)
    raw = cau_hinh.chung().get(KHOA_CAI_DAT) or {}
    gia_tri.update(raw)
    if "phieu_chon" not in gia_tri or not isinstance(gia_tri["phieu_chon"], list):
        gia_tri["phieu_chon"] = list(MAC_DINH["phieu_chon"])
    if gia_tri.get("che_do") not in (CHE_DO_F, CHE_DO_TUI):
        gia_tri["che_do"] = CHE_DO_F
    return gia_tri


def luu_cai_dat(**thay_doi):
    cau_hinh.dat_chung({KHOA_CAI_DAT: dict(cai_dat(), **thay_doi)})


def ten_hien_thi(ten):
    return re.sub(r"#[-0-9a-fA-F]*", "", ten or "").strip()


def ten_khoa(ten):
    return chuan_hoa(ten_hien_thi(ten))


class LoiDungPhieuKNB(Exception):
    pass


def la_knb_day_hoac_chan(chu):
    k = bo_dau(chu or "")
    if not k:
        return False
    if "knb" in k or "kim nguyen bao" in k or "nguyen bao" in k:
        return any(tu in k for tu in ("day", "qua", "vuot", "khong the", "khong du", "gioi han", "toi da"))
    return False


def _phan_tich_tui(raw):
    ds = []
    for dong in raw.split(b"\n"):
        if not dong:
            continue
        o, so, ten = dong.split(b"\t", 2)
        ten_giai = giai_ma(ten)
        if la_phieu_knb(ten_giai):
            ds.append((int(o), int(so), ten_hien_thi(ten_giai)))
    return ds


def gom_theo_loai(ds):
    gom = {}
    for o, so, ten in ds:
        k = ten_khoa(ten)
        if k not in gom:
            gom[k] = {"ten": ten, "tong": 0, "cac_o": []}
        gom[k]["tong"] += so
        gom[k]["cac_o"].append((o, so))
    for muc in gom.values():
        muc["cac_o"].sort(key=lambda x: x[0])
    return gom


def liet_ke_phieu(lua):
    raw = lua.chay(MA_DS_TUI, so_lan_thu=1)
    return gom_theo_loai(_phan_tich_tui(raw))


def ds_hien_thi_ui(gom):
    return [f"{m['ten']} × {m['tong']}" for m in sorted(gom.values(), key=lambda x: ten_khoa(x["ten"]))]


def o_dung_tiep(gom, tap_ten_khoa):
    if not tap_ten_khoa:
        return None
    chon = set(tap_ten_khoa)
    o_nho = None
    ket = None
    for k, muc in gom.items():
        if k not in chon or not muc["cac_o"]:
            continue
        o, so = muc["cac_o"][0]
        if so <= 0:
            continue
        if o_nho is None or o < o_nho:
            o_nho = o
            ket = (o, so, muc["ten"])
    return ket


def cap_nhat_gom_sau_dung(gom, o, sau):
    for muc in gom.values():
        for i, (oo, _) in enumerate(muc["cac_o"]):
            if oo != o:
                continue
            if sau <= 0:
                muc["cac_o"].pop(i)
            else:
                muc["cac_o"][i] = (o, sau)
            muc["tong"] = sum(s for _, s in muc["cac_o"])
            return


def _ma_gan_phim(phim, o):
    return trong_cua_so("MainMenuBar", (
        f'if IsWindowShow("Bank") then return "kho_mo" end '
        f'local a = PlayerPackage:EnumItem("base", {o}) '
        f'if not a or a:GetID() == 0 then return "trong" end '
        f'Button_Action{phim}:SetActionItem(a:GetID()) return "ok"'))


def _ma_bam_phim(phim):
    return trong_cua_so("MainMenuBar", (
        f'local nut = Button_Action{phim} '
        f'if not nut then return "0\\t0" end '
        f'local function dem() '
        f'if not nut.GetActionItem then return 0 end '
        f'local ok, ai = pcall(function() return nut:GetActionItem() end) '
        f'if not ok or not ai or ai == 0 then return 0 end '
        f'if type(ai) ~= "table" or not ai.GetID then return 0 end '
        f'local ok2, id = pcall(function() return ai:GetID() end) '
        f'if not ok2 or not id or id == 0 then return 0 end '
        f'local ok3, n = pcall(function() return ai:GetNum() end) '
        f'if ok3 and n then return tonumber(n) or 0 end return 0 end '
        f'local truoc = dem() '
        f'if DataPool:IsCanDoAction() then nut:DoAction() end '
        f'return tostring(truoc) .. "\\t" .. tostring(dem())'))


def _ma_dem_nhieu_o(cac_o):
    """Đọc số lượng nhiều ô túi trong một lượt Lua."""
    if not cac_o:
        return 'return ""'
    dong = ['local s = ""']
    for o in cac_o:
        dong.append(
            f'local a{o} = PlayerPackage:EnumItem("base", {o}) '
            f'local n{o} = 0 '
            f'if a{o} and a{o}:GetID() ~= 0 then n{o} = a{o}:GetNum() end '
            f's = s .. tostring(n{o}) .. "\\t"'
        )
    dong.append('return s')
    return " ".join(dong)


def _ma_spam_phims(phims, so_lan):
    """Luân phiên DoAction F1–F3 liên tiếp trong game — một lượt Lua, gần như spam tay."""
    hanh = []
    for i in range(so_lan):
        p = phims[i % len(phims)]
        hanh.append(
            f'local n{p} = Button_Action{p} '
            f'if n{p} and DataPool:IsCanDoAction() then n{p}:DoAction() end')
    return trong_cua_so("MainMenuBar", " ".join(hanh) + ' return "ok"')


class LuongDungPhieuKNB(threading.Thread):
    def __init__(self, hang_doi, game, ten, tap_ten_khoa, che_do=None):
        super().__init__(daemon=True)
        self.hang_doi = hang_doi
        self.dung = threading.Event()
        self.game = game
        self.ten = ten
        self.tap_ten_khoa = set(tap_ten_khoa)
        self.che_do = che_do or CHE_DO_F
        self.da_dung = 0
        self.loi_lien_tiep = 0
        self._that_bai_cung_o = 0
        self._o_dang = None
        self._hang_phim = []
        self._vi_tri_phim = 0
        self._that_bai_phim = {}

    def dang_dieu_khien(self, pid):
        return self.is_alive() and pid == self.game.lua.pid

    def in_log(self, chu):
        self.hang_doi.put(("log", f"[Phiếu KNB] {chu}"))

    def bao_trang_thai(self, chu):
        self.hang_doi.put(("trang_thai_dung_phieu_knb", chu))

    def run(self):
        try:
            self._chay()
        except LoiDungPhieuKNB as loi:
            self.in_log(f"{self.ten}: dừng: {loi} — đã dùng {self.da_dung} phiếu")
            self.bao_trang_thai(f"Dừng: {loi}")
        except (LoiLua, OSError) as loi:
            self.in_log(f"{self.ten}: lỗi game ({loi}) — đã dùng {self.da_dung} phiếu")
            self.bao_trang_thai("Dừng: lỗi game")
        except Exception:
            self.in_log(f"Lỗi không mong đợi\n{traceback.format_exc()}")
            self.bao_trang_thai("Lỗi, xem log")
        finally:
            try:
                self.game.lua.chay(MA_DONG_CUA_SO)
            except (LoiLua, OSError, AttributeError):
                pass

    def _so_o(self, o):
        kq = self.game.lua.chay(MA_SO_O(o), so_lan_thu=1)
        if kq == b"trong":
            return None
        try:
            return int(kq)
        except (TypeError, ValueError):
            return None

    def _duyet_popup(self):
        try:
            from tu_duyet import TuDuyet
            TuDuyet(self.game.lua, lambda _: None).kiem_tra(False)
        except (LoiLua, OSError, Exception):
            pass

    def _chu_thong_bao(self):
        try:
            return giai_ma(self.game.lua.chay(MA_CHU_THONG_BAO, so_lan_thu=1))
        except (LoiLua, OSError):
            return ""

    def _dung_vi_knb_day(self, mo_ta):
        chu = self._chu_thong_bao()
        if chu.strip():
            self.in_log(f"{self.ten}: game báo «{chu.strip()[:120]}»")
        else:
            self.in_log(f"{self.ten}: không dùng được {mo_ta} (thường do KNB đã đầy)")

    def _chay(self):
        if not self.tap_ten_khoa:
            raise LoiDungPhieuKNB("chưa chọn loại phiếu")
        self.game.lua.chay(MA_DONG_CUA_SO)
        if self.che_do == CHE_DO_F:
            self._chay_phim_f()
        else:
            self._chay_tui()

    def _thu_dung_mot(self, o):
        kq = self.game.lua.chay(MA_USE_O(o), so_lan_thu=1)
        if kq == b"kho_mo":
            return "kho_mo", 0, 0
        if kq == b"trong":
            return "trong", 0, 0
        if kq != b"ok":
            return "loi", 0, 0
        truoc = self._so_o(o)
        if truoc is None:
            return "trong", 0, 0
        for giay in CAC_GIAY_CHO_DEM:
            if giay:
                self.dung.wait(giay)
            self._duyet_popup()
            sau = self._so_o(o)
            if sau is None:
                return "ok", truoc, 0
            if sau < truoc:
                return "ok", truoc, sau
            chu = self._chu_thong_bao()
            if la_knb_day_hoac_chan(chu):
                return "knb_chan", truoc, sau
        return "khong_giam", truoc, sau or truoc

    def _cap_nhat_hang_phim(self, gom):
        con = [(k, gom[k]) for k in self.tap_ten_khoa if k in gom and gom[k]["cac_o"]]
        con.sort(key=lambda x: -x[1]["tong"])
        hang = []
        for i, (k, muc) in enumerate(con[:SO_PHIM_F]):
            hang.append((i + 1, k, muc["cac_o"][0][0], muc["ten"]))
        self._hang_phim = hang

    def _gan_phim(self, phim, o):
        kq = self.game.lua.chay(_ma_gan_phim(phim, o), so_lan_thu=1)
        if kq == b"kho_mo":
            self.game.lua.chay(MA_DONG_CUA_SO)
            return False
        return kq == b"ok"

    def _bam_phim_mot(self, phim):
        kq = self.game.lua.chay(_ma_bam_phim(phim), so_lan_thu=1)
        if not kq or b"\t" not in kq:
            return "loi", 0, 0
        truoc, sau = kq.split(b"\t", 1)
        try:
            return "ok", int(truoc), int(sau)
        except ValueError:
            return "loi", 0, 0

    def _dem_o_tui_theo_f(self):
        """Đếm stack qua ô túi đã gán lên F — GetActionItem trên thanh F đôi khi chỉ trả id số."""
        ket = {}
        hang = self._hang_phim
        if not hang:
            return ket
        cac_o = [o for _, _, o, _ in hang]
        raw = self.game.lua.chay(_ma_dem_nhieu_o(cac_o), so_lan_thu=1)
        cac = (raw or b"").split(b"\t")
        for (phim, k, o, ten), phan in zip(hang, cac):
            if not phan:
                ket[phim] = 0
                continue
            try:
                ket[phim] = int(phan)
            except ValueError:
                ket[phim] = 0
        return ket

    def _spam_phims_mot_vong(self, phims, truoc):
        for _ in range(SO_CUM_SPAM):
            if self.dung.is_set():
                break
            self.game.lua.chay(_ma_spam_phims(phims, SO_LAN_SPAM_MOI_VONG), so_lan_thu=1)
        self._duyet_popup()
        sau = self._dem_o_tui_theo_f()
        giam = 0
        for phim in phims:
            t, s = truoc.get(phim, 0), sau.get(phim, 0)
            if t > 0 and (s < t or s == 0):
                giam += t - s
            elif t == 0 and s == 0:
                self._that_bai_phim[phim] = self._that_bai_phim.get(phim, 0) + 1
        return giam, sau

    def _chay_phim_f(self):
        gom = liet_ke_phieu(self.game.lua)
        tong_ban_dau = sum(gom[k]["tong"] for k in self.tap_ten_khoa if k in gom)
        if tong_ban_dau <= 0:
            raise LoiDungPhieuKNB("túi không có phiếu đã chọn")
        self._cap_nhat_hang_phim(gom)
        if not self._hang_phim:
            raise LoiDungPhieuKNB("không gán được F1–F3")
        for phim, k, o, ten in self._hang_phim:
            if not self._gan_phim(phim, o):
                raise LoiDungPhieuKNB(f"không gán {ten} lên F{phim}")
        phims = [p for p, _, _, _ in self._hang_phim]
        mo_ta = ", ".join(f"F{p}={t}" for p, _, _, t in self._hang_phim)
        tong_bam = SO_LAN_SPAM_MOI_VONG * SO_CUM_SPAM
        self.in_log(
            f"{self.ten}: chế độ F1–F3 (spam ~{tong_bam}/lượt đếm) — {mo_ta}; ~{tong_ban_dau} phiếu")
        self.bao_trang_thai(f"F1–F3… 0/{tong_ban_dau}")
        lan_dong_bo = 0
        dem_phim = self._dem_o_tui_theo_f()
        while not self.dung.is_set():
            if not self._hang_phim:
                gom = liet_ke_phieu(self.game.lua)
                self._cap_nhat_hang_phim(gom)
                if not self._hang_phim:
                    break
                phims = [p for p, _, _, _ in self._hang_phim]
                for phim, k, o, ten in self._hang_phim:
                    self._gan_phim(phim, o)
                dem_phim = self._dem_o_tui_theo_f()
            het_cho = all(dem_phim.get(p, 0) <= 0 for p in phims)
            if het_cho:
                gom = liet_ke_phieu(self.game.lua)
                lan_dong_bo = MOI_LAN_DONG_BO_TUI
                self._cap_nhat_hang_phim(gom)
                if not self._hang_phim:
                    break
                phims = [p for p, _, _, _ in self._hang_phim]
                for phim, k, o, ten in self._hang_phim:
                    self._gan_phim(phim, o)
                dem_phim = self._dem_o_tui_theo_f()
                if all(dem_phim.get(p, 0) <= 0 for p in phims):
                    break
            truoc_spam = dict(dem_phim)
            giam, dem_phim = self._spam_phims_mot_vong(phims, truoc_spam)
            if giam > 0:
                self.da_dung += giam
                self.loi_lien_tiep = 0
                for p in phims:
                    self._that_bai_phim[p] = 0
                for phim, k, o, ten in self._hang_phim:
                    if dem_phim.get(phim, 0) < truoc_spam.get(phim, dem_phim.get(phim, 0)):
                        cap_nhat_gom_sau_dung(gom, o, max(dem_phim.get(phim, 0), 0))
                lan_dong_bo += giam
                if self.da_dung % 80 == 0 or self.da_dung <= giam:
                    con = max(0, tong_ban_dau - self.da_dung)
                    self.bao_trang_thai(f"F1–F3… {self.da_dung} (còn ~{con})")
                self.dung.wait(GIAY_GIUA_F)
                continue
            that_bai = sum(self._that_bai_phim.get(p, 0) for p in phims)
            chu = self._chu_thong_bao()
            if la_knb_day_hoac_chan(chu) or (self.da_dung > 0 and that_bai >= 3):
                ten = self._hang_phim[0][3] if self._hang_phim else "phiếu"
                self._dung_vi_knb_day(ten)
                break
            if that_bai >= LAN_THAT_BAI_PHIM * len(phims):
                if self.da_dung > 0:
                    self._dung_vi_knb_day(self._hang_phim[0][3])
                    break
            for phim, k, o, ten in self._hang_phim:
                if dem_phim.get(phim, 0) <= 0 and o:
                    self._gan_phim(phim, o)
            dem_phim = self._dem_o_tui_theo_f()
            self.dung.wait(GIAY_GIUA_MOI_LAN)
            if lan_dong_bo >= MOI_LAN_DONG_BO_TUI:
                gom = liet_ke_phieu(self.game.lua)
                self._cap_nhat_hang_phim(gom)
                phims = [p for p, _, _, _ in self._hang_phim]
                for p, _, oo, _ in self._hang_phim:
                    self._gan_phim(p, oo)
                dem_phim = self._dem_o_tui_theo_f()
                lan_dong_bo = 0
        self._ket_thuc(tong_ban_dau)

    def _chay_tui(self):
        gom = liet_ke_phieu(self.game.lua)
        tong_ban_dau = sum(gom[k]["tong"] for k in self.tap_ten_khoa if k in gom)
        if tong_ban_dau <= 0:
            raise LoiDungPhieuKNB("túi không có phiếu đã chọn")
        self.in_log(f"{self.ten}: chế độ túi — ~{tong_ban_dau} phiếu")
        self.bao_trang_thai(f"Đang dùng… 0/{tong_ban_dau}")
        lan_tu_dong_bo = 0
        while not self.dung.is_set():
            if lan_tu_dong_bo >= MOI_LAN_DONG_BO_TUI:
                gom = liet_ke_phieu(self.game.lua)
                lan_tu_dong_bo = 0
            tiep = o_dung_tiep(gom, self.tap_ten_khoa)
            if tiep is None:
                break
            o, _so_truoc, ten = tiep
            if self._o_dang != o:
                self._o_dang = o
                self._that_bai_cung_o = 0
            trang, truoc, sau = self._thu_dung_mot(o)
            if trang == "kho_mo":
                self.game.lua.chay(MA_DONG_CUA_SO)
                self.loi_lien_tiep = 0
                self.dung.wait(GIAY_GIUA_MOI_LAN)
                continue
            if trang == "trong":
                cap_nhat_gom_sau_dung(gom, o, 0)
                lan_tu_dong_bo = MOI_LAN_DONG_BO_TUI
                self._that_bai_cung_o = 0
                continue
            if trang == "ok" and (sau < truoc or sau == 0):
                cap_nhat_gom_sau_dung(gom, o, max(sau, 0))
                self.loi_lien_tiep = 0
                self._that_bai_cung_o = 0
                self.da_dung += 1
                lan_tu_dong_bo += 1
                if self.da_dung % 50 == 0 or self.da_dung == 1:
                    con = max(0, tong_ban_dau - self.da_dung)
                    self.bao_trang_thai(f"Đang dùng… {self.da_dung} (còn ~{con})")
                self.dung.wait(GIAY_GIUA_MOI_LAN)
                continue
            if trang in ("knb_chan", "khong_giam", "loi") and self.da_dung > 0:
                self._dung_vi_knb_day(ten)
                break
            if trang == "khong_giam" and self._that_bai_cung_o == 0:
                self.in_log(f"{self.ten}: dùng {ten} ô {o} chưa giảm ({truoc}→{sau}), thử lại…")
            self._that_bai_cung_o += 1
            self.loi_lien_tiep += 1
            gom = liet_ke_phieu(self.game.lua)
            lan_tu_dong_bo = 0
            if self.loi_lien_tiep >= LAN_LOI_LIEN_TIEP_TOI_DA:
                if self.da_dung > 0:
                    self.in_log(f"{self.ten}: dừng sau {self.da_dung} phiếu — có thể KNB đầy")
                    break
                raise LoiDungPhieuKNB("dùng phiếu không được — bật Auto duyệt hoặc đóng Thương khố")
            self.dung.wait(GIAY_GIUA_MOI_LAN)
        self._ket_thuc(tong_ban_dau)

    def _ket_thuc(self, tong_ban_dau):
        if self.dung.is_set():
            self.in_log(f"{self.ten}: đã dừng, dùng {self.da_dung} phiếu")
            self.bao_trang_thai("Đã dừng")
        else:
            self.in_log(f"{self.ten}: xong, đã dùng {self.da_dung}/{tong_ban_dau} phiếu")
            self.bao_trang_thai("Xong")