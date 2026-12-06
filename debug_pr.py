import json
from pathlib import Path

PR = 196236 #any pr number to check
raw = Path("data/raw/core")
details = json.loads((raw / "pr_details.json").read_text(encoding="utf-8"))
required = json.loads((raw / "required_checks.json").read_text(encoding="utf-8"))["dev"]

d = next(x for x in details if x["number"] == PR)

print("REQUIRED:", required, "\n")
print("CHECK RUNS:")
for c in d["check_runs"]:
    print(f'  {c["name"]!r:55} status={c["status"]:<12} conclusion={c["conclusion"]}  started={c["started_at"]}')
print("\nSTATUSES:")
for s in d["statuses"]:
    print(f'  {s["context"]!r:55} state={s["state"]}')

print("\nREQUIRED CHECK LOOKUP:")
names = {c["name"] for c in d["check_runs"]} | {s["context"] for s in d["statuses"]}
for r in required:
    print(f"  {r!r:45} {'present' if r in names else 'MISSING'}")

print("\nha-bot DETAIL:")
for s in d["statuses"]:
    if s["context"] == "ha-bot":
        for k in ("state", "description", "target_url", "created_at", "updated_at"):
            print(f"  {k}: {s.get(k)}")