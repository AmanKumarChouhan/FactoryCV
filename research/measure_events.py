"""Controlled event-persistence experiment. Run with host Python, without a GPU."""
import json
import sys
import tempfile
import types
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# Only FactoryPipeline's pure metadata/persistence path is exercised.
sys.modules["gi"] = Mock()
sys.modules["gi.repository"] = types.SimpleNamespace(GLib=None, Gst=None)
from database import FactoryDB
from pipeline import FactoryPipeline
from use_cases.food_hygiene import FoodHygiene


def trial(change_label, cooldown):
    with tempfile.TemporaryDirectory() as folder:
        db = FactoryDB(Path(folder) / "events.db")
        pipeline = FactoryPipeline([], db)
        checklist = FoodHygiene()
        state = {}
        origin = datetime(2026, 1, 1, 12)
        for i in range(360):
            t = i / 30
            attributes = {"no_ppe"} if not change_label or i < 90 else {"no_hair_mask"}
            person = {"label": "person", "tracker_id": 7, "bbox": (10, 20, 30, 40),
                      "confidence": 0.9, "attributes": attributes}
            frame = {"camera_id": 0, "camera_name": "Fixture", "frame_number": i,
                     "width": 640, "height": 360, "monotonic": t,
                     "timestamp": origin + timedelta(seconds=t)}
            if not cooldown:
                pipeline._cooldown.clear()
            pipeline._persist_checklist(frame, checklist.evaluate(frame, [person], state))
        rows = db.execute_query("SELECT MIN(frame_number) AS first_frame, detection_type, "
                                "COUNT(*) AS events FROM detections GROUP BY detection_type")
        return {"alerts": db.execute_query("SELECT COUNT(*) AS n FROM alerts")[0]["n"],
                "tracking_violations": db.get_person_log(7)[0]["total_violations"], "detections": rows}


if __name__ == "__main__":
    for switch in (False, True):
        for enabled in (False, True):
            repeats = [trial(switch, enabled) for _ in range(3)]
            assert repeats[0] == repeats[1] == repeats[2]
            print(json.dumps({"switch_at_frame_90": switch, "cooldown_enabled": enabled,
                              "identical_repeats": len(repeats), **repeats[0]}))
