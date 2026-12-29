import pytest
from selenium.common.exceptions import NoSuchElementException

from justin.browser.sections import section_schema


class Switch:
    def __init__(self, value):
        self.value = value

    def get_attribute(self, name):
        assert name == "aria-checked"

        return self.value


class Scope:
    def __init__(self, switch):
        self.switch = switch

    def find_elements(self, *args):
        return [self.switch]


class Driver:
    def __init__(self, lands=True):
        self.lands = lands
        self.clicks = 0

    def execute_script(self, script, switch):
        self.clicks += 1

        if self.lands:
            if switch.value == "true":
                switch.value = "false"
            else:
                switch.value = "true"


@pytest.mark.parametrize("initial,wanted", [("true", True), ("false", False), ("true", False), ("false", True)])
def test_switch_applies_requested_value(monkeypatch, initial, wanted):
    monkeypatch.setattr(section_schema.time, "sleep", lambda seconds: None)
    switch = Switch(initial)
    driver = Driver()

    changed = section_schema.Switch().set_value(wanted, Scope(switch), driver, None)

    assert switch.value == str(wanted).lower()
    assert changed == (initial != str(wanted).lower())
    assert driver.clicks == int(changed)


def test_switch_rejects_failed_click(monkeypatch):
    monkeypatch.setattr(section_schema.time, "sleep", lambda seconds: None)

    with pytest.raises(ValueError):
        section_schema.Switch().set_value(True, Scope(Switch("false")), Driver(lands=False), None)


def test_switch_rejects_missing_state():
    with pytest.raises(ValueError, match="Invalid state for switch"):
        section_schema.Switch().set_value(True, Scope(Switch(None)), Driver(), None)


def test_row_rejects_neighbouring_section_switch():
    from unittest.mock import Mock

    row = Mock()

    def find_elements(by, selector):
        if selector == "span":
            return [Mock(text="Музыка"), Mock(text="Фото")]

        return [Mock()]

    row.find_elements.side_effect = find_elements
    driver = Mock()
    driver.find_element.return_value = row

    with pytest.raises(NoSuchElementException):
        section_schema._row(driver, "Музыка")
