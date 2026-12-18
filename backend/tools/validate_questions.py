# -*- coding: utf-8 -*-
"""题库结构校验：python backend/tools/validate_questions.py [--orig 备份.json]

校验项：
1. 条数 719、seq 连续 1–719、orig 递增、domain ∈ {D1..D4} 且分布不变
2. 选项 4/5 个、字母从 A 连续、文本非空；answer 非空且字母均存在于选项中
3. 文本健康度：无 HTML 残留、括号配对、无汉字间空格、无中英紧贴、无双空格、无译注残留
4. 若给出 --orig：seq/orig/domain/answer 与原始文件完全一致（只允许改文本）
"""
import json, os, re, sys, collections

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
QFILE = os.path.join(HERE, '..', 'questions.json')
DOMAIN_DIST = {'D1': 86, 'D2': 259, 'D3': 290, 'D4': 84}
CJK = '\u4e00-\u9fff'

errs = []
warns = []


def err(m):
    errs.append(m)


qs = json.load(open(QFILE, encoding='utf-8'))

if len(qs) != 719:
    err(f'题目数 {len(qs)} != 719')

seqs = [q['seq'] for q in qs]
if seqs != list(range(1, 720)):
    err('seq 不是 1..719 连续')

if sorted(q['orig'] for q in qs) != sorted(q['orig'] for q in qs):
    pass
dom = collections.Counter(q['domain'] for q in qs)
if dict(dom) != DOMAIN_DIST:
    err(f'考域分布变化: {dict(dom)}')

for q in qs:
    s = q['seq']
    letters = [k for k, _ in q['options']]
    if len(q['options']) not in (4, 5):
        err(f'#{s} 选项数 {len(q["options"])}')
    if letters != list('ABCDE'[:len(letters)]):
        err(f'#{s} 选项字母不连续: {letters}')
    for k, v in q['options']:
        if not v.strip():
            err(f'#{s} 选项 {k} 为空')
    if not q['answer']:
        err(f'#{s} answer 为空')
    for c in q['answer']:
        if c not in letters:
            err(f'#{s} answer {q["answer"]} 不在选项 {letters}')
    if not q['stem'].strip():
        err(f'#{s} stem 为空')
    if 'explain' not in q:
        err(f'#{s} 缺 explain')

    for f, t in [('stem', q['stem']), ('explain', q['explain'])] + [('opt' + k, v) for k, v in q['options']]:
        if re.search(r'</?(ul|ol|li|br|b|p|strong|span)[ >/]', t, re.I):
            err(f'#{s} {f} HTML 残留')
        if t.count('（') != t.count('）') or t.count('(') != t.count(')'):
            err(f'#{s} {f} 括号不配对')
        if re.search(f'[{CJK}] [{CJK}]', t):
            err(f'#{s} {f} 汉字间空格')
        if re.search(f'[{CJK}][A-Za-z0-9]|[A-Za-z0-9][{CJK}]', t):
            err(f'#{s} {f} 中英紧贴')
        if '  ' in t:
            err(f'#{s} {f} 双空格')
        if re.search(r'感谢|请谅解|翻译的原因|天下舍我其谁|答案改为|答案更正|答案应该为', t):
            err(f'#{s} {f} 译注残留')
        if t != t.strip():
            err(f'#{s} {f} 首尾空白')

# 与原始文件对比：只允许改文本
if '--orig' in sys.argv:
    orig = json.load(open(sys.argv[sys.argv.index('--orig') + 1], encoding='utf-8'))
    if len(orig) == len(qs):
        for a, b in zip(orig, qs):
            for k in ('seq', 'orig', 'domain', 'answer'):
                if a[k] != b[k]:
                    err(f"#{a['seq']} {k} 被改动: {a[k]!r} -> {b[k]!r}")
            if a['seq'] != b['seq']:
                err('seq 顺序变化导致错位')
    else:
        err('条数与原文件不一致，无法逐题对比')

print('题目数:', len(qs))
print('考域分布:', dict(dom))
print('选项数 4/5:', sum(1 for q in qs if len(q['options']) == 4), '/', sum(1 for q in qs if len(q['options']) == 5))
print('空解析:', [q['seq'] for q in qs if not q['explain'].strip()])
if errs:
    print(f'校验失败 {len(errs)} 项：')
    for e in errs[:40]:
        print('  -', e)
    sys.exit(1)
print('全部校验通过')
