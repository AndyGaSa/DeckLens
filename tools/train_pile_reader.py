import json
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier


def train(samples, output, *, trees=200, seed=42, leaf=2):
    values, labels = zip(*samples)
    model = ExtraTreesClassifier(n_estimators=trees, random_state=seed, min_samples_leaf=leaf)
    model.fit(values, labels)
    if list(model.classes_) != [1, 2, 3, 4]:
        raise ValueError("Expected all four stack sizes")
    roots = []
    nodes = []
    thresholds = []
    leaves = []
    for estimator in model.estimators_:
        tree = estimator.tree_
        roots.append(len(nodes))
        for i, feature in enumerate(tree.feature):
            if feature < 0:
                nodes.append([-1, len(leaves)])
                leaves.append(tree.value[i, 0] / tree.value[i, 0].sum())
                thresholds.append(0)
            else:
                nodes.append([feature, roots[-1] + tree.children_right[i]])
                thresholds.append(tree.threshold[i])
    if len(nodes) > np.iinfo(np.int16).max:
        raise ValueError("Forest exceeds compact index range")
    np.savez_compressed(output, roots=np.int32(roots), nodes=np.int16(nodes),
                        thresholds=np.float32(thresholds), leaves=np.float32(leaves))


if __name__ == "__main__":
    train(json.loads(Path(sys.argv[1]).read_text()), sys.argv[2])
