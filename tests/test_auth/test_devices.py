"""Подпись устройства в списке сессий."""
import pytest

from app.application.auth.devices import device_label

IPHONE_SAFARI = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
                 "(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1")
# PWA с экрана «Домой» и обёртка AltStore (WKWebView): в UA нет «Safari/»
IPHONE_APP = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
              "(KHTML, like Gecko) Mobile/15E148")
WIN_CHROME = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/131.0.0.0 Safari/537.36")
WIN_EDGE = WIN_CHROME + " Edg/131.0.0.0"
WIN_YANDEX = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/130.0.0.0 YaBrowser/24.12.0.0 Safari/537.36")
MAC_FIREFOX = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.5; rv:133.0) Gecko/20100101 Firefox/133.0"
ANDROID_CHROME = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/131.0.0.0 Mobile Safari/537.36")


@pytest.mark.parametrize("ua, label", [
    (IPHONE_SAFARI, "iPhone · Safari"),
    (IPHONE_APP, "iPhone · приложение"),
    (WIN_CHROME, "Windows · Chrome"),
    (WIN_EDGE, "Windows · Edge"),
    (WIN_YANDEX, "Windows · Яндекс Браузер"),
    (MAC_FIREFOX, "Mac · Firefox"),
    (ANDROID_CHROME, "Android · Chrome"),
    (None, "Устройство"),
    ("", "Устройство"),
])
def test_device_label(ua, label):
    assert device_label(ua) == label
