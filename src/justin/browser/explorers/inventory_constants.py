"""Expected structure of observed VK settings pages."""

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
