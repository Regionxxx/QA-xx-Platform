import copy, json, httpx
base='http://127.0.0.1:8010/api/v1'; c=httpx.Client(timeout=90)
t=c.post(base+'/auth/login', json={'username':'qa_lead','password':'password123'}).json()['data']['access_token']; h={'Authorization':'Bearer '+t}
P=base+'/projects/1'
w=c.get(P+'/v3-workspace', headers=h).json()['data']['payload']
c4=next(x for x in w['cases'] if x['id']=='case-004'); c10=next(x for x in w['cases'] if x['id']=='case-010')
orch=copy.deepcopy(c4['orchestration'])
for n in orch['nodes']:
    if n['alias']=='queryOrder':
        n['overrides']={**(n.get('overrides') or {}), 'assertions':[{'type':'status_code','operator':'eq','expected':200},{'type':'jsonpath','expr':'$.data.status','operator':'eq','expected':'CANCELLED','label':'故意写错：实际应为 PAID'}]}
        n['retry_count']=0
c10['orchestration']=orch
r=c.put(P+'/v3-workspace', headers=h, json={'payload':w}); print('put fixed graph', r.status_code)
assert r.status_code==200, r.text
env_id=c.get(P+'/environments', headers=h).json()['data'][0]['id']
def run(cap):
    r=c.post(P+'/v3/cases/case-010/run', headers=h, json={'env_id':env_id,'mode':'batch','first_row_trial':True,'capture_logs':cap})
    print('run cap', cap, r.status_code)
    if r.status_code!=200: print(r.text[:800]); return None
    return r.json()['data']['run']
run2=run(True)
if run2:
    fa=run2.get('failure_analysis') or {}
    print(' status', run2['status'], 'failed_rows', run2['failed_rows'], 'logs', len(run2.get('execution_logs') or []), 'overall', (fa.get('overall') or {}).get('category'))
    print(' failures', [(f.get('alias'), f.get('category'), f.get('title')) for f in fa.get('failures') or []])
    print(' reason', (fa.get('failures') or [{}])[0].get('reason','')[:160])
    print(' meta', {k:(run2.get('run_meta') or {}).get(k) for k in ('trace_id','actor_name','capture_logs')})
    run3=run(False)
    if run3:
        print(' cap-off logs', len(run3.get('execution_logs') or []), 'meta.capture', (run3.get('run_meta') or {}).get('capture_logs'), 'analysis', (run3.get('failure_analysis') or {}).get('overall',{}).get('category'))
# AI demo proposal etc
w_before=c.get(P+'/v3-workspace', headers=h).json()['data']['payload']
r=c.post(P+'/v3/ai-mcp/demo-proposal', headers=h, json={'requirement':'基于会员订阅全链路，生成一条新的支付回查用例，保留原用例不动','base_case_id':'case-004'})
print('demo proposal', r.status_code)
if r.status_code==200:
    d=r.json()['data']; prop=d.get('proposal') or d; pidp=prop['id']; print(' proposal', pidp, prop.get('status'), prop.get('title'))
    w_mid=c.get(P+'/v3-workspace', headers=h).json()['data']['payload']; print(' unchanged before approve', len(w_mid['cases'])==len(w_before['cases']))
    ap=c.post(P+f'/v3/ai-mcp/proposals/{pidp}/approve', headers=h, json={'note':'probe'}); print('approve', ap.status_code)
    if ap.status_code==200:
        apd=ap.json()['data']; newc=apd.get('case') or (apd.get('proposal') or {}).get('proposed_case'); newid=newc['id'] if newc else None; print(' new case', newid)
        w_after=c.get(P+'/v3-workspace', headers=h).json()['data']['payload']; print(' cases after', len(w_after['cases']), 'interfaces same', w_after['interfaces']==w_before['interfaces'])
        ap2=c.post(P+f'/v3/ai-mcp/proposals/{pidp}/approve', headers=h, json={}); print(' re-approve', ap2.status_code)
    else: print(ap.text[:600])
else: print(r.text[:600])
r=c.post(P+'/v3/ai-mcp/demo-proposal', headers=h, json={'requirement':'待驳回模拟','base_case_id':'case-004'}); print('demo2', r.status_code)
if r.status_code==200:
    p2=r.json()['data']; p2=p2.get('proposal') or p2; rj=c.post(P+f"/v3/ai-mcp/proposals/{p2['id']}/reject", headers=h, json={'reason':'probe reject'}); print('reject', rj.status_code, (rj.json().get('data',{}).get('proposal') or rj.json().get('data',{})).get('status'))
c.post(P+'/v3-workspace/reset-demo', headers=h)
print('PROBE DONE')