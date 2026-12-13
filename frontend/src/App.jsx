import { useCallback, useEffect, useState } from "react";
import { api } from "./api.js";
import Chat from "./Chat.jsx";
import Dashboard from "./Dashboard.jsx";
import DropMark from "./DropMark.jsx";
import Footer from "./Footer.jsx";
import Landing from "./Landing.jsx";
import Loader from "./Loader.jsx";
import { L, setLanguage } from "./lang.js";
import { NAME } from "./Logo.jsx";

const PAGES = { "#/dashboard": "Dashboard", "#/chat": "Ask" };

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
    <a href={hash} aria-current={route === hash ? "page" : undefined}>{hash === "#/dashboard" ? L(PAGES[hash], "डैशबोर्ड") : L(PAGES[hash], "पूछें")}</a>
  );
  return (
    <header className={route === "#/" ? "over" : ""}>
      <nav>{link("#/dashboard")}</nav>
      {route === "#/" ? <span /> : <a href="#/" className="home" title="Back to the first page"><DropMark />{NAME}</a>}
      <nav>{link("#/chat")}</nav>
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
  const [lang, setLang] = useState(() => localStorage.getItem("lang") ?? "en");
  useEffect(() => localStorage.setItem("lang", lang), [lang]);
  // only the dashboard is in both languages; set before anything below draws its words
  setLanguage(route === "#/dashboard" ? lang : "en");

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
        {!state ? <p className="muted">{L("Connecting to the controller.", "कंट्रोलर से जुड़ रहा है।")}</p>
          : route === "#/dashboard" ? <Dashboard state={state} run={run} onLanguage={setLang} />
          : <Chat messages={messages} setMessages={setMessages} llm={state.llm} refresh={refresh} />}
      </main>
      {route === "#/dashboard" && <Footer video />}
    </>
  );
}
