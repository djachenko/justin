from unittest.mock import Mock

import pytest

from justin.browser.event_settings.event_settings_schema import EventSettingsSchema, SettingsMenuSchema
from justin.browser.event_settings.event_settings_settings import (
    CtaSettings,
    EventSettingsSettings,
    MessagesSettings,
    SettingsMenuSettings,
)
from justin.browser.event_setup.event_setup_settings import EventSetupSettings
from justin.browser.sections.section_settings import MusicSettings, SectionsConfig


def test_tree_passes_each_branch_to_its_schema_in_order():
    calls = []
    general = Mock(side_effect=lambda *args: calls.append(("general", args[1])))
    messages = Mock(side_effect=lambda *args: calls.append(("messages", args[1])))
    general_settings = EventSetupSettings(title="Example")
    message_settings = MessagesSettings(enabled=False)
    menu = SettingsMenuSchema(general=general)
    schema = EventSettingsSchema(settings=menu, messages=messages)
    driver = Mock()
    wait = Mock()

    schema(7, EventSettingsSettings(settings=SettingsMenuSettings(general=general_settings),
                                    messages=message_settings), driver, wait)

    assert calls == [("general", general_settings), ("messages", message_settings)]
    general.assert_called_once_with(7, general_settings, driver, wait)
    messages.assert_called_once_with(7, message_settings, driver, wait)


def test_empty_branches_are_not_called():
    general = Mock()
    messages = Mock()
    schema = EventSettingsSchema(settings=SettingsMenuSchema(general=general), messages=messages)

    schema(7, EventSettingsSettings(settings=SettingsMenuSettings()), Mock(), Mock())

    general.assert_not_called()
    messages.assert_not_called()


@pytest.mark.parametrize("menu", [
    SettingsMenuSettings(sections=SectionsConfig(music=MusicSettings(enabled=True))),
    SettingsMenuSettings(cta=CtaSettings(enabled=False, button_text="Write")),
])
def test_validation_rejects_unsupported_settings_before_any_page(menu):
    general = Mock()
    messages = Mock()
    menu = SettingsMenuSettings(general=EventSetupSettings(title="Example"),
                                sections=menu.sections, cta=menu.cta)
    schema = EventSettingsSchema(settings=SettingsMenuSchema(general=general), messages=messages)

    with pytest.raises(ValueError):
        schema(7, EventSettingsSettings(settings=menu, messages=MessagesSettings()), Mock(), Mock())

    general.assert_not_called()
    messages.assert_not_called()
