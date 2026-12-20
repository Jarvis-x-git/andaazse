import { useEffect, useState } from "react";
import { ArrowLeft, ArrowRight, Check, Eye, Volume2, X } from "lucide-react";
import { frame, Recipe } from "../lib/api";

export default function Reader({
  recipe: r,
  close,
}: {
  recipe: Recipe;
  close: () => void;
}) {
  const [index, setIndex] = useState(0);
  const step = r.steps[index];
  useEffect(() => {
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape") close();
    };
    window.addEventListener("keydown", escape);
    return () => {
      window.removeEventListener("keydown", escape);
      window.speechSynthesis?.cancel();
    };
  }, [index, close]);
  function read() {
    if (!window.speechSynthesis) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(
      step.instruction + ". " + step.cue,
    );
    utterance.lang = /[\u0900-\u097F]/.test(step.instruction)
      ? "hi-IN"
      : "en-IN";
    window.speechSynthesis.speak(utterance);
  }
  return (
    <section
      className="reader"
      role="dialog"
      aria-modal="true"
      aria-label="Cooking mode"
    >
      <div className="row apart">
        <strong>{r.title}</strong>
        <button
          className="icon"
          onClick={close}
          autoFocus
          aria-label="Close cooking mode"
        >
          <X />
        </button>
      </div>
      <progress value={index + 1} max={r.steps.length} />
      <div className="readStep" aria-live="polite">
        <small>
          STEP {index + 1} OF {r.steps.length}
          {!step.checked ? " · UNREVIEWED" : ""}
        </small>
        {r.frames > 0 && (
          <img
            src={frame(r.id, Math.min(r.frames - 1, Math.round(step.moment)))}
            alt="Selected cooking moment"
          />
        )}
        <h2>{step.instruction}</h2>
        {step.cue && (
          <p>
            <Eye />
            {step.cue}
          </p>
        )}
        {"speechSynthesis" in window && (
          <button className="textBtn" onClick={read}>
            <Volume2 />
            Read aloud
          </button>
        )}
      </div>
      <div className="row apart">
        <button
          className="outline"
          disabled={index === 0}
          onClick={() => setIndex(index - 1)}
        >
          <ArrowLeft />
          Back
        </button>
        {index === r.steps.length - 1 ? (
          <button className="primary" onClick={close}>
            Finish
            <Check />
          </button>
        ) : (
          <button className="primary" onClick={() => setIndex(index + 1)}>
            Next step
            <ArrowRight />
          </button>
        )}
      </div>
    </section>
  );
}
