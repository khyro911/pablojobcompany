"""Run one job without the web page.

  python -m clip_office.cli "inbox/my video.mp4" --layout fill
  python -m clip_office.cli "inbox/my video.mp4" --layout camstack --cam 0.70,0.02,0.28,0.30
(--cam is x,y,width,height of the facecam as fractions of the frame)
"""
import argparse, json, os, time
from . import pipeline, media


def main():
    ap = argparse.ArgumentParser(description="Pablo Job Company command line")
    ap.add_argument("video")
    ap.add_argument("--layout", choices=["fill", "camstack"], default="fill")
    ap.add_argument("--cam", help="x,y,w,h as fractions (0-1) or pixels")
    ap.add_argument("--clips", type=int)
    a = ap.parse_args()
    if a.clips:
        pipeline.save_settings({"clips": a.clips})
    layout = {"mode": a.layout}
    if a.layout == "camstack":
        if not a.cam:
            ap.error("--cam is required for camstack")
        v = [float(x) for x in a.cam.split(",")]
        if all(x <= 1 for x in v):
            info = media.probe(a.video)
            v = [v[0] * info["width"], v[1] * info["height"], v[2] * info["width"], v[3] * info["height"]]
        layout["cam"] = [int(x) // 2 * 2 for x in v]
    office = pipeline.Office()
    job = office.submit(os.path.abspath(a.video), layout)
    seen = {k: 0 for k in office.agents}
    while True:
        snap = office.snapshot()
        for ag in snap["agents"]:
            for line in ag["log"][seen[ag["id"]]:]:
                print(f"[{ag['name']:<5}] {line}", flush=True)
            seen[ag["id"]] = len(ag["log"])
        if not snap["current"] and not snap["queue"]:
            j = json.load(open(os.path.join(pipeline.JOBS, job["id"], "job.json"), encoding="utf-8"))
            if j["status"] in ("done", "error"):
                print("\nResult:", j["status"], "->", os.path.join(pipeline.JOBS, job["id"]))
                break
        time.sleep(0.5)


if __name__ == "__main__":
    main()
