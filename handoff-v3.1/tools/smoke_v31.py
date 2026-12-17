import copy, json, httpx
base = 'http://127.0.0.1:8000/api/v1'
c = httpx.Client(timeout=90)
login = c.post(base + '/auth/login', json={'username': 'qa_lead', 'password': 'password123'})
assert login.status_code == 200, login.text
tok = login.json()['data']['access_token']
h = {'Authorization': 'Bearer ' + tok}
pid = 1
P = f'{base}/projects/{pid}'

def ws():
    r = c.get(P + '/v3-workspace', headers=h); assert r.status_code == 200, r.text
    return r.json()['data']['payload']

def reset():
    r = c.post(P + '/v3-workspace/reset-demo', headers=h); assert r.status_code == 200, r.text

reset()
w0 = ws(); before_interfaces = copy.deepcopy(w0['interfaces']); before_cases = copy.deepcopy(w0['cases'])
print('cases', len(w0['cases']), 'interfaces', len(w0['interfaces']), 'modules', len(w0['modules']))
assert len(w0['cases']) == 10 and len(w0['interfaces']) == 8 and len(w0['modules']) == 10
c10 = next(x for x in w0['cases'] if x['id'] == 'case-010')
q = next(n for n in c10['orchestration']['nodes'] if n['alias'] == 'queryOrder')
print('case-010 queryOrder assertions:', q['overrides'].get('assertions'))
rep = c.get(P + '/v3/report', headers=h).json()['data']
print('report initial:', rep['metrics']['total'], rep['metrics']['completed'], rep['metrics']['incomplete'])
assert rep['metrics']['total'] == 10 and rep['metrics']['completed'] == 3 and rep['metrics']['incomplete'] == 7

# adapters
ad = c.get(P + '/v3/adapters', headers=h)
print('adapters', ad.status_code)
assert ad.status_code == 200, ad.text
ad_data = ad.json()['data']
print(' components:', [x['key'] for x in ad_data['components']])
print(' adapters:', [(x['key'], x['status']) for x in ad_data['adapters']])
assert {x['key'] for x in ad_data['components']} >= {'log_capture', 'db_readonly', 'evidence_defect', 'ai_mcp'}
assert next(x for x in ad_data['adapters'] if x['key'] == 'jmeter')['status'] == 'reserved'

# manifest
mf = c.get(P + '/v3/ai-mcp/manifest', headers=h)
print('manifest', mf.status_code)
assert mf.status_code == 200, mf.text
mfd = mf.json()['data']
tool_names = [t['name'] for t in mfd['tools']]
print(' tools:', tool_names)
assert 'v3_create_case_proposal' in tool_names
assert not any(('apply' in n or 'delete' in n or 'approve' in n) for n in tool_names)
assert mfd['safety']['allow_delete'] is False and mfd['safety']['human_approval_required'] is True

# run case-001 (pass, logs)
env_id = c.get(P + '/environments', headers=h).json()['data'][0]['id']
r1 = c.post(P + '/v3/cases/case-001/run', headers=h, json={'env_id': env_id, 'mode': 'batch', 'first_row_trial': True, 'capture_logs': True})
assert r1.status_code == 200, r1.text
run1 = r1.json()['data']['run']
print('case-001 run:', run1['status'], run1['passed_rows'], '/', run1['total_rows'], 'logs', len(run1.get('execution_logs') or []))
assert run1['status'] == 'passed' and run1['passed_rows'] == 2
assert len(run1.get('execution_logs') or []) > 20
meta1 = run1.get('run_meta') or {}
print(' run_meta:', {k: meta1.get(k) for k in ('trace_id', 'actor_name', 'env_name', 'capture_logs')})
assert meta1.get('actor_name') == 'qa_lead' and meta1.get('trace_id') and meta1.get('capture_logs') is True
assert (run1.get('failure_analysis') or {}).get('overall') is None
logs1 = run1.get('execution_logs') or []
phases = sorted(set(l.get('phase') for l in logs1))
levels = sorted(set(l.get('level') for l in logs1))
print(' phases:', phases[:20], 'levels:', levels)
assert 'run' in phases and 'node' in phases and 'response' in phases
raw_logs = json.dumps(logs1, ensure_ascii=False)
assert 'Bearer ' not in raw_logs or '******' in raw_logs

