// Home page: loads the weather and the headlines without slowing the page down.

// Small helper: creates an element with a class and plain text.
function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

async function loadWeather() {
  const box = document.getElementById("weather-body");
  try {
    const response = await fetch("/api/weather");
    const data = await response.json();
    if (!response.ok) {
      box.textContent = data.error || "The weather is not available right now.";
      return;
    }

    const place = data.country ? data.place + ", " + data.country : data.place;
    const details = [
      "Feels like " + data.feels_like + "\u00B0C",
      "Humidity " + data.humidity + "%",
      "Wind " + data.wind + " km/h",
      "High " + data.high + "\u00B0C, low " + data.low + "\u00B0C",
    ];
    if (data.rain_chance !== null) details.push("Chance of rain " + data.rain_chance + "%");

    box.replaceChildren(
      makeElement("div", "weather-place", place),
      makeElement("div", "weather-temp", data.temperature + "\u00B0C"),
      makeElement("div", "weather-sky", data.sky),
      ...details.map((line) => makeElement("div", "weather-line", line))
    );
  } catch (error) {
    box.textContent = "I cannot reach the weather service right now.";
  }
}

async function loadNews() {
  const box = document.getElementById("news-body");
  try {
    const response = await fetch("/api/news");
    const data = await response.json();
    if (!response.ok) {
      box.textContent = data.error || "The news is not available right now.";
      return;
    }
    if (data.headlines.length === 0) {
      box.textContent = "No headlines found right now.";
      return;
    }

    const list = makeElement("ul", "news-list");
    data.headlines.forEach((item) => {
      const row = makeElement("li", "news-item");
      if (item.link) {
        const link = makeElement("a", "", item.title);
        link.href = item.link;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        row.appendChild(link);
      } else {
        row.appendChild(makeElement("span", "", item.title));
      }
      if (item.source) row.appendChild(makeElement("div", "news-source", item.source));
      list.appendChild(row);
    });
    box.replaceChildren(list);
  } catch (error) {
    box.textContent = "I cannot reach the news service right now.";
  }
}

loadWeather();
loadNews();