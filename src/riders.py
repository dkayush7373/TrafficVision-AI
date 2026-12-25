from collections import defaultdict


def coverage(box, region):
    x, y, a, b = box
    lft, top, r, d = region
    area = max(0, min(a, r) - max(lft, x)) * max(0, min(b, d) - max(top, y))
    return area / max(1, (a - x) * (b - y))


def link(tracks, c):
    bikes = [t for t in tracks if t.label == "motorcycle"]
    groups = defaultdict(list)
    for person in tracks:
        if person.label != "person":
            continue
        scores = []
        for bike in bikes:
            x, y, a, b = bike.box
            scores.append(
                (
                    coverage(person.box, (x, y - (b - y) * c.upper_extension, a, b)),
                    bike.id,
                )
            )
        if scores and max(scores)[0] >= c.containment:
            groups[max(scores)[1]].append(person)
    return groups


class Riders:
    def __init__(self, c):
        from ultralytics import YOLO

        self.c = c
        self.model = YOLO(str(c.model))
        if not {"helmet", "no_helmet"}.issubset(self.model.names.values()):
            raise ValueError("riders.model requires helmet and no_helmet labels")

    def flags(self, frame, tracks):
        results = {}
        for bike, people in link(tracks, self.c).items():
            flags = set()
            if len(people) >= self.c.minimum_people:
                flags.add("triple_riding")
            for person in people:
                x, y, a, b = person.box
                pred = self.model.predict(
                    frame[y:b, x:a], conf=self.c.confidence, verbose=False
                )[0]
                labels = {pred.names[int(i)] for i in pred.boxes.cls.tolist()}
                if "no_helmet" in labels and "helmet" not in labels:
                    flags.add("no_helmet")
            results[bike] = flags
        return results
