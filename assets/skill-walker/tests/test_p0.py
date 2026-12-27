"""Offline regression tests: no provider calls and no real eval data reads."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import walker as w
import arena_command
import model_cli
import review_commands
from arena_evaluation import EvaluationRunner
import contracts as c
from budgets import Budget
from execution import BudgetExceeded, run_bounded
from packages import MANIFEST, bundle_files, bundle_hashes, write_generated_bundle, install_bundle
import test_contracts as fixtures


class JudgeTests(unittest.TestCase):
    def test_ready_batch_runs_before_outstanding_results_without_reordering_cases(self):
        judge_started = threading.Event()
        second_generated = threading.Event()
        lock = threading.Lock()
        active = peak = 0
        batches = []

        @contextlib.contextmanager
        def count_call():
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(active, peak)
            try:
                yield
            finally:
                with lock:
                    active -= 1

        def generate(_cli, prompt, **_kwargs):
            case_id = prompt.splitlines()[-1]
            with count_call():
                if case_id == "slow":
                    if not judge_started.wait(3):
                        raise RuntimeError("ready batch did not start while generation was pending")
                if case_id == "a4" and not judge_started.wait(3):
                    raise RuntimeError("the first batch did not start before the last case")
                if case_id == "a0" and not second_generated.wait(3):
                    raise RuntimeError("second case did not finish first")
                if case_id == "a1":
                    second_generated.set()
                if case_id == "a3":
                    raise RuntimeError("fixture generation failed")
                return case_id, 0.1, {}

        def judge(_cli, items, **_kwargs):
            with count_call():
                batches.append([case["id"] for _, case, _ in items])
                if batches[-1] == ["a0", "a1"]:
                    judge_started.set()
                return {
                    index: {"score": 90, "pass": True, "reason": "fixture"}
                    for index, _, _ in items
                }

        case_ids = ["slow", "a0", "a1", "a2", "a3", "a4"]
        jobs = []
        for case_id in case_ids:
            case = {"id": case_id, "input": case_id}
            if case_id in ("slow", "a2"):
                case.update(match="exact", expected=case_id)
            candidate = "champion" if case_id == "slow" else "challenger_a"
            jobs.append(("codex", "fixture", candidate, "", case))

        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            runner = EvaluationRunner(root, root / "reports", root / "walker.yaml", generate, lambda _: {})
            with patch.object(runner, "_grade_batch", side_effect=judge):
                rows, stats = runner._run_eval_jobs(jobs, {}, 3, {"judge_batch_size": 2})

        self.assertEqual([row["case_id"] for row in rows], case_ids)
        self.assertEqual(batches, [["a0", "a1"], ["a4"]])
        self.assertEqual([row["score"] for row in rows], [100, 90, 90, 100, 0, 90])
        self.assertEqual(stats["error_count"], 1)
        self.assertLessEqual(peak, 3)

    def grade(self, raw):
        with patch.object(model_cli, '_run_cli_prompt', return_value=(raw, 0, {})):
            return arena_command._arena().evaluator._grade_output('codex', {'input': 'data'}, 'answer')

    def test_false_boolean_is_false(self):
        self.assertFalse(self.grade('{"score":0,"pass":false,"reason":"wrong"}')['pass'])

    def test_string_false_is_rejected(self):
        r = self.grade('{"score":100,"pass":"false","reason":"wrong type"}')
        self.assertFalse(r['pass'])
        self.assertTrue(r['judge_error'])

    def test_schema_rejects_invalid_score_missing_extra_and_fenced_json(self):
        bad = [
            {'score': True, 'pass': True, 'reason': 'bad'},
            {'score': 100.0, 'pass': True, 'reason': 'bad'},
            {'score': 101, 'pass': True, 'reason': 'bad'},
            {'score': '100', 'pass': True, 'reason': 'bad'},
            {'score': 100, 'reason': 'bad'},
            {'score': 100, 'pass': True, 'reason': ''},
            {'score': 100, 'pass': True, 'reason': 'ok', 'extra': 1},
        ]
        for data in bad:
            with self.subTest(data=data):
                self.assertTrue(self.grade(json.dumps(data))['judge_error'])
        self.assertTrue(self.grade('```json\n{"score":100,"pass":true,"reason":"ok"}\n```')['judge_error'])

    def test_independent_judge_configuration_and_isolation(self):
        with patch.object(model_cli, '_run_cli_prompt', return_value=('{"score":90,"pass":true,"reason":"ok"}', 0, {})) as run:
            self.assertTrue(arena_command._arena().evaluator._grade_output('codex', {}, 'answer', model='generator', judge_cli='claude', judge_model='reviewer')['pass'])
        self.assertEqual(run.call_args.args[0], 'claude')
        self.assertEqual(run.call_args.kwargs['model'], 'reviewer')
        self.assertTrue(run.call_args.kwargs['isolated'])


class BudgetTests(unittest.TestCase):
    def usage(self):
        return {'input_tokens': 10, 'output_tokens': 5, 'tool_calls': 1, 'model_calls': 1, 'estimated': False}

    def test_measured_budget_passes_and_overrun_fails(self):
        b = Budget()
        self.assertTrue(b.check(self.usage(), 1, 'ok')['verified'])
        for key, value in [('input_tokens', 32001), ('output_tokens', 4097), ('tool_calls', 9), ('model_calls', 2)]:
            with self.subTest(key=key):
                self.assertFalse(b.check({**self.usage(), key: value}, 1, 'ok')['verified'])
        self.assertFalse(b.check(self.usage(), 121, 'ok')['verified'])
        self.assertFalse(b.check(self.usage(), 1, 'x'*262145)['verified'])

    def test_estimated_or_missing_counters_are_unverified(self):
        for usage in [{**self.usage(), 'estimated': True}, {'input_tokens': 1, 'output_tokens': 1, 'estimated': False}]:
            self.assertFalse(Budget().check(usage, 1, 'ok')['verified'])

    def test_invalid_budget_fails_before_call(self):
        with self.assertRaises(ValueError):
            Budget.from_meta({'budget': {'max_output_tokens': 0}})
        with self.assertRaises(ValueError):
            Budget.from_meta({'budget': 'invalid'})

    def test_all_candidates_use_same_environment_timeout_and_limits(self):
        def run(cli, prompt, **kwargs):
            return 'ok', 1, self.usage()
        with patch.object(model_cli, '_run_cli_prompt', side_effect=run) as calls:
            rows = [arena_command._arena().evaluator._eval_one('codex','fixture',cid,'',{'match':'exact','expected':'ok'}, {},
                               {'meta':{'budget':{'timeout_sec':9}}}) for cid in ('bare','champion','challenger_a')]
        self.assertTrue(all(call.kwargs['isolated'] for call in calls.call_args_list))
        self.assertEqual({call.kwargs['timeout'] for call in calls.call_args_list}, {9})
        self.assertTrue(all(row['budget']['verified'] for row in rows))
        self.assertEqual(len({json.dumps(row['budget']['limits'],sort_keys=True) for row in rows}),1)

    def test_exact_match_does_not_call_llm_judge(self):
        with patch.object(model_cli, '_run_cli_prompt',return_value=('ok',1,self.usage())), patch.object(EvaluationRunner, '_grade_output') as judge:
            row=arena_command._arena().evaluator._eval_one('codex','fixture','bare','',{'match':'exact','expected':'ok'}, {})
        self.assertTrue(row['pass'])
        judge.assert_not_called()

    def test_timeout_terminates_real_subprocess(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            run_bounded([sys.executable, '-c', 'import time; time.sleep(5)'], timeout=.1)

    def test_observed_tool_limit_terminates_subprocess(self):
        event=json.dumps({'type':'item.started','item':{'id':'tool1','type':'command_execution'}})
        script=f'import time; print({event!r}, flush=True); time.sleep(5)'
        with self.assertRaises(BudgetExceeded):
            run_bounded([sys.executable,'-c',script],timeout=2,budget=Budget(max_tool_calls=0))

    def test_observed_token_limit_terminates_subprocess(self):
        event=json.dumps({'type':'turn.completed','usage':{'input_tokens':10,'output_tokens':5000}})
        script=f'import time; print({event!r}, flush=True); time.sleep(5)'
        with self.assertRaises(BudgetExceeded):
            run_bounded([sys.executable,'-c',script],timeout=2,budget=Budget())

    def test_auth_only_home_does_not_link_settings_plugins_or_app_state(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); real=root/'real'; isolated=root/'isolated'
            (real/'.gemini/antigravity').mkdir(parents=True)
            (real/'.gemini/settings.json').write_text('untrusted config')
            (real/'.codex').mkdir(); (real/'.codex/auth.json').write_text('fixture token')
            env=model_cli._build_isolated_env(real, isolated)
            self.assertTrue((isolated/'.codex/auth.json').is_symlink())
            self.assertFalse((isolated/'.gemini/antigravity').exists())
            self.assertFalse((isolated/'.gemini/settings.json').exists())
            self.assertFalse((isolated/'.config').exists())
            self.assertEqual(env['CODEX_HOME'],str(isolated/'.codex'))


class PackageTests(unittest.TestCase):
    def payload(self):
        return json.dumps({'schema_version':1,'files':{
            'SKILL.md':'Run python3 scripts/main.py and inspect result.txt.',
            'scripts/main.py':'from pathlib import Path\nPath("result.txt").write_text("42")\nprint("42")\n',
            'references/spec.md':'Expected answer is 42.'}})

    def test_rejects_escape_eval_symlink_and_invalid_payload_before_write(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name in ('../escape','/tmp/escape','evals/holdout.yaml','scripts/../../escape','scripts\\evil.py'):
                with self.subTest(name=name),self.assertRaises(ValueError):
                    write_generated_bundle(json.dumps({'schema_version':1,'files':{'SKILL.md':'x',name:'x'}}),root/'bad')
                self.assertFalse((root/'bad').exists())
            entry=write_generated_bundle(self.payload(),root/'good')
            (entry.parent/'scripts/main.py').unlink()
            (entry.parent/'scripts/main.py').symlink_to(root/'outside')
            with self.assertRaises(ValueError): bundle_files(entry)

    def test_all_package_files_are_hash_bound(self):
        with tempfile.TemporaryDirectory() as directory:
            entry=write_generated_bundle(self.payload(),Path(directory)/'bundle')
            before=bundle_hashes(entry)
            (entry.parent/'scripts/main.py').write_text('print(43)')
            self.assertNotEqual(before,bundle_hashes(entry))
            self.assertIn('references/spec.md',before)
            self.assertIn(MANIFEST,before)

    def test_real_cli_adapter_executes_staged_python_and_collects_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            entry=write_generated_bundle(self.payload(),root/'bundle')
            # Offline CLI double: actual OS subprocess and actual candidate Python execution.
            fake=root/'codex'
            fake.write_text('#!'+sys.executable+'\n'+'''import sys, json, subprocess
from pathlib import Path
sys.stdin.read()
answer=subprocess.check_output([sys.executable,'scripts/main.py'],text=True).strip()
Path(sys.argv[sys.argv.index('-o')+1]).write_text(answer)
print(json.dumps({'type':'item.completed','item':{'id':'exec1','type':'command_execution'}}))
print(json.dumps({'type':'turn.completed','usage':{'input_tokens':10,'cached_input_tokens':0,'output_tokens':5}}))
''')
            fake.chmod(0o755)
            with patch.dict(os.environ,{'PATH':str(root)+os.pathsep+os.environ['PATH']}):
                output,_,usage=model_cli._run_cli_prompt('codex','run fixture',isolated=True,model='fixture',
                    workspace_files=bundle_files(entry),artifact_dir=root/'artifacts',evaluation=True,budget=Budget())
            self.assertEqual(output,'42')
            self.assertEqual(usage['tool_calls'],1)
            self.assertEqual(usage['model_calls'],1)
            self.assertFalse(usage['estimated'])
            self.assertEqual((root/'artifacts/result.txt').read_text(),'42')
            self.assertIn('sha256',usage['artifacts']['result.txt'])

    def test_install_copies_scripts_and_backs_up_existing_resources(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); target=root/'champion/SKILL.md'; target.parent.mkdir()
            target.write_text('old skill')
            (target.parent/'scripts').mkdir(); (target.parent/'scripts/main.py').write_text('old script')
            entry=write_generated_bundle(self.payload(),root/'candidate')
            install_bundle(entry,target,root/'backup')
            self.assertEqual(bundle_hashes(entry),bundle_hashes(target))
            self.assertEqual((root/'backup/scripts/main.py').read_text(),'old script')
            self.assertEqual((root/'backup/SKILL.md').read_text(),'old skill')

    def test_install_rolls_back_on_midway_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); target=root/'champion/SKILL.md'; target.parent.mkdir(); target.write_text('old')
            entry=write_generated_bundle(self.payload(),root/'candidate')
            real=os.replace; count=0
            def fail_once(src,dst):
                nonlocal count
                count+=1
                if count==2: raise OSError('fixture disk failure')
                return real(src,dst)
            with patch('os.replace',side_effect=fail_once),self.assertRaises(OSError):
                install_bundle(entry,target,root/'backup')
            self.assertEqual(target.read_text(),'old')
            self.assertFalse((target.parent/MANIFEST).exists())
            self.assertFalse((target.parent/'references/spec.md').exists())


class PromotionTests(unittest.TestCase):
    setUp = fixtures.ContractTests.setUp
    write_contract = fixtures.ContractTests.write_contract
    verified = fixtures.ContractTests.verified
    report = fixtures.ContractTests.report
    promote = fixtures.ContractTests.promote

    def test_unmeasured_budget_cannot_promote_even_at_perfect_score(self):
        check=self.verified()
        self.assertFalse(c.promotion_gate(check,{**self.summary,'budget_verified':False},self.champion_summary,'holdout')['eligible'])
        self.assertFalse(c.promotion_gate(check,self.summary,{**self.champion_summary,'budget_verified':False},'holdout')['eligible'])
        self.assertFalse(c.promotion_gate(check,{**self.summary,'budget_limits':{'max_output_tokens':999}},self.champion_summary,'holdout')['eligible'])

    def test_package_code_change_invalidates_review_and_promotion(self):
        self.cand=write_generated_bundle(PackageTests().payload(),self.asset/'candidates/challenger_b')
        self.cand.write_text('Use official icons; execute scripts/main.py')
        check=c.check_contract(self.asset,self.cand,self.champ)
        review={'schema_version':1,'reviewed_by':'independent fixture reviewer','snapshot':check['snapshot'],
                'requirements':{'icons':{'status':'PASS','reason':'fixture inspected','evidence':{'evidence/render.txt':c.sha256(self.asset/'evidence/render.txt')}}}}
        (self.asset/'verification').mkdir()
        (self.asset/'verification/challenger_b.json').write_text(json.dumps(review))
        self.assertEqual(c.check_contract(self.asset,self.cand,self.champ)['status'],'PASS')
        (self.cand.parent/'scripts/main.py').write_text('print("changed")')
        self.assertEqual(c.check_contract(self.asset,self.cand,self.champ)['status'],'UNVERIFIED')

    def test_package_promote_installs_all_files_after_verified_arena(self):
        self.cand=write_generated_bundle(PackageTests().payload(),self.asset/'candidates/challenger_a')
        self.cand.write_text('Use official icons; execute scripts/main.py')
        check=c.check_contract(self.asset,self.cand,self.champ)
        review={'schema_version':1,'reviewed_by':'independent fixture reviewer','snapshot':check['snapshot'],
                'requirements':{'icons':{'status':'PASS','reason':'fixture inspected','evidence':{'evidence/render.txt':c.sha256(self.asset/'evidence/render.txt')}}}}
        (self.asset/'verification').mkdir()
        (self.asset/'verification/challenger_a.json').write_text(json.dumps(review))
        self.report(c.check_contract(self.asset,self.cand,self.champ))
        self.assertEqual(self.promote(),0)
        self.assertEqual(bundle_hashes(self.cand),bundle_hashes(self.champ))
        self.assertTrue(list((self.home/'backups/sample').glob('*-package/restore.json')))

    def test_contract_command_finds_package_candidate(self):
        write_generated_bundle(PackageTests().payload(),self.asset/'candidates/challenger_b')
        with contextlib.redirect_stdout(io.StringIO()):
            result=review_commands.cmd_contract(argparse.Namespace(name='sample',candidate='challenger_b',output=''))
        self.assertEqual(result,2)  # found, but lacks independent evidence; not "not found" (1)

class StreamAccountingTests(unittest.TestCase):
    def transcript(self, tools=True):
        return '\n'.join(json.dumps(e) for e in [
            {'type':'system','subtype':'init'},
            {'type':'assistant','message':{'content':[{'type':'tool_use','id':'t1','name':'Bash'}] if tools else [{'type':'text','text':'42'}]}},
            {'type':'assistant','message':{'content':[{'type':'tool_use','id':'t1','name':'Bash'}] if tools else [{'type':'text','text':'42'}]}},
            {'type':'result','result':'42','num_turns':2,'usage':{'input_tokens':10,'output_tokens':5}},
        ])

    def test_compatible_transcript_counts_tools_once(self):
        from accounting import decode_stream
        result,counters=decode_stream(self.transcript())
        self.assertEqual(result['result'],'42')
        self.assertEqual(counters,{'tool_calls':1,'model_calls':1})

    def test_zero_tools_requires_complete_transcript(self):
        from accounting import decode_stream
        self.assertEqual(decode_stream(self.transcript(False))[1]['tool_calls'],0)
        final=json.dumps({'type':'result','result':'42','usage':{'input_tokens':10,'output_tokens':5}})
        self.assertEqual(decode_stream(final)[1],{})

    def test_claude_and_antigravity_adapters_accept_compatible_stream(self):
        for backend in ('claude','antigravity'):
            with self.subTest(backend=backend), patch.object(model_cli, 'run_bounded',return_value=subprocess.CompletedProcess([],0,self.transcript(),'')) as run:
                output,_,usage=model_cli._run_cli_prompt(backend,'fixture',isolated=True)
                self.assertEqual(output,'42')
                self.assertEqual(usage['tool_calls'],1)
                self.assertEqual(usage['model_calls'],1)
                self.assertIn('stream-json',run.call_args.args[0])

    def test_compatible_tool_event_enforces_live_budget(self):
        event=json.dumps({'type':'assistant','message':{'content':[{'type':'tool_use','id':'t1','name':'Bash'}]}})
        script=f'import time; print({event!r},flush=True); time.sleep(5)'
        with self.assertRaises(BudgetExceeded):
            run_bounded([sys.executable,'-c',script],timeout=2,budget=Budget(max_tool_calls=0))


if __name__=='__main__': unittest.main()
