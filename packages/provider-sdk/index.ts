import type { Project } from "../contracts";
export type Health = { available: boolean; reason?: string };
export interface Provider<I, O> {
  health(): Promise<Health>;
  run(input: I): Promise<O>;
}
export type Media = { bytes: ArrayBuffer; origin: string; license: string };
export type ScriptProvider = Provider<Project, Project>;
export type ImageProvider = Provider<string, Media>;
export type StockMediaProvider = Provider<string, Media[]>;
export type VoiceProvider = Provider<{ voice: string; text: string }, Media>;
export type TranscriptionProvider = Provider<
  Media,
  { start: number; end: number; text: string }[]
>;
export type MusicProvider = Provider<Project, Media>;
export type RenderProvider = Provider<Project, Media>;
export type PublishingProvider = Provider<{ jobId: string }, string>;
export type AnalyticsProvider = Provider<string, Record<string, number | null>>;
export async function choose<I, O>(authorized: Provider<I, O>[]) {
  for (const provider of authorized)
    if ((await provider.health()).available) return provider;
  throw Error("No authorized provider available");
}
