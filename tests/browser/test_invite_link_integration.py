"""Tests that really change the test event: an invite link stays in the list,
access is switched and put back.
"""
import pytest
from justin.browser.invite_link.invite_link_schema import Link
from justin.browser.invite_link.invite_link_settings import InviteLinkSettings, LinkLifetime, LinkUses
from justin.browser.vk_browser import VKBrowser


@pytest.mark.integration
class TestInviteLink:
    @pytest.mark.destructive
    def test_link_is_created(self, browser: VKBrowser, event_id: int) -> None:
        link = browser.create_invite_link(event_id, InviteLinkSettings(
            lifetime=LinkLifetime.HALF_HOUR, uses=LinkUses.ONCE,
        ))

        assert Link.PREFIX in link, "not an invite link"



@pytest.mark.integration
class TestAccess:
    def test_access_survives_save(self, browser: VKBrowser, event_id: int) -> None:
        from justin.browser.event_setup.event_setup_schema import EventSetupSchema
        from justin.browser.event_setup.event_setup_settings import EventSetupSettings
        from justin.browser.shared.elements import by_css, found

        schema = EventSetupSchema()
        driver = browser.driver
        wait = browser.new_wait()
        url = schema._SETTINGS_URL_TMPL.format(event_id=event_id)

        def read_access() -> str:
            driver.get(url)

            def select_fields(current_driver):
                items = current_driver.find_elements(
                    *by_css("[role='main'] select:not([aria-hidden='true'])")
                )

                if len(items) >= 3:
                    return items

                return None

            selects = found(wait, select_fields)
            offset = len(selects) - 3

            return selects[1 + offset].get_attribute("value")

        original = read_access()
        last_written = None

        try:
            for expected in ("0", "1"):
                last_written = expected
                schema(event_id, EventSetupSettings(is_closed=expected == "1"), driver, wait)

                assert read_access() == expected
        finally:
            current = read_access()

            if current != original:
                if current != last_written:
                    raise RuntimeError("Access changed independently; it was not overwritten")

                schema(event_id, EventSetupSettings(is_closed=original == "1"), driver, wait)

                assert read_access() == original
