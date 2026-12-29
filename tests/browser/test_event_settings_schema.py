import re

import pytest

from justin.browser.event_settings import event_settings_schema
from justin.browser.event_settings.event_settings_schema import (
    EventSettingsSchema,
    _set_custom_select,
)
from justin.browser.event_settings.event_settings_settings import (
    AddressesSettings,
    CtaSettings,
    EventSettingsSettings,
    ExtrasSettings,
    LinksSettings,
    MessagesSettings,
    SettingsMenuSettings,
)
from justin.browser.sections.section_settings import ContentSettings, SectionsConfig
from tests.browser.fakes import fast_wait

EVENT_ID = 7


pytestmark = pytest.mark.usefixtures("no_pauses")


class FakeDriver:
    """Elements are looked up by full css first, then by the testid inside it."""

    def __init__(self, elements: dict) -> None:
        self.elements = elements
        self.urls: list[str] = []
        self.clicks: list = []

    def get(self, url: str) -> None:
        self.urls.append(url)

    def refresh(self) -> None:
        pass

    def find_element(self, by, css: str):
        if css in self.elements:
            return self.elements[css]

        testid = re.search(r"data-testid='([^']+)'", css)

        assert testid is not None

        return self.elements[testid[1]]

    def find_elements(self, by, css: str) -> list:
        return []

    def execute_script(self, script: str, element) -> None:
        self.clicks.append(element)

        element.click()


class FakeCheckbox:
    def __init__(self, selected: bool) -> None:
        self.selected = selected

    def is_selected(self) -> bool:
        return self.selected

    def click(self) -> None:
        self.selected = not self.selected


class FakeLabel:
    """A click on the wrapper does nothing — only the inner input toggles."""

    def __init__(self, selected: bool) -> None:
        self.checkbox = FakeCheckbox(selected)

    def find_element(self, by, css: str) -> FakeCheckbox:
        assert css == "input[type='checkbox']"

        return self.checkbox

    def click(self) -> None:
        pass


class FakeIdd:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def find_element(self, by, css: str) -> "FakeIddItem":
        return FakeIddItem(self, css.endswith("idd_item_1']"))

    def click(self) -> None:
        pass


class FakeIddItem:
    def __init__(self, idd: FakeIdd, value: bool) -> None:
        self.idd = idd
        self.value = value

    def click(self) -> None:
        self.idd.enabled = self.value


class FakeHidden:
    def __init__(self, idd: FakeIdd) -> None:
        self.idd = idd

    def get_attribute(self, name: str) -> str:
        return str(int(self.idd.enabled))


@pytest.fixture
def saves(monkeypatch) -> list[str]:
    calls: list[str] = []

    monkeypatch.setattr(event_settings_schema, "click_save", lambda driver, wait: calls.append("save"))

    return calls


class TestCurrentPageSwitches:
    @pytest.mark.parametrize("settings,path,values", [
        (
            EventSettingsSettings(settings=SettingsMenuSettings(links=LinksSettings(True))),
            "links",
            [("Show in community", True)],
        ),
        (
            EventSettingsSettings(settings=SettingsMenuSettings(cta=CtaSettings(True))),
            "cta",
            [("Show action button", True)],
        ),
        (
            EventSettingsSettings(settings=SettingsMenuSettings(addresses=AddressesSettings(False))),
            "addresses",
            [("Show in community", False)],
        ),
        (
            EventSettingsSettings(extras=ExtrasSettings(co_creatorship=True, story_replies=False)),
            "extras",
            [("Co-creatorship in posts and clips", True), ("Story replies", False)],
        ),
    ])
    def test_routes_values(self, settings, path, values, monkeypatch) -> None:
        calls = []

        monkeypatch.setattr(event_settings_schema, "_save_page_switches",
                            lambda driver, wait, switches: calls.extend(switches))
        monkeypatch.setattr(event_settings_schema, "_save_auto_switches",
                            lambda driver, wait, switches: calls.extend(switches))

        driver = FakeDriver({"select[id='action_button_action_type']": FakeNative("call_vk")})

        EventSettingsSchema()(EVENT_ID, settings, driver, fast_wait(driver))

        expected = f"https://vk.ru/event7/settings/{path}"

        assert calls == values
        assert driver.urls == [expected]


class FakeNative:
    def __init__(self, value: str) -> None:
        self.value = value

    def get_attribute(self, name: str) -> str:
        return self.value


