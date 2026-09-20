"""Single entry point that reproduces the main results table (the final report requires this).

Usage sketch (once implemented):
    python scripts/run_eval.py --config configs/default.yaml --system rag --split dev \
        --override retrieval.top_k=5 --override data.subsample_fraction=0.01
"""
import argparse


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--system", choices=["keyword", "unguided", "rag"], required=True)
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--override", action="append", default=[], help="dotted key=value, repeatable")
    parser.parse_args()
    raise NotImplementedError("Wire load_config, get_client, the chosen system, and run_evaluation here.")


if __name__ == "__main__":
    main()
