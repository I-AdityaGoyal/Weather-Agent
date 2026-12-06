# Weather Agent

Weather Agent is a Streamlit chat app for questions about current conditions, the next seven days of weather, and Indian heatwave criteria. Groq chooses a skill and writes the answer. Python runs that skill’s tools, including city lookup, forecast lookup, and reading the India Meteorological Department (IMD) heatwave FAQ. The app runs in one Python process.

For the file-by-file guide and a worked example of both Groq calls, see the [code walkthrough](CODE_WALKTHROUGH.md).

## Run locally on Windows

From the repository root, use PowerShell to create the Python 3.12 environment and install the dependencies. The directory name is spelled `Wether Agent`.

```powershell
Set-Location 'Wether Agent'
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
```

Open `.env` and fill in `GROQ_API_KEY`. The optional `GROQ_MODEL` defaults to `openai/gpt-oss-20b`. An override must support function calling. The client reads the file on each Groq request, and process environment variables take precedence. Groq is the only service that requires a key in this app. [Create a Groq key](https://console.groq.com/keys) · [Configuration template](.env.example)

```powershell
.\.venv\Scripts\python.exe -m streamlit run ui.py
```

Open [Weather desk](http://localhost:8501), select a starter question or type your own. Press `Ctrl+C` in the terminal to stop the server.

## Session state and failures

Streamlit keeps conversation history and the active turn in session memory. A turn records its selected skill, the next tool to run, completed evidence, and any final reply. Choosing a city resumes the same turn. **Retry question** retries the failed step using the evidence already collected. For example, a failed final Groq call can be retried without fetching the forecast again. **New conversation** clears the session’s messages and pending turn.

For a missing key or HTTP 401, check the app’s `.env` file and any process-level override. For HTTP 429, wait for the provider’s rate limit to clear, then retry. A live forecast requires access to both Groq and Open-Meteo. Groq receives the question, recent context and the facts used to compose the answer. [Provider error handling](providers.py)

## Extend a skill

To add a skill, implement any new provider request in `providers.py`, then write a tool in `weather_tools.py` that accepts `(args, evidence)`. Put facts for the model in `evidence.facts`, add links for the UI to `evidence.sources`, and return a short action label for the trace. Describe the skill and its arguments in `prompts/skills.py` and list its tools in `weather_agent.py`.

To change the instructions sent to Groq, edit `ROUTING_PROMPT` or `ANSWER_PROMPT`. To change the starter questions, input hint, or location questions, edit the text in prompts/chat.py. [Model prompts](prompts/model.py) · [Chat prompts](prompts/chat.py)
