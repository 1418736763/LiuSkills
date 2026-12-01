"""Local regression coverage; all fixtures and ledgers use temporary directories."""
import hashlib
import copy
import json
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
        with self.assertRaises(ValueError):e.record(self.state,self.capture)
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

    def page_fixture(self):
        manifest=e.read_json(self.input)
        manifest.update(competition_url='https://www.codabench.org/competitions/10049/',
                        benchmark='MOT17',split='test',phase='Testing Phase',
                        metrics=['HOTA'],tie_breakers=[])
        write(self.input,manifest)
        target=self.root/'page-ledger';e.prepare(self.input,target)
        capture=dict(self.base,competition_url=manifest['competition_url'],website_phase='Testing Phase',
            ui_display_scores={'HOTA':'64.6'},scores={'HOTA':64.6},
            submitted_metadata={'method_name':'user-selected-name','speed_hz':12,
                                'source':'user_provided_not_measured_FPS'},
            page_scores=dict(parser='mot17_hota_row_v1',submission_id=1234,
                filename='candidate.zip',status='Finished',HOTA='64.6',
                raw_row='1234\n candidate.zip\t2026-11-26 15:05\tFinished\n64.6\n'))
        return target,capture

    def test_page_HOTA_record_export_and_idempotence(self):
        target,capture=self.page_fixture()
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
        for field,value in [('submission_id',5678),('filename','other.zip'),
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


if __name__=='__main__':unittest.main()
