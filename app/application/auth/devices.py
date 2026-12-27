"""Подпись устройства для списка сессий: «iPhone · Safari»."""

_OS = (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"),
       ("Windows", "Windows"), ("Macintosh", "Mac"), ("Mac OS X", "Mac"), ("Linux", "Linux"))
# Порядок важен: в UA Edge и Яндекса есть «Chrome/», в UA Chrome — «Safari/».
_BROWSERS = (("Edg/", "Edge"), ("YaBrowser", "Яндекс Браузер"), ("FxiOS", "Firefox"),
             ("Firefox/", "Firefox"), ("CriOS", "Chrome"), ("Chrome/", "Chrome"),
             ("Safari/", "Safari"))


def device_label(user_agent: str | None) -> str:
    ua = user_agent or ""
    os_name = next((name for mark, name in _OS if mark in ua), "Устройство")
    browser = next((name for mark, name in _BROWSERS if mark in ua), "")
    if not browser and os_name in ("iPhone", "iPad"):
        browser = "приложение"  # PWA с экрана «Домой» и AltStore: в UA нет «Safari/»
    return f"{os_name} · {browser}" if browser else os_name
