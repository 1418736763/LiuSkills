"""Offline regressions for distinct result packages by default."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
import zipfile

import evaluation_ledger as e


MISSING = object()


class UniqueUploadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.packages = {}
        for name, content, compression in [
                ('original', '1,1,0,0,10,10,-1,-1,-1,-1\n', zipfile.ZIP_STORED),
                ('renamed', '1,1,0,0,10,10,-1,-1,-1,-1\n', zipfile.ZIP_DEFLATED),
                ('different', '1,2,0,0,11,11,-1,-1,-1,-1\n', zipfile.ZIP_DEFLATED)]:
            path = self.root / (name + '.zip')
            with zipfile.ZipFile(path, 'w', compression=compression) as archive:
                archive.writestr('sequence.txt', content)
            self.packages[name] = path
        self.serial = 0
        self.log = ("BENCHMARK: DanceTrack\nSPLIT_TO_EVAL: test\non 1 sequence(s)\n"
                    "Scores: {'HOTA': 72.1}\nScoring complete\n")

    def write(self, path, value):
        path.write_text(json.dumps(value), encoding='utf-8')
        return path

    def fixture(self, packages=('original', 'renamed'), repeat=MISSING):
        self.serial += 1
        directory = self.root / ('fixture-' + str(self.serial))
        directory.mkdir()
        manifest = dict(competition_url='https://www.codabench.org/competitions/123/',
            benchmark='DanceTrack', split='test', expected_sequences=1,
            expected_members=['sequence.txt'], metrics=['HOTA'], primary_metric='HOTA',
            tie_breakers=[], candidates=[dict(id=name, archive=str(self.packages[name])) for name in packages])
        if repeat is not MISSING:
            manifest['repeat_test'] = repeat
        source = self.write(directory / 'input.json', manifest)
        state = directory / 'state'
        e.prepare(source, state)
        return directory, state

    def intent(self, directory, candidate, attempt='attempt1', account='account-one'):
        return self.write(directory / (candidate + '-' + attempt + '.json'), dict(
            competition_url='https://www.codabench.org/competitions/123/',
            candidate_id=candidate, filename=self.packages[candidate].name, account=account,
            observed_at='2026-12-23T18:00:00+08:00', upload_attempt_id=attempt,
            prior_submission_ids=[]))

    def begin(self, directory, state, candidate, attempt='attempt1', account='account-one'):
        return e.begin_upload(state, self.intent(directory, candidate, attempt, account))

    def record(self, directory, state, candidate, submission, status='Submitted', **extra):
        capture = dict(competition_url='https://www.codabench.org/competitions/123/',
            candidate_id=candidate, filename=self.packages[candidate].name, account='account-one',
            observed_at='2026-12-23T18:01:00+08:00', submission_id=submission, status=status)
        capture.update(extra)
        return e.record(state, self.write(directory / 'capture.json', capture))

    def attempt_path(self, state, candidate, attempt='attempt1'):
        return state / 'upload_attempts' / candidate / (attempt + '.json')

    def test_distinct_content_packages_each_reserve_and_record(self):
        directory, state = self.fixture(('original', 'different'))
        for candidate, submission in [('original', 2001), ('different', 2002)]:
            self.assertTrue(self.begin(directory, state, candidate)['upload_reserved'])
            self.record(directory, state, candidate, submission, upload_attempt_id='attempt1')
        records = e.read_json(state / 'ledger.json')['records']
        self.assertEqual({record['submission_id'] for record in records}, {2001, 2002})
        self.assertEqual(len(records), 2)

    def test_renaming_or_recompressing_is_not_a_different_result_package(self):
        self.assertNotEqual(e.sha(self.packages['original']), e.sha(self.packages['renamed']))
        directory, state = self.fixture()
        manifest = e.read_json(state / 'manifest.json')
        first, duplicate = manifest['candidates']
        self.assertEqual(first['content_sha256'], duplicate['content_sha256'])
        self.assertEqual(duplicate['same_as'], 'original')
        with self.assertRaises(ValueError):
            self.begin(directory, state, 'renamed')
        self.assertFalse(self.attempt_path(state, 'renamed').exists())
        self.assertEqual(e.read_json(state / 'ledger.json')['records'], [])

    def test_disabled_repeat_values_do_not_allow_alias_upload(self):
        for value in [False, None, {'enabled': False}]:
            with self.subTest(repeat=value):
                directory, state = self.fixture(repeat=value)
                with self.assertRaises(ValueError):
                    self.begin(directory, state, 'renamed')
                self.assertFalse(self.attempt_path(state, 'renamed').exists())

    def test_explicit_repeat_mode_allows_same_content_as_separate_candidates(self):
        for value in [True, {'enabled': True}]:
            with self.subTest(repeat=value):
                directory, state = self.fixture(repeat=value)
                for candidate, submission in [('original', 2001), ('renamed', 2002)]:
                    self.assertTrue(self.begin(directory, state, candidate)['upload_reserved'])
                    self.record(directory, state, candidate, submission, upload_attempt_id='attempt1')
                self.assertEqual(len(e.read_json(state / 'ledger.json')['records']), 2)

    def test_default_received_content_cannot_be_uploaded_again_even_on_another_account(self):
        directory, state = self.fixture(('original',))
        self.begin(directory, state, 'original')
        self.record(directory, state, 'original', 2001, upload_attempt_id='attempt1')
        for account in ['account-one', 'account-two']:
            with self.subTest(account=account), self.assertRaises(ValueError):
                self.begin(directory, state, 'original', attempt='attempt2', account=account)
        self.assertFalse(self.attempt_path(state, 'original', 'attempt2').exists())

    def test_existing_record_without_reservation_still_blocks_new_default_upload(self):
        directory, state = self.fixture(('original',))
        self.record(directory, state, 'original', 2001)
        with self.assertRaises(ValueError):
            self.begin(directory, state, 'original', account='account-two')
        self.assertFalse(self.attempt_path(state, 'original').exists())

    def test_historical_alias_record_blocks_representative_content_upload(self):
        directory, state = self.fixture()
        # record preserves a real submission even if it came from an older workflow.
        self.record(directory, state, 'renamed', 2001)
        with self.assertRaises(ValueError):
            self.begin(directory, state, 'original')
        self.assertFalse(self.attempt_path(state, 'original').exists())

    def test_historical_alias_reservations_block_same_content_under_other_candidate(self):
        for status in ['intent', 'uncertain', 'received']:
            with self.subTest(status=status):
                directory, state = self.fixture()
                path = self.attempt_path(state, 'renamed')
                path.parent.mkdir(parents=True)
                capture = e.read_json(self.intent(directory, 'renamed'))
                capture.update(status=status, archive_sha256=e.sha(self.packages['renamed']))
                if status == 'received':
                    capture['submission_id'] = 2001
                self.write(path, capture)
                with self.assertRaises(ValueError):
                    self.begin(directory, state, 'original', account='account-two')
                self.assertFalse(self.attempt_path(state, 'original').exists())

    def test_recording_real_duplicate_ids_remains_allowed_but_does_not_authorize_upload(self):
        directory, state = self.fixture()
        self.record(directory, state, 'original', 2001, status='Finished')
        self.record(directory, state, 'renamed', 2002, status='Finished')
        self.record(directory, state, 'renamed', 2002, status='Finished', raw_log=self.log)
        records = e.read_json(state / 'ledger.json')['records']
        self.assertEqual(len(records), 2)
        self.assertEqual(records[1]['score_status'], 'verified')
        with self.assertRaises(ValueError):
            self.begin(directory, state, 'original')

    def test_existing_repeat_ledger_can_receive_missing_evidence_and_retry_explicitly(self):
        directory, state = self.fixture(('original',), repeat=True)
        self.begin(directory, state, 'original')
        self.record(directory, state, 'original', 2001, status='Finished', upload_attempt_id='attempt1')
        self.record(directory, state, 'original', 2001, status='Finished', raw_log=self.log)
        self.assertEqual(e.read_json(state / 'ledger.json')['records'][0]['score_status'], 'verified')
        self.assertTrue(self.begin(directory, state, 'original', attempt='attempt2')['upload_reserved'])

    def parallel_reservations(self, directory, state, candidates):
        paths = [self.intent(directory, candidate) for candidate in candidates]
        barrier = threading.Barrier(len(paths))

        def reserve(path):
            barrier.wait(timeout=10)
            for _ in range(100):
                try:
                    e.begin_upload(state, path)
                    return True
                except ValueError as exc:
                    if 'Another operation holds' not in str(exc):
                        return False
                    time.sleep(0.002)
            raise AssertionError('Local ledger lock did not become available')

        with ThreadPoolExecutor(max_workers=len(paths)) as pool:
            return list(pool.map(reserve, paths))

    def test_concurrent_same_content_candidates_reserve_only_one_upload_by_default(self):
        directory, state = self.fixture()
        result = self.parallel_reservations(directory, state, ['original', 'renamed'])
        self.assertEqual(result.count(True), 1)
        self.assertEqual(len(list((state / 'upload_attempts').glob('*/*.json'))), 1)

    def test_concurrent_distinct_content_candidates_can_both_reserve(self):
        directory, state = self.fixture(('original', 'different'))
        result = self.parallel_reservations(directory, state, ['original', 'different'])
        self.assertEqual(result, [True, True])


if __name__ == '__main__':
    unittest.main()
