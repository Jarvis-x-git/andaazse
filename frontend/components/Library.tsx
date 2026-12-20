import { useEffect, useState } from "react";
import { ArrowUpRight, BookOpen, Plus, Trash2 } from "lucide-react";
import { api, Config, endpoint, frame, message, Summary } from "../lib/api";
type Props = { config: Config | null; create: () => void };
export default function Library({ config, create }: Props) {
  const [list, setList] = useState<Summary[]>(),
    [error, setError] = useState(""),
    [query, setQuery] = useState("");
  useEffect(() => {
    let active = true,
      timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const rows = await api<Summary[]>("/api/recipes");
        if (!active) return;
        setList(rows);
        if (rows.some((r) => ["queued", "running"].includes(r.state)))
          timer = setTimeout(load, 2000);
      } catch (err) {
        if (active) setError(message(err));
      }
    }
    load();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, []);
  async function remove(r: Summary) {
    if (!confirm("Permanently remove this recipe and recording?")) return;
    try {
      await api(endpoint(r.id), "DELETE");
      setList((prev) => prev?.filter((x) => x.id !== r.id));
      setError("");
    } catch (err) {
      setError(message(err));
    }
  }
  const visible = list?.filter((r) =>
    (r.title + " " + r.cook).toLowerCase().includes(query.trim().toLowerCase()),
  );
  return (
    <section className="book">
      <div className="row apart">
        <h2>My cookbook</h2>
        <button className="primary" onClick={create}>
          <Plus />
          New recipe
        </button>
      </div>
      <p>
        Private to this browser.{" "}
        {config &&
          "Recipes expire " + config.days + " days after the last edit."}{" "}
        Export a copy to keep it.
      </p>
      {error && <p role="alert">{error}</p>}
      {!list && !error && <p>Opening your cookbook…</p>}
      {!!list?.length && (
        <input
          type="search"
          aria-label="Search cookbook"
          placeholder="Find a recipe or cook"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      )}
      {list?.length === 0 && (
        <div className="empty">
          <BookOpen />
          <h3>What’s the first dish you’d miss?</h3>
          <p>Start with a short video, or see how Dadi makes halwa.</p>
          <a className="textBtn" href="#example">
            Explore the sample <ArrowUpRight />
          </a>
        </div>
      )}
      {visible?.length === 0 && !!list?.length && (
        <p>No recipes match this search.</p>
      )}
      <div className="shelf">
        {visible?.map((r) => (
          <article key={r.id}>
            <a href={"#recipe/" + r.id}>
              {r.state === "ready" ? (
                <img alt="" src={frame(r.id, 0)} />
              ) : (
                <div className="placeholder">
                  <BookOpen />
                </div>
              )}
              <small>
                {r.state === "ready"
                  ? r.cook || "Family recipe"
                  : r.state === "failed"
                    ? "Needs attention"
                    : r.phase || "Queued"}
              </small>
              <h3>{r.title || "Untitled recipe"}</h3>
              <small>
                {new Date(r.updated * 1000).toLocaleDateString("en-IN", {
                  dateStyle: "medium",
                })}
              </small>
            </a>
            <button
              className="icon"
              disabled={r.state === "running"}
              aria-label={"Delete " + r.title}
              onClick={() => remove(r)}
            >
              <Trash2 />
            </button>
          </article>
        ))}
      </div>
    </section>
  );
}
