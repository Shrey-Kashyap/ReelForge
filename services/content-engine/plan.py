import json, os, requests, jsonschema
from pathlib import Path

presets = json.loads(Path(__file__).with_name("presets.json").read_text())


def line(limit: int) -> dict:
    return dict(type="string", minLength=1, maxLength=limit)


schema = {
    "type": "object",
    "additionalProperties": False,
    "required": ["title", "description", "scenes"],
    "properties": {
        "title": line(100),
        "description": line(1200),
        "scenes": {
            "type": "array",
            "minItems": 2,
            "maxItems": 12,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["label", "visual", "text", "query", "prompt"],
                "properties": {
                    "label": line(44),
                    "visual": {
                        "enum": [
                            "Type",
                            "Orbit",
                            "Network",
                            "Signal",
                            "Stars",
                            "Eclipse",
                        ]
                    },
                    "text": line(280),
                    "query": line(80),
                    "prompt": line(300),
                },
            },
        },
    },
}


def generate(p: dict) -> dict:
    model = os.getenv("OLLAMA_MODEL")
    if not model or "cloud" in model.lower():
        raise ValueError(
            "Set OLLAMA_MODEL locally or clear the idea field to render your written scenes."
        )
    prompt = f"""Write an original English vertical film about {p["idea"]} for {p["audience"]}. {presets.get(p["niche"], ["Use a concrete hook, conflict and payoff."])[0]} About {round(p["duration"] * 2.3)} spoken words. Each scene needs narration text, a short label, visual matching the subject, stock query and image prompt. First line must hook. No filler or engagement bait. If fictional mark description Fiction. Do not invent facts, citations or hashtags unrelated to the story. Use only these supplied references for factual claims: {p["sources"]}. Include relevant hashtags in description."""
    for _ in range(2):
        r = requests.post(
            "http://127.0.0.1:11434/api/generate",
            json=dict(
                model=model,
                prompt=prompt,
                format=schema,
                stream=False,
                options={"num_predict": 1800},
            ),
            timeout=180,
        )
        r.raise_for_status()
        try:
            result = json.loads(r.json()["response"])
            jsonschema.validate(result, schema)
            return {**p, **result}
        except (ValueError, jsonschema.ValidationError):
            continue
    raise ValueError("Local model returned an invalid storyboard twice.")
