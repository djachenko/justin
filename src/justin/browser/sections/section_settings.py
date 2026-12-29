from dataclasses import dataclass
from enum import Enum


class PostsPublishing(Enum):
    ALL_FOLLOWERS = "All followers"
    ADMINS_AND_EDITORS = "Administrators and editors"


class AddAllowed(Enum):
    MEMBERS = "members"
    ADMINS_AND_EDITORS = "admins_and_editors"


@dataclass(frozen=True)
class SectionSettings:
    enabled: bool = True


@dataclass(frozen=True)
class PostsSettings(SectionSettings):
    enabled: bool = True
    publishing: PostsPublishing = PostsPublishing.ADMINS_AND_EDITORS
    sharing_disabled: bool = False


@dataclass(frozen=True)
class PhotosSettings(SectionSettings):
    add_allowed: AddAllowed = AddAllowed.ADMINS_AND_EDITORS


@dataclass(frozen=True)
class VideosSettings(SectionSettings):
    enabled: bool = True
    add_allowed: AddAllowed = AddAllowed.ADMINS_AND_EDITORS


@dataclass(frozen=True)
class TopicsSettings(SectionSettings):
    add_allowed: AddAllowed = AddAllowed.ADMINS_AND_EDITORS


@dataclass(frozen=True)
class MusicSettings(SectionSettings):
    enabled: bool = False
    add_allowed: AddAllowed = AddAllowed.ADMINS_AND_EDITORS


@dataclass(frozen=True)
class FilesSettings(SectionSettings):
    enabled: bool = False
    add_allowed: AddAllowed = AddAllowed.ADMINS_AND_EDITORS


@dataclass(frozen=True)
class MaterialsSettings(SectionSettings):
    enabled: bool = False
    add_allowed: AddAllowed = AddAllowed.ADMINS_AND_EDITORS


@dataclass(frozen=True)
class ServicesSettings(SectionSettings):
    enabled: bool = False


@dataclass(frozen=True)
class ChannelSettings(SectionSettings):
    enabled: bool = False


@dataclass(frozen=True)
class ChatsSettings(SectionSettings):
    """Toggled in the section list itself, without a modal."""
    enabled: bool = False


@dataclass(frozen=True)
class ClipsSettings(SectionSettings):
    enabled: bool = False


@dataclass(frozen=True)
class ArticlesSettings(SectionSettings):
    enabled: bool = False


@dataclass(frozen=True)
class MomentsSettings(SectionSettings):
    enabled: bool = False


@dataclass(frozen=True)
class ProductsSettings(SectionSettings):
    enabled: bool = False


@dataclass(frozen=True)
class ContentSettings:
    """The Content page; None leaves an item alone."""
    posts: PostsSettings | None = None
    videos: VideosSettings | None = None
    clips: ClipsSettings | None = None


@dataclass(frozen=True)
class SectionsConfig:
    """The Sections page; None leaves an item alone."""
    music: MusicSettings | None = None
    photos: PhotosSettings | None = None
    products: ProductsSettings | None = None
    topics: TopicsSettings | None = None
    services: ServicesSettings | None = None
    # channel
    channel: ChannelSettings | None = None
    moments: MomentsSettings | None = None
    articles: ArticlesSettings | None = None
    chats: ChatsSettings | None = None
    files: FilesSettings | None = None
    # materials: MaterialsSettings | None = None
