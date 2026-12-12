"""Chat layer. The LLM can read state and pause/resume; it has no tool that forces water on."""
import json
import os

from .agent import Controller

SYSTEM = """You are the assistant for a smart irrigation controller.
Answer from tool results only and say when you do not know. Keep answers short and plain.
The soil value is a resistance reading: higher means drier.
Watering decisions are made by fixed safety rules. You can pause or resume automation when the
user asks you to; you cannot force watering."""


def status_text(ctl: Controller) -> str:
    latest = ctl.store.history[-1] if ctl.store.history else None
    if not latest:
        return "No sensor reading yet."
    r = latest["reading"]
    queue = "; ".join(f"#{c.id} {c.status} {c.start:%d %b %H:%M} for {c.minutes} min" for c in ctl.store.active())
    return (
        f"Latest reading: resistance {r['soil_resistance']:.0f}, {r['temperature_C']:.1f} C, "
        f"{r['humidity_pct']:.0f}% humidity, rain {'yes' if r['rain_flag'] else 'no'}.\n"
        f"Decision: {latest['action']}. {latest['reason']}\n"
        f"Active cycles: {queue or 'none'}."
    )


def set_pause(ctl: Controller, paused: bool) -> str:
    with ctl.store.lock:
        ctl.store.manual_pause = paused
        if paused:
            n = ctl.store.pause_active("Paused by the operator.")
            ctl.store.save()
            return f"Automation paused; {n} cycle(s) stopped."
        ctl.store.save()
        return "Automation resumed. The next reading will be evaluated normally."


def offline_reply(ctl: Controller, message: str) -> str:
    text = message.lower().strip()
    if text in ("pause", "pause irrigation", "stop irrigation"):
        return set_pause(ctl, True)
    if text in ("resume", "resume irrigation"):
        return set_pause(ctl, False)
    return status_text(ctl) + "\n\nType pause to hold the pump, or resume to release it."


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
