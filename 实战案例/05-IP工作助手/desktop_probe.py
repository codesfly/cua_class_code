"""W5：通过真实 AT-SPI 树定位原生 GTK 控件，检查唯一性/状态并回读。"""
import argparse
import json
import time
from pathlib import Path
import pyatspi

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--text',default='T-P001')
args=parser.parse_args()
if not Path('/.dockerenv').exists(): parser.exit(1,'[停] 仅在课程容器运行\n')

def walk(node):
    yield node
    for child in node:
        if child is not None: yield from walk(child)

try:
    windows=[]
    for app in pyatspi.Registry.getDesktop(0):
        for child in app:
            if child.name=='CUA IP Native Lab': windows.append(child)
    if len(windows)!=1: raise ValueError(f'expected one lab window, got {len(windows)}')
    nodes=list(walk(windows[0]))
    fields=[n for n in nodes if n.name=='Draft task ID']
    if len(fields)!=1: raise ValueError('ambiguous or missing input')
    entry=fields[0]
    if not entry.getState().contains(pyatspi.STATE_ENABLED): raise ValueError('disabled input')
    entry.queryEditableText().setTextContents(args.text)
    actual=entry.queryText().getText(0,-1)
    if actual!=args.text: raise ValueError('input readback mismatch')
    buttons=[n for n in nodes if n.name=='Verify local record' and n.getRole()==pyatspi.ROLE_PUSH_BUTTON]
    if len(buttons)!=1: raise ValueError('ambiguous verify button')
    buttons[0].queryAction().doAction(0)
    time.sleep(.3)
    labels=[n for n in nodes if n.name=='Verification status']
    result=labels[0].queryText().getText(0,-1) if len(labels)==1 else ''
    if result!='verified': raise ValueError('record verification failed: '+result)
    print(json.dumps({'via':'AT-SPI','actual':actual,'status':result}))
except Exception as error: parser.exit(1,f'[停] {error}\n')
