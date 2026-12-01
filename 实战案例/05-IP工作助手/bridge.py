"""W8：将真实桌面回执交给浏览器本地表单；固定流程，不调用模型。"""
import argparse
from pathlib import Path
from browser import LabBrowser
from project import read,write,workflow,event

p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workdir',type=Path,required=True);p.add_argument('--desktop',type=Path,required=True)
a=p.parse_args()
try:
    write(a.workdir/'bridge-result.json',{'status':'running','published':False})
    item=read(a.workdir/'item.json');receipt=read(a.desktop)
    run=read(a.workdir/'run.json')
    if receipt.get('run_id')!=run['run_id']:raise ValueError('desktop receipt belongs to another run')
    if receipt.get('status')!='verified' or receipt.get('actual')!=item['topic_id'] or receipt.get('expected')!=item['topic_id']:
        raise ValueError('desktop receipt belongs to wrong task or is not verified')
    workflow(a.workdir)
    package=read(a.workdir/'package.json');lab=LabBrowser(item,evidence=a.workdir/'private/bridge')
    try:
        lab.fill(package['text']);result=lab.save()
        if result['saved']!=package['text']: raise ValueError('browser readback failed')
        write(a.workdir/'bridge-result.json',{'status':'verified','run_id':run['run_id'],'topic_id':item['topic_id'],'desktop_source':receipt.get('source','input_lab'),'browser_saved':True,'published':False})
        event(a.workdir,'bridge',verified=True)
        print('[ok] desktop → local browser → readback')
    finally: lab.close()
except Exception as error:
    if a.workdir.is_dir():
        write(a.workdir/'bridge-result.json',{'status':'failed','published':False,'error':str(error)})
    p.exit(1,f'[停] {error}\n')
