"""W6：无规划器的固定浏览器流程，与 W10 Agent 共用执行器。"""
import argparse
from pathlib import Path
from browser import LabBrowser
from project import read,write
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workdir',type=Path,required=True);p.add_argument('--scenario',default='normal',choices=['normal','duplicate','disabled','false-success']);a=p.parse_args()
lab=None
try:
    item=read(a.workdir/'item.json');lab=LabBrowser(item,a.scenario,a.workdir/'private/fixed')
    before=lab.observe();text='待审草稿：'+item['title'];via=lab.fill(text);after=lab.save()
    if after['topic_id']!=item['topic_id'] or after['saved']!=text:raise ValueError('postcondition failed')
    write(a.workdir/'web-result.json',{'status':'verified','via':via,'topic_id':item['topic_id'],'published':False})
    print('[ok] read → fill → save local → verify')
except Exception as e:
    write(a.workdir/'web-result.json',{'status':'failed','error_type':type(e).__name__,'published':False})
    p.exit(1,f'[停] {e}\n')
finally:
    if lab:lab.close()