class TestSetCustomSelect:
    @staticmethod
    def run(monkeypatch, current: str, wanted: str, lands: bool = True) -> list:
        native = FakeNative(current)
        holder = "holder"
        driver = FakeDriver({"select[data-testid='m']": native, "input[data-testid='m']": holder})
        calls: list = []

        def fake_set(driver, wait, el, value) -> None:
            calls.append((el, value))

            if lands:
                native.value = value

        monkeypatch.setattr(event_settings_schema, "set_custom_select", fake_set)

        _set_custom_select(driver, fast_wait(driver), "m", wanted)

        return calls

    def test_already_set_value_is_skipped(self, monkeypatch) -> None:
        assert not self.run(monkeypatch, "1", "1")

    def test_value_is_applied_through_the_holder(self, monkeypatch) -> None:
        assert self.run(monkeypatch, "0", "1") == [("holder", "1")]

    def test_native_select_that_did_not_follow_raises(self, monkeypatch) -> None:
        with pytest.raises(ValueError):
            self.run(monkeypatch, "0", "1", lands=False)


class FakeTextarea:
    def __init__(self, log: list) -> None:
        self.log = log

    def clear(self) -> None:
        self.log.append("clear")

    def get_attribute(self, name: str) -> str:
        return "hi"


class TestApplyMessages:
    @pytest.fixture
    def log(self, monkeypatch) -> list:
        log: list = []

        monkeypatch.setattr(event_settings_schema, "_set_custom_select",
                            lambda driver, wait, testid, value: log.append(("select", testid, value)))
        monkeypatch.setattr(event_settings_schema, "type_into", lambda el, text: log.append(("type", text)))
        monkeypatch.setattr(event_settings_schema, "click_save", lambda driver, wait: log.append("save"))

        return log

    @pytest.mark.parametrize("enabled,value", [(False, "0"), (True, "1")])
    def test_enabled_is_the_select_value(self, enabled, value, log) -> None:
        driver = FakeDriver({"settings_messages_enabled": FakeNative(value)})

        EventSettingsSchema()(EVENT_ID, EventSettingsSettings(messages=MessagesSettings(enabled)), driver, fast_wait(driver))

        assert log == [("select", "settings_messages_enabled", value), "save"]
        assert driver.urls == ["https://vk.ru/event7/settings/messages"]

    def test_first_message_replaces_the_text_before_saving(self, log) -> None:
        driver = FakeDriver({})
        driver.elements["settings_messages_first_message"] = FakeTextarea(log)
        driver.elements["settings_messages_enabled"] = FakeNative("1")

        EventSettingsSchema()(
            EVENT_ID, EventSettingsSettings(messages=MessagesSettings(first_message="hi")), driver, fast_wait(driver),
        )

        assert log[1:] == ["clear", ("type", "hi"), "save"]


class TestApplySectionsMain:
    def test_no_main_section_does_not_open_a_page(self) -> None:
        driver = FakeDriver({})

        EventSettingsSchema()(
            EVENT_ID, EventSettingsSettings(settings=SettingsMenuSettings(sections=SectionsConfig())), driver, fast_wait(driver),
        )

        assert driver.urls == []


def test_sections_are_routed_to_current_pages(monkeypatch) -> None:
    from justin.browser.sections.section_settings import PhotosSettings, PostsSettings, TopicsSettings

    calls = []

    monkeypatch.setattr(event_settings_schema.SectionSchema, "__call__",
                        lambda self, value, driver, wait: calls.append((driver.urls[-1], self.label)))
    driver = FakeDriver({})

    EventSettingsSchema()(
        EVENT_ID,
        EventSettingsSettings(settings=SettingsMenuSettings(
            content=ContentSettings(posts=PostsSettings()),
            sections=SectionsConfig(photos=PhotosSettings(), topics=TopicsSettings()),
        )),
        driver, fast_wait(driver),
    )

    assert calls == [
        ("https://vk.ru/event7/settings/content_tabs", "Посты"),
        ("https://vk.ru/event7/settings/sections", "Фото"),
        ("https://vk.ru/event7/settings/sections", "Обсуждения"),
    ]


