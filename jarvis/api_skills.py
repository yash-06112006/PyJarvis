"""Skills that use free web APIs: weather, news, jokes and Wikipedia.

None of these need an API key. Every web call has a timeout, and every
failure is turned into a short spoken message instead of a crash.
"""
import functools
import logging
import re
import xml.etree.ElementTree as ET

import requests

from jarvis import settings
from jarvis.commands import command
from jarvis.speech import speak

log = logging.getLogger(__name__)

TIMEOUT = 8  # seconds to wait for a web service
HEADERS = {"User-Agent": "PyJarvis/1.0 (student project)"}

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
NEWS_URL = "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"
JOKE_URL = (
    "https://v2.jokeapi.dev/joke/Programming,Miscellaneous,Pun"
    "?blacklistFlags=nsfw,religious,political,racist,sexist,explicit&safe-mode"
)
WIKI_SEARCH_URL = "https://en.wikipedia.org/w/api.php"
WIKI_SUMMARY_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/"

WEATHER_WORDS = {
    0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "overcast",
    45: "foggy", 48: "foggy", 51: "light drizzle", 53: "drizzle", 55: "heavy drizzle",
    56: "freezing drizzle", 57: "freezing drizzle", 61: "light rain", 63: "rain",
    65: "heavy rain", 66: "freezing rain", 67: "freezing rain", 71: "light snow",
    73: "snow", 75: "heavy snow", 77: "snow grains", 80: "light showers",
    81: "showers", 82: "heavy showers", 85: "snow showers", 86: "heavy snow showers",
    95: "a thunderstorm", 96: "a thunderstorm with hail", 99: "a thunderstorm with hail",
}


# ---------- Safe web calls ----------

class ApiError(Exception):
    """A problem with a web service, with a message that is safe to speak."""


def api_skill(func):
    """Decorator: turn ApiError into a spoken message so a skill never crashes."""
    @functools.wraps(func)
    def wrapper(text):
        try:
            func(text)
        except ApiError as error:
            log.warning("%s: %s", func.__name__, error)
            speak(str(error))
    return wrapper


def _get(url, params=None):
    try:
        response = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
        response.raise_for_status()
        return response
    except requests.exceptions.ConnectionError:
        raise ApiError("I can't reach the internet right now.") from None
    except requests.exceptions.Timeout:
        raise ApiError("That service took too long to answer.") from None
    except requests.exceptions.HTTPError as error:
        raise ApiError(f"The service sent an error, code {error.response.status_code}.") from None
    except requests.exceptions.RequestException:
        raise ApiError("Something went wrong while contacting the service.") from None


def _get_json(url, params=None):
    try:
        return _get(url, params).json()
    except ValueError:
        raise ApiError("I got an answer I couldn't read.") from None


# ---------- Weather ----------

WEATHER_TRAILING = {"today", "now", "tomorrow", "tonight", "please", "right", "currently", "outside", "like"}


def _city_from(text):
    match = re.search(r"\b(?:in|at|of|for)\s+(.+)$", text, re.IGNORECASE)
    if not match:
        return settings.get("default_city")
    words = match.group(1).replace("?", "").split()
    while words and words[-1].lower() in WEATHER_TRAILING:
        words.pop()
    return " ".join(words) or settings.get("default_city")


@command("weather", "temperature", priority=True)
@api_skill
def fetch_weather(city):
    """Look up the weather for a city. Returns a dict, or None if the city is not found."""
    places = _get_json(GEOCODING_URL, {"name": city, "count": 1, "language": "en", "format": "json"})
    if not places.get("results"):
        return None
    place = places["results"][0]

    data = _get_json(FORECAST_URL, {
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": "auto",
        "forecast_days": 1,
    })
    now = data["current"]
    today = data["daily"]
    chance = today.get("precipitation_probability_max", [None])[0]
    return {
        "place": place["name"],
        "country": place.get("country", ""),
        "temperature": round(now["temperature_2m"]),
        "feels_like": round(now["apparent_temperature"]),
        "humidity": round(now["relative_humidity_2m"]),
        "wind": round(now["wind_speed_10m"]),
        "sky": WEATHER_WORDS.get(now["weather_code"], "unclear skies"),
        "high": round(today["temperature_2m_max"][0]),
        "low": round(today["temperature_2m_min"][0]),
        "rain_chance": None if chance is None else round(chance),
    }


