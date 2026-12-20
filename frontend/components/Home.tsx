import { ArrowUpRight, BookOpen, Upload, Video } from "lucide-react";
type Props = {
  open: (camera: boolean) => void;
  example: () => void;
  book: () => void;
};

export function Brand() {
  return (
    <a href="#home" className="brand">
      <img src="/pot.svg" width="49" height="49" alt="" />
      Andaaz Se
    </a>
  );
}

function Sketch({ index }: { index: number }) {
  const paths = [
    <g key={0} transform="rotate(-10 56 43)">
      <rect x="33" y="6" width="46" height="75" rx="8" fill="#fffaf1" />
      <rect x="38" y="12" width="36" height="60" rx="4" />
      <path d="M52 16h8M52 76h8M44 45Q47 59 56 59T68 45ZM43 41h26m-19-5q-4-4 0-8m7 8q-4-4 0-8m6 8q-4-3 0-6M24 24l-8-7m8 17-11-1m75-8 8-8m-8 19 12-3" />
      <circle cx="56" cy="65" r="3" fill="currentColor" />
    </g>,
    <g key={1}>
      <path d="M12 42v6m6-16v24m7-34v45m7-39v33m7-46v56m7-43v32m7-25v17m7-28v14m7-23v21m7-12v12m7-6v6m7-14v14m7-6v10m7-6v12M55 57q23-29 49 0-25 29-49 0Z" />
      <circle cx="79" cy="57" r="11" />
      <circle cx="79" cy="57" r="5" fill="currentColor" />
      <path d="m101 13 2-7 2 7 6 2-6 2-2 6-2-6-6-2Z" />
    </g>,
    <g key={2} transform="rotate(7 55 43)">
      <path d="M56 25q-17-11-43-5v50q24-6 43 4 20-10 44-4V20q-23-5-44 5ZM56 25v48M13 25l-5 2v49q26-7 48 2 24-8 50-2V26l-6-1M22 32q10-2 24 1M22 40q10-2 24 1M22 48q10-2 20 1M22 57q10-2 14 0M67 56l23-27m-9 11q-2-11 6-15l-4 13m-7 9q-1-13-6-15-2 12 6 15Zm0 0q12 1 16-7-13 0-16 7Zm-6 6q-1-11-6-13-2 11 6 13Zm0 0q11 3 15-3-10-2-15 3ZM65 63q10-4 26-3M47 14l-3-7m14 7 3-10m5 11 7-6" />
    </g>,
  ];
  return (
    <svg
      aria-hidden
      width="112"
      height="86"
      viewBox="0 0 112 86"
      stroke="currentColor"
      strokeWidth="2.3"
      fill="none"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {paths[index]}
    </svg>
  );
}
export default function Home({ open, example, book }: Props) {
  return (
    <>
      <section className="hero">
        <div className="copy">
          <h1>
            A pinch of this,
            <br />
            <em>a little of that.</em>
          </h1>
          <p>
            Turn family cooking videos into step-by-step recipes, complete with
            the little gestures and visual cues that never get written down.
          </p>
          <div className="row actions">
            <button className="primary" onClick={() => open(false)}>
              <Upload />
              Upload video
            </button>
            <button className="outline" onClick={() => open(true)}>
              <Video />
              Record
            </button>
          </div>
          <small>
            MP4, MOV or WebM <span>·</span> Up to 15 minutes
          </small>
        </div>
        <button
          className="printPhoto"
          onClick={example}
          aria-label="See sample recipe for Dadi’s Gajar ka Halwa"
        >
          <span className="tape" />
          <svg className="rays" viewBox="0 0 68 68" aria-hidden>
            <path d="M9 34 13 5m10 36 22-28M32 55l29-9" />
          </svg>
          <div className="portrait">
            <img
              src="/assets/kitchen.webp"
              fetchPriority="high"
              alt="Grandmother stirring grated carrots in a brass kadai"
            />
            <span className="photoLink">
              <BookOpen size={17} />
              Sample recipe
              <ArrowUpRight size={16} />
            </span>
          </div>
          <span className="hand">
            Dadi’s Gajar ka Halwa{" "}
            <svg viewBox="0 0 35 34" aria-hidden>
              <path d="M17 30C12 26-4 12 4 5c6-5 11 4 12 9C20 1 34-2 32 10c-1 7-12 16-15 20Z" />
            </svg>
          </span>
        </button>
      </section>
      <section id="how" className="how">
        <h2>How it works</h2>
        <div className="process">
          {[
            [
              "Record the moment",
              "Film the cook’s hands and let them talk you through the dish in Hindi or English.",
            ],
            [
              "Match words to actions",
              "Check what “thoda sa” looks like by replaying the moment next to the words.",
            ],
            [
              "Keep the recipe",
              "Add your family’s notes, then save, print or follow one step at a time.",
            ],
          ].map(([title, body], i) => (
            <article key={title}>
              <Sketch index={i} />
              <h3>{title}</h3>
              <p>{body}</p>
              {i < 2 && (
                <svg
                  aria-hidden
                  className="doodle"
                  viewBox="0 0 144 44"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                >
                  <path d="M4 30Q68 -11 138 27" strokeDasharray="5 7" />
                  <path d="m129 14 10 14-17 3" />
                </svg>
              )}
            </article>
          ))}
        </div>
        <button className="textBtn" onClick={book}>
          Open my cookbook <ArrowUpRight />
        </button>
      </section>
    </>
  );
}
