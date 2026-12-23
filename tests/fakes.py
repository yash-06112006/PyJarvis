"""Pretend web services, shared by the tests."""
import requests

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
