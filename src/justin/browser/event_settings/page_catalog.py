"""Observed VK event-settings pages, separate from the settings we can write.

This is a structural description, not a selector or an implementation. Empty fields on a
page mean that the read-only survey did not establish their meaning, not that none exist.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class FieldDescription:
    name: str
    model_path: str | None = None
    handler: str | None = None
    note: str = ""
    verification: str = "not established"


@dataclass(frozen=True)
class GroupDescription:
    name: str
    fields: tuple[FieldDescription, ...] = ()


@dataclass(frozen=True)
class PageDescription:
    route: str
    menu: str
    groups: tuple[GroupDescription, ...] = ()
    note: str = ""


def _field(name: str, model_path: str | None = None, handler: str | None = None,
           note: str = "", verification: str = "not established") -> FieldDescription:
    return FieldDescription(name, model_path, handler, note, verification)


_GENERAL_VERIFICATION = {
    "title": "saved and reloaded",
    "is_closed": "saved and reloaded",
    "category": "filled without saving",
    "organiser_id": "filled without saving",
    "start_dt": "filled without saving",
    "end_dt": "filled without saving",
    "city": "filled without saving",
}


def _general(name: str) -> FieldDescription:
    return _field(name, f"settings.general.{name}", "EventSetupSchema",
                  verification=_GENERAL_VERIFICATION.get(name, "not tested live"))


def _content(name: str, field: str = "enabled") -> FieldDescription:
    return _field(f"{name}.{field}", f"settings.content.{name}.{field}", "ContentSchema")


def _section(name: str, field: str = "enabled") -> FieldDescription:
    if name in ("music", "files"):
        note = "Only disabled is currently supported."
    else:
        note = ""

    return _field(f"{name}.{field}", f"settings.sections.{name}.{field}", "SectionsSchema", note)


PAGES = (
    PageDescription("", "settings", (GroupDescription("general", (
        *(_general(name) for name in (
            "title",
            "description",
            "category",
            "is_closed",
            "website",
            "phone",
            "organiser_id",
            "email",
            "start_dt",
            "end_dt",
            "city",
        )),
        _general("page_address"),
        _field("event_cover"),
    )), GroupDescription("community_tags"))),
    PageDescription("cta", "settings", (GroupDescription("action_button", (
        _field("enabled", "settings.cta.enabled", "CtaSchema"),
        *(_field(name, f"settings.cta.{name}", "CtaSchema")
          for name in ("action_type", "action_value", "button_text")),
    )),)),
    PageDescription("primary_block", "settings", (GroupDescription("priority_block", (
        *(_field(name, "settings.priority_block", "PriorityBlockSchema")
          for name in ("hidden", "donut", "products", "services", "channel", "music", "menu")),
    )),), "Choices of one priority block."),
    PageDescription("content_tabs", "settings", (GroupDescription("content", (
        _content("posts"),
        _content("posts", "publishing"),
        _content("posts", "sharing_disabled"),
        _content("clips"),
        _content("videos"),
        _content("videos", "add_allowed"),
    )),)),
    PageDescription("sections", "settings", (GroupDescription("sections", (
        *(_section(name) for name in ("music", "photos", "products", "topics", "services")),
        _section("photos", "add_allowed"),
        _section("topics", "add_allowed"),
        _section("channel"),
        *(_section(name) for name in ("moments", "articles", "chats", "files")),
    )),)),
    PageDescription("links", "settings", (GroupDescription("links", (
        _field("visible", "settings.links.enabled", "LinksSchema"),
        _field("link_items"),
    )),)),
    PageDescription("addresses", "settings", (GroupDescription("addresses", (
        _field("visible", "settings.addresses.enabled", "AddressesSchema"),
        _field("address_items"),
    )),)),
    PageDescription("menu", "settings", (GroupDescription("menu"),)),
    PageDescription("subscribers", "followers", (GroupDescription("followers"),)),
    PageDescription("managers", "followers", (GroupDescription("managers"),)),
    PageDescription("requests", "followers", (GroupDescription("invitations", (
        _field("invite_link", handler="InviteLinkSchema", note="Creation is a separate action; a limited link was verified live."),
    )),)),
    PageDescription("comments", "comments", (GroupDescription("comments"),),
                    "Observed a text-only page with no visible controls."),
    PageDescription("comments_edit", "comments", (GroupDescription("comment_settings", (
        *(_field(name, f"comments.{name}", "CommentsSchema")
          for name in ("enable_replies", "disable_replies_from_groups", "obscene_filter",
                       "toxic_filter", "obscene_stopwords")),
        _field("obscene_words"),
    )),)),
    PageDescription("messages", "messages", (GroupDescription("messages", (
        _field("enabled", "messages.enabled", "MessagesSchema"),
        _field("first_message", "messages.first_message", "MessagesSchema"),
        *(_field(name, f"messages.{name}", "MessagesSchema")
          for name in ("widget_enabled", "widget_info", "widget_offline_info")),
        _field("widget_domains"),
    )),)),
    PageDescription("bots", "messages", (GroupDescription("bot_settings"),),
                    "Observed a text-only page with no visible controls."),
    PageDescription("chats", "chats", (GroupDescription("community_chats"),)),
    PageDescription("apps", "apps", (GroupDescription("applications"),)),
    PageDescription("extras", "extras", (
        GroupDescription("general", tuple(_field(name, f"extras.{name}", "ExtrasSchema")
                                            for name in ("co_creatorship", "story_replies", "show_in_left_menu"))),
        GroupDescription("age_restrictions", (
            _field("age_restriction", "extras.age_restriction", "ExtrasSchema"),
        )),
        GroupDescription("rss", (
            _field("enabled", "extras.rss", "ExtrasSchema", "Enabling requires an existing URL."),
            _field("feed_url", "extras.rss_feed_url", "ExtrasSchema"),
            _field("publish_as_article", "extras.rss_publish_as_article", "ExtrasSchema"),
            _field("hide_link", "extras.rss_hide_link", "ExtrasSchema"),
        )),
    )),
    PageDescription("event_log", "event_log", (GroupDescription("activity_log"),),
                    "Read-only history; no settings model."),
)
