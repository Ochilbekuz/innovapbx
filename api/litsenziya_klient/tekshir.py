"""Litsenziya holatini aniqlash — mahsulot shu modulga qarab ishlaydi.

DARAJALAR
─────────
    ok            — hammasi joyida
    ogohlantirish — ishlayapti, lekin e'tibor kerak (muddat yaqin, aloqa yo'q)
    faqat_oqish   — mavjud ma'lumot ko'rinadi, yangisi yozilmaydi
    bloklangan    — dastur ishlamaydi

QAYSI HOLATDA QATTIQ BLOKLANADI
───────────────────────────────
Faqat va faqat «bu nusxa ruxsatsiz» degani aniq bo'lganda:

  • litsenziya umuman yo'q
  • imzo mos kelmadi (soxta yoki tahrirlangan token)
  • barmoq izi boshqa mashinaniki (boshqa serverga o'rnatilgan)
  • server litsenziyani bekor qilgan

QAYSI HOLATDA YUMSHOQ TUSHADI
─────────────────────────────
Mijozning aybi bo'lmagan hamma holatda — internet uzilishi, litsenziya
serverining nosozligi, muddat tugashi. Bularda `faqat_oqish` ga tushadi.

SABABI: mijoz — call-center. Ish kunining o'rtasida panel keskin o'chsa,
bu ularning biznesini to'xtatadi va aybdor SIZ bo'lasiz. Litsenziya
serveringiz bir soatga uzilgani uchun o'nlab call-center ishlamay qolishi
mumkin emas.

SHU SABABDAN: kutilmagan ICHKI XATO ham `bloklangan` emas, `faqat_oqish`
beradi. Mening kodimdagi nosozlik mijozning ishini to'xtatmasligi kerak.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from . import barmoq as barmoq_moduli
from .imzo import ImzoXatosi, tekshir as imzoni_tekshir

log = logging.getLogger(__name__)

# Aloqa uzilganda necha kun oldin ogohlantirila boshlansin
OGOH_KUN = 7
# Litsenziya muddati tugashiga necha kun qolganda ogohlantirilsin
MUDDAT_OGOH_KUN = 14
# Muddat tugagandan keyin necha kun `faqat_oqish` da turadi, keyin bloklanadi
MUDDAT_MUHLAT_KUN = 30


@dataclass
class Holat:
    daraja: str = "bloklangan"
    sabab: str = ""
    # Foydalanuvchiga ko'rsatiladigan matn — texnik emas, tushunarli
    xabar: str = ""
    mijoz: str = ""
    mahsulot: str = ""
    lid: str = ""
    muddat: str | None = None
    kun_qoldi: int | None = None
    # Aloqa muhlati tugashiga qancha qolgani (offline ishlash)
    aloqa_kun_qoldi: int | None = None
    imkoniyat: list[str] = field(default_factory=list)
    # Aynan nima mos kelmagani — admin va qo'llab-quvvatlash uchun
    tafsilot: dict[str, Any] = field(default_factory=dict)

    @property
    def ishlaydi(self) -> bool:
        """Dastur umuman ishlay oladimi."""
        return self.daraja != "bloklangan"

    @property
    def yozish_mumkin(self) -> bool:
        """Yangi ma'lumot qabul qilinadimi."""
        return self.daraja in ("ok", "ogohlantirish")

    def dict(self) -> dict[str, Any]:
        return {
            "daraja": self.daraja, "sabab": self.sabab, "xabar": self.xabar,
            "mijoz": self.mijoz, "mahsulot": self.mahsulot, "lid": self.lid,
            "muddat": self.muddat, "kun_qoldi": self.kun_qoldi,
            "aloqa_kun_qoldi": self.aloqa_kun_qoldi,
            "imkoniyat": self.imkoniyat, "tafsilot": self.tafsilot,
        }


def _hozir() -> datetime:
    return datetime.now(timezone.utc)


def _vaqt(qiymat: Any) -> datetime | None:
    if not isinstance(qiymat, str) or not qiymat:
        return None
    try:
        vaqt = datetime.fromisoformat(qiymat.replace("Z", "+00:00"))
    except ValueError:
        return None
    return vaqt if vaqt.tzinfo else vaqt.replace(tzinfo=timezone.utc)


def _sana(qiymat: Any) -> date | None:
    if not isinstance(qiymat, str) or not qiymat:
        return None
    try:
        return date.fromisoformat(qiymat[:10])
    except ValueError:
        return None


