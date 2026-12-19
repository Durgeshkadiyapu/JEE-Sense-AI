from sense_ai.domain.reconstruction import reconstruct_question

def test_reconstruction_keeps_math_separate():
 q={'question_number':2,'source_lines':[{'page':1,'x0':0,'y0':0,'x1':100,'y1':10,'text':'Q2. x =','characters':[{'char':'Q','x0':0,'y0':0,'x1':5,'y1':10},{'char':'2','x0':5,'y0':0,'x1':10,'y1':10},{'char':'.','x0':10,'y0':0,'x1':12,'y1':10},{'char':'x','x0':20,'y0':0,'x1':25,'y1':10},{'char':'=','x0':26,'y0':0,'x1':32,'y1':10}]}], 'formula_regions':[{'bbox':[20,0,32,10]}]}
 r=reconstruct_question(q)
 assert any(b['kind']=='math' for b in r['blocks'])
 assert any('Q2.' in b['text'] for b in r['blocks'] if b['kind']=='text')



def test_standalone_option_marker_never_enters_fraction_math():
    q = {
        'question_number': 4,
        'source_lines': [
            {'page': 1, 'x0': 0, 'y0': 0, 'x1': 40, 'y1': 10, 'text': '(4) v',
             'characters': [
                 {'char':'(', 'x0':0,'y0':0,'x1':3,'y1':10},
                 {'char':'4', 'x0':3,'y0':0,'x1':6,'y1':10},
                 {'char':')', 'x0':6,'y0':0,'x1':9,'y1':10},
                 {'char':' ', 'x0':9,'y0':0,'x1':10,'y1':10},
                 {'char':'v', 'x0':11,'y0':0,'x1':16,'y1':10},
             ]},
            {'page': 1, 'x0': 0, 'y0': 20, 'x1': 20, 'y1': 30, 'text': '2',
             'characters': [{'char':'2', 'x0':11,'y0':20,'x1':16,'y1':30}]},
        ],
        'options': [{'label':'4','text':'v 2','char_spans':[[0,0,5],[1,0,1]]}],
        'formula_regions': [{
            'page': 1, 'bbox':[0,0,20,30],
            'source':'native_character_geometry+pdf_fraction_bar',
            'normalized_hint':'(v)/(2)',
        }],
    }
    blocks = reconstruct_question(q)['option_blocks']['4']
    math = [b for b in blocks if b['kind'] == 'math']
    assert math
    assert math[0]['text'] == '(v)/(2)'
    assert '4' not in math[0]['text']
