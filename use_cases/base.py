"""Common contract for rules operating on normalized DeepStream metadata."""


class BaseChecklist:
    name = ""
    alert_types = ()
    suggestions = ()

    def __init__(self, options=None):
        self.options = options or {}

    def evaluate(self, frame_ctx, objects, state):
        """Return detections, alerts, and tracking events.

        Each object has a bbox (left, top, width, height), label, confidence,
        tracker_id (None for untracked objects), and a set of attribute labels.
        The frame context supplies camera details, dimensions, timestamp and
        monotonic time. State is private to this checklist on this camera.
        """
        raise NotImplementedError

    def get_ui_profile(self):
        return {"name": self.name, "alert_types": self.alert_types,
                "nlq_suggestions": self.suggestions}


def people_in_zone(frame, people, polygon):
    """Select people whose bbox bottom-center lies inside a normalized polygon."""
    occupants = []
    for person in people:
        left, top, width, height = person["bbox"]
        x = (left + width / 2) / frame["width"]
        y = (top + height) / frame["height"]
        inside = False
        x1, y1 = polygon[-1]
        for x2, y2 in polygon:
            if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                inside = not inside
            x1, y1 = x2, y2
        if inside:
            occupants.append(person)
    return occupants


def add_event(result, event_type, person=None, metadata=None, *, violation=True, description=""):
    """Append one detection and, for violations, an alert linked to that detection."""
    bbox = person["bbox"] if person else (0, 0, 0, 0)
    person_id = person["tracker_id"] if person else None
    metadata = {"checklist_event": event_type, **(metadata or {})}
    detection = {
        "detection_type": event_type, "person_id": person_id, "bbox": bbox,
        "confidence": person["confidence"] if person else 0,
        "status": "violation" if violation else "compliant", "metadata": metadata,
    }
    result["detections"].append(detection)
    if violation:
        result["alerts"].append({
            "detection": detection, "alert_type": event_type, "person_id": person_id,
            "description": description, "metadata": metadata,
        })
    return detection
