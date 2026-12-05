# github-pull-request-audit

This is a script that integrates with GitHub, fetches merged pull requests from a repository to 
check whether each one was approved by a reviewer and if all required status checks passed before 
merging. A CSV report with one row per PR is created. 

This is script allows for any repository to be chosen from the command line, the default repository is 
'home-assistant/core'.

## Requirements

- Python 3.10+
- A GitHub personal access token (PAT)

## Setup

1. Create a virtual environment and install dependencies as follows:

   ```
   pip install -r requirements.txt
   ```

2. Create a token on GitHub under **Settings → Developer settings → Personal access tokens**.
   - Classic token: the `public_repo`
   - Fine-grained token: read-only access to public repositories. (both are enough, I used the fine-grained token)

3. Create a `.env` file in the project root:

   ```
   GITHUB_TOKEN=paste_token_here
   ```

   `.env` is listed in `.gitignore` so must not commit this, your private token is here.

   ## Usage

```
python main.py --owner home-assistant --repo core --limit 20
```

| Argument | Default | Description |
|---|---|---|
| `--owner` | `home-assistant` | GitHub organization or user |
| `--repo` | `core` | Repository name |
| `--limit` | `50` | Maximum number of merged PRs to process |

Each pull request requires three API calls (reviews, check runs, commit status). An authenticated 
token allows for 5000 requests per, so start with a small '--limit'. I used 20.

Each step writes its output to its own folder:

| Path | Contents |
|---|---|
| `data/raw/<repo>/pull_requests.json` | Merged PRs as returned by the API |
| `data/raw/<repo>/pr_details.json` | Reviews and check runs and commit statuses per PR |
| `data/raw/<repo>/required_checks.json` | Required check names per base branch |
| `data/processed/<repo>/report.json` | The final report as JSON |
| `output/<repo>_merged_pr_report.csv` | The final report as CSV |

### Report columns

| Column | Description |
|---|---|
| `PR_NUMBER` | Pull request number |
| `PR_TITLE` | Pull request title |
| `AUTHOR` | GitHub login of the PR author |
| `MERGE_DATE` | Merge timestamp (UTC, ISO 8601) |
| `CR_PASSED` | Whether the PR passed code review |
| `CHECKS_PASSED` | Whether all required checks passed |
| `CHECKS_SOURCE` | How the check requirement was determined |
| `FAILED_CHECKS` | Required checks that did not pass, with the reason for example `ha-bot (failure)` |

## How the data is gathered

```
Repository
 └── Pull request
      ├── Reviews          GET /repos/{owner}/{repo}/pulls/{n}/reviews
      └── Head commit
           ├── Check runs  GET /repos/{owner}/{repo}/commits/{sha}/check-runs
           └── Statuses    GET /repos/{owner}/{repo}/commits/{sha}/status

Base branch
 └── Required checks       GET /repos/{owner}/{repo}/rules/branches/{branch}
                           (fallback: ../branches/{branch}/protection/required_status_checks)
```

- The endpoint of the pull has no "merged" filter so closed pull requests are listed and
   only the ones that have 'merged_at' set are kept.  
- The branch rules define required checks, this is not on the pull request. They are fetched
   once per base branch and compared with results on the pull requests head commit.
- Check runs (github actions and other apps) and legacy commit statuses are collected because
   required checks are reported through either.

## Business rules

### `CR_PASSED`

For each reviewer only their latest meaningful review counts (`APPROVED`,
`CHANGES_REQUESTED`, `DISMISSED`). The pull request passes if at least one reviewer's latest review
is `APPROVED` and no reviewer's latest review is `CHANGES_REQUESTED`.

Ignored: `COMMENTED` and `PENDING` reviews, reviews by the pull request author as well as reviews that are
submitted after the merge.

### `CHECKS_PASSED`

Every required check should have a passing result on the PR's head commit.

- Check runs pass with `success`, `neutral` or `skipped`.
- Commit statuses pass with `success`.
- A required check that is failed ( or cancelled, pending or missing) counts as not passed, and
  listed in `FAILED_CHECKS`.
- If a check was re-run, the most recent run per name is used.

`CHECKS_SOURCE` records the basis for the result:

| Value | Meaning |
|---|---|
| `required` | Compared against branches required checks |
| `none_required` | The branch has no required checks, therefore result is `True` |
| `all_checks_fallback` | The required list could not be read, so every check that ran must pass |

## Edge cases handled

- Closed but unmerged pull requests (PRs) are excluded.
- Deleted users (`user: null`) on PRs or reviews so not cause errors.
- Self-approvals by the PR author ignored.
- A reviewer who approves and later requests changes will be judged on their latest review.
- Reviews submitted after merge are ignored.
- Re-run checks use the latest result.
- Pagination follows the `Link` header.
- Rate limits are handled by sleeping until `Retry-After` or `X-RateLimit-Reset`, with a
  maximum number of retries.
- Required checks are read from rulesets first (works without admin rights on public
  repos) from classic branch protection, then a documented fallback.

## Project structure

```
ai_utils/               AI tool resources (markdown files)
base.py                 Shared HTTP client and pipeline base classes
extract.py              GitHub client and raw data extracted
transform.py            Review and check analysis, build reports
github_integration.py   Connects the GitHub logic to the pipeline
main.py                 Command line entry point
utils.py                Shared helpers (token loading and json saving)
data/raw/               Raw API extracts (not committed)
data/processed/         Processed report as JSON (not committed)
output/                 Final CSV report (not committed)
```

`main.py` selects an integration from a registry and calls its `run()` method, which then
performs extract, save raw, transform, save processed and export CSV. 


## Known limitations

- **Head commit, not merge-time state.** The checks are read from the PR's head commit. With
  merge queues or force-pushes so this may differ from what was validated at merge time.
- **Statuses reflect the time of the run.** The combined-status endpoint returns the current
  state of each status, not the state at merge. A different version might use
  `GET /commits/{sha}/statuses` (full history) filtered to entries create before
  `merged_at`.
- **Current branch rules.** Required checks are read from the branch's current rules, which
  might be different from when an older PR was merged. GraphQL's `isRequired(pullRequestNumber:)`
  on check contexts would answer whether a check was required for a specific PR.
- **Recently updated, not recently merged.**  The report is not sorted by merge date. 
- **Review quality is not assessed.** `CR_PASSED` shows that an approval exists. It does not
  show who the reviewer was or if they were a code owner.
- **Raw data is written after extraction.** The raw files are saved once extraction
  finishes, so a crash halfway would lose partial data.
- **Speed.** PRs are processed sequentially, two seconds per PR.



