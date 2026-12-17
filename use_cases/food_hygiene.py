"""PPE, hair covering, glove and handwashing checks."""

from .base import BaseChecklist, add_event, people_in_zone


class FoodHygiene(BaseChecklist):
    name = "Food & hygiene"
    alert_types = ("ppe_missing", "hair_mask_missing", "both_missing", "gloves_missing", "handwash_too_short")
    suggestions = ("How many people were without PPE and hair mask today?",)

    def evaluate(self, frame_ctx, objects, state):
        result = {"detections": [], "alerts": [], "tracking_events": []}
        people = [obj for obj in objects if obj["label"] == "person" and obj["tracker_id"] is not None]
        for person in people:
            labels = person["attributes"]
            ppe = not labels.intersection({"no_ppe", "no_helmet", "no_vest", "missing_ppe"})
            hair = not labels.intersection({"no_hair_mask", "no_hair_net", "no_hairnet"})
            if self.options.get("require_positive_labels"):
                ppe = ppe and bool(labels.intersection({"ppe", "ppe_kit", "ppe_vest", "vest", "helmet", "hard_hat"}))
                hair = hair and bool(labels.intersection({"hair_mask", "hair_net", "hairnet"}))
            if not ppe and not hair:
                event_type = "both_missing"
            elif not ppe:
                event_type = "ppe_missing"
            elif not hair:
                event_type = "hair_mask_missing"
            else:
                event_type = "compliant"
            flags = {"ppe_detected": ppe, "hair_mask_detected": hair}
            detection = add_event(result, event_type, person, flags, violation=event_type != "compliant",
                                  description=f"Person #{person['tracker_id']} · {event_type.replace('_', ' ')}")
            detection.update(flags)
            if self.options.get("require_gloves") and (
                "no_gloves" in labels or not labels.intersection({"glove", "gloves"})
            ):
                add_event(result, "gloves_missing", person)
            result["tracking_events"].append({"person_id": person["tracker_id"]})

        for zone in self.options.get("handwash", []):
            self._handwash(frame_ctx, people, state.setdefault(zone["name"], {}), zone, result)
        return result

    @staticmethod
    def _handwash(frame, people, visits, zone, result):
        now = frame["monotonic"]
        visible = {person["tracker_id"]: person for person in people}
        inside = {p["tracker_id"] for p in people_in_zone(frame, people, zone["polygon"])}
        for person_id in inside:
            started, _ = visits.get(person_id, (now, now))
            visits[person_id] = (started, now)
        for person_id in visits.keys() - inside:
            started, last_seen = visits[person_id]
            if person_id not in visible and now - last_seen < zone.get("lost_after_seconds", 2):
                continue
            del visits[person_id]
            # Evaluate a short visit only when the tracker is seen leaving the zone.
            if person_id in visible and now - started < zone.get("min_seconds", 20):
                add_event(result, "handwash_too_short", visible[person_id], {
                    "zone_name": zone["name"], "dwell_seconds": round(now - started, 2),
                })
