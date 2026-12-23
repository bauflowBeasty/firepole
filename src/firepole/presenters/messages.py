"""Identifiers of the messages presenters ask views to show; views translate them."""

from enum import StrEnum


class MessageKind(StrEnum):
    """Visual weight of a message."""

    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"


class MessageKey(StrEnum):
    """Which message to show."""

    INVALID_URL = "invalid_url"
    ALREADY_IN_QUEUE = "already_in_queue"
    FOLDER_UNAVAILABLE = "folder_unavailable"
    DOWNLOAD_FAILED = "download_failed"
