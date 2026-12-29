"""A section list page rendered from state: what is saved survives refresh(), a draft does not."""
from copy import deepcopy

from lxml import html
from selenium.common.exceptions import NoSuchElementException

ADMINS = "Администраторы и редакторы"
FOLLOWERS = "Все подписчики"


class Element:
    def __init__(self, node, page) -> None:
        self.node, self.page = node, page

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Element) and other.node is self.node

    def find_elements(self, by: str, selector: str) -> list["Element"]:
        if by == "xpath":
            nodes = self.node.xpath(selector)
        else:
            nodes = self.node.cssselect(selector)

        return [Element(node, self.page) for node in nodes]

    def find_element(self, by: str, selector: str) -> "Element":
        found = self.find_elements(by, selector)

        if not found:
            raise NoSuchElementException(selector)

        return found[0]

    def get_attribute(self, name: str) -> str | None:
        return self.node.get(name)

    @property
    def text(self) -> str:
        return self.node.text_content()

    def is_displayed(self) -> bool:
        return True

    def is_selected(self) -> bool:
        return self.node.get("checked") is not None

    def click(self) -> None:
        self.page.click(self.node)


class SectionsPage(Element):
    def __init__(self, sections: dict[str, dict], loses: bool = False) -> None:
        self.saved, self.loses = sections, loses
        self.saves = 0
        self.refresh()
        self.page = self

    def get(self, url: str) -> None:
        self.refresh()

    def refresh(self) -> None:
        self.dialog, self.draft = None, {}
        self.render()

    def execute_script(self, script: str, element: Element) -> None:
        element.click()

    def render(self) -> None:
        rows = "".join(
            f"<div><span>{name}</span><i role='switch' data-a='toggle:{name}' "
            f"aria-checked='{str(s['enabled']).lower()}'></i><b data-a='open:{name}'>Настроить</b></div>"
            for name, s in self.saved.items())
        self.node = html.fromstring(f"<html><body><div role='main'><div>{rows}</div></div>"
                                    f"{self.render_dialog()}</body></html>")

    def render_dialog(self) -> str:
        if self.dialog is None:
            return ""

        if "publishing" in self.draft:
            body = (f"<button aria-expanded='false' data-a='menu:'>{self.draft['publishing']}</button>"
                    "<i role='switch' aria-checked='true'></i>"
                    f"<i role='switch' data-a='sharing:' aria-checked='{str(self.draft['sharing']).lower()}'></i>")
        else:
            options = []

            for option in (FOLLOWERS, ADMINS):
                checked = ""

                if self.draft["add"] == option:
                    checked = ' checked=""'

                options.append(f"<label data-a='radio:{option}'><span>{option}</span>"
                               f"<input type='radio' data-a='radio:{option}'{checked}/></label>")

            body = "<i role='switch' aria-checked='true'></i>" + "".join(options)

        return (f"<div role='dialog'>{body}<button data-a='save:'>Сохранить</button>"
                "<button data-a='cancel:'>Отмена</button></div>")

    def click(self, node) -> None:
        action, value = node.get("data-a").split(":", 1)

        # React changes the nodes it has, so these are patched in place, not redrawn.
        if action in ("toggle", "sharing"):
            state = node.get("aria-checked") != "true"

            if action == "sharing":
                self.draft["sharing"] = state
            elif not self.loses:
                self.saved[value]["enabled"] = state

            node.set("aria-checked", str(state).lower())

            return

        if action == "radio":
            self.draft["add"] = value
            dialog = self.node.xpath("//*[@role='dialog']")[0]

            for radio in dialog.xpath(".//input"):
                radio.attrib.pop("checked", None)

                if radio.get("data-a") == node.get("data-a"):
                    radio.set("checked", "")

            return

        if action == "menu":
            dialog = self.node.xpath("//*[@role='dialog']")[0]

            for option in (ADMINS, FOLLOWERS):
                dialog.append(html.fromstring(f"<div data-a='pick:{option}'>{option}</div>"))

            return

        if action == "pick":
            self.draft["publishing"] = value
            self.node.xpath("//button[@aria-expanded]")[0].text = value

            for option in self.node.xpath("//div[starts-with(@data-a, 'pick:')]"):
                option.getparent().remove(option)

            return

        if action == "open":
            self.dialog, self.draft = value, deepcopy(self.saved[value])
        elif action == "save":
            self.saves += 1

            if not self.loses:
                self.saved[self.dialog] = self.draft

            self.dialog = None
        elif action == "cancel":
            self.dialog = None

        self.render()
