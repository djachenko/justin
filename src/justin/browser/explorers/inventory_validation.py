"""Validate structural VK inventory snapshots without using their personal values."""


from justin.browser.event_settings.page_catalog import PAGES
from justin.browser.explorers.inventory_constants import COMMENT_FIELDS, CONTENT_LABELS, SECTION_LABELS, SETTINGS_LABELS, SWITCH_COUNTS


def _controls(page: dict) -> list[dict]:
    return [control for group in page.get("groups", []) for control in group.get("controls", [])]


def _labels(page: dict) -> list[str]:
    return [label for group in page.get("groups", []) for label in group.get("labels", [])]


def _count_control(page: dict, **attributes: str) -> int:
    return sum(all(control.get(key) == value for key, value in attributes.items())
               for control in _controls(page))


def validate_inventory(snapshot: dict) -> list[str]:
    """Return structural mismatches. Conditional option fields are deliberately not required."""
    pages = snapshot.get("pages", {})
    issues = []

    def page_for(route: str) -> dict:
        page = pages.get(route)

        if page is None:
            issues.append(f"{route}: page missing")

            return {}

        if page.get("error"):
            issues.append(f"{route}: {page['error']}")

            return {}

        if page.get("redirect") is not None:
            issues.append(f"{route}: unexpected redirect")

        return page

    def require_count(route: str, page: dict, count: int, **attributes: str) -> None:
        actual = _count_control(page, **attributes)

        if actual != count:
            issues.append(f"{route}: expected {count} {attributes}, got {actual}")

    routes = {page.route or "settings" for page in PAGES}
    valid = {route: page_for(route) for route in sorted(routes)}

    for route in sorted(set(pages) - routes):
        issues.append(f"{route}: unrecognised settings page")

    for route, fields in (
        ("settings", ("title", "website", "phone", "page_address", "event_cover")),
        ("links", ("link_items",)),
        ("addresses", ("address_items",)),
    ):
        if valid[route]:
            for field in fields:
                count = valid[route].get("matches", {}).get(field, 0)

                if count != 1:
                    issues.append(f"{route}: expected one {field}, got {count}")

    settings = valid["settings"]

    if settings:
        require_count("settings", settings, 10, role="spinbutton")

        for russian, english in SETTINGS_LABELS:
            if sum(label in (russian, english) for label in _labels(settings)) != 1:
                issues.append(f"settings: expected one label {russian!r}/{english!r}")


    for route, expected in SWITCH_COUNTS:
        page = valid[route]

        if page:
            require_count(route, page, expected, role="switch")

    addresses = valid["addresses"]
    if addresses:
        switches = [control for control in _controls(addresses) if control.get("role") == "switch"]
        visible = [control for control in switches
                   if control.get("label") in ("Показывать в сообществе", "Show in community")]
        if len(visible) != 1:
            issues.append(f"addresses: expected one show-in-community switch, got {len(visible)}")

    content = valid["content_tabs"]

    if content:
        for names in CONTENT_LABELS:
            if sum(label in names for label in _labels(content)) != 1:
                issues.append(f"content_tabs: expected one label for {names[1]}")

    cta = valid["cta"]

    if cta:
        for field in ("action_button_action_type", "action_button_button_type"):
            require_count("cta", cta, 1, tag="select", id=field)
            require_count("cta", cta, 1, role="combobox", id=field)
        require_count("cta", cta, 1, tag="button", type="submit")

        if any(control.get("type") == "email" for control in _controls(cta)):
            require_count("cta", cta, 1, tag="input", type="email", id="action_button_email")

    sections = valid["sections"]

    if sections and not sections.get("error"):
        for russian, english in SECTION_LABELS:
            if sum(label in (russian, english) for label in _labels(sections)) != 1:
                issues.append(f"sections: expected one label {russian!r}/{english!r}")

    priority = valid["primary_block"]

    if priority:
        require_count("primary_block", priority, 7, role="button")

    comments = valid["comments_edit"]

    if comments:
        for name in COMMENT_FIELDS:
            require_count("comments_edit", comments, 1, name=name)

    messages = valid["messages"]

    if messages:
        require_count("messages", messages, 1, tag="select", **{"data-testid": "settings_messages_enabled"})
        require_count("messages", messages, 1, tag="textarea", **{"data-testid": "settings_messages_first_message"})

        for name, tag in (("enabled", "input"), ("info", "textarea"),
                          ("offline_info", "textarea"), ("domains", "input")):
            require_count("messages", messages, 1, tag=tag, **{"data-testid": f"settings_messages_widget_{name}"})

    extras = valid["extras"]

    if extras:
        groups = extras.get("groups", [])

        if len(groups) != 3:
            issues.append(f"extras: expected 3 groups, got {len(groups)}")
        else:
            general, age, rss = ({"groups": [group]} for group in groups)
            require_count("extras.general", general, 3, role="switch")

            for name in ("no-restrictions", "16-and-more", "18-and-more"):
                require_count("extras.age", age, 1, name=name, type="radio")
            require_count("extras.age", age, 1, tag="button", type="submit")
            require_count("extras.rss", rss, 1, role="switch")
            require_count("extras.rss", rss, 1, tag="input", type="url")
            require_count("extras.rss", rss, 3, tag="input", type="checkbox")
            require_count("extras.rss", rss, 1, tag="button", type="submit")

    return issues
