#!/usr/bin/env python3.11
"""Word version of the response letter.

The letter is written in LaTeX (ResponseToReviewers.tex with reviewer3.tex and reviewer4.tex) and
build.sh turns it into build/ResponseToReviewers.pdf. This script reads the same three files and writes
build/ResponseToReviewers.docx with the same text and layout: comments in red, replies in italics,
manuscript locations in bold, the sampling study highlighted in red, Figure R1, Table R1 and the reference list.

Section, figure, table, equation and page numbers are taken from
../manuscript/build/RevisedManuscript_highlighted.aux, exactly as the LaTeX build takes them, so run
../build.sh first. Only the Python standard library is used; pdftoppm turns Figure R1 into a PNG.

    python3.11 make_docx.py            writes build/ResponseToReviewers.docx
    python3.11 make_docx.py --maths    also prints how every formula of the letter is written in Word
"""
import os
import re
import struct
import subprocess
import sys
import unicodedata
import zipfile
from dataclasses import dataclass, replace
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.join(HERE, 'ResponseToReviewers.tex')
AUX = os.path.join(HERE, '..', 'manuscript', 'build', 'RevisedManuscript_highlighted.aux')
BUILD = os.path.join(HERE, 'build')
OUT = os.path.join(BUILD, 'ResponseToReviewers.docx')

FONT, MONO, MATHFONT = 'Arial', 'Courier New', 'Cambria Math'
SIZE = {'normalsize': None, 'small': 19, 'large': 23, 'Large': 27, 'LARGE': 33}   # half-points; body is 21
BODY = 21
RED, BLUE = 'FF0000', '0000FF'
# The sampling study is marked with Word's own text highlight, so that the Text Highlight Color button
# (No Color) removes it. Word's highlighter has a fixed palette, and 'red' is its only red.
REVRED = 'red'
PAGE_W, PAGE_H, MARGIN = 11906, 16838, 1440          # A4 with 2.54 cm margins, in twentieths of a point
TEXT_W = PAGE_W - 2 * MARGIN
NBSP, NNBSP = '\u00a0', '\u202f'
PAR = '\x00PAR'


@dataclass(frozen=True)
class F:
    """Character formatting of a run."""
    b: bool = False
    i: bool = False
    color: str = None
    shade: str = None      # Word highlight colour name
    size: int = None
    font: str = None
    va: str = None
    url: str = None


# ----------------------------------------------------------------------------------------------------
# source and labels
# ----------------------------------------------------------------------------------------------------
def group(s, i):
    """Content of the brace group that opens at s[i], and the index after its closing brace."""
    if s[i] != '{':
        raise ValueError('expected { at: ' + s[i:i + 40])
    depth, j = 0, i
    while j < len(s):
        c = s[j]
        if c == '\\':
            j += 2
            continue
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    raise ValueError('unbalanced braces from: ' + s[i:i + 60])


def load_source():
    s = open(MAIN).read()
    s = s[s.index(r'\begin{document}') + len(r'\begin{document}'):s.index(r'\end{document}')]
    s = re.sub(r'\\input\{([^}]+)\}', lambda m: open(os.path.join(HERE, m.group(1))).read(), s)
    lines = [l for l in s.split('\n') if not l.lstrip().startswith('%')]
    return re.sub(r'(?<!\\)%.*', '', '\n'.join(lines))


def read_labels():
    labels = {}
    for line in open(AUX, errors='ignore'):
        if line.startswith(r'\newlabel{'):
            name, i = group(line, len(r'\newlabel'))
            inner, _ = group(line, i)
            number, j = group(inner, 0)
            page, _ = group(inner, j)
            labels[name] = (number, page)
    return labels


LABELS = read_labels()


def label(name, what):
    if name not in LABELS:
        raise SystemExit(f'label {name} is not in the manuscript aux file: run ../build.sh first')
    return LABELS[name][what]


# ----------------------------------------------------------------------------------------------------
# formulas: written as text runs (italic letters, upright digits, sub- and superscripts), which keeps
# the red highlight and the red colour of the surrounding text and stays editable in any word processor
# ----------------------------------------------------------------------------------------------------
GREEK = {'alpha': 'α', 'delta': 'δ', 'varepsilon': 'ε', 'theta': 'θ', 'nu': 'ν', 'pi': 'π', 'rho': 'ρ',
         'omega': 'ω', 'ell': 'ℓ'}
