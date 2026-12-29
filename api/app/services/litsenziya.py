"""Litsenziya — mantiq kompilyatsiya qilingan modulda.

Bu fayl ATAYLAB yupqa: litsenziyaga oid har qanday QAROR
`litsenziya_klient.mahsulot` ichida, u esa image'da binarga (`.so`)
aylantiriladi. Bu yerda faqat qayta eksport bor.

Sozlamalar muhit o'zgaruvchilari orqali beriladi
(`LITSENZIYA_SERVERI`, `LITSENZIYA_OCHIQ_KALIT`, `LITSENZIYA_MAHSULOT`).
"""
from __future__ import annotations

from litsenziya_klient.mahsulot import (           # noqa: F401
    IMKONIYAT_AUTODIALER,
    IMKONIYAT_INTEGRATSIYA,
    OCHIRILGAN,
    aloqa,
    boshlash,
    faollashtir,
    holat,
    imkoniyat_bor,
    imkoniyat_kerak,
    imkoniyatlar,
    ishlaydi,
    yozish_mumkin,
)

__all__ = [
    "IMKONIYAT_AUTODIALER", "IMKONIYAT_INTEGRATSIYA", "OCHIRILGAN",
    "aloqa", "boshlash", "faollashtir", "holat", "imkoniyat_bor",
    "imkoniyat_kerak", "imkoniyatlar", "ishlaydi", "yozish_mumkin",
]
