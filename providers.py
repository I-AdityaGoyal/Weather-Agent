"""HTTP clients for model inference, place search and weather evidence."""
import json
import math
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from dotenv import dotenv_values
GEOCODER = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"


class ServiceError(Exception):
    """A recoverable problem that can be explained in the UI."""


def read_json(url, service, *, body=None, key=None):
    headers = {"Accept": "application/json", "User-Agent": "WeatherAgent/1.0"}
    data = None
    if body is not None:
        headers.update({"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        data = json.dumps(body).encode()
    try:
        with urlopen(Request(url, data=data, headers=headers), timeout=45) as response:
            result = json.load(response)
    except HTTPError as exc:
        detail = {
            400: "Check the request and configured model.",
            401: "Check the API key in .env.",
            402: "Check the account's billing settings.",
            403: "Check account permissions and model access.",
            429: "The service limit was reached. Try again later.",
        }.get(exc.code, "Try again later.")
        raise ServiceError(f"{service} returned HTTP {exc.code}. {detail}") from exc
    except (URLError, OSError, ValueError) as exc:
        raise ServiceError(f"Could not read a response from {service}. Check connectivity and retry.") from exc
    if not isinstance(result, dict):
        raise ServiceError(f"{service} returned an unexpected response.")
    return result


def _message(instructions, evidence, *, schemas=None):
    settings = {**dotenv_values(Path(__file__).with_name(".env")), **os.environ}
    key = (settings.get("GROQ_API_KEY") or "").strip()
    if not key:
        raise ServiceError("Add GROQ_API_KEY to Wether Agent/.env, save it, then retry the question.")

    body = {
        "model": settings.get("GROQ_MODEL") or "openai/gpt-oss-20b",
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": json.dumps(evidence, ensure_ascii=False)},
        ],
    }
    if schemas:
        body.update(tools=schemas, tool_choice="required")
    result = read_json(GROQ_BASE_URL + "/chat/completions", "Groq", body=body, key=key)
    try:
        message = result["choices"][0]["message"]
        if isinstance(message, dict):
            return message
    except (KeyError, IndexError, TypeError):
        pass
    raise ServiceError("Groq returned an invalid message.")


def select_skill(instructions, evidence, schemas):
    message = _message(instructions, evidence, schemas=schemas)
    try:
        call, = message["tool_calls"]
        function = call["function"]
        return function["name"], json.loads(function["arguments"])
    except (KeyError, ValueError, TypeError) as exc:
        raise ServiceError("Groq returned an invalid tool request.") from exc


def complete(instructions, evidence):
    content = _message(instructions, evidence).get("content")
    if not isinstance(content, str) or not content.strip():
        raise ServiceError("Groq returned an empty answer.")
    return content.strip()


@dataclass(frozen=True)
class Place:
    name: str
    region: str
    country: str
    code: str
    lat: float
    lon: float

    @property
    def label(self):
        return ", ".join(dict.fromkeys(x for x in (self.name, self.region, self.country) if x))


def geocode(city, country="", region=""):
    query = {"name": city, "count": 15, "language": "en", "format": "json"}
    if country:
        query["countryCode"] = country
    rows = read_json(GEOCODER + "?" + urlencode(query), "Open-Meteo geocoding").get("results", [])
    places = []
    for row in rows or []:
        try:
            place = Place(row["name"], row.get("admin1", ""), row.get("country", ""),
                          row.get("country_code", ""), float(row["latitude"]), float(row["longitude"]))
        except (KeyError, TypeError, ValueError):
            continue
        if not (-90 <= place.lat <= 90 and -180 <= place.lon <= 180):
            continue
        if country and place.code.upper() != country.upper():
            continue
        if region and region.casefold() != place.region.casefold():
            continue
        if place not in places:
            places.append(place)
    exact = [p for p in places if p.name.casefold() == city.casefold()]
    return (exact or places)[:8]


CURRENT = "temperature_2m,apparent_temperature,relative_humidity_2m,precipitation,wind_speed_10m,weather_code"
DAILY = "temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum,wind_speed_10m_max,weather_code"


def forecast(place):
    query = urlencode({"latitude": place.lat, "longitude": place.lon, "timezone": "auto",
                       "current": CURRENT, "daily": DAILY, "forecast_days": 7})
    url = FORECAST + "?" + query
    data = read_json(url, "Open-Meteo weather")
    daily = data.get("daily") or {}
    days = []
    for index, day in enumerate(daily.get("time") or []):
        row = {"date": day}
        for field in DAILY.split(","):
            values = daily.get(field) or []
            if index < len(values) and isinstance(values[index], (int, float)) and math.isfinite(values[index]):
                row[field] = values[index]
        days.append(row)
    current = data.get("current") or {}
    if not any(len(day) > 1 for day in days) and not any(current.get(k) is not None for k in CURRENT.split(",")):
        raise ServiceError("Open-Meteo returned no usable weather values for this location.")
    return {"place": place.label, "latitude": place.lat, "longitude": place.lon,
            "timezone": data.get("timezone"), "current": current, "daily": days,
            "current_units": data.get("current_units", {}), "daily_units": data.get("daily_units", {}),
            "url": url}
