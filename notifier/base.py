"""
Abstract base class for notification channels.
All notifiers must implement send().
"""
from abc import ABC, abstractmethod


class NotifierBase(ABC):
    @abstractmethod
    def send(self, subject: str, body: str, recipients: list[str]) -> bool:
        """Send a notification. Return True on success."""
        ...