GREEK_UP = {'Delta': 'Δ', 'Lambda': 'Λ'}
BINARY = {'times': '×', 'pm': '±'}
RELATION = {'approx': ('≈', None), 'le': ('≤', None), 'gtrsim': ('≳', MATHFONT), 'to': ('→', None),
            'll': ('≪', MATHFONT)}
SCRIPT = {'U': '\U0001d4b0', 'O': '\U0001d4aa'}


def math_tokens(s):
    toks, i = [], 0
    while i < len(s):
        c = s[i]
        if c.isspace():
            i += 1
        elif c == '\\':
            m = re.match(r'\\([a-zA-Z]+)', s[i:])
            if m:
                toks.append(('cw', m.group(1)))
                i += m.end()
            else:
                toks.append(('cs', s[i + 1]))
                i += 2
        elif c == '{':
            inner, i = group(s, i)
            toks.append(('grp', inner))
        else:
            toks.append(('ch', c))
            i += 1
    return toks


def math_atoms(s, f, style, va):
    """List of [kind, runs]; kind is ord, bin, rel, op, open, close or punct."""
    def fmt(letter, font=None, st=None):
        st = st or style
        return replace(f, i=letter and st in ('it', 'bfit'), b=st in ('bf', 'bfit'), va=va, font=font, url=None)

    toks, atoms, k = math_tokens(s), [], 0
    while k < len(toks):
        t, v = toks[k]
        k += 1
        if t == 'ch' and v in '^_':
            nt = toks[k]
            k += 1
            inner = nt[1] if nt[0] != 'cw' else '\\' + nt[1]
            if v == '^' and inner.strip() == r'\circ':
                piece = [('°', fmt(False))]
            else:
                script_va = 'superscript' if v == '^' else 'subscript'
                piece = math_flatten(math_atoms(inner, f, style, script_va), script=True)
            if atoms:
                atoms[-1][1].extend(piece)
            else:
                atoms.append(['ord', piece])
        elif t == 'grp':
            atoms.extend(math_atoms(v, f, style, va))
        elif t == 'cs':
            atoms.append(['ord', [(NNBSP if v == ',' else v, fmt(False))]])
        elif t == 'cw':
            if v in GREEK:
                atoms.append(['ord', [(GREEK[v], fmt(True))]])
            elif v in GREEK_UP:
                atoms.append(['ord', [(GREEK_UP[v], fmt(False))]])
            elif v in BINARY:
                atoms.append(['bin', [(BINARY[v], fmt(False))]])
            elif v in RELATION:
                atoms.append(['rel', [(RELATION[v][0], fmt(False, RELATION[v][1]))]])
            elif v == 'circ':
                atoms.append(['ord', [('°', fmt(False))]])
            elif v == 'star':
                atoms.append(['ord', [('⋆', fmt(False, MATHFONT))]])
            elif v == 'partial':
                atoms.append(['ord', [('∂', fmt(False))]])
            elif v == 'sum':
                atoms.append(['op', [('∑', fmt(False))]])
            elif v == 'sin':
                atoms.append(['op', [('sin', fmt(False))]])
            elif v in ('mathrm', 'mathbf', 'boldsymbol', 'mathcal', 'dot'):
                arg = toks[k][1] if toks[k][0] != 'cw' else '\\' + toks[k][1]
                k += 1
                if v == 'mathcal':
                    atoms.append(['ord', [(''.join(SCRIPT[c] for c in arg.strip()), fmt(False, MATHFONT))]])
                elif v == 'dot':
                    base = math_flatten(math_atoms(arg, f, style, va), script=True)
                    text = unicodedata.normalize('NFC', base[-1][0] + '\u0307')
                    atoms.append(['ord', base[:-1] + [(text, base[-1][1])]])
                else:
                    st = {'mathrm': 'rm', 'mathbf': 'bf', 'boldsymbol': 'bfit'}[v]
                    atoms.extend(math_atoms(arg, f, st, va))
            else:
                raise SystemExit(f'formula command not handled: \\{v} in ${s}$')
        else:
            if v.isalpha():
                atoms.append(['ord', [(v, fmt(True))]])
            elif v in '+-':
                atoms.append(['bin', [('−' if v == '-' else '+', fmt(False))]])
            elif v in '=<>':
                atoms.append(['rel', [(v, fmt(False))]])
            elif v == '(':
                atoms.append(['open', [(v, fmt(False))]])
            elif v == ')':
                atoms.append(['close', [(v, fmt(False))]])
            elif v == ',':
                atoms.append(['punct', [(v, fmt(False))]])
            elif v == '/':
                atoms.append(['slash', [(v, fmt(False))]])       # a sign after a slash is a sign, not an operator
            else:
                atoms.append(['ord', [(v, fmt(False))]])
    return atoms


