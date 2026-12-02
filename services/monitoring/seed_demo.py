import json
import os
import sys
import urllib.request

from fixtures import demo_metrics

MONITORING_URL = os.environ.get("MONITORING_URL", "http://localhost:5002")


def main():
    points = demo_metrics()
    failures = 0
    for p in points:
        req = urllib.request.Request(
            f"{MONITORING_URL}/metrics",
            data=json.dumps(p).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req) as res:
                if res.status != 201:
                    failures += 1
        except urllib.error.HTTPError as e:
            print(f"failed ({e.code}): {e.read().decode()}", file=sys.stderr)
            failures += 1
    print(f"Posted {len(points) - failures}/{len(points)} demo metrics to {MONITORING_URL}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
