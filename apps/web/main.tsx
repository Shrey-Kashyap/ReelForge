import Tour from "./Tour";
import echo from "../../examples/echo.json";
import { ideas } from "../../packages/templates/topics";
import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowRight,
  Plus,
  Film,
  LayoutGrid,
  CalendarDays,
  Layers,
  Settings,
  ChartNoAxesColumn,
  Undo2,
  Redo2,
  Image,
  Trash2,
} from "lucide-react";
import {
  project,
  styles,
  visuals,
  mediaModes,
  motions,
  deliveries,
  type Project,
} from "../../packages/contracts";
import { Field } from "../../packages/ui/Field";
import presets from "../../services/content-engine/presets.json";
import sample from "../../examples/signal.json";
import "./style.css";
type Job = {
  id: string;
  state: string;
  project: string;
  error: string;
  report: string;
  updated: number;
  due: number;
  video: string;
};
type State = {
  user: { paused: number; heartbeat: number };
  series: { id: string; config: string }[];
  jobs: Job[];
  channels: { id: string; name: string }[];
  assets: { id: string; name: string; license: string; origin: string }[];
  usage: { provider: string; n: number }[];
  audited: boolean;
};
type Report = {
  scores?: Record<string, number>;
  passQA: boolean;
  width: number;
  lufs: number;
  peak: number;
  seconds: number;
  checks: Record<string, boolean>;
  scenes: Project["scenes"];
  title: string;
  description: string;
  continuity?: string;
  media?: { scene: number; provider: string; model?: string; kind?: string; cacheHit?: boolean }[];
};
type Stats = { columnHeaders?: { name: string }[]; rows?: number[][] };
const offline =
  location.protocol === "file:" || import.meta.env.MODE === "demo";
const repo =
  import.meta.env.VITE_REPO_URL ?? "https://github.com/Shrey-Kashyap/ReelForge";
