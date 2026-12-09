"""Score text with the saved reference model (no installs needed).

    python scripts/predict.py "Earn $500/day, just receive money in your bank account and pass it on"
    python scripts/predict.py --model results/v3/model.json "text one" "text two"

Prints the mule probability (0-1) and RED/GREEN at 0.5. This is the stdlib TF-IDF + logistic
regression used for the evaluation. The live app uses backend/engine.py, which adds rules,
AMBER and "similar real case" on top of a model of the same kind.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from train_eval import TfidfLR  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("texts", nargs="+")
    ap.add_argument("--model", default=os.path.join(os.path.dirname(HERE), "results", "v3", "model.json"))
    a = ap.parse_args()
    model = TfidfLR.load(a.model)
    for t in a.texts:
        p = model.proba(t)
        print(f"{p:.3f}  {'RED  ' if p >= 0.5 else 'GREEN'}  {t[:100]}")


if __name__ == "__main__":
    main()
