"""Tool descriptions sent to the model when it chooses a skill."""
from dataclasses import dataclass

LOCATION = {
    "city": "City or town for the geocoding search.",
    "country": "Optional ISO two-letter country code, if known.",
    "region": "Optional full state or province name in English, if supplied.",
}


@dataclass(frozen=True)
class Skill:
    label: str
    description: str
    arguments: dict[str, str]
    required: tuple[str, ...]

    def schema(self, name):
        return {"type": "function", "function": {
            "name": name, "description": self.description,
            "parameters": {"type": "object", "additionalProperties": False,
                           "properties": {k: {"type": "string", "description": v}
                                          for k, v in self.arguments.items()},
                           "required": list(self.required)},
        }}


SKILLS = {
    "weather": Skill("Weather forecast", "Look up current conditions or a forecast for one place.",
                     LOCATION, ("city",)),
    "heatwave_forecast": Skill("Heatwave assessment", "Assess a local forecast for heatwave conditions.",
                               LOCATION, ("city",)),
    "heatwave_definition": Skill("IMD guidance", "Explain the official Indian heatwave criteria.",
                                 {}, ()),
    "clarify": Skill("Clarification", "Ask for missing details or clarify a request outside the available skills.",
                     {"question": "The short clarification to show the user."}, ("question",)),
}
