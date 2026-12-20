"use client";
import { useEffect, useState, useRef } from "react";
import { BookOpen } from "lucide-react";
import Home, { Brand } from "../components/Home";
import Capture from "../components/Capture";
import RecipePage from "../components/RecipePage";
import Library from "../components/Library";
import { api, Config } from "../lib/api";

export default function App() {
  const [route, setRoute] = useState("home"),
    [config, setConfig] = useState<Config | null>(null);
  const [offline, setOffline] = useState(false),
    [camera, setCamera] = useState<boolean | null>(null);
  const unsaved = useRef(false);
  useEffect(() => {
    let previous = location.hash;
    function navigate() {
      if (
        unsaved.current &&
        !confirm("Leave without saving your recipe changes?")
      ) {
        history.replaceState(null, "", previous);
        return;
      }
      unsaved.current = false;
      previous = location.hash;
      const next = previous.slice(1) || "home";
      setRoute(next);
      setCamera(null);
      if (next === "how")
        requestAnimationFrame(() =>
          document.getElementById("how")?.scrollIntoView({
            behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
              ? "instant"
              : "smooth",
          }),
        );
      else window.scrollTo(0, 0);
    }
    function unload(e: BeforeUnloadEvent) {
      if (unsaved.current) {
        e.preventDefault();
        e.returnValue = true;
      }
    }
    navigate();
    window.addEventListener("hashchange", navigate);
    window.addEventListener("beforeunload", unload);
    const c = new AbortController();
    api<Config>("/api/config", "GET", undefined, c.signal)
      .then(setConfig)
      .catch(() => {
        if (!c.signal.aborted) setOffline(true);
      });
    return () => {
      c.abort();
      window.removeEventListener("hashchange", navigate);
      window.removeEventListener("beforeunload", unload);
    };
  }, []);
  const id =
    route === "example"
      ? "example"
      : route.match(/^recipe\/([a-f0-9]{32})$/)?.[1];
  const home = !id && route !== "book";
  return (
    <>
      <header>
        <div className="wrap row apart">
          <Brand />
          <nav className="row">
            {home ? <a href="#how">How it works</a> : <a href="#home">Home</a>}
            {route === "book" ? null : (
              <a href="#book" className="outline">
                <BookOpen />
                My cookbook
              </a>
            )}
          </nav>
        </div>
      </header>
      <main className="wrap">
        {offline && (
          <p role="alert">
            The recipe server is offline. Start FastAPI and reload to upload a
            video.
          </p>
        )}
        {id ? (
          <RecipePage
            key={id}
            id={id}
            retry={() => setCamera(false)}
            dirty={(v) => {
              unsaved.current = v;
            }}
          />
        ) : route === "book" ? (
          <Library config={config} create={() => setCamera(false)} />
        ) : (
          <Home
            open={setCamera}
            example={() => (location.hash = "example")}
            book={() => (location.hash = "book")}
          />
        )}
      </main>
      <footer className="wrap row apart">
        <Brand />
        <small>Made for the recipes we learn by watching.</small>
      </footer>
      {camera !== null && (
        <Capture
          camera={camera}
          config={config}
          close={() => setCamera(null)}
          done={(id) => {
            setCamera(null);
            location.hash = "recipe/" + id;
          }}
        />
      )}
    </>
  );
}
