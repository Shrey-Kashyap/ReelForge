import { z } from "zod";
export const styles = [
  "Cinematic documentary",
  "Dark mystery",
  "Minimal educational",
  "Animated storytelling",
  "Historical illustration",
  "Modern technology explainer",
] as const;
export const visuals = [
  "Auto",
  "Eclipse",
  "Signal",
  "Orbit",
  "Network",
  "Stars",
  "Type",
] as const;
export const mediaModes = ["Procedural", "AI images", "AI video"] as const;
export const motions = ["Push in", "Pull back", "Pan left", "Pan right", "Locked"] as const;
export const deliveries = ["Natural", "Urgent", "Intimate", "Reflective", "Wonder"] as const;
const short = z.string().trim().min(1).max(100);
export const scene = z.object({
  text: z.string().trim().min(1).max(320),
  label: short,
  visual: z.enum(visuals),
  asset: z.uuid().optional(),
  prompt: z.string().max(1200).optional(),
  motion: z.enum(motions).optional(),
  delivery: z.enum(deliveries).optional(),
});
export const project = z.object({
  title: short,
  brand: short,
  niche: short,
  style: z.enum(styles),
  mediaMode: z.enum(mediaModes).default("Procedural"),
  continuity: z.string().max(1200).default(""),
  voice: z.enum(["af_heart", "am_michael", "bf_emma", "bm_george"]),
  speed: z.number().min(0.75).max(1.35),
  caption: z.enum(["Highlight", "Plain"]),
  music: z.boolean(),
  scenes: z.array(scene).min(1).max(16),
  pause: z.number().min(0.15).max(1).default(0.38),
  description: z.string().max(3000).default(""),
  sources: z.string().max(1400).default(""),
  dictionary: z.record(short, short).default({}),
  preview: z.boolean().default(false),
  idea: z.string().max(250).default(""),
  duration: z.number().int().min(15).max(60).default(45),
  audience: short.default("Curious adults"),
  mode: z.enum(["Manual", "Assisted", "Autopilot"]).default("Assisted"),
  time: z.iso.time({ precision: -1 }).default("18:00"),
  zone: short.default("Asia/Kolkata"),
  frequency: z.enum(["Daily", "Weekly"]).default("Daily"),
  day: z.number().int().min(0).max(6).default(1),
  channel: z.string().max(90).default(""),
});
export type Project = z.infer<typeof project>;
export const stages = [
  "Planning",
  "Assets",
  "Narration",
  "Rendering",
  "Quality Check",
  "Review",
];
export function next(a: string, b: string) {
  return stages.includes(a) && stages.indexOf(a) + 1 === stages.indexOf(b);
}
export function slot(p: Project, now: Date) {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", {
      timeZone: p.zone,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    })
      .formatToParts(now)
      .map((x) => [x.type, x.value]),
  );
  const date = [parts.year, parts.month, parts.day].join("-");
  const [h, m] = p.time.split(":").map(Number);
  const diff = (+parts.hour - h) * 60 + Number(parts.minute) - m;
  return diff >= 0 &&
    diff < 5 &&
    (p.frequency === "Daily" || new Date(date).getUTCDay() === p.day)
    ? date
    : null;
}
