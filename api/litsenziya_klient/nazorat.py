"""Mahsulot ishlatadigan yuqori darajali interfeys.

Mahsulot tomonida ishlatilishi:

    from litsenziya_klient import LitsenziyaNazorati

    nazorat = LitsenziyaNazorati(
        mahsulot="callcenter",
        ochiq_kalit=OCHIQ_KALIT,          # build paytida muhrlanadi
        server="https://lic.uzmik.uz",
        fayl="/app/data/litsenziya.json",
        versiya=APP_VERSION,
    )

    await nazorat.boshlash()              # ishga tushganda
    holat = nazorat.holat()               # istalgan joyda

TARMOQ XATOLARI HECH QACHON KO'TARILMAYDI. Litsenziya serveri o'chiq
bo'lsa ham mahsulot ishga tushishi shart — offline muhlat aynan shuning
uchun bor.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from . import barmoq as barmoq_moduli
from .tekshir import Holat, holatni_ol, keyingi_aloqa, tokenni_saqla

log = logging.getLogger(__name__)

SORQV_VAQTI = 12.0          # soniya — panel ishga tushishi kechikmasin


class LitsenziyaNazorati:
    def __init__(
        self, *, mahsulot: str, ochiq_kalit: str, server: str,
        fayl: str | Path, versiya: str = "",
    ) -> None:
        self.mahsulot = mahsulot
        self.ochiq_kalit = ochiq_kalit
        self.server = server.rstrip("/")
        self.fayl = Path(fayl)
        self.versiya = versiya
        self._holat: Holat | None = None

    # ─────────────────────────── holat ───────────────────────────

    def holat(self, *, qayta: bool = False) -> Holat:
        """Joriy holat. Natija keshlanadi — har so'rovda fayl o'qilmasin."""
        if self._holat is None or qayta:
            # Barmoq izi tarmoqqa yuborilgani bilan AYNI usulda hisoblanadi —
            # `self._barmoq()`. Ikki xil yo'l bo'lsa litsenziya faollashib,
            # keyin darhol «boshqa server» deb bloklanib qolardi.
            self._holat = holatni_ol(
                self.fayl, self.ochiq_kalit, self.mahsulot,
                joriy_barmoq=self._barmoq(),
            )
        return self._holat

    def _yon_malumot(self) -> dict[str, Any]:
        try:
            import json
            return json.loads(self.fayl.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _barmoq(self) -> dict[str, str]:
        return {**barmoq_moduli.barmoq_izi(), **barmoq_moduli.env_dan_qoshimcha()}

    # ─────────────────────────── amallar ───────────────────────────

    async def faollashtir(self, kalit: str) -> Holat:
        """Foydalanuvchi kiritgan kalit bilan litsenziyani shu serverga bog'laydi.

        Tarmoq xatosi bo'lsa `LitsenziyaXatosi` emas, tushunarli xabarli
        `Holat` qaytadi — panel uni foydalanuvchiga ko'rsatadi.
        """
        javob = await self._sorov("/api/v1/faollashtir", {
            "kalit": kalit.strip().upper(),
            "mahsulot": self.mahsulot,
            "barmoq": self._barmoq(),
            "versiya": self.versiya,
        })
        if isinstance(javob, Holat):
            return javob

        tokenni_saqla(
            self.fayl, javob["token"],
            lid=javob.get("lid", ""),
            oxirgi_aloqa=datetime.now(timezone.utc).isoformat(),
        )
        return self.holat(qayta=True)

    async def boshlash(self) -> Holat:
        """Ishga tushganda chaqiriladi: kerak bo'lsa «tirikman» yuboradi."""
        holat = self.holat(qayta=True)
        if holat.sabab == "litsenziya_yoq":
            return holat                      # faollashtirilmagan — aloqa keraksiz

        yon = self._yon_malumot()
        if not keyingi_aloqa(yon):
            return holat

        await self.aloqa()
        return self.holat(qayta=True)

    async def aloqa(self) -> None:
        """«Tirikman» — muvaffaqiyatli bo'lsa offline muhlat uzayadi."""
        yon = self._yon_malumot()
        lid = str(yon.get("lid") or "")
        if not lid:
            # Eski faylda `lid` bo'lmasligi mumkin — tokendan olamiz
            holat = self.holat()
            lid = holat.lid
        if not lid:
            return

        nonce = ""
        try:
            from .imzo import tekshir as imzoni_tekshir
            nonce = str(imzoni_tekshir(
                str(yon.get("token") or ""), self.ochiq_kalit,
            ).get("nonce") or "")
        except Exception:                     # noqa: BLE001
            pass

        javob = await self._sorov("/api/v1/aloqa", {
            "lid": lid, "barmoq": self._barmoq(),
            "nonce": nonce, "versiya": self.versiya,
        })
        if isinstance(javob, Holat):
            # Tarmoq yoki server xatosi — mavjud token o'z muhlatigacha ishlaydi
            return

        tokenni_saqla(
            self.fayl, javob["token"], lid=javob.get("lid", lid),
            oxirgi_aloqa=datetime.now(timezone.utc).isoformat(),
        )
        self._holat = None

    # ─────────────────────────── tarmoq ───────────────────────────

    async def _sorov(self, yol: str, tana: dict[str, Any]) -> dict[str, Any] | Holat:
        """Xato bo'lsa istisno EMAS, tushunarli `Holat` qaytaradi."""
        try:
            async with httpx.AsyncClient(timeout=SORQV_VAQTI) as klient:
                javob = await klient.post(f"{self.server}{yol}", json=tana)
        except httpx.HTTPError as xato:
            log.warning("Litsenziya serveriga ulanib bo'lmadi: %s", xato)
            return Holat(
                daraja="bloklangan", sabab="server_yoq",
                xabar=("Litsenziya serveriga ulanib bo'lmadi. Internet "
                       "ulanishini tekshiring va qayta urinib ko'ring."),
            )

        if javob.status_code == 200:
            return javob.json()

        sabab, xabar = "server_xatosi", "Litsenziya serveri xato qaytardi."
        try:
            tafsilot = (javob.json() or {}).get("detail") or {}
            if isinstance(tafsilot, dict):
                sabab = str(tafsilot.get("sabab") or sabab)
                xabar = str(tafsilot.get("xabar") or xabar)
        except ValueError:
            pass
        log.warning("Litsenziya serveri rad etdi: %s — %s", sabab, xabar)
        return Holat(daraja="bloklangan", sabab=sabab, xabar=xabar)