def math_flatten(atoms, script=False):
    """Runs of a formula, with the spaces TeX puts around binary operators, relations and operators."""
    kinds = [a[0] for a in atoms]
    for n, kind in enumerate(kinds):
        if kind == 'bin':
            prev = kinds[n - 1] if n else None
            nxt = kinds[n + 1] if n + 1 < len(kinds) else None
            if prev in (None, 'bin', 'op', 'rel', 'open', 'punct', 'slash') or nxt in (None, 'rel', 'close', 'punct'):
                kinds[n] = 'ord'
    runs = []
    for n, (kind, piece) in enumerate(atoms):
        if n and not script:
            l, r = kinds[n - 1], kinds[n]
            space = ('bin' in (l, r)
                     or (l == 'rel' and r not in ('rel', 'close', 'punct'))
                     or (r == 'rel' and l not in ('rel', 'open', 'punct'))
                     or l == 'punct'
                     or (l == 'op' and r in ('ord', 'op', 'open'))
                     or (r == 'op' and l in ('ord', 'close')))
            if space:
                runs.append((NBSP, replace(piece[0][1], va=None, i=False, b=False, font=None)))
        runs.extend(piece)
    return runs


def math(s, f):
    base = replace(f, b=False, i=False, font=None, va=None)
    return math_flatten(math_atoms(s, base, 'it', None))


# ----------------------------------------------------------------------------------------------------
# inline text
# ----------------------------------------------------------------------------------------------------
ACCENT = {'v': '\u030c', 'c': '\u0327', "'": '\u0301', '"': '\u0308', '`': '\u0300', '^': '\u0302'}
DECLARATION = {'bfseries': {'b': True}, 'itshape': {'i': True}, 'upshape': {'i': False}}
DECLARATION.update({name: {'size': size} for name, size in SIZE.items()})


def one_arg(s, i):
    """Argument of a command at s[i:]: a brace group, or one character."""
    while i < len(s) and s[i].isspace():
        i += 1
    if s[i] == '{':
        return group(s, i)
    return s[i], i + 1


