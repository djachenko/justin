"""What applying sections does to the page. Only public schemas are used."""
import pytest
from lxml import html
from selenium.common.exceptions import NoSuchElementException

from justin.browser.event_settings.event_settings_schema import ContentSchema, SectionsSchema
from justin.browser.sections.section_schema import _row
from justin.browser.sections.section_settings import (
    AddAllowed,
    ContentSettings,
    PhotosSettings,
    PostsPublishing,
    PostsSettings,
    SectionsConfig,
    TopicsSettings,
)
from tests.browser.fake_sections import ADMINS, FOLLOWERS, SectionsPage
from tests.browser.fakes import fast_wait


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch) -> None:
    monkeypatch.setattr("time.sleep", lambda seconds: None)


def apply(page: SectionsPage, schema, settings) -> None:
    schema(7, settings, page, fast_wait(page))


@pytest.mark.parametrize("before", [True, False])
@pytest.mark.parametrize("wanted", [True, False])
def test_switch_reaches_requested_state(before: bool, wanted: bool) -> None:
    page = SectionsPage({"Обсуждения": {"enabled": before, "add": ADMINS}})

    apply(page, SectionsSchema(), SectionsConfig(topics=TopicsSettings(enabled=wanted)))

    assert page.saved["Обсуждения"]["enabled"] is wanted
    assert page.saves == int(wanted)  # details are saved for enabled sections only


def test_permissions_are_saved() -> None:
    page = SectionsPage({"Фото": {"enabled": False, "add": ADMINS}})

    apply(page, SectionsSchema(), SectionsConfig(photos=PhotosSettings(add_allowed=AddAllowed.MEMBERS)))

    assert page.saved["Фото"] == {"enabled": True, "add": FOLLOWERS}


def test_post_settings_are_saved() -> None:
    page = SectionsPage({"Посты": {"enabled": True, "publishing": ADMINS, "sharing": False}})
    posts = PostsSettings(publishing=PostsPublishing.ALL_FOLLOWERS, sharing_disabled=True)

    apply(page, ContentSchema(), ContentSettings(posts=posts))

    assert page.saved["Посты"] == {"enabled": True, "publishing": FOLLOWERS, "sharing": True}


@pytest.mark.parametrize("enabled,add", [(False, ADMINS), (True, FOLLOWERS)], ids=["switch", "details"])
def test_lost_change_is_reported(enabled: bool, add: str) -> None:
    page = SectionsPage({"Фото": {"enabled": enabled, "add": add}}, loses=True)

    with pytest.raises(ValueError):
        apply(page, SectionsSchema(), SectionsConfig(photos=PhotosSettings()))


def test_row_without_switch_does_not_borrow_neighbours() -> None:
    page = SectionsPage({"Фото": {"enabled": False, "add": ADMINS}})
    page.node.xpath("//*[@role='main']/div")[0].append(html.fromstring("<div><span>Музыка</span></div>"))

    with pytest.raises(NoSuchElementException):
        _row(page, "Музыка")
