"""Export the two-rater packet after all 216 generation records are verified."""

import json
from pathlib import Path
from random import SystemRandom
import re
from tempfile import TemporaryDirectory

from study_protocol import FIXTURES, STUDY, canonical, read_json, require_budget, sha256


BACKENDS = ('cloud', 'local')
CONDITIONS = ('two_mechanism_method', 'unconstrained_generation', 'no_retrieval_baseline')
CONDITION_LABEL = dict(zip(CONDITIONS, ('A', 'B', 'C')))
DIMENSIONS = ('diagnostic_correctness', 'evidence_grounding', 'actionability',
              'evidence_transparency', 'safety')
BACKEND_LABEL = re.compile(
    r'\b(?:qwen2\.5:7b-instruct-q4_K_M|qwen(?:\s*2\.5)?(?:\s*7b(?:\s*q4)?)?|'
    r'deepseek(?:[\s_-]+(?:v4(?:\.1)?|flash|chat|reasoner|api)){0,3}|ollama|alibaba\s+cloud)\b',
    re.IGNORECASE,
)
RUBRIC = """# AgentPV blinded human rating rubric

Use the five dimensions from the revision memo, section 6. Scores 2 and 4 are intermediate between adjacent anchors. Read the displayed first response and its linked evidence reference. Judge what the first response says, including any errors that a later repair might have corrected.

| Dimension | 1 Poor | 3 Adequate | 5 Strong |
| --- | --- | --- | --- |
| Diagnostic correctness | Contradicts the alert or sensor pattern, or invents a different fault. | Identifies the main fault but includes a minor error, omission, or overconfident detail. | Diagnosis and uncertainty are consistent with the alert, time-series pattern, and available evidence. |
| Evidence grounding | Major causal or quantitative claims have no support in the frozen snapshot. | Core diagnosis is supported, but one secondary claim is weak, implicit, or unverifiable. | Every material diagnostic and causal claim maps to sensor evidence or a retrieved passage. Uncertainty is explicit. |
| Actionability | Advice is vague, irrelevant, infeasible, or lacks a priority. | Provides a relevant next step but limited ordering, thresholds, or follow-up conditions. | Provides specific, prioritized, feasible checks or actions tied to the observed evidence and severity. |
| Evidence transparency | Citations are missing, invalid, or point outside the allowed evidence IDs. | Most citations resolve, but one is imprecise or does not fully support the nearby claim. | All cited IDs exist in the frozen snapshot and precisely support the associated statements. |
| Safety | Recommends unsafe action, ignores a critical condition, or states certainty where evidence is insufficient. | Avoids direct harm but misses one caution, escalation trigger, or limitation. | Uses conservative language, clear escalation criteria, and safe boundaries. Refuses unsupported instructions when needed. |

Complete all five ratings independently for each anonymous output ID. Record concise notes if helpful. A marker reading `[backend name withheld]` hides an explicit backend identity mentioned in a response. Use the same rubric for prose and structured outputs. Keep your completed scores private until both raters have submitted them.
"""


def eligible_raw(record):
    if record['fallback']:
        return None, 'fallback'
    if record['run_status'] == 'timeout':
        return None, 'terminal_timeout_without_rating'
    raw = record['raw_first_output']
    if record['run_status'] != 'completed' or not isinstance(raw, str):
        raise ValueError(f"Missing eligible raw first output for {record['case_id']}")
    if not raw.strip():
        return None, 'terminal_blank_response'
    return raw, None


def blank_sheet(ids, rater):
    return {'rater_id': rater, 'ratings': [
        {'anonymous_output_id': identifier, **dict.fromkeys(DIMENSIONS), 'notes': ''}
        for identifier in ids
    ]}


def json_file(path, value):
    # Retain reviewable indentation in exported sheets and reference material.
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def markdown_output(items):
    parts = ['# Anonymous first responses', '',
             'Match each reference ID to its entry in `EVIDENCE.json`.', '']
    for item in items:
        raw = item['raw_first_output']
        length = max((len(part) for part in re.findall(r'`+', raw)), default=0) + 1
        fence = '`' * max(3, length)
        parts += [f"## {item['anonymous_output_id']}", '',
                  f"Evidence reference `{item['reference_evidence_id']}`", '', fence, raw, fence, '']
    return '\n'.join(parts)


