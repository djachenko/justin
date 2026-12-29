"""Top-level schema for configuring a VK event after creation."""
from dataclasses import dataclass
from typing import Callable

from selenium.webdriver.chrome.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait

from justin.browser.event_settings.event_settings_settings import (
    ActionType, AddressesSettings, AgeRestriction, CommentsSettings, CtaSettings, EventSettingsSettings,
    ExtrasSettings, LinksSettings, MessagesSettings, PriorityBlock, SettingsMenuSettings,
)
from justin.browser.event_setup.event_setup_schema import EventSetupSchema
from justin.browser.sections.section_schema import PermissionsSectionSchema, PostsSchema, SectionSchema
from justin.browser.sections.section_settings import ContentSettings, SectionsConfig
from justin.browser.shared.custom_select import set_custom_select
from justin.browser.shared.elements import by_css, by_testid, by_xpath, found, present, switch_state, type_into
from justin.browser.shared.pacing import AFTER_ACTION, PAGE_SETTLE, pause
from justin.browser.shared.page import wait_for_content
from justin.browser.shared.save_button import click_save
from justin.shared.vk import VK_URL


class Messages:
    """The messages page keeps its state in a hidden native select — values, not labels."""
    SELECT = "settings_messages_enabled"


class Pages:
    CONTENT_TABS = VK_URL + "/event{event_id}/settings/content_tabs"
    SECTIONS = VK_URL + "/event{event_id}/settings/sections"


_SWITCH_LABELS = {
    "Co-creatorship in posts and clips": "Соавторство в постах и клипах",
    "Story replies": "Ответы на истории",
    "Show in community": "Показывать в сообществе",
    "Show community in left menu of VK": "Показывать сообщество в левом меню ВКонтакте",
}

_AGE_RESTRICTION_NAMES = {
    AgeRestriction.NO_RESTRICTION: "no-restrictions",
    AgeRestriction.RESTRICTION_16: "16-and-more",
    AgeRestriction.RESTRICTION_18: "18-and-more",
}

_UNSUPPORTED_SECTIONS = (
    "music",
    "files",
)

_UNSUPPORTED_PAGES = (
    "followers",
    "chats",
    "apps",
    "event_log",
)

_COMMENT_SWITCH_FIELDS = (
    "enable_replies",
    "disable_replies_from_groups",
    "obscene_filter",
    "toxic_filter",
    "obscene_stopwords",
)


def _page_switch(driver: WebDriver, label: str) -> WebElement:
    if label == "Import to community":
        switches = driver.find_elements(*by_css("[role='main'] section:has(input[type='url']) [role='switch']"))
    elif label in ("Show action button", "Show in community"):
        switches = driver.find_elements(*by_css("[role='main'] [role='switch']"))
    else:
        switches = []

    visible_switches = [switch for switch in switches if switch.is_displayed()]

    if len(visible_switches) == 1:
        return visible_switches[0]

    # VK may visually replace the native input while retaining it as the sole switch.
    if not visible_switches and len(switches) == 1:
        return switches[0]

    text = "normalize-space(translate(., '\u00a0', ' '))"

    russian = _SWITCH_LABELS.get(label, label)
    locator = by_xpath(f"//*[@role='main']//span[{text}='{label}' or {text}='{russian}']"
                       "/ancestor::*[.//*[@role='switch']][1]//*[@role='switch']")

    return driver.find_element(*locator)


def _set_page_switch(driver: WebDriver, wait: WebDriverWait, label: str, enabled: bool) -> bool:
    switch = found(wait, lambda d: _page_switch(d, label))

    if switch_state(switch, label) == enabled:
        return False

    driver.execute_script("arguments[0].click()", switch)

    pause(PAGE_SETTLE)

    if switch_state(_page_switch(driver, label), label) != enabled:
        raise ValueError(f"Switch {label!r} did not retain the requested state")

    return True


