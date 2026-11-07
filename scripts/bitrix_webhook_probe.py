#!/usr/bin/env python3
"""Bitrix24 kiruvchi vebhuk imkoniyatlarini o'lchash (ilovasiz integratsiya mumkinmi?).

Ishlatish:
  python3 bitrix_webhook_probe.py https://PORTAL/rest/1/KOD/            # xavfsiz: hech narsa yaratmaydi
  python3 bitrix_webhook_probe.py https://PORTAL/rest/1/KOD/ --real     # sinov qo'ng'irog'i: register→show→finish

Xavfsiz rejimda yozuvchi metodlar BO'SH parametr bilan chaqiriladi: argument xatosi = auth'dan o'tdi (ruxsat bor),
WRONG_AUTH_TYPE / «контексте приложения» = faqat ilova. Faqat standart kutubxona.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

SINOV_RAQAM = "+998000000001"

# (metod, parametrlar, nima uchun kerak)
PROBES: list[tuple[str, dict, str]] = [
    ("scope", {}, "vebhuk huquqlari ro'yxati"),
    ("user.current", {}, "vebhuk egasi"),
    ("user.get", {"FILTER": {"ACTIVE": True}}, "xodimlarni sinxronlash"),
    ("telephony.externalcall.searchCrmEntities", {"PHONE_NUMBER": SINOV_RAQAM}, "mas'ulga yo'naltirish, mijoz ismi"),
    ("telephony.externalLine.get", {}, "liniyalar ro'yxati"),
    ("telephony.externalLine.add", {}, "liniya qo'shish"),
    ("telephony.externalcall.register", {}, "qo'ng'iroqni ro'yxatga olish + kartochka"),
    ("telephony.externalcall.show", {}, "kartochkani ko'rsatish"),
    ("telephony.externalcall.finish", {}, "qo'ng'iroqni yakunlash (davomiylik, holat)"),
    ("telephony.externalCall.attachRecord", {}, "yozuvni biriktirish"),
    ("voximplant.line.outgoing.get", {}, "standart chiquvchi liniya (click-to-call)"),
    ("event.get", {}, "hodisalar (click-to-call vebhuki)"),
    ("crm.activity.fields", {}, "zaxira: qo'ng'iroqni CRM faoliyati sifatida yozish"),
    ("crm.lead.fields", {}, "lid yaratish"),
    ("crm.timeline.comment.fields", {}, "zaxira: xronologiyaga izoh"),
    ("tasks.task.getFields", {}, "o'tkazib yuborilgan qo'ng'iroq → vazifa"),
    ("im.notify.system.add", {}, "zaxira: kartochka o'rniga bildirishnoma"),
    ("disk.storage.getlist", {}, "zaxira: yozuvni Diskka yuklash"),
]

_ARG_ERRORS = ("ARGUMENT", "ERROR_CORE", "INVALID_PHONE", "NOT_FOUND_USER", "ERROR_REQUIRED", "WRONG_PARAM")
_APP_ONLY_HINTS = ("WRONG_AUTH_TYPE", "контексте приложения", "context of an application", "application context")

BELGI = {"OK": "✅", "OK_ARG": "✅", "APP_ONLY": "⛔", "NO_SCOPE": "🔑", "NOT_FOUND": "❓", "ERROR": "⚠️"}


def normalize_hook(url: str) -> str:
    """`.../rest/1/kod/profile.json` yoki oxiri `/`siz → `.../rest/1/kod/`."""
    url = url.strip()
    head, sep, tail = url.partition("/rest/")
    parts = tail.split("/")[:2]
    return f"{head}{sep}{'/'.join(parts)}/"


def classify(status: int, body: dict) -> str:
    """Bitrix javobini bitta holatga ajratish (sof funksiya)."""
    if "result" in body and "error" not in body:
        return "OK"
    err = str(body.get("error", ""))
    text = f"{err} {body.get('error_description', '')}"
    if any(h.lower() in text.lower() for h in _APP_ONLY_HINTS):
        return "APP_ONLY"
    if err.lower() == "insufficient_scope":
        return "NO_SCOPE"
    if err == "ERROR_METHOD_NOT_FOUND":
        return "NOT_FOUND"
    if any(a in err.upper() for a in _ARG_ERRORS):
        return "OK_ARG"
    return "ERROR"


def call(hook: str, method: str, params: dict) -> tuple[int, dict]:
    req = urllib.request.Request(
        f"{hook}{method}.json", data=json.dumps(params).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {"error": f"HTTP_{e.code}"}


def run_safe(hook: str) -> list[dict]:
    rows = []
    for method, params, why in PROBES:
        status, body = call(hook, method, params)
        rows.append({"method": method, "why": why, "state": classify(status, body), "http": status,
                     "error": body.get("error"), "desc": str(body.get("error_description", ""))[:120],
                     "result": body.get("result") if method == "scope" else None})
    return rows


def run_real(hook: str, user_id: int) -> list[dict]:
    """Haqiqiy sinov qo'ng'irog'i: register(SHOW=1) → show → finish(304). Bitrix'da 1 ta o'tkazib yuborilgan yozuv qoladi."""
    steps = []
    status, body = call(hook, "telephony.externalcall.register", {
        "USER_ID": user_id, "PHONE_NUMBER": SINOV_RAQAM, "TYPE": 2, "SHOW": 1, "CRM_CREATE": 0,
        "LINE_NUMBER": "innova-sinov"})
    steps.append(("register", classify(status, body), body))
    call_id = (body.get("result") or {}).get("CALL_ID")
    if call_id:
        st2, b2 = call(hook, "telephony.externalcall.finish", {
            "CALL_ID": call_id, "USER_ID": user_id, "DURATION": 0, "STATUS_CODE": "304", "ADD_TO_CHAT": 0})
        steps.append(("finish", classify(st2, b2), b2))
    return [{"step": s, "state": st, "body": b} for s, st, b in steps]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("hook", help="kiruvchi vebhuk URL (https://PORTAL/rest/ID/KOD/)")
    ap.add_argument("--real", action="store_true", help="haqiqiy sinov qo'ng'irog'ini ham yuborish")
    ap.add_argument("--json", help="natijani JSON faylga yozish")
    a = ap.parse_args(argv)
    hook = normalize_hook(a.hook)

    err = call(hook, "scope", {})[1].get("error")
    if err:
        print(f"Vebhuk ishlamadi: {err} — URL yoki kodni tekshiring.")
        return 2
    rows = run_safe(hook)
    for r in rows:
        extra = f"  [{r['error']}: {r['desc']}]" if r["state"] not in ("OK",) and r["error"] else ""
        print(f"{BELGI[r['state']]} {r['state']:<9} {r['method']:<42} {r['why']}{extra}")
    scope = next((r["result"] for r in rows if r["method"] == "scope"), None)
    print(f"\nHuquqlar (scope): {scope}")

    report = {"hook_host": hook.split("/rest/")[0], "safe": rows}
    if a.real:
        me = call(hook, "user.current", {})[1].get("result") or {}
        report["real"] = run_real(hook, int(me.get("ID", 1)))
        for s in report["real"]:
            print(f"REAL {s['step']:<9} {BELGI[s['state']]} {s['state']}  {json.dumps(s['body'], ensure_ascii=False)[:160]}")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
