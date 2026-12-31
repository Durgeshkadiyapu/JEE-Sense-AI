"""Offline integration smoke test. No external DB or source bank required."""
def test_legacy_original_preview(monkeypatch):
    monkeypatch.setenv("JEE_ORIGINAL_525","0")
    from app.api.v1.endpoints import simulator
    monkeypatch.setattr(simulator,"sweep_accounts",lambda:None)
    from fastapi.testclient import TestClient
    from app.preview import app
    from app.api.v1.endpoints import mock
    base='/api/v1/mock/'
    with TestClient(app) as c:
     def req(method,path,**kw):
      r=c.request(method,base+path,**kw)
      assert r.status_code==200,(path,r.status_code,r.text[:130])
      return r.json()
     assert c.get('/healthz').json()['records']==270
     assert req('GET','overview')['records']==270
     assert req('GET','overview')['historical_importance']['records']==4393
     assert req('GET','library?q=water')['total']>0
     pool=mock.catalog()
     assert len({r['pixel_sha256'] for r in pool.values()})==270
     for row in pool.values():mock.checked_image(row)
     item=req('GET','library')['items'][0]
     rid=item['record_id']
     assert 'printed_answer' not in item
     assert c.get(base+'library/'+rid+'/image').headers['content-type']=='image/png'
     token=req('POST','library/'+rid+'/practice')['attempt_id']
     path='attempt/'+token
     assert c.get(base+path+'/key/'+rid).status_code==409
     assert req('POST',path+'/submit',json={rid:pool[rid]['printed_answer']})['score']==4
     assert c.get(base+path+'/key/'+rid).status_code==200
     assert c.get(base+'library',headers={'Origin':'https://other.invalid'}).status_code==403
     assert req('POST','attempts?num_questions=75')['total_questions']==75
     exam=req('POST','exams')
     token=exam['attempt_id']
     data=req('GET','attempt/'+token)
     assert len(data['questions'])==75
     assert req('POST','attempt/'+token+'/submit')['maximum']==300
     print('preview passed')
