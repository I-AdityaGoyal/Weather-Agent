"""Tools used by weather skills. Successful results belong to the current turn."""
from dataclasses import dataclass, field

import guidance
import providers


@dataclass
class Evidence:
    places: list[providers.Place] = field(default_factory=list)
    place: providers.Place | None = None
    weather: dict | None = None
    facts: dict = field(default_factory=dict)
    sources: list = field(default_factory=list)
    limitation: str | None = None


def locate(args, evidence):
    evidence.places = providers.geocode(args["city"], args.get("country", ""), args.get("region", ""))
    if len(evidence.places) == 1:
        evidence.place = evidence.places[0]
    return "Searched for matching places"


def lookup_weather(args, evidence):
    weather = providers.forecast(evidence.place)
    evidence.weather = weather
    evidence.facts["forecast"] = {k: v for k, v in weather.items() if k != "url"}
    evidence.sources.append(("Open-Meteo forecast", weather["url"]))
    return "Fetched the Open-Meteo forecast"


def read_imd(args, evidence):
    if evidence.place and evidence.place.code.upper() != "IN":
        evidence.limitation = "The app has official heatwave criteria for India only."
        return None
    pages = guidance.heatwave_guidance()
    evidence.facts["IMD criteria"] = pages
    evidence.sources.extend((f"IMD · page {p['page']} · {p['edition']}", p["source"]) for p in pages)
    return "Retrieved IMD heatwave guidance"


def compare_highs(args, evidence):
    if "IMD criteria" not in evidence.facts:
        return None
    comparisons = []
    for day in evidence.weather["daily"]:
        high = day.get("temperature_2m_max")
        if high is None:
            continue
        band = "below 45°C"
        if high >= 47:
            band = "at or above 47°C"
        elif high >= 45:
            band = "at or above 45°C and below 47°C"
        comparisons.append({"date": day["date"], "forecast_max_c": high, "band": band})
    evidence.facts["plains_absolute_maximum_comparison"] = comparisons
    evidence.limitation = ("This point forecast lacks official station observations, station class and "
                           "local normals. IMD also checks station coverage across consecutive days.")
    return "Checked daily highs against IMD plains thresholds"