@command("weather", "temperature", priority=True)
@api_skill
def weather(text):
    city = _city_from(text)
    info = fetch_weather(city)
    if info is None:
        speak(f"I couldn't find a place called {city}.")
        return
    where = info["place"] + (f", {info['country']}" if info["country"] else "")
    message = (
        f"Right now in {where} it is {info['temperature']} degrees Celsius, {info['sky']}. "
        f"It feels like {info['feels_like']}, humidity is {info['humidity']} percent, "
        f"and the wind is {info['wind']} kilometres per hour. "
        f"Today's high is {info['high']} and the low is {info['low']}."
    )
    if info["rain_chance"] is not None:
        message += f" Chance of rain is {info['rain_chance']} percent."
    speak(message)


# ---------- News ----------

def fetch_headlines(count):
    """Top headlines as a list of {"title", "source", "link"} dicts."""
    response = _get(NEWS_URL)
    try:
        items = ET.fromstring(response.content).findall("./channel/item")
    except ET.ParseError:
        raise ApiError("I got an answer I couldn't read.") from None
    headlines = []
    for item in items:
        title, _, source = item.findtext("title", "").rpartition(" - ")
        if not title:  # no " - source" part
            title, source = source, ""
        link = item.findtext("link", "")
        if title.strip():
            headlines.append({
                "title": title.strip(),
                "source": source.strip(),
                "link": link if link.startswith("https://") else "",
            })
        if len(headlines) == count:
            break
    return headlines


@command("news", "headlines", priority=True)
@api_skill
def news(text):
    headlines = fetch_headlines(settings.get("news_count"))
    if not headlines:
        speak("I couldn't find any headlines right now.")
        return
    lines = [f"{number}. {item['title']}." for number, item in enumerate(headlines, start=1)]
    speak("Here are the top headlines. " + " ".join(lines))

# ---------- Jokes ----------

@command("joke", priority=True)
@api_skill
def joke(text):
    data = _get_json(JOKE_URL)
    if data.get("error"):
        speak("I couldn't find a joke right now.")
    elif data.get("type") == "twopart":
        speak(data["setup"])
        speak(data["delivery"])
    else:
        speak(data["joke"])


# ---------- Wikipedia ----------

WIKI_FILLER = {
    "search", "look", "up", "lookup", "find", "tell", "me", "about", "what", "does", "do",
    "say", "says", "summary", "on", "for", "from", "of", "the", "please", "in", "a", "an",
}


def _wiki_topic(text):
    words = [w for w in re.sub(r"[?.,!]", " ", text).split() if w.lower() not in ("wikipedia", "wiki")]
    while words and words[0].lower() in WIKI_FILLER:
        words.pop(0)
    while words and words[-1].lower() in WIKI_FILLER:
        words.pop()
    return " ".join(words)


def _first_sentences(extract, count=2, limit=450):
    sentences = re.split(r"(?<=[.!?])\s+", extract.strip())
    summary = " ".join(sentences[:count])
    return summary if len(summary) <= limit else summary[:limit].rsplit(" ", 1)[0] + "..."


@command("wikipedia", "wiki", priority=True)
@api_skill
def wikipedia(text):
    topic = _wiki_topic(text)
    if not topic:
        speak("Which topic should I look up on Wikipedia?")
        return
    found = _get_json(WIKI_SEARCH_URL, {
        "action": "query", "list": "search", "srsearch": topic,
        "srlimit": 1, "format": "json",
    })
    results = found.get("query", {}).get("search", [])
    if not results:
        speak(f"I couldn't find anything on Wikipedia about {topic}.")
        return
    title = results[0]["title"]
    page = _get_json(WIKI_SUMMARY_URL + requests.utils.quote(title.replace(" ", "_"), safe=""))
    extract = page.get("extract")
    if not extract:
        speak(f"I couldn't find a summary for {title}.")
        return
    speak(f"{title}. {_first_sentences(extract)}")