def inline(s, f, raw=False):
    """Runs of a piece of text. A PAR entry marks a paragraph break (\\par)."""
    out, buf, i, n = [], [], 0, len(s)

    def flush():
        if buf:
            out.append((''.join(buf), f))
            buf.clear()

    while i < n:
        c = s[i]
        if c == '\\':
            m = re.match(r'\\([a-zA-Z]+)\*?', s[i:])
            if not m:                                         # control symbol
                sym = s[i + 1]
                i += 2
                if sym in ACCENT:
                    arg, i = one_arg(s, i)
                    buf.append(unicodedata.normalize('NFC', arg + ACCENT[sym]))
                elif sym == ',':
                    buf.append(NNBSP)
                elif sym in ' \n':
                    buf.append(' ')
                elif sym in '%&_#$':
                    buf.append(sym)
                elif sym == '\\':
                    raise SystemExit('line break outside a table: ' + s[max(0, i - 60):i + 20])
                else:
                    raise SystemExit(f'control symbol not handled: \\{sym}')
                continue
            name = m.group(1)
            i += m.end()
            if name in ('textbf', 'loc', 'textit', 'texttt', 'revred'):
                arg, i = one_arg(s, i)
                flush()
                g = {'textbf': replace(f, b=True), 'loc': replace(f, b=True), 'textit': replace(f, i=True),
                     'texttt': replace(f, font=MONO), 'revred': replace(f, shade=REVRED)}[name]
                out.extend(inline(arg, g, raw or name == 'texttt'))
            elif name == 'url':
                arg, i = one_arg(s, i)
                flush()
                out.append((arg, replace(f, font=MONO, color=BLUE, i=False, b=False, url=arg)))
            elif name in ('msec', 'mapp', 'pg', 'pgl', 'mref'):
                arg, i = one_arg(s, i)
                flush()
                if name == 'mref':
                    out.append((label(arg, 0), f))
                else:
                    text = {'msec': 'Section' + NBSP + label(arg, 0) if name == 'msec' else '',
                            'mapp': 'Appendix' + NBSP + label(arg, 0) if name == 'mapp' else '',
                            'pg': 'Page' + NBSP + label('rev:' + arg, 1) if name == 'pg' else '',
                            'pgl': 'Page' + NBSP + label(arg, 1) if name == 'pgl' else ''}[name]
                    out.append((text, replace(f, b=True)))
            elif name == 'pageref':                           # \pageref*{M-label}, page in the manuscript
                arg, i = one_arg(s, i)
                flush()
                out.append((label(arg[2:] if arg.startswith('M-') else arg, 1), f))
            elif name in ACCENT:                              # \v{Z}, \c{c}
                arg, i = one_arg(s, i)
                buf.append(unicodedata.normalize('NFC', arg + ACCENT[name]))
            else:                                             # commands without argument swallow the space after
                while i < n and s[i].isspace():
                    i += 1
                if name in DECLARATION:
                    flush()
                    f = replace(f, **DECLARATION[name])
                elif name == 'par':
                    flush()
                    out.append((PAR, None))
                elif name == 'o':
                    buf.append('ø')
                elif name == 'ldots':
                    buf.append('…')
                else:
                    raise SystemExit(f'command not handled: \\{name} near: {s[max(0, i - 80):i + 40]}')
        elif c == '{':
            arg, i = group(s, i)
            flush()
            out.extend(inline(arg, f, raw))
        elif c == '$':
            j = s.index('$', i + 1)
            flush()
            out.extend(math(s[i + 1:j], f))
            i = j + 1
        elif c == '~':
            buf.append(NBSP)
            i += 1
        elif c.isspace():
            if not buf or buf[-1] != ' ':
                buf.append(' ')
            i += 1
        elif not raw and s.startswith('---', i):
            buf.append('—')
            i += 3
        elif not raw and s.startswith('--', i):
            buf.append('–')
            i += 2
        elif not raw and s.startswith('``', i):
            buf.append('“')
            i += 2
        elif not raw and s.startswith("''", i):
            buf.append('”')
            i += 2
        elif not raw and c == '`':
            buf.append('‘')
            i += 1
        elif not raw and c == "'":
            buf.append('’')
            i += 1
        else:
            buf.append(c)
            i += 1
    flush()
    return out


def tidy(runs):
    """Collapse spaces across run boundaries, trim the ends and merge runs of equal formatting."""
    out, last_space = [], True
    for text, f in runs:
        chars = []
        for ch in text:
            if ch == ' ':
                if last_space:
                    continue
                last_space = True
            else:
                last_space = False
            chars.append(ch)
        if chars:
            text = ''.join(chars)
            if out and out[-1][1] == f:
                out[-1] = (out[-1][0] + text, f)
            else:
                out.append((text, f))
    while out and out[-1][0].endswith(' '):
        text = out[-1][0].rstrip(' ')
        out = out[:-1] + ([(text, out[-1][1])] if text else [])
    return out


def paragraphs(s, f):
    """Runs of each paragraph of a piece of text (split at \\par)."""
    paras, cur = [], []
    for run in inline(s, f):
        if run[0] == PAR:
            paras.append(cur)
            cur = []
        else:
            cur.append(run)
    paras.append(cur)
    return [p for p in (tidy(p) for p in paras) if p]


# ----------------------------------------------------------------------------------------------------
# blocks
# ----------------------------------------------------------------------------------------------------
class State:
    counter = 0      # comment number within the current reviewer
    before = 0.0     # extra space in points asked for by \vspace before the next block