class TestSaveCurrentPageSwitches:
    class Switch:
        def __init__(self, value: bool) -> None:
            self.value = value

        def get_attribute(self, name: str) -> str:
            assert name == "aria-checked"

            return str(self.value).lower()

    class Driver:
        def __init__(self, switch) -> None:
            self.switch = switch
            self.refreshes = 0

        def execute_script(self, script, switch) -> None:
            switch.value = not switch.value

        def refresh(self) -> None:
            self.refreshes += 1

    @pytest.mark.parametrize("initial,wanted", [(False, False), (False, True), (True, False), (True, True)])
    def test_saves_only_changed_values(self, initial, wanted, monkeypatch) -> None:
        switch = self.Switch(initial)
        driver = self.Driver(switch)
        saves = []

        monkeypatch.setattr(event_settings_schema, "_page_switch", lambda driver, label: switch)
        monkeypatch.setattr(event_settings_schema, "click_save", lambda driver, wait: saves.append(True))

        event_settings_schema._save_page_switches(driver, fast_wait(driver), [("label", wanted)])

        assert switch.value == wanted
        assert len(saves) == int(initial != wanted)
        assert driver.refreshes == int(initial != wanted)

    def test_rejects_unsaved_value(self, monkeypatch) -> None:
        switch = self.Switch(False)
        driver = self.Driver(switch)

        monkeypatch.setattr(event_settings_schema, "_page_switch", lambda driver, label: switch)
        monkeypatch.setattr(event_settings_schema, "click_save", lambda driver, wait: None)
        monkeypatch.setattr(driver, "refresh", lambda: setattr(switch, "value", False))

        with pytest.raises(ValueError, match="after saving"):
            event_settings_schema._save_page_switches(driver, fast_wait(driver), [("label", True)])

    @pytest.mark.parametrize("explicit_save", [False, True])
    def test_all_switches_are_applied_and_verified(self, explicit_save, monkeypatch) -> None:
        switches = {name: self.Switch(False) for name in ("first", "second")}
        driver = self.Driver(None)
        saves = []

        monkeypatch.setattr(event_settings_schema, "_page_switch", lambda driver, label: switches[label])
        monkeypatch.setattr(event_settings_schema, "click_save", lambda driver, wait: saves.append(True))

        event_settings_schema._save_switches(
            driver, fast_wait(driver), [("first", True), ("second", True)], explicit_save,
        )

        expected_saves = []

        if explicit_save:
            expected_saves = [True]

        assert all(switch.value for switch in switches.values())
        assert saves == expected_saves
        assert driver.refreshes == 1



@pytest.mark.parametrize("name", ["followers", "chats", "apps", "event_log"])
def test_unsupported_top_level_page_is_rejected_before_navigation(name) -> None:
    driver = FakeDriver({})
    settings = EventSettingsSettings(**{name: object()})

    with pytest.raises(NotImplementedError, match=name):
        EventSettingsSchema()(EVENT_ID, settings, driver, fast_wait(driver))

    assert driver.urls == []


@pytest.mark.parametrize("name", ["menu"])
def test_unsupported_nested_page_is_rejected_before_navigation(name) -> None:
    driver = FakeDriver({})
    settings = EventSettingsSettings(settings=SettingsMenuSettings(**{name: object()}))

    with pytest.raises(NotImplementedError, match=name):
        EventSettingsSchema()(EVENT_ID, settings, driver, fast_wait(driver))

    assert driver.urls == []


def test_age_saves_only_its_own_section(monkeypatch) -> None:
    from unittest.mock import Mock
    from justin.browser.event_settings.event_settings_settings import AgeRestriction

    radio = Mock()
    radio.is_selected.side_effect = [False, True]
    section = Mock()
    radio.find_element.return_value = section
    driver = Mock()
    monkeypatch.setattr(event_settings_schema, "present", lambda wait, selector: radio)
    monkeypatch.setattr(event_settings_schema, "pause", lambda seconds: None)

    event_settings_schema._set_age_restriction(driver, Mock(), AgeRestriction.RESTRICTION_18)

    radio.find_element.assert_called_once_with("xpath", "ancestor::section[1]")
    section.find_element.assert_called_once_with("css selector", "button[type='submit']")
    driver.refresh.assert_called_once()


def test_rss_enable_without_url_does_not_click(monkeypatch) -> None:
    from unittest.mock import Mock

    switch = Mock()
    switch.get_attribute.return_value = "false"
    section = Mock()
    switch.find_element.return_value = section
    section.find_element.return_value.get_attribute.return_value = ""
    monkeypatch.setattr(event_settings_schema, "found", lambda wait, finder: switch)
    driver = Mock()

    with pytest.raises(ValueError, match="without a configured feed URL"):
        event_settings_schema._set_rss(driver, Mock(), ExtrasSettings(rss=True))

    driver.execute_script.assert_not_called()


