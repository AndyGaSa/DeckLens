"""Private validation manifest for one known development image. No inference imports."""

import hashlib
import json
import sys
from pathlib import Path

# Manual transcription, in display order. Never used to produce predictions.
EXPECTED = {
    "OP09-042": 1,
    "OP09-056": 4,
    "OP17-054": 2,
    "OP16-056": 4,
    "ST25-001": 2,
    "ST25-002": 4,
    "ST25-004": 4,
    "ST25-005": 4,
    "OP09-048": 4,
    "OP12-049": 2,
    "OP16-051": 2,
    "ST25-003": 4,
    "EB05-021": 4,
    "OP09-051": 3,
    "OP18-059": 2,
    "OP09-057": 4,
    "OP16-058": 1,
}
DIGEST = "3223b6e68274edf79331e7ad81d08a7b529e743c948fbd306632dd1662b31d78"

if __name__ == "__main__":
    file = Path(sys.argv[1]) / "new-001.jpg"
    if hashlib.sha256(file.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit("Unexpected gold image")
    print(
        json.dumps(
            [
                {
                    "staged": file.name,
                    "domain": "digital",
                    "image_sha256": DIGEST,
                    "expected": EXPECTED,
                }
            ]
        )
    )
