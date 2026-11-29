#!/usr/bin/env python3
"""Check local claim/evidence structure and quote binding, NOT factual truth."""
import argparse
import copy
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse


def validate(d):
    errors = []
    def require(obj, keys, where):
        for key in keys:
            if not isinstance(obj.get(key), str) or not obj[key].strip():
                errors.append(f'{where}: missing/non-string {key}')
    if not isinstance(d, dict) or not isinstance(d.get('article'), dict):
        return ['article must be an object']
    require(d['article'], ['title', 'published_at', 'checked_at', 'full_text'], 'article')
    text = d['article'].get('full_text', '')
    text = re.sub(r'\s+', '', text) if isinstance(text, str) else ''
    claims = d.get('claims')
    if not isinstance(claims, list) or not claims:
        return errors + ['claims must be a non-empty list']
    ids = set()
    for i, c in enumerate(claims):
        w = f'claims[{i}]'
        if not isinstance(c, dict):
            errors.append(w + ': not an object'); continue
        require(c, ['id', 'quote', 'location', 'proposition'], w)
        cid = c.get('id')
        if isinstance(cid, str):
            if cid in ids: errors.append(w + ': duplicate id')
            ids.add(cid)
        quote = c.get('quote')
        if isinstance(quote, str) and quote.strip() and re.sub(r'\s+', '', quote) not in text:
            errors.append(w + ': quote absent from original text')
        if c.get('kind') not in {'numeric', 'mechanism', 'causal', 'forecast', 'rhetoric'}:
            errors.append(w + ': invalid kind')
        scope = c.get('scope')
        if not isinstance(scope, dict): errors.append(w + ': invalid scope')
        else: require(scope, ['subject', 'time', 'geography', 'unit', 'statistic', 'conditions'], w + '.scope')
        evs = c.get('evidence')
        if not isinstance(evs, list):
            errors.append(w + ': invalid evidence'); evs = []
        eids = set()
        for ev in evs:
            if not isinstance(ev, dict):
                errors.append(w + ': evidence not an object'); continue
            require(ev, ['id', 'url', 'title', 'publisher', 'published_at', 'accessed_at', 'quote'], w + '.evidence')
            eid = ev.get('id')
            if isinstance(eid, str):
                if eid in eids: errors.append(w + ': duplicate evidence id')
                eids.add(eid)
            try:
                u = urlparse(ev.get('url', '')) if isinstance(ev.get('url', ''), str) else None
                good_url = bool(u and u.scheme in {'http', 'https'} and u.hostname)
            except ValueError:
                good_url = False
            if not good_url: errors.append(w + ': invalid source URL')
            if ev.get('tier') not in {'primary_corporate', 'regulator', 'original_research', 'professional_media', 'other'}:
                errors.append(w + ': invalid evidence tier')
            if ev.get('role') not in {'direct_origin', 'independent_measurement', 'independent_rules', 'reprint', 'model_estimate', 'other'}:
                errors.append(w + ': invalid evidence role')
        a = c.get('assessment')
        if not isinstance(a, dict):
            errors.append(w + ': invalid assessment'); continue
        require(a, ['reason', 'comparison_note'], w + '.assessment')
        v = a.get('verdict')
        if v not in {'supported', 'supported_with_conditions', 'misleading', 'contradicted', 'unverified'}:
            errors.append(w + ': invalid verdict')
        refs = a.get('evidence_ids')
        if not isinstance(refs, list) or not all(isinstance(x, str) for x in refs):
            errors.append(w + ': invalid evidence_ids')
        elif any(x not in eids for x in refs) or len(refs) != len(set(refs)):
            errors.append(w + ': missing/duplicate evidence link')
        elif v != 'unverified' and not refs:
            errors.append(w + ': conclusion without linked evidence')
        if not isinstance(a.get('correction'), str): errors.append(w + ': correction must be a string')
        if not isinstance(a.get('uncertainties'), list) or not all(isinstance(x, str) for x in a['uncertainties']):
            errors.append(w + ': uncertainties must be string list')
        if v == 'contradicted' and (not isinstance(a.get('contradiction_detail'), str) or not a['contradiction_detail'].strip()):
            errors.append(w + ': contradicted requires explicit counterevidence detail')
    return errors


def self_test():
    # Entirely synthetic: example.org does not support any real report.
    q = '如果同晚调用，峰值可能达到720 MW。'
    ev = dict(id='e1', url='https://example.org/source', title='Synthetic', publisher='Synthetic',
              published_at='2026-01-01', accessed_at='2026-01-02', quote=q,
              tier='primary_corporate', role='direct_origin')
    c = dict(id='c1', quote=q, location='p1', proposition='Conditional estimate', kind='forecast',
             scope={x:'stated condition' for x in ['subject','time','geography','unit','statistic','conditions']},
             evidence=[ev], assessment=dict(verdict='supported_with_conditions', reason='Condition retained',
             evidence_ids=['e1'], comparison_note='Same scope', correction='', uncertainties=['No independent measurement']))
    base = dict(article=dict(title='Synthetic', published_at='2026-01-01', checked_at='2026-01-02', full_text=q), claims=[c])
    cases = [('valid', base, False)]
    def add(name, mutation, reject=True):
        d = copy.deepcopy(base); mutation(d); cases.append((name,d,reject))
    add('layout', lambda d:d['article'].__setitem__('full_text', q.replace('，','，\n')), False)
    add('invented quote', lambda d:d['claims'][0].__setitem__('quote','实际达到720 MW。'))
    add('missing link', lambda d:d['claims'][0]['assessment'].__setitem__('evidence_ids',['absent']))
    add('unsupported conclusion', lambda d:d['claims'][0]['assessment'].__setitem__('evidence_ids',[]))
    add('duplicate id', lambda d:d['claims'].append(copy.deepcopy(d['claims'][0])))
    add('invalid URL', lambda d:d['claims'][0]['evidence'][0].__setitem__('url','/guessed/source'))
    add('malformed URL', lambda d:d['claims'][0]['evidence'][0].__setitem__('url','http://['))
    add('empty source quote', lambda d:d['claims'][0]['evidence'][0].__setitem__('quote',''))
    add('invalid verdict', lambda d:d['claims'][0]['assessment'].__setitem__('verdict','fake'))
    add('no counterevidence', lambda d:d['claims'][0]['assessment'].__setitem__('verdict','contradicted'))
    add('missing unit', lambda d:d['claims'][0]['scope'].pop('unit'))
    add('missing reason', lambda d:d['claims'][0]['assessment'].__setitem__('reason',''))
    for name,d,reject in cases:
        found = validate(d)
        if bool(found) != reject: raise AssertionError((name,found))
    print(f'PASS: {len(cases)} structural/fault-injection tests. Factual truth NOT tested.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('ledger', nargs='?'); p.add_argument('--self-test', action='store_true')
    a = p.parse_args()
    if a.self_test: self_test(); return 0
    if not a.ledger: p.error('provide ledger path or --self-test')
    try: data = json.loads(Path(a.ledger).read_text(encoding='utf-8'))
    except (OSError,ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr); return 2
    errors = validate(data)
    if errors: print('\n'.join(errors),file=sys.stderr); return 1
    print('PASS: structure and original quote binding. Factual truth NOT tested.'); return 0


if __name__ == '__main__':
    sys.exit(main())
