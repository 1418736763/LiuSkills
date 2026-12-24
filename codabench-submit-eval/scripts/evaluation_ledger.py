"""Local Codabench UI evidence ledger. No network, browser, or credentials code."""
from __future__ import annotations

import argparse
import ast
import csv
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import tempfile
from urllib.parse import urlsplit
import zipfile


SCHEMA = 'codabench-ui-evaluation-v1'
SOURCE = 'codabench_ui_logs'
ARTIFACT_SOURCE = 'codabench_downloaded_artifact'
PAGE_SOURCE = 'codabench_page_scores'
STATES = {'Submitting', 'Submitted', 'Running', 'Finished', 'Failed', 'Cancelled'}
EVIDENCE_FIELDS = ('log_path', 'raw_log', 'artifact', 'page_scores')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8')


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def write_atomic(path, raw):
    path = Path(path)
    if path.exists() and path.read_bytes() == raw:
        return
    fd, temporary = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def relative_file(parent, value):
    require(isinstance(value, str) and value.strip(), 'Missing file path')
    path = Path(value)
    return (parent / path).resolve() if not path.is_absolute() else path.resolve()


def competition_url(value):
    require(isinstance(value, str), 'Missing competition URL')
    parts = urlsplit(value)
    require(parts.scheme == 'https' and parts.hostname and not parts.username and not parts.password,
            'Expected HTTPS competition URL without credentials')
    require(re.fullmatch(r'/competitions/\d+/?', parts.path) is not None,
            'Use the stable /competitions/<id>/ URL')
    require(not parts.query and not parts.fragment, 'Competition URL must not contain query or fragment')
    return parts._replace(path=parts.path.rstrip('/') + '/').geturl()


def inspect_zip(path, expected_members=None, expected_sequences=None):
    members = {}
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        require(infos and len({i.filename for i in infos}) == len(infos), 'Empty or duplicate ZIP members')
        require(archive.testzip() is None, 'ZIP CRC failed')
        for info in infos:
            name = info.filename
            rel = PurePosixPath(name)
            require(not rel.is_absolute() and '..' not in rel.parts and '\\' not in name and ':' not in name,
                    'Unsafe ZIP member path')
            require(not info.is_dir(), 'ZIP must contain result files, without directory entries')
            if expected_sequences is not None:
                require(len(rel.parts) == 1 and name.endswith('.txt'), 'Expected flat sequence TXT files')
            members[name] = hashlib.sha256(archive.read(info)).hexdigest()
    if expected_members is not None:
        require(set(members) == set(expected_members), 'ZIP member names differ from expected_members')
    if expected_sequences is not None:
        require(len(members) == expected_sequences, 'ZIP sequence count differs')
    return dict(archive_sha256=sha(path), member_sha256=dict(sorted(members.items())),
                content_sha256=digest(dict(sorted(members.items()))), bytes=Path(path).stat().st_size)


