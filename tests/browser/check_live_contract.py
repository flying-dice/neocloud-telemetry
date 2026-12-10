"""Verify the deployed sealed Telemetry artifact on a disposable NeoCloud node."""

import argparse
import json
from pathlib import Path
import tarfile
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from fixture import HEALTH, HEALTH_STATE, INDEX, MOUNT


def fetch(origin, path, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        with urlopen(Request(origin + path, headers=headers), timeout=15) as response:
            return response.status, response.read()
    except HTTPError as error:
        return error.code, error.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", required=True, help="Loopback URL of an installed scratch Telemetry app")
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--token-file", type=Path, help="Scratch token file, omitted for a local operator test gateway")
    args = parser.parse_args()
    origin = args.node.rstrip("/")
    url = urlsplit(origin)
    if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"} or url.path or url.username:
        parser.error("use the origin of a disposable loopback node")
    token = args.token_file.read_text(encoding="utf-8").strip() if args.token_file else None
    status, health = fetch(origin, HEALTH)
    assert status == 200 and json.loads(health) == HEALTH_STATE, status
    with tarfile.open(args.archive) as archive:
        assets = [entry for entry in archive.getmembers() if entry.isfile() and entry.name.startswith("public/")]
        assert assets
        for entry in assets:
            status, received = fetch(origin, MOUNT + entry.name.removeprefix("public"))
            assert status == 200 and received == archive.extractfile(entry).read(), entry.name
    status, data = fetch(origin, INDEX, token)
    assert status == 200, status
    revision = json.loads(data)["apps"]["telemetry"]
    endpoint = f"{INDEX}/telemetry/logs"
    status, data = fetch(origin, f"{endpoint}?after=0&limit=301", token)
    assert status == 200, status
    lines = json.loads(data)["lines"]
    assert lines
    for line in lines:
        assert isinstance(line["id"], int)
        assert isinstance(line["at"], (int, float)) and 1_000_000_000 <= line["at"] < 10_000_000_000
        assert isinstance(line["message"], str) and line["message"].strip()
        assert line["level"] in {"trace", "debug", "info", "warn", "error"}
        assert isinstance(line["revision"], str) and isinstance(line["node"], str)
    assert any(line["revision"] == revision for line in lines)
    latest = max(line["id"] for line in lines)
    status, data = fetch(origin, f"{endpoint}?after={latest}&limit=301", token)
    assert status == 200 and all(line["id"] > latest for line in json.loads(data)["lines"])
    if token:
        assert fetch(origin, INDEX)[0] in (401, 403)
        assert fetch(origin, endpoint)[0] in (401, 403)
    print(f"Live Telemetry health, operator index and cursor passed with {len(lines)} records and {len(assets)} matching assets.")


if __name__ == "__main__":
    main()