def _save_page_switches(driver: WebDriver, wait: WebDriverWait, values: list[tuple[str, bool]]) -> None:
    _save_switches(driver, wait, values, explicit_save=True)


def _save_auto_switches(driver: WebDriver, wait: WebDriverWait, values: list[tuple[str, bool]]) -> None:
    _save_switches(driver, wait, values, explicit_save=False)


def _save_switches(driver: WebDriver, wait: WebDriverWait, values: list[tuple[str, bool]],
                   explicit_save: bool) -> None:
    changed = False

    for label, value in values:
        changed = _set_page_switch(driver, wait, label, value) or changed

    if not changed:
        return

    if explicit_save:
        click_save(driver, wait)

    pause(PAGE_SETTLE)
    driver.refresh()

    for label, value in values:
        switch = found(wait, lambda d: _page_switch(d, label))

        if switch_state(switch, label) != value:
            raise ValueError(f"Switch {label!r} did not retain its value after saving")


def _set_age_restriction(driver: WebDriver, wait: WebDriverWait, value: AgeRestriction) -> None:
    selector = by_css(f"input[name='{_AGE_RESTRICTION_NAMES[value]}']")
    radio = present(wait, selector)

    if radio.is_selected():
        return

    driver.execute_script("arguments[0].click()", radio)

    section = radio.find_element(*by_xpath("ancestor::section[1]"))
    button = section.find_element(*by_css("button[type='submit']"))

    driver.execute_script("arguments[0].click()", button)
    pause(PAGE_SETTLE)

    driver.refresh()

    if not present(wait, selector).is_selected():
        raise ValueError("Age restriction did not persist")


def _set_rss(driver: WebDriver, wait: WebDriverWait, settings: ExtrasSettings) -> None:
    label = "Import to community"

    switch = found(wait, lambda d: _page_switch(d, label))
    state = switch_state(switch, label)

    if settings.rss is not None:
        enabled = settings.rss
    else:
        enabled = state

    section = switch.find_element(*by_xpath("ancestor::section[1]"))

    feed = section.find_element(*by_css("input[type='url']"))
    current_url = feed.get_attribute("value") or ""
    target_url = current_url

    if settings.rss_feed_url is not None:
        target_url = settings.rss_feed_url

    details = (settings.rss_feed_url, settings.rss_publish_as_article, settings.rss_hide_link)

    if enabled and not target_url.strip():
        raise ValueError("Cannot enable RSS without a configured feed URL")

    if not enabled and any(value is not None for value in details):
        raise ValueError("RSS details cannot be changed while RSS is disabled")

    changed = False

    if state != enabled:
        changed = _set_page_switch(driver, wait, label, enabled)
        switch = found(wait, lambda d: _page_switch(d, label))
        section = switch.find_element(*by_xpath("ancestor::section[1]"))
        feed = section.find_element(*by_css("input[type='url']"))

    if settings.rss_feed_url is not None and current_url != target_url:
        feed.clear()
        type_into(feed, target_url)
        changed = True

    checkboxes = section.find_elements(*by_css("form input[type='checkbox']"))

    if len(checkboxes) != 2:
        raise ValueError(f"Expected two RSS options, got {len(checkboxes)}")

    for checkbox, expected in zip(checkboxes, details[1:]):
        if expected is not None and checkbox.is_selected() != expected:
            driver.execute_script("arguments[0].click()", checkbox)
            changed = True

    if not changed:
        return

    button = section.find_element(*by_css("form button[type='submit']"))
    driver.execute_script("arguments[0].click()", button)
    pause(PAGE_SETTLE)
    driver.refresh()

    switch = found(wait, lambda d: _page_switch(d, label))

    if switch_state(switch, label) != enabled:
        raise ValueError("RSS setting did not persist")
    section = switch.find_element(*by_xpath("ancestor::section[1]"))

    if settings.rss_feed_url is not None:
        feed = section.find_element(*by_css("input[type='url']"))

        if feed.get_attribute("value") != target_url:
            raise ValueError("RSS feed URL did not persist")
    checkboxes = section.find_elements(*by_css("form input[type='checkbox']"))

    if len(checkboxes) != 2:
        raise ValueError(f"Expected two RSS options, got {len(checkboxes)}")

    for checkbox, expected in zip(checkboxes, details[1:]):
        if expected is not None and checkbox.is_selected() != expected:
            raise ValueError("RSS option did not persist")


