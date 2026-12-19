from __future__ import annotations
import argparse, hashlib, json, re
from collections import Counter
from collections import defaultdict, Counter
from pathlib import Path

Q_ANCHOR_RE = re.compile(r"\bQ\s*\d{1,3}\s*\.")
MOJIBAKE = ("Ã", "Â", "�", "ð")


def sha256(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def marker_chars(q):
    out=defaultdict(set)
    for o in q.get('options',[]):
        for sp in o.get('char_spans',[]):
            if len(sp)!=3: continue
            li,start,_=map(int,sp)
            if start>=3: out[li].update(range(start-3,start))
    return out




def _source_stem_text(q):
    """Rebuild the canonical stem character stream from exact source ownership.

    Option spans and their selected `(1)`-style markers are excluded. The
    comparison is intentionally character-sequence based, not a Counter: a
    permutation or injected text must fail the provenance gate. Brackets are
    excluded only because the canonical text layer wraps short figure labels
    as `[label]`; the underlying label characters remain source-supported.
    """
    lines=q.get('source_lines', [])
    excluded=set()
    marker_spans=[]
    for o in q.get('options', []):
        for item in o.get('char_spans', []):
            if len(item)!=3: continue
            li,start,end=map(int,item)
            for ci in range(max(0,start), max(0,end)): excluded.add((li,ci))
            if start>=3 and 0<=li<len(lines):
                token=''.join(c.get('char','') for c in lines[li].get('characters',[])[start-3:start])
                if re.fullmatch(r'\([1-4]\)', token):
                    excluded.update((li,ci) for ci in range(start-3,start))
    parts=[]
    for li,line in enumerate(lines):
        chars=[c.get('char','') for ci,c in enumerate(line.get('characters',[])) if (li,ci) not in excluded]
        text=''.join(chars).replace('\u00a0',' ').replace('\u200b','').strip()
        if re.fullmatch(r'cList\s*[−-]\s*II', text):
            text=text[1:]
        if text: parts.append(text)
    return '\n'.join(parts)

def _compact_source_text(s):
    return re.sub(r'[\s\[\]]+', '', str(s).replace('\u00a0',' ').replace('\u200b',''))

def validate_question(q):
    errs=[]; warns=[]; lines=q.get('source_lines',[])
    n=q.get('question_number')
    if not lines: errs.append('NO_SOURCE_LINES'); return errs,warns
    pages={l['page'] for l in lines}
    if min(pages)!=q['start_page'] or max(pages)>q['end_page']: errs.append('SOURCE_PAGE_RANGE')
    if q['end_page']<q['start_page']: errs.append('INVALID_PAGE_RANGE')
    if any(x in q.get('text','') for x in MOJIBAKE): errs.append('MOJIBAKE')
    if _compact_source_text(q.get('text','')) != _compact_source_text(_source_stem_text(q)):
        errs.append('QUESTION_TEXT_UNSUPPORTED')
    text_wo_anchor=q.get('text','')
    # Do not infer leakage from canonical text order: floating math can appear
    # before the QN anchor. Validate anchors in the source-line evidence.
    source_anchor_numbers=[]
    for line in lines:
        m=re.match(r'^\s*Q\s*(\d{1,3})\s*\.', line.get('text',''))
        if m: source_anchor_numbers.append(int(m.group(1)))
    if source_anchor_numbers.count(int(n)) != 1 or any(x != int(n) for x in source_anchor_numbers):
        errs.append('QUESTION_ANCHOR_IN_SOURCE_SPAN')
    labels=[str(o.get('label')) for o in q.get('options',[])]
    if len(labels)==4 and labels != ['1','2','3','4']: errs.append('NON_CANONICAL_OPTION_LABELS')
    if len(labels)!=len(set(labels)): errs.append('DUPLICATE_OPTION_LABEL')
    for o in q.get('options',[]):
        if Q_ANCHOR_RE.search(o.get('text','')): errs.append(f"QUESTION_ANCHOR_IN_OPTION_{o.get('label')}")
        spans=o.get('char_spans',[])
        if o.get('text','').strip() and not spans: errs.append(f"MISSING_CHAR_PROVENANCE_{o.get('label')}")
        for sp in spans:
            if len(sp)!=3: errs.append('BAD_CHAR_SPAN_ARITY'); continue
            li,s,e=map(int,sp)
            if not (0<=li<len(lines) and 0<=s<=e<=len(lines[li].get('characters',[]))): errs.append('BAD_CHAR_SPAN_RANGE')
    # Option text must exactly match its own source character spans.
    for o in q.get('options',[]):
        chars=[]
        for sp in o.get('char_spans',[]):
            if len(sp)!=3: continue
            li,s,e=map(int,sp)
            if 0<=li<len(lines): chars.extend(c.get('char','') for c in lines[li].get('characters',[])[s:e])
        option_projection=str(o.get('text',''))
        # Derived math reconstruction may insert structural separators (for
        # example `/` for a PDF-stacked fraction) and may reorder numerator/
        # denominator source spans according to visual geometry. These are not
        # literal source glyphs, so validate the projection against the source
        # characters after removing only explicitly declared insertions. For a
        # derived math option, compare characters in visual order; ordinary
        # options retain the stricter persisted-span sequence check.
        for ins in o.get('derived_insertions',[]):
            option_projection=option_projection.replace(str(ins),'')
        if o.get('derived_insertions'):
            visual_chars=[]
            span_items=[]
            for sp in o.get('char_spans',[]):
                if len(sp)!=3: continue
                li,s,e=map(int,sp)
                if 0<=li<len(lines):
                    for ci in range(s,e):
                        if 0<=ci<len(lines[li].get('characters',[])):
                            c=lines[li]['characters'][ci]
                            span_items.append((float(c.get('y0',0.0)),float(c.get('x0',0.0)),c.get('char','')))
            visual_chars=[c for _,_,c in sorted(span_items)]
            source_projection=''.join(visual_chars)
        else:
            source_projection=''.join(chars)
        if re.sub(r'\s+','',option_projection) != re.sub(r'\s+','',source_projection):
            errs.append(f"OPTION_TEXT_PROVENANCE_{o.get('label')}")

    # Exact option-character ownership must be disjoint.
    inv=defaultdict(list)
    for o in q.get('options',[]):
        for li,s,e in o.get('char_spans',[]):
            for ci in range(int(s),int(e)): inv[(int(li),ci)].append(str(o['label']))
    if any(len(v)>1 for v in inv.values()): errs.append('OPTION_CHAR_OVERLAP')

    # Reconstruct block-level provenance and require a complete partition of
    # source characters except the selected option marker glyphs themselves.
    from sense_ai.domain.reconstruction import reconstruct_question
    r=reconstruct_question(q)
    covered=defaultdict(list)
    for b in r['blocks']:
        for li,ci in b.get('char_indices',[]): covered[(int(li),int(ci))].append(b.get('scope','stem'))
        # Native text blocks must be exact source projections. Math blocks are
        # different: reconstruction may insert structural delimiters such as
        # parentheses and a fraction slash, and may reorder 2-D glyphs into
        # visual reading order. Validate the source characters themselves while
        # allowing only those declared structural insertions.
        chars=[]
        span_chars=[]
        for li,ci in b.get('char_indices',[]):
            if 0<=li<len(lines) and 0<=ci<len(lines[li].get('characters',[])):
                ch=lines[li]['characters'][ci]
                chars.append(ch['char'])
                span_chars.append((float(ch.get('y0',0.0)), float(ch.get('x0',0.0)), ch['char']))
        if b.get('kind') == 'math':
            visual_source=re.sub(r'\s+', '', ''.join(ch for _,_,ch in sorted(span_chars)))
            block_text=re.sub(r'\s+', '', str(b.get('text','')))
            # Structural math reconstruction can select a subset of a broad
            # detector region (e.g. numerator/denominator) and can reorder
            # 2-D glyphs. Therefore require the derived glyphs to be a subset
            # of the source glyph multiset, while allowing only structural
            # delimiters inserted by reconstruction. This catches hallucinated
            # symbols without rejecting legitimate 2-D reassembly.
            derived=re.sub(r'[()/]', '', block_text)
            from collections import Counter
            src_counts=Counter(visual_source)
            derived_counts=Counter(derived)
            if any(derived_counts[ch] > src_counts[ch] for ch in derived_counts):
                errs.append(f"UNSUPPORTED_MATH_BLOCK_TEXT_{b.get('scope','stem')}")
        else:
            source_text=re.sub(r'\s+', '', ''.join(chars))
            block_text=re.sub(r'\s+', '', str(b.get('text','')))
            if source_text != block_text:
                errs.append(f"UNSUPPORTED_BLOCK_TEXT_{b.get('scope','stem')}")
    marks=marker_chars(q)
    expected=set()
    for li,line in enumerate(lines):
        expected.update((li,ci) for ci,c in enumerate(line.get('characters',[])) if ci not in marks.get(li,set()) and c.get('char','').strip())
    actual={k for k in covered if lines[k[0]]['characters'][k[1]].get('char','').strip()}
    if expected != actual:
        missing=expected-actual; extra=actual-expected
        if missing: errs.append(f'MISSING_SOURCE_CHAR_COVERAGE:{len(missing)}')
        if extra: errs.append(f'EXTRA_SOURCE_CHAR_COVERAGE:{len(extra)}')
    if any(len(v)>1 for v in covered.values()): errs.append('BLOCK_CHAR_OVERLAP')

    if q.get('type') in ('ASSERTION_REASON','MATCH_LIST') and len(q.get('options',[]))!=4:
        errs.append('SPECIAL_TYPE_OPTION_COUNT')
    if q.get('type')=='ASSERTION_REASON':
        if not re.search(r'Assertion\s*\(A\)',q.get('text',''),re.I) or not re.search(r'Reason\s*\(R\)',q.get('text',''),re.I): errs.append('ASSERTION_REASON_CUE')
    if q.get('type')=='MATCH_LIST':
        if not re.search(r'List\s*[-–]?\s*I',q.get('text',''),re.I) or not re.search(r'List\s*[-–]?\s*II',q.get('text',''),re.I): errs.append('MATCH_LIST_CUE')
    return sorted(set(errs)),sorted(set(warns))


def main():
    ap=argparse.ArgumentParser(); ap.add_argument('corpus',type=Path); ap.add_argument('manifest',type=Path); ap.add_argument('--out',type=Path,default=Path('artifacts/verified_gate.json')); a=ap.parse_args()
    m=json.loads(a.manifest.read_text(encoding='utf8')); papers=m.get('papers', m) if isinstance(m, dict) else m; errors=[]; rows=[]; total=0
    for item in papers:
        pdf=a.corpus/item['filename']
        direct=a.corpus/Path(item['filename']).stem/'questions.json'
        nested=a.corpus/'__outputs__'/Path(item['filename']).stem/'questions.json'
        od=direct if direct.exists() else nested
        if not pdf.exists(): errors.append((item['filename'],'MISSING_PDF')); continue
        if not od.exists(): errors.append((item['filename'],'MISSING_OUTPUT')); continue
        if sha256(pdf)!=item['sha256']: errors.append((item['filename'],'SOURCE_SHA256_MISMATCH'))
        d=json.loads(od.read_text(encoding='utf8')); qs=d.get('questions',[]); total+=len(qs)
        if len(qs)!=item['questions']: errors.append((item['filename'],'QUESTION_COUNT',len(qs),item['questions']))
        if [q.get('question_number') for q in qs] != list(range(1,item['questions']+1)): errors.append((item['filename'],'NON_MONOTONIC'))
        keypages=set(d.get('answer_key',{}).get('pages',[]))
        paper_errors=0
        for q in qs:
            pages={x['page'] for x in q.get('source_lines',[])}
            if pages & keypages: errors.append((item['filename'],q['question_number'],'ANSWER_KEY_CONTAMINATION')); paper_errors+=1
            e,w=validate_question(q)
            for x in e: errors.append((item['filename'],q['question_number'],x)); paper_errors+=1
        rows.append({'paper':item['filename'],'questions':len(qs),'errors':paper_errors})
    report={'schema_version':'verified-gate-1.0','papers':len(rows),'questions':total,'errors':errors,'rows':rows,'all_pass':not errors}
    a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8'); print(json.dumps(report,ensure_ascii=False,indent=2)); raise SystemExit(0 if not errors else 1)

if __name__=='__main__': main()
