"""Topic gate for broad regional calendars and discovered pages."""
import re

TOPIC = re.compile(
    r"mittelalter|ritterturnier|ritterfest|ritterspekt|wikinger|heerlager|reenactment|"
    r"living[ -]?history|\blarp\b|cosplay|spectaculum|spektakulum|burgspektakel|"
    r"\banno\s*\d{3,4}|drachenfest|\bmps\b", re.I,
)


def relevant_title(title):
    return bool(TOPIC.search(title or ""))
