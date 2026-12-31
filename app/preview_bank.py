"""Original, reproducible exercises for the public integration preview only."""
from hashlib import sha256
import json
from pathlib import Path
import random
import textwrap

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]


def exercises(n):
    yield 16, f"A stone is thrown vertically upward at {10*n} m/s. With g = 10 m/s² and no drag, after how many seconds does it return to the launch height?", 2*n
    yield 17, f"A {n} kg cart accelerates at 3 m/s² on a level track. Find the net horizontal force in newtons.", 3*n
    yield 18, f"A {2*n} kg mass moves at 4 m/s. Find its kinetic energy in joules.", 16*n
    yield 26, f"A {2*n} ohm resistor and a {3*n} ohm resistor are in series across {10*n*n} V. What is the current in amperes?", 2*n
    yield 24, f"A wave of frequency {5*n} Hz has wavelength 4 m. Find its speed in m/s.", 20*n
    yield 35, f"How many moles of water are present in {18*n} g of pure water? Use a molar mass of 18 g/mol.", n
    yield 36, f"An ion with atomic number {n+10} has a charge of +2 in units of elementary charge. How many electrons does it have?", n+8
    yield 39, f"A solution contains {n} mol of glucose in 500 mL of solution. Find its molarity in mol/L.", 2*n
    yield 42, f"A first-order reaction has a half-life of {n} minutes. How many minutes are required for 87.5% conversion?", 3*n
    yield 49, f"How many hydrogen atoms are in one molecule of an acyclic saturated hydrocarbon with {n} carbon atoms?", 2*n+2
    yield 2, f"If a and b are the roots of x² - {n+2}x + {2*n} = 0, find a² + b².", n*n+4
    yield 3, f"Find the determinant of the matrix with first row ({n+3}, 2) and second row (3, 4).", 4*n+6
    yield 6, f"An arithmetic progression starts with {n}, {n+3}, {n+6}. Find its 11th term.", n+30
    yield 12, f"Find the scalar product of the vectors ({n}, 2, 3) and (4, 1, 2).", 4*n+8
    yield 4, f"How many different committees of two people can be chosen from {n+3} people?", (n+3)*(n+2)//2


def draw(path, lines):
    font = ImageFont.truetype(str(ROOT / "frontend/public/assets/home/DMSans_400Regular.ttf"), 36)
    image = Image.new("RGB", (1320, 110+58*len(lines)), "white")
    pen = ImageDraw.Draw(image)
    pen.text((30, 15), "JEE Sense  /  Original preview exercise", "#16755b", font=font)
    for i, line in enumerate(lines):
        pen.text((30, 82+i*58), line, "#152d27", font=font)
    image.save(path)
    return sha256(image.tobytes()).hexdigest(), [0, 0, *image.size]


ORIGINAL_COUNT = 270
SUBJECTS = ("Physics", "Chemistry", "Mathematics")
METHODS = (
    "The upward journey lasts initial speed divided by g. The fall back to the same height takes just as long. Double the ascent time.",
    "Newton's second law gives the net force as mass times acceleration. Multiply the cart mass by 3.",
    "Kinetic energy is half the mass times speed squared. Multiply the mass by 8 for a speed of 4 m/s.",
    "In series the resistances add. Divide the applied voltage by that total to obtain the current.",
    "A crest travels one wavelength per cycle. Multiply the frequency by the wavelength.",
    "Divide the sample mass in grams by 18 grams per mole.",
    "A neutral atom has one electron per proton. A doubly positive ion has lost two electrons. Subtract two from the atomic number.",
    "500 mL is half a litre. Divide the solute amount by 0.5 L to find the concentration.",
    "After 87.5% conversion, one eighth remains. That takes three successive halvings. Multiply the half-life by three.",
    "For a saturated acyclic hydrocarbon with c carbon atoms, the hydrogen count is 2c + 2.",
    "Read the sum and product of the roots from the coefficients. Square their sum and subtract twice their product.",
    "Multiply the two main diagonal entries and subtract the product of the other two entries.",
    "There are ten steps to the eleventh term. Each step adds three, so add 30 to the first term.",
    "Multiply corresponding components and add. The last two pairs contribute 2 and 6.",
    "There are m choices for the first person and m - 1 for the second. Divide by two because a committee is unordered.",
)


