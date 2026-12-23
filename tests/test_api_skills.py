"""Tests for weather, news, jokes and Wikipedia. The internet is replaced by fake answers."""
import pytest
import requests

from jarvis import api_skills, settings

GEO_JAIPUR = {"results": [{"name": "Jaipur", "country": "India", "latitude": 26.9, "longitude": 75.8}]}
FORECAST = {
    "current": {"temperature_2m": 19.4, "relative_humidity_2m": 64, "apparent_temperature": 17.2,
                "weather_code": 1, "wind_speed_10m": 8.3},
    "daily": {"temperature_2m_max": [24.1], "temperature_2m_min": [11.6], "precipitation_probability_max": [10]},
}


def rss(*titles):
    items = "".join(f"<item><title>{t}</title><link>https://example.com/{i}</link></item>" for i, t in enumerate(titles))
    return f"<rss><channel>{items}</channel></rss>".encode()


class FakeResponse:
    def __init__(self, data=None, content=b"", status=200, bad_json=False):
        self.data, self.content, self.status_code, self.bad_json = data, content, status, bad_json

    def raise_for_status(self):
        if self.status_code >= 400:
            error = requests.exceptions.HTTPError()
            error.response = self
            raise error

    def json(self):
        if self.bad_json:
            raise ValueError("not json")
        return self.data


class FakeWeb:
    """Answers web requests from a table: URL part -> response (or an exception to raise)."""

    def __init__(self):
        self.routes = {}
        self.calls = []

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append({"url": url, "params": params, "headers": headers, "timeout": timeout})
        for part, answer in self.routes.items():
            if part in url:
                if isinstance(answer, Exception):
                    raise answer
                return answer
        raise AssertionError(f"Unexpected web request: {url}")


@pytest.fixture
def web(monkeypatch):
    fake = FakeWeb()
    monkeypatch.setattr(api_skills.requests, "get", fake.get)
    return fake


@pytest.fixture
def weather_web(web):
    web.routes["geocoding"] = FakeResponse(GEO_JAIPUR)
    web.routes["open-meteo.com/v1/forecast"] = FakeResponse(FORECAST)
    return web


# ---------- Finding the city in a sentence ----------

@pytest.mark.parametrize("text, city", [
    ("what is the weather", "Ranchi"),                      # no city: the default one
    ("weather in New Delhi today", "New Delhi"),
    ("what's the weather like in Jaipur?", "Jaipur"),
    ("weather for tomorrow", "Ranchi"),                     # "tomorrow" is not a city
    ("temperature at San Francisco right now", "San Francisco"),
    ("weather in Navi Mumbai", "Navi Mumbai"),
])
def test_city_from_the_sentence(text, city):
    settings.set_value("default_city", "Ranchi")
    assert api_skills._city_from(text) == city


# ---------- Safe web calls ----------

def test_every_request_has_a_timeout_and_a_user_agent(web):
    web.routes["example"] = FakeResponse({"ok": True})
    api_skills._get_json("https://example.com/x")
    assert web.calls[0]["timeout"] == api_skills.TIMEOUT
    assert "PyJarvis" in web.calls[0]["headers"]["User-Agent"]


@pytest.mark.parametrize("problem, message", [
    (requests.exceptions.ConnectionError(), "I can't reach the internet right now."),
    (requests.exceptions.Timeout(), "That service took too long to answer."),
    (requests.exceptions.ConnectTimeout(), "I can't reach the internet right now."),
    (requests.exceptions.RequestException(), "Something went wrong while contacting the service."),
])
def test_network_problems_become_spoken_messages(web, problem, message):
    web.routes["example"] = problem
    with pytest.raises(api_skills.ApiError, match=message):
        api_skills._get("https://example.com/x")


def test_server_errors_include_the_code(web):
    web.routes["example"] = FakeResponse(status=503)
    with pytest.raises(api_skills.ApiError, match="code 503"):
        api_skills._get("https://example.com/x")


def test_unreadable_answers_become_spoken_messages(web):
    web.routes["example"] = FakeResponse(bad_json=True)
    with pytest.raises(api_skills.ApiError, match="couldn't read"):
        api_skills._get_json("https://example.com/x")


# ---------- Weather ----------

def test_fetch_weather_returns_clean_numbers(weather_web):
    info = api_skills.fetch_weather("Jaipur")
    assert info == {
        "place": "Jaipur", "country": "India", "temperature": 19, "feels_like": 17, "humidity": 64,
        "wind": 8, "sky": "mostly clear", "high": 24, "low": 12, "rain_chance": 10,
    }


