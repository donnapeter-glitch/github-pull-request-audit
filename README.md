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

1. Create and activate a virtual environment and install dependencies as follows:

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
