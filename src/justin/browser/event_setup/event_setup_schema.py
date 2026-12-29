"""VK's current React event settings form."""
from dataclasses import dataclass, fields
from datetime import datetime

from selenium.common.exceptions import NoSuchElementException, StaleElementReferenceException, TimeoutException
from selenium.webdriver.chrome.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait

from justin.browser.event_creation.event_creation_settings import Category
from justin.browser.event_setup.event_setup_settings import EventSetupSettings
from justin.browser.shared.control import Control
from justin.browser.shared.custom_select import option_by_value
from justin.browser.shared.event_title import validate_event_title
from justin.browser.shared.elements import by_css, by_xpath, found, type_into
from justin.browser.shared.save_button import click_save
from justin.shared.vk import VK_URL

_CATEGORIES = {
    Category.PARTY: "1103",
    Category.EXHIBITION: "1104",
    Category.TASTING: "1105",
    Category.MOVIE: "1106",
    Category.CONFERENCE: "1108",
    Category.LECTURE: "1109",
    Category.PRESENTATION: "1112",
    Category.LIVE_STREAM: "1113",
    Category.SALE: "1114",
    Category.SPORTING_EVENTS: "1115",
    Category.TOURNAMENT: "1117",
    Category.FESTIVAL: "1118",
    Category.FLASH_MOB: "1119",
    Category.CIRCUS: "1120",
    Category.HUMOR: "1121",
    Category.FAIR: "1122",
}


_SUBCATEGORIES = {
    Category.BLUES: ("1107", "2245"),
    Category.JAZZ: ("1107", "2246"),
    Category.INDIE: ("1107", "2247"),
    Category.CLASSICAL: ("1107", "2248"),
    Category.LATIN_MUSIC: ("1107", "2249"),
    Category.METAL: ("1107", "2250"),
    Category.RNB: ("1107", "2251"),
    Category.RAP_HIP_HOP: ("1107", "2252"),
    Category.OTHER: ("1107", "2253"),
    Category.ROCK: ("1107", "2254"),
    Category.DANCE: ("1107", "2255"),
    Category.FOLK: ("1107", "2256"),
    Category.ELECTRONIC: ("1107", "2257"),
    Category.WEDDING: ("1110", "2258"),
    Category.BIRTHDAY: ("1110", "2259"),
    Category.HOUSEWARMING_PARTY: ("1110", "2260"),
    Category.MEETING: ("1110", "2261"),
    Category.GUIDED_TOUR: ("1111", "2262"),
    Category.CAMPING: ("1111", "2263"),
    Category.TRAVEL: ("1111", "2264"),
    Category.PICNIC: ("1111", "2265"),
    Category.PLAY: ("1116", "2266"),
    Category.OPERA: ("1116", "2267"),
    Category.BALLET_DANCING: ("1116", "2268"),
    Category.MUSICAL: ("1116", "2269"),
    Category.FOR_KIDS: ("1116", "2270"),
}


def _field_by_label(russian: str, english: str):
    text = "normalize-space(translate(., '\u00a0', ' '))"

    return by_xpath(f".//span[{text}='{russian}' or {text}='{english}']/../..//input")

class Selectors:
    MAIN = by_css("[role='main']")
    TITLE = by_css("[role='main'] input[maxlength='48']")
    COMBOBOX = by_css("input[role='combobox']")
    NATIVE_SELECT = by_css("select:not([aria-hidden='true'])")
    OPTION = by_css("[role='option']")
    PAGE_ADDRESS = _field_by_label("Ссылка на сообщество", "Community link")
    COVER = by_xpath(".//*[@role='button'][contains(translate(., '\u00a0', ' '), 'Обложка мероприятия') or contains(., 'Event cover')]")
    WEBSITE = _field_by_label("Сайт", "Website")
    PHONE = _field_by_label("Телефон", "Phone")
    EMAIL = _field_by_label("Email", "Email")
    DATE_SEGMENT = by_css("[role='spinbutton']")


def _controls(main: WebElement) -> list[WebElement] | None:
    controls = main.find_elements(*Selectors.COMBOBOX)

    if len(controls) in (4, 5):
        return controls

    return None


def _select(driver: WebDriver, wait: WebDriverWait, main: WebElement, index: int, value: str) -> None:
    controls = main.find_elements(*Selectors.COMBOBOX)

    driver.execute_script("arguments[0].click()", controls[index])

    option = found(wait, lambda d: next((el for el in d.find_elements(*by_css(option_by_value(value)))
                                         if el.is_displayed()), None))

    option.click()

    native = main.find_elements(*Selectors.NATIVE_SELECT)[index]

    if native.get_attribute("value") != value:
        raise ValueError(f"Select {index} did not retain {value!r}")