def test_fetch_weather_asks_for_the_right_place(weather_web):
    api_skills.fetch_weather("Jaipur")
    geocoding, forecast = weather_web.calls
    assert geocoding["params"]["name"] == "Jaipur"
    assert forecast["params"]["latitude"] == 26.9 and forecast["params"]["longitude"] == 75.8
    assert forecast["params"]["timezone"] == "auto"


def test_unknown_city_gives_none(web):
    web.routes["geocoding"] = FakeResponse({})
    assert api_skills.fetch_weather("Nowhereville") is None


def test_missing_rain_chance_is_none(weather_web):
    weather_web.routes["open-meteo.com/v1/forecast"] = FakeResponse(
        {"current": FORECAST["current"], "daily": {"temperature_2m_max": [24], "temperature_2m_min": [12]}})
    assert api_skills.fetch_weather("Jaipur")["rain_chance"] is None


def test_unknown_weather_code_has_a_fallback_description(weather_web):
    current = dict(FORECAST["current"], weather_code=12345)
    weather_web.routes["open-meteo.com/v1/forecast"] = FakeResponse({"current": current, "daily": FORECAST["daily"]})
    assert api_skills.fetch_weather("Jaipur")["sky"] == "unclear skies"


def test_weather_skill_speaks_the_report(ask, weather_web):
    matched, replies = ask("weather in Jaipur")
    assert matched
    assert replies == [
        "Right now in Jaipur, India it is 19 degrees Celsius, mostly clear. "
        "It feels like 17, humidity is 64 percent, and the wind is 8 kilometres per hour. "
        "Today's high is 24 and the low is 12. Chance of rain is 10 percent."
    ]


def test_weather_skill_with_unknown_city(ask, web):
    web.routes["geocoding"] = FakeResponse({})
    assert ask("weather in Nowhereville")[1] == ["I couldn't find a place called Nowhereville."]


@pytest.mark.parametrize("problem, message", [
    (requests.exceptions.ConnectionError(), "I can't reach the internet right now."),
    (requests.exceptions.Timeout(), "That service took too long to answer."),
])
def test_weather_skill_when_the_internet_fails(ask, web, problem, message):
    web.routes["geocoding"] = problem
    assert ask("what is the weather")[1] == [message]


# ---------- News ----------

def test_fetch_headlines_splits_title_and_source(web):
    web.routes["news.google"] = FakeResponse(content=rss("Big thing happens - The Hindu", "Markets rise - Mint"))
    headlines = api_skills.fetch_headlines(5)
    assert headlines[0] == {"title": "Big thing happens", "source": "The Hindu", "link": "https://example.com/0"}
    assert headlines[1]["source"] == "Mint"


def test_headline_titles_can_contain_dashes(web):
    web.routes["news.google"] = FakeResponse(content=rss("Rain - heavy rain - warning - NDTV"))
    headline = api_skills.fetch_headlines(5)[0]
    assert headline["title"] == "Rain - heavy rain - warning"
    assert headline["source"] == "NDTV"


def test_headline_without_a_source(web):
    web.routes["news.google"] = FakeResponse(content=rss("Just a title"))
    assert api_skills.fetch_headlines(5)[0]["title"] == "Just a title"
    assert api_skills.fetch_headlines(5)[0]["source"] == ""


def test_only_the_requested_number_of_headlines(web):
    web.routes["news.google"] = FakeResponse(content=rss(*[f"Story {i} - Src" for i in range(9)]))
    assert len(api_skills.fetch_headlines(3)) == 3


def test_links_that_are_not_https_are_dropped(web):
    feed = b"<rss><channel><item><title>T - S</title><link>http://insecure.example</link></item></channel></rss>"
    web.routes["news.google"] = FakeResponse(content=feed)
    assert api_skills.fetch_headlines(5)[0]["link"] == ""


def test_broken_news_feed(web):
    web.routes["news.google"] = FakeResponse(content=b"<rss><channel>")
    with pytest.raises(api_skills.ApiError, match="couldn't read"):
        api_skills.fetch_headlines(5)


def test_news_skill_reads_the_number_of_headlines_in_settings(ask, web):
    web.routes["news.google"] = FakeResponse(content=rss(*[f"Story {i} - Src" for i in range(9)]))
    settings.set_value("news_count", 2)
    assert ask("tell me the news")[1] == ["Here are the top headlines. 1. Story 0. 2. Story 1."]


