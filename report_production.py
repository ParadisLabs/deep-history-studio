#!/usr/bin/env python3
"""Report production QA, durable previews and approval state to OpsHub."""
import json
import os
import sys
from urllib.parse import quote

from job_report import report


def main(argv):
    path = argv[1] if len(argv) > 1 else "production.json"
    try:
        with open(path) as f:
            summary = json.load(f)
    except Exception as exc:
        print(f"[report] no production summary ({exc})")
        return 0

    jobs = summary.get("jobs") or []
    if not jobs:
        print("[report] no jobs in production summary")
        return 0
    job = jobs[0]
    result = job.get("result") if isinstance(job.get("result"), dict) else {}
    job_id = str(job.get("job_id") or os.environ.get("OPSHUB_JOB_ID") or "")
    uploads = result.get("durable_uploads") if isinstance(result.get("durable_uploads"), dict) else {}
    uploaded = {str(item.get("key")) for item in (uploads.get("uploaded") or [])}

    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
    repository = os.environ.get("GITHUB_REPOSITORY", "").strip()
    run_id = os.environ.get("GITHUB_RUN_ID", "").strip()
    workflow_url = f"{server}/{repository}/actions/runs/{run_id}" if repository and run_id else ""

    video_outputs = []
    for artifact in result.get("artifacts") or []:
        if artifact.get("type") != "video" or not artifact.get("path"):
            continue
        filename = os.path.basename(str(artifact["path"]))
        key = f"jobs/{job_id}/video/{filename}"
        if key not in uploaded or not job_id:
            continue
        width = int(artifact.get("width") or 0)
        height = int(artifact.get("height") or 0)
        label = "Landscape long-form" if width > height else "Vertical short"
        video_outputs.append({
            "label": label,
            "url": f"/dashboard/artifacts/{quote(job_id, safe='')}/video/{quote(filename, safe='')}",
            "width": width, "height": height,
            "duration": artifact.get("duration"),
            "bytes": artifact.get("bytes"),
        })

    synthetic = bool(result.get("synthetic", job.get("production_mode") == "test"))
    durable_verified = bool(uploads.get("verified"))
    publishable = bool(result.get("publishable")) and not synthetic and durable_verified
    verdict = str(result.get("verdict") or "missing")
    blockers = list(result.get("blocking_failures") or [])
    if not durable_verified and not synthetic:
        blockers.append("OpsHub did not verify every durable video artifact upload")
        verdict = "blocked"
    if job.get("status") in ("failed", "cancelled"):
        status = job["status"]
    elif verdict == "blocked":
        status = "blocked"
    elif verdict == "pass" and publishable:
        status = "awaiting_approval"
    else:
        status = "quality_review"
    stage = "approval" if status in ("blocked", "awaiting_approval", "quality_review") else "done"

    qa = {
        "verdict": verdict,
        "synthetic": synthetic,
        "publishable": publishable,
        "approval_required": True,
        "production_mode": result.get("production_mode", job.get("production_mode")),
        "weighted_score": result.get("weighted_score"),
        "scores": result.get("scores"),
        "blocking_failures": blockers,
        "media_validation": result.get("media_validation"),
        "additional_media_validation": result.get("additional_media_validation"),
        "narration_mode": result.get("narration_mode"),
        "narration_coverage": result.get("narration_coverage"),
        "durable_uploads": {
            "enabled": bool(uploads.get("enabled")),
            "verified": durable_verified,
            "uploaded": uploads.get("uploaded") or [],
            "errors": uploads.get("errors") or [],
        },
        "video_outputs": video_outputs,
        "workflow_run_url": workflow_url,
        "artifact_name": "phase3-production",
    }
    detail = (
        f"verdict={verdict} synthetic={synthetic} "
        f"score={qa.get('weighted_score')} durable={durable_verified} "
        f"videos={len(video_outputs)}"
    )
    output = (video_outputs[0]["url"] if video_outputs else workflow_url
              or (result.get("manifest") or {}).get("path", ""))
    out = report(status, stage, 100 if result else 0, detail, output,
                 qa=qa, env={**os.environ, "OPSHUB_JOB_ID": os.environ.get("OPSHUB_JOB_ID", "")})
    print(f"[report] {status}/{stage} -> {out}")
    return 1 if out.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
