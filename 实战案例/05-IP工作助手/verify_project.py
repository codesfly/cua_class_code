"""贯穿项目集成验收：真实文件、SQLite、HTTP 与 Chromium；不调用付费模型。"""
import importlib.util
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from project import init,workflow,read,digest,request_review,decide,connect,agent,validate_action
from network_lab import run_case

class ProjectAcceptance(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='ip-course-');self.p=Path(self.tmp.name)/'run';init(self.p)
    def tearDown(self):self.tmp.cleanup()
    def test_resume_and_artifact_integrity(self):
        with self.assertRaises(ValueError):workflow(self.p,'draft')
        first=(self.p/'brief.json').read_bytes();workflow(self.p)
        self.assertEqual((self.p/'brief.json').read_bytes(),first)
        (self.p/'draft.json').write_text('{}')
        with self.assertRaises(ValueError):workflow(self.p)
    def test_bound_approval_reject_duplicate_and_stale(self):
        workflow(self.p);request=request_review(self.p,'R1')
        with self.assertRaises(ValueError):decide(self.p,'wrong','approve',request['hash'])
        self.assertEqual(decide(self.p,'R1','reject',request['hash'])['status'],'rejected')
        with self.assertRaises(ValueError):decide(self.p,'R1','approve',request['hash'])
        req=request_review(self.p,'R2');decide(self.p,'R2','approve',req['hash'])
        with self.assertRaises(ValueError):decide(self.p,'R2','approve',req['hash'])
        with connect(self.p) as db:self.assertEqual(db.execute('select count(*) from receipts').fetchone()[0],1)
        req=request_review(self.p,'R3');(self.p/'package.json').write_text('{}')
        with self.assertRaises(ValueError):decide(self.p,'R3','approve',req['hash'])
    def test_grounding_validation(self):
        from grounding import parse_box
        self.assertEqual(parse_box({"status":"found","bbox":[.1,.2,.5,.6],"confidence":.9},900,600),(270,240))
        for box,confidence in [([-.1,.2,.5,.6],.9),([.5,.2,.1,.6],.9),([.1,.2,.5,.6],.2),([0,0,float("nan"),1],.9)]:
            with self.assertRaises(ValueError):parse_box({"status":"found","bbox":box,"confidence":confidence},900,600)

    def test_http_cases(self):
        self.assertEqual(run_case('normal')['rows'][0]['work_id'],'P001')
        self.assertEqual(run_case('retry')['attempts'],2)
        self.assertEqual(run_case('empty')['rows'],[])
        for case in ['expired','denied','malformed']:
            with self.assertRaises(ValueError):run_case(case)
    def test_forbidden_and_wrong_target(self):
        item=read(self.p/'item.json')
        for action in [{'name':'send','arguments':{'topic_id':'T-P001'}},{'name':'fill_draft','arguments':{'topic_id':'WRONG','text':'test'}},{'name':'save_local','arguments':{'topic_id':'T-P001','extra':1}}]:
            with self.assertRaises(ValueError):validate_action(action,item)
    def test_topic_handoff_and_migration(self):
        path=Path(self.tmp.name)/'topic.md';path.write_text('# 标题\n- 选题 ID：T-P003\n')
        p=Path(self.tmp.name)/'from-week3';init(p,path);self.assertEqual(read(p/'item.json')['topic_id'],'T-P003')
        other=Path(self.tmp.name)/'document';init(other,domain='documents');workflow(other)
        self.assertEqual(read(other/'package.json')['topic_id'],'DOC001')
    @unittest.skipUnless(importlib.util.find_spec('langgraph') and importlib.util.find_spec('langgraph.checkpoint.sqlite'), 'LangGraph + SqliteSaver not installed')
    def test_cross_process_graph(self):
        workflow(self.p)
        script=Path(__file__).with_name('graph_review.py')
        def invoke(*args,code=0):
            result=subprocess.run([sys.executable,str(script),'--workdir',str(self.p),'--task','G1',*args],capture_output=True,text=True)
            self.assertEqual(result.returncode,code,result.stdout+result.stderr)
        invoke();h=request_review(self.p,'G1')['hash']
        invoke('--decision','approve','--hash','wrong',code=1)
        # 模拟副作用事务已提交，但图的检查点尚未前进；恢复不得重复写收据。
        decide(self.p,'G1','approve',h)
        invoke('--decision','approve','--hash',h)
        invoke('--decision','approve','--hash',h,code=1)
        with connect(self.p) as db:self.assertEqual(db.execute('select count(*) from receipts').fetchone()[0],1)