def _set_custom_select(driver: WebDriver, wait: WebDriverWait, testid: str, value: str) -> None:
    """Set a VKUI CustomSelect by value — both the state and the check come from the
    hidden native select, so nothing here depends on the interface language."""
    native = present(wait, by_css(f"select[data-testid='{testid}']"))

    if native.get_attribute("value") == value:
        return

    holder = driver.find_element(*by_css(f"input[data-testid='{testid}']"))

    set_custom_select(driver, wait, holder, value)

    shown = native.get_attribute("value")

    if shown != value:
        raise ValueError(f"Select {testid!r} holds {shown!r}, expected {value!r}")


_PRIORITY_OPTIONS = {
    PriorityBlock.HIDDEN: ("nothing", "Don't show"),
    PriorityBlock.DONUT: ("donut", "VK Donut"),
    PriorityBlock.PRODUCTS: ("market", "Products"),
    PriorityBlock.SERVICES: ("services", "Services"),
    PriorityBlock.CHANNEL: ("channel", "Channel"),
    PriorityBlock.MUSIC: ("music", "Music"),
    PriorityBlock.MENU: ("menu", "Menu"),
}


def _priority_button(driver: WebDriver, value: PriorityBlock) -> WebElement | None:
    icon, english = _PRIORITY_OPTIONS[value]
    candidates = [el for el in driver.find_elements(*by_css("[role='main'] [role='button'][aria-pressed]"))
                  if el.is_displayed()]
    matches = [el for el in candidates if el.find_elements(
        *by_css(f"svg[class*='illustration_communities_block_{icon}_']"))]

    if not matches:
        matches = [el for el in candidates if el.text.strip() == english]

    if len(matches) > 1:
        raise ValueError(f"Ambiguous priority block {value.name!r}")

    if matches:
        return matches[0]

    return None


class PriorityBlockSchema:
    def __call__(self, event_id: int, value: PriorityBlock,
                 driver: WebDriver, wait: WebDriverWait) -> None:
        driver.get(f"{VK_URL}/event{event_id}/settings/primary_block")
        button = found(wait, lambda d: _priority_button(d, value))

        if button.get_attribute("aria-pressed") == "true":
            return

        driver.execute_script("arguments[0].click()", button)
        pause(PAGE_SETTLE)
        driver.refresh()
        button = found(wait, lambda d: _priority_button(d, value))

        if button.get_attribute("aria-pressed") != "true":
            raise ValueError(f"Priority block {value.name!r} did not persist")


def _apply_sections_page(event_id, driver, wait, url, sections):
    pending = [(name, value, schema) for name, value, schema in sections if value is not None]

    if not pending:
        return

    driver.get(url.format(event_id=event_id))

    for name, value, schema in pending:
        print(f"    [{name}] {value}")
        schema(value, driver, wait)


@dataclass(frozen=True)
class ContentSchema:
    posts: PostsSchema = PostsSchema("Посты")
    videos: PermissionsSectionSchema = PermissionsSectionSchema("Видео")
    clips: SectionSchema = SectionSchema("Клипы")

    def __call__(self, event_id: int, settings: ContentSettings,
                 driver: WebDriver, wait: WebDriverWait) -> None:
        _apply_sections_page(event_id, driver, wait, Pages.CONTENT_TABS, (
            ("posts", settings.posts, self.posts),
            ("videos", settings.videos, self.videos),
            ("clips", settings.clips, self.clips),
        ))


