"""W7：真实本机 HTTP 练习；会话、权限、空数据与临时错误分开处理。"""
import argparse
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import threading
import time
import urllib.error
import urllib.request

class Handler(BaseHTTPRequestHandler):
    attempts={}
    def log_message(self,*args): pass
    def do_GET(self):
        case=self.path.lstrip('/');self.attempts[case]=self.attempts.get(case,0)+1
        code=200
        if self.headers.get('Cookie')!='session=course-local': code=401
        elif case=='denied': code=403
        elif case=='retry' and self.attempts[case]==1: code=429
        body=json.dumps([] if case=='empty' else [{'work_id':'P001','plays':1800}]).encode()
        if case=='malformed': body=b'not json'
        self.send_response(code);self.send_header('Content-Type','application/json')
        if code==429:self.send_header('Retry-After','0')
        self.end_headers();self.wfile.write(body)

def fetch(url,session='course-local',attempts=2):
    for number in range(1,attempts+1):
        req=urllib.request.Request(url,headers={'Cookie':f'session={session}'})
        try:
            with urllib.request.urlopen(req,timeout=3) as response: rows=json.load(response)
            if not isinstance(rows,list):raise ValueError('expected list')
            return {'status':'ok','rows':rows,'attempts':number}
        except urllib.error.HTTPError as error:
            code=error.code;error.close()
            if code in {401,403}: raise ValueError(f'access stopped: HTTP {code}; no retry') from None
            if code not in {429,500,502,503,504} or number==attempts: raise ValueError(f'HTTP {code}; retries exhausted') from None
            time.sleep(.05)
    raise ValueError('no result')

def run_case(case):
    Handler.attempts={}
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:return fetch(f'http://127.0.0.1:{server.server_port}/{case}',session='expired' if case=='expired' else 'course-local')
        finally:server.shutdown();thread.join()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--case',choices=['normal','empty','expired','denied','retry','malformed'],default='normal');a=p.parse_args()
    try:print(json.dumps(run_case(a.case),ensure_ascii=False))
    except Exception as e:p.exit(1,f'[停] {e}\n')
