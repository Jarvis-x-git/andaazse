import { useEffect, useState } from "react";
import {
  ArrowLeft,
  Check,
  ChefHat,
  Download,
  Eye,
  LoaderCircle,
  Plus,
  Printer,
  Save,
  Trash2,
  X,
} from "lucide-react";
import {
  api,
  download,
  endpoint,
  message,
  Recipe,
  scaleAmount,
  Step,
  Summary,
} from "../lib/api";
import { sample } from "../lib/sample";
import Reader from "./Reader";
import Evidence from "./Evidence";

type Props = { id: string; retry: () => void; dirty: (value: boolean) => void };
export default function RecipePage({ id, retry, dirty }: Props) {
  const [job, setJob] = useState<Summary | null>(null),
    [error, setError] = useState("");
  useEffect(() => {
    if (id === "example") {
      setJob(sample);
      return;
    }
    const c = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    let source: EventSource | null = null;
    async function load() {
      try {
        const body = await api<Summary>(
          endpoint(id),
          "GET",
          undefined,
          c.signal,
        );
        if (c.signal.aborted) return;
        setJob(body);
        if (body.state === "running" || body.state === "queued") {
          if (typeof EventSource !== "undefined" && !source) {
            source = new EventSource(endpoint(id) + "/events");
            source.onmessage = (ev) => {
              if (c.signal.aborted) return;
              try {
                const status = JSON.parse(ev.data) as Summary;
                if (status.state === "ready") {
                  source?.close();
                  void load();
                } else {
                  setJob((prev) => ({ ...(prev || status), ...status }));
                  if (status.state === "failed") source?.close();
                }
              } catch {
                // Ignore malformed SSE event and let fallback handle it.
              }
            };
            source.onerror = () => {
              source?.close();
              source = null;
              if (!c.signal.aborted) timer = setTimeout(load, 1300);
            };
          } else {
            timer = setTimeout(load, 1300);
          }
        }
      } catch (ex) {
        if (!c.signal.aborted) setError(message(ex));
      }
    }
    load();
    return () => {
      c.abort();
      clearTimeout(timer);
      source?.close();
    };
  }, [id]);
  if (job?.state === "ready")
    return <Editor initial={job as Recipe} dirty={dirty} />;
  return (
    <section className="empty" role="status">
      {error || job?.state === "failed" ? (
        <>
          <h2>Let’s try that again</h2>
          <p role="alert">{error || job?.error}</p>
          <button className="primary" onClick={retry}>
            Choose a video
          </button>
        </>
      ) : (
        <>
          <LoaderCircle className="spin" />
          <h2>{job?.phase || "Preparing your recipe"}</h2>
          <p>
            You can leave this page. The draft will appear in your cookbook.
          </p>
        </>
      )}
      <p>
        <a href="#book" className="textBtn">
          My cookbook
        </a>
      </p>
    </section>
  );
}