def normalize_manifest(path):
    path = Path(path).resolve()
    data = read_json(path)
    metrics = data.get('metrics', ['HOTA', 'DetA', 'AssA', 'MOTA', 'IDF1'])
    require(isinstance(metrics, list) and metrics and all(isinstance(k, str) and k for k in metrics),
            'metrics must be nonempty names')
    require(len(metrics) == len(set(metrics)), 'Duplicate metric names')
    reserved = {'candidate_id', 'filename', 'offline', 'status', 'submission_id', 'account',
                'observed_at', 'source', 'same_as', 'archive_sha256', 'score_status', 'upload_attempt_id'}
    require(not set(metrics) & reserved, 'Metric name conflicts with ledger metadata')
    primary = data.get('primary_metric', 'HOTA' if 'HOTA' in metrics else metrics[0])
    tie = data.get('tie_breakers', [])
    require(primary in metrics and isinstance(tie, list) and all(k in metrics and k != primary for k in tie),
            'Invalid primary metric or tie breakers')
    require(len(tie) == len(set(tie)), 'Duplicate tie breakers')
    count = data.get('expected_sequences')
    require(count is None or (type(count) is int and count > 0), 'Invalid expected sequence count')
    names = data.get('expected_members')
    if names is not None:
        require(isinstance(names, list) and names and all(isinstance(n, str) for n in names), 'Invalid member list')
        require(len(names) == len(set(names)), 'Duplicate expected members')
        require(count is None or len(names) == count, 'Expected member list/count disagree')
    higher = data.get('higher_is_better', True)
    require(type(higher) is bool, 'higher_is_better must be boolean')
    snapshot = dict(schema=SCHEMA, competition_url=competition_url(data.get('competition_url')),
                    metrics=metrics, primary_metric=primary, tie_breakers=tie, higher_is_better=higher,
                    benchmark=data.get('benchmark'), split=data.get('split'), expected_sequences=count,
                    expected_members=names, input_manifest_sha256=sha(path), candidates=[])
    repeat_test = data.get('repeat_test')
    if repeat_test is True:
        repeat_test = {'enabled': True}
    elif repeat_test is False or repeat_test is None:
        repeat_test = None
    else:
        require(isinstance(repeat_test, dict), 'repeat_test must be a boolean, object or null')
        repeat_test = dict(repeat_test)
        require(type(repeat_test.get('enabled', True)) is bool, 'repeat_test.enabled must be boolean')
        # Enabling repeat_test declares a repeat test requested for this task.
        # It permits same-content upload reservations, never unresolved retries.
        if repeat_test.get('enabled', True):
            repeat_test.setdefault('enabled', True)
        else:
            repeat_test = None
    if repeat_test is not None:
        require(not set(metrics) & {'repeat_test', 'content_duplicate_of', 'result_scope'},
                'Metric name conflicts with repeat test metadata')
        snapshot['repeat_test'] = dict(repeat_test)
    if data.get('phase') is not None:
        require(isinstance(data['phase'], str) and data['phase'].strip(), 'Invalid optional phase')
        snapshot['phase'] = data['phase']
    require(isinstance(data.get('candidates'), list) and data['candidates'], 'No candidates')
    ids, contents = set(), {}
    for item in data['candidates']:
        cid = item.get('id')
        require(isinstance(cid, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', cid), 'Invalid candidate id')
        require(cid not in ids, 'Duplicate candidate id')
        ids.add(cid)
        archive = relative_file(path.parent, item.get('archive'))
        offline = item.get('offline', False)
        require(type(offline) is bool, 'offline must be boolean')
        info = inspect_zip(archive, names, count)
        filename = archive.name
        candidate = dict(id=cid, archive=str(archive), filename=filename, offline=offline, **info)
        candidate['same_as'] = contents.get(info['content_sha256'])
        if repeat_test is not None:
            candidate['content_duplicate_of'] = candidate['same_as']
            candidate['same_as'] = None
        contents.setdefault(info['content_sha256'], cid)
        if item.get('config_path'):
            config = relative_file(path.parent, item['config_path'])
            candidate.update(config_path=str(config), config_sha256=sha(config))
        snapshot['candidates'].append(candidate)
    return snapshot


def prepare(manifest, state_dir):
    snapshot = normalize_manifest(manifest)
    state_dir = Path(state_dir).resolve()
    state_dir.mkdir(parents=True, exist_ok=True)
    frozen = state_dir / 'manifest.json'
    ledger_file = state_dir / 'ledger.json'
    if frozen.exists():
        require(read_json(frozen) == snapshot, 'Existing task manifest differs; preserve it')
        require(ledger_file.exists(), 'Existing task has an incomplete ledger; inspect before continuing')
        open_state(state_dir)
    else:
        require(not ledger_file.exists(), 'Existing ledger has no manifest; preserve it')
        write_atomic(frozen, encoded(snapshot))
        write_atomic(ledger_file, encoded(dict(schema=SCHEMA, manifest_sha256=sha(frozen), records=[])))
    result = dict(status='PASS', candidates=len(snapshot['candidates']),
                  unique_contents=len({c['content_sha256'] for c in snapshot['candidates']}))
    if snapshot.get('repeat_test'):
        result.update(repeat_test=True, repeat_test_candidates=len(snapshot['candidates']),
                      duplicate_content_candidates=sum(c['content_duplicate_of'] is not None
                                                       for c in snapshot['candidates']))
    return result


def open_state(state_dir):
    state_dir = Path(state_dir).resolve()
    manifest = read_json(state_dir / 'manifest.json')
    ledger = read_json(state_dir / 'ledger.json')
    require(manifest.get('schema') == ledger.get('schema') == SCHEMA, 'Unknown ledger schema')
    require(ledger['manifest_sha256'] == sha(state_dir / 'manifest.json'), 'Frozen manifest changed')
    return state_dir, manifest, ledger


@contextmanager
def task_lock(state_dir):
    """Serialize local mutations; the OS releases this lock after a crash."""
    with (Path(state_dir) / '.upload-ledger.lock').open('a+b') as stream:
        stream.seek(0, os.SEEK_END)
        if not stream.tell():
            stream.write(b'\0')
            stream.flush()
        stream.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError('Another operation holds this task ledger; retry after it finishes') from exc
        try:
            yield
        finally:
            stream.seek(0)
            if os.name == 'nt':
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def upload_attempt_path(state_dir, candidate_id, attempt_id):
    for value in (candidate_id, attempt_id):
        require(isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', value),
                'Invalid candidate or upload attempt id')
    return Path(state_dir) / 'upload_attempts' / candidate_id / (attempt_id + '.json')


def require_distinct_upload(state_dir, manifest, ledger, candidate):
    """Default uploads use unique result contents, regardless of ZIP filename."""
    if manifest.get('repeat_test'):
        return
    require(not candidate.get('same_as'),
            'Duplicate result contents: reuse the representative candidate or provide a different package. '
            'Enable repeat_test only for an explicitly requested repeat test')
    related = {c['id'] for c in manifest['candidates']
               if c['content_sha256'] == candidate['content_sha256']}
    require(not any(r['candidate_id'] in related for r in ledger['records']),
            'These result contents already have a submission; follow its ID or provide a different package. '
            'A same-content upload requires an explicitly requested repeat_test')
    for path in (Path(state_dir) / 'upload_attempts').glob('*/*.json'):
        previous = read_json(path)
        require(previous.get('candidate_id') not in related
                and previous.get('content_sha256') != candidate['content_sha256'],
                'These result contents already have an upload attempt; reconcile/follow it instead of uploading again. '
                'A received attempt can be repeated only for an explicitly requested repeat_test')
    for path in (Path(state_dir) / 'received').glob('*.json'):
        require(read_json(path).get('candidate_id') not in related,
                'These result contents have a saved received capture; record/follow its ID instead of uploading again')


def begin_upload(state_dir, capture_path):
    """Reserve one browser upload durably before invoking the upload control."""
    with task_lock(state_dir):
        state_dir, manifest, ledger = open_state(state_dir)
        capture = read_json(capture_path)
        require(competition_url(capture.get('competition_url')) == manifest['competition_url'], 'Wrong competition')
        candidate = next((c for c in manifest['candidates'] if c['id'] == capture.get('candidate_id')), None)
        require(candidate is not None, 'Unknown candidate id')
        require(capture.get('filename') == candidate['filename'], 'Candidate/filename mismatch')
        require(sha(candidate['archive']) == candidate['archive_sha256'], 'Local result ZIP changed')
        account = capture.get('account')
        require(isinstance(account, str) and account.strip(), 'Missing actual UI account username')
        timestamp = capture.get('observed_at')
        require(isinstance(timestamp, str) and datetime.fromisoformat(timestamp.replace('Z', '+00:00')).utcoffset() is not None,
                'Include an upload timestamp with timezone')
        if capture.get('website_phase') is not None:
            require(not manifest.get('phase') or capture['website_phase'] == manifest['phase'], 'Wrong upload phase')
        prior = capture.get('prior_submission_ids')
        require(isinstance(prior, list) and all(type(sid) is int and sid > 0 for sid in prior),
                'Provide prior_submission_ids from the loaded submission table (empty list allowed)')
        path = upload_attempt_path(state_dir, candidate['id'], capture.get('upload_attempt_id'))
        require(not path.exists(), 'Upload attempt already exists; reconcile it instead of repeating the upload')
        for previous in path.parent.glob('*.json'):
            require(read_json(previous).get('status') == 'received',
                    'Candidate has an unresolved upload; reconcile it before starting another attempt')
        known = {r['submission_id'] for r in ledger['records'] if r['candidate_id'] == candidate['id']}
        for receipt in (state_dir / 'received').glob(candidate['id'] + '_*.json'):
            accepted = read_json(receipt)
            require(accepted['candidate_id'] != candidate['id'] or accepted['submission_id'] in known,
                    'Candidate has an unrecorded accepted submission; record its saved capture before a new upload')
        require_distinct_upload(state_dir, manifest, ledger, candidate)
        item = dict(capture, competition_url=manifest['competition_url'], archive_sha256=candidate['archive_sha256'],
                    content_sha256=candidate['content_sha256'],
                    prior_submission_ids=sorted(set(prior) | known), status='intent')
        path.parent.mkdir(parents=True, exist_ok=True)
        # The task lock prevents competing reservations; atomic write preserves
        # an existing reservation if the process stops while saving its bytes.
        write_atomic(path, encoded(item))
        return dict(status='PASS', upload_attempt_id=item['upload_attempt_id'], candidate_id=candidate['id'],
                    attempt_path=str(path), upload_reserved=True)


def mark_uncertain(state_dir, candidate_id, upload_attempt_id, error):
    with task_lock(state_dir):
        state_dir, _, _ = open_state(state_dir)
        path = upload_attempt_path(state_dir, candidate_id, upload_attempt_id)
        item = read_json(path)
        if item['status'] == 'received':
            return dict(status='PASS', already_received=True, submission_id=item['submission_id'])
        item.update(status='uncertain', error=str(error), updated_at=datetime.now().astimezone().isoformat())
        write_atomic(path, encoded(item))
        return dict(status='PASS', upload_attempt_id=upload_attempt_id, upload_status='uncertain')


def matching_upload_attempt(state_dir, capture):
    """Bind only a new ID seen under the original candidate and account."""
    cid, aid = capture.get('candidate_id'), capture.get('upload_attempt_id')
    if aid is not None:
        path = upload_attempt_path(state_dir, cid, aid)
        item = read_json(path)
    else:
        directory = upload_attempt_path(state_dir, cid, 'placeholder').parent
        pending = [(p, read_json(p)) for p in directory.glob('*.json')]
        pending = [(p, a) for p, a in pending if a.get('status') in ('intent', 'uncertain')
                   and a.get('account') == capture.get('account')
                   and capture.get('submission_id') not in a['prior_submission_ids']]
        require(len(pending) <= 1, 'Multiple unresolved upload attempts; specify upload_attempt_id')
        if not pending:
            return None
        path, item = pending[0]
    require(item['candidate_id'] == cid and item['account'] == capture.get('account')
            and item['filename'] == capture.get('filename'), 'Upload attempt identity differs')
    require(capture.get('submission_id') not in item['prior_submission_ids'], 'Submission ID predates this upload')
    if item['status'] == 'received':
        require(item['submission_id'] == capture.get('submission_id'), 'Upload attempt is bound to another submission ID')
    return path, item


def verified_scores(record, manifest):
    """Old Finished records have no score_status; keep their verified results."""
    return (record is not None and record.get('status') == 'Finished'
            and record.get('score_status') in (None, 'verified')
            and isinstance(record.get('scores'), dict) and set(record['scores']) == set(manifest['metrics'])
            and bool(record.get('evidence_file')))


def numeric_scores(value, metrics):
    require(isinstance(value, dict) and set(value) == set(metrics), 'Score keys differ from manifest metrics')
    result = {}
    for key in metrics:
        val = value[key]
        require(type(val) in (int, float, str, Decimal), 'Score is not numeric')
        try:
            number = Decimal(str(val))
        except InvalidOperation as exc:
            raise ValueError('Invalid numeric score') from exc
        require(number.is_finite(), 'Nonfinite score')
        result[key] = number
    return result


def parse_scores(log, manifest):
    require(isinstance(log, str) and 'Scoring complete' in log, 'Scoring completion marker is missing')
    matches = re.findall(r'^\s*Scores:\s*(\{[^\r\n]+\})\s*$', log, re.MULTILINE)
    require(len(matches) == 1, 'Expected one final Scores dictionary')
    try:
        scores = numeric_scores(ast.literal_eval(matches[0]), manifest['metrics'])
    except (SyntaxError, TypeError) as exc:
        raise ValueError('Invalid Scores dictionary') from exc
    for field, label in [('benchmark', 'BENCHMARK'), ('split', 'SPLIT_TO_EVAL')]:
        expected = manifest.get(field)
        if expected:
            require(re.search(r'^\s*' + label + r'\s*:\s*' + re.escape(expected) + r'\s*$', log, re.MULTILINE),
                    'Wrong ' + field + ' in scoring log')
    if manifest.get('expected_sequences'):
        require(re.search(r'on\s+' + str(manifest['expected_sequences']) + r'\s+sequence\(s\)', log),
                'Sequence count not confirmed in log')
    return scores


def parse_key_value_scores_txt(text, metrics):
    """Parse the observed SportsMOT scores.txt format, preserving decimal text."""
    require(isinstance(text, str) and text.strip(), 'Empty downloaded scores.txt')
    values = {}
    number = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?'
    for line in text.splitlines():
        require(bool(line.strip()), 'Unexpected blank line in downloaded scores.txt')
        match = re.fullmatch(r'([A-Za-z][A-Za-z0-9_()]*)\s*:\s*(' + number + r')\s*', line)
        require(match is not None, 'Invalid key:value line in downloaded scores.txt')
        key, raw = match.groups()
        require(key not in values, 'Duplicate downloaded score key: ' + key)
        require(Decimal(raw).is_finite(), 'Nonfinite downloaded score')
        values[key] = raw
    require(set(metrics) <= set(values), 'Downloaded scores.txt lacks required metrics')
    return numeric_scores({k: values[k] for k in metrics}, metrics), values


def read_downloaded_artifact(spec, parent, manifest):
    """Read the browser-downloaded, explicitly identified two-member score ZIP."""
    require(isinstance(spec, dict), 'artifact must be an object')
    require(spec.get('parser') == 'key_value_scores_txt_v1', 'Unsupported downloaded artifact parser')
    require(spec.get('score_member') == 'scores.txt', 'Expected the observed scores.txt member')
    path = relative_file(parent, spec.get('path'))
    expected_sha = spec.get('sha256')
    require(isinstance(expected_sha, str) and re.fullmatch(r'[0-9a-f]{64}', expected_sha), 'Missing artifact SHA256')
    require(sha(path) == expected_sha, 'Downloaded artifact SHA256 differs')
    expected_members = spec.get('member_sha256')
    require(isinstance(expected_members, dict) and set(expected_members) == {'scores.txt', 'metadata'},
            'Bind both observed downloaded artifact member hashes')
    members = {}
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        require(len(infos) == 2 and {i.filename for i in infos} == {'scores.txt', 'metadata'},
                'Unexpected downloaded scoring ZIP layout')
        require(archive.testzip() is None and all(not i.is_dir() for i in infos), 'Downloaded scoring ZIP CRC/layout failed')
        for info in infos:
            require(info.file_size <= 10 * 1024 * 1024, 'Unexpected scoring artifact member size')
            raw = archive.read(info)
            actual_sha = hashlib.sha256(raw).hexdigest()
            require(actual_sha == expected_members[info.filename], 'Downloaded artifact member hash differs')
            members[info.filename] = dict(sha256=actual_sha, bytes=len(raw), raw_text=raw.decode('utf-8-sig'))
    metadata = {}
    for line in members['metadata']['raw_text'].splitlines():
        match = re.fullmatch(r'([A-Za-z][A-Za-z0-9_]*)\s*:\s*(null|[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*', line)
        require(match is not None, 'Invalid scoring metadata line')
        key, value = match.groups()
        require(key not in metadata, 'Duplicate scoring metadata key')
        metadata[key] = value
    require(set(metadata) == {'elapsedTime', 'exitCode', 'ingestionElapsedTime', 'ingestionExitCode'},
            'Unexpected observed metadata layout')
    require(metadata['exitCode'] != 'null' and Decimal(metadata['exitCode']) == 0, 'Scoring artifact has nonzero exitCode')
    require(metadata['ingestionExitCode'] == 'null' or Decimal(metadata['ingestionExitCode']) == 0,
            'Scoring artifact has nonzero ingestionExitCode')
    require(metadata['elapsedTime'] != 'null' and Decimal(metadata['elapsedTime']).is_finite() and Decimal(metadata['elapsedTime']) >= 0,
            'Invalid scoring artifact elapsedTime')
    scores, all_score_text = parse_key_value_scores_txt(members['scores.txt']['raw_text'], manifest['metrics'])
    return path, scores, dict(parser=spec['parser'], score_member='scores.txt', sha256=expected_sha,
                             member_sha256={k: v['sha256'] for k, v in members.items()},
                             members=members, metadata=metadata, all_score_text=all_score_text)


MOT_PAGE_PARSERS = {
    'mot17_hota_row_v1': ('MOT17', 'https://www.codabench.org/competitions/10049/'),
    'mot20_hota_row_v1': ('MOT20', 'https://www.codabench.org/competitions/10050/'),
}


def parse_mot17_page_scores(spec, capture, manifest):
    """Keep the original MOT17-only entry point for existing project scripts."""
    require(manifest.get('benchmark') == 'MOT17', 'Expected MOT17')
    return parse_mot_page_scores(spec, capture, manifest)


def parse_mot_page_scores(spec, capture, manifest):
    """Bind a displayed HOTA to the matching competition and Finished row."""
    parser = spec.get('parser') if isinstance(spec, dict) else None
    require(isinstance(parser, str) and parser in MOT_PAGE_PARSERS, 'Unsupported page score parser')
    benchmark, url = MOT_PAGE_PARSERS[parser]
    require(manifest['competition_url'] == url and manifest.get('benchmark') == benchmark
            and manifest.get('split') == 'test' and manifest['metrics'] == ['HOTA'],
            f'{benchmark} page parser requires its test/HOTA-only manifest')
    require(capture.get('website_phase') == manifest.get('phase', 'Testing Phase') == 'Testing Phase',
            f'{benchmark} page evidence needs Testing Phase')
    require(capture.get('status') == spec.get('status') == 'Finished', 'Page row is not Finished')
    require(type(spec.get('submission_id')) is int
            and spec['submission_id'] == capture['submission_id'], 'Page submission ID differs')
    require(spec.get('filename') == capture['filename'], 'Page filename differs')
    raw = spec.get('raw_row')
    require(isinstance(raw, str) and raw.strip(), 'Missing observed page row text')
    # Observed row: ID, ZIP name, date, time, Finished, HOTA, optional action icons.
    tokens = raw.split()
    require(len(tokens) >= 6 and tokens[0] == str(capture['submission_id'])
            and tokens[1] == capture['filename'], 'Raw page row identity differs')
    require(re.fullmatch(r'\d{4}-\d{2}-\d{2}', tokens[2]) is not None
            and re.fullmatch(r'\d{2}:\d{2}(?::\d{2})?', tokens[3]) is not None
            and tokens[4] == 'Finished', 'Raw page row date/status differs')
    shown = spec.get('HOTA')
    require(isinstance(shown, str) and re.fullmatch(r'\d+\.\d', shown) is not None,
            'Expected observed one-decimal HOTA text')
    require(tokens[5] == shown, 'Displayed HOTA disagrees with raw page row')
    parsed = numeric_scores({'HOTA': shown}, ['HOTA'])
    require(Decimal(0) <= parsed['HOTA'] <= Decimal(100), 'HOTA outside percent range')
    if 'ui_display_scores' in capture:
        require(capture['ui_display_scores'] == {'HOTA': shown}, 'UI score text differs from page evidence')
    return parsed


def verify_finished_evidence(evidence, manifest, state_dir=None):
    """Re-verify original evidence according to its recorded kind, without fake logs."""
    if evidence.get('evidence_kind') == 'page_scores' or evidence.get('source') == PAGE_SOURCE:
        require(evidence.get('source') == PAGE_SOURCE and evidence.get('evidence_kind') == 'page_scores',
                'Page evidence kind/source disagree')
        spec = evidence['page_scores']
        scores = parse_mot_page_scores(spec, evidence, manifest)
        require(digest(spec) == evidence['observed_page_sha256'], 'Page evidence SHA differs')
        require(evidence['scores_text'] == {'HOTA': spec['HOTA']}, 'Page score precision text differs')
        return scores
    if evidence.get('evidence_kind') == 'downloaded_artifact' or evidence.get('source') == ARTIFACT_SOURCE:
        require(evidence.get('source') == ARTIFACT_SOURCE and evidence.get('evidence_kind') == 'downloaded_artifact',
                'Downloaded artifact evidence kind/source disagree')
        require(state_dir is not None, 'Downloaded artifact verification needs its state directory')
        _, scores, details = read_downloaded_artifact(evidence['artifact'], Path(state_dir), manifest)
        require(details == evidence['artifact_details'], 'Downloaded artifact raw evidence changed')
        require(evidence['observed_artifact_sha256'] == details['sha256'], 'Artifact evidence binding differs')
        require({k: details['all_score_text'][k] for k in manifest['metrics']} == evidence['scores_text'],
                'Downloaded score precision text differs')
        return scores
    require(evidence.get('source', SOURCE) == SOURCE, 'Unsupported finished evidence source')
    log = evidence['raw_log']
    require(hashlib.sha256(log.encode('utf-8')).hexdigest() == evidence['observed_log_sha256'], 'Raw scoring log SHA differs')
    return parse_scores(log, manifest)


def record(state_dir, capture_path, retry_failed=False):
    with task_lock(state_dir):
        state_dir, _, _ = open_state(state_dir)
        capture = read_json(capture_path)
        attempt = matching_upload_attempt(state_dir, capture)
        result = _record(state_dir, capture_path, retry_failed,
                         attempt[1]['upload_attempt_id'] if attempt is not None else None)
        if attempt is not None:
            path, item = attempt
            item.update(status='received', submission_id=capture['submission_id'],
                        received_at=capture['observed_at'])
            write_atomic(path, encoded(item))
        return result


def _record(state_dir, capture_path, retry_failed=False, upload_attempt_id=None):
    state_dir, manifest, ledger = open_state(state_dir)
    capture_path = Path(capture_path).resolve()
    capture = read_json(capture_path)
    if upload_attempt_id is not None:
        capture['upload_attempt_id'] = upload_attempt_id
    require(competition_url(capture.get('competition_url')) == manifest['competition_url'], 'Wrong competition')
    candidates = {c['id']: c for c in manifest['candidates']}
    cid = capture.get('candidate_id')
    require(cid in candidates, 'Unknown candidate id')
    candidate = candidates[cid]
    require(capture.get('filename') == candidate['filename'], 'Candidate/filename mismatch')
    require(sha(candidate['archive']) == candidate['archive_sha256'], 'Local result ZIP changed')
    if candidate.get('config_path'):
        require(sha(candidate['config_path']) == candidate['config_sha256'], 'Local effective config changed')
    submission = capture.get('submission_id')
    require(type(submission) is int and submission > 0, 'A real positive submission_id is required')
    account = capture.get('account')
    require(isinstance(account, str) and account.strip(), 'Missing actual UI account username')
    state = capture.get('status')
    require(state in STATES, 'Unrecognized UI status')
    timestamp = capture.get('observed_at')
    require(isinstance(timestamp, str), 'Missing UI observation timestamp')
    dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
    require(len(timestamp) == 10 or dt.utcoffset() is not None, 'Include the timestamp timezone')
    phase = capture.get('website_phase')
    if phase is not None:
        require(isinstance(phase, str) and phase.strip(), 'Invalid observed website phase')
        require(not manifest.get('phase') or manifest['phase'] == phase, 'Observed phase differs from frozen manifest')
        for previous in ledger['records']:
            if previous['candidate_id'] == cid and previous.get('website_phase'):
                require(previous['website_phase'] == phase, 'Candidate is already bound to a different UI phase')
    existing = next((r for r in ledger['records'] if r['submission_id'] == submission), None)
    if existing:
        require(existing['candidate_id'] == cid and existing['account'] == account,
                'Submission ID is already bound to another candidate/account')
    # A new real submission ID is a separate attempt; keep earlier attempts as history.
    # retry_failed remains accepted for compatibility with existing callers.
    item = dict(candidate_id=cid, filename=candidate['filename'], submission_id=submission,
                account=account, status=state, observed_at=timestamp, source=SOURCE,
                archive_sha256=candidate['archive_sha256'], score_status='not_ready')
    if manifest.get('repeat_test'):
        item.update(repeat_test=manifest['repeat_test'],
                    content_duplicate_of=candidate['content_duplicate_of'],
                    result_scope='repeat_upload_test_not_independent_method')
    for extra in ['website_time', 'website_phase', 'ui_display_scores', 'score_source_precision',
                  'submitted_metadata', 'score_limitations', 'upload_attempt_id']:
        if extra in capture:
            item[extra] = capture[extra]
        elif existing and extra in existing:
            # Status refreshes may omit UI context; never erase an already observed binding.
            item[extra] = existing[extra]
    evidence_count = sum(k in capture for k in EVIDENCE_FIELDS)
    if state == 'Finished' and not evidence_count:
        item.update(score_status='pending_evidence')
    if state == 'Finished' and evidence_count:
        require(evidence_count == 1,
                'Provide exactly one log_path, raw_log, downloaded artifact, or page_scores')
        artifact_path = None
        page_spec = capture.get('page_scores')
        if 'page_scores' in capture:
            parsed = parse_mot_page_scores(page_spec, item, manifest)
            item.update(source=PAGE_SOURCE, evidence_kind='page_scores',
                        observed_page_sha256=digest(page_spec), scores_text={'HOTA': page_spec['HOTA']},
                        score_source_precision=1)
        elif capture.get('artifact'):
            require(isinstance(item.get('website_phase'), str) and item['website_phase'].strip(),
                    'Record the actual UI phase for downloaded artifact scope binding')
            artifact_path, parsed, details = read_downloaded_artifact(capture['artifact'], capture_path.parent, manifest)
            item.update(source=ARTIFACT_SOURCE, evidence_kind='downloaded_artifact',
                        observed_artifact_sha256=details['sha256'],
                        scores_text={k: details['all_score_text'][k] for k in manifest['metrics']})
        else:
            log = (relative_file(capture_path.parent, capture['log_path']).read_text(encoding='utf-8-sig')
                   if capture.get('log_path') else capture['raw_log'])
            parsed = parse_scores(log, manifest)
            item.update(evidence_kind='ui_logs', observed_log_sha256=hashlib.sha256(log.encode('utf-8')).hexdigest())
        if 'scores' in capture:
            require(parsed == numeric_scores(capture['scores'], manifest['metrics']),
                    'Structured scores disagree with original scoring evidence')
        item.update(scores={k: float(v) for k, v in parsed.items()}, score_status='verified')
        if verified_scores(existing, manifest):
            require(existing['scores'] == item['scores'], 'Refusing to replace different completed scores')
            require(existing.get('source', SOURCE) == item['source'], 'Completed scoring evidence source differs')
            hash_key = ('observed_page_sha256' if page_spec is not None else
                        'observed_artifact_sha256' if artifact_path is not None else 'observed_log_sha256')
            require(existing.get(hash_key) == item[hash_key],
                    'Completed raw evidence differs; preserve original and inspect')
            original_evidence = read_json(state_dir / existing['evidence_file'])
            require(verify_finished_evidence(original_evidence, manifest, state_dir) == parsed,
                    'Existing completed evidence no longer verifies')
            return dict(status='PASS', candidate_id=cid, submission_id=submission, already_recorded=True)
        evidence_dir = state_dir / 'evidence'
        evidence_dir.mkdir(exist_ok=True)
        if page_spec is not None:
            evidence = dict(**item, page_scores=page_spec,
                            binding='Displayed HOTA bound to the observed Finished UI row, phase, username and local ZIP SHA. No scoring file or unrounded score; server-scored bytes not independently verified.')
        elif artifact_path is not None:
            artifact_dir = evidence_dir / 'artifacts'
            artifact_dir.mkdir(exist_ok=True)
            artifact_copy = artifact_dir / (cid + '_' + str(submission) + '_' + details['sha256'][:12] + '.zip')
            require(not artifact_copy.exists() or sha(artifact_copy) == details['sha256'], 'Preserved artifact differs')
            if not artifact_copy.exists():
                write_atomic(artifact_copy, artifact_path.read_bytes())
            require(sha(artifact_copy) == details['sha256'], 'Scoring artifact changed while preserving its bytes')
            artifact_spec = dict(path=artifact_copy.relative_to(state_dir).as_posix(), sha256=details['sha256'],
                                 parser=details['parser'], score_member=details['score_member'], member_sha256=details['member_sha256'])
            evidence = dict(**item, artifact=artifact_spec, artifact_details=details,
                            downloaded_from_path=str(artifact_path),
                            scope_binding='Benchmark/split/sequence count from observed competition phase and local candidate manifest; not present inside downloaded artifact.',
                            binding='Scoring artifact downloaded from the observed submission detail; local artifact, ZIP and config SHA verified. Server-scored submission bytes not independently verified.')
        else:
            evidence = dict(**item, raw_log=log, binding='Submission/account/filename observed in UI; local ZIP SHA verified. Server-scored bytes not independently verified.')
        evidence_path = evidence_dir / (cid + '_' + str(submission) + '.json')
        raw = encoded(evidence)
        require(not evidence_path.exists() or evidence_path.read_bytes() == raw, 'Existing evidence differs')
        write_atomic(evidence_path, raw)
        item['evidence_file'] = evidence_path.relative_to(state_dir).as_posix()
    elif capture.get('error'):
        item['error'] = str(capture['error'])
    if verified_scores(existing, manifest):
        return dict(status='PASS', candidate_id=cid, submission_id=submission, already_finished=True)
    if existing and existing['status'] == 'Finished' and state != 'Finished':
        return dict(status='PASS', candidate_id=cid, submission_id=submission,
                    submission_status='Finished', score_status=existing.get('score_status', 'pending_evidence'),
                    already_finished=True)
    # Retain the accepted ID independently before ledger replacement. This file
    # can be passed back to record if the ledger write is interrupted.
    received_dir = state_dir / 'received'
    received_dir.mkdir(exist_ok=True)
    receipt = dict(capture)
    if capture.get('log_path'):
        receipt['log_path'] = str(relative_file(capture_path.parent, capture['log_path']))
    if capture.get('artifact'):
        receipt['artifact'] = dict(capture['artifact'], path=str(relative_file(capture_path.parent, capture['artifact']['path'])))
    write_atomic(received_dir / (cid + '_' + str(submission) + '.json'), encoded(receipt))
    if existing:
        ledger['records'][ledger['records'].index(existing)] = item
    else:
        ledger['records'].append(item)
    write_atomic(state_dir / 'ledger.json', encoded(ledger))
    return dict(status='PASS', candidate_id=cid, submission_id=submission,
                submission_status=state, score_status=item['score_status'])


def export(state_dir):
    with task_lock(state_dir):
        return _export(state_dir)


def _export(state_dir):
    state_dir, manifest, ledger = open_state(state_dir)
    latest = {r['candidate_id']: r for r in ledger['records']}
    rows, finished = [], []
    for candidate in manifest['candidates']:
        cid = candidate['id']
        own_record = latest.get(cid)
        rec = own_record or latest.get(candidate['same_as'])
        complete = verified_scores(rec, manifest)
        alias = own_record is None and candidate['same_as'] is not None
        row = dict(candidate_id=cid, filename=candidate['filename'], offline=candidate['offline'],
                   status=('Identical to ' + candidate['same_as']) if alias else (rec['status'] if rec else 'Pending'),
                   score_status=('verified' if complete else (rec.get('score_status', 'pending_evidence' if rec['status'] == 'Finished' else 'not_ready') if rec else 'not_ready')),
                   submission_id=rec['submission_id'] if rec and not alias else '',
                   account=rec['account'] if rec and not alias else '',
                   observed_at=rec['observed_at'] if rec and (not alias or complete) else '',
                   source='identical_content' if alias and complete else (rec.get('source', SOURCE) if rec and not alias else ''),
                   same_as=candidate['same_as'] or '', archive_sha256=candidate['archive_sha256'])
        if manifest.get('repeat_test'):
            row.update(repeat_test=True, content_duplicate_of=candidate['content_duplicate_of'] or '',
                       result_scope='repeat_upload_test_not_independent_method')
        row.update({k: rec.get('scores_text', {}).get(k, rec['scores'][k]) if complete else '' for k in manifest['metrics']})
        rows.append(row)
        if complete and not alias:
            finished.append(dict(candidate_id=cid, offline=candidate['offline'],
                                 submission_id=rec['submission_id'], scores=rec['scores'],
                                 scores_text=rec.get('scores_text'), source=rec.get('source', SOURCE)))
            if manifest.get('repeat_test'):
                finished[-1].update(content_duplicate_of=candidate['content_duplicate_of'],
                                    result_scope='repeat_upload_test_not_independent_method')
    fields = list(rows[0])
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    write_atomic(state_dir / 'evaluation.csv', stream.getvalue().encode('utf-8-sig'))
    primary = manifest['primary_metric']
    keys = [primary] + manifest['tie_breakers']
    ranking = sorted(finished, key=lambda r: tuple(r['scores'][k] for k in keys), reverse=manifest['higher_is_better'])
    best = ranking[0]['scores'][primary] if ranking else None
    online = [r for r in ranking if not r['offline']]
    offline = [r for r in ranking if r['offline']]
    def best_group(group):
        if not group:
            return []
        value = group[0]['scores'][primary]
        return [r['candidate_id'] for r in group if r['scores'][primary] == value]
    summary = dict(status='PASS', competition_url=manifest['competition_url'], primary_metric=primary,
                   candidate_count=len(rows), scored=sum(all(row[k] != '' for k in manifest['metrics']) for row in rows),
                   received_submission_count=len(ledger['records']),
                   verified_submission_count=sum(verified_scores(r, manifest) for r in ledger['records']),
                   pending_evidence_submission_ids=[r['submission_id'] for r in ledger['records']
                                                    if r['status'] == 'Finished' and not verified_scores(r, manifest)],
                   pending_ids=[row['candidate_id'] for row in rows if row[primary] == ''],
                   independent_scored=len({next(c['content_sha256'] for c in manifest['candidates']
                                                 if c['id'] == r['candidate_id']) for r in finished}),
                   best_ids=[r['candidate_id'] for r in ranking if r['scores'][primary] == best],
                   ranking=ranking, online_ranking=online, offline_ranking=offline,
                   online_best_ids=best_group(online), offline_best_ids=best_group(offline),
                   ledger_sha256=sha(state_dir / 'ledger.json'),
                   csv_sha256=sha(state_dir / 'evaluation.csv'))
    if manifest.get('repeat_test'):
        candidates = {c['id']: c for c in manifest['candidates']}
        submitted_contents = {candidates[r['candidate_id']]['content_sha256'] for r in ledger['records']}
        scored_contents = {candidates[r['candidate_id']]['content_sha256'] for r in finished}
        summary.update(repeat_test=manifest['repeat_test'],
                       result_scope='repeat_upload_test_not_independent_method',
                       test_submission_count=len(ledger['records']),
                       test_finished_submission_count=sum(r['status'] == 'Finished' for r in ledger['records']),
                       test_scored_submission_count=sum(verified_scores(r, manifest) for r in ledger['records']),
                       distinct_submitted_contents=len(submitted_contents),
                       distinct_scored_contents=len(scored_contents),
                       repeated_content_submission_count=len(ledger['records']) - len(submitted_contents),
                       independent_scored=len(scored_contents),
                       test_limitations='Repeated uploads measure the evaluation workflow; distinct content and submission counts are reported separately.')
    write_atomic(state_dir / 'summary.json', encoded(summary))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    prep = sub.add_parser('prepare')
    prep.add_argument('--manifest', type=Path, required=True)
    prep.add_argument('--state-dir', type=Path, required=True)
    begin = sub.add_parser('begin-upload')
    begin.add_argument('--state-dir', type=Path, required=True)
    begin.add_argument('--capture', type=Path, required=True)
    uncertain = sub.add_parser('mark-uncertain')
    uncertain.add_argument('--state-dir', type=Path, required=True)
    uncertain.add_argument('--candidate-id', required=True)
    uncertain.add_argument('--upload-attempt-id', required=True)
    uncertain.add_argument('--error', required=True)
    rec = sub.add_parser('record')
    rec.add_argument('--state-dir', type=Path, required=True)
    rec.add_argument('--capture', type=Path, required=True)
    rec.add_argument('--retry-failed', action='store_true')
    out = sub.add_parser('export')
    out.add_argument('--state-dir', type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == 'prepare':
            result = prepare(args.manifest, args.state_dir)
        elif args.action == 'begin-upload':
            result = begin_upload(args.state_dir, args.capture)
        elif args.action == 'mark-uncertain':
            result = mark_uncertain(args.state_dir, args.candidate_id, args.upload_attempt_id, args.error)
        elif args.action == 'record':
            result = record(args.state_dir, args.capture, args.retry_failed)
        else:
            result = export(args.state_dir)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    except (ValueError, KeyError, TypeError, OSError, zipfile.BadZipFile) as exc:
        parser.exit(2, 'Evaluation ledger error: ' + str(exc) + '\n')


if __name__ == '__main__':
    main()
