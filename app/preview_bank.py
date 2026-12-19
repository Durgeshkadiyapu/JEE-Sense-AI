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


def build(bank):
    bank.mkdir(parents=True, exist_ok=True)
    pool, layouts, chapters, index = {}, {}, [], []
    for n in range(2, 8):
        paper = f"PREVIEW_{2019+n}_S1"
        for i, (cid, stem, answer) in enumerate(exercises(n), 1):
            digest = sha256((paper+stem).encode()).hexdigest()
            rid = f"{digest[:16]}-Q{i:03d}"
            lines = textwrap.wrap(stem, 61)
            numeric = n == 7 or (n == 6 and i % 5 == 0)
            key = str(answer)
            if not numeric:
                choices = [answer, answer+1, answer-1, answer+3]
                random.Random(digest).shuffle(choices)
                key = str(choices.index(answer)+1)
                lines.append("       ".join(f"({j}) {v}" for j, v in enumerate(choices, 1)))
            image, label = rid+".png", rid+"-key.png"
            pixel, bounds = draw(bank/image, lines)
            _, key_bounds = draw(bank/label, [("Answer: " if numeric else "Correct option: ")+key])
            layouts[rid] = dict(image=pixel, paper=digest, key=sha256((bank/label).read_bytes()).hexdigest())
            subject = ("Physics", "Chemistry", "Mathematics")[(i-1)//5]
            common = dict(record_id=rid, paper_sha256=digest, subject=subject, printed_answer=key, pixel_sha256=pixel)
            pool[rid] = dict(**common, paper=paper, question_number=i, page=1, key_page=1,
                             type="NUMERICAL" if numeric else "MCQ", image=image, key_image=label,
                             question_pixels=bounds, key_pixels=key_bounds)
            chapters.append(json.dumps(dict(**common, chapter_id=cid, status="verified")))
            index.append(json.dumps(dict(record_id=rid, content=dict(stem_text=stem))))
    (bank/"chapter_index.jsonl").write_text(chr(10).join(chapters), encoding="utf8")
    (bank.parent/"records.jsonl").write_text(chr(10).join(index), encoding="utf8")
    return pool, layouts
