"""Measure one pass of the TrafficCamNet sample in the FactoryCV DeepStream container."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import gi
gi.require_version("GstPbutils", "1.0")
from gi.repository import Gst, GstPbutils
from client_profile import load_profile
from database import FactoryDB
from pipeline import FactoryPipeline
from video_feed import VideoFeed


class Measurement(FactoryPipeline):
    frames = 0
    first_frame = None

    def _normalized_objects(self, frame_meta, pyds):
        if self.frames == 0:
            self.first_frame = perf_counter()
        self.frames += 1
        return super()._normalized_objects(frame_meta, pyds)


def main():
    Gst.init(None)
    profile = load_profile(ROOT / "profiles/trafficcamnet_test.json")
    profile.update(loop_sample=False, no_display=True, simulate=False)
    uri = profile["cameras"][0]["uri"]
    discoverer = GstPbutils.Discoverer.new(10 * Gst.SECOND)
    duration = discoverer.discover_uri(uri).get_duration()
    gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
                         capture_output=True, text=True, check=True).stdout.strip()
    with TemporaryDirectory() as tmp:
        db = FactoryDB(Path(tmp) / "measurement.db")
        run = Measurement([uri], db, config=profile, video_feed=VideoFeed())
        start = perf_counter()
        run.build_pipeline()
        run.start()
        end = perf_counter()
        if not run.frames or not run._reached_eos:
            raise SystemExit("Incomplete run: no frames or no end-of-stream.")
        # Includes final processing and shutdown. No browser client is connected.
        elapsed = end - run.first_frame
        print(json.dumps({"gpu_and_driver": gpu, "clip_seconds": duration / Gst.SECOND,
                          "processed_frames": run.frames, "start_to_first_frame_s": run.first_frame - start,
                          "first_frame_to_return_s": elapsed, "total_wall_s": end - start,
                          "frames_per_s": run.frames / elapsed, "distinct_tracker_ids": db.execute_query(
                              "SELECT COUNT(DISTINCT person_id) AS n FROM person_tracking")[0]["n"]}, indent=2))


if __name__ == "__main__":
    main()
