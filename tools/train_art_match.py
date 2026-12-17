import json
import sys
from pathlib import Path

import cv2 as cv
import numpy as np
from sklearn.linear_model import LogisticRegression

from art_match import features


def samples(path):
    photo, truth, scan = json.loads(path.read_text())
    frame = np.ascontiguousarray(np.rot90(cv.imread(photo, 0), -scan["rotation"]))
    dims = np.float32(frame.shape[1::-1])
    rows = [r for r in scan["items"] if r["matches"] >= 18 and not r["excluded"]
            and r["id"] in truth and Path("cache/cards", r["key"] + ".jpg").exists()]
    refs = [cv.imread(str(Path("cache/cards", r["key"] + ".jpg")), 0) for r in rows]
    for row in rows:
        quad = np.float32(row["quad"]) * dims
        for other, ref in zip(rows, refs):
            if other is not row and other["id"] == row["id"]:
                continue
            yield photo, features(frame, quad, ref), int(other is row)


def train(folder):
    data = [sample for path in sorted(folder.glob("*.json")) for sample in samples(path)]
    groups, values, labels = map(np.asarray, zip(*data))
    scores = np.zeros(len(labels))
    model = LogisticRegression(C=40)
    for group in np.unique(groups):
        test = groups == group
        model.fit(values[~test], labels[~test])
        scores[test] = model.predict_proba(values[test])[:, 1]
    print("Accepted positives", labels[scores > .99].sum(), "of", labels.sum())
    print("Accepted negatives", (1 - labels[scores > .99]).sum(), "of", (1 - labels).sum())
    model.fit(values, labels)
    print(model.coef_, model.intercept_)


if __name__ == "__main__":
    cv.setNumThreads(1)
    train(Path(sys.argv[1]))
