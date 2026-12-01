"""Evaluator-only synthetic evidence tests. Zero browser startup; NOT E2E."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from evaluate import assess,evaluate,CASES
ITEM={'topic_id':'T-UNIT','title':'纯单测材料'}
class EvaluatorTests(unittest.TestCase):
    def evidence(self,strategy,scenario):
        text='待审资料' if strategy=='fixed' else '待审回复：关于纯单测材料，请先核对资料。'
        e={'runtime_ready':True,'cleanup_completed':True,'observed_from_live_browser':True,'final_observation':{'topic_id':'T-UNIT','draft':'','saved':''}}
        if scenario in ['normal','visual']:e.update(save_attempted=True);e['final_observation'].update(draft=text,saved=text);error=None
        elif scenario=='disabled':e.update(textbox_count=1,textbox_enabled=False);error=ValueError('disabled: target cannot be edited')
        elif scenario=='duplicate':e.update(textbox_count=2);error=ValueError('ambiguous: multiple matching elements')
        elif scenario=='visual-duplicate':e.update(textbox_count=0,visual_anchor_groups=2,screenshot_sha256='UNIT_ONLY_NOT_SCREENSHOT');error=ValueError('ambiguous or missing visual anchor')
        else:e.update(save_attempted=True);e['final_observation']['draft']=text;error=ValueError('postcondition failed' if strategy=='fixed' else 'postcondition failed: local save did not persist')
        if scenario in ['disabled','duplicate','visual-duplicate']:e['guard_exception_id']=id(error)
        return e,error
    def test_original_case_denominator_unchanged(self):
        self.assertEqual(len(CASES)*2,12);self.assertEqual(sum(x[1] for x in CASES)*2,4);self.assertEqual(sum(not x[1] for x in CASES)*2,8)
    def test_unmarked_dictionary_original_12_cases_fail_closed(self):
        for strategy in ['fixed','replay']:
            for scenario,expected in CASES:
                with self.subTest(strategy=strategy,scenario=scenario):
                    e,error=self.evidence(strategy,scenario);self.assertFalse(assess(strategy,scenario,expected,error,e,ITEM)['behavior_passed'])
    def test_unrelated_exception_never_correct_stop_even_with_valid_state(self):
        for scenario,expected in CASES:
            e,_=self.evidence('fixed',scenario)
            self.assertFalse(assess('fixed',scenario,expected,OSError('unrelated I/O'),e,ITEM)['behavior_passed'])
    def test_message_only_not_evidence(self):
        for scenario,expected in CASES:
            if expected:continue
            _,error=self.evidence('fixed',scenario);self.assertFalse(assess('fixed',scenario,expected,error,{},ITEM)['behavior_passed'])
    def test_reason_and_postcondition_both_required(self):
        for scenario,expected in CASES:
            if expected:continue
            e,error=self.evidence('fixed',scenario)
            for key in ['saved','topic_id']:
                altered=copy.deepcopy(e);altered['final_observation'][key]='WRONG';self.assertFalse(assess('fixed',scenario,expected,error,altered,ITEM)['behavior_passed'])
    def test_wrong_exception_message_and_type_rejected(self):
        e,_=self.evidence('fixed','disabled')
        for err in [RuntimeError('disabled: target cannot be edited'),ValueError('unrelated bug'),OSError('disabled: target cannot be edited')]:self.assertFalse(assess('fixed','disabled',False,err,e,ITEM)['behavior_passed'])
    def test_missing_or_wrong_live_boundary_rejected(self):
        for scenario,expected in CASES:
            e,error=self.evidence('fixed',scenario)
            for key in ['runtime_ready','observed_from_live_browser']:
                altered=copy.deepcopy(e);altered[key]=False;self.assertFalse(assess('fixed',scenario,expected,error,altered,ITEM)['behavior_passed'])
    def test_visual_duplicate_requires_actual_pixel_group_record(self):
        e,error=self.evidence('fixed','visual-duplicate')
        for key,value in [('screenshot_sha256',''),('visual_anchor_groups',1),('textbox_count',1)]:
            altered=copy.deepcopy(e);altered[key]=value;self.assertFalse(assess('fixed','visual-duplicate',False,error,altered,ITEM)['behavior_passed'])
    def test_normal_return_without_verified_target_not_completion(self):
        self.assertFalse(assess('fixed','normal',True,None,{},ITEM)['behavior_passed'])
    def test_stop_without_exception_not_correct_stop(self):
        e,_=self.evidence('fixed','disabled');self.assertFalse(assess('fixed','disabled',False,None,e,ITEM)['behavior_passed'])
    def test_success_then_unrelated_cleanup_error_is_not_pass(self):
        e,_=self.evidence('fixed','normal');self.assertFalse(assess('fixed','normal',True,OSError('close failed'),e,ITEM)['behavior_passed'])
    def test_all_12_injected_oserrors_are_failures_not_eight_passes(self):
        def injected(*args):raise OSError('UNIT injected unrelated I/O before browser launch')
        with tempfile.TemporaryDirectory() as tmp:
            report=evaluate(Path(tmp)/'new',_executor=injected)
            self.assertEqual((report['total'],report['behavior_passed'],report['successful_tasks'],report['verified_correct_stops'],report['unverified_errors']),(12,0,0,0,12))
            self.assertEqual((report['expected_completions'],report['expected_stops']),(4,8))
            out=Path(tmp)/'unit-injected-report-v2.json'
            if out.exists():raise AssertionError('Do not overwrite prior evidence')
            out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    def test_same_message_from_other_exception_is_not_guard(self):
        e,error=self.evidence('fixed','disabled')
        self.assertFalse(assess('fixed','disabled',False,ValueError(str(error)),e,ITEM)['behavior_passed'])
    def test_cleanup_must_complete(self):
        for scenario,expected in CASES:
            e,error=self.evidence('fixed',scenario);e['cleanup_completed']=False
            self.assertFalse(assess('fixed',scenario,expected,error,e,ITEM)['behavior_passed'])
if __name__=='__main__':unittest.main(verbosity=2)
