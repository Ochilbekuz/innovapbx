"""Pullik imkoniyat (feature) gate — bitta litsenziya ichidagi `imkoniyat`
ro'yxatiga qarab integratsiya/autodialer ochiladi.

Bu testlar `OCHIRILGAN` ni ataylab o'chiradi (conftest uni test uchun yoqib
qo'yadi) va `holat()` ni monkeypatch qiladi — tarmoqqa chiqmaydi.
"""
from __future__ import annotations

import pytest
from fastapi import HTTPException

from litsenziya_klient import mahsulot as m
from litsenziya_klient.tekshir import Holat


@pytest.fixture
def jonli(monkeypatch):
    """Litsenziya tekshiruvi YONIQ (OCHIRILGAN=False) va holatni biz beramiz."""
    monkeypatch.setattr(m, "OCHIRILGAN", False)

    def _ber(imkoniyat, daraja="ok"):
        monkeypatch.setattr(m, "holat", lambda *, qayta=False: Holat(daraja=daraja, imkoniyat=list(imkoniyat)))
    return _ber


async def test_imkoniyat_ochiq_bolsa_otadi(jonli):
    jonli(["integratsiya", "autodialer"])
    await m.imkoniyat_kerak("integratsiya")()
    await m.imkoniyat_kerak("autodialer")()


async def test_imkoniyat_yoq_bolsa_402(jonli):
    jonli(["integratsiya"])            # autodialer yo'q
    with pytest.raises(HTTPException) as xato:
        await m.imkoniyat_kerak("autodialer")()
    assert xato.value.status_code == 402
    assert xato.value.detail["detail"]["imkoniyat"] == "autodialer"


async def test_butunlay_bloklangan_bolsa_402(jonli):
    jonli(["autodialer"], daraja="bloklangan")   # ishlamaydi → imkoniyat ham yopiq
    with pytest.raises(HTTPException) as xato:
        await m.imkoniyat_kerak("autodialer")()
    assert xato.value.status_code == 402


def test_imkoniyat_bor_helper(jonli):
    jonli(["autodialer"])
    assert m.imkoniyat_bor("autodialer") is True
    assert m.imkoniyat_bor("integratsiya") is False


async def test_dialer_cycle_imkoniyatsiz_termaydi(monkeypatch):
    """Ish-nuqta gate: autodialer yo'q bo'lsa dialer_cycle 0 qaytaradi."""
    from app.services import campaign_dialer as d
    monkeypatch.setattr(m, "OCHIRILGAN", False)
    monkeypatch.setattr(m, "holat", lambda *, qayta=False: Holat(daraja="ok", imkoniyat=[]))
    dialed = await d.dialer_cycle(session_factory=None, ami=None, now=None)
    assert dialed == 0
