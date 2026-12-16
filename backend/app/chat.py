"""Chat layer. The LLM can read state and pause/resume; it has no tool that forces water on."""
import json
import os

from .agent import Controller

SYSTEM = """You are the assistant for a smart irrigation controller.
Answer from tool results only and say when you do not know. You are talking to a farmer or pump
operator: use short, plain sentences and say wet, moist or dry instead of sensor numbers.
The soil value is a resistance reading: higher means drier.
Watering decisions are made by fixed safety rules. You can pause or resume automation when the
user asks you to; you cannot force watering."""


def soil_word(value: float, ctl: Controller) -> str:
    s = ctl.store.settings
    if value <= s.wet_below:
        return "wet"
    if value < s.dry_above:
        return "moist"
    return "dry" if value < s.critical_above else "very dry"


def status_text(ctl: Controller) -> str:
    latest = ctl.store.history[-1] if ctl.store.history else None
    if not latest:
        return "No reading from your field yet."
    r = latest["reading"]
    cycles = ctl.store.active()
    if ctl.store.manual_pause:
        pump = "You have stopped the pump."
    elif not cycles:
        pump = "The pump is off and no watering is planned."
    elif cycles[0].status == "running":
        pump = f"Watering now, for {cycles[0].minutes} minutes."
    else:
        pump = f"Next watering: {cycles[0].start:%d %b at %I:%M %p}, for {cycles[0].minutes} minutes."
    problem = latest.get("sensor", {}).get("problem")
    if problem:
        return f"{problem}\nPlease check the soil sensor. The pump stays off until readings look normal again."
    if ctl.store.pump_alert:
        return f"{ctl.store.pump_alert}\nType resume once the pump is fixed."
    rain = "it is raining" if r["rain_flag"] else "no rain"
    return (
        f"Your soil is {soil_word(r['soil_resistance'], ctl)}.\n"
        f"It is {r['temperature_C']:.0f} degrees with {r['humidity_pct']:.0f}% humidity, and {rain}.\n"
        f"{pump}"
    )


def set_pause(ctl: Controller, paused: bool) -> str:
    with ctl.store.lock:
        ctl.store.manual_pause = paused
        if not paused:
            if ctl.store.pump_alert:
                ctl.store.pump_broken = False  # the practice pump counts as mended too
            ctl.store.pump_alert = None  # the operator has looked at the pump
        if paused:
            ctl.store.pause_active("Paused by the operator.")
            ctl.store.save()
            return "The pump is stopped. Nothing will be watered until you type resume."
        ctl.store.save()
        return "Watering is allowed again."


def offline_reply(ctl: Controller, message: str) -> str:
    text = message.lower().strip()
    if text in ("stop", "pause", "stop the pump", "pause irrigation", "stop irrigation"):
        return set_pause(ctl, True)
    if text in ("resume", "allow watering", "resume irrigation"):
        return set_pause(ctl, False)
    return status_text(ctl) + "\n\nType stop to stop the pump, or resume to allow watering."


def llm_reply(ctl: Controller, message: str, history: list[dict]) -> str:
    from langchain.agents import create_agent
    from langchain_anthropic import ChatAnthropic
    from langchain_core.tools import tool

    @tool
    def get_status() -> str:
        """Latest sensor reading, decision and active watering cycles."""
        return status_text(ctl)

    @tool
    def get_recent_decisions(count: int = 10) -> str:
        """The most recent decisions with their readings and reasons."""
        return json.dumps(ctl.store.history[-max(1, min(count, 50)) :])

    @tool
    def get_settings_and_model() -> str:
        """Moisture thresholds and the status of the prediction model."""
        return json.dumps({**ctl.store.snapshot()["settings"], "model": ctl.model.status()})

    @tool
    def pause_irrigation() -> str:
        """Stop all cycles and hold automation. Only when the user asks."""
        return set_pause(ctl, True)

    @tool
    def resume_irrigation() -> str:
        """Resume automation. Only when the user asks."""
        return set_pause(ctl, False)

    llm = ChatAnthropic(
        model=os.getenv("LLM_MODEL") or "claude-opus-5-5",
        max_tokens=4000,
        timeout=60,
        betas=["server-side-fallback-2026-07-01"],
        model_kwargs={"fallbacks": "default"},
    )
    agent = create_agent(
        llm,
        [get_status, get_recent_decisions, get_settings_and_model, pause_irrigation, resume_irrigation],
        system_prompt=SYSTEM,
    )
    messages = [*history[-10:], {"role": "user", "content": message}]
    last = agent.invoke({"messages": messages}, {"recursion_limit": 10})["messages"][-1]
    content = last.content
    if isinstance(content, str):
        return content or "I could not answer that."
    return "".join(b.get("text", "") for b in content if isinstance(b, dict)) or "I could not answer that."


def reply(ctl: Controller, message: str, history: list[dict]) -> dict:
    if not os.getenv("ANTHROPIC_API_KEY"):
        return {"reply": offline_reply(ctl, message), "mode": "offline"}
    try:
        return {"reply": llm_reply(ctl, message, history), "mode": "llm"}
    except Exception as exc:
        fallback = offline_reply(ctl, message)
        return {"reply": f"A detailed answer is not available right now.\n\n{fallback}", "mode": "offline"}