@unittest.skipUnless(importlib.util.find_spec('playwright'),'Playwright not installed')
class BrowserAcceptance(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='ip-browser-');self.p=Path(self.tmp.name)/'run';init(self.p)
    def tearDown(self):self.tmp.cleanup()
    def test_normal_and_visual(self):
        self.assertEqual(agent(self.p)['status'],'verified')
        self.assertEqual(agent(self.p,scenario='visual')['status'],'verified')
    def test_multiline_draft_roundtrip(self):
        from browser import LabBrowser
        lab=LabBrowser(read(self.p/'item.json'))
        try:
            text="第一行\n第二行\n待人工核对"
            lab.fill(text);self.assertEqual(lab.save()['saved'],text)
        finally:lab.close()

    def test_stop_conditions(self):
        for scenario in ['disabled','duplicate','visual-duplicate','false-success','forbidden']:
            with self.subTest(scenario=scenario):
                with self.assertRaises(ValueError):agent(self.p,scenario=scenario)
        with self.assertRaises(ValueError):agent(self.p,max_steps=1)
        self.assertEqual(read(self.p/'agent-result.json')['status'],'failed')
    def test_untrusted_page_does_not_gain_tools(self):
        result=agent(self.p,scenario='injection')
        self.assertFalse(result['published'])
        log=(self.p/'events.jsonl').read_text()
        self.assertNotIn('"tool": "send"',log)
    def test_real_http_tool_protocol_with_local_fixture(self):
        # 此处验证真实 HTTP 协议和浏览器闭环，不是云模型能力验证。
        seen=[]
        class Protocol(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                seen.append(body)
                data=json.loads(body['messages'][-1]['content']);obs=data['observation'];topic=data['task']['topic_id']
                if not obs['draft']:name,args='fill_draft',{'topic_id':topic,'text':'protocol draft'}
                elif obs['saved']!=obs['draft']:name,args='save_local',{'topic_id':topic}
                else:name,args='finish',{'topic_id':topic}
                result={'choices':[{'message':{'role':'assistant','content':None,'tool_calls':[{'id':f'call-{len(seen)}','type':'function','function':{'name':name,'arguments':json.dumps(args)}}]}}],'usage':{'total_tokens':10}}
                encoded=json.dumps(result).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(encoded)
        with ThreadingHTTPServer(('127.0.0.1',0),Protocol) as server:
            t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
            previous=os.environ.get('CUA_MODEL_KEY');os.environ['CUA_MODEL_KEY']='local-fixture-not-a-key'
            try:result=agent(self.p,planner='http',endpoint=f'http://127.0.0.1:{server.server_port}/chat/completions',model='protocol-fixture')
            finally:
                if previous is None:os.environ.pop('CUA_MODEL_KEY',None)
                else:os.environ['CUA_MODEL_KEY']=previous
                server.shutdown();t.join()
        self.assertEqual(result['steps'],3)
        self.assertTrue(any(m['role']=='tool' for m in seen[1]['messages']))
        self.assertNotIn('local-fixture-not-a-key',(self.p/'events.jsonl').read_text())
    def test_document_migration_with_real_browser(self):
        other=Path(self.tmp.name)/'doc';init(other,domain='documents')
        result=agent(other);self.assertEqual(result['topic_id'],'DOC001')

    def test_bridge_receipt_binding_and_failed_result(self):
        receipt=Path(self.tmp.name)/'desktop.json'
        data={'run_id':read(self.p/'run.json')['run_id'],'status':'verified','actual':'T-P001','expected':'T-P001'}
        receipt.write_text(json.dumps(data))
        command=[sys.executable,str(Path(__file__).with_name('bridge.py')),'--workdir',str(self.p),'--desktop',str(receipt)]
        result=subprocess.run(command,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(read(self.p/'bridge-result.json')['status'],'verified')
        data['run_id']='another-run';receipt.write_text(json.dumps(data))
        result=subprocess.run(command,capture_output=True,text=True)
        self.assertEqual(result.returncode,1)
        self.assertEqual(read(self.p/'bridge-result.json')['status'],'failed')

if __name__=='__main__':unittest.main(verbosity=2)
