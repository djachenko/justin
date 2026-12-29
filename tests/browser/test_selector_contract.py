"""Selector contract: the elements the schemas rely on are still on the live VK pages.
Changes nothing — only reads.

A failure means VK rewrote the page: see the test name and the selector.
"""
from datetime import datetime

import pytest
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.remote.webdriver import WebDriver

from justin.browser.event_creation.event_creation_schema import EventCreationSchema
from justin.browser.event_settings.event_settings_schema import Messages, _page_switch, _priority_button
from justin.browser.event_settings.event_settings_settings import PriorityBlock
from justin.browser.event_setup import event_setup_schema
from justin.browser.event_setup.event_setup_settings import EventSetupSettings
from justin.browser.shared.custom_select import SELECT_HOLDER, option_by_value
from justin.browser.shared.elements import by_css, by_xpath, clickable, found, present, visible
from justin.browser.invite_link.invite_link_schema import InviteLinkSchema
from justin.browser.invite_link.invite_link_settings import LinkLifetime, LinkUses
from justin.browser.shared.save_button import find_save_buttons
from justin.browser.sections.section_schema import _row, _text
from justin.browser.vk_browser import VKBrowser
from justin.shared.vk import VK_URL
from tests.browser.vk_page import editing, modal, reading

PAGES = {
    "setup": (
        VK_URL + "/event{event_id}/settings",
        [
            "[role='main'] input[maxlength='48']",
            "[role='main'] textarea",
            "[role='main'] input[role='combobox']",
            "[role='main'] [role='spinbutton']",
        ],
    ),
    "content_tabs": (
        VK_URL + "/event{event_id}/settings/content_tabs",
        ["[role='main'] [role='switch']"],
    ),
    "sections": (
        VK_URL + "/event{event_id}/settings/sections",
        ["[role='main'] [role='listitem'] [role='switch']"],
    ),
    "cta": (
        VK_URL + "/event{event_id}/settings/cta",
        ["[role='main'] [role='switch']"],
    ),
    "messages": (
        VK_URL + "/event{event_id}/settings/messages",
        [
            "input[data-testid='settings_messages_enabled']",
            "select[data-testid='settings_messages_enabled']",
            "textarea[data-testid='settings_messages_first_message']",
        ],
    ),
    "addresses": (
        VK_URL + "/event{event_id}/settings/addresses",
        ["[role='main'] [role='switch']"],
    ),
    "invites": (
        VK_URL + "/event{event_id}/settings/requests",
        ["[role='main']"],
    ),
    "extras": (
        VK_URL + "/event{event_id}/settings/extras",
        [
            "[role='main'] [role='switch']",
        ],
    ),
}

_NAME_FIELD = by_css("[role='main'] input[maxlength='48']")

SECTIONS = [
    ("content_tabs", "Посты"),
    ("content_tabs", "Видео"),
    ("sections", "Фото"),
    ("sections", "Обсуждения"),
]


