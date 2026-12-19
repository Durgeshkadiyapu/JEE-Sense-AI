from sense_ai.extraction.specialist_router import route

def test_low_risk_native():
    d=route({'question':'What is the value of x?','options':['1','2','3','4']})
    assert d.specialist=='rev26_native'
    assert not d.canonical_mutation_allowed

def test_2d_math_routes_specialist_when_disagreement():
    r={'question':'Find √(x/2)','options':['1/2','2','3','4']}
    v={'question':'Find √(x/2)','options':['1 2','2','3','4']}
    d=route(r,v)
    assert d.specialist=='v18_geometry_specialist'
    assert not d.canonical_mutation_allowed

def test_native_math_without_disagreement():
    r={'question':'What is the capital of India?','options':['Delhi','Mumbai','Chennai','Pune']}
    d=route(r,r)
    assert d.specialist=='rev26_native'
    assert not d.canonical_mutation_allowed
