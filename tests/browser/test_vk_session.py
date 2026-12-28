import json
from unittest.mock import Mock

import pytest
from selenium.common.exceptions import WebDriverException

from tests.browser.vk_session import restore_session


def test_restores_only_vk_ru_cookies_without_unrecognised_attributes():
    driver = Mock()
    cookies = [
        {"name": "a", "value": "secret", "domain": ".vk.ru", "path": "/", "unknown": "ignored"},
        {"name": "b", "value": "secret", "domain": ".vk.com"},
    ]

    restore_session(driver, json.dumps(cookies))

    driver.get.assert_called_once_with("https://vk.ru/")
    driver.add_cookie.assert_called_once_with({"name": "a", "value": "secret", "domain": ".vk.ru", "path": "/"})


@pytest.mark.parametrize("cookies", ["invalid", "[]", '{"name": "x"}', '[{"name": "x"}]'])
def test_rejects_invalid_cookie_data(cookies):
    with pytest.raises(ValueError):
        restore_session(Mock(), cookies)


def test_does_not_expose_cookie_on_driver_error():
    driver = Mock()
    driver.add_cookie.side_effect = WebDriverException("secret")

    with pytest.raises(ValueError, match="Could not restore") as error:
        restore_session(driver, '[{"name":"a","value":"secret"}]')

    assert "secret" not in str(error.value)