BLOCK = r'\\(?:begin\{(?:center|reply|itemize|tabular)\}|end\{(?:center|reply|itemize)\}|reviewer\{|rcomment\{|rgeneral\{|vspace\{|includegraphics|parbox\{)'
PARA_END = re.compile(r'\n[ \t]*\n|\n[ \t]*(?=' + BLOCK + ')')


def para(runs, st, align='both', **kw):
    block = dict(type='p', runs=runs, align=align, before=st.before, **kw)
    st.before = 0.0
    return block


def parse_table(spec, body, f, st):
    ncol = len(spec.split())
    rows, rule = [], None
    for chunk in re.split(r'\\\\(?:\[[^\]]*\])?', body):
        while True:
            m = re.match(r'\s*\\(toprule|midrule|bottomrule)', chunk)
            if not m:
                break
            rule = {'toprule': 8, 'midrule': 4, 'bottomrule': 8}[m.group(1)]
            chunk = chunk[m.end():]
            if rows and not chunk.strip():
                rows[-1]['below'] = rule
                rule = None
        if not chunk.strip():
            continue
        cells = []
        for cell in re.split(r'(?<!\\)&', chunk):
            cell, span, align = cell.strip(), 1, 'center'
            m = re.match(r'\\multicolumn\{(\d+)\}\{(\w)\}', cell)
            if m:
                span, align = int(m.group(1)), {'l': 'left', 'c': 'center', 'r': 'right'}[m.group(2)]
                cell, _ = group(cell, m.end())
            marked = r'\revredcell' in cell                   # highlight on the text of the cell, not cell shading
            cell = cell.replace(r'\revredcell', '')
            cells.append(dict(runs=tidy(inline(cell, replace(f, shade=REVRED) if marked else f)), span=span, align=align))
        rows.append(dict(cells=cells, above=rule, below=None))
        rule = None
    block = dict(type='tbl', rows=rows, ncol=ncol, before=st.before)
    st.before = 0.0
    return block


def parse_blocks(s, f, st, align='both'):
    out, i, n = [], 0, len(s)
    while True:
        while i < n and s[i].isspace():
            i += 1
        if i >= n:
            return out
        rest = s[i:]
        if rest.startswith(r'\begin{center}'):
            j = s.index(r'\end{center}', i)
            st.before += 4
            out += parse_blocks(s[i + 14:j], f, st, 'center')
            st.before += 6
            i = j + 12
        elif rest.startswith(r'\begin{reply}'):
            j = s.index(r'\end{reply}', i)
            out += parse_blocks(s[i + 13:j], replace(f, i=True), st, align)
            i = j + 11
        elif rest.startswith(r'\begin{itemize}'):
            j = s.index(r'\end{itemize}', i)
            for item in re.split(r'\\item(?![a-zA-Z])', s[i + 15:j])[1:]:
                out.append(para(tidy(inline(item, f)), st, 'both', bullet=True))
            i = j + 13
        elif rest.startswith(r'\reviewer{'):
            arg, i = group(s, i + 9)
            st.counter = 0
            st.before = 0.0
            out.append(para([('Response to Reviewer ' + arg, F())], st, 'left', heading=True))
        elif rest.startswith(r'\rcomment{') or rest.startswith(r'\rgeneral{'):
            numbered = rest.startswith(r'\rcomment{')
            arg, i = group(s, i + 9)
            red = replace(f, color=RED)
            if numbered:
                st.counter += 1
                st.before += 4
            for k, piece in enumerate(re.split(r'\n[ \t]*\n', arg)):
                runs = inline(piece, red)
                if numbered and k == 0:
                    runs = [(f'{st.counter}- ', red)] + runs
                out.append(para(tidy(runs), st, align))
        elif rest.startswith(r'\vspace{'):
            arg, i = group(s, i + 7)
            st.before += float(arg.replace('pt', ''))
        elif rest.startswith(r'\includegraphics'):
            m = re.match(r'\\includegraphics\[width=([0-9.]+)\\textwidth\]\{([^}]+)\}', rest)
            out.append(dict(type='img', file=m.group(2), frac=float(m.group(1)), before=st.before))
            st.before = 0.0
            i += m.end()
        elif rest.startswith(r'\parbox{'):
            width, j = group(s, i + 7)
            content, i = group(s, j)
            inset = round((1 - float(width.replace(r'\textwidth', ''))) / 2 * TEXT_W)
            for runs in paragraphs(content, f):
                out.append(para(runs, st, 'both', inset=inset))
        elif re.match(r'\{[^{}]*\\begin\{tabular\}', rest):          # {\small\upshape \begin{tabular}...}
            inner, i = group(s, i)
            m = re.search(r'\\begin\{tabular\}\{([^}]*)\}', inner)
            decl = [r for r in inline(inner[:m.start()] + 'x', f) if r[0] != PAR][-1][1]
            out.append(parse_table(m.group(1), inner[m.end():inner.index(r'\end{tabular}')], decl, st))
        else:
            m = PARA_END.search(s, i)
            j = m.start() if m else n
            for runs in paragraphs(s[i:j], f):
                heading = all(r[1].b and r[1].size == SIZE['large'] for r in runs) and align != 'center'
                out.append(para([(r[0], F()) for r in runs] if heading else runs, st,
                                'left' if heading else align, heading=heading))
            i = j


