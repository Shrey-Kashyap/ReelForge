import type { Project } from "../contracts";
export function similarity(left: string, right: string) {
  const words = (s: string) =>
    new Set(s.toLowerCase().match(/[\p{L}\d]+/gu) || []);
  const a = words(left),
    b = words(right);
  return (
    [...a].filter((w) => b.has(w)).length /
    Math.max(1, new Set([...a, ...b]).size)
  );
}
export function ideas(p: Project, history: Project[]) {
  const term = p.niche;
  return [
    ["Follow one object through the history of " + term, 4, 5],
    ["A common misconception about " + term + " and a test for it", 5, 3],
    ["Show " + term + " in one everyday decision for " + p.audience, 4, 4],
    ["Explain one hidden step in " + term + " with a diagram", 3, 5],
    ["A fictional turning point inspired by " + term, 5, 4],
  ]
    .map(([topic, narrative, visual]) => {
      const idea = String(topic);
      const repeated = Math.max(
        0,
        ...history.map((h) => similarity(idea, h.idea || h.title)),
      );
      return {
        idea,
        score:
          Number(narrative) +
          Number(visual) +
          (p.sources ? 1 : 0) -
          10 * repeated,
      };
    })
    .sort((a, b) => b.score - a.score);
}
