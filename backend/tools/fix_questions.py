# -*- coding: utf-8 -*-
"""题库文本修正主脚本：按「P0 补丁 → 专有名词归一 → 排版清洗 → 润色规则 → 解析风格重写 → 术语校订」
六步处理 backend/questions.json，并输出改动统计。

「解析风格重写」以 tools/style_rewrites.json 为准，覆盖全部 719 题的 explain：
首句点明正确服务/概念 → 一句排除干扰项 → 以「因此选 X。」收尾（多选按字母序「因此选 A、E。」）。

用法：
    python backend/tools/fix_questions.py            # 应用并写回 questions.json
    python backend/tools/fix_questions.py --check    # 只统计不改文件
"""
import json, os, re, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from p0_patch import P0
from aws_terms import FIX, EXPAND, REGEX_FIX, POLISH
from term_fixes import apply_term_fixes

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

QFILE = os.path.join(HERE, '..', 'questions.json')
STYLE_FILE = os.path.join(HERE, 'style_rewrites.json')

CJK = r'\u4e00-\u9fff'


def _apply_mapping(text, mapping, guard):
    """单次交替正则替换；guard 返回 False 则保留原样。长串优先，避免二次命中。"""
    if not text:
        return text
    keys = sorted(mapping, key=len, reverse=True)
    pat = re.compile('|'.join(re.escape(k) for k in keys))

    def repl(m):
        k = m.group(0)
        if guard and not guard(text, m.start(), m.end()):
            return k
        return mapping[k]

    return pat.sub(repl, text)


def expand_guard(text, s, e):
    """若紧跟（或位于）英文括号（已含英文对照），跳过扩展。"""
    after = text[e:e + 2].lstrip()
    if after[:1] in ('（', '('):
        return False
    before = text[max(0, s - 1):s]
    if before in ('（', '('):
        return False
    return True


def apply_expand(text):
    return _apply_mapping(text, dict(EXPAND), expand_guard)


def apply_fix(text):
    text = _apply_mapping(text, dict(FIX), None)
    for pat, repl in REGEX_FIX:
        text = re.sub(pat, repl, text)
    return text


# --------------------------------------------------------------- 排版规则
RE_HAN_SPACE = re.compile(r'(?<=[' + CJK + r'])[ \t]+(?=[' + CJK + r'])')
RE_CJK_ALNUM = re.compile(r'(?<=[' + CJK + r'])(?=[A-Za-z0-9])')
RE_ALNUM_CJK = re.compile(r'(?<=[A-Za-z0-9#])(?=[' + CJK + r'])')
RE_SPACE_AFTER_CN_PUNCT = re.compile(r'(?<=[，。、；：！？）])[ \t]+(?=[^\s])')
RE_SPACE_BEFORE_CN_PUNCT = re.compile(r'[ \t]+(?=[，。、；：！？）])')
RE_MULTI_SPACE = re.compile(r'[ \t]{2,}')
RE_ANY_PAREN = re.compile(r'([（(])([^()（）]*)([)）])')


def norm_parens(text):
    def fix(m):
        open_c, inner, close_c = m.group(1), m.group(2).strip(), m.group(3)
        if open_c == '(' and re.search('[' + CJK + ']', inner):
            return '（' + inner + '）'   # 含中文的括号统一全角
        return open_c + inner + close_c

    text = RE_ANY_PAREN.sub(fix, text)
    return text


def format_text(text, log=None):
    if not text:
        return text
    orig = text
    text = text.replace('\u00a0', ' ')
    # 1) 汉字之间的 PDF 断行空格
    text = RE_HAN_SPACE.sub('', text)
    # 2) 中文标点两侧多余空格
    text = RE_SPACE_AFTER_CN_PUNCT.sub('', text)
    text = RE_SPACE_BEFORE_CN_PUNCT.sub('', text)
    # 3) 中英文 / 数字 与汉字之间补一个空格
    text = RE_CJK_ALNUM.sub(' ', text)
    text = RE_ALNUM_CJK.sub(' ', text)
    # 4) 括号全半角统一：内含中文用全角，纯英文用半角
    text = norm_parens(text)
    # 5) 连续空格压缩
    text = RE_MULTI_SPACE.sub(' ', text)
    text = text.strip()
    if log is not None and text != orig:
        log['format'] += 1
    return text


