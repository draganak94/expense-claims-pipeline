import argparse

from .pipeline import run

if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="python3 -m expenses", description="Expense claim pipeline")
    parser.add_argument("--claims", default="data/claims.csv")
    parser.add_argument("--documents", default="data/documents")
    parser.add_argument("--policy", default="policy.json")
    parser.add_argument("--out", default="results.csv")
    args = parser.parse_args()
    run(args.claims, args.documents, args.policy, args.out)
