"""Zone occupancy, absence, crowd and after-hours rules."""

from datetime import time

from .base import BaseChecklist, add_event, people_in_zone


class SafetySecurity(BaseChecklist):
    name = "Safety & security"
    alert_types = ("restricted_zone_intrusion", "operator_absent", "crowd_threshold", "after_hours_intrusion")
    suggestions = ("Which camera has the most violations?",)

    def evaluate(self, frame_ctx, objects, state):
        result = {"detections": [], "alerts": [], "tracking_events": []}
        people = [obj for obj in objects if obj["label"] == "person"]
        result["tracking_events"] = [{"person_id": obj["tracker_id"]} for obj in people if obj["tracker_id"] is not None]
        now = frame_ctx["monotonic"]
        for zone in self.options.get("zones", []):
            occupants = people_in_zone(frame_ctx, people, zone["polygon"])
            name = zone["name"]
            meta = {"zone_name": name, "crowd_count": len(occupants)}
            if zone.get("restricted"):
                for person in occupants:
                    add_event(result, "restricted_zone_intrusion", person, meta)
            if "operator_absent_seconds" in zone:
                if occupants:
                    state.pop(name, None)
                else:
                    absent = now - state.setdefault(name, now)
                    if absent >= zone["operator_absent_seconds"]:
                        add_event(result, "operator_absent", metadata={**meta, "absence_seconds": round(absent, 2)})
            if "crowd_threshold" in zone and len(occupants) > zone["crowd_threshold"]:
                add_event(result, "crowd_threshold", metadata=meta)
            if occupants and "operating_hours" in zone:
                start, end = map(time.fromisoformat, zone["operating_hours"])
                current = frame_ctx["timestamp"].time()
                opened = start <= current < end if start <= end else current >= start or current < end
                if not opened:
                    for person in occupants:
                        add_event(result, "after_hours_intrusion", person, meta)
        return result
