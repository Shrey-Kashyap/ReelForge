import { useState, useEffect, useRef, type ReactNode } from "react";
import {
  ArrowRight,
  ArrowLeft,
  Download,
  Play,
  CalendarDays,
  ChevronRight,
  Check,
  Video,
  ChartNoAxesColumn,
  ShieldCheck,
} from "lucide-react";
import { project, type Project } from "../../packages/contracts";
import "./tour.css";

const steps = [
  "Channel",
  "Series",
  "Studio",
  "Review",
  "Schedule",
  "Analytics",
];
const headings = [
  "Plan your YouTube Short",
  "Choose a series",
  "Direct each scene",
  "Review your Short",
  "Plan an upload",
  "Track performance",
];
const next = [
  "Choose series",
  "Open editor",
  "Review Short",
  "Plan upload",
  "View analytics",
  "Back to start",
];
const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
function tomorrow() {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  d.setHours(18, 0, 0, 0);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
}
function download(file: string, data: string, type: string) {
  const a = document.createElement("a");
  a.download = file;
  a.href = URL.createObjectURL(new Blob([data], { type }));
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
function reminder(
  date: string,
  title: string,
  kids: string,
  synthetic: string,
) {
  if (!(Date.parse(date) > Date.now())) return;
  const clean = title.replace(/[\r\n]/g, " ").replace(/[\\,;]/g, "\\$&");
  const encoder = new TextEncoder();
  const summary = ["SUMMARY:Review for YouTube - "];
  for (const char of clean || "ReelForge draft") {
    if (encoder.encode(summary[summary.length - 1] + char).length > 74)
      summary.push(" ");
    summary[summary.length - 1] += char;
  }
  const stamp = (d: Date) =>
    d
      .toISOString()
      .replace(/[-:]/g, "")
      .replace(/\.\d{3}Z$/, "Z");
  const start = new Date(date);
  download(
    "reelforge-review.ics",
    [
      "BEGIN:VCALENDAR",
      "VERSION:2.0",
      "PRODID:-//ReelForge//Review//EN",
      "BEGIN:VEVENT",
      "UID:" + crypto.randomUUID() + "@reelforge",
      "DTSTAMP:" + stamp(new Date()),
      "DTSTART:" + stamp(start),
      "DTEND:" + stamp(new Date(+start + 900000)),
      ...summary,
      "DESCRIPTION:Demo only. No upload scheduled.\\nPrivate upload plan",
      " \\nMade for kids? " + kids + "\\nSynthetic content? " + synthetic,
      "END:VEVENT",
      "END:VCALENDAR",
      "",
    ].join("\r\n"),
    "text/calendar",
  );
}
export default function Tour({
  p,
  films,
  selected,
  choose,
  patch,
  exit,
  children,
}: {
  p: Project;
  films: Project[];
  selected: number;
  choose: (n: number) => void;
  patch: (c: Partial<Project>) => void;
  exit: () => void;
  children: ReactNode;
}) {
  const [step, setStep] = useState(0),
    [channel, setChannel] = useState("ReelForge Stories"),
    [when, setWhen] = useState(tomorrow),
    [kids, setKids] = useState("Undecided"),
    [synthetic, setSynthetic] = useState("Undecided");
  const heading = useRef<HTMLHeadingElement>(null),
    current = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
    current.current?.scrollIntoView({ block: "nearest", inline: "center" });
    window.scrollTo(0, 0);
  }, [step]);
  const name = channel.trim() || "Sample channel";
  const valid = project.safeParse(p);
  const words = p.scenes.reduce(
    (n, s) => n + (s.text.match(/\S+/g)?.length ?? 0),
    0,
  );
  const date = new Date(when),
    future = +date > Date.now();
  const thumb = selected ? "/echo.jpg" : "/cover.jpg";
  const video = selected ? "/echo.mp4" : "/signal.mp4";
  const preview = (
    <div className="tourPreview">
      <video
        controls
        playsInline
        poster={thumb}
        src={video}
        preload="metadata"
      />
      <small>Original sample · {selected ? "22" : "21"}s</small>
    </div>
  );
  const identity = (
    <div className="identity">
      <i>
        <Play fill="white" size={16} />
      </i>
      <div>
        <b>{name}</b>
        <span>YouTube · Sample channel</span>
      </div>
    </div>
  );
  const exportButton = (
    <button
      disabled={!valid.success}
      onClick={() =>
        download(
          "reelforge-draft.json",
          JSON.stringify(valid.data, null, 2),
          "application/json",
        )
      }
    >
      <Download />
      Download script JSON
    </button>
  );
  return (
    <div className="tour">
      <header>
        <a
          className="logo"
          href="#"
          onClick={(e) => {
            e.preventDefault();
            exit();
          }}
        >
          <img src="/mark.svg" width="30" alt="" />
          ReelForge
        </a>
        <small>DEMO</small>
        <button onClick={exit}>Exit demo</button>
      </header>
      <nav aria-label="Demo steps">
        {steps.map((label, i) => (
          <button
            ref={step === i ? current : null}
            key={label}
            onClick={() => setStep(i)}
            aria-current={step === i ? "step" : undefined}
          >
            <span>{i + 1}</span>
            {label}
          </button>
        ))}
      </nav>
      <main>
        <h1 tabIndex={-1} ref={heading}>
          {headings[step]}
        </h1>
        {step === 0 && (
          <section className="tourGrid">
            <div>
              <p>
                Take a sample from storyboard to upload plan. No sign-in
                required. Nothing will be posted.
              </p>
              {identity}
              <label>
                Try your channel name
                <input
                  value={channel}
                  maxLength={60}
                  onChange={(e) => setChannel(e.target.value)}
                />
              </label>
              <h2>How YouTube connects</h2>
              <div className="explain">
                <ShieldCheck />
                <div>
                  <b>Authorize with Google</b>
                  <p>
                    In the full studio, choose Settings → Connect YouTube.
                    Select your channel and review the permissions.
                  </p>
                </div>
                <Video />
                <div>
                  <b>Review before upload</b>
                  <p>
                    Check the film, audience and disclosure. Uploads default to
                    private and require your approval.
                  </p>
                </div>
                <ChartNoAxesColumn />
                <div>
                  <b>See channel results</b>
                  <p>
                    Request the last 28 days of YouTube Analytics after
                    connecting.
                  </p>
                </div>
              </div>
            </div>
            {preview}
          </section>
        )}
        {step === 1 && (
          <>
            <p>
              Pick a prepared storyboard. Switching samples replaces the current
              draft.
            </p>
            <div className="filmChoices">
              {films.map((film, i) => (
                <button
                  key={film.title}
                  aria-pressed={i === selected}
                  onClick={() => {
                    if (i !== selected) {
                      choose(i);
                      setKids("Undecided");
                      setSynthetic("Undecided");
                    }
                  }}
                >
                  <img src={i ? "/echo.jpg" : "/cover.jpg"} alt="" />
                  <div>
                    <small>{film.niche}</small>
                    <b>{film.title}</b>
                    <span>
                      {film.scenes.length} scenes · {i ? "22" : "21"}s
                    </span>
                  </div>
                  {i === selected ? <Check /> : <ChevronRight />}
                </button>
              ))}
            </div>
            <div className="tourFields">
              <label>
                Series name
                <input
                  maxLength={100}
                  value={p.brand}
                  onChange={(e) => patch({ brand: e.target.value })}
                />
              </label>
              <label>
                Generation frequency
                <select
                  value={p.frequency}
                  onChange={(e) =>
                    patch({ frequency: e.target.value as Project["frequency"] })
                  }
                >
                  <option>Daily</option>
                  <option>Weekly</option>
                </select>
              </label>
            </div>
            <p>
              In the full studio, a local writing model can turn one idea into a
              script. Here you can edit the prepared scenes.
            </p>
          </>
        )}
        {step === 2 && (
          <>
            <p>
              Change the script or voice, then review your upload details. The
              original video stays unchanged.
            </p>
            {children}
          </>
        )}
        {step === 3 && (
          <section className="tourGrid">
            <div>
              {identity}
              <h2>{p.title || "Untitled"}</h2>
              <p>{p.description}</p>
              {p.sources && <p>{p.sources}</p>}
              <small>
                {p.scenes.length} scenes · {words} words · {p.voice}
              </small>
              <details>
                <summary>Read edited narration</summary>
                {p.scenes.map((s, i) => (
                  <div className="scriptLine" key={i}>
                    <b>
                      {i + 1}. {s.label}
                    </b>
                    <p>{s.text}</p>
                  </div>
                ))}
              </details>
              <p>
                The player shows the original sample. Render your edits in the
                full studio.
              </p>
              {exportButton}
            </div>
            {preview}
          </section>
        )}
        {step === 4 && (
          <>
            <p>
              Plan a private YouTube upload. This demo can export a calendar
              reminder. It never sends a video to YouTube.
            </p>
            <div className="uploadPlan">
              <img src={thumb} alt="" />
              <div>
                <small>YOUTUBE SHORT · PRIVATE</small>
                <h2>{p.title || "Untitled"}</h2>
                <span>
                  {name} · {p.brand} · {p.frequency} series
                </span>
              </div>
            </div>
            <div className="tourFields">
              <label>
                Made for kids?
                <select value={kids} onChange={(e) => setKids(e.target.value)}>
                  <option>Undecided</option>
                  <option>Yes</option>
                  <option>No</option>
                </select>
              </label>
              <label>
                Realistic altered or synthetic content?
                <select
                  value={synthetic}
                  onChange={(e) => setSynthetic(e.target.value)}
                >
                  <option>Undecided</option>
                  <option>Yes</option>
                  <option>No</option>
                </select>
              </label>
            </div>
            <label>
              Review reminder · {timezone}
              <input
                type="datetime-local"
                value={when}
                onChange={(e) => setWhen(e.target.value)}
              />
            </label>
            <p>
              {future
                ? date.toLocaleString(undefined, {
                    dateStyle: "full",
                    timeStyle: "short",
                  })
                : "Choose a future time."}
            </p>
            <button
              disabled={!future}
              onClick={() => reminder(when, p.title, kids, synthetic)}
            >
              <CalendarDays />
              Download reminder (.ics)
            </button>
          </>
        )}
        {step === 5 && (
          <>
            {identity}
            <h2>YouTube Analytics · Last 28 days</h2>
            <p>
              Connect a channel in the full studio to retrieve these metrics.
              This demo has no channel data.
            </p>
            <div className="metricList">
              {[
                "Views",
                "Watch time",
                "Average view duration",
                "Likes",
                "Comments",
                "Subscribers gained / lost",
              ].map((v) => (
                <div key={v}>
                  {v}
                  <span>Unavailable</span>
                </div>
              ))}
            </div>
            <h2>Take your draft with you</h2>
            <p>
              Save your script before leaving. Run the full studio to render it
              locally and connect YouTube.
            </p>
            <div className="row">
              {exportButton}
              <a
                href="https://github.com/Shrey-Kashyap/ReelForge#render-a-first-film"
                target="_blank"
                rel="noreferrer"
              >
                Full studio setup ↗
              </a>
            </div>
          </>
        )}
        {!valid.success && step >= 2 && (
          <p role="alert">
            Check your draft before exporting.{" "}
            {valid.error.issues[0].path.join(" · ")} —{" "}
            {valid.error.issues[0].message}
          </p>
        )}
      </main>
      <div className="tourBar">
        <button onClick={() => (step ? setStep(step - 1) : exit())}>
          <ArrowLeft />
          {step ? "Back" : "Home"}
        </button>
        <span>{step + 1} / 6</span>
        <button className="green" onClick={() => setStep((step + 1) % 6)}>
          {next[step]}
          <ArrowRight />
        </button>
      </div>
    </div>
  );
}