@dataclass(frozen=True)
class SectionsSchema:
    photos: PermissionsSectionSchema = PermissionsSectionSchema("Фото")
    topics: PermissionsSectionSchema = PermissionsSectionSchema("Обсуждения")
    music: SectionSchema = SectionSchema("Музыка")
    files: SectionSchema = SectionSchema("Файлы")
    services: SectionSchema = SectionSchema("Услуги")
    channel: SectionSchema = SectionSchema("Канал")
    chats: SectionSchema = SectionSchema("Чаты")
    articles: SectionSchema = SectionSchema("Статьи")
    moments: SectionSchema = SectionSchema("Моменты")
    products: SectionSchema = SectionSchema("Товары")

    @staticmethod
    def validate(settings: SectionsConfig) -> None:
        for name in _UNSUPPORTED_SECTIONS:
            value = getattr(settings, name)

            if value is not None and value.enabled:
                raise ValueError(f"No supported add-permission control for {name} in the current event UI")

    def __call__(self, event_id: int, settings: SectionsConfig,
                 driver: WebDriver, wait: WebDriverWait) -> None:
        self.validate(settings)
        _apply_sections_page(event_id, driver, wait, Pages.SECTIONS, (
            ("photos", settings.photos, self.photos),
            ("topics", settings.topics, self.topics),
            ("music", settings.music, self.music),
            ("files", settings.files, self.files),
            ("services", settings.services, self.services),
            ("channel", settings.channel, self.channel),
            ("chats", settings.chats, self.chats),
            ("articles", settings.articles, self.articles),
            ("moments", settings.moments, self.moments),
            ("products", settings.products, self.products),
        ))


class CtaSchema:
    @staticmethod
    def validate(settings: CtaSettings) -> None:
        if settings.action_value is not None and settings.action_type != ActionType.EMAIL:
            raise NotImplementedError("An action value currently requires the email action")

        if not settings.enabled and any(value is not None for value in (
            settings.action_type, settings.button_text, settings.action_value,
        )):
            raise ValueError("Cannot configure a disabled action button")

    def __call__(self, event_id: int, s: CtaSettings, driver: WebDriver, wait: WebDriverWait) -> None:
        """CTA — call to action: the action button in the community header ("Write", "Go to").

        VK now uses a switch and an explicit Save button.
        """
        self.validate(s)
        driver.get(f"{VK_URL}/event{event_id}/settings/cta")

        wait_for_content(wait)

        label = "Show action button"

        if s.enabled:
            current_action = present(wait, by_css("select[id='action_button_action_type']")).get_attribute("value")

            if s.action_type == ActionType.EMAIL or (s.action_type is None and current_action == ActionType.EMAIL.value):
                email = s.action_value

                if email is None:
                    email = present(wait, by_css("input#action_button_email[type='email']")).get_attribute("value")

                if not email or not email.strip():
                    raise ValueError("Cannot enable an email action button without an email address")

        if s.action_type is None and s.button_text is None and s.action_value is None:
            _save_page_switches(driver, wait, [(label, s.enabled)])

            return

        changed = _set_page_switch(driver, wait, label, s.enabled)

        action_type = None

        if s.action_type is not None:
            action_type = s.action_type.value

        selections = (
            ("action_button_action_type", action_type),
            ("action_button_button_type", s.button_text),
        )

        for field, value in selections:
            if value is None:
                continue

            native = present(wait, by_css(f"select[id='{field}']"))

            if native.get_attribute("value") != value:
                options = native.find_elements(*by_css("option"))

                if not any(option.get_attribute("value") == value for option in options):
                    raise ValueError(f"Unknown option for {field}")

                holder = present(wait, by_css(f"input[id='{field}']"))
                set_custom_select(driver, wait, holder, value)
                changed = True

        email_locator = by_css("input#action_button_email[type='email']")

        if s.action_value is not None:
            email_field = present(wait, email_locator)

            if email_field.get_attribute("value") != s.action_value:
                email_field.clear()
                type_into(email_field, s.action_value)
                changed = True

        if not changed:
            return

        click_save(driver, wait)
        pause(PAGE_SETTLE)
        driver.refresh()

        if found(wait, lambda d: _page_switch(d, label)).get_attribute("aria-checked") != "true":
            raise ValueError("Action button was not enabled")

        for field, value in selections:
            if value is not None and present(wait, by_css(f"select[id='{field}']")).get_attribute("value") != value:
                raise ValueError(f"{field} did not persist")

        if s.action_value is not None and present(wait, email_locator).get_attribute("value") != s.action_value:
            raise ValueError("Action email did not persist")


