"""Restore an explicitly supplied VK session for a disposable CI browser."""
import json
import logging

from selenium.common.exceptions import WebDriverException


def restore_session(driver, raw_cookies: str) -> None:
    try:
        cookies = json.loads(raw_cookies)
    except (TypeError, ValueError):
        raise ValueError("VK session cookies must be a JSON array") from None

    if not isinstance(cookies, list) or not cookies:
        raise ValueError("VK session cookies must be a non-empty JSON array")

    # Selenium debug logging may include the cookie command and its values.
    logging.getLogger("selenium").setLevel(logging.WARNING)

    allowed = {"name", "value", "path", "secure", "httpOnly", "expiry", "sameSite"}
    driver.get("https://vk.ru/")

    restored = 0

    for cookie in cookies:
        if not isinstance(cookie, dict) or not isinstance(cookie.get("name"), str) or not isinstance(cookie.get("value"), str):
            raise ValueError("Each VK cookie must have a name and a value")

        domain = cookie.get("domain", "vk.ru")
        if not isinstance(domain, str):
            raise ValueError("VK cookie has an invalid domain")

        domain = domain.lstrip(".")

        if domain not in ("vk.ru", "vk.com"):
            raise ValueError("VK cookie has an unsupported domain")

        if domain != "vk.ru":
            continue

        clean_cookie = {key: value for key, value in cookie.items() if key in allowed}
        clean_cookie["domain"] = ".vk.ru"

        try:
            driver.add_cookie(clean_cookie)
            restored += 1
        except (WebDriverException, TypeError, ValueError):
            raise ValueError("Could not restore a VK session cookie") from None

    if not restored:
        raise ValueError("No cookies for vk.ru were supplied")
