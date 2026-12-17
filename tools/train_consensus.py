import json
import sys
from train_pile_reader import train

if __name__ == "__main__":
    with open(sys.argv[1]) as source:
        samples = [
            (data, target)
            for variant, group, code, original, target, data in map(json.loads, source)
            if original == target
        ]
    train(samples, sys.argv[2], trees=100, seed=151, leaf=4)
