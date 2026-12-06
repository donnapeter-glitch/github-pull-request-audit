# Prompt: Add a Jira Integration to the PR Audit Project

Create a project that audits GitHub pull requests. Recreate the project below and add a Jira integration that produces the same kinds of outputs.

## 1. Context: what the GitHub pull request audit should do
- Authenticates to GitHub with a personal access token from `.env`.
- Fetches merged PRs from one repository (`extract.py`).
- Analyses them (`transform.py`). Did a reviewer approve, did the required checks pass.
- Writes a CSV report with one row per PR.
- Saves the output of every step as JSON as follows 
  - `data/raw/<source>/` (raw API responses)
  - `data/processed/<source>/` (transformed records)
  - `output/` (final CSV)
- Structure -  `ai_utils/` (markdown files), `extract.py`, `transform.py`, `main.py`, `utils.py`.

#### Your Report Should Include (Per PR)
- PR number. 
- PR title. 
- Author. 
- Merge date. 
- CR_Passed (Whether it passed code review). 
-CHECKS_PASSED (Whether all required checks passed)

## 2. Task
Add Jira as a second integration. Fetch resolved tickets for one Jira project
and report, per ticket, whether it went through review and whether all of its
work was completed.

## 3. Required design (OOP, shared modules)
1. Create `base.py` containing:
   - `BaseHTTPClient`: session setup, auth headers, retry/backoff on rate limits
     (429/403 with `Retry-After`), request timeouts, and a generic pagination loop
     that subclasses customise.
   - `BaseIntegration(ABC)` with abstract `extract() -> dict` and
     `transform(raw: dict) -> pandas.DataFrame`, plus a `run()` that
     does extract, save raw JSON, transform, save processed JSON, write CSV.
2. Refactor GitHub code into `GitHubClient(BaseHTTPClient)` and
   `GitHubIntegration(BaseIntegration)`. Its behaviour and CSV output must stay
   identical. Do not change the business rules.
3. Add `JiraClient(BaseHTTPClient)` and `JiraIntegration(BaseIntegration)`.
4. `main.py` selects the integration with `--integration github|jira` through a
   registry dict mapping names to classes. Adding a third integration must only
   require a new subclass and a registry entry.
5. Keep shared helpers (`save_json`, env loading, logging setup) in `utils.py`.

## 4. Jira specifics
**Authentication:** Basic auth using `JIRA_URL`, `JIRA_EMAIL`, and
`JIRA_API_TOKEN` from `.env`. Never hardcode secrets, and add them to
`.env.example`.

**Fetching tickets:**
- JQL: `project = <KEY> AND statusCategory = Done ORDER BY resolutiondate DESC`.
- Check the current Jira Cloud REST API documentation before choosing the search
  endpoint. The older `/rest/api/3/search` (paginated with `startAt`) is being
  replaced by `/rest/api/3/search/jql` (paginated with `nextPageToken`). Use
  what the docs recommend and request only the fields you need.
- Fetch status history from issue changelog (`expand=changelog` or
  `GET /rest/api/3/issue/{key}/changelog`), paginated.
- Subtasks come from the issues `subtasks` field (includes
  subtask's status category)

**Entity mapping from the GitHub version:**

| GitHub | Jira |
|---|---|
| Pull request | Issue |
| Merge date | Resolution date |
| Author | Reporter |
| Review approval (`CR_PASSED`) | Issue transitioned into a review status before resolution |
| Required checks passed (`CHECKS_PASSED`) | All subtasks are in the Done status category |

## 5. Report (CSV), one row per ticket
| Column | Meaning |
|---|---|
| `ISSUE_KEY` | e.g. `ABC-123` |
| `SUMMARY` | Ticket title |
| `REPORTER` | Display name, or empty if the account is deleted |
| `ASSIGNEE` | Display name, or empty if unassigned |
| `RESOLUTION_DATE` | ISO timestamp |
| `REVIEW_PASSED` | True if the changelog shows a transition into a review status before the resolution date |
| `SUBTASKS_DONE` | True if every subtask is Done (True if there are none) |
| `FAILED_REASONS` | Plain-text explanation whenever a flag is False, empty otherwise |

Review status names (e.g. `In Review`, `Code Review`) must be configurable via
a CLI flag or constant, not buried in the logic.

## 6. Edge cases to handle
- Pagination across all result pages, with a `--limit` option.
- Rate limiting, honour `Retry-After`.
- Null or missing fields. Unassigned issues, deleted users, no subtasks, no changelog.
- Tickets resolved without ever entering a review status.
- Reopened tickets: use the transitions that occurred before the latest resolution.
- Authentication errors (401/403) give a clear message, not a stack trace.

## 7. Deliverables
1. Updated project runnable with:
   `python main.py --integration jira --project ABC --limit 50`
   and still runnable with:
   `python main.py --integration github --repo core --limit 20`
2. Step outputs written to `data/raw/jira/`, `data/processed/jira/` and `output/`.
3. A short README. Setup, `.env` variables, run commands, business rules,
   edge cases, and known limitations.
4. A summary at the end listing the files created or changed, and any
   assumptions made about the Jira API.

## 8. Constraints
- Python 3.10+. Dependencies limited to `requests`, `pandas`, `python-dotenv`.
- Keep code readable: type hints, short functions, docstrings on public classes.
- Explain assumptions in comments or the README. 