const seed = project.parse({
  ...sample,
  description:
    "Fiction. A distress signal from a silent Earth. #SciFi #ShortFilm",
});
const films = [seed, project.parse(echo)];
const nav = [
  "Dashboard",
  "Series",
  "Studio",
  "Calendar",
  "Assets",
  "Analytics",
  "Settings",
];
const icons = [
  LayoutGrid,
  Layers,
  Film,
  CalendarDays,
  Image,
  ChartNoAxesColumn,
  Settings,
];
async function api<T = unknown>(path: string, body?: unknown) {
  const r = await fetch("/api/" + path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "X-Studio": "1" },
    body:
      body instanceof File || typeof body === "string"
        ? body
        : JSON.stringify(body),
  });
  if (!r.ok) throw Error((await r.text()).slice(0, 165));
  return r.json() as Promise<T>;
}
const Logo = () => (
  <a className="logo" href="/">
    <img src="/mark.svg" width="32" />
    ReelForge
  </a>
);
function App() {
  const [selectedFilm, selectFilm] = useState(0);
  const [status, setStatus] = useState("");
  const [second, flip] = useState(false);
  const [page, go] = useState("Home"),
    [data, D] = useState<State>(),
    [msg, M] = useState(""),
    [step, S] = useState(1),
    [demo, B] = useState(false),
    [list, L] = useState(true),
    [stats, Q] = useState<Stats>(),
    [selected, J] = useState(""),
    [date, T] = useState(""),
    [license, K] = useState(""),
    [origin, O] = useState(""),
    [privacy, P] = useState("private"),
    [kids, A] = useState(""),
    [syn, Y] = useState("");
  const [p, set] = useState<Project>(() => {
    try {
      return project.parse(JSON.parse(localStorage.rfDraft));
    } catch {
      return seed;
    }
  });
  const [past, U] = useState<Project[]>([]),
    [future, R] = useState<Project[]>([]);
  function patch(change: Partial<Project>) {
    U([...past.slice(-49), p]);
    R([]);
    set({ ...p, ...change });
  }
  function edit(i: number, change: Partial<Project["scenes"][number]>) {
    patch({
      scenes: p.scenes.map((s, k) => (k === i ? { ...s, ...change } : s)),
    });
  }
  async function reload() {
    D(await api<State>("state"));
  }
  async function act(fn: () => Promise<void>) {
    M("");
    try {
      await fn();
    } catch (e) {
      M((e as Error).message);
    }
  }
  useEffect(() => {
    if (offline) return;
    reload().catch(() => {});
  }, []);
  useEffect(() => {
    if (!data) return;
    const t = setInterval(() => reload().catch(() => D(undefined)), 5000);
    return () => clearInterval(t);
  }, [!!data]);
  useEffect(() => {
    if (data && !demo) localStorage.rfDraft = JSON.stringify(p);
  }, [p, demo, data]);
  function enter() {
    if (demo) {
      try {
        set(project.parse(JSON.parse(localStorage.rfDraft)));
      } catch {
        set(seed);
      }
      U([]);
      R([]);
      B(false);
    }
    go(offline ? "Home" : data ? "Dashboard" : "Sign in");
    window.scrollTo(0, 0);
  }
  const jobs = data?.jobs || [],
    job = jobs.find((j) => j.id === selected);
  const rep: Report | undefined = job?.report
    ? JSON.parse(job.report)
    : undefined;
  const review = job ? project.parse(JSON.parse(job.project)) : null;
  const online = data && Date.now() - data.user.heartbeat < 100000;
  const notice = msg && (
    <button className="notice" role="alert" onClick={() => M("")}>
      {msg} ×
    </button>
  );
  if (page === "Home")
    return (
      <main className="home">
        <header>
          <Logo />
          {repo && <a href={repo}>GitHub ↗</a>}
          {!offline && (
            <button onClick={enter}>
              Open studio <ArrowRight />
            </button>
          )}
        </header>
        <section className="hero">
          <div>
            <small>OPEN SOURCE &nbsp; / &nbsp; SHORT FILMS</small>
            <h1>
              From an idea
              <br />
              to an <em>audience.</em>
            </h1>
            <p>
              Turn a script into a narrated vertical film. Direct each scene,
              check the cut and choose when it reaches YouTube.
            </p>
            <div className="row">
              {!offline && (
                <button className="green" onClick={enter}>
                  Get started <ArrowRight />
                </button>
              )}
              <button
                className={offline ? "green" : undefined}
                onClick={() => {
                  B(true);
                  U([]);
                  R([]);
                  selectFilm(Number(second));
                  set(films[Number(second)]);
                  go("Studio");
                }}
              >
                Try demo
              </button>
            </div>
          </div>
          <div className="film">
            <video
              playsInline
              controls
              preload="metadata"
              poster={second ? "/echo.jpg" : "/cover.jpg"}
              src={second ? "/echo.mp4" : "/signal.mp4"}
            />
            <div className="row">
              <b>{second ? "An echo in the machine" : "The last signal"}</b>
              <button aria-label="Next sample" onClick={() => flip(!second)}>
                {second ? "2 / 2" : "1 / 2"} <ArrowRight />
              </button>
            </div>
          </div>
        </section>
        <footer>
          01 &nbsp; Write the scenes &nbsp; / &nbsp; 02 &nbsp; Render locally
          &nbsp; / &nbsp; 03 &nbsp; Review and schedule
          <p>
            {offline
              ? "Explore the YouTube workflow from channel setup to analytics. Editing stays in this tab."
              : "Runs on your computer. Cloud storage has limits. YouTube may restrict uploads to private."}
          </p>
        </footer>
      </main>
    );
  if (!data && !demo)
    return (
      <main className="login">
        <Logo />
        <h2>Owner sign-in</h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const key = new FormData(e.currentTarget).get("key");
            act(async () => {
              await api("login", key);
              await reload();
              go("Dashboard");
            });
          }}
        >
          <label>
            Owner key
            <input type="password" name="key" required />
          </label>
          <button className="green">Sign in</button>
        </form>
        {notice}
      </main>
    );
  const channels = data?.channels || [];
  const target = (
    <label>
      YouTube channel
      <select
        value={p.channel}
        onChange={(e) => patch({ channel: e.target.value })}
      >
        <option value="">Export only</option>
        {channels.map((c) => (
          <option value={c.id} key={c.id}>
            {c.name}
          </option>
        ))}
      </select>
    </label>
  );
  const style = (
    <>
      {!demo && <>
        <Field label="Scene media" value={p.mediaMode} options={mediaModes} set={(v) => patch({ mediaMode: v as Project["mediaMode"] })} />
        {p.mediaMode !== "Procedural" && <p>AI images use generated stills and cinematic camera movement. AI video requires a configured ComfyUI video workflow. Generation uses the provider on your render agent; it stops if unavailable.</p>}
      </>}
      <Field
        label="Visual style"
        value={p.style}
        options={styles}
        set={(style) => patch({ style: style as Project["style"] })}
      />
      <Field
        label="English narration"
        value={p.voice}
        options={["af_heart", "am_michael", "bf_emma", "bm_george"]}
        set={(v) => patch({ voice: v as Project["voice"] })}
      />
      <audio
        aria-label="Voice preview"
        controls
        preload="none"
        src={
          {
            af_heart: "/af_heart.wav",
            am_michael: "/am_michael.wav",
            bf_emma: "/bf_emma.wav",
            bm_george: "/bm_george.wav",
          }[p.voice]
        }
      />
      <Field
        label="Speed"
        value={p.speed}
        options={["0.85", "0.96", "1", "1.1", "1.2", String(p.speed)].filter(
          (v, i, a) => i === a.indexOf(v),
        )}
        set={(v) => patch({ speed: +v })}
      />
      <Field
        label="Captions"
        value={p.caption}
        options={["Highlight", "Plain"]}
        set={(v) => patch({ caption: v as Project["caption"] })}
      />
      <label>
        <input
          type="checkbox"
          checked={p.music}
          onChange={() => patch({ music: !p.music })}
        />{" "}
        Orbit soundtrack
      </label>
    </>
  );
  function render(preview: boolean) {
    act(async () => {
      const row = await api<{ id: string }>("jobs", { ...p, preview });
      J(row.id);
      go("Calendar");
      L(true);
    });
  }
  function action(j: Job, op: string, b: unknown = {}) {
    act(async () => {
      await api("action/" + j.id + "/" + op, b);
      await reload();
      M("Saved");
    });
  }
  function open(j: Job) {
    J(j.id);
    setStatus("");
    T("");
    A("");
    Y("");
    P("private");
    go("Review");
  }
  const rows = (items: Job[]) =>
    items.length ? (
      items.map((j) => (
        <button className="item" key={j.id} onClick={() => open(j)}>
          <b>
            {j.report
              ? JSON.parse(j.report).title
              : JSON.parse(j.project).title}
          </b>
          <span>{JSON.parse(j.project).preview ? "Preview" : "Full HD"}</span>
          <span>{j.state}</span>
          <span>{new Date(j.due || j.updated).toLocaleString()}</span>
          <ArrowRight />
        </button>
      ))
    ) : (
      <p>No films here yet.</p>
    );
  const count = p.scenes.reduce((n, s) => n + s.text.split(/\s+/).length, 0);
  const editor =
    page === "Studio" ? (
      <>
        <div className="row">
          <button
            disabled={!past.length}
            aria-label="Undo"
            onClick={() => {
              set(past.at(-1)!);
              U(past.slice(0, -1));
              R([p, ...future]);
            }}
          >
            <Undo2 />
          </button>
          <button
            disabled={!future.length}
            aria-label="Redo"
            onClick={() => {
              set(future[0]);
              R(future.slice(1));
              U([...past, p]);
            }}
          >
            <Redo2 />
          </button>
          <span>
            {count} words · {demo ? "Sample project" : "Draft saved on device"}
          </span>
          {!demo && (
            <>
              <button onClick={() => render(true)}>Render preview</button>
              <button className="green" onClick={() => render(false)}>
                Export 1080p
              </button>
            </>
          )}
        </div>
        <section className="editor">
          <div>
            <Field
              label="Title"
              value={p.title}
              set={(title) => patch({ title })}
            />
            {!demo && (
              <Field
                label="Optional AI idea • replaces written scenes"
                value={p.idea}
                set={(idea) => patch({ idea })}
              />
            )}
            {!demo && p.mediaMode !== "Procedural" && !p.idea && <label>Continuity bible (same cast, set, wardrobe and lighting)<textarea value={p.continuity} maxLength={1200} onChange={(e) => patch({ continuity: e.target.value })} /></label>}
            {p.idea ? (
              <p>
                The model will generate a new script. Review the result before
                scheduling.
              </p>
            ) : (
              p.scenes.map((s, i) => (
                <article key={i}>
                  <div className="row">
                    <small>{String(i + 1).padStart(2, "0")}</small>
                    <input
                      aria-label={"Scene " + (i + 1)}
                      value={s.label}
                      onChange={(e) => edit(i, { label: e.target.value })}
                    />
                    <select
                      aria-label="Visual"
                      value={s.asset || s.visual}
                      onChange={(e) => {
                        const v = e.target.value;
                        edit(
                          i,
                          visuals.includes(v as typeof s.visual)
                            ? {
                                visual: v as typeof s.visual,
                                asset: undefined,
                              }
                            : { asset: v },
                        );
                      }}
                    >
                      {visuals.map((v) => (
                        <option key={v}>{v}</option>
                      ))}
                      {!demo &&
                        data?.assets.map((a) => (
                          <option key={a.id} value={a.id}>
                            {a.name}
                          </option>
                        ))}
                    </select>
                    <button
                      aria-label="Remove scene"
                      disabled={p.scenes.length === 1}
                      onClick={() =>
                        patch({
                          scenes: p.scenes.filter((_, k) => k !== i),
                        })
                      }
                    >
                      <Trash2 />
                    </button>
                  </div>
                  <textarea
                    aria-label={"Narration " + (i + 1)}
                    value={s.text}
                    onChange={(e) => edit(i, { text: e.target.value })}
                  />
                  {!demo && p.mediaMode !== "Procedural" && (
                    <>
                      <label>Shot direction<textarea value={s.prompt ?? ""} maxLength={1200} onChange={(e) => edit(i, { prompt: e.target.value })} placeholder="Subject action, camera angle, continuity details" /></label>
                      <Field label="Camera motion" options={motions} value={s.motion ?? "Push in"} set={(v) => edit(i, { motion: v as (typeof motions)[number] })} />
                      <Field label="Delivery" options={deliveries} value={s.delivery ?? "Natural"} set={(v) => edit(i, { delivery: v as (typeof deliveries)[number] })} />
                    </>
                  )}
                  {!demo && (
                    <button
                      onClick={() =>
                        act(async () => {
                          const row = await api<{ id: string }>("jobs", {
                            ...p,
                            title: (p.title + " • scene " + (i + 1)).slice(
                              0,
                              100,
                            ),
                            channel: "",
                            preview: true,
                            idea: "",
                            scenes: [s],
                          });
                          J(row.id);
                          go("Calendar");
                          L(true);
                        })
                      }
                    >
                      Render this scene
                    </button>
                  )}
                </article>
              ))
            )}
            {!p.idea && (
              <button
                disabled={p.scenes.length >= 16}
                onClick={() =>
                  patch({
                    scenes: [
                      ...p.scenes,
                      { text: "", label: "Next scene", visual: "Auto" },
                    ],
                  })
                }
              >
                <Plus />
                Add scene
              </button>
            )}
            <Field
              label="Description"
              value={p.description}
              set={(description) => patch({ description })}
            />
            <Field
              label="Source references"
              value={p.sources}
              set={(sources) => patch({ sources })}
            />
          </div>
          <div className="inspector">
            <video
              controls
              playsInline
              src={demo && selectedFilm ? "/echo.mp4" : "/signal.mp4"}
              poster={demo && selectedFilm ? "/echo.jpg" : "/cover.jpg"}
            />
            <p>Original sample · render to see edits</p>
            <Field
              label="Brand"
              value={p.brand}
              set={(brand) => patch({ brand })}
            />
            <Field
              label="Scene pause (seconds)"
              options={["0.2", "0.38", "0.6", "0.9"]}
              value={p.pause}
              set={(v) => patch({ pause: Number(v) })}
            />
            <label>
              Pronunciation • name = spoken form
              <textarea
                key={p.title}
                defaultValue={Object.entries(p.dictionary)
                  .map(([k, v]) => k + "=" + v)
                  .join("\n")}
                onBlur={(e) =>
                  patch({
                    dictionary: Object.fromEntries(
                      e.target.value
                        .split("\n")
                        .map((x) => x.split("=").map((v) => v.trim()))
                        .filter((x) => x.length === 2 && x[0] && x[1]),
                    ),
                  })
                }
              />
            </label>
            {style}
            {!demo && target}
          </div>
        </section>
        {!p.idea && (
          <section className="timeline">
            <h3>Storyboard · estimated lengths</h3>
            {["Visual", "Voice", "Music", "Caption"].map((k, i) => (
              <div key={k}>
                <span>{k}</span>
                {p.scenes.map((s, j) => (
                  <b key={j} style={{ flex: s.text.split(" ").length }}>
                    {
                      [s.visual, p.voice, p.music ? "Orbit" : "Off", p.caption][
                        i
                      ]
                    }
                  </b>
                ))}
              </div>
            ))}
          </section>
        )}
      </>
    ) : null;
  if (demo)
    return (
      <Tour
        p={p}
        films={films}
        selected={selectedFilm}
        choose={(i) => {
          selectFilm(i);
          set(films[i]);
          U([]);
          R([]);
        }}
        patch={patch}
        exit={enter}
      >
        {editor}
      </Tour>
    );
  return (
    <div className="shell">
      {notice}
      <aside>
        <Logo />
        {nav.map((n, i) => {
          const Icon = icons[i];
          return (
            <button
              key={n}
              className={page === n ? "on" : ""}
              onClick={() => {
                go(n);
                S(1);
                M("");
              }}
            >
              <Icon />
              {n}
            </button>
          );
        })}
      </aside>
      <main className="workspace">
        <header>
          <h2>{page}</h2>
          <span>
            {data?.user.paused
              ? "Queue paused"
              : online
                ? "● Agent connected"
                : "○ Agent offline"}
          </span>
          {page !== "Studio" && !demo && (
            <button className="green" onClick={() => go("Studio")}>
              <Plus />
              Create video
            </button>
          )}
        </header>
        {page === "Dashboard" && (
          <>
            <h3>
              {channels.map((c) => c.name).join(", ") || "No channel connected"}
            </h3>
            <button onClick={() => go("Settings")}>Manage connection</button>{" "}
            <button onClick={() => go("Series")}>
              {data?.series.length || 0} saved series
            </button>
            <h3>Awaiting review</h3>
            {rows(jobs.filter((j) => j.state === "Review"))}
            <h3>Queue & upcoming posts</h3>
            {rows(
              jobs.filter(
                (j) => !["Review", "Published", "Cancelled"].includes(j.state),
              ),
            )}
            <h3>Published uploads</h3>
            {rows(jobs.filter((j) => j.video))}
          </>
        )}
        {page === "Series" && (
          <>
            <div className="row">
              {data?.series.map((s) => (
                <button
                  key={s.id}
                  onClick={() => {
                    patch(JSON.parse(s.config));
                    S(1);
                  }}
                >
                  {s.id}
                </button>
              ))}
            </div>
            <h3>
              Step {step} of 3 ·{" "}
              {["Audience", "Direction", "Schedule"][step - 1]}
            </h3>
            <section className="form">
              {step === 1 ? (
                <>
                  <Field
                    label="Series name / wordmark"
                    value={p.brand}
                    set={(brand) => patch({ brand })}
                  />
                  <label>
                    Niche or custom category
                    <input
                      list="niches"
                      value={p.niche}
                      onChange={(e) => {
                        const niche = e.target.value;
                        const entry = Object.entries(presets).find(
                          ([k]) => k === niche,
                        )?.[1];
                        patch(
                          entry
                            ? project.parse({
                                ...p,
                                niche,
                                style: entry[1],
                                voice: entry[3],
                                speed: entry[4],
                                caption: entry[5],
                                music: entry[6],
                              })
                            : { niche },
                        );
                      }}
                    />
                    <datalist id="niches">
                      {Object.keys(presets).map((k) => (
                        <option key={k}>{k}</option>
                      ))}
                    </datalist>
                  </label>
                  <Field
                    label="Audience"
                    value={p.audience}
                    set={(audience) => patch({ audience })}
                  />
                  <Field
                    label="Recurring idea • needs configured script model"
                    value={p.idea}
                    set={(idea) => patch({ idea })}
                  />
                  <p>
                    Story angles · ranked by narrative, visuals and prior use
                  </p>
                  {ideas(
                    p,
                    jobs.map((j) => JSON.parse(j.project)),
                  )
                    .slice(0, 3)
                    .map((t) => (
                      <button
                        key={t.idea}
                        onClick={() => patch({ idea: t.idea })}
                      >
                        {t.idea}
                      </button>
                    ))}
                </>
              ) : step === 2 ? (
                <>
                  {style}
                  <Field
                    label="Target seconds for AI"
                    value={p.duration}
                    options={["15", "30", "45", "60"]}
                    set={(v) => patch({ duration: +v })}
                  />
                </>
              ) : (
                <>
                  {target}
                  <Field
                    label="Mode"
                    options={["Manual", "Assisted", "Autopilot"]}
                    value={p.mode}
                    set={(v) => patch({ mode: v as Project["mode"] })}
                  />
                  <Field
                    label="Frequency"
                    value={p.frequency}
                    options={["Daily", "Weekly"]}
                    set={(v) => patch({ frequency: v as Project["frequency"] })}
                  />
                  {p.frequency === "Weekly" && (
                    <Field
                      label="Weekday • Sunday = 0"
                      options={"0123456".split("")}
                      value={p.day}
                      set={(v) => patch({ day: +v })}
                    />
                  )}
                  <Field
                    type="time"
                    label="Generation time"
                    value={p.time}
                    set={(time) => patch({ time })}
                  />
                  <Field
                    label="IANA time zone"
                    value={p.zone}
                    set={(zone) => patch({ zone })}
                  />
                  <p>
                    Recurring generation requires an idea. All uploads require
                    individual approval in this build.
                  </p>
                </>
              )}
              <div className="row">
                {step > 1 && <button onClick={() => S(step - 1)}>Back</button>}
                <button
                  className="green"
                  onClick={() =>
                    step < 3
                      ? S(step + 1)
                      : act(async () => {
                          await api("series", p);
                          await reload();
                          go("Studio");
                        })
                  }
                >
                  {step < 3 ? "Next" : "Save series"}
                </button>
              </div>
            </section>
          </>
        )}
        {page === "Studio" && editor}
        {page === "Calendar" && (
          <>
            <button onClick={() => L(!list)}>
              {list ? "Calendar view" : "List view"}
            </button>
            {list ? (
              rows(jobs)
            ) : (
              <div className="days">
                {[...Array(35)].map((_, i) => {
                  const day = new Date();
                  day.setDate(day.getDate() + i - 7);
                  return (
                    <div key={i}>
                      {day.toLocaleDateString(undefined, {
                        weekday: "short",
                        day: "numeric",
                        month: "short",
                      })}
                      {jobs
                        .filter(
                          (j) =>
                            new Date(j.due || j.updated).toDateString() ===
                            day.toDateString(),
                        )
                        .map((j) => (
                          <button key={j.id} onClick={() => open(j)}>
                            {JSON.parse(j.project).title} · {j.state}
                          </button>
                        ))}
                    </div>
                  );
                })}
              </div>
            )}
          </>
        )}
        {page === "Review" && job && review && (
          <>
            <h3>
              {rep?.title || review.title} · {job.state}
            </h3>
            <p>{job.error}</p>
            {["Cancelled", "Failed"].includes(job.state) ? (
              <button onClick={() => action(job, "retry")}>Retry</button>
            ) : !rep ? (
              <button onClick={() => action(job, "cancel")}>
                Cancel render
              </button>
            ) : (
              <section className="editor">
                <div>
                  <video
                    controls
                    playsInline
                    src={"/api/file/" + job.id + "/mp4"}
                  />
                  <div className="row">
                    {["mp4", "srt", "vtt", "wav", "json"].map((f) => (
                      <a
                        key={f}
                        download={"film." + f}
                        href={"/api/file/" + job.id + "/" + f}
                      >
                        {f.toUpperCase()}
                      </a>
                    ))}
                  </div>
                </div>
                <div>
                  <p>
                    {rep.width}px wide · {rep.seconds.toFixed(1)} s · {rep.lufs}{" "}
                    LUFS · {rep.peak} dBTP
                  </p>
                  {Object.entries(rep.checks).map(([k, v]) => (
                    <span key={k}>
                      {k} {v ? "✓" : "failed"} &nbsp;
                    </span>
                  ))}
                  <p>{rep.description}</p>
                  {!!rep.media?.length && <details><summary>Generated media provenance</summary>{rep.media.map((m) => <p key={m.scene}>Scene {m.scene}: {m.kind ?? "Upload"} · {m.provider}{m.cacheHit ? " (cached)" : ""}</p>)}</details>}
                  {rep.scores && (
                    <details>
                      <summary>Editing heuristics</summary>
                      {Object.entries(rep.scores).map(([k, v]) => (
                        <p key={k}>
                          {k} · {v} / 100
                        </p>
                      ))}
                      <p>
                        Based on scene variety, cue lengths, audio levels and
                        repeated lines. Review the actual film for relevance and
                        accuracy.
                      </p>
                    </details>
                  )}
                  <button
                    onClick={() => {
                      patch({
                        ...review,
                        title: rep.title,
                        description: rep.description,
                        continuity: rep.continuity ?? p.continuity,
                        idea: "",
                        scenes: rep.scenes,
                      });
                      go("Studio");
                    }}
                  >
                    Edit this cut
                  </button>
                  {job.video ? (
                    <>
                      <a href={"https://youtu.be/" + job.video}>
                        Open on YouTube ↗
                      </a>{" "}
                      <button
                        onClick={() =>
                          act(async () => {
                            const result = await api<{
                              uploadStatus: string;
                              privacyStatus: string;
                            }>("status/" + job.id, {});
                            setStatus(
                              result.uploadStatus +
                                " • " +
                                result.privacyStatus,
                            );
                          })
                        }
                      >
                        Check YouTube status
                      </button>
                      <p>{status}</p>
                    </>
                  ) : job.state === "Upload failed" ? (
                    <button onClick={() => action(job, "resume")}>
                      Resume after checking Studio
                    </button>
                  ) : job.state === "Uploading" ? (
                    <p>Uploading</p>
                  ) : review.preview || !review.channel || !rep.passQA ? (
                    <p>
                      Scheduling requires full quality, a selected channel and
                      passing technical checks.
                    </p>
                  ) : (
                    <>
                      <h3>
                        Upload to{" "}
                        {channels.find((c) => c.id === review.channel)?.name ||
                          "disconnected channel"}
                      </h3>
                      <Field
                        label="Visibility"
                        value={privacy}
                        options={
                          data?.audited && review.mode === "Autopilot"
                            ? ["private", "unlisted", "public"]
                            : ["private"]
                        }
                        set={P}
                      />
                      <Field
                        label="Made for kids?"
                        value={kids}
                        options={["", "Yes", "No"]}
                        set={A}
                      />
                      <Field
                        label="Realistic altered or synthetic content?"
                        value={syn}
                        options={["", "Yes", "No"]}
                        set={Y}
                      />
                      <Field
                        label="Local upload time • blank for next cycle"
                        type="datetime-local"
                        value={date}
                        set={T}
                      />
                      <p>
                        Confirm accuracy, originality, publishing rights,
                        credits, audience and disclosure. Uploads run on the
                        next eligible five-minute cycle.
                      </p>
                      <button
                        className="green"
                        disabled={!kids || !syn}
                        onClick={() => {
                          if (
                            confirm(
                              "Approve " +
                                privacy +
                                " upload of " +
                                rep.title +
                                " to " +
                                review.channel +
                                "?",
                            )
                          )
                            action(job, "schedule", {
                              privacyStatus: privacy,
                              kids: kids === "Yes",
                              synthetic: syn === "Yes",
                              approved: true,
                              due: date ? new Date(date).getTime() : Date.now(),
                              channel: review.channel,
                            });
                        }}
                      >
                        Approve & schedule
                      </button>
                      {job.state === "Scheduled" && (
                        <button onClick={() => action(job, "unschedule")}>
                          Cancel schedule
                        </button>
                      )}
                    </>
                  )}
                </div>
              </section>
            )}
          </>
        )}
        {page === "Assets" && (
          <>
            <h3>Scene images</h3>
            <Field label="Source or creator" value={origin} set={O} />
            <Field label="License and attribution" value={license} set={K} />
            <input
              aria-label="Upload image"
              disabled={!origin || !license}
              type="file"
              accept="image/png,image/jpeg,video/mp4"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file)
                  act(async () => {
                    await api(
                      "assets?" +
                        new URLSearchParams({
                          origin,
                          license,
                          name: file.name,
                        }),
                      file,
                    );
                    await reload();
                  });
              }}
            />
            <p>
              JPEG, PNG or silent-use MP4 up to 20 MB. Choose the file in a
              scene’s visual menu.
            </p>
            {!demo &&
              data?.assets.map((a) => (
                <article key={a.id}>
                  {a.name} · {a.origin} · {a.license}
                </article>
              ))}
            <h3>Included templates</h3>
            {styles.map((s) => (
              <button
                key={s}
                onClick={() => {
                  patch({ style: s });
                  go("Studio");
                }}
              >
                {s}
              </button>
            ))}
          </>
        )}
        {page === "Analytics" && (
          <>
            <h3>Previous 28 days</h3>
            {channels.map((c) => (
              <button
                key={c.id}
                onClick={() =>
                  act(async () => {
                    Q(undefined);
                    Q(await api<Stats>("channel/" + c.id + "/metrics", {}));
                  })
                }
              >
                {c.name} · Retrieve metrics
              </button>
            ))}
            {!stats?.rows?.length ? (
              <p>
                Metrics unavailable. Select a connected channel to request its
                report.
              </p>
            ) : (
              stats.columnHeaders?.map((h, i) => (
                <article key={h.name}>
                  {h.name} · {stats.rows?.[0][i] ?? "Unavailable"}
                </article>
              ))
            )}
          </>
        )}
        {page === "Settings" && (
          <>
            <h3>Connected accounts</h3>
            {channels.map((c) => (
              <button
                key={c.id}
                onClick={() =>
                  act(async () => {
                    if (confirm("Revoke access for " + c.name + "?")) {
                      await api("channel/" + c.id + "/revoke", {});
                      Q(undefined);
                      await reload();
                    }
                  })
                }
              >
                Disconnect {c.name}
              </button>
            ))}
            <button
              onClick={() =>
                act(async () => {
                  location.assign(
                    (await api<{ url: string }>("connect", {})).url,
                  );
                })
              }
            >
              Connect YouTube
            </button>
            <h3>Rendering agent</h3>
            <p>
              Kokoro · FFmpeg · optional Ollama
              <br />
              Last check-in{" "}
              {data?.user.heartbeat
                ? new Date(data.user.heartbeat).toLocaleString()
                : "unavailable"}
            </p>
            <button
              onClick={() =>
                act(async () => {
                  await api("pause", {});
                  await reload();
                })
              }
            >
              {data?.user.paused ? "Resume jobs" : "Stop new work & uploads"}
            </button>
            <p>
              In-flight transfers may finish. Configure keys and providers on
              the host.
            </p>
            <h3>Requests today · UTC</h3>
            {data?.usage.map((u) => (
              <p key={u.provider}>
                {u.provider} · {u.n}
              </p>
            ))}
            <button
              onClick={() =>
                act(async () => {
                  await api("logout", {});
                  localStorage.removeItem("rfDraft");
                  location.reload();
                })
              }
            >
              Sign out and clear draft
            </button>
          </>
        )}
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
