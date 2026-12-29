"""Token imzosini TEKSHIRISH (mahsulot tomonida).

ATAYLAB imzolash funksiyasi yo'q.

Bu kod mijozning serveriga boradi. U yerda imzolash mantiqi umuman
bo'lmasligi kerak — bo'lsa, kodni o'qigan odam «qanday qilib token
yasash» ni ko'radi. Serverdagi `backend/app/core/crypto.py` da imzolash
bor, u hech qachon tarqatilmaydi.

Shu sababdan base64 yordamchilari takrorlangan — kutubxona mustaqil
bo'lishi va serverdagi kodga bog'lanmasligi kerak.
"""
from __future__ import annotations

import base64
import json
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


class ImzoXatosi(Exception):
    """Token soxta, buzilgan yoki boshqa kalit bilan imzolangan."""


def _b64d(matn: str) -> bytes:
    qoldiq = len(matn) % 4
    if qoldiq:
        matn += "=" * (4 - qoldiq)
    return base64.urlsafe_b64decode(matn.encode("ascii"))


def tekshir(token: str, ochiq_kalit_b64: str) -> dict[str, Any]:
    """Imzoni tekshiradi va ichidagi ma'lumotni qaytaradi.

    Bu funksiya FAQAT imzoga javob beradi. Muddat, barmoq izi va bloklanish
    `tekshir.py` da alohida ko'riladi.
    """
    if not token or "." not in token:
        raise ImzoXatosi("Token ko'rinishi noto'g'ri")

    tana, _, imzo_b64 = token.partition(".")
    if not tana or not imzo_b64:
        raise ImzoXatosi("Token ko'rinishi noto'g'ri")

    try:
        imzo = _b64d(imzo_b64)
        kalit = Ed25519PublicKey.from_public_bytes(_b64d(ochiq_kalit_b64))
    except Exception as xato:                       # noqa: BLE001
        raise ImzoXatosi("Token yoki kalitni o'qib bo'lmadi") from xato

    try:
        kalit.verify(imzo, tana.encode("ascii"))
    except InvalidSignature as xato:
        raise ImzoXatosi("Imzo mos kelmadi") from xato

    try:
        return json.loads(_b64d(tana))
    except Exception as xato:                       # noqa: BLE001
        raise ImzoXatosi("Token ichidagi ma'lumot buzuq") from xato
