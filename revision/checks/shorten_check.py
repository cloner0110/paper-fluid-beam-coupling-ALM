#!/usr/bin/env python3
"""Check that a shortened section file lost nothing that must stay.

Compares revision/manuscript/sections/<file> (or revision/manuscript/article.tex) with the copy made
before the shortening pass in revision/checks/before_shortening/.

Errors (must be fixed): a \\label, \\revlabel, citation key or \\pending marker that disappeared,
a nested \\rev, a \\revlabel or \\pending inside \\rev, a control space inside \\rev, a float or
equation environment that disappeared.
Warnings (must be justified): numbers whose count went down, \\ref targets no longer referenced.
Usage: shorten_check.py <file.tex> [--removed]   (--removed also lists the sentences that were removed)
"""
import collections
import difflib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
name = sys.argv[1]
show_removed = '--removed' in sys.argv
new_path = os.path.join(HERE, '..', 'manuscript', name if name == 'article.tex' else os.path.join('sections', name))
old = open(os.path.join(HERE, 'before_shortening', name)).read()
new = open(new_path).read()


def strip_comments(s):
    return '\n'.join(re.sub(r'(?<!\\)%.*', '', l) for l in s.split('\n'))


old, new = strip_comments(old), strip_comments(new)


def keys(s, cmd):
    out = []
    for m in re.finditer(r'\\' + cmd + r'\*?(?:\[[^\]]*\])*\{([^}]*)\}', s):
        out += [k.strip() for k in m.group(1).split(',')]
    return out


def numbers(s):
    s = re.sub(r'\\(?:label|revlabel|ref|eqref|pageref|cite[a-z]*|includegraphics|input)\*?(?:\[[^\]]*\])*\{[^}]*\}', ' ', s)
    return re.findall(r'(?<![A-Za-z_])\d+(?:\.\d+)?', s)


def words(s):
    s = re.sub(r'\\begin\{(table|figure|equation|align|algorithm)\*?\}.*?\\end\{\1\*?\}', ' ', s, flags=re.S)
    s = re.sub(r'\$[^$]*\$', ' X ', s)
    s = re.sub(r'\\[a-zA-Z]+\*?(?:\[[^\]]*\])*', ' ', s)
    return len(re.findall(r"[A-Za-z][A-Za-z'-]*", s))


def rev_problems(s):
    probs, i = [], 0
    while True:
        i = s.find('\\rev{', i)
        if i < 0:
            break
        j, d = i + 5, 1
        while d and j < len(s):
            d += (s[j] == '{') - (s[j] == '}')
            j += 1
        body = s[i + 5:j - 1]
        line = s.count('\n', 0, i) + 1
        for bad, what in (('\\rev{', 'nested \\rev'), ('\\revlabel', '\\revlabel inside \\rev'),
                          ('\\pending', '\\pending inside \\rev'), ('\\textcolor', '\\textcolor inside \\rev')):
            if bad in body:
                probs.append(f'line {line}: {what}')
        if re.search(r'\\ (?![a-zA-Z])', body) or '\\ ' in body:
            probs.append(f'line {line}: control space inside \\rev')
        i = j
    return probs


errors, warnings = [], []
for cmd, label in (('label', '\\label'), ('revlabel', '\\revlabel')):
    o, n = keys(old, cmd), keys(new, cmd)
    for k in sorted(set(o) - set(n)):
        errors.append(f'{label}{{{k}}} is gone')
    for k, c in collections.Counter(n).items():
        if c > 1:
            errors.append(f'{label}{{{k}}} appears {c} times')
oc = set(keys(old, 'cite[a-z]*'))
nc = set(keys(new, 'cite[a-z]*'))
for k in sorted(oc - nc):
    errors.append(f'citation {k} is no longer cited in this file')
if old.count('\\pending{') != new.count('\\pending{'):
    errors.append(f"\\pending markers: {old.count(chr(92) + 'pending{')} before, {new.count(chr(92) + 'pending{')} now")
for env in ('figure', 'table', 'equation', 'align', 'algorithm', 'enumerate', 'itemize'):
    a, b = old.count('\\begin{' + env), new.count('\\begin{' + env)
    if a != b:
        errors.append(f'{env} environments: {a} before, {b} now')
errors += rev_problems(new)
for k in sorted(set(keys(old, 'ref') + keys(old, 'eqref')) - set(keys(new, 'ref') + keys(new, 'eqref'))):
    warnings.append(f'\\ref target {k} is no longer referenced in this file')
on, nn = collections.Counter(numbers(old)), collections.Counter(numbers(new))
lost = {k: on[k] - nn[k] for k in on if nn[k] < on[k]}
gained = {k: nn[k] - on[k] for k in nn if nn[k] > on[k]}

print(f'{name}: {words(old)} -> {words(new)} prose words ({100*(words(new)/max(1,words(old))-1):+.1f}%), '
      f'{len(old)} -> {len(new)} characters')
print('ERRORS: ' + ('none' if not errors else ''))
for e in errors:
    print('  ' + e)
print('WARNINGS: ' + ('none' if not warnings else ''))
for w in warnings:
    print('  ' + w)
if lost:
    print('numbers that occur less often than before (value x times lost), check each is still stated where it matters:')
    print('  ' + ', '.join(f'{k} x{v}' for k, v in sorted(lost.items(), key=lambda kv: float(kv[0]))))
if gained:
    print('numbers that occur more often or are new (no number may be new):')
    print('  ' + ', '.join(f'{k} x{v}' for k, v in sorted(gained.items(), key=lambda kv: float(kv[0]))))

if show_removed:
    def sentences(s):
        s = re.sub(r'\s+', ' ', s)
        return [x.strip() for x in re.split(r'(?<=[.!?])\s+(?=[A-Z\\])', s) if x.strip()]
    a, b = sentences(old), sentences(new)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    print('\nREMOVED OR CHANGED (- before, + now):')
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            continue
        for x in a[i1:i2]:
            print('- ' + x)
        for x in b[j1:j2]:
            print('+ ' + x)
        print()
