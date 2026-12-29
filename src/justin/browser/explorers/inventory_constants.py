"""Expected structure of observed VK settings pages."""

# Settings routes inspected by the read-only inventory.
PAGE_ROUTES = (
    "",
    "cta",
    "primary_block",
    "content_tabs",
    "sections",
    "links",
    "addresses",
    "menu",
    "subscribers",
    "managers",
    "requests",
    "comments",
    "comments_edit",
    "messages",
    "bots",
    "chats",
    "apps",
    "extras",
    "event_log",
)

SETTINGS_LABELS = (
    ("Название", "Name"),
    ("Описание", "Description"),
    ("Тематика", "Category"),
    ("Тип мероприятия", "Event type"),
    ("Сайт", "Website"),
    ("Телефон", "Phone"),
    ("Организатор", "Organizer"),
    ("Email", "Email"),
    ("Время начала", "Start time"),
    ("Время окончания", "End time"),
    ("Город", "City"),
)

SWITCH_COUNTS = (
    ("content_tabs", 3),
    ("sections", 10),
    ("links", 1),
    ("cta", 1),
)


CONTENT_LABELS = (
    ("Посты", "Posts"),
    ("Видео", "Videos"),
    ("Клипы", "Clips"),
)

SECTION_LABELS = (
    ("Музыка", "Music"),
    ("Фото", "Photos"),
    ("Товары", "Products"),
    ("Обсуждения", "Topics"),
    ("Услуги", "Services"),
    ("Канал", "Channel"),
    ("Моменты", "Moments"),
    ("Статьи", "Articles"),
    ("Чаты", "Chats"),
    ("Файлы", "Files"),
)

COMMENT_FIELDS = (
    "enable_replies",
    "disable_replies_from_groups",
    "obscene_filter",
    "toxic_filter",
    "obscene_stopwords",
    "obscene_words",
)

# Expected fields and controls in the structural inventory.
PAGE_MATCHES = (
    ("settings", ("title", "website", "phone", "page_address", "event_cover")),
    ("links", ("link_items",)),
    ("addresses", ("address_items",)),
)

CTA_SELECTS = (
    "action_button_action_type",
    "action_button_button_type",
)

MESSAGE_WIDGET_FIELDS = (
    ("enabled", "input"),
    ("info", "textarea"),
    ("offline_info", "textarea"),
    ("domains", "input"),
)

AGE_RESTRICTION_NAMES = (
    "no-restrictions",
    "16-and-more",
    "18-and-more",
)
