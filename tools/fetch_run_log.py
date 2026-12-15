"""Fetch GitHub Actions logs for a run, even while it is still running.

Blob downloads redirect to Azure storage, and the request must not carry the
GitHub token on the redirect hop, so the Authorization header is stripped for
any host other than api.github.com.
"""

from __future__ import annotations

import io
import json
import subprocess
import sys
import urllib.request
import zipfile

API = "https://api.github.com"


def token() -> str:
    out = subprocess.run(
        ["git", "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    for line in out.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("no GitHub token found in the credential helper")


class StripAuthOnRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and not newurl.startswith(API):
            new.remove_header("Authorization")
            new.unredirected_hdrs.pop("Authorization", None)
        return new


def api(path: str):
    req = urllib.request.Request(
        API + path,
        headers={
            "Authorization": f"Bearer {token()}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "opencode",
        },
    )
    opener = urllib.request.build_opener(StripAuthOnRedirect)
    return opener.open(req, timeout=180)


def main() -> int:
    if len(sys.argv) < 2:
        raise SystemExit("usage: fetch_run_log.py <run-id> [out-file] [max-lines]")
    run_id = sys.argv[1]
    out_path = sys.argv[2] if len(sys.argv) > 2 else None
    max_lines = int(sys.argv[3]) if len(sys.argv) > 3 else 60

    run = json.load(api(f"/repos/yozentr/Zombie-Outbreak/actions/runs/{run_id}"))
    print(run["status"], run["conclusion"])
    jobs = json.load(api(f"/repos/yozentr/Zombie-Outbreak/actions/runs/{run_id}/jobs"))
    for job in jobs["jobs"]:
        print(job["name"], job["status"], job["conclusion"])
        for step in job["steps"]:
            print("  ", step["number"], step["name"], step["status"], step["conclusion"])

    job = jobs["jobs"][0]
    try:
        blob = api(f"/repos/yozentr/Zombie-Outbreak/actions/jobs/{job['id']}/logs").read()
    except Exception as exc:  # noqa: BLE001
        print("log fetch failed:", exc)
        return 1

    # The logs endpoint answers with a zip archive on some endpoints and with
    # plain text (job-logs.txt) on others, so accept both.
    if blob[:2] == b"PK":
        archive = zipfile.ZipFile(io.BytesIO(blob))
        text = "\n".join(
            archive.read(name).decode("utf-8", "replace") for name in archive.namelist()
        )
    else:
        text = blob.decode("utf-8-sig", "replace")
    lines = text.splitlines()
    print(f"log lines: {len(lines)}")
    print("\n".join(lines[-max_lines:]))
    if out_path:
        with open(out_path, "w", encoding="utf-8") as handle:
            handle.write(text)
        print("saved", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
