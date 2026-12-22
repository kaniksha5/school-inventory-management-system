from app.forecasting import scores

def test_scores():
    assert scores([10,20],[8,24]) == {"mae":3.0,"wape":0.2}

def test_zero_denominator():
    assert scores([0,0],[2,1]) == {"mae":1.5,"wape":None}

