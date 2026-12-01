"""W4：坐标练习，限定本课程容器与唯一课程窗口，操作后检查本地回执。"""
import argparse
import json
from pathlib import Path
import subprocess
import time
import pyautogui

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--x',type=int,required=True);parser.add_argument('--y',type=int,required=True)
parser.add_argument('--button-x',type=int,required=True);parser.add_argument('--button-y',type=int,required=True)
parser.add_argument('--text',default='T-P001');parser.add_argument('--receipt',type=Path,required=True)
args=parser.parse_args()
try:
    if not Path('/.dockerenv').exists(): raise ValueError('run only in classroom container')
    if args.receipt.exists(): raise ValueError('receipt already exists; use fresh exercise')
    found=subprocess.run(['xdotool','search','--onlyvisible','--name','^CUA IP Native Lab$'],capture_output=True,text=True,check=True).stdout.split()
    if len(found)!=1: raise ValueError('expected exactly one classroom window')
    print('3 秒后检查活动窗口，请切回 CUA IP Native Lab。',flush=True)
    time.sleep(3)
    active=subprocess.run(['xdotool','getactivewindow'],capture_output=True,text=True,check=True).stdout.strip()
    if active!=found[0]: raise ValueError('classroom window is not active')
    # 窗口边界校验仅限制误点范围，不保证坐标一定命中目标。
    geometry=subprocess.run(['xdotool','getwindowgeometry','--shell',found[0]],capture_output=True,text=True,check=True).stdout
    values=dict(line.split('=',1) for line in geometry.splitlines() if '=' in line)
    x0,y0,w,h=[int(values[k]) for k in ['X','Y','WIDTH','HEIGHT']]
    for x,y in [(args.x,args.y),(args.button_x,args.button_y)]:
        if not (x0<=x<x0+w and y0<=y<y0+h): raise ValueError('coordinate outside classroom window')
    pyautogui.FAILSAFE=True
    pyautogui.PAUSE=.2
    pyautogui.click(args.x,args.y);pyautogui.write(args.text,interval=.08)
    pyautogui.click(args.button_x,args.button_y)
    time.sleep(.4)
    if not args.receipt.exists(): raise ValueError('no receipt: click did not complete task')
    value=json.loads(args.receipt.read_text())
    if value['status']!='verified' or value['actual']!=args.text: raise ValueError('wrong target value')
    print(json.dumps({'via':'coordinates','status':'verified','actual':value['actual']}))
except pyautogui.FailSafeException: parser.exit(2,'[停] 用户急停，不重试\n')
except Exception as error: parser.exit(1,f'[停] {error}\n')
