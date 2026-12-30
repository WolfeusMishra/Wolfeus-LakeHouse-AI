"""Validate Fieldscope's COCO-SSD detections and answer basic scene questions."""
from collections import Counter
import re

LABELS = set("""person
bicycle
car
motorcycle
airplane
bus
train
truck
boat
traffic light
fire hydrant
stop sign
parking meter
bench
bird
cat
dog
horse
sheep
cow
elephant
bear
zebra
giraffe
backpack
umbrella
handbag
tie
suitcase
frisbee
skis
snowboard
sports ball
kite
baseball bat
baseball glove
skateboard
surfboard
tennis racket
bottle
wine glass
cup
fork
knife
spoon
bowl
banana
apple
sandwich
orange
broccoli
carrot
hot dog
pizza
donut
cake
chair
couch
potted plant
bed
dining table
toilet
tv
laptop
mouse
remote
keyboard
cell phone
microwave
oven
toaster
sink
refrigerator
book
clock
vase
scissors
teddy bear
hair drier
toothbrush""".splitlines())
POSITIONS = {"left", "center", "right"}


def describe(scene, question):
    if not isinstance(scene, list) or len(scene) > 20:
        raise ValueError("Invalid Fieldscope scan.")
    objects = []
    for item in scene:
        if not isinstance(item, dict):
            raise ValueError("Invalid Fieldscope detection.")
        label, position = item.get("label"), item.get("position")
        if not isinstance(label, str) or not isinstance(position, str):
            raise ValueError("Invalid Fieldscope detection.")
        if label not in LABELS or position not in POSITIONS:
            raise ValueError("Unknown Fieldscope object or position.")
        objects.append((label, position))
    if not objects:
        return "Fieldscope didn't detect any objects in this scan.", ""

    counts = Counter(objects)
    summary = "; ".join(f"{count} × {label} ({position})"
                        for (label, position), count in counts.items())
    question = question.casefold().strip().rstrip("?!., ")
    question = re.sub(r"^(?:hey |hi )?lyra[, ]+", "", question)
    if re.fullmatch(r"(?:what (?:can|do) you see(?: right now)?|what is in (?:the |this )?(?:frame|scene|picture)|describe (?:the |this )?scene|(?:show|tell) me what you (?:can )?see|(?:open|show) (?:me )?(?:the |my )?camera)", question):
        phrases = []
        for (label, position), count in counts.items():
            noun = label if count == 1 else {"person": "people", "mouse": "mice", "scissors": "scissors"}.get(label, label + "s")
            where = "in the center" if position == "center" else "on the " + position
            phrases.append(f"{count} {noun} {where}")
        return "I can see " + ", ".join(phrases) + ".", summary
    match = re.match(r"how many (.+?)(?: (?:can|do) you see| are there| are in (?:the |this )?frame)?$", question)
    if match:
        name = match.group(1)
        label = {"people": "person", "persons": "person", "phones": "cell phone"}.get(name, name)
        if label not in LABELS and label.endswith("s"):
            label = label[:-1]
        if label in LABELS:
            total = sum(item == label for item, _ in objects)
            return f"Fieldscope detected {total} {name} in this scan.", summary
    return None, summary