# ----------------------------------------------------------------------------------------------------
# WordprocessingML
# ----------------------------------------------------------------------------------------------------
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
WP = 'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"'
A_NS = 'http://schemas.openxmlformats.org/drawingml/2006/main'
PIC_NS = 'http://schemas.openxmlformats.org/drawingml/2006/picture'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'


def run_xml(text, f):
    props = []
    if f.font:
        props.append(f'<w:rFonts w:ascii="{f.font}" w:hAnsi="{f.font}" w:cs="{f.font}"/>')
    if f.b:
        props.append('<w:b/>')
    if f.i:
        props.append('<w:i/>')
    if f.color:
        props.append(f'<w:color w:val="{f.color}"/>')
    if f.size:
        props.append(f'<w:sz w:val="{f.size}"/><w:szCs w:val="{f.size}"/>')
    if f.shade:
        props.append(f'<w:highlight w:val="{f.shade}"/>')
    if f.va:
        props.append(f'<w:vertAlign w:val="{f.va}"/>')
    rpr = '<w:rPr>' + ''.join(props) + '</w:rPr>' if props else ''
    return f'<w:r>{rpr}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


class Doc:
    def __init__(self):
        self.rels = []          # (id, type, target, external)
        self.media = []         # (name, bytes)

    def rel(self, kind, target, external=False):
        rid = f'rId{len(self.rels) + 1}'
        self.rels.append((rid, kind, target, external))
        return rid

    def runs_xml(self, runs):
        out = []
        for text, f in runs:
            if f.url:
                rid = self.rel(REL + '/hyperlink', f.url, True)
                out.append(f'<w:hyperlink r:id="{rid}" w:history="1">{run_xml(text, replace(f, url=None))}</w:hyperlink>')
            else:
                out.append(run_xml(text, f))
        return ''.join(out)

    def para_xml(self, b, after=None, cell=False):
        ppr = []
        if b.get('align') == 'both' and any(f.url for _, f in b['runs']):
            b = dict(b, align='left')                         # a long link cannot be justified without gaps
        if b.get('heading'):
            ppr.append('<w:pStyle w:val="Heading1"/>')
        if b.get('bullet'):
            ppr.append('<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>')
        before = round(b.get('before', 0) * 20)
        spacing = ''
        if before:
            spacing += f' w:before="{before}"'
        if after is None and b.get('bullet'):
            after = 60
        if after is not None:
            spacing += f' w:after="{after}"'
        if cell:
            spacing += ' w:line="240" w:lineRule="auto"'
        if spacing:
            ppr.append(f'<w:spacing{spacing}/>')
        if b.get('inset'):
            ppr.append(f'<w:ind w:left="{b["inset"]}" w:right="{b["inset"]}"/>')
        if b.get('align') and not b.get('heading'):
            ppr.append(f'<w:jc w:val="{b["align"]}"/>')
        ppr = '<w:pPr>' + ''.join(ppr) + '</w:pPr>' if ppr else ''
        return f'<w:p>{ppr}{self.runs_xml(b["runs"])}</w:p>'

    def image_xml(self, b):
        pdf = os.path.join(HERE, 'figures', b['file'])
        stem = os.path.join(BUILD, os.path.splitext(b['file'])[0])
        subprocess.run(['pdftoppm', '-r', '300', '-png', '-singlefile', pdf, stem], check=True)
        data = open(stem + '.png', 'rb').read()
        px_w, px_h = struct.unpack('>II', data[16:24])
        name = os.path.basename(stem) + '.png'
        self.media.append((name, data))
        rid = self.rel(REL + '/image', 'media/' + name)
        cx = round(b['frac'] * TEXT_W * 635)                 # 635 EMU in a twentieth of a point
        cy = round(cx * px_h / px_w)
        before = f'<w:spacing w:before="{round(b["before"] * 20)}" w:after="80"/>'
        return (f'<w:p><w:pPr><w:keepNext/>{before}<w:jc w:val="center"/></w:pPr><w:r><w:drawing>'
                f'<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
                f'<wp:effectExtent l="0" t="0" r="0" b="0"/>'
                f'<wp:docPr id="1" name="Figure R1" descr="Tip displacement over one wave period for three sampling distances"/>'
                f'<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="{A_NS}" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
                f'<a:graphic xmlns:a="{A_NS}"><a:graphicData uri="{PIC_NS}"><pic:pic xmlns:pic="{PIC_NS}">'
                f'<pic:nvPicPr><pic:cNvPr id="0" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr>'
                f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
                f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
                f'</wp:inline></w:drawing></w:r></w:p>')

    def table_xml(self, b):
        chars = [0] * b['ncol']                              # column widths from the longest cell text
        for row in b['rows']:
            if len(row['cells']) == b['ncol']:
                for k, cell in enumerate(row['cells']):
                    chars[k] = max(chars[k], sum(len(t) for t, _ in cell['runs']))
        widths = [max(900, 105 * c + 320) for c in chars]
        total = sum(widths)
        if total > TEXT_W:
            widths = [round(w * TEXT_W / total) for w in widths]
            total = sum(widths)
        out = [f'<w:tbl><w:tblPr><w:tblW w:w="{total}" w:type="dxa"/><w:jc w:val="center"/>'
               '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="100" w:type="dxa"/>'
               '<w:right w:w="100" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>'
               + ''.join(f'<w:gridCol w:w="{w}"/>' for w in widths) + '</w:tblGrid>']
        for row in b['rows']:
            out.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>')
            col = 0
            for cell in row['cells']:
                width = sum(widths[col:col + cell['span']])
                col += cell['span']
                tcpr = f'<w:tcW w:w="{width}" w:type="dxa"/>'
                if cell['span'] > 1:
                    tcpr += f'<w:gridSpan w:val="{cell["span"]}"/>'
                borders = ''
                for side in ('above', 'below'):
                    if row[side]:
                        tag = 'top' if side == 'above' else 'bottom'
                        borders += f'<w:{tag} w:val="single" w:sz="{row[side]}" w:space="0" w:color="000000"/>'
                if borders:
                    tcpr += f'<w:tcBorders>{borders}</w:tcBorders>'
                tcpr += '<w:vAlign w:val="center"/>'
                p = self.para_xml(dict(runs=cell['runs'], align=cell['align']), after=40, cell=True)
                p = p.replace('<w:spacing ', '<w:spacing w:before="40" ', 1)
                out.append(f'<w:tc><w:tcPr>{tcpr}</w:tcPr>{p}</w:tc>')
            out.append('</w:tr>')
        out.append('</w:tbl>')
        spacer = f'<w:p><w:pPr><w:spacing w:before="0" w:after="{round(b["before"] * 20)}" w:line="20" w:lineRule="exact"/></w:pPr></w:p>'
        return (spacer if b['before'] else '') + ''.join(out)

    def document(self, blocks):
        footer = self.rel(REL + '/footer', 'footer1.xml')
        body = []
        for b in blocks:
            if b['type'] == 'p':
                body.append(self.para_xml(b))
            elif b['type'] == 'img':
                body.append(self.image_xml(b))
            else:
                body.append(self.table_xml(b))
        sect = (f'<w:sectPr><w:footerReference w:type="default" r:id="{footer}"/>'
                f'<w:pgSz w:w="{PAGE_W}" w:h="{PAGE_H}"/>'
                f'<w:pgMar w:top="{MARGIN}" w:right="{MARGIN}" w:bottom="{MARGIN}" w:left="{MARGIN}" '
                'w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>')
        return f'{XML}<w:document {W} {R} {WP}><w:body>{"".join(body)}{sect}</w:body></w:document>'


