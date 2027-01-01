"""Made-up spots. None of these is a real business."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Spot:
    slug: str  # the part of the web address that names the spot
    name: str
    kind: str
    pitch: str


SPOTS = {
    spot.slug: spot
    for spot in [
        Spot(
            "velvet-possum",
            "The Velvet Possum",
            "Dive bar",
            "Sticky floors, strong pours, one very loud jukebox.",
        ),
        Spot(
            "biscuit-tribunal",
            "Biscuit Tribunal",
            "Brunch",
            "Every biscuit is judged. So is your order.",
        ),
        Spot(
            "disco-heron",
            "Disco Heron",
            "Dance club",
            "Four floors, two DJs, no indoor voices.",
        ),
        Spot(
            "taco-meridian",
            "Taco Meridian",
            "Late-night tacos",
            "Open until the salsa runs out.",
        ),
        Spot(
            "porch-goblin",
            "Porch Goblin",
            "Patio bar",
            "String lights, big dogs, questionable trivia.",
        ),
    ]
}