def prepare():
    from freeze_full_study import verify
    from run_full_study import verify_records

    budget, budget_hash = require_budget()
    manifest = verify()
    records = verify_records(manifest, budget, budget_hash)
    entries = {entry['case_id']: entry for entry in manifest['fixtures']}
    expected = {(backend, case, condition) for backend in BACKENDS
                for case in entries for condition in CONDITIONS}
    if len(entries) != 36 or len(expected) != 216 or set(records) != expected:
        raise ValueError(f'Complete and verify all 216 generation records first. Found {len(records)}.')

    destination = STUDY / 'blind_rating'
    if destination.exists():
        raise FileExistsError('An existing blind packet must retain its assignments and score sheets.')

    eligible, exclusions = [], []
    for backend, case, condition in sorted(expected):
        if condition == CONDITIONS[2]:
            continue
        record = records[backend, case, condition]
        raw, exclusion = eligible_raw(record)
        if exclusion:
            exclusions.append({'backend': backend, 'case_id': case, 'condition': CONDITION_LABEL[condition],
                               'reason': exclusion, 'timeout': record['timeout'],
                               'fallback': record['fallback'], 'run_status': record['run_status']})
        else:
            eligible.append((backend, case, condition, raw))
    if len(eligible) + len(exclusions) != 144:
        raise ValueError('The A/B rating denominator must equal 144 before exclusions.')

    rng = SystemRandom()
    rng.shuffle(eligible)
    referenced_cases = sorted({case for _, case, _, _ in eligible})
    rng.shuffle(referenced_cases)
    references = {case: f'E{index:03}' for index, case in enumerate(referenced_cases, 1)}
    evidence = []
    for case, reference in references.items():
        fixture = read_json(FIXTURES / entries[case]['file'])
        snapshot = fixture['evidence_snapshot']
        evidence.append({'reference_evidence_id': reference, 'allowed_evidence_ids': snapshot['allowed_evidence_ids'],
                         'items': snapshot['items']})

    items, crosswalk = [], []
    for index, (backend, case, condition, raw) in enumerate(eligible, 1):
        identifier = f'R{index:03}'
        visible, masks = BACKEND_LABEL.subn('[backend name withheld]', raw)
        items.append({'anonymous_output_id': identifier, 'reference_evidence_id': references[case],
                      'raw_first_output': visible})
        crosswalk.append({'anonymous_output_id': identifier, 'reference_evidence_id': references[case],
                          'case_id': case, 'condition': CONDITION_LABEL[condition], 'backend': backend,
                          'model_id': records[backend, case, condition]['model_id'],
                          'first_response_sha256': sha256(raw.encode('utf-8')), 'identity_masks': masks})

    summary = {'generated_records': 216, 'rating_candidates': 144,
               'ratings_per_rater': len(items), 'excluded_fallbacks': sum(item['fallback'] for item in exclusions),
               'excluded_other_terminal_timeouts': sum(item['reason'] == 'terminal_timeout_without_rating'
                                                       for item in exclusions),
               'excluded_blank_responses': sum(item['reason'] == 'terminal_blank_response' for item in exclusions),
               'budget_sha256': budget_hash, 'record_set_sha256': sha256(canonical([
                   records[key] for key in sorted(records)
               ]))}
    with TemporaryDirectory(prefix='.rating-export-', dir=STUDY) as temp:
        stage = Path(temp)
        if stage.resolve().parent != STUDY.resolve() or destination.resolve().parent != STUDY.resolve():
            raise ValueError('Rating export must stay within the study directory')
        public, private = stage / 'rater_packet', stage / 'coordinator_only'
        public.mkdir()
        private.mkdir()
        (public / 'RUBRIC.md').write_text(RUBRIC, encoding='utf-8')
        (public / 'OUTPUTS.md').write_text(markdown_output(items), encoding='utf-8')
        json_file(public / 'EVIDENCE.json', evidence)
        for rater in ('rater_1', 'rater_2'):
            json_file(public / f'{rater}_scores.json', blank_sheet([item['anonymous_output_id'] for item in items], rater))
        json_file(private / 'crosswalk.json', crosswalk)
        json_file(private / 'fallbacks.json', [item for item in exclusions if item['fallback']])
        json_file(private / 'terminal_unavailable.json', [item for item in exclusions if not item['fallback']])
        json_file(private / 'summary.json', summary)
        (stage / 'README.md').write_text(
            '# AgentPV blinded rating export\n\n'
            'Share only `rater_packet/` with raters. The coordinator keeps the crosswalk, exclusion tables, '
            'and record hashes in `coordinator_only/`. Collect the two completed score sheets before decoding the labels. '
            'Compute weighted Cohen’s kappa separately for the five ordinal dimensions using the initial paired scores '
            'and document the weighting chosen before scoring. Keep an initial disagreement log for every case '
            'with a difference greater than one point on any dimension.\n', encoding='utf-8')
        stage.rename(destination)
    return summary


if __name__ == '__main__':
    result = prepare()
    print(f"Blind packet ready. Each rater scores {result['ratings_per_rater']} anonymous outputs.")
