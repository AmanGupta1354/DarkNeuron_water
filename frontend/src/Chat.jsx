import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import PointField from "./PointField.jsx";

export default function Chat({ messages, setMessages, llm, refresh }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef(null);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [messages]);

  const send = async (message) => {
    if (!message.trim() || busy) return;
    setBusy(true);
    setText("");
    const history = messages.map(({ role, content }) => ({ role, content }));
    setMessages((m) => [...m, { role: "user", content: message }]);
    try {
      const { reply } = await api("/chat", "POST", { message, history });
      setMessages((m) => [...m, { role: "assistant", content: reply }]);
      await refresh();
    } catch (e) {
      setMessages((m) => [...m, { role: "assistant", content: e.message }]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="chat">
      <PointField />
      <h1>Ask about your field</h1>
      {!llm && <p className="muted">Check your field, stop the pump or allow watering.</p>}
      <div className="messages">
        {messages.length === 0 && <p className="muted">Type status, stop or resume.</p>}
        {messages.map((m, i) => <p key={i} className={m.role}>{m.content}</p>)}
        {busy && <p className="muted">Working on it.</p>}
        <div ref={end} />
      </div>
      <form onSubmit={(e) => { e.preventDefault(); send(text); }} className="ask">
        <input value={text} maxLength={2000} placeholder={llm ? "Is my field dry?" : "status"} onChange={(e) => setText(e.target.value)} />
        <button className="button solid" disabled={busy}>Send</button>
      </form>
    </section>
  );
}
