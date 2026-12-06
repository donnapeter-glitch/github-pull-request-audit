import argparse #read command line arguments
import logging
from pathlib import Path

#import own code
from extract import extract_all
from transform import build_report
from utils import GitHubClient, get_token, save_json

#configure logging for the whole program
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

#reading arguments
def main():
    p = argparse.ArgumentParser() #declares three options
    p.add_argument("--owner", default="home-assistant") #defaults
    p.add_argument("--repo", default="core")
    p.add_argument("--limit", type=int, default=50, help="max merged PRs to process")
    args = p.parse_args() #reads what was typed after script name and returns object, if limit is passed it prints error and exits

    raw_dir = Path("data/raw") / args.repo #build raw folders
    client = GitHubClient(get_token()) #reads token - raise error if missing - to set up session

    #pipeline
    prs, details, required = extract_all(client, args.owner, args.repo, args.limit, raw_dir) #extract step
    df = build_report(prs, details, required) #transform

    save_json(df.to_dict("records"), Path("data/processed") / args.repo / "report.json") #converts the DataFrame back into a list of dicts - report.json
    out = Path("output") / f"{args.repo}_merged_pr_report.csv"
    out.parent.mkdir(exist_ok=True) #build csv path - creates folder if it's not there
    df.to_csv(out, index=False) #writes dataframe to csv
    logging.info("Report written to %s (%s rows)", out, len(df)) #final log


if __name__ == "__main__":
    main()