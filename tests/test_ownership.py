from sense_ai.domain.ownership import build_question_ownership

def test_option_overlap_owns_formula():
    q={'question_number':1,'start_page':1,'options':[{'label':'1','line_indices':[2]},{'label':'2','line_indices':[3]},{'label':'3','line_indices':[4]},{'label':'4','line_indices':[5]}], 'option_start_line_index':2,'source_lines':[
      {'x0':10,'y0':10,'x1':90,'y1':20},
      {'x0':10,'y0':30,'x1':90,'y1':40},
      {'x0':10,'y0':50,'x1':50,'y1':70}, {'x0':200,'y0':50,'x1':240,'y1':70},
      {'x0':10,'y0':90,'x1':50,'y1':110}, {'x0':200,'y0':90,'x1':240,'y1':110}],
      'visual':{'images':[]}, 'formula_regions':[{'bbox':[12,52,48,68]}]}
    r=build_question_ownership(q)
    h=next(e for e in r['evidence'] if e['kind']=='formula_region')['hypotheses'][0]
    assert h['owner']=='1' and h['scope']=='option'