# --------------------------------------------------------------- 润色规则（P2）
def polish_text(text):
    if not text:
        return text
    for a, b in POLISH:
        if a in text:
            text = text.replace(a, b)
    return text


def transform(text, stats, where):
    if not text:
        return text
    t = apply_expand(text)
    t = apply_fix(t)
    t = format_text(t, stats)
    t = polish_text(t)
    if t != text:
        stats['fields'] += 1
        stats['by_where'][where] += 1
    return t


def main():
    check = '--check' in sys.argv
    qs = json.load(open(QFILE, encoding='utf-8'))
    assert len(qs) == 719, len(qs)
    log = collections.Counter()
    stats = collections.Counter()
    stats['by_where'] = collections.Counter()

    # 1) P0 补丁
    for seq, patch in P0.items():
        q = qs[seq - 1]
        assert q['seq'] == seq
        if 'stem' in patch:
            q['stem'] = patch['stem']
        if 'explain' in patch:
            q['explain'] = patch['explain']
        if 'options_full' in patch:
            q['options'] = [list(o) for o in patch['options_full']]
        if 'options' in patch:
            old = dict(q['options'])
            new = []
            changed_letters = set()
            for k, v in q['options']:
                if k in patch['options']:
                    nv = patch['options'][k]
                    if nv is None:
                        continue
                    if nv != v:
                        changed_letters.add(k)
                    new.append((k, nv))
                else:
                    new.append((k, v))
            # 删除选项后，后续字母前移
            if any(v is None for v in patch['options'].values()):
                letters = 'ABCDEFG'
                new = [(letters[i], v) for i, (_, v) in enumerate(new)]
            q['options'] = new
        log['p0'] += 1

    # 2) 文本归一（stem / options）；迭代至稳定，保证脚本幂等
    #    注意：explain 不参与归一，最终以第 3 步 style_rewrites.json 为准（已按排版规则写定）
    for _pass in range(4):
        changed = 0
        for q in qs:
            before = (q['stem'], [v for _, v in q['options']])
            q['stem'] = transform(q['stem'], stats, 'stem')
            q['options'] = [[k, transform(v, stats, 'option')] for k, v in q['options']]
            after = (q['stem'], [v for _, v in q['options']])
            if before != after:
                changed += 1
        print(f'  pass {_pass + 1}: 改动 {changed} 题')
        if not changed:
            break

    # 3) 解析风格重写：全量覆盖 explain，作为最终解释文本（幂等）
    style = json.load(open(STYLE_FILE, encoding='utf-8'))
    assert len(style) == len(qs) and all(str(q['seq']) in style for q in qs), 'style_rewrites.json 未覆盖全部题目'
    rewritten = 0
    for q in qs:
        new = style[str(q['seq'])]
        if new != q['explain']:
            q['explain'] = new
            rewritten += 1
    print(f'解析风格重写：{rewritten} 题更新，共 {len(style)} 条')

    # 3.5) 术语校订：把机翻/非官方 AWS 中文表述统一为官方术语（term_fixes.py，幂等）
    tfix = 0
    for q in qs:
        for key in ('stem', 'explain'):
            nv = apply_term_fixes(q[key])
            if nv != q[key]:
                q[key] = nv
                tfix += 1
        opts = []
        for k, v in q['options']:
            nv = apply_term_fixes(v)
            if nv != v:
                tfix += 1
            opts.append([k, nv])
        q['options'] = opts
    print(f'术语校订：{tfix} 处字段更新')

    # 4) 打印统计
    print('P0 补丁题数:', log['p0'])
    print('有改动字段数:', stats['fields'], dict(stats['by_where']))
    for q in qs:
        pass
    if check:
        print('check 模式，不写入')
        return
    with open(QFILE, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(qs, f, ensure_ascii=False, indent=2)
        f.write('\n')
    print('已写入', QFILE)


if __name__ == '__main__':
    main()
