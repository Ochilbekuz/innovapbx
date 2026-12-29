"""Server barmoq izi — litsenziyani AYNAN shu mashinaga bog'lash uchun.

NIMA HIMOYA QILADI VA NIMA QILMAYDI (buni bilib turish muhim)
─────────────────────────────────────────────────────────────
Barmoq izi «boshqa serverga o'rnatib qo'ydi» holatini to'xtatadi: yangi
o'rnatilgan tizimda `machine-id` boshqa bo'ladi, litsenziya mos kelmaydi.

Lekin barmoq izi VM NUSXASINI to'xtata OLMAYDI: virtual mashinani ko'chirsa
`machine-id` ham, disk UUID ham nusxaga o'tadi. Shuning uchun nusxani
boshqa mexanizm — server tomonidagi `nonce` almashinuvi — aniqlaydi
(qarang: `tekshir.py` va serverdagi `litsenziya.py`). Ikkala nusxa navbat
bilan «tirikman» yuborganda eskirgan nonce ko'rinadi va nusxa fosh bo'ladi.

QAYSI MANBALAR
──────────────
  machine-id  — asosiy. Tizim o'rnatilganda yaratiladi, qayta o'rnatilsa
                o'zgaradi. Konteynerdan ko'rinishi uchun host'dagi fayl
                mount qilinishi SHART (docker-compose'da ko'rsatilgan).
  disk UUID   — ildiz faylтизимi. `machine-id` o'chib ketsa zaxira bo'ladi.
  MAC         — FAQAT MA'LUMOT UCHUN. Tekshiruvga kirmaydi, chunki tarmoq
                kartasi almashtirilsa halol mijozning paneli o'chib qolardi.
                Admin panelida «nima o'zgardi» ni ko'rsatish uchun saqlanadi.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
from pathlib import Path

# Konteyner host'ning /etc/machine-id sini KO'RMAYDI — u alohida mount
# qilinadi. Ikkala yo'l ham tekshiriladi: mount bo'lsa host'niki, bo'lmasa
# konteynerniki (bu holda barmoq izi konteynerga bog'lanib qoladi va
# har qayta yaratishda o'zgaradi — shuning uchun mount juda muhim).
HOST_MACHINE_ID = "/host/etc/machine-id"
MACHINE_ID = "/etc/machine-id"


def _xesh(qiymat: str) -> str:
    """Xom qiymatlar hech qayerda saqlanmasin — faqat xeshi ketadi."""
    return hashlib.sha256(qiymat.strip().encode("utf-8")).hexdigest()[:32]


def _oqi(yol: str) -> str:
    try:
        matn = Path(yol).read_text(encoding="utf-8").strip()
        return matn if matn else ""
    except OSError:
        return ""


def _machine_id() -> str:
    return _oqi(HOST_MACHINE_ID) or _oqi(MACHINE_ID)


def _disk_uuid() -> str:
    """Ildiz bo'limining UUID'i."""
    # `/proc/cmdline` da ko'pincha `root=UUID=...` bo'ladi — konteynerdan ham
    # o'qiladi, chunki /proc host bilan umumiy.
    cmdline = _oqi("/proc/cmdline")
    mos = re.search(r"root=UUID=([0-9a-fA-F-]{8,})", cmdline)
    if mos:
        return mos.group(1)

    # Zaxira: lsblk (host'da ishlaganda mavjud)
    try:
        chiqish = subprocess.run(
            ["lsblk", "-no", "UUID"], capture_output=True, text=True, timeout=5,
        ).stdout
        for satr in chiqish.splitlines():
            satr = satr.strip()
            if len(satr) >= 8:
                return satr
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


def _mac() -> str:
    """Birinchi haqiqiy tarmoq kartasi (virtual/docker interfeyslarsiz)."""
    tarmoq = Path("/sys/class/net")
    if not tarmoq.is_dir():
        return ""
    nomlar = sorted(p.name for p in tarmoq.iterdir())
    for nom in nomlar:
        if nom == "lo" or nom.startswith(("docker", "br-", "veth", "virbr", "tun", "tap")):
            continue
        mac = _oqi(str(tarmoq / nom / "address"))
        # Konteynerdagi soxta MAC'lar va bo'sh qiymatlarni tashlab yuboramiz
        if mac and mac != "00:00:00:00:00:00" and not mac.startswith("02:42:"):
            return mac
    return ""


def barmoq_izi() -> dict[str, str]:
    """Shu mashinaning barmoq izini yig'adi.

    Qaytaradi: `{"mid": …, "disk": …, "mac": …}` — topilmagan manbalar
    umuman qo'shilmaydi (bo'sh satr emas), aks holda ikki xil «yo'q» holat
    bir-biriga mos kelib qolardi.
    """
    natija: dict[str, str] = {}
    if (mid := _machine_id()):
        natija["mid"] = _xesh(mid)
    if (disk := _disk_uuid()):
        natija["disk"] = _xesh(disk)
    if (mac := _mac()):
        natija["mac"] = _xesh(mac)
    return natija


# Tekshiruvga KIRADIGAN manbalar. `mac` ataylab yo'q — qarang: fayl boshidagi
# izoh. Tartib muhim: birinchisi ishonchliroq.
#
# `qol` — `LITSENZIYA_BARMOQ_QOSHIMCHA` orqali qo'lda berilgan qiymat.
# U SHU RO'YXATDA BO'LISHI SHART: serverdagi `barmoq_kaliti()` uni
# faollashtirishda qabul qiladi, shuning uchun tekshiruvda ham hisobga
# olinmasa — `mid`/`disk` yo'q mashinada litsenziya faollashib, keyin
# darhol «boshqa server» deb bloklanib qolardi.
QATTIQ = ("mid", "disk", "qol")


def mos_keladimi(saqlangan: dict[str, str], joriy: dict[str, str]) -> bool:
    """Litsenziyadagi barmoq izi shu mashinanikiga mos keladimi?

    Qoida: `QATTIQ` manbalardan ikkalasi ham bor bo'lsa — IKKALASI mos
    kelishi shart. Bittasi bo'lsa — o'sha bittasi. Hech biri bo'lmasa —
    tekshirib bo'lmaydi, `False`.

    «Kamida bittasi mos kelsa yetadi» degan yumshoq qoida ATAYLAB
    ishlatilmadi: u holda `machine-id` ni ko'chirib qo'yish yetarli
    bo'lardi.
    """
    umumiy = [k for k in QATTIQ if k in saqlangan and k in joriy]
    if not umumiy:
        return False
    return all(saqlangan[k] == joriy[k] for k in umumiy)


def farqlar(saqlangan: dict[str, str], joriy: dict[str, str]) -> list[str]:
    """Qaysi manba o'zgarganini aytadi — admin panelida ko'rsatish uchun."""
    natija = []
    for k in ("mid", "disk", "mac"):
        eski, yangi = saqlangan.get(k), joriy.get(k)
        if eski and yangi and eski != yangi:
            natija.append(k)
        elif eski and not yangi:
            natija.append(f"{k} (yo'qoldi)")
    return natija


def qisqa(izlar: dict[str, str]) -> str:
    """Admin panelida ko'rsatish uchun qisqa ko'rinish."""
    mid = izlar.get("mid") or izlar.get("disk") or "?"
    return mid[:12]


def env_dan_qoshimcha() -> dict[str, str]:
    """`LITSENZIYA_BARMOQ_QOSHIMCHA` orqali qo'lda qo'shimcha manba berish.

    Ba'zi virtual muhitlarda `machine-id` ham, disk UUID ham bo'lmaydi.
    Bunday holda o'rnatuvchi barqaror qiymat berishi mumkin.
    """
    qiymat = (os.getenv("LITSENZIYA_BARMOQ_QOSHIMCHA") or "").strip()
    return {"qol": _xesh(qiymat)} if qiymat else {}
