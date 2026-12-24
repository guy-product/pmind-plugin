#!/usr/bin/env python3
"""Holds a brain's merged checks.json to reply-check's block tier.

Usage: py -3 core/mods/reply-check/tests/tier_rows.py <checks.json>

A reply row that blocks must be one of: em-dash (group emdash, a brain's group reply, or
spaced-hyphen), never-words or its alias vocab-ruled-out (the words ruled out with blocks: true), bare-ticket-id and
draft-receipt. Those are BLOCK_TIER (em dash, spaced hyphen, banned word, bare ticket id with
open-ids, the de-slop receipt before a yes) plus draft-receipt; hooks/tiers.ts holds the same
list and tests/tiers.test.ts tests it. A brain turns on only the rows it wants, so fewer is fine
(the engine's starter rows block on the em dash and the receipt only); a row outside the list fails. Also fails when a row reply-check runs in code has no reply or ask
tier. Exit 0 clean, 1 otherwise. Python 3, standard library only.
"""
import json
import sys

BLOCK_IDS = {'em-dash', 'never-words', 'vocab-ruled-out', 'bare-ticket-id', 'draft-receipt'}
EM_DASH_GROUPS = {'emdash', 'reply', 'spaced-hyphen'}


def main(path):
    rows = json.load(open(path, encoding='utf-8'))['checks']
    bad = []
    blocking = [r for r in rows if r.get('tiers', {}).get('reply') == 'block']
    ids = {r['id'] for r in blocking}
    if not ids <= BLOCK_IDS:
        bad.append(f'reply block ids {sorted(ids - BLOCK_IDS)} are outside the block tier {sorted(BLOCK_IDS)}')
    groups = {r.get('group', '') for r in blocking if r['id'] == 'em-dash'}
    if not groups <= EM_DASH_GROUPS:
        bad.append(f'em-dash reply block groups {sorted(groups - EM_DASH_GROUPS)} are outside {sorted(EM_DASH_GROUPS)}')
    for r in rows:
        if r.get('match') == 'code' and 'core/mods/reply-check' in r.get('in', '') and not ({'reply', 'ask'} & set(r.get('tiers', {}))):
            bad.append(f"{r['id']}: a reply-check code row with no reply or ask tier")
    for b in bad:
        print(f'FAIL: {b}')
    n = len(blocking)
    print(f'{"FAIL" if bad else "OK"}: {n} reply rows block, ids {sorted(ids)}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
