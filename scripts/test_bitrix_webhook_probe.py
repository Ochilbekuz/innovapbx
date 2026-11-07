"""bitrix_webhook_probe.classify — Bitrix javobini «ruxsat bor/yo'q» ga ajratish."""
from bitrix_webhook_probe import classify, normalize_hook


def test_result_bilan_javob_ruxsat():
    assert classify(200, {"result": {"ID": 1}}) == "OK"


def test_argument_xatosi_ruxsat_bor_degani():
    # Bo'sh parametr bilan chaqirilganda argument xatosi — auth tekshiruvidan o'tgan.
    for err in ("INVALID_ARGUMENT", "ERROR_ARGUMENT", "ERROR_CORE", "INVALID_PHONE_NUMBER"):
        assert classify(400, {"error": err, "error_description": "x"}) == "OK_ARG"


def test_ilova_konteksti_talab_qilinsa_taqiq():
    assert classify(401, {"error": "WRONG_AUTH_TYPE"}) == "APP_ONLY"
    assert classify(400, {"error": "ERROR_X", "error_description":
                          "Метод работает только в контексте приложения"}) == "APP_ONLY"


def test_scope_yetishmasa():
    assert classify(401, {"error": "insufficient_scope"}) == "NO_SCOPE"


def test_metod_topilmasa():
    assert classify(404, {"error": "ERROR_METHOD_NOT_FOUND"}) == "NOT_FOUND"


def test_notanish_xato():
    assert classify(500, {"error": "INTERNAL", "error_description": "boom"}) == "ERROR"


def test_vebhuk_url_normallashadi():
    assert normalize_hook("https://a.bitrix24.kz/rest/1/abc") == "https://a.bitrix24.kz/rest/1/abc/"
    assert normalize_hook(" https://a.bitrix24.kz/rest/1/abc/profile.json ") == "https://a.bitrix24.kz/rest/1/abc/"
