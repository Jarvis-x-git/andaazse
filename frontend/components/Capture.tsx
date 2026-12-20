import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  Circle,
  FileVideo,
  LoaderCircle,
  Square,
  Upload,
  Video,
  X,
} from "lucide-react";
import { api, Config, message, stamp } from "../lib/api";

type Props = {
  camera: boolean;
  config: Config | null;
  close: () => void;
  done: (id: string) => void;
};
export default function Capture({ camera, config, close, done }: Props) {
  const dialog = useRef<HTMLDialogElement>(null),
    input = useRef<HTMLInputElement>(null);
  const player = useRef<HTMLVideoElement>(null),
    recorder = useRef<MediaRecorder | null>(null);
  const request = useRef<AbortController | null>(null);
  const [live, setLive] = useState(camera),
    [recording, setRecording] = useState(false),
    [seconds, setSeconds] = useState(0);
  const [file, setFile] = useState<File>(),
    [preview, setPreview] = useState(""),
    [error, setError] = useState("");
  const [busy, setBusy] = useState(false),
    [ready, setReady] = useState(false),
    [drag, setDrag] = useState(false);
  const [manual, setManual] = useState(false);
  useEffect(() => {
    const node = dialog.current!;
    node.showModal();
    return () => {
      node.close();
      request.current?.abort();
    };
  }, []);
  useEffect(() => {
    if (!live) return;
    let closed = false,
      stream: MediaStream | undefined;
    async function start() {
      try {
        if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder)
          throw Error();
        const media = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: { ideal: "environment" },
            width: { ideal: 1280 },
          },
          audio: true,
        });
        if (closed) {
          media.getTracks().forEach((t) => t.stop());
          return;
        }
        stream = media;
        player.current!.srcObject = media;
        setReady(true);
      } catch {
        if (!closed) {
          setLive(false);
          setError(
            "Camera unavailable. Allow camera and microphone access on HTTPS or localhost, or upload a file.",
          );
        }
      }
    }
    start();
    return () => {
      closed = true;
      const r = recorder.current;
      if (r && r.state !== "inactive") {
        r.onstop = null;
        r.stop();
      }
      stream?.getTracks().forEach((t) => t.stop());
      setReady(false);
    };
  }, [live]);
  useEffect(() => {
    if (!file) {
      setPreview("");
      return;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  useEffect(() => {
    if (!recording) return;
    const maxSec = config?.maxSeconds ?? 600;
    const start = Date.now();
    const clock = setInterval(() => {
      const elapsed = Math.floor((Date.now() - start) / 1000);
      setSeconds(elapsed);
      if (elapsed >= maxSec - 1 && recorder.current?.state === "recording")
        recorder.current.stop();
    }, 250);
    return () => clearInterval(clock);
  }, [recording, config?.maxSeconds]);
  function choose(value?: File) {
    if (!value) return;
    setLive(false);
    setError("");
    const limitBytes = config?.maxBytes ?? 262144000;
    const limitMb = Math.round(limitBytes / (1024 * 1024));
    if (value.size === 0 || value.size > limitBytes) {
      setError(`Choose a nonempty video up to ${limitMb} MB.`);
      return;
    }
    setFile(value);
  }
  function toggleRecording() {
    if (recording) {
      if (recorder.current?.state === "recording") recorder.current.stop();
      return;
    }
    try {
      const stream = player.current!.srcObject as MediaStream;
      const mimeType = [
        "video/webm;codecs=vp8,opus",
        "video/mp4",
        "video/webm",
      ].find((t) => MediaRecorder.isTypeSupported(t));
      const r = new MediaRecorder(stream, {
        ...(mimeType ? { mimeType } : {}),
        videoBitsPerSecond: 3000000,
      });
      recorder.current = r;
      const parts: Blob[] = [];
      r.ondataavailable = (e) => {
        if (e.data.size) parts.push(e.data);
      };
      r.onstop = () => {
        setRecording(false);
        choose(
          new File(
            parts,
            "kitchen." + (r.mimeType.includes("mp4") ? "mp4" : "webm"),
            { type: r.mimeType },
          ),
        );
      };
      r.start(500);
      setRecording(true);
      setSeconds(0);
    } catch {
      setError(
        "Recording could not start on this device. Try uploading a file.",
      );
    }
  }
  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!file || !config || busy) return;
    const body = new FormData(e.currentTarget);
    body.set("video", file);
    request.current = new AbortController();
    setError("");
    setBusy(true);
    try {
      const result = await api<{ id: string }>(
        "/api/recipes",
        "POST",
        body,
        request.current.signal,
      );
      done(result.id);
    } catch (ex) {
      setError(message(ex));
      setBusy(false);
    }
  }
  return (
    <dialog
      ref={dialog}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      aria-labelledby="capture-title"
    >
      <div className="row apart">
        <h2 id="capture-title">{live ? "Record a video" : "New recipe"}</h2>
        <button className="icon" aria-label="Close" onClick={close}>
          <X />
        </button>
      </div>
      <form onSubmit={submit}>
        <input
          type="file"
          ref={input}
          hidden
          accept="video/mp4,video/webm,video/quicktime,.mov"
          onChange={(e) => {
            choose(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
        {live ? (
          <>
            <video
              key="live"
              className="preview"
              ref={player}
              muted
              autoPlay
              playsInline
            />
            <div className="row apart">
              <button
                className="primary"
                type="button"
                disabled={!ready}
                onClick={toggleRecording}
              >
                {recording ? (
                  <>
                    <Square />
                    {stamp(seconds)} · Stop
                  </>
                ) : (
                  <>
                    <Circle />
                    {ready ? "Start recording" : "Connecting…"}
                  </>
                )}
              </button>
              <button
                type="button"
                className="textBtn"
                disabled={recording}
                onClick={() => setLive(false)}
              >
                Use a file
              </button>
            </div>
          </>
        ) : file ? (
          <>
            <video
              key="preview"
              controls
              playsInline
              className="preview"
              src={preview}
            />
            <div className="row apart">
              <span className="filename">{file.name}</span>
              <button
                type="button"
                className="textBtn"
                disabled={busy}
                onClick={() => {
                  setFile(undefined);
                  setError("");
                }}
              >
                Change
              </button>
            </div>
          </>
        ) : (
          <>
            <button
              className={"drop " + (drag ? "drag" : "")}
              type="button"
              onClick={() => input.current?.click()}
              onDragOver={(e) => {
                e.preventDefault();
                setDrag(true);
              }}
              onDragLeave={() => setDrag(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDrag(false);
                choose(e.dataTransfer.files[0]);
              }}
            >
              {drag ? <FileVideo /> : <Upload />}
              <strong>Choose a video or drop it here</strong>
              <small>
                MP4, MOV or WebM ·{" "}
                {Math.round((config?.maxBytes ?? 262144000) / (1024 * 1024))} MB
                · {Math.round((config?.maxSeconds ?? 600) / 60)} min max
              </small>
            </button>
            <button
              type="button"
              className="textBtn camera"
              onClick={() => {
                setLive(true);
                setError("");
              }}
            >
              <Video />
              Record instead
            </button>
          </>
        )}
        {!live && (
          <fieldset disabled={busy}>
            <label>
              Recipe name
              <input
                name="title"
                maxLength={120}
                placeholder="Dadi’s gajar ka halwa"
              />
            </label>
            <div className="fields">
              <label>
                Cook’s name
                <input name="cook" maxLength={80} placeholder="Dadi" />
              </label>
              <label>
                Spoken language
                <select name="language" disabled={manual}>
                  <option value="auto">Detect automatically</option>
                  <option value="hi">Hindi / Hinglish</option>
                  <option value="en">English</option>
                  <option value="ta">Tamil</option>
                  <option value="bn">Bengali</option>
                  <option value="mr">Marathi</option>
                  <option value="pa">Punjabi</option>
                </select>
              </label>
            </div>
            <div className="fields">
              <label>
                Delete clip automatically after
                <select
                  name="retention_days"
                  defaultValue={String(Math.min(30, config?.days ?? 30))}
                >
                  <option value="1">1 day (extra private)</option>
                  <option value="7">7 days</option>
                  <option value="30">30 days</option>
                </select>
              </label>
              <label className="check">
                <input type="checkbox" required />I have permission from everyone
                in this video
              </label>
            </div>
            <label className="check">
              <input
                type="checkbox"
                checked={manual}
                onChange={(e) => setManual(e.target.checked)}
              />
              Use my own timestamped transcript
            </label>
            {manual && (
              <label>
                One line per moment, in order
                <textarea
                  required
                  maxLength={12000}
                  name="notes"
                  rows={4}
                  placeholder={
                    "00:00 Heat a little ghee.\n00:05 Add grated carrots."
                  }
                />
              </label>
            )}
            <small>
              {!config
                ? "Waiting for the server…"
                : manual
                  ? "Your notes replace speech recognition."
                  : config.engine === "aws"
                    ? "Audio goes to S3 and Amazon Transcribe. Selected frames and speech go to Bedrock."
                    : config.engine === "cpu"
                      ? "Whisper runs on this server. The first model download may take a few minutes."
                      : "Whisper and Qwen run on the GPU server."}{" "}
              Only upload with permission.
              {config &&
                " Kept for " + config.days + " days after the last edit."}
            </small>
            <button
              className="primary full"
              disabled={!file || !config || busy}
            >
              {busy ? (
                <>
                  <LoaderCircle className="spin" />
                  Uploading…
                </>
              ) : (
                <>
                  Create recipe
                  <ArrowRight />
                </>
              )}
            </button>
          </fieldset>
        )}
        {error && <p role="alert">{error}</p>}
      </form>
    </dialog>
  );
}