def _bloklangan(sabab: str, xabar: str, **tafsilot) -> Holat:
    return Holat(daraja="bloklangan", sabab=sabab, xabar=xabar, tafsilot=tafsilot)


def tokenni_baholash(
    token: str,
    ochiq_kalit: str,
    mahsulot: str,
    *,
    joriy_barmoq: dict[str, str] | None = None,
    hozir: datetime | None = None,
) -> Holat:
    """Token + shu mashina holatidan yakuniy xulosa chiqaradi.

    Tarmoqqa CHIQMAYDI — sof mantiq, shuning uchun testlash oson va
    internetsiz ham ishlaydi.
    """
    hozir = hozir or _hozir()

    if not token:
        return _bloklangan(
            "litsenziya_yoq",
            "Litsenziya kiritilmagan. Dasturni ishlatish uchun litsenziya kalitini kiriting.",
        )

    try:
        malumot = imzoni_tekshir(token, ochiq_kalit)
    except ImzoXatosi as xato:
        return _bloklangan(
            "imzo_notogri",
            "Litsenziya haqiqiy emas. Iltimos, ta'minotchiga murojaat qiling.",
            xato=str(xato),
        )

    # --- mahsulot mosligi ---------------------------------------------
    # Callcenter litsenziyasi bilan FaceControl ishlab ketmasin.
    token_mahsulot = str(malumot.get("mahsulot") or "")
    if token_mahsulot and mahsulot and token_mahsulot != mahsulot:
        return _bloklangan(
            "boshqa_mahsulot",
            "Bu litsenziya boshqa mahsulot uchun berilgan.",
            kutilgan=mahsulot, topilgan=token_mahsulot,
        )

    asos = {
        "mijoz": str(malumot.get("mijoz") or ""),
        "mahsulot": token_mahsulot,
        "lid": str(malumot.get("lid") or ""),
        "imkoniyat": list(malumot.get("imkoniyat") or []),
    }

    # --- barmoq izi ----------------------------------------------------
    saqlangan = malumot.get("barmoq") or {}
    if not isinstance(saqlangan, dict) or not saqlangan:
        return _bloklangan(
            "barmoq_yoq", "Litsenziya serverga bog'lanmagan.", **asos,
        )

    joriy = joriy_barmoq if joriy_barmoq is not None else barmoq_moduli.barmoq_izi()
    if not barmoq_moduli.mos_keladimi(saqlangan, joriy):
        ozgargan = barmoq_moduli.farqlar(saqlangan, joriy)
        return Holat(
            daraja="bloklangan", sabab="boshqa_server",
            xabar=("Bu litsenziya boshqa serverga berilgan. Dastur ko'chirilgan "
                   "yoki qurilma o'zgargan bo'lsa, ta'minotchiga murojaat qiling."),
            tafsilot={"ozgargan": ozgargan}, **asos,
        )

    # --- biznes muddati ------------------------------------------------
    muddat = _sana(malumot.get("muddat"))
    kun_qoldi = (muddat - hozir.date()).days if muddat else None

    if muddat and kun_qoldi is not None and kun_qoldi < 0:
        if -kun_qoldi > MUDDAT_MUHLAT_KUN:
            return Holat(
                daraja="bloklangan", sabab="muddat_tugagan",
                xabar=f"Litsenziya muddati {muddat.isoformat()} da tugagan.",
                muddat=muddat.isoformat(), kun_qoldi=kun_qoldi, **asos,
            )
        return Holat(
            daraja="faqat_oqish", sabab="muddat_tugagan",
            xabar=(f"Litsenziya muddati tugagan ({muddat.isoformat()}). "
                   f"Yangi ma'lumot yozilmayapti. "
                   f"{MUDDAT_MUHLAT_KUN + kun_qoldi} kundan so'ng dastur to'xtaydi."),
            muddat=muddat.isoformat(), kun_qoldi=kun_qoldi, **asos,
        )

    # --- aloqa muhlati (offline ishlash) --------------------------------
    tekshiruv = _vaqt(malumot.get("tekshiruv"))
    aloqa_kun = None
    if tekshiruv:
        aloqa_kun = (tekshiruv - hozir).days
        if hozir > tekshiruv:
            return Holat(
                daraja="faqat_oqish", sabab="aloqa_yoq",
                xabar=("Litsenziya serveri bilan uzoq vaqt aloqa bo'lmadi. "
                       "Internet ulanishini tekshiring — aloqa tiklanishi bilan "
                       "dastur o'zi to'liq rejimga qaytadi."),
                muddat=muddat.isoformat() if muddat else None,
                kun_qoldi=kun_qoldi, aloqa_kun_qoldi=aloqa_kun, **asos,
            )

    # --- ogohlantirishlar -----------------------------------------------
    ogoh = None
    if kun_qoldi is not None and kun_qoldi <= MUDDAT_OGOH_KUN:
        ogoh = ("muddat_yaqin",
                f"Litsenziya muddati {kun_qoldi} kundan so'ng tugaydi.")
    elif aloqa_kun is not None and aloqa_kun <= OGOH_KUN:
        ogoh = ("aloqa_uzilgan",
                f"Litsenziya serveri bilan aloqa yo'q. {aloqa_kun} kundan so'ng "
                f"dastur faqat o'qish rejimiga o'tadi.")

    if ogoh:
        return Holat(
            daraja="ogohlantirish", sabab=ogoh[0], xabar=ogoh[1],
            muddat=muddat.isoformat() if muddat else None,
            kun_qoldi=kun_qoldi, aloqa_kun_qoldi=aloqa_kun, **asos,
        )

    return Holat(
        daraja="ok", sabab="", xabar="",
        muddat=muddat.isoformat() if muddat else None,
        kun_qoldi=kun_qoldi, aloqa_kun_qoldi=aloqa_kun, **asos,
    )


