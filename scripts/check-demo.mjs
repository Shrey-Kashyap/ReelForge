import { readFileSync } from "node:fs";
import { strict as assert } from "node:assert";

const dist = new URL("../apps/demo/dist/", import.meta.url);
const read = (name) => readFileSync(new URL(name, dist), "utf8");
const marker = JSON.parse(read("release.json"));
const entry = read("index.html").match(/src="\/(assets\/index-[\w-]+\.js)"/)?.[1];
assert.ok(entry, "Missing demo entry script");
const js = read(entry);
assert.deepEqual(marker.steps, ["Channel", "Series", "Studio", "Review", "Schedule", "Analytics"]);
for (const heading of ["Plan your YouTube Short", "Choose a series", "Direct each scene", "Review your Short", "Plan an upload", "Track performance"]) {
  assert.ok(js.includes(heading), "Missing walkthrough step: " + heading);
}
console.log("Verified", marker.release, entry);
