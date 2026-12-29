from justin.browser.event_settings.page_catalog import PageDescription
from justin.browser.explorers import explore_tabs


def test_only_event_settings_routes_are_included() -> None:
    assert explore_tabs._route("https://vk.ru/event123/settings", 123) == ""
    assert explore_tabs._route("https://vk.com/event123/settings/a/b?x=1", 123) == "a/b"
    assert explore_tabs._route("https://vk.ru/event123/settings/a/1", 123) is None
    assert explore_tabs._route("https://vk.ru/event123/settings-other", 123) is None
    assert explore_tabs._route("https://example.com/event123/settings", 123) is None
    assert explore_tabs._route("https://vk.ru/event456/settings", 123) is None


def test_inventory_follows_new_routes_and_reports_redirect(monkeypatch) -> None:
    monkeypatch.setattr(explore_tabs, "PAGES", (PageDescription("", "settings"),))
    monkeypatch.setattr(explore_tabs, "PAGE_CONTROLS", {})

    class Driver:
        current_url = ""

        def get(self, url):
            self.current_url = url

        def execute_script(self, script, route):
            if route == "":
                return {"groups": [], "subgroups": [], "links": [
                    "https://vk.ru/event123/settings/subscribers/managers",
                    "https://other.invalid/event123/settings/private",
                ]}

            self.current_url = "https://vk.ru/event123/settings/subscribers"
            return {"groups": [], "subgroups": [], "links": []}

    result = explore_tabs.inventory(123, Driver(), timeout=0.1)

    assert set(result["pages"]) == {"settings", "subscribers/managers"}
    assert result["menus"][result["pages"]["settings"]["menu"]] == ["subscribers/managers"]
    assert result["pages"]["subscribers/managers"]["redirect"] == "subscribers"
    assert "links" not in result["pages"]["settings"]