# run case-010 (fail, triage, logs)
r2 = c.post(P + '/v3/cases/case-010/run', headers=h, json={'env_id': env_id, 'mode': 'batch', 'first_row_trial': True, 'capture_logs': True})
assert r2.status_code == 200, r2.text
run2 = r2.json()['data']['run']
fa = run2.get('failure_analysis') or {}
print('case-010 run:', run2['status'], 'failed_rows', run2['failed_rows'], 'logs', len(run2.get('execution_logs') or []), 'analysis', (fa.get('overall') or {}).get('category'))
assert run2['status'] == 'failed'
assert (fa.get('overall') or {}).get('category') == 'functional_bug', fa
assert fa.get('failures') and fa['failures'][0]['alias'] == 'queryOrder', fa.get('failures')
assert len(run2.get('execution_logs') or []) > 20
trace2 = (run2.get('run_meta') or {}).get('trace_id')
assert trace2 and any(trace2 in (l.get('message') or '') for l in run2.get('execution_logs') or []), 'trace id should appear in run logs'
print(' failure reason:', fa['failures'][0].get('reason', '')[:140])

# run case-010 with capture_logs=false
r3 = c.post(P + '/v3/cases/case-010/run', headers=h, json={'env_id': env_id, 'mode': 'batch', 'first_row_trial': True, 'capture_logs': False})
assert r3.status_code == 200, r3.text
run3 = r3.json()['data']['run']
print('capture off logs:', len(run3.get('execution_logs') or []), 'meta', (run3.get('run_meta') or {}).get('capture_logs'))
assert not (run3.get('execution_logs') or [])
assert (run3.get('run_meta') or {}).get('capture_logs') is False
assert (run3.get('failure_analysis') or {}).get('overall', {}).get('category') == 'functional_bug'

# get run detail includes logs/analysis
rid = run2['id']
rg = c.get(P + f'/v3/runs/{rid}', headers=h).json()['data']['run']
assert rg.get('execution_logs') and rg.get('failure_analysis') and rg.get('run_meta')
print('get run detail ok logs', len(rg['execution_logs']))

# AI demo proposal -> approve -> append only
w_before = ws()
r = c.post(P + '/v3/ai-mcp/demo-proposal', headers=h, json={'requirement': '基于会员订阅全链路，生成一条新的支付回查用例，保留原用例不动', 'base_case_id': 'case-004'})
print('demo proposal', r.status_code)
assert r.status_code == 200, r.text
prop = r.json()['data'].get('proposal') or r.json()['data']
pid_prop = prop['id']
print(' proposal:', prop['id'], prop['status'], prop['source'], 'title', prop['title'])
assert prop['status'] == 'pending'
w_mid = ws(); assert len(w_mid['cases']) == len(w_before['cases']); assert w_mid['cases'] == w_before['cases']
ap = c.post(P + f'/v3/ai-mcp/proposals/{pid_prop}/approve', headers=h, json={'note': 'looks good'})
print(' approve', ap.status_code)
assert ap.status_code == 200, ap.text
apd = ap.json()['data']; new_case = apd.get('case') or apd.get('proposal', {}).get('proposed_case')
new_id = new_case['id'] if new_case else apd['proposal']['applied_case_id']
w_after = ws()
assert len(w_after['cases']) == len(w_before['cases']) + 1
assert w_after['interfaces'] == w_before['interfaces'], 'interfaces must not change'
existing_after = [x for x in w_after['cases'] if x['id'] != new_id]
assert existing_after == w_before['cases'], 'existing cases must not change'
print(' applied new case:', new_id, 'total cases', len(w_after['cases']))
ap2 = c.post(P + f'/v3/ai-mcp/proposals/{pid_prop}/approve', headers=h, json={})
print(' re-approve:', ap2.status_code)
assert ap2.status_code == 409

# invalid proposal (unknown interface) rejected
bad_case = copy.deepcopy(w_before['cases'][0])
bad_case['id'] = 'case-ai-bad'
bad_case['title'] = 'bad proposal'
bad_case['orchestration']['nodes'][0]['interface_id'] = 'if-does-not-exist'
bad = c.post(P + '/v3/ai-mcp/proposals', headers=h, json={'title': 'bad', 'requirement': 'bad', 'proposed_case': bad_case, 'risk_notes': ''})
print(' invalid proposal:', bad.status_code)
assert bad.status_code == 400, bad.text

# reject proposal
r = c.post(P + '/v3/ai-mcp/demo-proposal', headers=h, json={'requirement': '待驳回演示', 'base_case_id': 'case-004'})
prop2 = r.json()['data'].get('proposal') or r.json()['data']
rj = c.post(P + f"/v3/ai-mcp/proposals/{prop2['id']}/reject", headers=h, json={'reason': 'not needed'})
print(' reject:', rj.status_code)
assert rj.status_code == 200, rj.text
assert (rj.json()['data'].get('proposal') or rj.json()['data'])['status'] == 'rejected'

# cleanup
reset()
w_final = ws(); rep_final = c.get(P + '/v3/report', headers=h).json()['data']
print('FINAL clean:', len(w_final['cases']), 'cases; report', rep_final['metrics']['total'], rep_final['metrics']['completed'], rep_final['metrics']['incomplete'])
assert len(w_final['cases']) == 10 and rep_final['metrics']['incomplete'] == 7
print('SMOKE V3.1 OK')