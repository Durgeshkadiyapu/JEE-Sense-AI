"""Package only the pinned original questions and renders. Run as a module from the repo root."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image
from scripts.build_original_neighbors import build, ROOT

VERSION = "9d3b6fca55e4490c707f2d7237960318cd4064bbe935028d373e1051e14baf85"
SETS = "16d2636143c61cb07c9e4ce6bb5cfcdf504405c72d4fdfc313215632262e9bdb"


# Practice display labels. Correct misleading source headings without editing
# the paper assignment, answer, prompt, question ID or authoring-source fingerprint.
PRACTICE_TITLES = {
    "M105": "Separable differential equation",
    "M112": "Complex conjugate equation",
    "M140": "Quadratic roots in a fixed ratio",
    "P32": "Induced EMF from a flux graph",
    "P44": "Gravitational field inside a planet",
    "P114": "RMS speeds of two gases",
    "P153": "Thermal equilibrium of ideal gases",
    "C127": "Mean bond enthalpy",
    "C137": "Carbon hybridisation and acidity",
    "C145": "Ground state energy of a hydrogen-like ion",
}


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def stage(q):
    # Study routing for this collection only. Combined chapters use topic overrides.
    if q["id"] in {"M18","M05","M51","M65","M97","M125","M139","M64","M124",
                   "P78","P105","P145","C153","C163"}:
        return "12"
    if q["id"] in {"M43","M167","M03","M29","M61","M93","M16","M63","M77","M95",
                   "M123","M151","M165","M171","C41","C78","C90","C150"}:
        return "11"
    cid = q["chapter_id"]
    return "11" if (cid in {1,2,4,5,6,10,14,34,35,36,37,38,40,43,44,47,48,49,54}
                    or 15 <= cid <= 24) else "12"


def package(src, raster, model):
    out = ROOT/"app/original525"
    records = json.loads((src/"bank.json").read_text("utf8"))
    sets = json.loads((src/"sets.json").read_text("utf8"))
    layout = json.loads((raster/"layout.json").read_text("utf8"))
    hashes = [digest({k:v for k,v in q.items() if k != "sha256"}) for q in records]
    if (hashes != [q["sha256"] for q in records] or digest(hashes) != VERSION
            or digest(sets) != SETS):
        raise ValueError("Unexpected original bank version")
    out.mkdir(exist_ok=True)
    placement = {uid:(name, i) for name, ids in sets.items() for i,uid in enumerate(ids,1)}
    questions = []
    inputs = []
    for q in records:
        uid = q["id"]
        filename = uid+".png"
        section, i = placement[uid]
        if uid in PRACTICE_TITLES:
            if section != "practice":
                raise ValueError("Unexpected title revision in mock")
            q = dict(q, topic=PRACTICE_TITLES[uid])
        data = (raster/filename).read_bytes()
        with Image.open(raster/filename) as pic:
            if pic.size != (1190,layout[uid]["height"]) or pic.format != "PNG":
                raise ValueError(uid)
            pixel = hashlib.sha256(pic.convert("RGB").tobytes()).hexdigest()
        (out/filename).write_bytes(data)
        correct = str("ABCD".index(q["key"])+1) if q["options"] else q["key"]
        questions.append(dict(uid=uid, rid=q["record_id"], sha=q["sha256"], cid=q["chapter_id"],
            subject=q["subject"], number=i, section=section, stage=stage(q), topic=q["topic"],
            stem=q["stem"], chapter=q["chapter"], hints=q["hints"], diagram=bool(q["figure"]),
            choices=q["options"], graph_choices=bool(q["option_figures"]),
            kind="MCQ" if q["options"] else "NUMERICAL", key=correct,
            solution="\n".join([*q["steps"],"Watch out · "+q["trap"]]),
            pixel=pixel, image_hash=hashlib.sha256(data).hexdigest(), layout=layout[uid]))
        inputs.append((q["record_id"],None,None,None,None,q["chapter_id"],None,q["topic"]+". "+q["stem"]))
    build(model, inputs, out/"scores.json")
    package = dict(version=VERSION, assignment=SETS, questions=questions,
                   scores_sha256=hashlib.sha256((out/"scores.json").read_bytes()).hexdigest())
    raw = json.dumps(package,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
    (out/"manifest.json").write_bytes(raw)
    print("Manifest SHA256",hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    for arg in ("source","rasters","model"):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    package(args.source,args.rasters,args.model)
