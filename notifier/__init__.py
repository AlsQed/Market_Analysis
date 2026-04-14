"""
Notifier factory.
Use get_notifier() to obtain a channel instance.
"""
from notifier.base import NotifierBase
from notifier.email_notifier import EmailNotifier

_REGISTRY: dict[str, type[NotifierBase]] = {
    "email": EmailNotifier,
}


def get_notifier(channel: str = "email", **kwargs) -> NotifierBase:
    """
    Return a notifier instance for the given channel name.
    Additional keyword args are forwarded to the channel constructor.
    To add a new channel, register it in _REGISTRY.
    """
    cls = _REGISTRY.get(channel)
    if cls is None:
        raise ValueError(f"Unknown notification channel: {channel!r}. "
                         f"Available: {list(_REGISTRY.keys())}")
    return cls(**kwargs)


def register_channel(name: str, cls: type[NotifierBase]):
    """Register a custom notifier class at runtime."""
    _REGISTRY[name] = cls
