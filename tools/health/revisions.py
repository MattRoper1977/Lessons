"""Read only full commit IDs from the two existing publication workflows."""
import re
import sys
from pathlib import Path


def revision(kind, text):
    patterns = {
        "site": r"^\s*builder_ref:\s*['\"]?([a-f0-9]{40})['\"]?\s*$",
        "apps": r"^\s*ref:.*MattRoper1977/Matt-s-Apps-.*\|\|\s*'([a-f0-9]{40})'\s*}}\s*$",
    }
    hits = re.findall(patterns[kind], text, re.MULTILINE)
    if len(hits) != 1:
        raise ValueError("Expected one reviewed full commit ID for " + kind)
    if kind == "site" and "education-publication.yml@" + hits[0] not in text:
        raise ValueError("Builder and reusable workflow must match")
    return hits[0]


if __name__ == "__main__":
    print("revision=" + revision(sys.argv[1], Path(sys.argv[2]).read_text(encoding="utf8")))
