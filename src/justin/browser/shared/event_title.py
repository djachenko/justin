"""Validation shared by event creation and editing."""

EVENT_TITLE_MAX_LENGTH = 48


def validate_event_title(title: str) -> None:
    if len(title.encode("utf-16-le")) // 2 > EVENT_TITLE_MAX_LENGTH:
        raise ValueError(f"Event title exceeds the VK limit of {EVENT_TITLE_MAX_LENGTH} characters")
