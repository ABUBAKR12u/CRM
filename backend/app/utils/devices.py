import re

OS_RULES = (
    (r"Windows NT 10", "Windows 10/11"),
    (r"Windows NT 6\.3", "Windows 8.1"),
    (r"Windows NT 6\.1", "Windows 7"),
    (r"Windows", "Windows"),
    (r"iPhone|iPad|iPod", "iOS"),
    (r"Android", "Android"),
    (r"CrOS", "ChromeOS"),
    (r"Mac OS X|Macintosh", "macOS"),
    (r"Linux", "Linux"),
)
BROWSER_RULES = (
    (r"YaBrowser/", "Yandex Browser"),
    (r"Edg(e|A|iOS)?/", "Edge"),
    (r"OPR/|Opera", "Opera"),
    (r"SamsungBrowser/", "Samsung Internet"),
    (r"Telegram", "Telegram"),
    (r"Firefox/|FxiOS/", "Firefox"),
    (r"Chrome/|CriOS/", "Chrome"),
    (r"Safari/", "Safari"),
    (r"PostmanRuntime", "Postman"),
    (r"python-httpx|python-requests|curl/", "Dastur (API)"),
)


def first_match(rules, text, fallback):
    for pattern, name in rules:
        if re.search(pattern, text):
            return name
    return fallback


def describe_device(user_agent: str | None):
    text = user_agent or ""
    if re.search(r"iPad|Tablet", text) or (re.search(r"Android", text) and not re.search(r"Mobile", text)):
        device = "planshet"
    elif re.search(r"Mobi|iPhone|iPod|Android", text):
        device = "telefon"
    elif re.search(r"Windows|Macintosh|X11|CrOS|Linux", text):
        device = "kompyuter"
    else:
        device = "noma'lum"
    return {
        "device_type": device,
        "os": first_match(OS_RULES, text, "Noma'lum"),
        "browser": first_match(BROWSER_RULES, text, "Noma'lum"),
    }


def client_ip(request):
    return (request.client.host if request.client else "noma'lum")[:45]