function Editor({
  initial,
  dirty,
}: {
  initial: Recipe;
  dirty: (value: boolean) => void;
}) {
  const [r, setRecipe] = useState(initial),
    [index, setIndex] = useState(0),
    [reading, setReading] = useState(false),
    [scale, setScale] = useState(1);
  const [changed, setChanged] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const example = r.method === "sample",
    active = r.steps[index];
  const count = r.steps.filter((s) => s.checked).length;
  async function deleteNow() {
    if (
      !confirm(
        "Permanently delete this video, frames, and recipe from the server now?",
      )
    )
      return;
    setBusy(true);
    try {
      await api(endpoint(r.id), "DELETE");
      dirty(false);
      location.hash = "#book";
    } catch (ex) {
      setError(message(ex));
      setBusy(false);
    }
  }
  function edit(update: Partial<Recipe>) {
    setRecipe({ ...r, ...update });
    dirty(true);
    setChanged(true);
    setError("");
  }
  function editStep(update: Partial<Step>) {
    edit({
      steps: r.steps.map((s, i) =>
        i === index ? { ...s, checked: false, ...update } : s,
      ),
    });
  }
  function add() {
    const steps = r.steps.slice();
    steps.splice(index + 1, 0, {
      instruction: "",
      cue: "",
      source: null,
      checked: false,
      moment: active.moment,
    });
    edit({ steps });
    setIndex(index + 1);
  }
  async function save() {
    setError("");
    setBusy(true);
    const { revision, title, cook, ingredients, steps } = r;
    try {
      if (
        !title.trim() ||
        ingredients.some((i) => !i.name.trim()) ||
        steps.some((s) => !s.instruction.trim())
      )
        throw Error(
          "Fill in the title, ingredient names and each instruction before saving.",
        );
      const saved = await api<Recipe>(
        endpoint(r.id),
        "PUT",
        JSON.stringify({ revision, title, cook, ingredients, steps }),
      );
      setRecipe(saved);
      dirty(false);
      setChanged(false);
    } catch (ex) {
      setError(message(ex));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      {reading && <Reader recipe={r} close={() => setReading(false)} />}
      <section className="editor" inert={reading}>
        <div className="row apart toolbar">
          <a className="textBtn" href={example ? "#home" : "#book"}>
            <ArrowLeft />
            {example ? "Home" : "Cookbook"}
          </a>
          <div className="row">
            <button
              className="icon"
              aria-label="Export JSON"
              title="Export JSON"
              onClick={() => download(r)}
            >
              <Download />
            </button>
            <button
              className="icon"
              aria-label="Print recipe"
              title="Print or save as PDF"
              onClick={() => window.print()}
            >
              <Printer />
            </button>
            {!example && (
              <button
                className="icon"
                aria-label="Delete clip now"
                title="Delete clip and recipe now"
                disabled={busy}
                onClick={deleteNow}
              >
                <Trash2 />
              </button>
            )}
            {!example && (
              <button
                className="outline"
                onClick={save}
                disabled={!changed || busy}
              >
                {changed ? <Save /> : <Check />}
                {busy ? "Saving…" : changed ? "Save" : "Saved"}
              </button>
            )}
            <button
              className="primary"
              onClick={() => {
                document.querySelector("video")?.pause();
                setReading(true);
              }}
            >
              <ChefHat />
              Cook mode
            </button>
          </div>
        </div>
        {error && <p role="alert">{error}</p>}
        <div className="printOnly">
          <h1>{r.title}</h1>
          <p>{r.cook}</p>
          <h3>Ingredients</h3>
          {r.ingredients.map((i, j) => (
            <p key={j}>
              {i.name} — {i.amount || "Confirm amount"}
            </p>
          ))}
          <h3>Method</h3>
          {r.steps.map((s, j) => (
            <article key={j}>
              <p>
                {j + 1}. {s.instruction}{" "}
                {!s.checked && "(Check before cooking)"}
              </p>
              {s.cue && <em>{s.cue}</em>}
            </article>
          ))}
        </div>
        <div className="editorGrid">
          <div className="source">
            <Evidence
              recipe={r}
              index={index}
              pin={(moment) => {
                if (!busy) editStep({ moment });
              }}
            />
          </div>
          <fieldset disabled={busy}>
            {example ? (
              <>
                <small>Illustrative sample · Dadi’s kitchen</small>
                <h2>{r.title}</h2>
              </>
            ) : (
              <>
                <small>
                  {count} of {r.steps.length} steps reviewed ·{" "}
                  {r.method === "notes" ? "Your notes" : r.method.toUpperCase()}{" "}
                  draft
                </small>
                <input
                  aria-label="Recipe name"
                  className="titleInput"
                  placeholder="Name this dish"
                  value={r.title}
                  onChange={(e) => edit({ title: e.target.value })}
                  maxLength={120}
                />
                <label className="byline">
                  By{" "}
                  <input
                    aria-label="Cook’s name"
                    placeholder="Cook’s name"
                    value={r.cook}
                    onChange={(e) => edit({ cook: e.target.value })}
                    maxLength={80}
                  />
                </label>
              </>
            )}
            <details className="ingredients" open={example || undefined}>
              <summary>
                Ingredients ({r.ingredients.length})
                {scale !== 1 ? ` · ${scale}×` : ""}
              </summary>
              <div className="scaleBar" role="group" aria-label="Scale servings">
                <small>Servings:</small>
                {[0.5, 1, 2, 3, 4].map((factor) => (
                  <button
                    key={factor}
                    type="button"
                    aria-pressed={scale === factor}
                    onClick={() => setScale(factor)}
                  >
                    {factor === 0.5 ? "½×" : `${factor}×`}
                  </button>
                ))}
              </div>
              {r.ingredients.map((food, i) => (
                <div className="ingredient" key={i}>
                  {example || scale !== 1 ? (
                    <>
                      <span>{food.name}</span>
                      <b>
                        {food.amount
                          ? scaleAmount(food.amount, scale)
                          : scale === 1
                            ? ""
                            : "To taste (approx)"}
                      </b>
                    </>
                  ) : (
                    <>
                      {(["name", "amount"] as const).map((k) => (
                        <input
                          key={k}
                          aria-label={"Ingredient " + (i + 1) + " " + k}
                          placeholder={
                            k === "amount" ? "Check amount" : "Ingredient"
                          }
                          value={food[k]}
                          maxLength={k === "name" ? 120 : 80}
                          onChange={(e) =>
                            edit({
                              ingredients: r.ingredients.map((f, j) =>
                                i === j ? { ...f, [k]: e.target.value } : f,
                              ),
                            })
                          }
                        />
                      ))}
                      <button
                        className="icon"
                        onClick={() =>
                          edit({
                            ingredients: r.ingredients.filter(
                              (_, j) => i !== j,
                            ),
                          })
                        }
                        aria-label="Remove ingredient"
                      >
                        <X />
                      </button>
                    </>
                  )}
                </div>
              ))}
              {!example && (
                <button
                  className="textBtn"
                  disabled={r.ingredients.length >= 80}
                  onClick={() =>
                    edit({
                      ingredients: [...r.ingredients, { name: "", amount: "" }],
                    })
                  }
                >
                  <Plus />
                  Add ingredient
                </button>
              )}
            </details>
            {r.safetyFlags && r.safetyFlags.length > 0 && (
              <div className="safetyBox">
                {r.safetyFlags.map((flag, i) => (
                  <p key={i}>{flag}</p>
                ))}
              </div>
            )}
            {r.checks
              ?.filter((c) => c.status !== "same text")
              .map((c, i) => (
                <p className="caution" key={i}>
                  Check {c.ingredient} · screen label {c.screen} · narration{" "}
                  {c.generated || "unclear"}
                </p>
              ))}
            <div className="tabs" aria-label="Choose step">
              {r.steps.map((s, i) => (
                <button
                  key={i}
                  aria-label={"Step " + (i + 1)}
                  aria-pressed={i === index}
                  onClick={() => setIndex(i)}
                >
                  {i + 1}
                  {!example && s.checked && <Check size={13} />}
                </button>
              ))}
            </div>
            <small>
              STEP {index + 1} OF {r.steps.length}
            </small>
            {example ? (
              <>
                <h3>{active.instruction}</h3>
                <p className="look">
                  <Eye />
                  {active.cue}
                </p>
              </>
            ) : (
              <>
                <label>
                  Instruction
                  <textarea
                    maxLength={1200}
                    rows={3}
                    value={active.instruction}
                    onChange={(e) => editStep({ instruction: e.target.value })}
                  />
                </label>
                <label>
                  What to look for
                  <textarea
                    rows={2}
                    maxLength={500}
                    placeholder="What changes before you move on?"
                    value={active.cue}
                    onChange={(e) => editStep({ cue: e.target.value })}
                  />
                </label>
                {!active.cue &&
                  active.source !== null &&
                  r.sources[active.source]?.visualNote && (
                    <button
                      type="button"
                      className="textBtn"
                      onClick={() =>
                        editStep({
                          cue: r.sources[active.source!].visualNote!,
                        })
                      }
                    >
                      <Eye size={14} />
                      Use observed visual cue
                    </button>
                  )}
                <div className="row apart">
                  <label className="check">
                    <input
                      type="checkbox"
                      checked={active.checked}
                      onChange={(e) => editStep({ checked: e.target.checked })}
                    />
                    I checked this step
                  </label>
                  <button
                    disabled={r.steps.length === 1}
                    className="icon"
                    aria-label="Remove step"
                    onClick={() => {
                      if (confirm("Remove this step?")) {
                        edit({ steps: r.steps.filter((_, j) => index !== j) });
                        setIndex(Math.max(0, index - 1));
                      }
                    }}
                  >
                    <Trash2 />
                  </button>
                </div>
                <button
                  className="textBtn"
                  disabled={r.steps.length >= 80}
                  onClick={add}
                >
                  <Plus />
                  Insert step
                </button>
              </>
            )}
            <div className="row apart stepNav">
              <button
                className="textBtn"
                disabled={!index}
                onClick={() => setIndex(index - 1)}
              >
                Previous
              </button>
              {index < r.steps.length - 1 ? (
                <button className="outline" onClick={() => setIndex(index + 1)}>
                  Next step →
                </button>
              ) : example ? (
                <a href="#home" className="textBtn">
                  Back home
                </a>
              ) : (
                <button onClick={save} disabled={!changed} className="primary">
                  {changed ? "Save recipe" : "Saved"}
                </button>
              )}
            </div>
          </fieldset>
        </div>
      </section>
    </>
  );
}
