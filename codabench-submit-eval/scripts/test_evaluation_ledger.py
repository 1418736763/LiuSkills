"""Local regression coverage; all fixtures and ledgers use temporary directories."""
import hashlib
import copy
import json
import csv
from pathlib import Path
import tempfile
import unittest
import zipfile

import evaluation_ledger as e


def write(path,value):path.write_text(json.dumps(value),encoding='utf-8')


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.archive=self.root/'candidate.zip'
        with zipfile.ZipFile(self.archive,'w') as z:z.writestr('sequence.txt','1,1,0,0,10,10,-1,-1,-1,-1\n')
        self.input=self.root/'input.json'
        write(self.input,dict(competition_url='https://www.codabench.org/competitions/123/',
            metrics=['HOTA','DetA','AssA','MOTA','IDF1'],primary_metric='HOTA',tie_breakers=['IDF1','AssA'],
            benchmark='DanceTrack',split='test',expected_sequences=1,expected_members=['sequence.txt'],
            candidates=[dict(id='candidate',archive=str(self.archive))]))
        self.state=self.root/'ledger';e.prepare(self.input,self.state)
        self.capture=self.root/'capture.json'
        self.base=dict(competition_url='https://www.codabench.org/competitions/123/',candidate_id='candidate',
            filename='candidate.zip',submission_id=1234,account='test-account',status='Finished',
            observed_at='2026-11-26T01:00:00+08:00')
        self.scores='HOTA: 72.1234\nDetA: 80.2345\nAssA: 65.3456\nMOTA: 90.4567\nIDF1: 75.5678\nIDSW: 42.0000\nFrag: 91.0000\n'
        self.metadata='elapsedTime: 1.25\nexitCode: 0\ningestionElapsedTime: null\ningestionExitCode: null\n'

    def tearDown(self):self.temp.cleanup()

    def artifact(self,scores=None):
        path=self.root/'download.zip'
        with zipfile.ZipFile(path,'w') as z:
            z.writestr('scores.txt',scores or self.scores);z.writestr('metadata',self.metadata)
        with zipfile.ZipFile(path) as z:members={n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
        return dict(path=str(path),sha256=e.sha(path),parser='key_value_scores_txt_v1',score_member='scores.txt',member_sha256=members)

    def test_original_DanceTrack_log_contract_stays_strict(self):
        manifest=e.read_json(self.state/'manifest.json')
        log="BENCHMARK: DanceTrack\nSPLIT_TO_EVAL: test\non 1 sequence(s)\nScores: {'HOTA': 72.1, 'DetA': 80.2, 'AssA': 65.3, 'MOTA': 90.4, 'IDF1': 75.5}\nScoring complete\n"
        write(self.capture,dict(self.base,raw_log=log))
        self.assertEqual(e.record(self.state,self.capture)['submission_status'],'Finished')
        self.assertTrue(e.record(self.state,self.capture)['already_recorded'])
        for invalid in [log.replace('Scoring complete',''),log.replace('DanceTrack','SportsMOT'),log.replace('on 1 sequence(s)','on 2 sequence(s)')]:
            with self.assertRaises(ValueError):e.parse_scores(invalid,manifest)

    def test_artifact_record_export_idempotence_and_evidence_reverification(self):
        artifact=self.artifact()
        write(self.capture,dict(self.base,status='Running'));e.record(self.state,self.capture)
        write(self.capture,dict(self.base,artifact=artifact,website_phase='Observed test phase'))
        e.record(self.state,self.capture)
        self.assertTrue(e.record(self.state,self.capture)['already_recorded'])
        state,manifest,ledger=e.open_state(self.state);record=ledger['records'][0]
        self.assertEqual(record['source'],e.ARTIFACT_SOURCE)
        self.assertEqual(record['scores_text']['HOTA'],'72.1234')
        evidence=e.read_json(state/record['evidence_file'])
        self.assertNotIn('raw_log',evidence)
        self.assertEqual(evidence['artifact_details']['all_score_text']['IDSW'],'42.0000')
        self.assertEqual(e.verify_finished_evidence(evidence,manifest,state)['HOTA'],e.Decimal('72.1234'))
        e.export(state)
        self.assertIn(e.ARTIFACT_SOURCE,(state/'evaluation.csv').read_text(encoding='utf-8-sig'))
        self.assertIn('72.1234',(state/'evaluation.csv').read_text(encoding='utf-8-sig'))
        preserved=state/evidence['artifact']['path'];preserved.write_bytes(b'tampered')
        with self.assertRaises(ValueError):e.verify_finished_evidence(evidence,manifest,state)

    def test_artifact_rejects_tampering_duplicate_key_and_mixed_evidence(self):
        artifact=self.artifact();Path(artifact['path']).write_bytes(b'tampered')
        with self.assertRaises(ValueError):e.read_downloaded_artifact(artifact,self.root,e.read_json(self.state/'manifest.json'))
        for bad in [self.scores+'HOTA: 1.0\n',self.scores.replace('72.1234','NaN'),self.scores.replace('HOTA: 72.1234\n','')]:
            with self.assertRaises(ValueError):e.parse_key_value_scores_txt(bad,e.read_json(self.state/'manifest.json')['metrics'])
        write(self.capture,dict(self.base,artifact=self.artifact(),raw_log='unrelated log',website_phase='Observed test phase'))
        with self.assertRaises(ValueError):e.record(self.state,self.capture)

    def test_identity_conflicts_do_not_overwrite_accepted_or_completed_records(self):
        write(self.capture,dict(self.base,status='Running',website_phase='Observed test phase'));e.record(self.state,self.capture)
        baseline=(self.state/'ledger.json').read_bytes()
        write(self.capture,dict(self.base,status='Running',submission_id=9999))
        e.record(self.state,self.capture)
        self.assertEqual([r['submission_id'] for r in e.read_json(self.state/'ledger.json')['records']],[1234,9999])
        baseline=(self.state/'ledger.json').read_bytes()
        write(self.capture,dict(self.base,status='Running',account='other-account'))
        with self.assertRaises(ValueError):e.record(self.state,self.capture)
        write(self.capture,dict(self.base,status='Running',website_phase='Different phase'))
        with self.assertRaises(ValueError):e.record(self.state,self.capture)
        self.assertEqual((self.state/'ledger.json').read_bytes(),baseline)

    def test_running_refresh_without_phase_cannot_erase_binding_before_finished(self):
        write(self.capture,dict(self.base,status='Running',website_phase='Observed test phase'))
        e.record(self.state,self.capture)
        write(self.capture,dict(self.base,status='Running'))
        e.record(self.state,self.capture)
        record=e.read_json(self.state/'ledger.json')['records'][0]
        self.assertEqual(record['website_phase'],'Observed test phase')
        baseline=(self.state/'ledger.json').read_bytes()
        write(self.capture,dict(self.base,artifact=self.artifact(),website_phase='Wrong phase'))
        with self.assertRaises(ValueError):e.record(self.state,self.capture)
        self.assertEqual((self.state/'ledger.json').read_bytes(),baseline)
        # A same-submission completion can inherit the known phase when its capture omits it.
        write(self.capture,dict(self.base,artifact=self.artifact()))
        e.record(self.state,self.capture)
        record=e.read_json(self.state/'ledger.json')['records'][0]
        self.assertEqual(record['website_phase'],'Observed test phase')

    def test_failed_retry_cannot_explicitly_switch_a_candidates_known_phase(self):
        write(self.capture,dict(self.base,status='Failed',website_phase='Observed test phase'))
        e.record(self.state,self.capture)
        write(self.capture,dict(self.base,submission_id=5678,artifact=self.artifact(),website_phase='Wrong phase'))
        with self.assertRaises(ValueError):e.record(self.state,self.capture,retry_failed=True)

    def page_fixture(self, benchmark='MOT17'):
        manifest=e.read_json(self.input)
        competition={'MOT17':10049,'MOT20':10050}[benchmark]
        if benchmark=='MOT20':
            names=[f'MOT20-{seq}.txt' for seq in ('04','06','07','08')]
            with zipfile.ZipFile(self.archive,'w') as z:
                for name in names:z.writestr(name,'1,1,1,1,10,10,-1,-1,-1,-1\n')
            manifest.update(expected_sequences=len(names),expected_members=names)
        manifest.update(competition_url=f'https://www.codabench.org/competitions/{competition}/',
                        benchmark=benchmark,split='test',phase='Testing Phase',
                        metrics=['HOTA'],tie_breakers=[])
        write(self.input,manifest)
        target=self.root/'page-ledger';e.prepare(self.input,target)
        capture=dict(self.base,competition_url=manifest['competition_url'],website_phase='Testing Phase',
            ui_display_scores={'HOTA':'64.6'},scores={'HOTA':64.6},
            submitted_metadata={'method_name':'user-selected-name','speed_hz':12,
                                'source':'user_provided_not_measured_FPS'},
            page_scores=dict(parser=f'{benchmark.lower()}_hota_row_v1',submission_id=1234,
                filename='candidate.zip',status='Finished',HOTA='64.6',
                raw_row='1234\n candidate.zip\t2026-11-26 15:05\tFinished\n64.6\n'))
        return target,capture

    def test_page_HOTA_record_export_and_idempotence(self):
        self.check_page_roundtrip(*self.page_fixture())

    def test_mot20_page_roundtrip_and_competition_isolation(self):
        target,capture=self.page_fixture('MOT20')
        for wrong in [dict(capture,competition_url='https://www.codabench.org/competitions/10049/'),
                      dict(capture,page_scores=dict(capture['page_scores'],parser='mot17_hota_row_v1'))]:
            write(self.capture,wrong)
            with self.assertRaises(ValueError):e.record(target,self.capture)
        self.assertEqual(e.read_json(target/'ledger.json')['records'],[])
        self.check_page_roundtrip(target,capture)

    def check_page_roundtrip(self,target,capture):
        write(self.capture,dict(capture,status='Running',**{'page_scores':None}))
        e.record(target,self.capture)
        write(self.capture,capture);e.record(target,self.capture)
        self.assertTrue(e.record(target,self.capture)['already_recorded'])
        _,manifest,ledger=e.open_state(target);rec=ledger['records'][0]
        self.assertEqual(rec['source'],e.PAGE_SOURCE)
        self.assertEqual(rec['scores_text'],{'HOTA':'64.6'})
        self.assertEqual(rec['submitted_metadata']['speed_hz'],12)
        evidence=e.read_json(target/rec['evidence_file'])
        self.assertNotIn('raw_log',evidence)
        self.assertNotIn('artifact',evidence)
        self.assertEqual(e.verify_finished_evidence(evidence,manifest)['HOTA'],e.Decimal('64.6'))
        result=e.export(target)
        self.assertEqual(result['best_ids'],['candidate'])
        self.assertIn('64.6',(target/'evaluation.csv').read_text(encoding='utf-8-sig'))
        self.assertNotIn('speed_hz',(target/'evaluation.csv').read_text(encoding='utf-8-sig'))
        evidence['page_scores']['raw_row']=evidence['page_scores']['raw_row'].replace('64.6','64.7')
        with self.assertRaises(ValueError):e.verify_finished_evidence(evidence,manifest)

    def test_page_rejects_identity_phase_score_and_mixed_evidence(self):
        target,capture=self.page_fixture()
        original=(target/'ledger.json').read_bytes()
        variants=[]
        for field,value in [('parser','mot20_hota_row_v1'),('submission_id',5678),('filename','other.zip'),
                            ('status','Running'),('HOTA','NaN'),('HOTA','64.60'),
                            ('raw_row','1234 candidate.zip 2026-11-26 15:05 Finished'),
                            ('raw_row','5678 candidate.zip 2026-11-26 15:05 Finished 64.6')]:
            wrong=copy.deepcopy(capture);wrong['page_scores'][field]=value;variants.append(wrong)
        for patch in [{'website_phase':'Wrong phase'}, {'raw_log':'not a scoring log'},
                      {'artifact':{}}, {'scores':{'HOTA':64.7}},
                      {'ui_display_scores':{'HOTA':'64.5'}},
                      {'page_scores':None}, {'page_scores':{}}]:
            variants.append(dict(capture,**patch))
        for wrong in variants:
            with self.subTest(wrong=wrong):
                write(self.capture,wrong)
                with self.assertRaises(ValueError):e.record(target,self.capture)
                self.assertEqual((target/'ledger.json').read_bytes(),original)
        _,manifest,_=e.open_state(target)
        for patch in [{'competition_url':'https://www.codabench.org/competitions/999/'},
                      {'metrics':['HOTA','IDF1']}, {'benchmark':'SportsMOT'}, {'split':'val'}]:
            with self.assertRaises(ValueError):
                e.parse_mot17_page_scores(capture['page_scores'],capture,dict(manifest,**patch))


class RepeatUploadTests(unittest.TestCase):
    """Explicit local fixtures for repeat uploads; never submit to a website."""
    setUp = EvidenceTests.setUp
    tearDown = EvidenceTests.tearDown
    def repeat_fixture(self, count=10):
        manifest=e.read_json(self.input)
        manifest['repeat_test']=dict(enabled=True,authorization='User explicitly authorized repeated ZIP uploads for testing',
                                     reason='Exercise the evaluation workflow with the same archive')
        manifest['candidates']=[dict(id='repeat_'+str(i),archive=str(self.archive)) for i in range(count)]
        path=self.root/'repeat-input.json';write(path,manifest)
        state=self.root/'repeat-state';prepared=e.prepare(path,state)
        return path,state,prepared

    def finished_capture(self, candidate='repeat_0', submission=2000):
        log="BENCHMARK: DanceTrack\nSPLIT_TO_EVAL: test\non 1 sequence(s)\nScores: {'HOTA': 72.1, 'DetA': 80.2, 'AssA': 65.3, 'MOTA': 90.4, 'IDF1': 75.5}\nScoring complete\n"
        return dict(self.base,candidate_id=candidate,submission_id=submission,raw_log=log)

    def test_default_duplicates_reuse_until_their_own_submission_is_recorded(self):
        source=e.read_json(self.input)
        source['candidates'].append(dict(id='alias',archive=str(self.archive)))
        path=self.root/'default-alias.json';write(path,source)
        state=self.root/'default-alias';prepared=e.prepare(path,state)
        self.assertEqual(prepared,dict(status='PASS',candidates=2,unique_contents=1))
        snapshot=e.read_json(state/'manifest.json')
        self.assertNotIn('repeat_test',snapshot)
        self.assertEqual(snapshot['candidates'][1]['same_as'],'candidate')
        for candidate in snapshot['candidates']:self.assertNotIn('content_duplicate_of',candidate)
        write(self.capture,self.finished_capture('candidate',1234));e.record(state,self.capture)
        reused=e.export(state)
        self.assertEqual(reused['scored'],2)
        with (state/'evaluation.csv').open(encoding='utf-8-sig',newline='') as stream:
            rows=list(csv.DictReader(stream))
        self.assertEqual(rows[1]['source'],'identical_content')
        self.assertEqual(rows[1]['submission_id'],'')
        write(self.capture,dict(self.finished_capture('alias',5678),status='Running'))
        e.record(state,self.capture)
        in_progress=e.export(state)
        self.assertEqual(in_progress['scored'],1)
        with (state/'evaluation.csv').open(encoding='utf-8-sig',newline='') as stream:
            rows=list(csv.DictReader(stream))
        self.assertEqual(rows[1]['status'],'Running')
        self.assertEqual(rows[1]['submission_id'],'5678')
        self.assertEqual(rows[1]['HOTA'],'')
        write(self.capture,self.finished_capture('alias',5678))
        e.record(state,self.capture)
        exported=e.export(state)
        self.assertEqual(exported['independent_scored'],1)
        self.assertEqual(exported['scored'],2)
        for key in ['repeat_test','test_submission_count','distinct_scored_contents','result_scope']:
            self.assertNotIn(key,exported)
        with (state/'evaluation.csv').open(encoding='utf-8-sig',newline='') as stream:
            rows=list(csv.DictReader(stream))
        self.assertNotIn('repeat_test',rows[0])
        self.assertEqual(rows[1]['source'],e.SOURCE)
        self.assertEqual(rows[1]['submission_id'],'5678')

    def test_repeat_ten_same_archives_have_distinct_ids_and_evidence(self):
        path,state,prepared=self.repeat_fixture()
        self.assertEqual(prepared,dict(status='PASS',candidates=10,unique_contents=1,
                         repeat_test=True,repeat_test_candidates=10,duplicate_content_candidates=9))
        frozen=(state/'manifest.json').read_bytes()
        self.assertEqual(e.prepare(path,state),prepared)
        self.assertEqual((state/'manifest.json').read_bytes(),frozen)
        _,manifest,_=e.open_state(state)
        for i,candidate in enumerate(manifest['candidates']):
            self.assertIsNone(candidate['same_as'])
            self.assertEqual(candidate['content_duplicate_of'],None if i==0 else 'repeat_0')
            write(self.capture,self.finished_capture('repeat_'+str(i),2000+i))
            e.record(state,self.capture)
        _,manifest,ledger=e.open_state(state)
        self.assertEqual(len(ledger['records']),10)
        self.assertEqual(len({r['submission_id'] for r in ledger['records']}),10)
        self.assertEqual(len({r['evidence_file'] for r in ledger['records']}),10)
        for record in ledger['records']:
            evidence=e.read_json(state/record['evidence_file'])
            self.assertEqual(evidence['repeat_test'],manifest['repeat_test'])
            self.assertEqual(evidence['content_duplicate_of'],None if record['candidate_id']=='repeat_0' else 'repeat_0')
            self.assertIn('not_independent_method',evidence['result_scope'])
            self.assertEqual(e.verify_finished_evidence(evidence,manifest,state)['HOTA'],e.Decimal('72.1'))
        before=(state/'ledger.json').read_bytes()
        self.assertTrue(e.record(state,self.capture)['already_recorded'])
        self.assertEqual((state/'ledger.json').read_bytes(),before)
        result=e.export(state)
        self.assertEqual(result['test_submission_count'],10)
        self.assertEqual(result['test_finished_submission_count'],10)
        self.assertEqual(result['distinct_submitted_contents'],1)
        self.assertEqual(result['distinct_scored_contents'],1)
        self.assertEqual(result['repeated_content_submission_count'],9)
        self.assertEqual(result['independent_scored'],1)
        self.assertEqual(result['scored'],10)
        self.assertEqual(len(result['ranking']),10)
        self.assertTrue(all('not_independent_method' in r['result_scope'] for r in result['ranking']))
        with (state/'evaluation.csv').open(encoding='utf-8-sig',newline='') as stream:
            rows=list(csv.DictReader(stream))
        self.assertEqual(len({r['submission_id'] for r in rows}),10)
        self.assertTrue(all(r['source']==e.SOURCE and r['repeat_test']=='True' for r in rows))

    def test_repeat_mode_metadata_is_optional_and_disabled_values_normalize_away(self):
        original=e.read_json(self.input)
        allowed=[True,{},dict(enabled=True),dict(authorization='',reason='',extra=True)]
        for i,value in enumerate(allowed):
            with self.subTest(value=value):
                path=self.root/('optional-'+str(i)+'.json')
                state=self.root/('optional-'+str(i))
                write(path,dict(original,repeat_test=value))
                e.prepare(path,state)
                self.assertTrue(e.read_json(state/'manifest.json')['repeat_test']['enabled'])
        for i,value in enumerate([None,False,dict(enabled=False)]):
            path=self.root/('disabled-'+str(i)+'.json')
            state=self.root/('disabled-'+str(i))
            write(path,dict(original,repeat_test=value));e.prepare(path,state)
            self.assertNotIn('repeat_test',e.read_json(state/'manifest.json'))
        invalid=['testing',[],1,dict(enabled=1)]
        for i,value in enumerate(invalid):
            with self.subTest(value=value):
                path=self.root/('invalid-'+str(i)+'.json')
                state=self.root/('invalid-'+str(i))
                write(path,dict(original,repeat_test=value))
                with self.assertRaises(ValueError):e.prepare(path,state)
                self.assertFalse(state.exists())

    def test_repeat_mode_preserves_identity_and_keeps_unrestricted_new_attempts(self):
        _,state,_=self.repeat_fixture(2)
        first=self.finished_capture();write(self.capture,dict(first,status='Running'));e.record(state,self.capture)
        before=(state/'ledger.json').read_bytes()
        for invalid in [dict(first,candidate_id='repeat_1'),dict(first,account='')]:
            write(self.capture,invalid)
            with self.assertRaises(ValueError):e.record(state,self.capture)
            self.assertEqual((state/'ledger.json').read_bytes(),before)
        write(self.capture,dict(first,status='Failed'));e.record(state,self.capture)
        retry=dict(first,submission_id=2001);write(self.capture,retry)
        self.assertEqual(e.record(state,self.capture)['submission_status'],'Finished')
        self.assertTrue(e.record(state,self.capture,retry_failed=True)['already_recorded'])
        _,_,ledger=e.open_state(state)
        self.assertEqual([r['status'] for r in ledger['records']],['Failed','Finished'])
        result=e.export(state)
        self.assertEqual(result['test_submission_count'],2)
        self.assertEqual(result['test_finished_submission_count'],1)
        self.assertEqual(result['distinct_submitted_contents'],1)
        self.assertEqual(result['repeated_content_submission_count'],1)
        # A further completed attempt is retained and exported as this candidate's latest result.
        write(self.capture,dict(first,submission_id=2002));e.record(state,self.capture)
        result=e.export(state)
        self.assertEqual(result['test_submission_count'],3)
        self.assertEqual(result['test_finished_submission_count'],2)
        self.assertEqual(result['scored'],1)
        self.assertEqual(result['ranking'][0]['submission_id'],2002)

    def test_distinct_contents_can_keep_the_same_filename(self):
        manifest=e.read_json(self.input)
        directory=self.root/'other-directory';directory.mkdir()
        other=directory/'candidate.zip'
        with zipfile.ZipFile(other,'w') as archive:
            archive.writestr('sequence.txt','1,2,0,0,11,11,-1,-1,-1,-1\n')
        manifest['candidates'].append(dict(id='other',archive=str(other)))
        path=self.root/'same-name.json';write(path,manifest)
        state=self.root/'same-name';prepared=e.prepare(path,state)
        self.assertEqual(prepared['unique_contents'],2)
        for cid,sid in [('candidate',4001),('other',4002)]:
            write(self.capture,self.finished_capture(cid,sid));e.record(state,self.capture)
        exported=e.export(state)
        self.assertEqual(exported['scored'],2)
        self.assertEqual(exported['independent_scored'],2)

    def test_repeat_mode_mixed_unique_and_duplicate_contents_are_counted(self):
        path,state,_=self.repeat_fixture(2)
        manifest=e.read_json(path)
        other=self.root/'other.zip'
        with zipfile.ZipFile(other,'w') as archive:
            archive.writestr('sequence.txt','1,2,0,0,11,11,-1,-1,-1,-1\n')
        manifest['candidates'].append(dict(id='other',archive=str(other)))
        mixed_path=self.root/'mixed.json';write(mixed_path,manifest)
        mixed_state=self.root/'mixed-state';prepared=e.prepare(mixed_path,mixed_state)
        self.assertEqual(prepared['unique_contents'],2)
        self.assertEqual(prepared['duplicate_content_candidates'],1)
        for i,cid in enumerate(['repeat_0','repeat_1','other']):
            write(self.capture,dict(self.finished_capture(cid,3000+i),filename='other.zip' if cid=='other' else 'candidate.zip'))
            e.record(mixed_state,self.capture)
        exported=e.export(mixed_state)
        self.assertEqual(exported['test_submission_count'],3)
        self.assertEqual(exported['distinct_scored_contents'],2)
        self.assertEqual(exported['independent_scored'],2)


if __name__=='__main__':unittest.main()
