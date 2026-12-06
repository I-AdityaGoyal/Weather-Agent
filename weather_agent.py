"""Choose a skill, collect its facts, and ask Groq to answer."""
import re

from prompts.model import ANSWER_PROMPT, ROUTING_PROMPT
from prompts.skills import SKILLS
from providers import ServiceError, complete, select_skill
from weather_tools import Evidence, compare_highs, locate, lookup_weather, read_imd

TOOLS = {
    "weather": [locate, lookup_weather],
    "heatwave_forecast": [locate, lookup_weather, read_imd, compare_highs],
    "heatwave_definition": [read_imd],
    "clarify": [],
}


def choose_skill(text, history):
    schemas = [skill.schema(name) for name, skill in SKILLS.items()]
    name, args = select_skill(ROUTING_PROMPT, {"question": text, "conversation": history}, schemas)
    skill = SKILLS.get(name) if isinstance(name, str) else None
    if skill is None or not isinstance(args, dict):
        raise ServiceError("Groq selected an unknown skill or invalid arguments. Please retry.")
    if any(k not in skill.arguments or not isinstance(v, str) for k, v in args.items()):
        raise ServiceError("Groq supplied invalid skill arguments. Please retry.")
    args = {k: v.strip() for k, v in args.items()}
    if "city" in skill.required and not args.get("city"):
        return "clarify", {"missing": "city"}
    if any(not args.get(k) for k in skill.required):
        raise ServiceError("Groq returned an incomplete skill request. Please retry.")
    if args.get("country"):
        if not re.fullmatch("[a-zA-Z]{2}", args["country"]):
            raise ServiceError("The location search needs a two-letter country code. Please retry.")
        args["country"] = args["country"].upper()
    return name, args


def write_reply(text, history, evidence):
    facts = {"question": text, "conversation": history, "limitation": evidence.limitation, **evidence.facts}
    return {"text": complete(ANSWER_PROMPT, facts), "weather": evidence.weather,
            "sources": evidence.sources, "limitation": evidence.limitation}


class Turn:
    def __init__(self, text, history):
        self.text = text
        self.history = history[-8:]
        self.skill = None
        self.args = {}
        self.remaining_tools = []
        self.steps = []
        self.evidence = Evidence()
        self.reply = None

    def select_place(self, place):
        if place not in self.evidence.places or self.evidence.place:
            raise ServiceError("Invalid location selection.")
        self.evidence.place = place

    def advance(self):
        if self.reply is not None:
            return self.reply

        if self.skill is None:
            name, self.args = choose_skill(self.text, self.history)
            self.skill = SKILLS[name]
            self.remaining_tools = TOOLS[name].copy()
            if name == "clarify":
                self.evidence.facts["clarification_needed"] = self.args

        while self.remaining_tools:
            if self.evidence.places and self.evidence.place is None:
                return {"choices": self.evidence.places}
            tool = self.remaining_tools[0]
            action = tool(self.args, self.evidence)
            self.remaining_tools.pop(0)
            if action:
                self.steps.append(action)
            if tool is locate and not self.evidence.places:
                self.evidence.facts["unmatched_location"] = self.args
                self.remaining_tools.clear()
        self.reply = write_reply(self.text, self.history, self.evidence)
        self.reply.update(skill=self.skill.label, steps=self.steps)
        return self.reply
