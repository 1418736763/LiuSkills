"""Offline upload lifecycle regressions; fixtures never contact a website."""
import copy
import csv
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile

import evaluation_ledger as e


def write(path, value):
    path.write_text(json.dumps(value), encoding='utf-8')


class UploadLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.archive = self.root / 'candidate.zip'
        with zipfile.ZipFile(self.archive, 'w') as archive:
            archive.writestr('sequence.txt', '1,1,0,0,10,10,-1,-1,-1,-1\n')
        self.manifest = self.root / 'input.json'
        write(self.manifest, dict(
            competition_url='https://www.codabench.org/competitions/123/',
            benchmark='DanceTrack', split='test', expected_sequences=1,
            expected_members=['sequence.txt'], metrics=['HOTA'],
            primary_metric='HOTA', tie_breakers=[], repeat_test=True,
            candidates=[dict(id='candidate', archive=str(self.archive))]))
        self.state = self.root / 'state'
        e.prepare(self.manifest, self.state)
        self.capture = self.root / 'capture.json'
        self.base = dict(
            competition_url='https://www.codabench.org/competitions/123/',
            candidate_id='candidate', filename='candidate.zip', account='test-account',
            observed_at='2026-12-23T01:00:00+08:00')
        self.log = ("BENCHMARK: DanceTrack\nSPLIT_TO_EVAL: test\non 1 sequence(s)\n"
                    "Scores: {'HOTA': 72.1}\nScoring complete\n")

    def intent(self, attempt='attempt1', **changes):
        capture = dict(self.base, upload_attempt_id=attempt, prior_submission_ids=[])
        capture.update(changes)
        path = self.root / (attempt + '-intent.json')
        write(path, capture)
        return path

    def begin(self, attempt='attempt1', **changes):
        return e.begin_upload(self.state, self.intent(attempt, **changes))

    def attempt(self, attempt='attempt1'):
        return e.read_json(self.state / 'upload_attempts' / 'candidate' / (attempt + '.json'))

    def record(self, status='Submitted', submission=1234, **changes):
        capture = dict(self.base, status=status, submission_id=submission)
        capture.update(changes)
        write(self.capture, capture)
        return e.record(self.state, self.capture)

    def records(self):
        return e.read_json(self.state / 'ledger.json')['records']

    def test_begin_is_durable_and_same_attempt_cannot_be_sent_twice(self):
        result = self.begin()
        self.assertEqual(result['status'], 'PASS')
        self.assertEqual(result['upload_attempt_id'], 'attempt1')
        path = self.state / 'upload_attempts' / 'candidate' / 'attempt1.json'
        before = path.read_bytes()
        self.assertEqual(self.attempt()['status'], 'intent')
        with self.assertRaises(ValueError):
            self.begin()
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.records(), [])

    def test_unresolved_intent_blocks_new_attempt_even_on_another_account(self):
        self.begin()
        for account in ['test-account', 'another-account']:
            with self.subTest(account=account), self.assertRaises(ValueError):
                self.begin('attempt2', account=account)
        self.assertFalse((self.state / 'upload_attempts' / 'candidate' / 'attempt2.json').exists())

    def test_uncertain_attempt_is_durable_and_blocks_resubmission(self):
        self.begin()
        e.mark_uncertain(self.state, 'candidate', 'attempt1', 'Upload timed out after sending')
        attempt = self.attempt()
        self.assertEqual(attempt['status'], 'uncertain')
        self.assertEqual(attempt['error'], 'Upload timed out after sending')
        for attempt_id in ['attempt1', 'attempt2']:
            with self.subTest(attempt_id=attempt_id), self.assertRaises(ValueError):
                self.begin(attempt_id)

    def test_explicit_received_id_resolves_attempt_and_allows_next_attempt(self):
        self.begin()
        self.record(upload_attempt_id='attempt1')
        attempt = self.attempt()
        self.assertEqual(attempt['status'], 'received')
        self.assertEqual(attempt['submission_id'], 1234)
        with self.assertRaises(ValueError):
            self.begin()
        self.assertEqual(self.begin('attempt2')['status'], 'PASS')

    def test_received_attempt_cannot_bind_a_second_number_or_become_uncertain(self):
        self.begin()
        self.record(upload_attempt_id='attempt1')
        with self.assertRaises(ValueError):
            self.record(submission=1235, upload_attempt_id='attempt1')
        e.mark_uncertain(self.state, 'candidate', 'attempt1', 'Late timeout report')
        self.assertEqual(self.attempt()['status'], 'received')
        self.assertEqual(self.attempt()['submission_id'], 1234)
        self.assertEqual(len(self.records()), 1)

    def test_saved_receipt_recovers_an_interrupted_ledger_write_without_reupload(self):
        self.begin()
        original_write = e.write_atomic

        def interrupted_write(path, raw):
            if Path(path) == self.state / 'ledger.json':
                raise OSError('Simulated interruption before ledger replacement')
            return original_write(path, raw)

        with patch.object(e, 'write_atomic', side_effect=interrupted_write):
            with self.assertRaises(OSError):
                self.record('Finished', upload_attempt_id='attempt1')
        self.assertEqual(self.records(), [])
        receipt = self.state / 'received' / 'candidate_1234.json'
        self.assertEqual(e.read_json(receipt)['submission_id'], 1234)
        with self.assertRaises(ValueError):
            self.begin('attempt2')
        e.record(self.state, receipt)
        self.assertEqual(self.records()[0]['score_status'], 'pending_evidence')
        self.assertEqual(self.attempt()['status'], 'received')
        self.assertEqual(self.begin('attempt2')['status'], 'PASS')

    def test_unrecorded_receipt_without_attempt_still_blocks_new_upload(self):
        received = self.state / 'received'
        received.mkdir()
        write(received / 'candidate_1234.json', dict(self.base, status='Finished', submission_id=1234))
        with self.assertRaises(ValueError):
            self.begin()
        self.assertEqual(self.records(), [])

    def test_interrupted_verified_receipt_preserves_relative_log_location(self):
        self.begin()
        (self.root / 'scoring.txt').write_text(self.log, encoding='utf-8')
        original_write = e.write_atomic

        def interrupted_write(path, raw):
            if Path(path) == self.state / 'ledger.json':
                raise OSError('Simulated ledger replacement interruption')
            return original_write(path, raw)

        with patch.object(e, 'write_atomic', side_effect=interrupted_write):
            with self.assertRaises(OSError):
                self.record('Finished', upload_attempt_id='attempt1', log_path='scoring.txt')
        receipt = self.state / 'received' / 'candidate_1234.json'
        e.record(self.state, receipt)
        self.assertEqual(self.records()[0]['score_status'], 'verified')
        self.assertEqual(self.records()[0]['scores'], {'HOTA': 72.1})
        self.assertEqual(self.attempt()['status'], 'received')

    def test_interrupted_verified_receipt_preserves_relative_artifact_location(self):
        self.begin()
        downloaded = self.root / 'download.zip'
        with zipfile.ZipFile(downloaded, 'w') as archive:
            archive.writestr('scores.txt', 'HOTA: 72.1000\n')
            archive.writestr('metadata', 'elapsedTime: 1.0\nexitCode: 0\ningestionElapsedTime: null\ningestionExitCode: null\n')
        with zipfile.ZipFile(downloaded) as archive:
            members = {name: hashlib.sha256(archive.read(name)).hexdigest() for name in archive.namelist()}
        artifact = dict(path='download.zip', sha256=e.sha(downloaded),
                        parser='key_value_scores_txt_v1', score_member='scores.txt', member_sha256=members)
        original_write = e.write_atomic

        def interrupted_write(path, raw):
            if Path(path) == self.state / 'ledger.json':
                raise OSError('Simulated ledger replacement interruption')
            return original_write(path, raw)

        with patch.object(e, 'write_atomic', side_effect=interrupted_write):
            with self.assertRaises(OSError):
                self.record('Finished', upload_attempt_id='attempt1', artifact=artifact, website_phase='Observed test phase')
        receipt = self.state / 'received' / 'candidate_1234.json'
        e.record(self.state, receipt)
        self.assertEqual(self.records()[0]['score_status'], 'verified')
        self.assertEqual(self.records()[0]['scores_text'], {'HOTA': '72.1000'})

    def test_new_number_is_automatically_bound_after_uncertain_upload(self):
        self.begin(prior_submission_ids=[1200])
        e.mark_uncertain(self.state, 'candidate', 'attempt1', 'No response')
        self.record(submission=1234)
        self.assertEqual(self.attempt()['status'], 'received')
        self.assertEqual(self.attempt()['submission_id'], 1234)
        self.assertEqual(self.records()[0]['upload_attempt_id'], 'attempt1')

    def test_historical_number_does_not_resolve_current_attempt(self):
        self.begin(prior_submission_ids=[1200])
        self.record(submission=1200)
        self.assertEqual(self.attempt()['status'], 'intent')
        with self.assertRaises(ValueError):
            self.begin('attempt2')

    def test_other_account_record_does_not_resolve_current_attempt(self):
        self.begin()
        self.record(account='other-account')
        self.assertEqual(self.attempt()['status'], 'intent')
        with self.assertRaises(ValueError):
            self.begin('attempt2', account='other-account')

    def test_explicit_attempt_rejects_prior_number_and_wrong_account(self):
        self.begin(prior_submission_ids=[1200])
        for changes in [dict(submission=1200), dict(account='other-account')]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.record(upload_attempt_id='attempt1', **changes)
        self.assertEqual(self.records(), [])
        self.assertEqual(self.attempt()['status'], 'intent')

    def test_concurrent_begins_allow_exactly_one_unresolved_attempt(self):
        paths = [self.intent('attempt1'), self.intent('attempt2')]
        barrier = threading.Barrier(2)

        def begin(path):
            barrier.wait(timeout=10)
            try:
                e.begin_upload(self.state, path)
            except ValueError:
                return False
            return True

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(begin, paths))
        self.assertEqual(results.count(True), 1)
        attempts = list((self.state / 'upload_attempts' / 'candidate').glob('*.json'))
        self.assertEqual(len(attempts), 1)
        self.assertEqual(e.read_json(attempts[0])['status'], 'intent')

    def test_finished_without_evidence_is_received_but_unscored(self):
        self.begin()
        self.record('Finished', upload_attempt_id='attempt1', ui_display_scores={'HOTA': '72.10'})
        record = self.records()[0]
        self.assertEqual(record['status'], 'Finished')
        self.assertEqual(record['score_status'], 'pending_evidence')
        self.assertNotIn('scores', record)
        self.assertNotIn('evidence_file', record)
        self.assertEqual(self.attempt()['status'], 'received')
        result = e.export(self.state)
        self.assertEqual(result['received_submission_count'], 1)
        self.assertEqual(result['verified_submission_count'], 0)
        self.assertEqual(result['pending_evidence_submission_ids'], [1234])
        self.assertEqual(result['test_finished_submission_count'], 1)
        self.assertEqual(result['test_scored_submission_count'], 0)
        self.assertEqual(result['scored'], 0)
        self.assertEqual(result['ranking'], [])
        with (self.state / 'evaluation.csv').open(encoding='utf-8-sig', newline='') as stream:
            row = next(csv.DictReader(stream))
        self.assertEqual(row['submission_id'], '1234')
        self.assertEqual(row['HOTA'], '')

    def test_pending_finished_survives_old_status_and_missing_log_refresh(self):
        self.record('Finished')
        for state in ['Submitted', 'Running', 'Finished']:
            self.record(state)
            record = self.records()[0]
            self.assertEqual(record['status'], 'Finished')
            self.assertEqual(record['score_status'], 'pending_evidence')
            self.assertEqual(record['submission_id'], 1234)
        self.assertEqual(len(self.records()), 1)

    def test_pending_finished_upgrades_with_evidence_and_is_idempotent(self):
        self.record('Finished')
        self.record('Finished', raw_log=self.log)
        record = self.records()[0]
        self.assertEqual(record['score_status'], 'verified')
        self.assertEqual(record['scores'], {'HOTA': 72.1})
        self.assertTrue((self.state / record['evidence_file']).is_file())
        baseline = (self.state / 'ledger.json').read_bytes()
        self.assertTrue(self.record('Finished', raw_log=self.log)['already_recorded'])
        self.assertEqual((self.state / 'ledger.json').read_bytes(), baseline)
        result = e.export(self.state)
        self.assertEqual(result['received_submission_count'], 1)
        self.assertEqual(result['verified_submission_count'], 1)
        self.assertEqual(result['pending_evidence_submission_ids'], [])
        self.assertEqual(result['test_scored_submission_count'], 1)

    def test_bad_evidence_cannot_erase_pending_finished(self):
        self.record('Finished')
        baseline = (self.state / 'ledger.json').read_bytes()
        for changes in [dict(raw_log='not a completed scoring log'),
                        dict(raw_log=self.log, artifact={}), dict(raw_log=None)]:
            with self.subTest(changes=changes), self.assertRaises((ValueError, TypeError)):
                self.record('Finished', **changes)
            self.assertEqual((self.state / 'ledger.json').read_bytes(), baseline)

    def test_verified_result_cannot_be_downgraded_by_missing_evidence(self):
        self.record('Finished', raw_log=self.log)
        baseline = (self.state / 'ledger.json').read_bytes()
        for status in ['Submitted', 'Running', 'Finished']:
            self.record(status)
            self.assertEqual((self.state / 'ledger.json').read_bytes(), baseline)
        self.assertEqual(self.records()[0]['score_status'], 'verified')

    def test_legacy_finished_without_score_status_stays_verified(self):
        self.record('Finished', raw_log=self.log)
        ledger = e.read_json(self.state / 'ledger.json')
        legacy = copy.deepcopy(ledger['records'][0])
        legacy.pop('score_status', None)
        ledger['records'] = [legacy]
        write(self.state / 'ledger.json', ledger)
        baseline = (self.state / 'ledger.json').read_bytes()
        result = e.export(self.state)
        self.assertEqual(result['verified_submission_count'], 1)
        self.assertEqual(result['pending_evidence_submission_ids'], [])
        self.assertEqual(result['scored'], 1)
        self.assertEqual(result['ranking'][0]['scores'], {'HOTA': 72.1})
        self.assertTrue(self.record('Finished', raw_log=self.log)['already_recorded'])
        self.record('Finished')
        self.record('Submitted')
        self.assertEqual((self.state / 'ledger.json').read_bytes(), baseline)


if __name__ == '__main__':
    unittest.main()
