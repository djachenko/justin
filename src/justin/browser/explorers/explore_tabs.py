"""Read-only inventory of VK event settings pages.

Run: python -m justin.browser.explorers.explore_tabs EVENT_ID
Only structural attributes and known UI labels are emitted, never field values.
"""
import argparse
import contextlib
import json
import re
import sys
from collections import deque
from urllib.parse import urlparse

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.support.ui import WebDriverWait

from justin.browser.explorers.inventory_validation import validate_inventory
from justin.browser.event_settings.page_catalog import PAGES
from justin.browser.event_setup.event_setup_schema import Selectors
from justin.browser.shared.elements import by_xpath
from justin.browser.vk_browser import VKBrowser


def _button(ru: str, en: str):
    text = "normalize-space(translate(., '\u00a0', ' '))"

    return by_xpath(f".//button[{text}='{ru}' or {text}='{en}']")


PAGE_CONTROLS = {
    "": {
        "title": Selectors.TITLE,
        "website": Selectors.WEBSITE,
        "phone": Selectors.PHONE,
        "page_address": Selectors.PAGE_ADDRESS,
        "event_cover": Selectors.COVER,
    },
    "links": {"link_items": _button("Добавить ссылку", "Add link")},
    "addresses": {"address_items": _button("Добавить адрес", "Add address")},
}


# Values, arbitrary text, user-generated content and full URLs are deliberately excluded.
_SCRIPT = r"""
const main = document.querySelector('[role="main"]');
if (!main || document.readyState !== 'complete') return null;
const required = {
  content_tabs: '[role="switch"]', sections: '[role="listitem"] [role="switch"]',
  links: '[role="switch"]', addresses: '[role="switch"]', cta: '[role="switch"]',
  extras: 'input[name="no-restrictions"]', messages: 'select[data-testid="settings_messages_enabled"]',
  comments_edit: 'input[name="enable_replies"]', primary_block: '[role="button"]',
  menu: '[role="button"]',
};
if (required[arguments[0]] && !main.querySelector(required[arguments[0]])) return null;
if (arguments[0] === '' && (main.querySelectorAll('input[role="combobox"]').length < 4 ||
    main.querySelectorAll('[role="spinbutton"]').length < 10)) return null;
const skeletons = [...main.querySelectorAll('[data-testid="loading-skeleton"]')];
if (skeletons.some(e => e.getClientRects().length)) return null;
const known = new Set([
  'Основная информация', 'Main information', 'Название', 'Описание', 'Тематика',
  'Тип мероприятия', 'Сайт', 'Телефон', 'Организатор', 'Email', 'Время начала',
  'Время окончания', 'Город', 'Name', 'Description', 'Category', 'Event type', 'Website',
  'Phone', 'Organizer', 'Start time', 'End time', 'City', 'Контент', 'Content', 'Разделы', 'Sections',
  'Посты', 'Posts', 'Видео', 'Videos', 'Клипы', 'Clips', 'Фото', 'Photos',
  'Обсуждения', 'Topics', 'Музыка', 'Music', 'Товары', 'Products', 'Услуги',
  'Services', 'Канал', 'Channel', 'Моменты', 'Moments', 'Статьи', 'Articles',
  'Чаты', 'Chats', 'Файлы', 'Files', 'Ссылки', 'Links', 'Адреса и время работы',
  'Messages', 'Сообщения', 'General', 'Общее', 'Возрастные ограничения',
  'Age restrictions', 'RSS', 'Приглашения по ссылке', 'Приглашения',
  'Показывать в сообществе', 'Show in community', 'Кнопка действия', 'Action button',
  'Приоритетный блок', 'Priority block', 'Меню', 'Menu', 'Комментарии', 'Comments',
  'Подписчики', 'Followers', 'Приложения', 'Apps', 'Журнал действий', 'Action log',
  'Соавторство в постах и клипах', 'Co-creatorship in posts and clips',
  'Ответы на истории', 'Story replies', 'Показывать сообщество в левом меню ВКонтакте',
  'Show community in left menu of VK', 'Импорт в сообщество', 'Import to community',
]);
const normalize = s => s.replace(/\s+/g, ' ').trim().replace(/\*$/, '');
const describe = root => {
  const nodes = [...root.querySelectorAll('label, [role="heading"]')];
  const labels = [...new Set([...root.querySelectorAll('label, span, [role="heading"]')]
    .map(e => normalize(e.innerText || '')).filter(t => known.has(t)))];
  const unknownLabels = nodes.filter(e => {
    const text = normalize(e.innerText || '');
    return text && !known.has(text);
  }).length;
  const controls = [...root.querySelectorAll('input, textarea, select, button, [role="spinbutton"], [role="switch"], [role="combobox"], [role="radio"], [role="button"]')]
    .filter(e => e.getClientRects().length || e.matches('select'))
    .map(e => {
      const item = {tag:e.tagName.toLowerCase()};
      for (const attr of ['type', 'role']) {
        const value = e.getAttribute(attr);
        if (value && /^[a-zA-Z0-9_-]{1,40}$/.test(value)) item[attr] = value;
      }
      const safeNames = new Set(['no-restrictions', '16-and-more', '18-and-more',
        'enable_replies', 'disable_replies_from_groups', 'obscene_filter', 'toxic_filter',
        'obscene_stopwords', 'obscene_words']);
      const safeIds = new Set(['action_button_action_type', 'action_button_email',
        'action_button_button_type', 'expire_time', 'expire_count_row']);
      const safeTestIds = new Set(['settings_messages_enabled', 'settings_messages_first_message',
        'settings_messages_widget_enabled', 'settings_messages_widget_info',
        'settings_messages_widget_offline_info', 'settings_messages_widget_domains']);
      for (const [attr, allowed] of [['name', safeNames], ['id', safeIds], ['data-testid', safeTestIds]]) {
        const value = e.getAttribute(attr);
        if (value && allowed.has(value)) item[attr] = value;
        else if (value) item[attr + '_present'] = true;
      }
      const aria = normalize(e.getAttribute('aria-label') || '');
      if (known.has(aria)) item.label = aria;
      let parent = e.parentElement;
      for (let depth = 0; !item.label && parent && parent !== root && depth < 6; depth++) {
        // Do not assign a neighbouring switch's label to this control.
        if (e.getAttribute('role') === 'switch' && parent.querySelectorAll('[role="switch"]').length !== 1) break;
        const nearby = [...parent.querySelectorAll('label, span, [role="heading"]')]
          .map(node => normalize(node.innerText || '')).filter(text => known.has(text));
        const unique = [...new Set(nearby)];
        if (unique.length === 1) item.label = unique[0];
        parent = parent.parentElement;
      }
      if (e.matches('select')) item.options = e.options.length;
      return item;
    });
  return {labels, unknown_labels:unknownLabels, controls};
};
const sections = [...main.querySelectorAll('section')];
const groups = sections.length ? sections.map(describe) : [describe(main)];
const subgroups = [...main.querySelectorAll('form, [role="listitem"]')].map(e => ({
  kind: e.tagName.toLowerCase() === 'form' ? 'form' : 'listitem', ...describe(e),
}));
const hasText = (main.innerText || '').replace(/[\s\u200b\u200c\u200d\ufeff]/g, '').length > 0;
if (!groups.some(g => g.labels.length || g.controls.length) && !hasText) return null;
const links = [...document.querySelectorAll('a[href]')].map(e => e.href);
return {groups, subgroups, text_present:hasText, links};
"""


