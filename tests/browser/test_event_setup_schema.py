from datetime import datetime
from typing import cast

import pytest

from selenium.webdriver.chrome.webdriver import WebDriver

from justin.browser.event_creation.event_creation_settings import Category
from justin.browser.event_setup import event_setup_schema
from justin.browser.event_setup.event_setup_schema import EventSetupSchema, _CATEGORIES, _SUBCATEGORIES
from justin.browser.event_setup.event_setup_settings import EventSetupSettings
from tests.browser.fakes import fast_wait


def test_category_mapping_covers_all_categories() -> None:
    assert set(_CATEGORIES).isdisjoint(_SUBCATEGORIES)
    assert set(_CATEGORIES) | set(_SUBCATEGORIES) == set(Category)


def test_opens_settings_and_applies_form(monkeypatch) -> None:
    calls = []

    class Driver:
        def get(self, url):
            calls.append(url)

        def refresh(self):
            calls.append("refresh")

    monkeypatch.setattr(event_setup_schema, "_apply_form", lambda settings, driver, wait: calls.append(settings))
    monkeypatch.setattr(event_setup_schema, "_verify_form", lambda settings, driver, wait: calls.append("verify"))

    settings = EventSetupSettings(title="Example")

    EventSetupSchema()(7, settings, cast(WebDriver, Driver()), fast_wait(None))

    assert calls == ["https://vk.ru/event7/settings", settings, "refresh", "verify"]


@pytest.mark.parametrize("title", ["x" * 49, "😀" * 25])
def test_title_over_limit_is_rejected_before_changing_form(title: str) -> None:
    with pytest.raises(ValueError, match="48 characters"):
        event_setup_schema._apply_form(EventSetupSettings(title=title), None, None)


def test_form_reports_title_lost_after_reload() -> None:
    class Element:
        def get_attribute(self, name):
            return "Old title"

    class Main:
        def find_elements(self, *args):
            return [Element()] * 4

        def find_element(self, *args):
            return Element()

    class Driver:
        def find_element(self, by, selector):
            if selector == "[role='main']":
                return Main()

            return Element()

    driver = Driver()

    with pytest.raises(ValueError, match="expected"):
        event_setup_schema._verify_form(EventSetupSettings(title="New title"), driver, fast_wait(driver))


def test_form_only_changes_requested_text_fields(monkeypatch) -> None:
    class Element:
        def __init__(self):
            self.cleared = 0
            self.typed = ""

        def get_attribute(self, name):
            return self.typed

        def clear(self):
            self.typed = ""
            self.cleared += 1

        def send_keys(self, value):
            self.typed += value

    class Main:
        def __init__(self):
            self.fields = {key: Element() for key in ("textarea", "website", "phone", "email", "title")}

        def find_element(self, by, selector):
            if "maxlength" in selector:
                return self.fields["title"]

            if selector == "textarea":
                return self.fields["textarea"]

            if "Website" in selector:
                return self.fields["website"]

            if "Phone" in selector:
                return self.fields["phone"]

            if "Email" in selector:
                return self.fields["email"]

            raise AssertionError(selector)

        def find_elements(self, by, selector):
            return [object()] * 4

    class Driver:
        def __init__(self):
            self.main = Main()
            self.title = self.main.fields["title"]

        def find_element(self, by, selector):
            if "maxlength='48'" in selector:
                return self.title

            return self.main

    driver = Driver()
    saved = []
    monkeypatch.setattr(event_setup_schema, "click_save", lambda driver, wait: saved.append(True))
    monkeypatch.setattr(event_setup_schema, "type_into", lambda element, value: element.send_keys(value))

    event_setup_schema._apply_form(EventSetupSettings(title="Name", email="x@y.ru"), driver, fast_wait(driver))

    assert (driver.title.cleared, driver.title.typed) == (1, "Name")
    assert (driver.main.fields["email"].cleared, driver.main.fields["email"].typed) == (1, "x@y.ru")
    assert all(driver.main.fields[key].cleared == 0 for key in ("textarea", "website", "phone"))
    assert saved == [True]


def test_form_routes_selects_city_and_dates(monkeypatch) -> None:
    from datetime import datetime

    class Element:
        def clear(self):
            pass

    class Main:
        def find_element(self, *args):
            return Element()

        def find_elements(self, *args):
            return [object()] * 4

    class Driver:
        def __init__(self):
            self.main = Main()

        def find_element(self, by, selector):
            if selector == "[role='main']":
                return self.main

            return Element()

    calls = []

    monkeypatch.setattr(
        event_setup_schema.Control, "set_value",
        lambda self, value, scope, driver, wait: self.write(value, scope, driver, wait),
    )
    monkeypatch.setattr(event_setup_schema, "_select", lambda d, w, m, i, v: calls.append(("select", i, v)))
    monkeypatch.setattr(event_setup_schema, "_set_city", lambda d, w, m, v: calls.append(("city", v)))
    monkeypatch.setattr(event_setup_schema, "_set_date", lambda m, i, v: calls.append(("date", i, v)))
    monkeypatch.setattr(event_setup_schema, "click_save", lambda d, w: calls.append(("save",)))

    start = datetime(2026, 6, 1, 12, 0)
    end = datetime(2026, 6, 1, 16, 0)
    settings = EventSetupSettings(
        category=Category.CIRCUS,
        is_closed=False,
        organiser_id=-42,
        city="Москва",
        start_dt=start,
        end_dt=end,
    )
    driver = Driver()

    event_setup_schema._apply_form(settings, driver, fast_wait(driver))

    assert calls == [
        ("select", 0, "1120"),
        ("select", 1, "0"),
        ("select", 2, "42"),
        ("city", "Москва"),
        ("date", 0, start),
        ("date", 1, end),
        ("save",),
    ]


