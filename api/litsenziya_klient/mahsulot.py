"""Mahsulot tomonidagi butun litsenziya mantig'i — bitta joyda.

NEGA HAMMASI SHU YERDA
──────────────────────
Bu modul Nuitka bilan binarga (`.so`) kompilyatsiya qilinadi. Shuning uchun
litsenziyaga oid HAR QANDAY qaror — jumladan «qaysi imkoniyat ochiq» —
shu paketning ichida bo'lishi kerak. Ilova tomonida faqat import qoladi.

Pullik imkoniyatlar (feature) tekshiruvi ham shu yerda: `imkoniyat_kerak`
FastAPI dependency qaytaradi, u tokendagi `imkoniyat` ro'yxatiga qaraydi.
Bitta litsenziya — ichida bir nechta imkoniyat. Alohida litsenziya YO'Q.

SOZLAMALAR MUHITDAN OLINADI
───────────────────────────
Ilovaning konfiguratsiya fayliga bog'lanmaydi: qanchalik kam bog'liqlik
bo'lsa, modulni boshqa mahsulotga ko'chirish shunchalik oson.
"""
from __future__ import annotations

import logging
import os

from .nazorat import LitsenziyaNazorati
from .tekshir import Holat

log = logging.getLogger("litsenziya")

# ─────────────────────────── sozlamalar ───────────────────────────

MAHSULOT = (os.getenv("LITSENZIYA_MAHSULOT") or "innovapbx").strip()
OCHIQ_KALIT = (os.getenv("LITSENZIYA_OCHIQ_KALIT")
               or "kEuTyFpOGOQClvBuh9xz6r1ibO9ktRcDRkExhF_LB6U").strip()
SERVER = (os.getenv("LITSENZIYA_SERVERI")
          or "https://lic.uzmik.uz").strip().rstrip("/")
FAYL = os.path.join(
    (os.getenv("DATA_DIR") or os.getenv("APP_DATA_DIR") or "/app/data"),
    "litsenziya.json",
)
VERSIYA = (os.getenv("APP_VERSION") or "").strip()

# ⚠️ FAQAT ISHLAB CHIQISH VA TESTLAR UCHUN.
# Ishlab chiqarish image'ida hech qachon yoqilmaydi.
OCHIRILGAN = (os.getenv("LITSENZIYA_OCHIRILGAN") or "").strip().lower() in (
    "1", "true", "ha", "yes",
)

# Pullik imkoniyatlarning kanonik nomlari. Token `imkoniyat` ro'yxatida
# shu slug bo'lsa — ochiq.
IMKONIYAT_INTEGRATSIYA = "integratsiya"
IMKONIYAT_AUTODIALER = "autodialer"

# Litsenziya bloklangan bo'lsa ham ochiq qoladigan API yo'llari.
# Foydalanuvchi kalit kiritish uchun panelga kira olishi SHART.
OCHIQ_YOLLAR = (
    "/api/v1/litsenziya",           # holat va faollashtirish
    "/api/v1/auth",                 # kirish/chiqish
    "/api/v1/me",                   # joriy foydalanuvchi (panel yuklanishi)
)

# Bloklanganda qaytariladigan kod. 402 «Payment Required» — aynan shu
# holat uchun. 401 bo'lsa frontend «sessiya tugadi» deb kirish sahifasiga
# tashlaydi va foydalanuvchi haqiqiy sababni ko'rmaydi.
KOD = 402

_OCHIQ = Holat(daraja="ok", mijoz="(tekshiruv o'chirilgan)", mahsulot=MAHSULOT,
               imkoniyat=[IMKONIYAT_INTEGRATSIYA, IMKONIYAT_AUTODIALER])

nazorat = LitsenziyaNazorati(
    mahsulot=MAHSULOT, ochiq_kalit=OCHIQ_KALIT, server=SERVER,
    fayl=FAYL, versiya=VERSIYA,
)


# ─────────────────────────── holat ───────────────────────────

def holat(*, qayta: bool = False) -> Holat:
    if OCHIRILGAN:
        return _OCHIQ
    return nazorat.holat(qayta=qayta)


def ishlaydi() -> bool:
    return holat().ishlaydi


def yozish_mumkin() -> bool:
    return holat().yozish_mumkin


def imkoniyatlar() -> set[str]:
    """Hozir ochiq bo'lgan pullik imkoniyatlar to'plami."""
    return set(holat().imkoniyat or [])