def catalog_items():
    from app.original_exercises import physics, chemistry, mathematics
    # Keep the first six sets stable so previous receipts and bookmarks still resolve.
    for n in range(2, 8):
        for i, ((cid, stem, answer), method) in enumerate(zip(exercises(n), METHODS, strict=True), 1):
            numeric = n == 7 or (n == 6 and i % 5 == 0)
            yield 2019+n, i, SUBJECTS[(i-1)//5], cid, stem, answer, numeric, f"core-{i}", method
    for n in (2, 3, 4):
        for group, generate in enumerate((physics, chemistry, mathematics)):
            for pos, (cid, stem, answer, method) in enumerate(generate(n), 1):
                i=20*group+pos
                yield 2016+n, i, SUBJECTS[group], cid, stem, answer, pos <= 5, f"extended-{i}", method


def variants():
    for year,i,subject,cid,stem,answer,numeric,family,method in catalog_items():
        paper=f"PREVIEW_{year}_S1"
        digest = sha256((paper+stem).encode()).hexdigest()
        rid = f"{digest[:16]}-Q{i:03d}"
        choices = []
        key = str(answer)
        if not numeric:
            if year > 2020:
                choices = [answer,answer+1,answer-1,answer+3]
            else:
                # Vary the position as well as the spacing of the alternatives.
                rng = random.Random(digest+"distractors")
                candidates = sorted({max(1,answer//2), answer*2,answer+1,answer+2,
                                     max(1,answer-1),max(1,answer-2),answer+3}- {answer})
                choices = [answer, *rng.sample(candidates,3)]
            random.Random(digest).shuffle(choices)
            key = str(choices.index(answer)+1)
        yield rid, paper, digest, i, subject, cid, family, stem, choices, key, method + f" The result is {answer}."


def build(bank, *, archive=False):
    bank.mkdir(parents=True, exist_ok=True)
    pool, layouts, chapters, index, solutions = {}, {}, [], [], {}
    for rid,paper,digest,i,subject,cid,family,stem,choices,key,solution in variants():
        if archive and not family.startswith("core-"):
            continue
        lines = textwrap.wrap(stem, 61 if family.startswith("core-") else 54)
        if choices:
            lines.append("       ".join(f"({j}) {v}" for j, v in enumerate(choices, 1)))
        image, label = rid+".png", rid+"-key.png"
        pixel, bounds = draw(bank/image, lines)
        _, key_bounds = draw(bank/label, [("Correct option: " if choices else "Answer: ")+key])
        layouts[rid] = dict(image=pixel, paper=digest, key=sha256((bank/label).read_bytes()).hexdigest())
        common = dict(record_id=rid, paper_sha256=digest, subject=subject, printed_answer=key, pixel_sha256=pixel)
        pool[rid] = dict(**common, paper=paper, question_number=i, page=1, key_page=1,
                         type="MCQ" if choices else "NUMERICAL", image=image, key_image=label,
                         question_pixels=bounds, key_pixels=key_bounds,original_family=family)
        chapters.append(json.dumps(dict(**common, chapter_id=cid, status="verified")))
        index.append(json.dumps(dict(record_id=rid, content=dict(stem_text=stem))))
        solutions[rid]=(pixel,digest,key,solution)
    expected = 90 if archive else ORIGINAL_COUNT
    if len(pool)!=expected or len(set(r['pixel_sha256'] for r in pool.values()))!=expected:
        raise ValueError("Incomplete or duplicated original exercise set")
    if archive:
        # Keep old receipts readable, without putting the old set in new searches.
        for row in pool.values():
            row["session_set"] = "archive"
        with (bank/"chapter_index.jsonl").open("a",encoding="utf8") as f:
            f.write("\n" + "\n".join(chapters))
        return pool,layouts,solutions
    (bank/"chapter_index.jsonl").write_text(chr(10).join(chapters), encoding="utf8")
    (bank.parent/"records.jsonl").write_text(chr(10).join(index), encoding="utf8")
    return pool, layouts, solutions
