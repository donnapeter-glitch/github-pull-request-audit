# GitHub API Research Notes

Notes on the GitHub REST entities and endpoints used by this project, and how they relate.

## Entity relationships

```
Repository
 └── Pull Request   (number, title, user.login, merged_at, base.ref, head.sha)
      ├── Reviews           GET /repos/{owner}/{repo}/pulls/{n}/reviews
      └── Head commit (head.sha)
           ├── Check runs   GET /repos/{owner}/{repo}/commits/{sha}/check-runs
           └── Statuses     GET /repos/{owner}/{repo}/commits/{sha}/status

Base branch (base.ref)
 └── Required checks
      ├── GET /repos/{owner}/{repo}/rules/branches/{branch}                        (rulesets; readable without admin on public repos)
      └── GET /repos/{owner}/{repo}/branches/{branch}/protection/required_status_checks   (classic protection; needs admin)
```

## Endpoints used

| Purpose | Endpoint | Notes |
|---|---|---|
| List PRs | `GET /repos/{o}/{r}/pulls?state=closed` | No "merged" filter exists. Keep PRs where `merged_at` is not null. |
| Reviews | `GET /repos/{o}/{r}/pulls/{n}/reviews` | Full review history, paginated. |
| Check runs | `GET /repos/{o}/{r}/commits/{sha}/check-runs` | GitHub Actions and other Checks API apps. Results are under the `check_runs` key. |
| Commit statuses | `GET /repos/{o}/{r}/commits/{sha}/status` | Legacy status API (e.g. `ha-bot`, `CodeRabbit`). Results are under the `statuses` key. |
| Required checks (rulesets) | `GET /repos/{o}/{r}/rules/branches/{branch}` | Look for rules of type `required_status_checks`; names are in `parameters.required_status_checks[].context`. |
| Required checks (classic) | `GET /repos/{o}/{r}/branches/{branch}/protection/required_status_checks` | Fallback. Returns 403/404 without admin rights. |

## Authentication and headers

- Personal access token sent as `Authorization: Bearer <token>`.
- `Accept: application/vnd.github+json`
- `X-GitHub-Api-Version: 2022-11-28`
- Classic token needs `public_repo`; a fine-grained token needs read-only access to public repositories.

## Pagination and rate limits

- Use `per_page=100` and follow the `Link: rel="next"` header until it is absent.
- Authenticated limit is 5,000 requests per hour. On a 403/429, read `Retry-After` or `X-RateLimit-Reset` and sleep.
- Each PR costs 3 calls (reviews, check runs, statuses).

## Business rules

**CR_Passed**
- Take reviewer's latest review (`APPROVED`, `CHANGES_REQUESTED`, `DISMISSED`).
- Ignore `COMMENTED` and `PENDING` reviews, the PR author's own reviews, and reviews submitted after `merged_at`.
- Passed = at least one `APPROVED` and no `CHANGES_REQUESTED`.

**CHECKS_PASSED**
- Compare the required check names against the results on the PR's head commit.
- Check runs pass on `success`, `neutral` or `skipped`. Statuses pass on `success`.
- A required check that is missing, pending, failed or cancelled counts as not passed, and is listed in `FAILED_CHECKS`.
- `CHECKS_SOURCE` records the basis: `required`, `none_required`, or `all_checks_fallback` (required list unreadable, so every check must pass).

## Edge cases handled

- Closed but unmerged PRs are excluded.
- Deleted users (`user: null`) are guarded against.
- Re-run checks: the latest run per name wins.
- Both check runs and legacy statuses are collected.
- Rate limits and pagination are handled in the client.

## Known limitations

- The head SHA is the last commit on the PR branch. Merge queues or force-pushes may differ from what was validated at merge time.
- Statuses come from combined-status endpoint, reflects the state at fetch time, not merge time. A stricter version would use `GET /commits/{sha}/statuses` (full history) filtered by `created_at <= merged_at`.
- Required checks are read from the current branch rules, which may have differed when an older PR was merged.
- GraphQL's `isRequired(pullRequestNumber:)` on check contexts would answer "was this check required for this PR" more directly.