def imkoniyat_bor(nom: str) -> bool:
    """Litsenziya ishlaydimi VA shu imkoniyat ochiqmi."""
    h = holat()
    return h.ishlaydi and nom in (h.imkoniyat or [])


async def boshlash() -> Holat:
    """Ishga tushganda chaqiriladi. HECH QACHON istisno ko'tarmaydi."""
    if OCHIRILGAN:
        log.warning("LITSENZIYA TEKSHIRUVI O'CHIRILGAN — faqat ishlab chiqish uchun")
        return _OCHIQ
    try:
        h = await nazorat.boshlash()
    except Exception:                               # noqa: BLE001
        log.exception("Litsenziyani tekshirishda kutilmagan xato")
        return holat(qayta=True)
    log.info("Litsenziya: %s%s", h.daraja, f" — {h.mijoz}" if h.mijoz else "")
    if h.xabar:
        log.warning("Litsenziya: %s", h.xabar)
    return h


async def faollashtir(kalit: str) -> Holat:
    if OCHIRILGAN:
        return _OCHIQ
    return await nazorat.faollashtir(kalit)


async def aloqa() -> None:
    """Kunlik «tirikman». Xato ko'tarmaydi."""
    if OCHIRILGAN:
        return
    try:
        await nazorat.aloqa()
    except Exception:                               # noqa: BLE001
        log.debug("Litsenziya aloqasi muvaffaqiyatsiz", exc_info=True)


# ─────────────────────────── imkoniyat qorovuli ───────────────────────────

def imkoniyat_kerak(nom: str):
    """`nom` pullik imkoniyati ochiq bo'lishini talab qiladigan FastAPI
    dependency qaytaradi. Ochiq bo'lmasa `HTTPException 402` ko'taradi.

    QAROR SHU YERDA (binarda): dependency faqat natijani ishlatadi, shuning
    uchun uni chetlab o'tish uchun kompilyatsiya qilingan modulni tahrirlash
    kerak bo'ladi.
    """
    from fastapi import HTTPException

    async def qorovul() -> None:
        if OCHIRILGAN:
            return
        h = holat()
        # Umuman bloklangan bo'lsa middleware allaqachon 402 beradi; bu —
        # faqat «ishlayapti, lekin bu imkoniyat tarifда yo'q» holati uchun.
        if h.ishlaydi and nom in (h.imkoniyat or []):
            return
        raise HTTPException(
            status_code=KOD,
            detail={
                "code": "imkoniyat",
                "message": f"«{nom}» imkoniyati litsenziyangizda yoq. Tarifni yangilang.",
                "status": KOD,
                "detail": {"imkoniyat": nom, "sabab": h.sabab or "imkoniyat_yoq"},
            },
        )

    return qorovul


# ─────────────────────────── qorovul (middleware) ───────────────────────────

def middleware_yasa():
    """Litsenziya BUTUNLAY bloklangan holatda API'ni yopadigan middleware."""
    from fastapi.responses import JSONResponse
    from starlette.middleware.base import BaseHTTPMiddleware

    class LitsenziyaMiddleware(BaseHTTPMiddleware):
        """IKKI QOIDA: (1) hech qachon istisno ko'tarmaydi; (2) faqat `/api/`
        cheklanadi — frontend/HTML ochiq qolsin, aks holda kalit kiritish
        sahifasiga yetib bo'lmaydi."""

        async def dispatch(self, sorov, keyingi):   # noqa: ANN001
            yol = sorov.url.path
            if not yol.startswith("/api/"):
                return await keyingi(sorov)
            if sorov.method == "OPTIONS" or yol.startswith(OCHIQ_YOLLAR):
                return await keyingi(sorov)
            try:
                joriy = holat()
            except Exception:                       # noqa: BLE001
                log.exception("Litsenziya qorovulida kutilmagan xato")
                return await keyingi(sorov)
            if joriy.ishlaydi:
                return await keyingi(sorov)
            return JSONResponse(
                status_code=KOD,
                content={"error": {
                    "code": "litsenziya",
                    "message": joriy.xabar or "Litsenziya tekshiruvidan otmadi.",
                    "status": KOD,
                    "detail": {"sabab": joriy.sabab},
                }},
            )

    return LitsenziyaMiddleware