def test_news_skill_with_an_empty_feed(ask, web):
    web.routes["news.google"] = FakeResponse(content=rss())
    assert ask("any news")[1] == ["I couldn't find any headlines right now."]


# ---------- Jokes ----------

def test_two_part_joke_is_told_in_two_messages(ask, web):
    web.routes["jokeapi"] = FakeResponse({"error": False, "type": "twopart", "setup": "Why?", "delivery": "Because."})
    assert ask("tell me a joke")[1] == ["Why?", "Because."]


def test_one_line_joke(ask, web):
    web.routes["jokeapi"] = FakeResponse({"error": False, "type": "single", "joke": "A short one."})
    assert ask("tell me a joke")[1] == ["A short one."]


def test_joke_service_reporting_an_error(ask, web):
    web.routes["jokeapi"] = FakeResponse({"error": True})
    assert ask("tell me a joke")[1] == ["I couldn't find a joke right now."]


def test_jokes_are_filtered_for_safety(ask, web):
    web.routes["jokeapi"] = FakeResponse({"error": False, "type": "single", "joke": "x"})
    ask("tell me a joke")
    url = web.calls[0]["url"]
    assert "blacklistFlags=nsfw,religious,political,racist,sexist,explicit" in url
    assert "safe-mode" in url


# ---------- Wikipedia ----------

@pytest.mark.parametrize("text, topic", [
    ("wikipedia Albert Einstein", "Albert Einstein"),
    ("search wikipedia for Albert Einstein please", "Albert Einstein"),
    ("what does wikipedia say about black holes", "black holes"),
    ("tell me about Lord of the Rings from wikipedia", "Lord of the Rings"),
    ("wikipedia", ""),
    ("look up the Beatles on wiki", "Beatles"),
])
def test_topic_from_the_sentence(text, topic):
    assert api_skills._wiki_topic(text) == topic


def test_first_sentences_keeps_two():
    text = "One is here. Two is here. Three is here."
    assert api_skills._first_sentences(text) == "One is here. Two is here."


def test_first_sentences_cuts_very_long_text():
    result = api_skills._first_sentences("word " * 200 + ".", count=1, limit=50)
    assert len(result) <= 54 and result.endswith("...")


def test_wikipedia_skill_looks_up_and_summarises(ask, web):
    web.routes["w/api.php"] = FakeResponse({"query": {"search": [{"title": "Albert Einstein"}]}})
    web.routes["rest_v1"] = FakeResponse({"extract": "Einstein was a physicist. He made relativity. He won a prize."})
    matched, replies = ask("wikipedia Albert Einstein")
    assert matched
    assert replies == ["Albert Einstein. Einstein was a physicist. He made relativity."]
    assert web.calls[0]["params"]["srsearch"] == "Albert Einstein"
    assert web.calls[1]["url"].endswith("/Albert_Einstein")


def test_wikipedia_titles_are_made_safe_for_the_web_address(ask, web):
    web.routes["w/api.php"] = FakeResponse({"query": {"search": [{"title": "Python (programming language)"}]}})
    web.routes["rest_v1"] = FakeResponse({"extract": "A language."})
    ask("wikipedia python")
    assert web.calls[1]["url"].endswith("/Python_%28programming_language%29")


def test_wikipedia_with_no_results(ask, web):
    web.routes["w/api.php"] = FakeResponse({"query": {"search": []}})
    assert ask("wikipedia zzzz qqqq")[1] == ["I couldn't find anything on Wikipedia about zzzz qqqq."]


def test_wikipedia_page_without_a_summary(ask, web):
    web.routes["w/api.php"] = FakeResponse({"query": {"search": [{"title": "Odd Page"}]}})
    web.routes["rest_v1"] = FakeResponse({})
    assert ask("wikipedia odd page")[1] == ["I couldn't find a summary for Odd Page."]


def test_wikipedia_without_a_topic_asks_for_one(ask, web):
    assert ask("wikipedia")[1] == ["Which topic should I look up on Wikipedia?"]
    assert web.calls == []


def test_wikipedia_when_offline(ask, web):
    web.routes["w/api.php"] = requests.exceptions.ConnectionError()
    assert ask("wikipedia python")[1] == ["I can't reach the internet right now."]