class CommentsSchema:
    def __call__(self, event_id: int, s: CommentsSettings,
                        driver: WebDriver, wait: WebDriverWait) -> None:
        requested = [(name, getattr(s, name)) for name in _COMMENT_SWITCH_FIELDS if getattr(s, name) is not None]

        if not requested:
            return

        driver.get(f"{VK_URL}/event{event_id}/settings/comments_edit")
        changed = False

        for name, value in requested:
            checkbox = present(wait, by_css(f"input[name='{name}']"))

            if checkbox.is_selected() != value:
                driver.execute_script("arguments[0].click()", checkbox)
                changed = True

        if not changed:
            return

        checkbox = present(wait, by_css(f"input[name='{requested[0][0]}']"))
        form = checkbox.find_element(*by_xpath("ancestor::form[1]"))
        button = form.find_element(*by_css("button[type='submit']"))
        driver.execute_script("arguments[0].click()", button)
        pause(PAGE_SETTLE)
        driver.refresh()

        for name, value in requested:
            checkbox = present(wait, by_css(f"input[name='{name}']"))

            if checkbox.is_selected() != value:
                raise ValueError(f"Comment setting {name!r} did not persist")


class MessagesSchema:
    def __call__(self, event_id: int, s: MessagesSettings,
                        driver: WebDriver, wait: WebDriverWait) -> None:
        driver.get(f"{VK_URL}/event{event_id}/settings/messages")

        wait_for_content(wait)

        _set_custom_select(driver, wait, Messages.SELECT, str(int(s.enabled)))

        if s.widget_enabled is not None:
            widget = present(wait, by_testid("settings_messages_widget_enabled"))

            if widget.is_selected() != s.widget_enabled:
                driver.execute_script("arguments[0].click()", widget)

        texts = (
            ("first_message", s.first_message),
            ("widget_info", s.widget_info),
            ("widget_offline_info", s.widget_offline_info),
        )

        for name, value in texts:
            if value is None:
                continue

            ta = driver.find_element(*by_testid(f"settings_messages_{name}"))

            ta.clear()

            type_into(ta, value)

            pause(AFTER_ACTION)

        click_save(driver, wait)

        pause(PAGE_SETTLE)
        driver.refresh()

        native = present(wait, by_css(f"select[data-testid='{Messages.SELECT}']"))

        if native.get_attribute("value") != str(int(s.enabled)):
            raise ValueError("Messages setting did not persist")

        if s.widget_enabled is not None:
            widget = present(wait, by_testid("settings_messages_widget_enabled"))

            if widget.is_selected() != s.widget_enabled:
                raise ValueError("Widget setting did not persist")

        for name, value in texts:
            if value is not None:
                field = present(wait, by_testid(f"settings_messages_{name}"))

                if field.get_attribute("value") != value:
                    raise ValueError(f"{name} did not persist")


class SwitchPageSchema:
    path: str
    explicit_save: bool
    wait_content: bool

    def __call__(self, event_id: int, settings: LinksSettings | AddressesSettings,
                 driver: WebDriver, wait: WebDriverWait) -> None:
        driver.get(f"{VK_URL}/event{event_id}/settings/{self.path}")

        if self.wait_content:
            wait_for_content(wait)

        values = [("Show in community", settings.enabled)]

        if self.explicit_save:
            _save_page_switches(driver, wait, values)
        else:
            _save_auto_switches(driver, wait, values)