STYLES = f'''{XML}<w:styles {W}>
<w:docDefaults>
<w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}" w:eastAsia="{FONT}"/><w:sz w:val="{BODY}"/><w:szCs w:val="{BODY}"/><w:lang w:val="en-GB" w:eastAsia="en-GB" w:bidi="ar-SA"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="180" w:line="290" w:lineRule="auto"/></w:pPr></w:pPrDefault>
</w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:uiPriority w:val="9"/><w:qFormat/><w:pPr><w:keepNext/><w:spacing w:before="280" w:after="220"/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:bCs/><w:sz w:val="{SIZE['large']}"/><w:szCs w:val="{SIZE['large']}"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Footer"><w:name w:val="footer"/><w:basedOn w:val="Normal"/><w:uiPriority w:val="99"/><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr></w:style>
<w:style w:type="character" w:default="1" w:styleId="DefaultParagraphFont"><w:name w:val="Default Paragraph Font"/><w:uiPriority w:val="1"/><w:semiHidden/></w:style>
</w:styles>'''

NUMBERING = f'''{XML}<w:numbering {W}>
<w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="hybridMultilevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="600" w:hanging="300"/></w:pPr><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}"/></w:rPr></w:lvl></w:abstractNum>
<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>
</w:numbering>'''

SETTINGS = f'''{XML}<w:settings {W}><w:zoom w:percent="100"/><w:defaultTabStop w:val="720"/><w:characterSpacingControl w:val="doNotCompress"/><w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>'''

