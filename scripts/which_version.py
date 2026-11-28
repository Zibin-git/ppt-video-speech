# -*- coding: utf-8 -*-
"""Report which edition is running on each local port.

Run with any Python 3 (no extra dependencies required):

    python scripts/which_version.py

It probes the health endpoint of the two known ports and prints the edition
marker returned by the server, so you can tell the GitHub standalone repo
from the original enhanced app at a glance.
"""
import json
import urllib.request

PORTS = (8767, 8768)
EXPECTED = {
    "8767": "old/enhanced app (no edition marker)",
    "8768": "github-standalone",
}


def probe(port):
    url = "http://127.0.0.1:%d/api/health" % port
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        return "NOT RUNNING (%s)" % type(exc).__name__
    edition = data.get("edition")
    if edition:
        return "edition=%s  repo=%s" % (edition, data.get("repo_root", "?"))
    return "edition=<none>  (legacy app without marker)  port=%s" % data.get("port")


def main():
    print("Expected mapping:")
    for port, label in EXPECTED.items():
        print("  %s -> %s" % (port, label))
    print("\nLive result:")
    for port in PORTS:
        print("  %d: %s" % (port, probe(port)))


if __name__ == "__main__":
    main()