class LinksSchema(SwitchPageSchema):
    path = "links"
    explicit_save = False
    wait_content = False


class AddressesSchema(SwitchPageSchema):
    path = "addresses"
    explicit_save = True
    wait_content = True


class ExtrasSchema:
    def __call__(self, event_id: int, s: ExtrasSettings,
                      driver: WebDriver, wait: WebDriverWait) -> None:
        driver.get(f"{VK_URL}/event{event_id}/settings/extras")

        wait_for_content(wait)

        values = [
            ("Co-creatorship in posts and clips", s.co_creatorship),
            ("Story replies", s.story_replies),
            ("Show community in left menu of VK", s.show_in_left_menu),
        ]

        _save_auto_switches(driver, wait, [(label, value) for label, value in values if value is not None])

        if s.age_restriction is not None:
            _set_age_restriction(driver, wait, s.age_restriction)

        if any(value is not None for value in (s.rss, s.rss_feed_url,
                                                s.rss_publish_as_article, s.rss_hide_link)):
            _set_rss(driver, wait, s)


def _bind_page[T](schema: Callable[[int, T, WebDriver, WebDriverWait], None], value: T | None,
                  event_id: int, driver: WebDriver, wait: WebDriverWait) -> Callable[[], None]:
    def apply() -> None:
        if value is not None:
            schema(event_id, value, driver, wait)

    return apply


@dataclass(frozen=True)
class SettingsMenuSchema:
    general: EventSetupSchema = EventSetupSchema()
    priority_block: PriorityBlockSchema = PriorityBlockSchema()
    content: ContentSchema = ContentSchema()
    sections: SectionsSchema = SectionsSchema()
    cta: CtaSchema = CtaSchema()
    links: LinksSchema = LinksSchema()
    addresses: AddressesSchema = AddressesSchema()

    def validate(self, settings: SettingsMenuSettings) -> None:
        if settings.menu is not None:
            raise NotImplementedError("VK settings page 'menu' is not implemented")

        if settings.cta is not None:
            self.cta.validate(settings.cta)

        if settings.sections is not None:
            self.sections.validate(settings.sections)

    def __call__(self, event_id: int, settings: SettingsMenuSettings,
                 driver: WebDriver, wait: WebDriverWait) -> None:
        self.validate(settings)

        pages = (
            _bind_page(self.general, settings.general, event_id, driver, wait),
            _bind_page(self.priority_block, settings.priority_block, event_id, driver, wait),
            _bind_page(self.content, settings.content, event_id, driver, wait),
            _bind_page(self.sections, settings.sections, event_id, driver, wait),
            _bind_page(self.cta, settings.cta, event_id, driver, wait),
            _bind_page(self.links, settings.links, event_id, driver, wait),
            _bind_page(self.addresses, settings.addresses, event_id, driver, wait),
        )

        for page in pages:
            page()


@dataclass(frozen=True)
class EventSettingsSchema:
    settings: SettingsMenuSchema = SettingsMenuSchema()
    comments: CommentsSchema = CommentsSchema()
    messages: MessagesSchema = MessagesSchema()
    extras: ExtrasSchema = ExtrasSchema()

    def __call__(self, event_id: int, settings: EventSettingsSettings,
                 driver: WebDriver, wait: WebDriverWait) -> None:
        for name in _UNSUPPORTED_PAGES:
            if getattr(settings, name) is not None:
                raise NotImplementedError(f"VK page {name!r} is not implemented")

        if settings.settings is not None:
            self.settings.validate(settings.settings)

        pages = (
            _bind_page(self.settings, settings.settings, event_id, driver, wait),
            _bind_page(self.comments, settings.comments, event_id, driver, wait),
            _bind_page(self.messages, settings.messages, event_id, driver, wait),
            _bind_page(self.extras, settings.extras, event_id, driver, wait),
        )

        for page in pages:
            page()
