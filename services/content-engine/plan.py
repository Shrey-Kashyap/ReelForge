import json, os, jsonschema
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "render-agent"))
from providers import request, read_json, service_url, setting_int

presets = json.loads(Path(__file__).with_name("presets.json").read_text())


def line(limit: int) -> dict:
    return dict(type="string", minLength=1, maxLength=limit)


schema = {
    "type": "object",
    "additionalProperties": False,
    "required": ["title", "description", "continuity", "scenes"],
    "properties": {
        "title": line(100),
        "description": line(1200),
        "continuity": line(1200),
        "scenes": {
            "type": "array",
            "minItems": 2,
            "maxItems": 12,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["label", "visual", "text", "prompt", "motion", "delivery"],
                "properties": {
                    "label": line(44),
                    "visual": {"enum": ["Auto", "Type", "Orbit", "Network", "Signal", "Stars", "Eclipse"]},
                    "text": line(280),
                    "prompt": line(1200),
                    "motion": {"enum": ["Push in", "Pull back", "Pan left", "Pan right", "Locked"]},
                    "delivery": {"enum": ["Natural", "Urgent", "Intimate", "Reflective", "Wonder"]},
                },
            },
        },
    },
}


def generate(p: dict) -> dict:
    provider = os.getenv("RF_SCRIPT_PROVIDER", "ollama")
    model = os.getenv("OLLAMA_MODEL") if provider == "ollama" else os.getenv("RF_SCRIPT_MODEL")
    if not model or (provider == "ollama" and "cloud" in model.lower()):
        raise ValueError("Configure a script model on the agent or clear the idea field to keep written scenes")
    if provider not in ("ollama", "openai-compatible"):
        raise ValueError("RF_SCRIPT_PROVIDER must be ollama or openai-compatible")
    max_shots = min(12, setting_int("RF_MEDIA_MAX_SHOTS", 8, 1, 16)) if p.get("mediaMode", "Procedural") != "Procedural" else 12
    if max_shots < 2:
        raise ValueError("AI story generation needs at least 2 permitted shots")
    target = p.get("duration", 45)
    shot_count = min(max_shots, max(3, round(target / 5)))
    words = round(target * 2.1)
    prompt = f"""You are directing and editing an original, cohesive short film for a vertical 9:16 mobile audience.
Idea: {p["idea"]}
Audience: {p.get("audience", "Curious adults")}
Genre: {p.get("niche", "Storytelling")}. {presets.get(p.get("niche"), ["Use a concrete hook, conflict and payoff."])[0]}
Target length: about {target} seconds, {words} spoken words, exactly {shot_count} connected shots.
Make the first spoken line a vivid situation or unresolved question in the first two seconds, not a generic intro.
Build an uninterrupted chain of cause → consequence → escalating reveal → satisfying payoff. Each shot must advance that SAME story, not illustrate disconnected keywords. Finish with a memorable image or original line; no engagement bait.
Write natural, speakable lines with varied sentence length, pauses, and emotional delivery. Do not repeat narration or add voice directions inside dialogue.
Provide one continuity bible describing exact wardrobe, age/appearance (fictional person), props, time, lighting, location, color and framing. Repeat crucial details in each scene prompt and specify concrete subject action, perspective, spatial relation to previous shot and physical movement; not a list of adjectives. No text inside generated imagery.
Choose motion and delivery from the schema. Prefer varied rhythm, not identical cuts. Include sensory detail. If fictional mark description Fiction. Do not invent factual claims, citations or hashtags. For factual stories use only supplied references: {p.get("sources", "")}.
Return ONLY JSON matching the schema, no markdown."""
    if p.get("mediaMode") in ("AI video", "AI images"):
        prompt += """
English voice direction: spell out numbers, avoid symbols, standalone punctuation and stage directions.
Give every scene a specific delivery. Shift from curiosity to tension to discovery, then let the ending breathe.
Make the first sentence at most seven words. Describe one filmable action per shot, a camera position,
one lighting source and a visual link to the previous shot. Keep physical effects consistent with scale,
gravity and material. In factual reels, never invent evidence or fabricate quotations."""
    if provider == "openai-compatible":
        base = service_url(os.getenv("RF_SCRIPT_API_BASE", ""))
        token = os.getenv("RF_SCRIPT_API_KEY", "")
        # Local OpenAI-compatible servers may not need a token.
        headers = {"Authorization": "Bearer " + token} if token else {}
    for attempt in range(2):
        instruction = prompt if not attempt else prompt + "\nYour previous output was invalid. Match every field and the requested shot count and word budget."
        if provider == "ollama":
            data = read_json(request("POST", "http://127.0.0.1:11434/api/generate", timeout=180,
                json=dict(model=model, prompt=instruction, format=schema, stream=False,
                          options={"num_predict": 3000})))
            raw = data.get("response")
        else:
            data = read_json(request("POST", base + "/chat/completions", timeout=180, headers=headers,
                json={"model": model, "messages": [{"role":"system","content":"Return JSON only. Schema: " + json.dumps(schema)},
                                                  {"role":"user","content":instruction}],
                      "response_format": {"type":"json_object"}, "max_tokens": 3500, "temperature": .65}))
            try:
                raw = data["choices"][0]["message"]["content"]
            except (KeyError, IndexError, TypeError):
                raw = None
        try:
            result = json.loads(raw)
            jsonschema.validate(result, schema)
            lines = [s["text"].strip().casefold() for s in result["scenes"]]
            count = sum(len(s.split()) for s in lines)
            if len(lines) != shot_count or len(set(lines)) != len(lines) or not .65 * words <= count <= 1.35 * words:
                raise ValueError("Shot count, repetition or word budget")
            return {**p, **result}
        except (ValueError, TypeError, jsonschema.ValidationError):
            continue
    raise ValueError("Script model returned an invalid or disconnected-length storyboard twice")
