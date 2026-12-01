"""在同一 dbus-run-session 中测试原生桌面，坐标由测试夹具读取，不代表课程定位策略。"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import pyatspi

ROOT=Path(__file__).resolve().parent
PY='/config/cua-venv/bin/python'

def windows():
    return [child for app in pyatspi.Registry.getDesktop(0) for child in app if child.name=='CUA IP Native Lab']
def walk(node):
    yield node
    for child in node:
        if child is not None:yield from walk(child)

with tempfile.TemporaryDirectory(prefix='desktop-course-') as tmp:
    cases=[]
    for case in ['coordinates','elements-moved','disabled','duplicate','wrong-coordinate']:
        receipt=Path(tmp)/(case+'.json')
        extra=['--'+case] if case in {'disabled','duplicate'} else []
        process=subprocess.Popen(['/usr/bin/python3',str(ROOT/'desktop_lab.py'),'--output',str(receipt),*extra],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            for _ in range(50):
                if windows():break
                time.sleep(.1)
            assert len(windows())==1,'no unique native window'
            time.sleep(.3)
            if case in {'coordinates','wrong-coordinate'}:
                nodes=list(walk(windows()[0]));entry=next(n for n in nodes if n.name=='Draft task ID');button=next(n for n in nodes if n.name=='Verify local record')
                er=entry.queryComponent().getExtents(pyatspi.DESKTOP_COORDS);br=button.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
                x,y=er.x+20,er.y+er.height//2
                if case=='wrong-coordinate':x,y=br.x+30,br.y+br.height//2
                subprocess.run(['xdotool','mousemove','750','450'],check=True)
                cmd=[PY,str(ROOT/'desktop_coordinates.py'),'--x',str(x),'--y',str(y),'--button-x',str(br.x+30),'--button-y',str(br.y+br.height//2),'--receipt',str(receipt)]
            else:
                if case=='elements-moved':
                    window_id=subprocess.check_output(['xdotool','search','--onlyvisible','--name','^CUA IP Native Lab$'],text=True).strip()
                    subprocess.run(['xdotool','windowmove',window_id,'280','180'],check=True)
                cmd=['/usr/bin/python3',str(ROOT/'desktop_probe.py')]
            result=subprocess.run(cmd,capture_output=True,text=True,timeout=15)
            expected=0 if case in {'coordinates','elements-moved'} else 1
            assert result.returncode==expected,(case,result.stdout,result.stderr)
            if expected==0:assert json.loads(receipt.read_text())['status']=='verified'
            else:assert not receipt.exists() or json.loads(receipt.read_text())['status']!='verified'
            cases.append({'case':case,'passed':True,'exit_code':result.returncode,'result':result.stdout.strip() or result.stderr.strip()})
        finally:
            process.terminate();process.communicate(timeout=5)
            time.sleep(.2)
    print(json.dumps(cases,ensure_ascii=False,indent=2))
