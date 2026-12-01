"""Candidate-only ownership contracts. No browser imports or GUI actions.
A message or exception class alone is NOT a stop certificate.
"""
import sys
import weakref

class ScenarioStop(ValueError):
    __slots__=('__weakref__',)
class CleanupError(RuntimeError):
    def __init__(self,errors):
        self.errors=list(errors)
        super().__init__('resource cleanup failed: '+'; '.join(self.errors))
_owners=weakref.WeakKeyDictionary()
def _record(owner):return _owners.setdefault(owner,{'stops':[], 'save_returns':[]})
def issue_stop(owner,reason,facts,message):
    error=ScenarioStop(message)
    _record(owner)['stops'].append((weakref.ref(error),reason,dict(facts)))
    return error

def confirm_stop(owner,error):
    # exact issued object + owner record; NOT type name, message, id, or traceback.
    for issued,reason,facts in _record(owner)['stops']:
        if issued() is error:return reason,dict(facts)
    return None

def record_save_return(owner,result):
    _record(owner)['save_returns'].append((result,dict(result)))
    return result

def verify_saved(owner,result,expected,message='postcondition failed',*,topic_id=None):
    # A good-looking dictionary alone is not an actual save return, either.
    owned=next((snapshot for returned,snapshot in reversed(_record(owner)['save_returns']) if returned is result),None)
    if owned is None or owned!=result:raise ValueError('save result lacks returned-result ownership')
    if topic_id is not None and result.get('topic_id')!=topic_id:raise ValueError('save result target changed')
    if result.get('draft')==expected and result.get('saved')==expected and expected:return
    raise issue_stop(owner,'save_not_persisted',{'save_returned':True,'returned_observation':owned,'expected_text':expected},message)

def preserve_cleanup(primary,cleanup):
    messages=list(getattr(primary,'cleanup_errors',[]))+list(getattr(cleanup,'errors',[str(cleanup)]))
    primary.cleanup_errors=messages
    primary.add_note('cleanup errors: '+'; '.join(messages))
