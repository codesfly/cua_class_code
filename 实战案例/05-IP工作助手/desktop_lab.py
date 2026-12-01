"""W4/W5 原生 GTK 台账练习，仅在隔离 Linux 容器运行。"""
import argparse
import json
from pathlib import Path
import sys
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, GLib

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--topic-id',default='T-P001')
parser.add_argument('--run-id',default='unbound')
parser.add_argument('--disabled',action='store_true')
parser.add_argument('--duplicate',action='store_true')
args=parser.parse_args()
if not Path('/.dockerenv').exists(): parser.exit(1,'[停] 仅在课程容器运行\n')
if args.output.exists(): parser.exit(1,'[停] 使用新的证据路径\n')
window=Gtk.Window(title='CUA IP Native Lab');window.set_default_size(620,260);window.move(100,100)
box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=14);box.set_border_width(24);window.add(box)
box.pack_start(Gtk.Label(label='Topic: '+args.topic_id),False,False,0)
entry=Gtk.Entry();entry.get_accessible().set_name('Draft task ID');entry.set_sensitive(not args.disabled);box.pack_start(entry,False,False,0)
if args.duplicate:
    duplicate=Gtk.Entry();duplicate.get_accessible().set_name('Draft task ID');box.pack_start(duplicate,False,False,0)
status=Gtk.Label(label='waiting');status.get_accessible().set_name('Verification status');box.pack_start(status,False,False,0)
button=Gtk.Button(label='Verify local record');box.pack_start(button,False,False,0)
def save(button):
    actual=entry.get_text();ok=actual==args.topic_id
    record={'run_id':args.run_id,'expected':args.topic_id,'actual':actual,'status':'verified' if ok else 'mismatch','source':'native_gtk'}
    try:
        with args.output.open('x',encoding='utf-8') as f: json.dump(record,f,ensure_ascii=False,indent=2)
    except OSError as error: status.set_text('write failed: '+str(error));return
    status.set_text(record['status']);print(json.dumps(record),flush=True)
button.connect('clicked',save)
window.connect('destroy',Gtk.main_quit);window.show_all();entry.grab_focus()
# 学员遗忘关窗时自动结束，不自动写入通过证据。
GLib.timeout_add_seconds(300,lambda:(Gtk.main_quit(),False)[1])
Gtk.main()
