import requests, json, uuid
from pathlib import Path

env = dict(
    x.split("=", 1) for x in Path(".dev.vars").read_text().splitlines() if "=" in x
)
origin = env["ORIGIN"]
assert origin == "http://127.0.0.1:8787"
s = requests.Session()
s.headers.update({"Origin": origin, "X-Studio": "1"})


def post(path, data):
    r = s.post(origin + "/api/" + path, data=data)
    assert r.ok, (r.status_code, r.text[:160])
    return r.json()


assert s.get(origin + "/api/state").status_code == 401
post("login", env["OWNER_KEY"])
p = json.load(open("examples/signal.json"))
p.update(
    preview=True, title="Local test " + uuid.uuid4().hex[:6], scenes=p["scenes"][:2]
)
j = post("jobs", json.dumps(p))
print(j)
assert s.post(origin + "/api/jobs", json=p).status_code == 409
