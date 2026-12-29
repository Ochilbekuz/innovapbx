"""Litsenziya holati va faollashtirish.

DIQQAT: bu marshrutlar litsenziya BLOKLANGAN holatda ham ochiq qoladi
(`litsenziya_klient.mahsulot.OCHIQ_YOLLAR`). Aks holda foydalanuvchi kalit
kiritadigan joyga ham yeta olmasdi va tizim o'zini o'zi qulflab qo'yardi.

Faollashtirish/yangilash — faqat superadmin (`*`): `/litsenziya` marshruti
ruxsat xaritasida yo'q, `check_access` esa fail-closed (`*` talab qiladi).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_access
from app.db.models import User
from app.services import litsenziya as xizmat
from app.services.audit import record_audit

router = APIRouter(prefix="/litsenziya", tags=["Litsenziya"])


class FaollashtirishSorovi(BaseModel):
    kalit: str = Field(..., min_length=4, max_length=60)


@router.get("", summary="Litsenziya holati")
async def holat():
    """Holatni qaytaradi (autentifikatsiyasiz).

    Kirish sahifasi va frontend imkoniyat qulfi shu ma'lumotga tayanadi.
    Ichida maxfiy narsa yo'q: mijoz nomi, muddat, holat va ochiq
    imkoniyatlar (`imkoniyat`), xolos.
    """
    return xizmat.holat().dict()


@router.post("/faollashtir", summary="Litsenziya kalitini kiritish")
async def faollashtir(
    tana: FaollashtirishSorovi,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_access),
):
    """Kalitni litsenziya markaziga yuboradi va tokenni saqlaydi."""
    natija = await xizmat.faollashtir(tana.kalit)
    await record_audit(
        session, tenant_id=str(user.tenant_id), user_id=str(user.id),
        action="litsenziya.faollashtir", entity="litsenziya", entity_id=natija.lid or None,
        diff={"daraja": natija.daraja, "sabab": natija.sabab},
        ip=request.client.host if request.client else None,
    )
    await session.commit()
    return natija.dict()


@router.post("/yangilash", summary="Litsenziyani darhol yangilash")
async def yangilash(
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_access),
):
    """«Tirikman» ni majburan yuboradi — kutmasdan tekshirish uchun."""
    await xizmat.aloqa()
    yangi = xizmat.holat(qayta=True)
    await record_audit(
        session, tenant_id=str(user.tenant_id), user_id=str(user.id),
        action="litsenziya.yangilash", entity="litsenziya",
        diff={"daraja": yangi.daraja},
        ip=request.client.host if request.client else None,
    )
    await session.commit()
    return yangi.dict()