def test_widget_values_are_verified_after_reload(monkeypatch) -> None:
    from unittest.mock import Mock

    driver = FakeDriver({})
    driver.refresh = Mock()
    widget = FakeCheckbox(False)
    driver.elements["settings_messages_enabled"] = FakeNative("1")
    driver.elements["settings_messages_widget_enabled"] = widget
    text = Mock()
    text.get_attribute.return_value = "lost"
    driver.elements["settings_messages_widget_offline_info"] = text

    monkeypatch.setattr(event_settings_schema, "_set_custom_select", lambda *args: None)
    monkeypatch.setattr(event_settings_schema, "click_save", lambda *args: None)
    settings = EventSettingsSettings(messages=MessagesSettings(widget_enabled=True, widget_offline_info="away"))

    with pytest.raises(ValueError, match="widget_offline_info"):
        EventSettingsSchema()(EVENT_ID, settings, driver, fast_wait(driver))

    assert widget.is_selected()
    driver.refresh.assert_called_once()


def test_cta_uses_native_select_to_check_option_before_clicking(monkeypatch) -> None:
    from unittest.mock import Mock
    from justin.browser.event_settings.event_settings_settings import ActionType

    native = Mock()
    native.get_attribute.return_value = "call_vk"
    native.find_elements.return_value = []
    driver = FakeDriver({"select[id='action_button_action_type']": native})
    monkeypatch.setattr(event_settings_schema, "_set_page_switch", lambda *args: False)
    save = Mock()
    monkeypatch.setattr(event_settings_schema, "click_save", save)

    with pytest.raises(ValueError, match="action_button_action_type"):
        event_settings_schema.CtaSchema()(
            EVENT_ID, CtaSettings(True, action_type=ActionType.EMAIL, action_value="test@example.org"), driver, fast_wait(driver),
        )

    save.assert_not_called()
    assert not driver.clicks


def test_cta_rejects_missing_email_before_changing_switch(monkeypatch) -> None:
    from unittest.mock import Mock

    driver = Mock()
    select, email = Mock(), Mock()
    select.get_attribute.return_value = "send_email"
    email.get_attribute.return_value = ""

    def find_field(wait, selector):
        if "email" in selector[1]:
            return email

        return select

    monkeypatch.setattr(event_settings_schema, "present", find_field)
    monkeypatch.setattr(event_settings_schema, "wait_for_content", lambda wait: None)

    with pytest.raises(ValueError, match="without an email address"):
        event_settings_schema.CtaSchema()(EVENT_ID, CtaSettings(enabled=True), driver, Mock())

    driver.execute_script.assert_not_called()


def test_rss_checks_requested_options_after_reload(monkeypatch) -> None:
    from unittest.mock import Mock

    switch = Mock()
    switch.get_attribute.return_value = "true"
    section = switch.find_element.return_value
    section.find_element.return_value.get_attribute.return_value = "https://example.org/feed"
    first, second = FakeCheckbox(False), FakeCheckbox(False)
    section.find_elements.side_effect = [[first, second], [FakeCheckbox(False), FakeCheckbox(False)]]
    monkeypatch.setattr(event_settings_schema, "_page_switch", lambda *args: switch)
    driver = FakeDriver({})
    driver.refresh = Mock()

    with pytest.raises(ValueError, match="RSS option did not persist"):
        event_settings_schema._set_rss(driver, fast_wait(driver), ExtrasSettings(rss_publish_as_article=True))

    driver.refresh.assert_called_once()
    assert first.is_selected()
    assert not second.is_selected()


def test_page_switch_uses_unambiguous_structural_match() -> None:
    from unittest.mock import Mock

    switch = Mock()
    switch.is_displayed.return_value = True
    driver = Mock()
    driver.find_elements.return_value = [switch]

    assert event_settings_schema._page_switch(driver, "Show action button") is switch
    driver.find_element.assert_not_called()


def test_rss_switch_uses_url_section() -> None:
    from unittest.mock import Mock

    switch = Mock()
    switch.is_displayed.return_value = True
    driver = Mock()
    driver.find_elements.return_value = [switch]

    assert event_settings_schema._page_switch(driver, "Import to community") is switch
    driver.find_elements.assert_called_once_with(
        "css selector", "[role='main'] section:has(input[type='url']) [role='switch']",
    )


