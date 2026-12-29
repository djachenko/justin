from dataclasses import fields
from types import UnionType
from typing import get_args, get_type_hints

from justin.browser.event_settings.event_settings_settings import EventSettingsSettings
from justin.browser.event_settings.page_catalog import PAGES


def test_routes_are_unique() -> None:
    routes = [page.route for page in PAGES]

    assert len(routes) == len(set(routes))


def test_model_paths_exist_and_match_handled_fields() -> None:
    for page in PAGES:
        for group in page.groups:
            for field in group.fields:
                if field.model_path is None:
                    continue

                model = EventSettingsSettings

                for name in field.model_path.split("."):
                    assert name in {f.name for f in fields(model)}, (page.route, field.model_path)
                    annotation = get_type_hints(model)[name]

                    if isinstance(annotation, UnionType):
                        annotation = next(t for t in get_args(annotation) if t is not type(None))

                    model = annotation



def test_dialogs_are_distinct_from_regular_settings() -> None:
    descriptions = [field for page in PAGES for group in page.groups for field in group.fields]

    assert any(field.name == "channel.enabled" and field.model_path == "settings.sections.channel.enabled"
               for field in descriptions)
    assert any(field.name == "invite_link" and field.model_path is None
               and field.handler == "InviteLinkSchema"
               for field in descriptions)
