import csv, json, subprocess, sys
import pytest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts/rev27_9_gold_harness.py"


def test_unlabeled_gold_blocks_accuracy(tmp_path):
    src=Path('/mnt/data/rev27_work/REV27_9_REBALANCED/REV27_9_GOLD_120_ANNOTATION_V2_REBALANCED.csv')
    if not src.exists(): pytest.skip("unlabeled gold CSV not shipped; set up tests/fixtures/gold if you have it")
    out=tmp_path/'r.json'
    p=subprocess.run([sys.executable,str(SCRIPT),str(src),'--out',str(out)],capture_output=True,text=True)
    assert p.returncode==0
    r=json.loads(out.read_text())
    assert r['labeled_rows']==0
    assert r['accuracy_status']=='BLOCKED_UNTIL_ADJUDICATED_GOLD'
    assert 'evaluation' not in r


def test_duplicate_keys_are_rejected(tmp_path):
    rows=[{'gold_id':'1','pdf':'a.pdf','q':'1','gold_text_raw':'x','gold_text_norm':'x','gold_status':'TEXT',
           'boundary_status':'OK','option_1_raw':'','option_1_norm':'','option_1_status':'NOT_PRESENT',
           'option_2_raw':'','option_2_norm':'','option_2_status':'NOT_PRESENT','option_3_raw':'','option_3_norm':'','option_3_status':'NOT_PRESENT',
           'option_4_raw':'','option_4_norm':'','option_4_status':'NOT_PRESENT','math_structures':'','visual_status':'NONE','uncertain_spans':'',
           'uncertainty_reason':'','annotator_id':'a','annotation_version':'v2','adjudication_status':'ADJUDICATED','adjudication_notes':''}]
    fields=list(rows[0]); pth=tmp_path/'a.csv'
    with pth.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows+rows)
    out=tmp_path/'r.json'
    p=subprocess.run([sys.executable,str(SCRIPT),str(pth),'--out',str(out)],capture_output=True,text=True)
    assert p.returncode==2
    assert 'duplicate pdf/q keys' in out.read_text()