def _set_city(driver: WebDriver, wait: WebDriverWait, main: WebElement, value: str) -> None:
    city = main.find_elements(*Selectors.COMBOBOX)[-1]

    city.click()
    city.send_keys("\ue003" * len(city.get_attribute("value") or ""))
    city.send_keys(value)

    options = found(wait, lambda d: [el for el in d.find_elements(*Selectors.OPTION)
                                     if el.is_displayed() and el.get_attribute("label") == value] or None)

    if len(options) != 1:
        raise ValueError(f"Ambiguous city {value!r}: {len(options)} matches")

    options[0].click()

    wait.until(lambda d: d.find_elements(*by_css("[role='main'] input[role='combobox']"))[-1].get_attribute("value") == value)


def _set_date(main: WebElement, index: int, dt: datetime) -> None:
    values = (dt.day, dt.month, dt.year, dt.hour, dt.minute)

    for offset, value in enumerate(values):
        segment = main.find_elements(*Selectors.DATE_SEGMENT)[index * 5 + offset]

        segment.click()
        segment.send_keys(str(value))

    segments = main.find_elements(*Selectors.DATE_SEGMENT)[index * 5:index * 5 + 5]
    actual = [int(el.get_attribute("aria-valuenow") or "") for el in segments]

    if actual != list(values):
        raise ValueError(f"Date was not applied: {actual}")


@dataclass(frozen=True)
class TextField(Control[str | None]):
    locator: tuple[str, str]

    def read(self, scope: WebElement) -> str | None:
        return scope.find_element(*self.locator).get_attribute("value")

    def write(self, value: str | None, scope: WebElement, driver: WebDriver, wait: WebDriverWait) -> None:
        if value is None:
            raise ValueError("Text value is required")

        element = scope.find_element(*self.locator)
        element.clear()
        type_into(element, value)


class CategoryField(Control[Category | None]):
    def read(self, scope: WebElement) -> Category | None:
        selects = scope.find_elements(*Selectors.NATIVE_SELECT)
        parent = selects[0].get_attribute("value")
        child = None

        if len(scope.find_elements(*Selectors.COMBOBOX)) == 5:
            child = selects[1].get_attribute("value")

        return next((category for category, ids in _SUBCATEGORIES.items() if ids == (parent, child)),
                    next((category for category, identifier in _CATEGORIES.items() if identifier == parent), None))

    def write(self, value: Category | None, scope: WebElement, driver: WebDriver, wait: WebDriverWait) -> None:
        if value in _SUBCATEGORIES:
            category, subcategory = _SUBCATEGORIES[value]
        elif value in _CATEGORIES:
            category, subcategory = _CATEGORIES[value], None
        else:
            raise ValueError(f"Unsupported event category in current VK form: {value}")

        _select(driver, wait, scope, 0, category)

        count = 4

        if subcategory is not None:
            count = 5

        def controls_ready(driver: WebDriver):
            controls = scope.find_elements(*Selectors.COMBOBOX)

            if len(controls) == count:
                return controls

            return None

        found(wait, controls_ready)

        if subcategory is not None:
            _select(driver, wait, scope, 1, subcategory)


@dataclass(frozen=True)
class SelectField(Control[int | None]):
    index: int

    def position(self, scope: WebElement) -> int:
        return self.index + len(scope.find_elements(*Selectors.COMBOBOX)) - 4

    def read(self, scope: WebElement) -> int | None:
        value = scope.find_elements(*Selectors.NATIVE_SELECT)[self.position(scope)].get_attribute("value")

        if value is not None and value.isdigit():
            return int(value)

        return None

    def write(self, value: int | None, scope: WebElement, driver: WebDriver, wait: WebDriverWait) -> None:
        if value is None:
            raise ValueError("Select value is required")

        _select(driver, wait, scope, self.position(scope), str(abs(value)))

    def set_value(self, value: int | None, scope: WebElement, driver: WebDriver, wait: WebDriverWait) -> bool:
        if value is not None:
            value = abs(value)

        return super().set_value(value, scope, driver, wait)

    def verify(self, value: int | None, scope: WebElement) -> None:
        if value is not None:
            value = abs(value)

        super().verify(value, scope)