@pytest.mark.integration
class TestSelectorContract:
    @pytest.mark.parametrize("page", PAGES)
    def test_page_selectors_present(self, browser: VKBrowser, event_id: int, page: str) -> None:
        url_tmpl, selectors = PAGES[page]

        def missing_in(driver: WebDriver) -> list[str]:
            return [selector for selector in selectors
                    if not driver.find_elements(*by_css(selector))]

        with reading(browser, url_tmpl.format(event_id=event_id)) as wait:
            try:
                wait.until(lambda driver: not missing_in(driver))
            except TimeoutException:
                pass

            missing = missing_in(browser.driver)

        assert not missing, f"[{page}] selectors gone: {missing}"

    @pytest.mark.parametrize("page,label", [
        ("cta", "Show action button"),
        ("addresses", "Show in community"),
        ("extras", "Co-creatorship in posts and clips"),
        ("extras", "Story replies"),
        ("extras", "Show community in left menu of VK"),
    ])
    def test_page_switch(self, browser: VKBrowser, event_id: int, page: str, label: str) -> None:
        url = PAGES[page][0].format(event_id=event_id)

        with reading(browser, url) as wait:
            switch = found(wait, lambda d: _page_switch(d, label))

            assert switch.get_attribute("aria-checked") in ("true", "false")

    def test_messages_select_values(self, browser: VKBrowser, event_id: int) -> None:
        """The schema picks by value, not by label."""
        with reading(browser, f"{VK_URL}/event{event_id}/settings/messages"):
            native = browser.driver.find_element(*by_css(f"select[data-testid='{Messages.SELECT}']"))
            values = [option.get_attribute("value")
                      for option in native.find_elements(*by_css("option"))]

        assert sorted(values) == ["0", "1"], f"select values: {values}"
        assert native.get_attribute("value") in values

    def test_category_values(self, browser: VKBrowser, event_id: int) -> None:
        with reading(browser, PAGES["setup"][0].format(event_id=event_id)) as wait:
            present(wait, _NAME_FIELD)
            selects = browser.driver.find_elements(*by_css("[role='main'] select:not([aria-hidden='true'])"))
            available = {option.get_attribute("value") for option in selects[0].find_elements(*by_css("option"))}

        expected = set(event_setup_schema._CATEGORIES.values()) | {pair[0] for pair in event_setup_schema._SUBCATEGORIES.values()}

        assert expected <= available

    @pytest.mark.parametrize("page", ["setup", "messages", "addresses"])
    def test_save_button_present(self, browser: VKBrowser, event_id: int, page: str) -> None:
        url_tmpl, _ = PAGES[page]

        with reading(browser, url_tmpl.format(event_id=event_id)) as wait:
            wait.until(lambda d: find_save_buttons(d))

    @pytest.mark.parametrize("page,label", SECTIONS, ids=[label for _, label in SECTIONS])
    def test_section_modal_selectors(self, browser: VKBrowser, event_id: int, page: str, label: str) -> None:
        url = PAGES[page][0].format(event_id=event_id)
        dialog_locator = by_css("[role='dialog']")

        with modal(browser, url, inside_modal=dialog_locator) as wait:
            row = found(wait, lambda d: _row(d, label))
            switch = row.find_element(*by_css("[role='switch']"))

            if switch.get_attribute("aria-checked") == "false":
                pytest.skip(f"Section {label!r} is disabled; VK does not show its settings")

            button = row.find_elements(*by_xpath(f".//*[{_text('Настроить')}]"))[-1]
            browser.driver.execute_script("arguments[0].click()", button)
            dialog = found(wait, lambda d: next((el for el in d.find_elements(*dialog_locator)
                                                  if el.is_displayed()), None))
            dialog.find_element(*by_css("[role='switch']"))
            dialog.find_element(*by_xpath(f".//button[{_text('Сохранить')}]"))

            if label == "Посты":
                dialog.find_element(*by_css("button[aria-expanded]"))
            else:
                assert len(dialog.find_elements(*by_css("input[type='radio']"))) == 2

    @pytest.mark.parametrize("dt", [datetime(2027, 2, 3, 9, 5), datetime(2025, 12, 28, 20, 0)])
    def test_date_field_is_filled(self, browser: VKBrowser, event_id: int, dt: datetime, monkeypatch) -> None:
        monkeypatch.setattr(event_setup_schema, "click_save", lambda driver, wait: None)

        with editing(browser, PAGES["setup"][0].format(event_id=event_id)):
            event_setup_schema._apply_form(EventSetupSettings(start_dt=dt), browser.driver, browser.new_wait(40))
            segments = browser.driver.find_elements(*by_css("[role='main'] [role='spinbutton']"))[:5]
            shown = [int(el.get_attribute("aria-valuenow")) for el in segments]

        assert shown == [dt.day, dt.month, dt.year, dt.hour, dt.minute]

    def test_access_dropdown_has_both_options(self, browser: VKBrowser, event_id: int) -> None:
        with reading(browser, PAGES["setup"][0].format(event_id=event_id)) as wait:
            present(wait, _NAME_FIELD)
            main = browser.driver.find_element(*event_setup_schema.Selectors.MAIN)
            controls = found(wait, lambda d: event_setup_schema._controls(main))
            selects = main.find_elements(*event_setup_schema.Selectors.NATIVE_SELECT)
            access_index = 1 + len(controls) - 4
            assert {el.get_attribute("value") for el in selects[access_index].find_elements(*by_css("option"))} == {"0", "1"}

    @pytest.mark.parametrize("position,options", [
        (InviteLinkSchema.Modal.LIFETIME, list(LinkLifetime)),
        (InviteLinkSchema.Modal.USES, list(LinkUses)),
    ], ids=["lifetime", "uses"])
    def test_invite_modal_options(self, browser: VKBrowser, event_id: int, position: int, options: list) -> None:
        url = PAGES["invites"][0].format(event_id=event_id)

        with modal(browser, url, inside_modal=InviteLinkSchema.Modal.SELF) as wait:
            clickable(wait, InviteLinkSchema.Modal.OPEN_BUTTON).click()

            dialog = visible(wait, InviteLinkSchema.Modal.SELF)
            dialog.find_element(*InviteLinkSchema.Modal.CREATE)

            holder = dialog.find_elements(*SELECT_HOLDER)[position]

            browser.driver.execute_script("arguments[0].click()", holder)

            found(wait, lambda d: d.find_elements(*by_css("[role='option']")))

            missing = [option.name for option in options
                       if not [el for el in browser.driver.find_elements(
                           *by_css(option_by_value(option.value))) if el.is_displayed()]]

        assert not missing, f"options gone: {missing}"

    def test_event_creation_wizard_opens(self, browser: VKBrowser) -> None:
        with editing(browser, EventCreationSchema._URL) as wait:
            present(wait, by_css(EventCreationSchema._IFRAME_CSS))