def _route(url: str, event_id: int) -> str | None:
    parsed = urlparse(url)
    prefix = f"/event{event_id}/settings"

    if parsed.hostname not in ("vk.ru", "vk.com") or not (parsed.path == prefix or parsed.path.startswith(prefix + "/")):
        return None

    suffix = parsed.path[len(prefix):].strip("/")

    if suffix and not re.fullmatch(r"[a-zA-Z_-]+(?:/[a-zA-Z_-]+){0,2}", suffix):
        return None

    return suffix


def inventory(event_id: int, driver, timeout: float = 20, routes: tuple[str, ...] | None = None,
              follow_discovered: bool = True) -> dict:
    if routes is None:
        routes = tuple(page.route for page in PAGES)

    pending = deque(routes)
    visited = set()
    result = {}
    menus = []
    wait = WebDriverWait(driver, timeout)

    while pending:
        route = pending.popleft()

        if route in visited:
            continue

        visited.add(route)
        suffix = ""

        if route:
            suffix = f"/{route}"
        driver.get(f"https://vk.ru/event{event_id}/settings{suffix}")

        try:
            page = wait.until(lambda d: d.execute_script(_SCRIPT, route))
        except TimeoutException:
            result[route or "settings"] = {"error": "page not ready"}
            continue

        if route in PAGE_CONTROLS:
            main = driver.find_element(*Selectors.MAIN)
            page["matches"] = {
                name: len(main.find_elements(*locator))
                for name, locator in PAGE_CONTROLS[route].items()
            }

        discovered = set()

        for url in page.pop("links"):
            linked = _route(url, event_id)

            if linked is not None:
                discovered.add(linked)

                if follow_discovered and linked not in visited:
                    pending.append(linked)

        menu = sorted(discovered)

        if menu not in menus:
            menus.append(menu)
        page["menu"] = menus.index(menu)
        actual = _route(driver.current_url, event_id)

        if actual != route:
            if actual is None:
                actual = "outside event settings"

            page["redirect"] = actual
        result[route or "settings"] = page

    return {"pages": result, "menus": menus}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("event_id", type=int)
    args = parser.parse_args()

    with contextlib.redirect_stdout(sys.stderr):
        with VKBrowser() as browser:
            pages = inventory(args.event_id, browser.driver)

    pages["validation_issues"] = validate_inventory(pages)
    print(json.dumps(pages, ensure_ascii=False, indent=2))

    if pages["validation_issues"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
