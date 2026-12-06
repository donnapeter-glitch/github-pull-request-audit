import json
import logging #progess messages
import os # read environment variables
import time # sleeping or reading time
from pathlib import Path #object-oriented to handle file paths

import requests # http library
from dotenv import load_dotenv #reads .env

#loads gitHub token into environment for os.getenv to find
load_dotenv()
API = "https://api.github.com" #base url
log = logging.getLogger("pr_audit")


def get_token() -> str:
    token = os.getenv("GITHUB_TOKEN") #lookup token and return none if it's not set
    if not token:
        raise RuntimeError("GITHUB_TOKEN is missing. Add it to your .env file.") #catches none and empty string for error
    return token

#accept string (or path) converts to path
def save_json(data, path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True) #creates folder to hold file
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8") #convert python data to string, make it readable
    log.info("Saved %s", path)


class GitHubClient:
    def __init__(self, token: str):
        self.session = requests.Session()  #set headers once and reuse underlying connections
        self.session.headers.update({ #headers sent on each request
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json", #asks for gh standard json format
            "X-GitHub-Api-Version": "2022-11-28", #pin api version
        })

    #request with rate limit handling
    def get(self, path: str, params: dict | None = None) -> requests.Response:
        url = path if path.startswith("http") else f"{API}{path}" #callers pass either path or full url (for pagination)
        while True: #loop til succeeds
            resp = self.session.get(url, params=params, timeout=30) # stop stalled connection from hanging up script
            limited = resp.status_code in (403, 429) and (
                resp.headers.get("X-RateLimit-Remaining") == "0"
                or "Retry-After" in resp.headers #response only counts as rate limited if the allowance is zero or a Retry-After header is present
            )
            if not limited:
                return resp #anything else returned to caller (resp.ok checks in extract)
            if "Retry-After" in resp.headers:
                wait = int(resp.headers["Retry-After"])
            else: #when the hourly allowance refreshes
                wait = max(int(resp.headers["X-RateLimit-Reset"]) - int(time.time()), 1) #prevents a zero or negative wait if the reset time has already passed
            log.warning("Rate limited. Sleeping %ss", wait + 1)
            time.sleep(wait + 1) #log and sleep with extra second

    #walk through all pages
    def paginate(self, path: str, params: dict | None = None, key: str | None = None):
        #query parameters of pages then merge callers param
        params = {"per_page": 100, **(params or {})}
        url = path
        while url: #loop while there is another page
            resp = self.get(url, params)
            resp.raise_for_status() #failed pag stops the run - don't return nonsense data
            body = resp.json() #parse response
            yield from (body[key] if key else body)
            url = resp.links.get("next", {}).get("url")
            params = None  # the next URL already includes the query string