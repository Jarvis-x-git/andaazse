import { useEffect, useRef, useState } from "react";
import { Pin, Play, Quote } from "lucide-react";
import { endpoint, frame, media, Recipe, stamp, Step } from "../lib/api";

function precise(t: number) {
  const tenths = Math.floor(t * 10);
  return stamp(tenths / 10) + "." + (tenths % 10);
}

export default function Evidence({
  recipe: r,
  index,
  pin,
}: {
  recipe: Recipe;
  index: number;
  pin: (t: number) => void;
}) {
  const player = useRef<HTMLVideoElement>(null);
  const step: Step = r.steps[index];
  const source = step.source === null ? null : r.sources[step.source];
  const [slow, setSlow] = useState(false);
  const before = Math.max(
    0,
    Math.min(
      r.frames - 1,
      Math.round(source?.beforeMoment ?? Math.floor(step.moment) - 2),
    ),
  );
  const after = Math.max(
    0,
    Math.min(
      r.frames - 1,
      Math.round(source?.afterMoment ?? Math.ceil(step.moment) + 2),
    ),
  );
  const [time, setTime] = useState(step.moment);
  const moment = Math.round(step.moment);
  const first = Math.max(0, Math.min(moment - 2, r.frames - 5));
  const gestureFrames = source?.gestureFrames ?? [];
  function seek(t: number, play = false) {
    const el = player.current;
    if (!el) return;
    el.pause();
    el.currentTime = Math.max(0, Math.min(t, r.duration - 0.05));
    setTime(el.currentTime);
    if (play) void el.play().catch(() => {});
  }
  useEffect(() => {
    seek(step.moment);
  }, [index, step.moment]);
  return (
    <div className="evidence">
      {r.method === "sample" ? (
        <img
          className="scene"
          src="/assets/kitchen.webp"
          alt="Illustrative kitchen scene"
        />
      ) : (
        <>
          <video
            ref={player}
            controls
            playsInline
            preload="metadata"
            className="scene"
            onLoadedMetadata={() => seek(step.moment)}
            onTimeUpdate={(e) => setTime(e.currentTarget.currentTime)}
            src={endpoint(r.id) + "/media/clip.mp4"}
          />
          <div className="filmstrip">
            {Array.from(
              { length: Math.min(r.frames, 5) },
              (_, i) => first + i,
            ).map((i) => (
              <button
                aria-label={"Pin frame at " + stamp(i)}
                onClick={() => pin(i)}
                key={i}
                aria-pressed={Math.min(moment, r.frames - 1) === i}
              >
                <img src={frame(r.id, i)} alt="" />
                <span>{stamp(i)}</span>
              </button>
            ))}
          </div>
          {gestureFrames.length > 0 && (
            <div className="gestureBox">
              <small>
                Gesture burst around vague phrasing
                {source?.gestureWindow
                  ? ` (${precise(source.gestureWindow.start)}–${precise(source.gestureWindow.end)})`
                  : ""}
              </small>
              <div
                className="filmstrip gestureStrip"
                style={{
                  gridTemplateColumns: `repeat(${Math.min(gestureFrames.length, 6)}, 1fr)`,
                }}
              >
                {gestureFrames.map((gf) => (
                  <button
                    aria-label={"Pin gesture frame at " + precise(gf.t)}
                    onClick={() => {
                      seek(gf.t);
                      pin(gf.t);
                    }}
                    key={gf.file}
                    aria-pressed={Math.abs(step.moment - gf.t) < 0.28}
                  >
                    <img src={media(r.id, gf.file)} alt="" />
                    <span>{precise(gf.t)}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
          <div className="row apart">
            <button
              className="textBtn"
              onClick={() => seek(Math.max(0, step.moment - 1), true)}
            >
              <Play />
              Replay {precise(step.moment)}
            </button>
            <button
              className="textBtn"
              onClick={() => {
                player.current?.pause();
                pin(Math.min(r.duration, Math.round(time * 100) / 100));
              }}
            >
              <Pin />
              Pin {precise(time)}
            </button>
          </div>
          <div className="tools">
            <button
              className="speed"
              aria-pressed={slow}
              onClick={() => {
                if (player.current)
                  player.current.playbackRate = slow ? 1 : 0.5;
                setSlow(!slow);
              }}
            >
              {slow ? "½× speed on" : "½× speed"}
            </button>
            {r.frames > 1 && (
              <details className="compare">
                <summary>Compare before &amp; after</summary>
                <div>
                  {[before, after].map((t, i) => (
                    <button key={t} onClick={() => seek(t)}>
                      <img
                        src={frame(r.id, t)}
                        alt={i ? "Later frame" : "Earlier frame"}
                      />
                      {i ? "After" : "Before"} · {stamp(t)}
                    </button>
                  ))}
                </div>
              </details>
            )}
          </div>
        </>
      )}
      {source && (
        <div className="speech">
          <div className="row apart">
            <small>
              <Quote size={14} />{" "}
              {r.method === "sample"
                ? "Example narration"
                : r.method === "notes"
                  ? "Your transcript"
                  : r.method === "cpu" || r.method === "gpu"
                    ? "Whisper · English"
                    : "Amazon Transcribe"}
            </small>
            {r.frames > 0 && (
              <button
                className="textBtn"
                onClick={() => seek(source.start, true)}
              >
                {stamp(source.start)} – {stamp(source.end)}
              </button>
            )}
          </div>
          <blockquote>“{source.quote}”</blockquote>
          {source.translation && <p>{source.translation}</p>}
          {source.gestureEstimate && (
            <p className="estimate">{source.gestureEstimate}</p>
          )}
          {r.frames > 0 && (
            <small>
              {source.matchKind === "bilingual"
                ? "Bilingual caption match"
                : source.matched
                  ? "Caption match"
                  : source.motion
                    ? "Gesture motion near speech"
                    : "Speech timing"}{" "}
              · {precise(source.suggested)}
              {source.caption ? " · " + source.caption : ""}
            </small>
          )}
          {source.flags.length > 0 && (
            <div className="caution">
              {source.flags.map((flag, i) => (
                <p key={i}>{flag}</p>
              ))}
            </div>
          )}
        </div>
      )}
      {r.transcript.length > 0 && (
        <details>
          <summary>Full transcript</summary>
          {r.transcript.map((s, i) => (
            <button
              key={i}
              className="transcript"
              onClick={() => seek(s.start_s, true)}
            >
              <b>{stamp(s.start_s)}</b>
              {s.text}
            </button>
          ))}
        </details>
      )}
    </div>
  );
}
