import test from "node:test";
import assert from "node:assert/strict";
import { project, next, slot, stages } from "../../packages/contracts/index";
import signal from "../../examples/signal.json";
import { vault, type Env } from "../../apps/api/google";
test("reject incomplete scenes and arbitrary assets", () => {
  for (const scenes of [
    [],
    [{ ...signal.scenes[0], asset: "../file" }],
    [{ ...signal.scenes[0], text: " " }],
  ]) {
    assert.equal(project.safeParse({ ...signal, scenes }).success, false);
  }
});
test("preview and unattended modes are opt in", () => {
  const p = project.parse(signal);
  assert.equal(p.mode, "Assisted");
  assert.equal(p.preview, false);
});
test("enforce rendering order", () => {
  for (let i = 0; i < stages.length - 1; i++)
    assert.ok(next(stages[i], stages[i + 1]));
  assert.ok(!next("Planning", "Review"));
  assert.ok(!next("Review", "Published"));
});
test("local windows include minutes between cron ticks", () => {
  const p = project.parse({ ...signal, time: "18:03" });
  assert.equal(slot(p, new Date("2026-12-26T12:35Z")), "2026-12-26");
  assert.equal(slot(p, new Date("2026-12-26T12:40Z")), null);
  assert.equal(
    slot({ ...p, frequency: "Weekly", day: 1 }, new Date("2026-12-26T12:35Z")),
    null,
  );
});
test("credential envelopes roundtrip and rotate IVs", async () => {
  const e = { VAULT_KEY: btoa("z".repeat(32)) } as Env;
  const s = await vault(e, "example");
  assert.notEqual(s, await vault(e, "example"));
  assert.equal(await vault(e, s, true), "example");
});
import { ideas, similarity } from "../../packages/templates/topics";
import { choose } from "../../packages/provider-sdk";
test("used topics are downranked", () => {
  const p = project.parse(signal);
  const first = ideas(p, [])[0].idea;
  assert.notEqual(first, ideas(p, [{ ...p, idea: first }])[0].idea);
  assert.equal(similarity("Word!", "word"), 1);
});
test("only choose authorized available providers", async () => {
  const provider = (available: boolean) => ({
    health: async () => ({ available }),
    run: async () => available,
  });
  const available = provider(true);
  assert.equal(await choose([provider(false), available]), available);
  await assert.rejects(() => choose([provider(false)]));
});

test("AI media is explicit and shot directions survive validation", () => {
  assert.equal(project.parse(signal).mediaMode, "Procedural");
  const p = project.parse({...signal, mediaMode: "AI video", continuity: "A single room", scenes: [{...signal.scenes[0], prompt: "Character opens a door", motion: "Push in", delivery: "Intimate"}]});
  assert.equal(p.scenes[0].motion, "Push in");
  assert.equal(p.scenes[0].delivery, "Intimate");
  assert.equal(p.continuity, "A single room");
  assert.equal(project.safeParse({...signal, mediaMode:"unapproved provider"}).success,false);
});
