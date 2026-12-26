import type { Context } from "hono";
import { getCookie, setCookie } from "hono/cookie";
export type Env = {
  DB: D1Database;
  MEDIA: R2Bucket;
  OWNER_KEY: string;
  AGENT_KEY: string;
  VAULT_KEY: string;
  GOOGLE_ID: string;
  GOOGLE_SECRET: string;
  ORIGIN: string;
  AUDITED?: string;
};
export type C = Context<{ Bindings: Env }>;
const oauth = "https://oauth2.googleapis.com/";
const base = "https://www.googleapis.com/youtube/v3/";
const enc = new TextEncoder();
const b64 = (a: ArrayBuffer) => btoa(String.fromCharCode(...new Uint8Array(a)));
const bytes = (s: string) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
export const digest = async (s: string) =>
  b64(await crypto.subtle.digest("SHA-256", enc.encode(s)));
export async function vault(e: Env, input: string, decode = false) {
  const key = await crypto.subtle.importKey(
    "raw",
    bytes(e.VAULT_KEY),
    "AES-GCM",
    false,
    ["encrypt", "decrypt"],
  );
  if (decode) {
    const [iv, v] = input.split(".");
    return new TextDecoder().decode(
      await crypto.subtle.decrypt(
        { name: "AES-GCM", iv: bytes(iv) },
        key,
        bytes(v),
      ),
    );
  }
  const iv = crypto.getRandomValues(new Uint8Array(12));
  return (
    b64(iv.buffer) +
    "." +
    b64(
      await crypto.subtle.encrypt(
        { name: "AES-GCM", iv },
        key,
        enc.encode(input),
      ),
    )
  );
}
export async function budget(e: Env, name: string, max: number) {
  const row = await e.DB.prepare(
    "INSERT INTO usage VALUES(date('now'),?,1) ON CONFLICT(day,provider) DO UPDATE SET n=n+1 WHERE n<? RETURNING n",
  )
    .bind(name, max)
    .first();
  if (!row) throw Error("Daily local limit reached");
}
async function token(e: Env, args: Record<string, string>) {
  const res = await fetch(oauth + "token", {
    method: "POST",
    body: new URLSearchParams({
      ...args,
      client_id: e.GOOGLE_ID,
      client_secret: e.GOOGLE_SECRET,
    }),
  });
  if (!res.ok) throw Error("Reconnect YouTube");
  return res.json<{ access_token: string; refresh_token?: string }>();
}
export async function connect(c: C) {
  const e = c.env;
  if (!e.GOOGLE_ID || !e.GOOGLE_SECRET || !e.VAULT_KEY)
    return c.text("Configure Google credentials first", 409);
  const state = crypto.randomUUID(),
    verifier = crypto.randomUUID() + crypto.randomUUID();
  await e.DB.prepare("INSERT INTO auth VALUES(?,?,?)")
    .bind(state, verifier, Date.now() + 600000)
    .run();
  setCookie(c, "rfstate", state, {
    httpOnly: true,
    sameSite: "Lax",
    secure: e.ORIGIN.startsWith("https:"),
    path: "/",
    maxAge: 600,
  });
  return c.json({
    url:
      "https://accounts.google.com/o/oauth2/v2/auth?" +
      new URLSearchParams({
        client_id: e.GOOGLE_ID,
        redirect_uri: e.ORIGIN + "/api/callback",
        response_type: "code",
        scope: ["youtube.upload", "youtube.readonly", "yt-analytics.readonly"]
          .map((x) => "https://www.googleapis.com/auth/" + x)
          .join(" "),
        access_type: "offline",
        prompt: "consent",
        state,
        code_challenge_method: "S256",
        code_challenge: (await digest(verifier))
          .replaceAll("+", "-")
          .replaceAll("/", "_")
          .replace(/=+$/, ""),
      }),
  });
}
export async function callback(c: C) {
  const state = getCookie(c, "rfstate"),
    e = c.env;
  if (!state || state !== c.req.query("state"))
    return c.text("Invalid authorization", 403);
  const a = await e.DB.prepare(
    "DELETE FROM auth WHERE id=? AND expires>? RETURNING value",
  )
    .bind(state, Date.now())
    .first<{ value: string }>();
  if (!a) return c.text("Expired authorization", 403);
  const t = await token(e, {
    code: c.req.query("code") || "",
    code_verifier: a.value,
    grant_type: "authorization_code",
    redirect_uri: e.ORIGIN + "/api/callback",
  });
  if (!t.refresh_token) return c.text("Offline authorization required", 409);
  const r = await fetch(base + "channels?mine=true&part=snippet", {
    headers: { Authorization: "Bearer " + t.access_token },
  });
  const ch = (
    await r.json<{ items: { id: string; snippet: { title: string } }[] }>()
  ).items?.[0];
  if (!ch) return c.text("No channel found", 409);
  await e.DB.prepare(
    "INSERT OR REPLACE INTO channels(id,name,credential) VALUES(?,?,?)",
  )
    .bind(ch.id, ch.snippet.title, await vault(e, t.refresh_token))
    .run();
  return c.redirect("/");
}
async function access(e: Env, id: string, revoke = false) {
  const ch = await e.DB.prepare("SELECT credential FROM channels WHERE id=?")
    .bind(id)
    .first<{ credential: string }>();
  if (!ch) throw Error("Missing channel");
  const refresh_token = await vault(e, ch.credential, true);
  if (revoke) {
    const r = await fetch(oauth + "revoke", {
      method: "POST",
      body: new URLSearchParams({ token: refresh_token }),
    });
    if (!r.ok) throw Error("Revocation failed");
    await e.DB.prepare("DELETE FROM channels WHERE id=?").bind(id).run();
    return "";
  }
  return (
    "Bearer " +
    (await token(e, { grant_type: "refresh_token", refresh_token }))
      .access_token
  );
}
export async function metrics(c: C, id: string, revoke: boolean) {
  const e = c.env;
  await budget(e, "channel", 100);
  const Authorization = await access(e, id, revoke);
  if (revoke) return c.json({ ok: true });
  const date = (offset: number) =>
    new Date(Date.now() - 86400000 * offset).toISOString().slice(0, 10);
  const r = await fetch(
    "https://youtubeanalytics.googleapis.com/v2/reports?" +
      new URLSearchParams({
        ids: "channel==MINE",
        startDate: date(28),
        endDate: date(1),
        metrics:
          "views,estimatedMinutesWatched,averageViewDuration,likes,comments,subscribersGained,subscribersLost",
      }),
    { headers: { Authorization } },
  );
  if (!r.ok) return c.text("Analytics unavailable", 409);
  const data = await r.json();
  await e.DB.prepare("INSERT INTO snapshots(channel,ts,metrics) VALUES(?,?,?)")
    .bind(id, Date.now(), JSON.stringify(data))
    .run();
  return c.json(data);
}
export async function videoStatus(c: C, id: string) {
  const e = c.env;
  const j = await e.DB.prepare(
    "SELECT video,channel FROM jobs WHERE id=? AND video IS NOT NULL",
  )
    .bind(id)
    .first<{ video: string; channel: string }>();
  if (!j) return c.notFound();
  await budget(e, "channel", 100);
  const Authorization = await access(e, j.channel);
  const r = await fetch(
    base + "videos?part=status&id=" + encodeURIComponent(j.video),
    { headers: { Authorization } },
  );
  const data = await r.json<{
    items?: { status: { uploadStatus: string; privacyStatus: string } }[];
  }>();
  return data.items?.length
    ? c.json(data.items[0].status)
    : c.text("Status unavailable", 409);
}
export async function upload(e: Env) {
  const job = await e.DB.prepare(
    "UPDATE jobs SET state='Uploading',updated=? WHERE id=(SELECT id FROM jobs WHERE state='Scheduled' AND due<=? AND (SELECT paused FROM users)=0 ORDER BY due LIMIT 1) RETURNING *",
  )
    .bind(Date.now(), Date.now())
    .first<Record<string, string>>();
  if (!job) return;
  const save = async (
    state: string,
    video: string | null,
    error: string | null,
  ) =>
    e.DB.prepare("UPDATE jobs SET state=?,video=?,error=?,updated=? WHERE id=?")
      .bind(state, video, error, Date.now(), job.id)
      .run();
  try {
    await budget(e, "uploads", 3);
    const Authorization = await access(e, job.channel);
    const p = JSON.parse(job.project),
      policy = JSON.parse(job.policy);
    if (
      policy.privacyStatus !== "private" &&
      (e.AUDITED !== "yes" || p.mode !== "Autopilot" || !policy.approved)
    )
      throw Error();
    const key = job.id + "/mp4",
      obj = await e.MEDIA.head(key);
    if (!obj) throw Error();
    let url: string,
      offset = 0;
    if (job.session) {
      url = await vault(e, job.session, true);
      const r = await fetch(url, {
        method: "PUT",
        redirect: "manual",
        headers: { Authorization, "Content-Range": "bytes */" + obj.size },
        body: new Uint8Array(0),
      });
      if (r.ok) {
        const id = (await r.json<{ id: string }>()).id;
        if (!id) throw Error();
        await save("Published", id, null);
        return;
      }
      if (r.status !== 308) throw Error();
      offset = Number(r.headers.get("Range")?.split("-")[1] ?? -1) + 1;
    } else {
      const r = await fetch(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        {
          method: "POST",
          headers: {
            Authorization,
            "Content-Type": "application/json",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": String(obj.size),
          },
          body: JSON.stringify({
            snippet: {
              title: p.title,
              description: p.description + "\n" + p.sources,
            },
            status: {
              privacyStatus: policy.privacyStatus,
              selfDeclaredMadeForKids: policy.kids,
              containsSyntheticMedia: policy.synthetic,
            },
          }),
        },
      );
      url = r.headers.get("Location") || "";
      if (
        !r.ok ||
        ![
          "https://www.googleapis.com",
          "https://upload.youtube.com",
          "https://youtube.googleapis.com",
        ].includes(new URL(url).origin)
      )
        throw Error();
      await e.DB.prepare("UPDATE jobs SET session=? WHERE id=?")
        .bind(await vault(e, url), job.id)
        .run();
    }
    if (await e.DB.prepare("SELECT paused FROM users").first("paused"))
      throw Error();
    const body = await e.MEDIA.get(key, { range: { offset } });
    if (!body) throw Error();
    const r = await fetch(url, {
      method: "PUT",
      redirect: "manual",
      headers: {
        Authorization,
        "Content-Type": "video/mp4",
        "Content-Range":
          "bytes " + offset + "-" + (obj.size - 1) + "/" + obj.size,
      },
      body: body.body,
    });
    if (!r.ok) throw Error();
    const id = (await r.json<{ id: string }>()).id;
    if (!id) throw Error();
    await save("Published", id, null);
  } catch {
    await save(
      "Upload failed",
      null,
      "Check channel, quota and YouTube Studio before resuming.",
    );
  }
}
