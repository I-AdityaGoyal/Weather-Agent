# How the weather agent answers one question

Start with [ui.py](ui.py) to see where a question enters the app. Then open [weather_agent.py](weather_agent.py) and read `Turn.advance()`. That method ties the whole request together. A **turn** is one question and the work needed to answer it. A **skill** is a choice Groq can make, such as `weather`. A **tool** is a Python function that does part of the work, such as finding a city's coordinates.

## Follow “Will it rain in Pune tomorrow?”

This example uses the sample data from the automated test. Its local date is June 1, 2026.

| Step | Code to follow | What passes to the next step |
| --- | --- | --- |
| 1. Read the question | `ui.py → submit()` | Streamlit saves the user's message and creates a turn with the question and recent conversation. It runs the page again and calls `Turn.advance()` on the saved turn. |
| 2. Ask Groq what to do | `choose_skill() → select_skill()` | Groq sees the question, conversation and available skills. It chooses `weather` and gives Python the arguments `{"city": "Pune", "country": "IN"}`. Python validates them. |
| 3. Find Pune | `Turn.advance() → locate() → geocode()` | The agent looks up `weather` in its `TOOLS` list and runs the first tool. Open-Meteo returns Pune, Maharashtra, India at 18.52, 73.86. The turn saves that place. |
| 4. Get its forecast | `lookup_weather() → forecast()` | The second tool sends those coordinates to Open-Meteo. The result includes local dates and a maximum rain probability of 0% for June 2. The turn saves the forecast and its source link. |
| 5. Ask Groq to write the answer | `write_reply() → complete()` | Groq receives the original question, recent conversation and forecast facts. An example reply is “Pune has a 0% forecast chance of precipitation tomorrow, 2 June.” |
| 6. Display the result | `ui.py → show_reply()` | Streamlit stores the assistant message and shows its text. The user can expand the forecast table or inspect the source link. |

If the place search returns several matches, step 3 pauses for the user to pick one. The same turn then continues at step 4. If the search returns zero matches, the agent skips the forecast and sends that result to Groq to ask for a clearer location.

## Files and functions

### [ui.py](ui.py) handles the screen

| Function | Responsibility |
| --- | --- |
| `submit(text)` | Collect the previous messages, save the new question and start its turn. |
| `recent_history()` | Get up to eight previous messages. Include the selected place from a weather reply so a follow-up like “And tomorrow?” has context. |
| `show_reply(reply)` | Display the message text and any attached weather measurements, daily table, sources and tool history. |

The code below these functions draws the chat input and buttons. Streamlit runs this file again after an interaction. Session state holds the messages and active turn between those runs.

### [weather_agent.py](weather_agent.py) runs one question

| Function or method | Responsibility |
| --- | --- |
| `Turn.__init__(text, history)` | Store the question and history. Start with empty tool results and no final answer. |
| `Turn.advance()` | Choose a skill once, run its remaining tools in order, and request the final reply. It remembers completed tools so a retry can continue where it stopped. |
| `choose_skill(text, history)` | Ask Groq to choose a skill. Check the returned name and arguments before using them. |
| `Turn.select_place(place)` | Save the user's selection from the places offered by the geocoder. |
| `write_reply(text, history, evidence)` | Give Groq the gathered facts and question. Return its answer with the weather data and sources for the screen. |

At the top of the file, `TOOLS` shows exactly what each choice runs. For example, `weather` runs `locate` then `lookup_weather`. A heatwave definition runs only `read_imd`. A clarification needs no external lookup.

### [weather_tools.py](weather_tools.py) collects facts for the answer

`Evidence` holds the selected place, forecast, facts, sources and limitations for the current turn. Each tool receives the skill arguments and this same object.

| Function | Responsibility |
| --- | --- |
| `locate()` | Search for matching places. Select the place immediately if there is exactly one match. |
| `lookup_weather()` | Fetch the selected place's forecast. Save the values for Groq and the source URL for the user. |
| `read_imd()` | Load the India Meteorological Department's heatwave guidance and its page references. For a place outside India, record the coverage limit. |
| `compare_highs()` | When Indian guidance is available, group forecast highs against the 45°C and 47°C thresholds and record the limits of that comparison. |

### [providers.py](providers.py) calls Groq and Open-Meteo

| Function or property | Responsibility |
| --- | --- |
| `select_skill()` | Make the first Groq request and extract the chosen function name and arguments. The agent's `choose_skill()` checks whether it can run that choice. |
| `complete()` | Make the final Groq request and extract the answer text. |
| `_message()` | Build the request shared by both Groq calls using the configured API key, model, instructions and input data. |
| `geocode()` | Search Open-Meteo by city name, apply country and region filters when supplied, and return matching `Place` objects. |
| `Place.label` | Join the city, region and country into a readable location name. |
| `forecast()` | Fetch current conditions and seven days of forecasts by coordinates. Organize daily values by local date. |
| `read_json()` | Send an HTTP request and read the JSON response. Report connection or response errors through `ServiceError`, which the UI can display. |

### [guidance.py](guidance.py) reads the heatwave reference

| Function | Responsibility |
| --- | --- |
| `_pdf_pages()` | Download the IMD FAQ and extract text from its first two pages. Cache the result for reuse that day. |
| `heatwave_guidance()` | Return the page text with source links. If the PDF cannot be read, use the saved summary and label it accordingly. |

### The prompts directory holds the wording

| File | What to edit here |
| --- | --- |
| [prompts/model.py](prompts/model.py) | `ROUTING_PROMPT` tells Groq how to choose a skill. `ANSWER_PROMPT` tells it how to use the facts to write the final answer. Both are plain text constants. |
| [prompts/skills.py](prompts/skills.py) | `SKILLS` describes the available choices and their arguments. `Skill.schema(name)` converts one description into the function format Groq expects. |
| [prompts/chat.py](prompts/chat.py) | Starter questions, location-choice prompt, input hint and screen labels. These are plain values you can edit directly. |

### Setup and tests

[README.md](README.md) has the startup commands. [requirements.txt](requirements.txt) lists the packages to install. [.env.example](.env.example) shows the configuration names for the local API key and model.

To see the Pune example run with fixed inputs, open [tests/test_weather.py](tests/test_weather.py) and read `test_chat_to_coordinates_to_forecast_and_answer()`. Its local `api()` function supplies sample responses for each service. The test checks the city search, coordinates, forecast values, displayed answer and order of calls.
