import streamlit as st

from weather_agent import Turn
from prompts import chat
from providers import ServiceError

st.set_page_config(page_title=chat.TITLE, page_icon="🌤️", layout="centered")


def show_reply(reply):
    st.write(reply["text"])
    weather = reply.get("weather")
    if weather:
        st.caption(f"{weather['place']}  ·  {weather['latitude']:.3f}°, {weather['longitude']:.3f}°"
                   f"  ·  {weather['timezone'] or chat.LOCAL_TIME}")
        with st.expander(chat.DATA):
            current = weather["current"]
            if current.get("time"):
                st.caption(f"Current conditions at {current['time'].replace('T', ' ')} local time")
                columns = st.columns(3)
                for col, (field, label) in zip(columns, [
                    ("temperature_2m", chat.TEMPERATURE), ("relative_humidity_2m", chat.HUMIDITY),
                    ("wind_speed_10m", chat.WIND),
                ]):
                    value = current.get(field)
                    unit = weather["current_units"].get(field, "")
                    col.metric(label, "—" if value is None else f"{value} {unit}")
            if weather["daily"]:
                st.table([{chat.DATE: day["date"], chat.HIGH: day.get("temperature_2m_max"),
                           chat.LOW: day.get("temperature_2m_min"),
                           chat.RAIN: day.get("precipitation_probability_max")}
                          for day in weather["daily"]])
    for label, url in reply.get("sources", []):
        st.caption(f"[{label}]({url})")
    if reply.get("steps"):
        with st.expander(chat.TOOLS):
            st.write(reply["skill"])
            for step in reply["steps"]:
                st.caption(step)


def recent_history():
    history = []
    for message in st.session_state.messages[-8:]:
        content = message["text"]
        if message.get("weather"):
            content = {"text": content[:1600], "place": message["weather"]["place"]}
        history.append({"role": message["role"], "content": content})
    return history


def submit(text):
    history = recent_history()
    st.session_state.messages.append({"role": "user", "text": text})
    st.session_state.job = {"turn": Turn(text, history)}
    st.rerun()


if "messages" not in st.session_state:
    st.session_state.messages = []
st.title(chat.TITLE)
st.caption(chat.SUBTITLE)

if st.session_state.messages:
    if st.button(chat.RESET):
        st.session_state.messages = []
        st.session_state.pop("job", None)
        st.rerun()
else:
    st.subheader(chat.WELCOME_QUESTION)
    questions = chat.STARTER_QUESTIONS
    for start in range(0, len(questions), 2):
        for column, question in zip(st.columns(2), questions[start:start + 2]):
            if column.button(question, use_container_width=True):
                submit(question)

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        show_reply(message)

job = st.session_state.get("job")
if job:
    try:
        if "error" in job:
            st.error(job["error"])
            if st.button(chat.RETRY):
                del job["error"]
                st.rerun()
        elif "choices" in job:
            with st.chat_message("assistant"):
                st.write(chat.LOCATION_CHOICE_QUESTION)
                for i, place in enumerate(job["choices"]):
                    if st.button(f"{place.label} · {place.lat:.3f}°, {place.lon:.3f}°", key=f"place_{i}"):
                        job["turn"].select_place(place)
                        del job["choices"]
                        st.rerun()
        else:
            with st.spinner(chat.LOADING):
                reply = job["turn"].advance()
            if "choices" in reply:
                job["choices"] = reply["choices"]
            else:
                st.session_state.messages.append({"role": "assistant", **reply})
                del st.session_state.job
            st.rerun()
    except ServiceError as exc:
        job["error"] = str(exc)
        st.rerun()

question = st.chat_input(chat.INPUT_HINT, max_chars=1200,
                         disabled=bool(st.session_state.get("job")))
if question and question.strip():
    submit(question.strip())
