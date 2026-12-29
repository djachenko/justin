"""Structural snapshot from read-only VK inspection; it contains no field values."""
import json
import re
from pathlib import Path


FIXTURE = Path(__file__).parent / "fixtures" / "vk_settings_structure.json"


def test_snapshot_has_no_event_or_person_identifiers() -> None:
    text = FIXTURE.read_text(encoding="utf-8")

    assert not re.search(r"\b\d{7,}\b", text)
    assert "value" not in text
    assert "https://" not in text


def test_observed_extra_forms_have_distinct_controls() -> None:
    pages = json.loads(FIXTURE.read_text(encoding="utf-8"))["pages"]
    groups = pages["extras"]["groups"]

    assert len(groups) == 3
    assert sum(control.get("role") == "switch" for control in groups[0]["controls"]) == 3
    assert {control.get("name") for control in groups[1]["controls"] if control.get("type") == "radio"} == {
        "no-restrictions",
        "16-and-more",
        "18-and-more",
    }
    assert any(control.get("type") == "submit" for control in groups[1]["controls"])
    assert any(control.get("role") == "switch" for control in groups[2]["controls"])
    assert any(control.get("type") == "url" for control in groups[2]["controls"])


def test_late_loaded_pages_include_controls() -> None:
    pages = json.loads(FIXTURE.read_text(encoding="utf-8"))["pages"]

    def controls(name):
        return [item for group in pages[name]["groups"] for item in group["controls"]]

    assert sum(item.get("role") == "button" for item in controls("primary_block")) == 7
    assert len(controls("menu")) == 2
    assert any(item.get("name") == "enable_replies" for item in controls("comments_edit"))


def test_validator_detects_missing_and_duplicate_controls() -> None:
    from copy import deepcopy
    from justin.browser.explorers.inventory_validation import validate_inventory

    snapshot = json.loads(FIXTURE.read_text(encoding="utf-8"))

    assert validate_inventory(snapshot) == []

    missing = deepcopy(snapshot)
    age = missing["pages"]["extras"]["groups"][1]["controls"]
    age[:] = [control for control in age if control.get("name") != "16-and-more"]

    assert any("16-and-more" in issue for issue in validate_inventory(missing))

    duplicate = deepcopy(snapshot)
    rss = duplicate["pages"]["extras"]["groups"][2]["controls"]
    rss.append(next(control.copy() for control in rss if control.get("role") == "switch"))

    assert any("extras.rss" in issue and "got 2" in issue for issue in validate_inventory(duplicate))


def test_addresses_allow_optional_switch_but_require_unique_visibility_switch() -> None:
    from copy import deepcopy
    from justin.browser.explorers.inventory_validation import validate_inventory

    snapshot = json.loads(FIXTURE.read_text(encoding="utf-8"))
    controls = snapshot["pages"]["addresses"]["groups"][0]["controls"]
    controls.append({"tag": "input", "role": "switch", "type": "checkbox"})

    assert validate_inventory(snapshot) == []

    controls.append(deepcopy(next(item for item in controls if item.get("label") == "Показывать в сообществе")))

    assert any("addresses: expected one show-in-community switch, got 2" in issue
               for issue in validate_inventory(snapshot))


def test_every_inventory_route_is_required_even_without_inputs() -> None:
    from justin.browser.explorers.inventory_validation import validate_inventory

    snapshot = json.loads(FIXTURE.read_text(encoding="utf-8"))

    for route in list(snapshot["pages"]):
        page = snapshot["pages"].pop(route)

        assert f"{route}: page missing" in validate_inventory(snapshot)

        snapshot["pages"][route] = page


def test_widget_and_cta_controls_are_distinguished_by_tag_and_id() -> None:
    from justin.browser.explorers.inventory_validation import validate_inventory

    snapshot = json.loads(FIXTURE.read_text(encoding="utf-8"))
    pages = snapshot["pages"]

    for control in pages["cta"]["groups"][0]["controls"]:
        if control.get("id") == "action_button_action_type" and control["tag"] == "select":
            control["tag"] = "input"

    for control in pages["messages"]["groups"][0]["controls"]:
        if control.get("data-testid") == "settings_messages_widget_domains":
            control["data-testid"] = "settings_messages_widget_info"

    pages["settings"]["matches"]["event_cover"] = 2
    pages["links"]["matches"]["link_items"] = 0

    issues = validate_inventory(snapshot)

    for field in ("action_button_action_type", "widget_domains", "event_cover", "link_items"):
        assert any(field in issue for issue in issues), issues


def test_inventory_routes_are_unique() -> None:
    from justin.browser.explorers.inventory_constants import PAGE_ROUTES

    assert len(PAGE_ROUTES) == len(set(PAGE_ROUTES))
