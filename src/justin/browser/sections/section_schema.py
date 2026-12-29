"""Controls on the current VK event section pages."""
import time
from dataclasses import dataclass, fields
from enum import Enum

from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.chrome.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait

from justin.browser.sections.section_settings import AddAllowed, PostsPublishing, SectionSettings
from justin.browser.shared.control import Control
from justin.browser.shared.elements import by_css, by_xpath, found, switch_state
from justin.browser.shared.pacing import AFTER_ACTION, pause


_LABELS = {
    "Посты": "Posts",
    "Видео": "Videos",
    "Клипы": "Clips",
    "Фото": "Photos",
    "Обсуждения": "Topics",
    "Музыка": "Music",
    "Файлы": "Files",
    "Услуги": "Services",
    "Канал": "Channel",
    "Чаты": "Chats",
    "Статьи": "Articles",
    "Моменты": "Moments",
    "Товары": "Products",
    "Настроить": "Set up",
    "Сохранить": "Save",
    "Отмена": "Cancel",
    "Все подписчики": "All followers",
    "Администраторы и редакторы": "Administrators and editors",
}


def _text(text: str) -> str:
    normalized = "normalize-space(translate(., '\u00a0', ' '))"
    translated = _LABELS.get(text, text)

    return f"{normalized}='{text}' or {normalized}='{translated}'"


_NOT_SECTIONS = {"Настроить", "Сохранить", "Отмена", "Все подписчики", "Администраторы и редакторы"}

_SECTION_NAMES = {name: {name, translated} for name, translated in _LABELS.items() if name not in _NOT_SECTIONS}


def _row(driver: WebDriver, label: str) -> WebElement:
    locator = by_xpath(f"//*[@role='main']//span[{_text(label)}]"
                       "/ancestor::div[.//*[@role='switch']][1]")

    row = driver.find_element(*locator)
    titles = {" ".join(span.text.split()) for span in row.find_elements(*by_css("span"))}
    foreign = [name for name, forms in _SECTION_NAMES.items() if name != label and titles & forms]

    # A row without its own switch resolves to the whole list, with somebody else's switch first.
    if foreign or len(row.find_elements(*by_css("[role='switch']"))) != 1:
        raise NoSuchElementException(f"Section {label!r} has no switch of its own")

    return row


_SWITCH = by_css("[role='switch']")
_PUBLISHING = by_css("button[aria-expanded]")
_DIALOG = by_css("[role='dialog']")

_LIST_SAVE_DELAY = 3  # list switches save asynchronously; leaving at once can cancel the request
_RADIO_DELAY = 1
_DIALOG_SAVE_DELAY = 3


def _button(text: str):
    return by_xpath(f".//button[{_text(text)}]")


@dataclass(frozen=True)
class Switch(Control[bool]):
    index: int = 0

    def read(self, scope: WebElement) -> bool:
        return switch_state(scope.find_elements(*_SWITCH)[self.index])

    def write(self, value: bool, scope: WebElement, driver: WebDriver, wait: WebDriverWait) -> None:
        driver.execute_script("arguments[0].click()", scope.find_elements(*_SWITCH)[self.index])

        time.sleep(_LIST_SAVE_DELAY)


@dataclass(frozen=True)
class Radio[E: Enum](Control[E | None]):
    labels: tuple[tuple[E, str], ...]

    def _radio(self, scope: WebElement, label: str) -> WebElement:
        return scope.find_element(*by_xpath(f".//label[.//*[{_text(label)}]]//input[@type='radio']"))

    def read(self, scope: WebElement) -> E | None:
        return next((value for value, label in self.labels if self._radio(scope, label).is_selected()), None)

    def write(self, value: E | None, scope: WebElement, driver: WebDriver, wait: WebDriverWait) -> None:
        radio = self._radio(scope, next(label for v, label in self.labels if v == value))

        driver.execute_script("arguments[0].click()", radio)
        wait.until(lambda d: radio.is_selected())
        time.sleep(_RADIO_DELAY)


@dataclass(frozen=True)
class Dropdown[E: Enum](Control[E | None]):
    labels: tuple[tuple[E, str], ...]

    def read(self, scope: WebElement) -> E | None:
        shown = scope.find_element(*_PUBLISHING).text.strip()

        return next((value for value, label in self.labels if shown in (label, _LABELS[label])), None)

    def write(self, value: E | None, scope: WebElement, driver: WebDriver, wait: WebDriverWait) -> None:
        trigger = scope.find_element(*_PUBLISHING)
        options = by_xpath(f"//*[{_text(next(label for v, label in self.labels if v == value))}]")

        trigger.click()

        choice = found(wait, lambda d: next((el for el in d.find_elements(*options)
                                             if el.is_displayed() and el != trigger), None))

        driver.execute_script("arguments[0].click()", choice)
        wait.until(lambda d: self.read(scope) == value)


@dataclass(frozen=True)
class SectionSchema:
    """A row of a section list. A subclass with controls has a dialog: every field that is
    a Control takes the settings field of the same name."""
    label: str
    enabled = Switch()

    def __call__(self, settings: SectionSettings, driver: WebDriver, wait: WebDriverWait) -> None:
        row = self._row(driver, wait)

        if self.enabled.set_value(settings.enabled, row, driver, wait):
            driver.refresh()
            self.enabled.verify(settings.enabled, self._row(driver, wait))

        controls = self._controls()

        if not settings.enabled or not controls:
            return

        dialog = self._open(driver, wait)

        for name, control in controls:
            control.set_value(getattr(settings, name), dialog, driver, wait)

        dialog.find_element(*_button("Сохранить")).click()
        time.sleep(_DIALOG_SAVE_DELAY)
        driver.refresh()

        dialog = self._open(driver, wait)

        for name, control in controls:
            control.verify(getattr(settings, name), dialog)

        dialog.find_element(*_button("Отмена")).click()
        pause(AFTER_ACTION)

    def _controls(self) -> list[tuple[str, Control]]:
        return [(f.name, control) for f in fields(self)
                if isinstance(control := getattr(self, f.name), Control)]

    def _row(self, driver: WebDriver, wait: WebDriverWait) -> WebElement:
        return found(wait, lambda d: _row(d, self.label))

    def _open(self, driver: WebDriver, wait: WebDriverWait) -> WebElement:
        row = self._row(driver, wait)
        configure = found(wait, lambda d: row.find_elements(*by_xpath(f".//*[{_text('Настроить')}]")) or None)

        driver.execute_script("arguments[0].click()", configure[-1])

        return found(wait, lambda d: next((el for el in d.find_elements(*_DIALOG) if el.is_displayed()), None))


_ADD_ALLOWED = Radio(((AddAllowed.MEMBERS, "Все подписчики"),
                      (AddAllowed.ADMINS_AND_EDITORS, "Администраторы и редакторы")))

_PUBLISHING_OPTIONS = Dropdown(((PostsPublishing.ALL_FOLLOWERS, "Все подписчики"),
                                (PostsPublishing.ADMINS_AND_EDITORS, "Администраторы и редакторы")))


@dataclass(frozen=True)
class PermissionsSectionSchema(SectionSchema):
    add_allowed: Radio[AddAllowed] = _ADD_ALLOWED


@dataclass(frozen=True)
class PostsSchema(SectionSchema):
    publishing: Dropdown[PostsPublishing] = _PUBLISHING_OPTIONS
    sharing_disabled: Switch = Switch(index=1)
