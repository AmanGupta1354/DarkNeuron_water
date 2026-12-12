import { useCallback, useEffect, useState } from "react";
import { api } from "./api.js";
import Chat from "./Chat.jsx";
import Dashboard from "./Dashboard.jsx";
import Insights from "./Insights.jsx";
import Landing from "./Landing.jsx";
import Loader from "./Loader.jsx";
import { NAME } from "./Logo.jsx";

const PAGES = { "#/dashboard": "Dashboard", "#/chat": "Ask", "#/data": "Data and model" };

function useRoute() {
  const [route, setRoute] = useState(window.location.hash);
  useEffect(() => {
    const change = () => {
      setRoute(window.location.hash);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  return PAGES[route] ? route : "#/";
}

function Header({ route }) {
  const link = (hash) => (
    <a href={hash} aria-current={route === hash ? "page" : undefined}>{PAGES[hash]}</a>
  );
  return (
    <header className={route === "#/" ? "over" : ""}>
      <nav>{link("#/dashboard")}{link("#/chat")}</nav>
      {route === "#/" ? <span /> : <a href="#/" className="home">{NAME}</a>}
      <nav>{link("#/data")}</nav>
    </header>
  );
}

export default function App() {
  const [loading, setLoading] = useState(true);
  const loaded = useCallback(() => setLoading(false), []);
  const route = useRoute();
  const [state, setState] = useState(null);
  const [messages, setMessages] = useState([]);
  const [error, setError] = useState("");

  const run = useCallback(async (call) => {
    try {
      setState(await call());
      setError("");
      return true;
    } catch (e) {
      setError(e.message);
      return false;
    }
  }, []);
  const refresh = useCallback(() => run(() => api("/state")), [run]);
  useEffect(() => {
    if (route !== "#/") refresh();
  }, [refresh, route]);

  if (loading) return <Loader onDone={loaded} />;
  if (route === "#/") return <><Header route={route} /><Landing /></>;
  return (
    <>
      <Header route={route} />
      <main>
        {error && <p className="error" role="alert">{error} <button className="button" onClick={refresh}>Try again</button></p>}
        {!state ? <p className="muted">Connecting to the controller.</p>
          : route === "#/dashboard" ? <Dashboard state={state} run={run} />
          : route === "#/chat" ? <Chat messages={messages} setMessages={setMessages} llm={state.llm} refresh={refresh} />
          : <Insights model={state.model} forecaster={state.forecaster} database={state.database} settings={state.settings} run={run} />}
      </main>
    </>
  );
}
