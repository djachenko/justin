from dataclasses import dataclass
from enum import Enum, auto

from justin.browser.event_setup.event_setup_settings import EventSetupSettings
from justin.browser.sections.section_settings import ContentSettings, SectionsConfig


class ActionType(str, Enum):
    PHONE = "call_phone"
    COMMUNITY_APP = "open_group_app"
    MOBILE_APP = "open_app"
    WEBSITE = "open_url"
    VK_CALL = "call_vk"
    EMAIL = "send_email"


@dataclass(frozen=True)
class CtaSettings:
    """Button text is the native option value for the selected action."""
    enabled: bool
    action_type: ActionType | None = None
    action_value: str | None = None
    button_text: str | None = None


@dataclass(frozen=True)
class MessagesSettings:
    """Messages page (/settings/messages)."""
    enabled: bool = True
    first_message: str | None = None
    widget_enabled: bool | None = None
    widget_info: str | None = None
    widget_offline_info: str | None = None


@dataclass(frozen=True)
class CommentsSettings:
    """Comment controls; None leaves an individual setting unchanged."""
    enable_replies: bool | None = None
    disable_replies_from_groups: bool | None = None
    obscene_filter: bool | None = None
    toxic_filter: bool | None = None
    obscene_stopwords: bool | None = None


@dataclass(frozen=True)
class LinksSettings:
    enabled: bool


@dataclass(frozen=True)
class AddressesSettings:
    enabled: bool


class AgeRestriction(Enum):
    NO_RESTRICTION = auto()
    RESTRICTION_16 = auto()
    RESTRICTION_18 = auto()


@dataclass(frozen=True)
class ExtrasSettings:
    """Additional settings (/settings/extras). None — leave alone."""
    co_creatorship: bool | None = None
    story_replies: bool | None = None
    show_in_left_menu: bool | None = None
    age_restriction: AgeRestriction | None = None
    rss: bool | None = None
    rss_feed_url: str | None = None
    rss_publish_as_article: bool | None = None
    rss_hide_link: bool | None = None


class PriorityBlock(Enum):
    HIDDEN = auto()
    DONUT = auto()
    PRODUCTS = auto()
    SERVICES = auto()
    CHANNEL = auto()
    MUSIC = auto()
    MENU = auto()


@dataclass(frozen=True)
class SettingsMenuSettings:
    """Pages under Settings. Unsupported pages accept only None."""
    general: EventSetupSettings | None = None
    cta: CtaSettings | None = None
    priority_block: PriorityBlock | None = None
    content: ContentSettings | None = None
    sections: SectionsConfig | None = None
    links: LinksSettings | None = None
    addresses: AddressesSettings | None = None
    menu: None = None


@dataclass(frozen=True)
class EventSettingsSettings:
    """Top-level VK menu. None leaves a page unchanged."""
    settings: SettingsMenuSettings | None = None
    followers: None = None
    comments: CommentsSettings | None = None
    messages: MessagesSettings | None = None
    chats: None = None
    apps: None = None
    extras: ExtrasSettings | None = None
    event_log: None = None
