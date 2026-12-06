import logging
from utils import GitHubClient, save_json

log = logging.getLogger("pr_audit")
# every module gets the same logger


#the pulls list has no 'merged' filter, so list closed PRs and keep those with merged_at set
def fetch_merged_prs(client, owner, repo, limit=None):
#no limit by default - manually set at 20
    merged = [] # collect results

#calls list pull req endpoint. and pages are fetched one by one (loop gets more)
    pages = client.paginate(
        f"/repos/{owner}/{repo}/pulls",
        {"state": "closed", "sort": "updated", "direction": "desc"},
    )
    for pr in pages:
        if pr.get("merged_at"): #is a timestamp if it was merged, 'none' otherwise - to filter rejects
            merged.append(pr)
            if limit and len(merged) >= limit:
                break #save api calls
            #merged.sort(key=lambda p: p["merged_at"], reverse=True)
    return merged

#get every review on each pr - all pages as a list
def fetch_reviews(client, owner, repo, number):
    return list(client.paginate(f"/repos/{owner}/{repo}/pulls/{number}/reviews"))


#ci results for a commit, ID'd by sha. endpoints give json but these return an object
def fetch_check_runs(client, owner, repo, sha):
    return list(client.paginate(f"/repos/{owner}/{repo}/commits/{sha}/check-runs", key="check_runs"))# key tells paginate which field has list

def fetch_statuses(client, owner, repo, sha):
    return list(client.paginate(f"/repos/{owner}/{repo}/commits/{sha}/status", key="statuses"))


#return set of required check names, or None if they can't be determined. which checks are mandatory
def fetch_required_checks(client, owner, repo, branch):

    # 1) Rulesets (works for non-admins on public repos)
    resp = client.get(f"/repos/{owner}/{repo}/rules/branches/{branch}")
    if resp.ok: # decides if call worked
        required = set()
        for rule in resp.json(): # loop keeps required_stat. rules, then adds checks context (name) to a set - remove duplicates
            if rule.get("type") == "required_status_checks":
                for c in rule["parameters"].get("required_status_checks", []):
                    required.add(c["context"])
        if required:
            return required #found names returned, empty falls through to 2)

    # 2) Classic branch protection (needs admin bc 403/404 otherwise)
    # if it does work, names in two fields contexts is a list of strings, checks is a list of objects
    resp = client.get(f"/repos/{owner}/{repo}/branches/{branch}/protection/required_status_checks")
    if resp.ok:
        body = resp.json()
        required = set(body.get("contexts", []))
        required |= {c["context"] for c in body.get("checks", [])} # both names merged
        return required

    # 3) neither worked. returns none - not empty
    log.warning("Could not determine required checks for %s", branch)
    return None

# orchestrator
def extract_all(client, owner, repo, limit, raw_dir):
    prs = fetch_merged_prs(client, owner, repo, limit)
    save_json(prs, raw_dir / "pull_requests.json") #save raw list, raw_dir is path object from main

    required_by_branch = {} #cache of branch names for check names
    details = [] # collects per pr data

    for i, pr in enumerate(prs, 1): #counts from 1 for process logs
        n, sha, base = pr["number"], pr["head"]["sha"], pr["base"]["ref"] #branch it merged into (base.ref - dev)
        log.info("[%s/%s] PR #%s", i, len(prs), n)

        #req checks belong to branch not pr, they are fetched only the first time each branch appears.
        if base not in required_by_branch:
            req = fetch_required_checks(client, owner, repo, base)
            required_by_branch[base] = sorted(req) if req is not None else None #turns set into list, json cant store sets

        #3 api calls per pr + two by commit sha - results bundled by one dict keyed by 'number' so transform can match back to pr
        details.append({
            "number": n,
            "reviews": fetch_reviews(client, owner, repo, n),
            "check_runs": fetch_check_runs(client, owner, repo, sha),
            "statuses": fetch_statuses(client, owner, repo, sha),
        })

    save_json(details, raw_dir / "pr_details.json")
    save_json(required_by_branch, raw_dir / "required_checks.json")
    return prs, details, required_by_branch