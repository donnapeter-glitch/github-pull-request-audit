import pandas as pd

#set of check run conclusions
GOOD_RUN = {"success", "neutral", "skipped"} #gitHub treats skipped req checks as satisfied, many in ha - seen from debug

#did reviewer approve?
def review_passed(reviews, author, merged_at) -> bool:
    latest = {}  # reviewer - latest meaningful state
    for r in sorted(reviews, key=lambda r: r.get("submitted_at") or ""): #later review overwrites earlier one by same person
        user = (r.get("user") or {}).get("login")  # user can be None (deleted account)
        if not user or user == author:
            continue
        if r.get("submitted_at") and r["submitted_at"] > merged_at: # review submitted after merge don't count
            continue
        if r["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"): # commented and appending aren't necessary.
            latest[user] = r["state"]
    states = set(latest.values())
    return "APPROVED" in states and "CHANGES_REQUESTED" not in states #pr passes when one reviewer's latest state is APPROVED and none CHANGES_REQUESTED


# def checks_passed(check_runs, statuses, required):
#     """Return (passed: bool, source: str)."""
#     results = {}  # name -> passed?
#     # If a check was re-run, keep the most recent run per name
#     for run in sorted(check_runs, key=lambda c: c.get("started_at") or ""):
#         results[run["name"]] = run["conclusion"] in GOOD_RUN
#     for s in statuses:
#         results[s["context"]] = s["state"] == "success"
#
#     if required:
#         return all(results.get(name, False) for name in required), "required"
#     if required is not None:  # known to be empty: no required checks configured
#         return True, "none_required"
#     # Unknown: fall back to "everything that ran must pass"
#     return (bool(results) and all(results.values())), "all_checks_fallback"

# do required checks pass?
def evaluate_checks(check_runs, statuses, required):

    results = {}  # name -> "ok" or a reason string
    for run in sorted(check_runs, key=lambda c: c.get("started_at") or ""):
        if run["status"] != "completed":
            results[run["name"]] = "pending"
        elif run["conclusion"] in GOOD_RUN:
            results[run["name"]] = "ok"
        else:
            results[run["name"]] = run["conclusion"] #same name appears twice then latest overwrites other.
    for s in statuses:
        results[s["context"]] = "ok" if s["state"] == "success" else s["state"] #legacy commit status go into sam dictionary (context is name)

    if required:
        names, source = required, "required" #non-empty set of req names - check them
    elif required is not None:
        return True, "none_required", [] #empty set return pass.
    else:
        names, source = list(results), "all_checks_fallback" #req list couldn't be read so every ran check pass

    # name outcome nerver appeared therefore is missing. others are ok.
    failed = []
    for name in names:
        outcome = results.get(name, "missing")
        if outcome != "ok":
            failed.append(f"{name} ({outcome})")

        #if source == "all_checks_fallback" and not names: - for stricter rules, not tested
        #return False, source, ["no checks found"]
    return not failed, source, failed

#one row per pr
def build_report(prs, details, required_by_branch) -> pd.DataFrame: # details is a list, builds lookup from pr no to reviews... avoids scanning the list for pr's
    by_number = {d["number"]: d for d in details}
    rows = []
    for pr in prs:
        d = by_number[pr["number"]]
        author = (pr.get("user") or {}).get("login") #fetch details for each pr (null-user guard)
        required = required_by_branch.get(pr["base"]["ref"]) # lookup required checks branch merged into
        required = set(required) if required is not None else None # saved in sorted list for json so convert to set

        #run check logic - values are unpacked
        cp, source, failed = evaluate_checks(d["check_runs"], d["statuses"], required)
        rows.append({ #row is a dict whose keys become the CSV column names
            "PR_NUMBER": pr["number"],
            "PR_TITLE": pr["title"],
            "AUTHOR": author,
            "MERGE_DATE": pr["merged_at"],
            "CR_PASSED": review_passed(d["reviews"], author, pr["merged_at"]),
            "CHECKS_PASSED": cp,
            "CHECKS_SOURCE": source,
            "FAILED_CHECKS": ", ".join(failed), # turns list into one string, empty for passing prs
        })
    return pd.DataFrame(rows) #list of dicts converts directly into a DataFrame, which main.py writes to CSV