# --- diskdagi holat -------------------------------------------------------

def tokenni_oqi(yol: str | Path) -> str:
    try:
        malumot = json.loads(Path(yol).read_text(encoding="utf-8"))
        return str(malumot.get("token") or "")
    except (OSError, ValueError):
        return ""


def tokenni_saqla(yol: str | Path, token: str, **qoshimcha: Any) -> None:
    """Tokenni atomik yozadi — yarim yozilgan fayl qolmasin."""
    p = Path(yol)
    p.parent.mkdir(parents=True, exist_ok=True)
    vaqtinchalik = p.with_suffix(".tmp")
    vaqtinchalik.write_text(
        json.dumps({"token": token, **qoshimcha}, ensure_ascii=False),
        encoding="utf-8",
    )
    vaqtinchalik.replace(p)


def holatni_ol(
    yol: str | Path, ochiq_kalit: str, mahsulot: str,
    *, joriy_barmoq: dict[str, str] | None = None, hozir: datetime | None = None,
) -> Holat:
    """Diskdagi litsenziyani o'qib, holatni qaytaradi.

    `joriy_barmoq` ATAYLAB parametr: barmoq izi tarmoqqa yuborilganda va
    tekshirilganda AYNAN BIR XIL usulda hisoblanishi shart. Ilgari tarmoq
    yo'li `LitsenziyaNazorati._barmoq()` ni, tekshiruv esa modul
    funksiyasini ishlatardi — ikkisi bir-biridan farq qilsa litsenziya
    faollashib, keyin darhol «boshqa server» deb bloklanardi.

    Kutilmagan xato yuz bersa `bloklangan` EMAS, `faqat_oqish` qaytaradi —
    fayl boshidagi izohga qarang.
    """
    try:
        return tokenni_baholash(
            tokenni_oqi(yol), ochiq_kalit, mahsulot,
            joriy_barmoq=joriy_barmoq, hozir=hozir,
        )
    except Exception:                               # noqa: BLE001
        log.exception("Litsenziyani tekshirishda kutilmagan xato")
        return Holat(
            daraja="faqat_oqish", sabab="ichki_xato",
            xabar=("Litsenziyani tekshirib bo'lmadi. Dastur cheklangan rejimda "
                   "ishlayapti — ta'minotchiga murojaat qiling."),
        )


def keyingi_aloqa(malumot: dict[str, Any], hozir: datetime | None = None) -> bool:
    """Hozir serverga «tirikman» yuborish vaqti keldimi?

    Har ishga tushganda emas, sutkada bir marta — server ham, tarmoq ham
    ortiqcha yuklanmasin.
    """
    hozir = hozir or _hozir()
    oxirgi = _vaqt(malumot.get("oxirgi_aloqa"))
    if oxirgi is None:
        return True
    return (hozir - oxirgi) >= timedelta(hours=20)
