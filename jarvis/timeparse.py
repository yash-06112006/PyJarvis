"""Time parsing: finds phrases like "in 10 minutes" or "at 5:30 pm" inside a sentence."""
import re
from datetime import timedelta

SMALL = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "an": 1, "a": 1,
}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}
UNIT_SECONDS = {"second": 1, "sec": 1, "minute": 60, "min": 60, "hour": 3600, "hr": 3600, "day": 86400}

NUMBER = (
    r"(?:\d+"
    r"|(?:twenty|thirty|forty|fifty)(?:[ -](?:one|two|three|four|five|six|seven|eight|nine))?"
    r"|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen"
    r"|fifteen|sixteen|seventeen|eighteen|nineteen|an|a)"
)
UNITS = r"(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?)"

HALF_HOUR = re.compile(r"\bin half an hour\b|\bin half hour\b", re.IGNORECASE)
RELATIVE = re.compile(rf"\b(?:in|for)\s+({NUMBER})\s*({UNITS})\b", re.IGNORECASE)
ABSOLUTE = re.compile(
    r"\b(?:at|by|for)\s+(\d{1,2})(?:[:. ](\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?(?!\d)",
    re.IGNORECASE,
)
TOMORROW = re.compile(r"\btomorrow\b", re.IGNORECASE)
TODAY = re.compile(r"\btoday\b", re.IGNORECASE)


def _to_int(token):
    token = token.lower().replace("-", " ")
    if token.isdigit():
        return int(token)
    return sum(TENS.get(part, 0) or SMALL.get(part, 0) for part in token.split())


def _unit_seconds(unit):
    return UNIT_SECONDS[unit.lower().rstrip("s")]


def _clock_time(hour, minute, meridiem, now, days_ahead):
    """Turn a spoken clock time into a datetime (next time it happens)."""
    if hour > 23 or minute > 59:
        return None
    if meridiem:
        hours = [hour % 12 + (12 if meridiem.startswith("p") else 0)]
    elif hour > 12:
        hours = [hour]
    else:
        hours = [hour % 12, hour % 12 + 12]

    day = now.replace(second=0, microsecond=0) + timedelta(days=days_ahead)
    options = [day.replace(hour=h, minute=minute) for h in hours]
    if not meridiem and len(hours) == 2:
        # "at 2" most likely means 2 PM, not 2 AM: prefer hours between 7 AM and 10 PM
        options = [o for o in options if 7 <= o.hour <= 22] or options
    future = [option for option in options if option > now]
    if future:
        return min(future)
    return min(options) + timedelta(days=1)


def find_time(text, now):
    """Find a time in the text.

    Returns (when, rest). when is a datetime, or None if no time was found.
    rest is the text with the time words removed.
    """
    tomorrow = bool(TOMORROW.search(text))

    match = HALF_HOUR.search(text)
    if match:
        rest = text[:match.start()] + " " + text[match.end():]
        return now + timedelta(minutes=30), _tidy(rest)

    match = RELATIVE.search(text)
    if match:
        amount = _to_int(match.group(1))
        seconds = amount * _unit_seconds(match.group(2))
        rest = text[:match.start()] + " " + text[match.end():]
        return now + timedelta(seconds=seconds), _tidy(rest)

    match = ABSOLUTE.search(text)
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2)) if match.group(2) else 0
        meridiem = match.group(3).replace(".", "").lower() if match.group(3) else None
        when = _clock_time(hour, minute, meridiem, now, 1 if tomorrow else 0)
        if when:
            rest = text[:match.start()] + " " + text[match.end():]
            return when, _tidy(rest)

    if tomorrow:
        when = (now + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
        return when, _tidy(text)

    return None, text


def _tidy(text):
    text = TOMORROW.sub(" ", text)
    text = TODAY.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()