FOOTER = f'''{XML}<w:ftr {W}><w:p><w:pPr><w:pStyle w:val="Footer"/></w:pPr><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>'''

CONTENT_TYPES = f'''{XML}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Default Extension="png" ContentType="image/png"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>
<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>
<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
</Types>'''

ROOT_RELS = f'''{XML}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL}/officeDocument" Target="word/document.xml"/></Relationships>'''


def main():
    st = State()
    blocks = parse_blocks(load_source(), F(), st)
    if '--maths' in sys.argv:
        src = load_source()
        for snippet in sorted(set(re.findall(r'(?<!\\)\$([^$]+)\$', src))):
            shown = ''.join({'subscript': '_', 'superscript': '^'}.get(f.va, '') + t for t, f in math(snippet, F()))
            print(f'{snippet:45s} {shown}')
    doc = Doc()
    for kind, target in (('styles', 'styles.xml'), ('numbering', 'numbering.xml'), ('settings', 'settings.xml')):
        doc.rel(f'{REL}/{kind}', target)
    document = doc.document(blocks)
    rels = XML + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + ''.join(
        f'<Relationship Id="{rid}" Type="{kind}" Target="{escape(target)}"' + (' TargetMode="External"' if ext else '') + '/>'
        for rid, kind, target, ext in doc.rels) + '</Relationships>'
    os.makedirs(BUILD, exist_ok=True)
    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', CONTENT_TYPES)
        z.writestr('_rels/.rels', ROOT_RELS)
        z.writestr('word/document.xml', document)
        z.writestr('word/_rels/document.xml.rels', rels)
        z.writestr('word/styles.xml', STYLES)
        z.writestr('word/numbering.xml', NUMBERING)
        z.writestr('word/settings.xml', SETTINGS)
        z.writestr('word/footer1.xml', FOOTER)
        for name, data in doc.media:
            z.writestr('word/media/' + name, data)
    kinds = {k: sum(b['type'] == k for b in blocks) for k in ('p', 'img', 'tbl')}
    print(f'wrote {os.path.relpath(OUT, HERE)}: {kinds["p"]} paragraphs, {kinds["img"]} figure, {kinds["tbl"]} table, '
          f'{sum(1 for r in doc.rels if r[3])} links')


if __name__ == '__main__':
    main()
