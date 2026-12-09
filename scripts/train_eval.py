"""Train + evaluate the MuleCheck text classifier with an honest random split.

Pure Python (standard library only), so it runs anywhere with no installs.
It mirrors backend/engine.py: TF-IDF (1-2 grams, min_df=2, sublinear tf) +
class-balanced logistic regression with L2. It is NOT scikit-learn, so numbers
can differ slightly from the engine.

    python scripts/train_eval.py                      # defaults
    python scripts/train_eval.py --seed 7 --out results

Evaluations
  A. Random split   80/20, stratified by (source, label), grouped by template so
                    near-duplicate generated rows never straddle train and test.
                    Plus 5-fold grouped cross-validation on the same pool.
  B. Real-world     train on everything except the real rows held out; test on
                    the 46 real police/news cases (RED) + a random 20% of real
                    GREEN ads (telegram_real, emscad_kaggle).
  C. Sanity         same pipeline with shuffled labels (should be ~50%).
"""
import argparse
import csv
import json
import math
import os
import random
import re
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "ml", "mulecheck_ml_ready.csv")
REAL_GREEN = {"telegram_real", "emscad_kaggle"}

TOKEN = re.compile(r"(?u)\b\w\w+\b")


# ----------------------------------------------------------------- data
def load(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    for r in rows:
        r["y"] = int(r["y_mule"])
        r["text"] = r["text_clean"]
        # synthetic rows carry the group of the real ad they were made from
        r["group"] = r.get("base_key") or group_key(r["text_clean"])
    return rows


def group_key(text):
    """Same idea as scripts/prepare_data.py: normalised first 80 chars."""
    return re.sub(r"\W+", " ", text.lower())[:80].strip()


def grouped_stratified_split(rows, test_frac, rng):
    """Split whole groups into train/test, stratified by (source, label)."""
    groups = defaultdict(list)
    for i, r in enumerate(rows):
        groups[r["group"]].append(i)
    by_stratum = defaultdict(list)
    for g, idx in groups.items():
        r = rows[idx[0]]
        by_stratum[(r["source"], r["y"])].append(idx)
    train, test = [], []
    for stratum in sorted(by_stratum):
        gl = by_stratum[stratum]
        rng.shuffle(gl)
        n_test = max(1, round(len(gl) * test_frac)) if len(gl) > 1 else 0
        for idx in gl[:n_test]:
            test.extend(idx)
        for idx in gl[n_test:]:
            train.extend(idx)
    return train, test


def grouped_kfolds(rows, k, rng):
    groups = defaultdict(list)
    for i, r in enumerate(rows):
        groups[r["group"]].append(i)
    by_stratum = defaultdict(list)
    for g, idx in groups.items():
        r = rows[idx[0]]
        by_stratum[(r["source"], r["y"])].append(idx)
    folds = [[] for _ in range(k)]
    for stratum in sorted(by_stratum):
        gl = by_stratum[stratum]
        rng.shuffle(gl)
        for j, idx in enumerate(gl):
            folds[j % k].extend(idx)
    return folds


# ----------------------------------------------------------------- model
def tokens(text):
    toks = TOKEN.findall(text.lower())
    return toks + [a + " " + b for a, b in zip(toks, toks[1:])]


class TfidfLR:
    def __init__(self, min_df=2, epochs=25, lr=0.5, l2=1e-4, seed=0):
        self.min_df, self.epochs, self.lr, self.l2, self.seed = min_df, epochs, lr, l2, seed

    def _vec(self, text):
        tf = Counter(t for t in tokens(text) if t in self.vocab)
        v = {self.vocab[t]: (1 + math.log(c)) * self.idf[self.vocab[t]] for c, t in ((c, t) for t, c in tf.items())}
        n = math.sqrt(sum(x * x for x in v.values()))
        return {k: x / n for k, x in v.items()} if n else v

    def fit(self, texts, y):
        df = Counter()
        for t in texts:
            df.update(set(tokens(t)))
        self.vocab = {t: i for i, t in enumerate(sorted(t for t, c in df.items() if c >= self.min_df))}
        n = len(texts)
        self.idf = [0.0] * len(self.vocab)
        for t, i in self.vocab.items():
            self.idf[i] = math.log((1 + n) / (1 + df[t])) + 1
        X = [self._vec(t) for t in texts]
        n1 = sum(y)
        cw = {1: n / (2 * n1), 0: n / (2 * (n - n1))}      # balanced class weights
        self.w = [0.0] * len(self.vocab)
        self.b = 0.0
        g2 = [1e-8] * len(self.vocab)                      # Adagrad accumulators
        gb = 1e-8
        rng = random.Random(self.seed)
        order = list(range(n))
        for _ in range(self.epochs):
            rng.shuffle(order)
            for i in order:
                x, t = X[i], y[i]
                z = self.b + sum(self.w[k] * v for k, v in x.items())
                p = 1 / (1 + math.exp(-max(-30, min(30, z))))
                e = (p - t) * cw[t]
                for k, v in x.items():
                    g = e * v + self.l2 * self.w[k]
                    g2[k] += g * g
                    self.w[k] -= self.lr * g / math.sqrt(g2[k])
                gb += e * e
                self.b -= self.lr * e / math.sqrt(gb)
        return self

    def proba(self, text):
        x = self._vec(text)
        z = self.b + sum(self.w[k] * v for k, v in x.items() if k < len(self.w))
        return 1 / (1 + math.exp(-max(-30, min(30, z))))

    def top_features(self, k=15):
        inv = {i: t for t, i in self.vocab.items()}
        order = sorted(range(len(self.w)), key=lambda i: self.w[i])
        return ([(inv[i], round(self.w[i], 2)) for i in order[-k:][::-1]],
                [(inv[i], round(self.w[i], 2)) for i in order[:k]])

    def save(self, path):
        json.dump({"vocab": self.vocab, "idf": self.idf, "w": self.w, "b": self.b}, open(path, "w"))

    @classmethod
    def load(cls, path):
        d = json.load(open(path))
        m = cls()
        m.vocab, m.idf, m.w, m.b = d["vocab"], d["idf"], d["w"], d["b"]
        return m


# ----------------------------------------------------------------- metrics
def auc(y, p):
    pos = [s for s, t in zip(p, y) if t == 1]
    neg = [s for s, t in zip(p, y) if t == 0]
    if not pos or not neg:
        return None
    wins = sum((a > b) + 0.5 * (a == b) for a in pos for b in neg)
    return wins / (len(pos) * len(neg))


def metrics(y, p, thr=0.5):
    pred = [int(s >= thr) for s in p]
    tp = sum(a == 1 and b == 1 for a, b in zip(y, pred))
    fp = sum(a == 0 and b == 1 for a, b in zip(y, pred))
    fn = sum(a == 1 and b == 0 for a, b in zip(y, pred))
    tn = sum(a == 0 and b == 0 for a, b in zip(y, pred))
    d = lambda a, b: round(a / b, 4) if b else None
    prec, rec = d(tp, tp + fp), d(tp, tp + fn)
    f1 = round(2 * prec * rec / (prec + rec), 4) if prec and rec else None
    return {"n": len(y), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "accuracy": d(tp + tn, len(y)), "precision": prec, "recall": rec, "f1": f1,
            "false_positive_rate": d(fp, fp + tn), "roc_auc": None if auc(y, p) is None else round(auc(y, p), 4)}


def by_group(rows, idx, probs, keyf):
    out = {}
    groups = defaultdict(list)
    for i, p in zip(idx, probs):
        groups[keyf(rows[i])].append((rows[i]["y"], p))
    for g, v in sorted(groups.items()):
        y = [a for a, _ in v]
        pred = [int(p >= 0.5) for _, p in v]
        out[g] = {"n": len(v), "label": "RED" if y[0] else "GREEN", "correct": sum(a == b for a, b in zip(y, pred)),
                  "accuracy": round(sum(a == b for a, b in zip(y, pred)) / len(v), 4)}
    return out


def fit_eval(rows, tr, te, seed, shuffle_labels=False):
    y = [rows[i]["y"] for i in tr]
    if shuffle_labels:
        random.Random(seed).shuffle(y)
    m = TfidfLR(seed=seed).fit([rows[i]["text"] for i in tr], y)
    p = [m.proba(rows[i]["text"]) for i in te]
    return m, p


# ----------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=DATA)
    ap.add_argument("--probes", default=os.path.join(ROOT, "data", "eval", "probes.csv"))
    ap.add_argument("--benign", default=os.path.join(ROOT, "data", "eval", "benign_chat_test.csv"))
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--test-frac", type=float, default=0.2)
    ap.add_argument("--out", default=os.path.join(ROOT, "results"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rows = load(a.data)
    rng = random.Random(a.seed)
    report = {"seed": a.seed, "rows": len(rows), "class_counts": dict(Counter(r["y"] for r in rows))}

    # -------- data checks
    texts = [r["text"] for r in rows]
    report["checks"] = {"empty_text": sum(not t.strip() for t in texts),
                        "exact_duplicate_texts": len(texts) - len(set(texts)),
                        "template_groups": len({r["group"] for r in rows})}

    # -------- A. random grouped stratified split
    tr, te = grouped_stratified_split(rows, a.test_frac, rng)
    assert not ({rows[i]["group"] for i in tr} & {rows[i]["group"] for i in te}), "group leak"
    model, p = fit_eval(rows, tr, te, a.seed)
    yt = [rows[i]["y"] for i in te]
    A = {"train_rows": len(tr), "test_rows": len(te),
         "train_red_pct": round(100 * sum(rows[i]["y"] for i in tr) / len(tr), 1),
         "test_red_pct": round(100 * sum(yt) / len(te), 1),
         "overall": metrics(yt, p),
         "by_source": by_group(rows, te, p, lambda r: f'{r["source"]}/{r["scam_type"]}/{"RED" if r["y"] else "GREEN"}')}
    # 5-fold grouped CV
    folds = grouped_kfolds(rows, 5, random.Random(a.seed))
    cv = []
    for k in range(5):
        te_k = folds[k]
        tr_k = [i for j in range(5) if j != k for i in folds[j]]
        _, pk = fit_eval(rows, tr_k, te_k, a.seed)
        cv.append(metrics([rows[i]["y"] for i in te_k], pk))
    mean = lambda key: round(sum(c[key] for c in cv) / 5, 4)
    A["cv5"] = {"accuracy": mean("accuracy"), "precision": mean("precision"), "recall": mean("recall"),
                "f1": mean("f1"), "roc_auc": mean("roc_auc"),
                "accuracy_per_fold": [c["accuracy"] for c in cv]}
    report["A_random_split"] = A

    # -------- B. real-world evaluation
    real_green = [i for i, r in enumerate(rows) if r["source"] in REAL_GREEN]
    rg = [rows[i] for i in real_green]
    g_tr, g_te = grouped_stratified_split(rg, a.test_frac, random.Random(a.seed))
    te_idx = [real_green[i] for i in g_te] + [i for i, r in enumerate(rows) if r["source"] == "real_case"]
    te_groups = {rows[i]["group"] for i in te_idx}
    tr_idx = [i for i in range(len(rows)) if rows[i]["group"] not in te_groups]   # no synthetic twins of held-out ads
    assert not set(tr_idx) & set(te_idx)
    mB, pB = fit_eval(rows, tr_idx, te_idx, a.seed)
    yB = [rows[i]["y"] for i in te_idx]
    B = {"train_rows": len(tr_idx), "test_rows": len(te_idx),
         "test_red_real_cases": sum(yB), "test_green_real_ads": len(yB) - sum(yB),
         "overall": metrics(yB, pB),
         "by_source": by_group(rows, te_idx, pB, lambda r: f'{r["source"]}/{r["scam_type"]}/{"RED" if r["y"] else "GREEN"}')}
    # threshold sweep (a safer threshold may trade recall for fewer false alarms)
    B["threshold_sweep"] = {str(t): {k: metrics(yB, pB, t)[k] for k in ("precision", "recall", "false_positive_rate", "f1")}
                            for t in (0.3, 0.4, 0.5, 0.6, 0.7)}
    missed = [rows[i]["text"][:140] for i, s in zip(te_idx, pB) if rows[i]["y"] == 1 and s < 0.5]
    false_alarms = [rows[i]["text"][:140] for i, s in zip(te_idx, pB) if rows[i]["y"] == 0 and s >= 0.5]
    B["missed_red_examples"] = missed[:8]
    B["false_alarm_examples"] = false_alarms[:8]
    report["B_real_world"] = B

    # -------- C. sanity: shuffled labels
    _, pC = fit_eval(rows, tr, te, a.seed, shuffle_labels=True)
    report["C_shuffled_label_sanity"] = metrics(yt, pC)

    # -------- final model: train on all rows, save
    final = TfidfLR(seed=a.seed).fit(texts, [r["y"] for r in rows])
    final.save(os.path.join(a.out, "model.json"))
    # -------- E. held-out benign chat (all GREEN; every flagged row is a false alarm)
    if os.path.exists(a.benign):
        bn = list(csv.DictReader(open(a.benign, encoding="utf-8")))
        bp = [final.proba(r["text"]) for r in bn]
        report["E_benign_chat"] = {"n": len(bn), "false_alarms_at_0.5": sum(x >= 0.5 for x in bp),
                                   "false_alarm_rate": round(sum(x >= 0.5 for x in bp) / len(bn), 4),
                                   "flagged": [r["text"][:90] for r, x in zip(bn, bp) if x >= 0.5][:10]}

    # -------- D. independent hand-written probes (never in training data)
    probes = list(csv.DictReader(open(a.probes, encoding="utf-8")))
    py = [int(r["y_mule"]) for r in probes]
    pp = [final.proba(r["text"]) for r in probes]
    kinds = defaultdict(list)
    for r, s_ in zip(probes, pp):
        kinds[r["kind"]].append(int((s_ >= 0.5) == (r["y_mule"] == "1")))
    report["D_probes"] = {"overall": metrics(py, pp),
                          "accuracy_by_kind": {k: f"{sum(v)}/{len(v)}" for k, v in sorted(kinds.items())},
                          "wrong": [{"y": r["y_mule"], "p": round(s_, 2), "text": r["text"][:110]}
                                    for r, s_ in zip(probes, pp) if (s_ >= 0.5) != (r["y_mule"] == "1")]}
    red, green = final.top_features(15)
    report["top_red_features"], report["top_green_features"] = red, green
    json.dump(report, open(os.path.join(a.out, "metrics.json"), "w"), indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
