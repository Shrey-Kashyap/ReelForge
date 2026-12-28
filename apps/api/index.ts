import { Hono } from "hono";
import { getCookie, setCookie } from "hono/cookie";
import { bodyLimit } from "hono/body-limit";
import { z } from "zod";
import { project, next, slot, type Project } from "../../packages/contracts";
import {
  type Env,
  videoStatus,
  connect,
  callback,
  metrics,
  upload,
  budget,
  digest,
} from "./google";
const app = new Hono<{ Bindings: Env }>().basePath("/api");
const now = () => Date.now();
const id = () => crypto.randomUUID();
const bad = "Invalid request or state";
app.onError((err, c) =>
  c.text(
    err instanceof z.ZodError
      ? "Check fields and scene lengths"
      : err.message === "Daily local limit reached"
        ? err.message
        : "Operation failed. Check configuration and inputs.",
    400,
  ),
);
app.use("*", async (c, n) => {
  const e = c.env,
    path = c.req.path,
    agent = path.startsWith("/api/agent/");
  c.header("Cache-Control", "no-store");
  c.header("X-Content-Type-Options", "nosniff");
  if (
    !e.ORIGIN ||
    !e.OWNER_KEY ||
    !e.AGENT_KEY ||
    e.OWNER_KEY.length < 32 ||
    e.AGENT_KEY.length < 32 ||
    e.AGENT_KEY === e.OWNER_KEY
  )
    return c.text("Set secrets first", 503);
  if (agent) {
    if (c.req.header("Authorization") !== "Bearer " + e.AGENT_KEY)
      return c.text("Unauthorized", 401);
  } else {
    if (
      c.req.method !== "GET" &&
      (c.req.header("Origin") !== e.ORIGIN || c.req.header("X-Studio") !== "1")
    )
      return c.text("Origin required", 403);
    if (path != "/api/login") {
      const key = getCookie(c, "rf");
      if (
        !key ||
        !(await e.DB.prepare(
          "SELECT id FROM auth WHERE id=? AND value=? AND expires>?",
        )
          .bind(await digest(key), "owner", now())
          .first())
      )
        return c.text("Sign in", 401);
    }
  }
  await n();
});
app.use("*", bodyLimit({ maxSize: 70_000_000 }));
app.post("/login", async (c) => {
  const e = c.env;
  const ip = c.req.header("cf-connecting-ip") || "local";
  await budget(
    e,
    "login-" +
      (await digest(ip)).slice(0, 15) +
      "-" +
      Math.floor(now() / 3600000),
    20,
  );
  if ((await c.req.text()) !== e.OWNER_KEY) return c.text("Invalid key", 401);
  const key = id() + id();
  await e.DB.prepare("INSERT INTO auth VALUES(?,'owner',?)")
    .bind(await digest(key), now() + 28800000)
    .run();
  setCookie(c, "rf", key, {
    secure: e.ORIGIN.startsWith("https:"),
    httpOnly: true,
    sameSite: "Lax",
    path: "/",
    maxAge: 28800,
  });
  return c.json(true);
});
app.post("/logout", async (c) => {
  await c.env.DB.prepare("DELETE FROM auth WHERE id=?")
    .bind(await digest(getCookie(c, "rf")!))
    .run();
  return c.json(true);
});
app.get("/state", async (c) => {
  const [user, series, jobs, assets, channels, usage] = await c.env.DB.batch(
    [
      "SELECT * FROM users",
      "SELECT * FROM series ORDER BY updated DESC",
      "SELECT id,project,state,updated,error,report,due,video FROM jobs ORDER BY created DESC LIMIT 100",
      "SELECT * FROM assets",
      "SELECT id,name FROM channels",
      "SELECT * FROM usage WHERE day=date('now') AND provider NOT LIKE 'login%'",
    ].map((s) => c.env.DB.prepare(s)),
  );
  return c.json({
    user: user.results[0],
    series: series.results,
    jobs: jobs.results,
    assets: assets.results,
    channels: channels.results,
    usage: usage.results,
    audited: c.env.AUDITED === "yes",
  });
});
app.post("/status/:id", (c) => videoStatus(c, c.req.param("id")));
app.post("/connect", connect);
app.get("/callback", callback);
app.post("/channel/:id/:op", (c) =>
  metrics(c, c.req.param("id"), c.req.param("op") === "revoke"),
);
app.post("/pause", async (c) => {
  await c.env.DB.prepare("UPDATE users SET paused=1-paused").run();
  return c.json(true);
});
app.post("/series", async (c) => {
  const p = project.parse(await c.req.json());
  slot(p, new Date());
  await c.env.DB.prepare(
    "INSERT INTO series(id,config,updated) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET config=excluded.config,updated=excluded.updated",
  )
    .bind(p.brand, JSON.stringify(p), now())
    .run();
  return c.json(true);
});
async function enqueue(e: Env, p: Project, key: string) {
  const hash = await digest(key + JSON.stringify(p));
  return e.DB.prepare(
    "INSERT OR IGNORE INTO jobs(id,project,state,created,updated,hash) VALUES(?,?,'Draft',?,?,?) RETURNING id",
  )
    .bind(id(), JSON.stringify(p), now(), now(), hash)
    .first();
}
app.post("/jobs", async (c) => {
  const p = project.parse(await c.req.json());
  await budget(c.env, "render", 30);
  const row = await enqueue(c.env, p, "");
  return row
    ? c.json(row)
    : c.text("This version is already in your calendar.", 409);
});
app.post("/action/:id/:op", async (c) => {
  const { id, op } = c.req.param(),
    db = c.env.DB;
  const change = async (sql: string, ...args: (number | string)[]) => {
    const result = await db
      .prepare("UPDATE jobs SET updated=?," + sql + " AND id=? RETURNING id")
      .bind(now(), ...args, id)
      .first();
    return result ? c.json(result) : c.text(bad, 409);
  };
  if (op === "cancel")
    return change(
      "state='Cancelled',lease=null WHERE state IN ('Draft','Planning','Assets','Narration','Rendering','Quality Check')",
    );
  if (op === "unschedule")
    return change(
      "state='Review',due=null,policy=null WHERE state='Scheduled' AND session IS NULL",
    );
  if (op === "retry")
    return change(
      "state='Draft',attempts=0,lease=null,error=null WHERE state IN ('Failed','Cancelled')",
    );
  if (op === "resume")
    return change(
      "state='Scheduled',due=?,error=null WHERE state='Upload failed'",
      now(),
    );
  if (op !== "schedule") return c.text(bad, 400);
  const b = z
    .object({
      due: z.number().int().positive(),
      channel: z.string().min(1),
      kids: z.boolean(),
      synthetic: z.boolean(),
      privacyStatus: z.enum(["private", "unlisted", "public"]),
      approved: z.literal(true),
    })
    .parse(await c.req.json());
  const j = await db
    .prepare(
      "SELECT project,report FROM jobs WHERE state IN ('Review','Scheduled') AND session IS NULL AND id=?",
    )
    .bind(id)
    .first<{ project: string; report: string }>();
  if (!j || !JSON.parse(j.report).passQA)
    return c.text("Quality gate failed", 409);
  const p = project.parse(JSON.parse(j.project));
  if (
    p.preview ||
    p.channel !== b.channel ||
    !(await db
      .prepare("SELECT id FROM channels WHERE id=?")
      .bind(b.channel)
      .first())
  )
    return c.text("Select the channel before full export.", 409);
  if (
    b.privacyStatus !== "private" &&
    (c.env.AUDITED !== "yes" || p.mode !== "Autopilot")
  )
    return c.text("Private uploads only", 403);
  return change(
    "state='Scheduled',channel=?,due=?,policy=? WHERE state IN ('Review','Scheduled') AND session IS NULL",
    b.channel,
    b.due,
    JSON.stringify(b),
  );
});
app.post("/assets", bodyLimit({ maxSize: 20000000 }), async (c) => {
  const meta = z
    .object({
      name: z.string().min(1).max(160),
      origin: z.string().min(1).max(400),
      license: z.string().min(1).max(220),
    })
    .parse(c.req.query());
  const buf = new Uint8Array(await c.req.arrayBuffer());
  const mime =
    buf[0] === 255 && buf[1] === 216
      ? "image/jpeg"
      : buf[0] === 137 && buf[1] === 80
        ? "image/png"
        : String.fromCharCode(...buf.slice(4, 8)) === "ftyp"
          ? "video/mp4"
          : "";
  if (!mime) return c.text("JPEG, PNG or MP4 only", 400);
  if (buf.length > 20000000) return c.text("File too large", 413);
  const key = id();
  await c.env.MEDIA.put(key, buf, { httpMetadata: { contentType: mime } });
  await c.env.DB.prepare(
    "INSERT INTO assets(id,name,origin,license,created) VALUES(?,?,?,?,?)",
  )
    .bind(key, meta.name, meta.origin, meta.license, now())
    .run();
  return c.json({ id: key });
});
app.get("/agent/asset/:id", async (c) => {
  const obj = await c.env.MEDIA.get(z.uuid().parse(c.req.param("id")));
  return obj ? new Response(obj.body) : c.notFound();
});
app.get("/file/:id/:format", async (c) => {
  const key = z.uuid().parse(c.req.param("id")),
    fmt = z
      .enum(["mp4", "srt", "vtt", "json", "wav"])
      .parse(c.req.param("format"));
  const r = await c.env.MEDIA.get(key + "/" + fmt, {
    range: c.req.raw.headers,
  });
  if (!r) return c.notFound();
  const h = new Headers({
    "Content-Type": {
      mp4: "video/mp4",
      wav: "audio/wav",
      srt: "text/plain",
      vtt: "text/vtt",
      json: "application/json",
    }[fmt],
    "Accept-Ranges": "bytes",
    "Cache-Control": "private,no-store",
  });
  const range = r.range;
  if (range && "offset" in range && range.length != null)
    h.set(
      "Content-Range",
      "bytes " +
        range.offset +
        "-" +
        (range.offset! + range.length - 1) +
        "/" +
        r.size,
    );
  return new Response(r.body, {
    headers: h,
    status: h.has("Content-Range") ? 206 : 200,
  });
});
app.post("/agent/claim", async (c) => {
  const db = c.env.DB;
  await db.prepare("UPDATE users SET heartbeat=?").bind(now()).run();
  const j = await db
    .prepare(
      "UPDATE jobs SET lease=?,state='Planning',attempts=attempts+1,updated=? WHERE id=(SELECT id FROM jobs WHERE state='Draft' AND (SELECT paused FROM users)=0 ORDER BY created LIMIT 1) RETURNING id,lease,project",
    )
    .bind(id(), now())
    .first();
  return c.json(j);
});
app.post("/agent/:id/:step", async (c) => {
  const { id, step } = c.req.param(),
    db = c.env.DB,
    lease = c.req.header("X-Lease") || "";
  const j = await db
    .prepare(
      "SELECT state FROM jobs WHERE id=? AND lease=? AND (SELECT paused FROM users)=0",
    )
    .bind(id, lease)
    .first<{ state: string }>();
  if (!j) return c.text(bad, 409);
  if (
    ["mp4", "vtt", "srt", "json", "wav"].includes(step) &&
    j.state === "Quality Check"
  ) {
    await c.env.MEDIA.put(id + "/" + step, c.req.raw.body);
    return c.json(true);
  }
  if (step === "beat")
    await db.prepare("UPDATE users SET heartbeat=?").bind(now()).run();
  const state = step === "beat" ? j.state : step;
  if (!["beat", "Failed"].includes(step) && !next(j.state, state))
    return c.text(bad, 409);
  let report = null,
    error = null;
  if (state === "Review") {
    if (!(await c.env.MEDIA.head(id + "/mp4"))) return c.text(bad, 409);
    const r = z
      .object({
        title: z.string(),
        description: z.string(),
        continuity: z.string().max(1200).optional(),
        scenes: z.array(z.unknown()),
        checks: z.record(z.string(), z.boolean()),
        passQA: z.boolean(),
        width: z.number(),
      })
      .passthrough()
      .parse(await c.req.json());
    const old = await db
      .prepare("SELECT project FROM jobs WHERE id=?")
      .bind(id)
      .first<string>("project");
    const revised = project.parse({
      ...JSON.parse(old!),
      title: r.title,
      description: r.description,
      ...(r.continuity !== undefined ? { continuity: r.continuity } : {}),
      scenes: r.scenes,
    });
    if (
      ![
        "encoding",
        "portrait",
        "audio",
        "motion",
        "silence",
        "sync",
        "captions",
        "distinct",
      ].every((k) => r.checks[k] === true) ||
      !Object.values(r.checks).every((x) => x === true) ||
      r.width !== (revised.preview ? 540 : 1080)
    )
      r.passQA = false;
    if (revised.idea)
      await db
        .prepare("UPDATE jobs SET project=? WHERE id=? AND lease=?")
        .bind(JSON.stringify(revised), id, lease)
        .run();
    report = JSON.stringify(r);
  }
  if (state === "Failed") error = (await c.req.text()).slice(0, 300);
  const result = await db
    .prepare(
      "UPDATE jobs SET state=?,updated=?,lease=CASE WHEN ? IN ('Failed','Review') THEN NULL ELSE lease END,error=?,report=? WHERE id=? AND lease=? AND state=? RETURNING id",
    )
    .bind(state, now(), state, error, report, id, lease, j.state)
    .first();
  return result ? c.json(true) : c.text(bad, 409);
});
export async function tick(e: Env) {
  const db = e.DB;
  await db
    .prepare("DELETE FROM usage WHERE day < date('now','-30 days')")
    .run();
  await db.prepare("DELETE FROM auth WHERE expires<?").bind(now()).run();
  if (await db.prepare("SELECT paused FROM users").first("paused")) return;
  await db
    .prepare(
      "UPDATE jobs SET state=CASE WHEN attempts<3 THEN 'Draft' ELSE 'Failed' END,lease=null,error='Agent disconnected' WHERE lease IS NOT NULL AND updated<?",
    )
    .bind(now() - 180000)
    .run();
  await db
    .prepare(
      "UPDATE jobs SET state='Upload failed',error='Verify upload before recovery' WHERE state='Uploading' AND updated<?",
    )
    .bind(now() - 1200000)
    .run();
  for (const row of (
    await db
      .prepare("SELECT config FROM series LIMIT 30")
      .all<{ config: string }>()
  ).results) {
    const p = project.parse(JSON.parse(row.config));
    if (p.mode === "Manual" || !p.idea) continue;
    const date = slot(p, new Date());
    if (date) {
      const used = await db
        .prepare(
          "SELECT n FROM usage WHERE day=date('now') AND provider='render'",
        )
        .first<number>("n");
      if (
        (used || 0) < 30 &&
        (await enqueue(
          e,
          { ...p, idea: p.idea + " • " + date, preview: false },
          date,
        ))
      )
        await budget(e, "render", 30);
    }
  }
  await upload(e);
}
export default {
  fetch: app.fetch,
  scheduled: async (_: ScheduledController, e: Env) => tick(e),
};
