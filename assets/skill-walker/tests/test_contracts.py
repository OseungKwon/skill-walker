import argparse
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import contracts as c
import walker as w


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.asset = self.home / 'assets' / 'sample'
        (self.asset / 'candidates').mkdir(parents=True)
        (self.asset / 'references').mkdir()
        self.champ = self.asset / 'SKILL.md'
        self.champ.write_text('official icons\n' * 30)
        self.cand = self.asset / 'candidates/challenger_a.md'
        self.cand.write_text('Use official icons.')
        (self.asset / 'meta.yaml').write_text(f'name: sample\nsource_path: "{self.champ}"\nentry_file: SKILL.md\n')
        (self.asset / 'references/style.md').write_text('Preserve official icons and style.')
        self.contract = {'schema_version': 1, 'approved': True, 'approved_by': 'test reviewer', 'references': ['references/style.md'], 'requirements': [{'id':'icons', 'must':'Use official icons', 'declaration_patterns':['official icons']}]}
        self.write_contract()
        (self.asset / 'evidence').mkdir()
        (self.asset / 'evidence/render.txt').write_text('Fixture render inspected by test reviewer')
        self.summary = {'id':'challenger_a','avg_score':100,'prompt_chars':19,'avg_latency':1,'total':2,'passed':2,'errors':0,'avg_chars':100,'avg_tokens':100,'total_cost_usd':0,'cost_estimated':False,'pass_rate':100,'budget_verified':True,'budget_limits':{}}
        self.champion_summary = {**self.summary, 'id':'champion','avg_score':90,'prompt_chars':500}
        self.old_home = w.HOME_DIR
        w._configure_home(self.home)
        self.addCleanup(lambda: w._configure_home(self.old_home))

    def write_contract(self):
        (self.asset/'requirements.json').write_text(json.dumps(self.contract))

    def verified(self):
        review = {'schema_version':1,'reviewed_by':'test reviewer','snapshot':c.snapshot(self.asset,self.cand,self.champ), 'requirements':{'icons':{'status':'PASS','reason':'Fixture behavior checked','evidence':{'evidence/render.txt':c.sha256(self.asset/'evidence/render.txt')}}}}
        (self.asset/'verification').mkdir(exist_ok=True)
        (self.asset/'verification/challenger_a.json').write_text(json.dumps(review))
        return c.check_contract(self.asset,self.cand,self.champ)

    def report(self, check=None):
        check = check or self.verified()
        gate = c.promotion_gate(check,self.summary,self.champion_summary,'holdout')
        (self.home/'reports').mkdir(exist_ok=True)
        payload = {'asset':'sample','split':'holdout','promotion':'PROMOTE challenger_a','summaries':[self.champion_summary,self.summary], 'promotion_gates':{'challenger_a':gate}}
        (self.home/'reports/sample-holdout-codex-result.json').write_text(json.dumps(payload))
        return payload

    def promote(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return w.cmd_promote(argparse.Namespace(name='sample',candidate='challenger_a',apply=True,full_diff=False))

    def test_missing_or_unapproved_contract_fails_closed(self):
        (self.asset/'requirements.json').unlink()
        self.assertEqual(c.check_contract(self.asset,self.cand,self.champ)['status'],'UNVERIFIED')
        self.contract['approved'] = False
        self.write_contract()
        with self.assertRaises(c.ContractError): c.load_contract(self.asset)

    def test_invalid_contracts_are_rejected(self):
        for change in ({'requirements':[]},{'requirements':[self.contract['requirements'][0]]*2},{'requirements':[{'id':'icons','must':'x','declaration_patterns':['[']}]},{'references':['../outside.md']}):
            with self.subTest(change=change):
                original=copy.deepcopy(self.contract)
                self.contract.update(change); self.write_contract()
                with self.assertRaises(c.ContractError): c.load_contract(self.asset)
                self.contract=original

    def test_holdout_cannot_be_a_contract_reference(self):
        self.contract['references']=['evals/holdout.yaml']; self.write_contract()
        with patch.object(Path,'read_bytes',side_effect=AssertionError('must not read holdout bytes')):
            with self.assertRaises(c.ContractError): c.load_contract(self.asset)

    def test_missing_declaration_is_fail(self):
        self.cand.write_text('Use plain text boxes.')
        self.assertEqual(c.check_contract(self.asset,self.cand,self.champ)['requirements'][0]['status'],'FAIL')

    def test_matching_words_are_not_behavior_evidence(self):
        result=c.check_contract(self.asset,self.cand,self.champ)
        self.assertEqual(result['status'],'UNVERIFIED')
        self.assertFalse(c.promotion_gate(result,self.summary,self.champion_summary,'holdout')['eligible'])

    def test_complete_fresh_verified_record_passes(self):
        check=self.verified()
        self.assertEqual(check['status'],'PASS')
        self.assertTrue(c.promotion_gate(check,self.summary,self.champion_summary,'holdout')['eligible'])

    def test_partial_case_failure_blocks_even_high_average(self):
        summary={**self.summary,'avg_score':99,'passed':1}
        self.assertFalse(c.promotion_gate(self.verified(),summary,self.champion_summary,'holdout')['eligible'])

    def test_dev_and_runtime_error_cannot_promote(self):
        check=self.verified()
        self.assertFalse(c.promotion_gate(check,self.summary,self.champion_summary,'dev')['eligible'])
        self.assertFalse(c.promotion_gate(check,{**self.summary,'errors':1},self.champion_summary,'holdout')['eligible'])

    def test_latency_and_quality_gates_preserved(self):
        check=self.verified()
        self.assertFalse(c.promotion_gate(check,{**self.summary,'avg_latency':2},self.champion_summary,'holdout')['eligible'])
        self.assertFalse(c.promotion_gate(check,{**self.summary,'avg_score':20},self.champion_summary,'holdout')['eligible'])

    def test_changed_inputs_invalidate_review(self):
        for relative in ('candidates/challenger_a.md','SKILL.md','meta.yaml','requirements.json','references/style.md'):
            with self.subTest(path=relative):
                self.verified()
                p=self.asset/relative
                before=p.read_bytes(); p.write_bytes(before+b'\n')
                self.assertNotEqual(c.check_contract(self.asset,self.cand,self.champ)['status'],'PASS')
                p.write_bytes(before)

    def test_changed_or_missing_evidence_invalidate_review(self):
        self.verified()
        (self.asset/'evidence/render.txt').write_text('changed')
        self.assertEqual(c.check_contract(self.asset,self.cand,self.champ)['status'],'UNVERIFIED')
        (self.asset/'evidence/render.txt').unlink()
        self.assertEqual(c.check_contract(self.asset,self.cand,self.champ)['status'],'UNVERIFIED')

    def test_malformed_review_is_not_pass(self):
        self.verified()
        (self.asset/'verification/challenger_a.json').write_text('[]')
        self.assertEqual(c.check_contract(self.asset,self.cand,self.champ)['status'],'UNVERIFIED')

    def test_apply_blocks_legacy_score_only_report_without_modifying_champion(self):
        report=self.report()
        del report['promotion_gates']
        (self.home/'reports/sample-holdout-codex-result.json').write_text(json.dumps(report))
        before=self.champ.read_bytes()
        self.assertEqual(self.promote(),2)
        self.assertEqual(self.champ.read_bytes(),before)
        self.assertFalse((self.home/'backups').exists())

    def test_apply_requires_evidence_and_new_arena_after_evidence_changes(self):
        self.report()
        # Evidence and review updated after Arena: still current behavior PASS, but old report must not authorize it.
        (self.asset/'evidence/render.txt').write_text('new evidence')
        self.verified()
        self.assertEqual(self.promote(),2)

    def test_apply_positive_path_backs_up_fixture_champion(self):
        self.report()
        before=self.champ.read_bytes()
        self.assertEqual(self.promote(),0)
        self.assertEqual(self.champ.read_bytes(),self.cand.read_bytes())
        backups=list((self.home/'backups/sample').glob('*'))
        self.assertEqual(len(backups),1)
        self.assertEqual(backups[0].read_bytes(),before)

    def specs(self):
        return [('champion',str(self.champ),'current',self.champ.read_text()),('bare','<none>','bare',''),('challenger_a',str(self.cand),'candidate',self.cand.read_text())]

    def results(self, jobs, pricing, workers, policy=None):
        results=[]
        for cli,model,cid,prefix,case in jobs:
            results.append({'candidate':cid,'case_id':case['id'],'output':'fixture','latency':1,'chars':7,'tokens':10,'usage':{'estimated':False},'cost_usd':0,'score':90 if cid=='champion' else 100,'pass':True,'reason':'Fixture evaluator','budget':{'verified':True,'limits':{}}})
        return results,{'workers':1,'wall_time_sec':0,'total_jobs':len(jobs),'error_count':0}

    def test_cli_and_matrix_cannot_recommend_high_score_without_contract_evidence(self):
        args=argparse.Namespace(name='sample',split='holdout',dry_run=False,jobs=1)
        cases=[{'id':'synthetic-dev-regression','input':'fixture'}]
        with patch.object(w,'_run_eval_jobs',side_effect=self.results),patch.object(w,'_resolve_cli_model',return_value=('fixture','test')),contextlib.redirect_stdout(io.StringIO()):
            w._run_arena_cli(args,{},'codex','fixture',Path('not-read'),cases,self.specs())
            w._run_arena_matrix(args,{},[('codex','fixture')],Path('not-read'),cases,self.specs())
        payload=json.loads((self.home/'reports/sample-holdout-codex-result.json').read_text())
        self.assertTrue(payload['promotion'].startswith('BLOCKED'))
        self.assertEqual(payload['recommendation']['action'],'BLOCKED')
        matrix=json.loads((self.home/'reports/sample-holdout-matrix-result.json').read_text())
        self.assertFalse(matrix['promotion_gates']['codex:fixture/challenger_a']['eligible'])
        self.assertIn('승격 보류',matrix['recommendation']['headline'])

    def test_cli_eligible_candidate_not_shadowed_by_higher_unverified_score(self):
        self.verified()
        other=self.asset/'candidates/challenger_b.md'; other.write_text('plain boxes')
        specs=self.specs()+[('challenger_b',str(other),'candidate',other.read_text())]
        args=argparse.Namespace(name='sample',split='holdout',dry_run=False,jobs=1)
        with patch.object(w,'_run_eval_jobs',side_effect=self.results),patch.object(w,'_resolve_cli_model',return_value=('fixture','test')),contextlib.redirect_stdout(io.StringIO()):
            w._run_arena_cli(args,{},'codex','fixture',Path('not-read'),[{'id':'fixture'}],specs)
        payload=json.loads((self.home/'reports/sample-holdout-codex-result.json').read_text())
        self.assertTrue(payload['promotion'].startswith('PROMOTE challenger_a'))
        self.assertEqual(payload['recommendation']['target'],'challenger_a')

    def test_changed_candidate_during_arena_blocks(self):
        self.verified()
        captured=w._capture_contracts('sample',self.specs())
        self.cand.write_text('Use official icons, revised')
        self.verified()
        gates=w._gate_summaries('sample',[self.champion_summary,self.summary],self.specs(),'holdout',captured)
        self.assertFalse(gates['challenger_a']['eligible'])

    def test_evolve_passes_contract_to_b_without_champion_or_holdout(self):
        (self.asset/'evals').mkdir()
        (self.asset/'evals/dev.yaml').write_text('- id: fixture-dev\n  input: "fixture"\n  expected: "fixture"\n')
        args=argparse.Namespace(name='sample',cli='codex',model='fixture',tracks='b',dry_run=False,run_arena=False)
        prompts=[]
        def run(cli,prompt,**kwargs):
            prompts.append(prompt)
            return json.dumps({'schema_version':1,'files':{'SKILL.md':'Use official icons.'}}),0,{}
        with patch.object(w,'_run_cli_prompt',side_effect=run),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(w.cmd_evolve(args),0)
        self.assertIn('Use official icons',prompts[0])
        self.assertIn('Preserve official icons and style.',prompts[0])
        self.assertNotIn(self.champ.read_text(),prompts[0])
        self.assertFalse((self.asset/'evals/holdout.yaml').exists())


    def test_evolve_missing_contract_stops_before_model_call(self):
        (self.asset/'evals').mkdir()
        (self.asset/'evals/dev.yaml').write_text('- id: fixture-dev\n')
        (self.asset/'requirements.json').unlink()
        args=argparse.Namespace(name='sample',cli='codex',model='',tracks='a,b',dry_run=False,run_arena=False)
        with patch.object(w,'_run_cli_prompt') as run,contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(w.cmd_evolve(args),2)
            run.assert_not_called()

    def test_review_fail_and_missing_requirement_cannot_pass(self):
        self.verified()
        p=self.asset/'verification/challenger_a.json'
        data=json.loads(p.read_text())
        data['requirements']['icons']['status']='FAIL'
        p.write_text(json.dumps(data))
        self.assertEqual(c.check_contract(self.asset,self.cand,self.champ)['status'],'FAIL')
        data['requirements']={}; p.write_text(json.dumps(data))
        self.assertEqual(c.check_contract(self.asset,self.cand,self.champ)['status'],'UNVERIFIED')

    def test_evidence_path_escape_and_symlink_rejected(self):
        self.verified()
        p=self.asset/'verification/challenger_a.json'
        data=json.loads(p.read_text())
        outside=self.home/'external.txt'; outside.write_text('outside')
        (self.asset/'evidence/link.txt').symlink_to(outside)
        data['requirements']['icons']['evidence']={'evidence/link.txt':c.sha256(outside)}
        p.write_text(json.dumps(data))
        self.assertEqual(c.check_contract(self.asset,self.cand,self.champ)['status'],'UNVERIFIED')

    def test_contract_reference_cannot_be_champion(self):
        self.contract['references']=['SKILL.md']; self.write_contract()
        with self.assertRaises(c.ContractError): c.load_contract(self.asset)

    def test_matrix_positive_gate_allows_fixture_apply(self):
        self.verified()
        args=argparse.Namespace(name='sample',split='holdout',dry_run=False,jobs=1)
        with patch.object(w,'_run_eval_jobs',side_effect=self.results),patch.object(w,'_resolve_cli_model',return_value=('fixture','test')),contextlib.redirect_stdout(io.StringIO()):
            w._run_arena_matrix(args,{},[('codex','fixture')],Path('not-read'),[{'id':'fixture'}],self.specs())
        payload=json.loads((self.home/'reports/sample-holdout-matrix-result.json').read_text())
        self.assertTrue(payload['promotion_gates']['codex:fixture/challenger_a']['eligible'])
        self.assertEqual(self.promote(),0)

    def test_dev_change_and_contract_change_trigger_dirty_check(self):
        meta=w.parse_simple_mapping_yaml(self.asset/'meta.yaml')
        state={'contract_sha256':w._contract_fingerprint(self.asset)}
        (self.asset/'references/style.md').write_text('changed specification')
        reasons,*_=w._compute_dirty_reasons(self.asset,meta,state,0,14,False)
        self.assertIn('requirements_changed',reasons)


if __name__=='__main__': unittest.main()