@pytest.mark.integration
class TestExtraStructure:
    def test_age_and_rss_controls_are_separate(self, browser: VKBrowser, event_id: int) -> None:
        url = f"{VK_URL}/event{event_id}/settings/extras"

        with reading(browser, url) as wait:
            first = present(wait, by_css("input[name='no-restrictions']"))
            age = first.find_element(*by_xpath("ancestor::section[1]"))
            names = {el.get_attribute("name") for el in age.find_elements(*by_css("input[type='radio']"))}
            assert names == {"no-restrictions", "16-and-more", "18-and-more"}
            assert len(age.find_elements(*by_css("button[type='submit']"))) == 1

            switch = found(wait, lambda d: _page_switch(d, "Import to community"))
            rss = switch.find_element(*by_xpath("ancestor::section[1]"))
            assert len(rss.find_elements(*by_css("input[type='url']"))) == 1
            assert len(rss.find_elements(*by_css("form input[type='checkbox']"))) == 2
            assert len(rss.find_elements(*by_css("form button[type='submit']"))) == 1
            assert rss != age


@pytest.mark.integration
class TestObservedPageContracts:
    def test_priority_block_has_one_selected_option(self, browser: VKBrowser, event_id: int) -> None:
        url = f"{VK_URL}/event{event_id}/settings/primary_block"

        with reading(browser, url) as wait:
            buttons = found(wait, lambda d: d.find_elements(*by_css("[role='main'] [role='button'][aria-pressed]")) or None)
            assert len(buttons) == 7
            resolved = [found(wait, lambda d: _priority_button(d, value)) for value in PriorityBlock]
            assert len(set(button.id for button in resolved)) == 7
            assert sum(button.get_attribute("aria-pressed") == "true" for button in resolved) == 1

    def test_comment_controls_are_present(self, browser: VKBrowser, event_id: int) -> None:
        url = f"{VK_URL}/event{event_id}/settings/comments_edit"
        names = ("enable_replies", "disable_replies_from_groups", "obscene_filter", "toxic_filter",
                 "obscene_stopwords", "obscene_words")
        with reading(browser, url) as wait:
            for name in names:
                assert len(wait.until(lambda d: d.find_elements(*by_css(f"input[name='{name}']")))) == 1


@pytest.mark.integration
def test_settings_inventory_matches_catalog(browser: VKBrowser, event_id: int) -> None:
    from justin.browser.explorers.inventory_validation import validate_inventory
    from justin.browser.explorers.explore_tabs import inventory

    issues = validate_inventory(inventory(event_id, browser.driver))

    assert not issues, "\n".join(issues)