def test_subcategory_shifts_access_and_organiser(monkeypatch) -> None:
    class Main:
        def find_elements(self, *args):
            return [object()] * 5

    class Driver:
        def __init__(self):
            self.main = Main()

        def find_element(self, by, selector):
            if selector == "[role='main']":
                return self.main

            return object()

    calls = []

    monkeypatch.setattr(
        event_setup_schema.Control, "set_value",
        lambda self, value, scope, driver, wait: self.write(value, scope, driver, wait),
    )
    monkeypatch.setattr(event_setup_schema, "_select", lambda d, w, m, i, v: calls.append((i, v)))
    monkeypatch.setattr(event_setup_schema, "click_save", lambda d, w: None)

    driver = Driver()

    event_setup_schema._apply_form(
        EventSetupSettings(category=Category.ROCK, is_closed=True, organiser_id=-42), driver, fast_wait(driver),
    )

    assert calls == [(0, "1107"), (1, "2254"), (2, "1"), (3, "42")]


def test_form_rechecks_requested_fields_after_refresh(monkeypatch) -> None:
    from unittest.mock import Mock

    from justin.browser.shared.control import Control

    class Field(Control):
        def read(self, scope):
            return scope.saved

        def write(self, value, scope, driver, wait):
            scope.draft = value

    main = Mock()
    main.saved = "before"
    main.draft = "before"
    main.find_elements.return_value = [Mock()] * 4
    driver = Mock()
    driver.find_element.return_value = main
    driver.refresh.side_effect = lambda: setattr(main, "draft", main.saved)
    monkeypatch.setattr(event_setup_schema.GeneralForm, "controls", lambda self, settings: [(Field(), settings.title)])
    monkeypatch.setattr(event_setup_schema, "click_save", lambda driver, wait: None)
    # The input accepts the draft, but VK does not persist it after Save.
    monkeypatch.setattr(Field, "set_value", lambda self, value, scope, driver, wait: self.write(value, scope, driver, wait))

    with pytest.raises(ValueError, match="expected"):
        EventSetupSchema()(7, EventSetupSettings(title="after"), driver, fast_wait(driver))

    assert main.draft == "before"



def test_regular_category_waits_for_subcategory_to_disappear(monkeypatch) -> None:
    from unittest.mock import Mock

    main = Mock()
    main.find_elements.side_effect = [[object()] * 5, [object()] * 4]
    calls = []

    monkeypatch.setattr(event_setup_schema, "_select", lambda d, w, m, i, v: calls.append((i, v)))

    event_setup_schema.CategoryField().write(Category.CIRCUS, main, Mock(), fast_wait(None))

    assert calls == [(0, "1120")]
    assert main.find_elements.call_count == 2


@pytest.mark.parametrize("field,value,actual", [
    (event_setup_schema.SelectField(1), True, 0),
    (event_setup_schema.SelectField(2), -42, 43),
    (event_setup_schema.CityField(), "Москва", "Казань"),
    (event_setup_schema.DateField(0), datetime(2026, 6, 1, 12, 0), datetime(2026, 6, 2, 12, 0)),
])
def test_field_verification_rejects_lost_values(monkeypatch, field, value, actual) -> None:
    monkeypatch.setattr(type(field), "read", lambda self, scope: actual)

    with pytest.raises(ValueError, match="expected"):
        field.verify(value, None)


def test_verification_reacquires_main_after_react_replaces_it() -> None:
    from unittest.mock import Mock

    from selenium.common.exceptions import StaleElementReferenceException

    stale = Mock()
    stale.find_elements.side_effect = StaleElementReferenceException()
    main = Mock()
    main.find_elements.return_value = [Mock()] * 4
    main.find_element.return_value.get_attribute.return_value = "Name"
    driver = Mock()
    driver.find_element.side_effect = [stale, main]

    event_setup_schema._verify_form(EventSetupSettings(title="Name"), driver, fast_wait(driver))

    assert driver.find_element.call_count == 2


@pytest.mark.parametrize("index", [0, 1])
def test_date_compares_only_wall_clock_minutes(monkeypatch, index) -> None:
    from datetime import timedelta, timezone
    from unittest.mock import Mock

    field = event_setup_schema.DateField(index)
    value = datetime(2026, 6, 1, 12, 30, 45, 123, tzinfo=timezone(timedelta(hours=3)))
    monkeypatch.setattr(event_setup_schema.DateField, "read", lambda self, scope: datetime(2026, 6, 1, 12, 30))
    driver = Mock()

    assert field.set_value(value, Mock(), driver, Mock()) is False
    field.verify(value, Mock())
    driver.execute_script.assert_not_called()
