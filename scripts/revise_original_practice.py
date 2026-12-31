"""Apply the first practice revision to a fresh export, leaving the frozen authoring files alone."""
import argparse
import json
import shutil
from pathlib import Path

from scripts.package_525 import SETS, digest

BASE = "4f1233cc971b8bc7083acb9ce4fbcd63022480e9ccdc00d124b5048cfe4cb95c"

# Preserve the chapter, class, item format and assignment of each practice slot.
# The record IDs change because these are materially different questions.
CHANGES = {
    "P127": dict(
        topic="Projectile motion and delayed braking",
        stem=("A ball is launched at 25 m/s at 30° above the horizontal. At launch a cart is moving "
              "at 14 m/s. It coasts for a while, then brakes uniformly at 8 m/s² and stops just as "
              "the ball returns to its launch height. How long did the cart coast after launch? "
              "Take g = 10 m/s² and neglect air resistance."),
        options=["0.75 s", "1.25 s", "1.75 s", "2.50 s"],
        hints=["Resolve the launch velocity vertically. The return trip includes both ascent and descent.",
               "The cart coasts and then brakes. Subtract the braking duration from the time of flight."],
        principle="Independent motions can be compared on a shared time axis.",
        steps=["The initial vertical velocity is 25 sin 30° = 12.5 m/s.",
               "The ball returns to its launch height after 2 × 12.5 / 10 = 2.50 s.",
               "Braking lasts 14 / 8 = 1.75 s, so the coasting time is 2.50 − 1.75 = 0.75 s."],
        trap="The time to the highest point is only half the flight time.",
    ),
    "C05": dict(
        topic="Limiting reagent and carbonate purity",
        stem=("A 10.0 g mixture of CaCO₃ and an inert solid reacts with 60.0 mL of 1.00 M HCl. "
              "When gas evolution stops, some CaCO₃ remains. Adding excess HCl to the residue "
              "releases a further 0.224 L of dry CO₂. What was the initial mass percentage of "
              "CaCO₃? Use 22.4 L/mol for the gas and 100 g/mol for CaCO₃."),
        hints=["Use the remaining carbonate to identify the limiting reagent in the first stage.",
               "One mole of carbonate consumes two moles of HCl and releases one mole of CO₂."],
        principle="Use the stoichiometric ratios separately for the two stages.",
        steps=["CaCO₃ + 2HCl → CaCl₂ + H₂O + CO₂. Carbonate remains, so the initial acid is consumed.",
               "The first stage consumes 0.0600 × 1.00 / 2 = 0.0300 mol of CaCO₃.",
               "The residue contains 0.224 / 22.4 = 0.0100 mol of CaCO₃.",
               "The initial mass is (0.0300 + 0.0100) × 100 = 4.00 g, or 40% of 10.0 g."],
        trap="The measured gas came from the residue alone.",
    ),
    "M102": dict(
        topic="Arithmetic progression of logarithms",
        stem=("The numbers log₃(aₙ + 2), for n = 1, 2, 3, …, form an arithmetic progression. "
              "Given a₁ = 2 and a₃ = 34, find a₆."),
        hints=["Convert a constant difference of logarithms into a constant ratio.",
               "From the first term to the third there are two equal ratio steps."],
        principle="Exponentiating an arithmetic progression gives a geometric progression.",
        steps=["Write bₙ = aₙ + 2. Since log₃(bₙ) has a constant difference, bₙ has a fixed positive ratio r.",
               "Here b₁ = 4 and b₃ = 36. Hence r² = 36/4 = 9, so r = 3.",
               "Then b₆ = 4 × 3⁵ = 972, which gives a₆ = 972 − 2 = 970."],
        trap="The geometric sequence is formed by the shifted terms aₙ + 2.",
    ),
}


def revise(source, dest):
    items = json.loads((source / "bank.json").read_bytes())
    sets = json.loads((source / "sets.json").read_bytes())
    hashes = [digest({k: v for k, v in q.items() if k != "sha256"}) for q in items]
    if digest(hashes) != BASE or digest(sets) != SETS or not CHANGES.keys() <= set(sets["practice"]):
        raise ValueError("Expected the original 525 authoring export and practice slots")
    dest.mkdir(exist_ok=False, parents=True)
    for q in items:
        if q["id"] in CHANGES:
            q.update(CHANGES[q["id"]])
            q["record_id"] = "sense-original-v2-" + q["id"]
            q["sha256"] = digest({k: v for k, v in q.items() if k != "sha256"})
    shutil.copytree(source / "figures", dest / "figures")
    shutil.copyfile(source / "sets.json", dest / "sets.json")
    (dest / "bank.json").write_text(json.dumps(items, ensure_ascii=False), encoding="utf8")
    print("Revised digest", digest([q["sha256"] for q in items]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    revise(args.source, args.dest)