def test_cta_validation_happens_before_other_page_navigation() -> None:
    from justin.browser.event_setup.event_setup_settings import EventSetupSettings

    driver = FakeDriver({})
    settings = EventSettingsSettings(settings=SettingsMenuSettings(
        general=EventSetupSettings(),
        cta=CtaSettings(False, button_text="Write"),
    ))

    with pytest.raises(ValueError, match="disabled action button"):
        EventSettingsSchema()(EVENT_ID, settings, driver, fast_wait(driver))

    assert driver.urls == []


def test_messages_rejects_unsaved_enabled(monkeypatch) -> None:
    driver = FakeDriver({"settings_messages_enabled": FakeNative("1")})
    monkeypatch.setattr(event_settings_schema, "_set_custom_select", lambda *args: None)
    monkeypatch.setattr(event_settings_schema, "click_save", lambda *args: None)

    with pytest.raises(ValueError, match="Messages setting did not persist"):
        event_settings_schema.MessagesSchema()(EVENT_ID, MessagesSettings(enabled=False), driver, fast_wait(driver))


def test_invalid_switch_state_after_reload_is_not_false(monkeypatch) -> None:
    switch = TestSaveCurrentPageSwitches.Switch(True)
    driver = TestSaveCurrentPageSwitches.Driver(switch)
    monkeypatch.setattr(event_settings_schema, "_page_switch", lambda *args: switch)
    monkeypatch.setattr(event_settings_schema, "click_save", lambda *args: None)
    monkeypatch.setattr(driver, "refresh", lambda: setattr(switch, "value", None))

    with pytest.raises(ValueError, match="Invalid state"):
        event_settings_schema._save_page_switches(driver, fast_wait(driver), [("label", False)])


def test_page_switch_accepts_unique_hidden_native_input() -> None:
    from unittest.mock import Mock

    switch = Mock()
    switch.is_displayed.return_value = False
    driver = Mock()
    driver.find_elements.return_value = [switch]

    assert event_settings_schema._page_switch(driver, "Show in community") is switch
    driver.find_element.assert_not_called()


def test_priority_prefers_icon_and_falls_back_to_english() -> None:
    from unittest.mock import Mock
    from justin.browser.event_settings.event_settings_settings import PriorityBlock

    icon_button = Mock(text="Другой язык")
    icon_button.is_displayed.return_value = True
    icon_button.find_elements.return_value = [object()]
    driver = Mock()
    driver.find_elements.return_value = [icon_button]

    assert event_settings_schema._priority_button(driver, PriorityBlock.PRODUCTS) is icon_button

    icon_button.find_elements.return_value = []
    icon_button.text = "Products"

    assert event_settings_schema._priority_button(driver, PriorityBlock.PRODUCTS) is icon_button


def test_cta_switching_to_email_without_address_rejected_before_switch(monkeypatch) -> None:
    from unittest.mock import Mock

    from justin.browser.event_settings.event_settings_settings import ActionType

    select = Mock()
    select.get_attribute.return_value = "call_vk"
    email = Mock()
    email.get_attribute.return_value = ""
    driver = Mock()
    switched = Mock(side_effect=RuntimeError("switch was changed"))

    def find_field(wait, selector):
        if "email" in selector[1]:
            return email

        return select

    monkeypatch.setattr(event_settings_schema, "present", find_field)
    monkeypatch.setattr(event_settings_schema, "wait_for_content", lambda wait: None)
    monkeypatch.setattr(event_settings_schema, "_set_page_switch", switched)

    with pytest.raises(ValueError, match="without an email address"):
        event_settings_schema.CtaSchema()(EVENT_ID, CtaSettings(True, action_type=ActionType.EMAIL), driver, Mock())

    switched.assert_not_called()


def test_live_cta_case_uses_synthetic_email_without_existing_configuration() -> None:
    from unittest.mock import Mock

    from justin.browser.event_settings.event_settings_settings import ActionType
    from tests.browser.test_apply_settings_integration import TestApplySettings

    browser = Mock()

    TestApplySettings().test_cta(browser, 7)

    settings = browser.apply_settings.call_args.args[1].settings.cta

    assert settings.enabled is True
    assert settings.action_type is ActionType.EMAIL
    assert settings.action_value == "test@example.org"