class CityField(Control[str | None]):
    def read(self, scope: WebElement) -> str | None:
        return scope.find_elements(*Selectors.COMBOBOX)[-1].get_attribute("value")

    def write(self, value: str | None, scope: WebElement, driver: WebDriver, wait: WebDriverWait) -> None:
        if value is None:
            raise ValueError("City is required")

        _set_city(driver, wait, scope, value)


@dataclass(frozen=True)
class DateField(Control[datetime | None]):
    index: int

    @staticmethod
    def normalized(value: datetime | None) -> datetime | None:
        if value is not None:
            return value.replace(second=0, microsecond=0, tzinfo=None)

        return None

    def set_value(self, value: datetime | None, scope: WebElement, driver: WebDriver, wait: WebDriverWait) -> bool:
        return super().set_value(self.normalized(value), scope, driver, wait)

    def verify(self, value: datetime | None, scope: WebElement) -> None:
        super().verify(self.normalized(value), scope)

    def read(self, scope: WebElement) -> datetime | None:
        segments = scope.find_elements(*Selectors.DATE_SEGMENT)[self.index * 5:self.index * 5 + 5]
        values = [segment.get_attribute("aria-valuenow") for segment in segments]

        if len(values) != 5 or any(value is None for value in values):
            return None

        try:
            day, month, year, hour, minute = (int(value or "") for value in values)
            return datetime(year, month, day, hour, minute)
        except ValueError:
            return None

    def write(self, value: datetime | None, scope: WebElement, driver: WebDriver, wait: WebDriverWait) -> None:
        if value is None:
            raise ValueError("Date is required")

        _set_date(scope, self.index, value)


@dataclass(frozen=True)
class GeneralForm:
    description: TextField = TextField(by_css("textarea"))
    website: TextField = TextField(Selectors.WEBSITE)
    phone: TextField = TextField(Selectors.PHONE)
    email: TextField = TextField(Selectors.EMAIL)
    page_address: TextField = TextField(Selectors.PAGE_ADDRESS)
    title: TextField = TextField(by_css("input[maxlength='48']"))
    category: CategoryField = CategoryField()
    is_closed: SelectField = SelectField(1)
    organiser_id: SelectField = SelectField(2)
    city: CityField = CityField()
    start_dt: DateField = DateField(0)
    end_dt: DateField = DateField(1)

    def controls(self, settings: EventSetupSettings):
        for field in fields(self):
            value = getattr(settings, field.name)

            if value is not None:
                yield getattr(self, field.name), value


def _apply_form(settings: EventSetupSettings, driver: WebDriver, wait: WebDriverWait) -> None:
    if settings.title is not None:
        validate_event_title(settings.title)

    if settings.category is not None and settings.category not in _CATEGORIES and settings.category not in _SUBCATEGORIES:
        raise ValueError(f"Unsupported event category in current VK form: {settings.category.name}")

    found(wait, lambda d: d.find_element(*Selectors.TITLE))
    main = driver.find_element(*Selectors.MAIN)
    found(wait, lambda d: _controls(main))

    for control, value in GeneralForm().controls(settings):
        control.set_value(value, main, driver, wait)

    click_save(driver, wait)


def _verify_form(settings: EventSetupSettings, driver: WebDriver, wait: WebDriverWait) -> None:
    expected_count = None

    if settings.category is not None:
        expected_count = 4

        if settings.category in _SUBCATEGORIES:
            expected_count = 5

    last_error = None

    def verified(d: WebDriver) -> bool:
        nonlocal last_error

        try:
            main = d.find_element(*Selectors.MAIN)
            controls = _controls(main)
            if not controls or (expected_count is not None and len(controls) != expected_count):
                return False

            for control, value in GeneralForm().controls(settings):
                control.verify(value, main)
            return True
        except (NoSuchElementException, StaleElementReferenceException):
            return False
        except ValueError as error:
            last_error = error
            return False

    try:
        wait.until(verified)
    except TimeoutException:
        if last_error is not None:
            raise last_error from None
        raise


@dataclass(frozen=True)
class EventSetupSchema:
    _SETTINGS_URL_TMPL: str = VK_URL + "/event{event_id}/settings"

    def __call__(self, event_id: int, settings: EventSetupSettings,
                 driver: WebDriver, wait: WebDriverWait) -> None:
        driver.get(self._SETTINGS_URL_TMPL.format(event_id=event_id))

        _apply_form(settings, driver, wait)
        driver.refresh()
        _verify_form(settings, driver, wait)
