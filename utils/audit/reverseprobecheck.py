#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""reverseprobecheck.py —— 「反向探针」声明 ⇄ 同页是否有可证伪的反向动作（第 160 项，第 289 天新立）

## 立这一项的原因

本库关于验证已有 verifyevidencecheck（验证节里有没有命令）、expectcheck（预期输出）、
pitfallcovercheck（易错点覆盖率）、nullguardcheck（SUM 空集 NULL）、dangerfixcheck（danger 有无正确写法）。
**没有一道门问「页面上声称『含反向探针』『反向探针证明拦截来自 X』，
同页到底有没有写清『去掉 X 之后必须能插入/必须失败』这个可证伪的反向动作」。**

反向探针是近 20 个计费/对账类专题反复使用的关键手法：正向断言「有索引时重复行被拒」
并不能证明拦截真的来自那条索引（可能是别的约束碰巧挡住了）。只有补一条反向动作——
「删掉/替换那条索引后，同样的重复行必须能插进去」——才算可证伪。
写作时常见的情况是：正文写了「含反向探针」，实际只在断言表里列了一行
`C7 反向探针 → PASS`，没有写「去掉什么、预期什么」。渲染正常、判据表齐全、
verifyevidencecheck 也绿（有命令），读者却无法复核这个探针到底证伪了什么。

第 289 天建 docs/Backend/PortContainerOps 前先把这道门立起来：当天新写的页面里
所有「反向探针」声明必须同页给出可证伪的反向动作。

## 判据（结构错报 E，内容欠账报 W）

    E0 ROOT_NOT_FOUND   给定根目录不存在
    E1 NO_PAGES         一个 Markdown 都没扫到（活性：拒绝空集全绿）
    E2 READ_FAIL        页面读不了
    W1 NO_REVERSE_ACTION  声明了反向探针，但同页找不到「去掉/删/替换/无…时」+「必须能/必须失败/可插入」的可证伪句
    W2 CLAIM_ONLY       只有「反向探针」字样出现在断言表/一句话里，没有任何动词性反向描述

为什么内容问题只报 W（与 calibercheck 同一条纪律）：
反向动作是否「可证伪」依赖语义，脚本只能按关键词粗判；估出来的数不能当门禁。
真正要拦的是结构性错误（根目录/空集/读失败），那才是 E。

## 口径（被真实语料打出来的几条）

1. 先剥围栏再剥行内代码：示例/断言表里的「反向探针」字样不算作者主张，
   但围栏里若同时出现「删/无 + 必须能插入」也算反向动作（护住实践页）。
2. 声明识别：句中出现「反向探针」或「反证」「反向用例」「反向验证」。
3. 反向动作识别：同一页（围栏内或正文）出现
   (删|改成|去掉|移除|替换|无|没有|不带) ... (必须能|必须失败|可插入|可成功|应能|能插进|才行)
   在 80 字符窗口内，或出现「影子表」「对照表」「不带索引」。
4. 一页有多处声明但至少一处带反向动作 → 只记该页一次通过，不报 W。
5. 只扫 .md，避免把脚本源码注释当声明。

## 用法

    python3 utils/audit/reverseprobecheck.py                 # 扫 docs 与 project
    python3 utils/audit/reverseprobecheck.py --root docs
    python3 utils/audit/reverseprobecheck.py --selftest      # 自测
退出码：0 = 无 E；1 = 有 E 或活性失败；2 = 用法错误
"""
import os, re, sys, argparse, tempfile

CLAIM = re.compile(r'反向探针|反证|反向用例|反向验证')
# 反向动作：去掉类动词 + 可证伪结果词，同窗口出现
REMOVE = re.compile(r'删[掉除]?|改成|改掉|去掉|移除|替换|无(?!效)|没有|不带|影子表|对照表')
VERIFY = re.compile(r'必须能|必须失败|必须被|可插入|可成功|应能|能插进|才行|应当成功|必须报|不允许|允许插|看不到|检出率下降|是否显著|是否恶化|显著恶化|不再|归零|报错|观察')

def strip_code(text):
    """剥掉围栏与行内代码，返回 (正文, 保留的围栏文本)"""
    text = re.sub(r'```.*?```', '', text, flags=re.S)
    text = re.sub(r'`[^`\n]*`', '', text)
    return text

def has_claim(text):
    return bool(CLAIM.search(text))

def has_reverse_action(text):
    """在整页文本（含围栏）里找可证伪的反向动作"""
    for m in REMOVE.finditer(text):
        window = text[m.start():m.start()+120]
        if VERIFY.search(window):
            return True
    # 明确的影子表/对照表反向写法
    if '影子表' in text and re.search(r'允许|可插|能插|成功', text):
        return True
    return False

def scan_file(path):
    try:
        s = open(path, encoding='utf-8').read()
    except Exception as e:
        return [('E2', str(e))]
    prose = strip_code(s)
    if not has_claim(prose):
        return []
    if has_reverse_action(s):   # 含围栏，实践页的反向动作常在代码块里
        return []
    # 声明了但找不到反向动作
    if len(CLAIM.findall(prose)) == 1 and len(prose) < 4000:
        return [('W2', 'claim-only')]
    return [('W1', 'no reverse action')]

def selftest():
    results = []
    def check(name, text, expected):
        d = tempfile.mkdtemp()
        p = os.path.join(d, 'x.md')
        open(p, 'w', encoding='utf-8').write(text)
        codes = [c for c, _ in scan_file(p)]
        got = codes[0] if codes else 'PASS'
        results.append((name, got == expected, got, expected))
    check('claim with reverse action',
          '含一条反向探针：删掉索引后同样的重复行必须能插进影子表。',
          'PASS')
    check('claim only',
          '本页含反向探针。', 'W2')
    check('claim in prose no action',
          '这一段讲反向探针的手法，正文较长。' + ('补充内容。'*1200), 'W1')
    check('no claim',
          '这一页只讲正向断言与唯一键的粒度。', 'PASS')
    check('shadow table reverse',
          'C7 反向探针：无触发器的影子表允许负数插入。', 'PASS')
    check('claim in fence ignored',
          '```python\n# 反向探针\n```\n正文没有声明。', 'PASS')
    check('remove without verify word',
          '含反向探针：删掉那条索引。' + ('补充。'*1600), 'W1')
    check('verify word adjacent',
          '反向探针：不带唯一键时必须能插入重复行。', 'PASS')
    ok = sum(1 for _, p, _, _ in results if p)
    for name, p, got, exp in results:
        print(('PASS' if p else 'FAIL'), name, f'got={got} exp={exp}')
    print(f'SELFTEST {ok}/{len(results)}')
    return ok == len(results)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', nargs='*', default=['docs', 'project'])
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--verbose', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        sys.exit(0 if selftest() else 1)
    roots = [r for r in a.root if os.path.isdir(r)]
    if not roots:
        print('E0 ROOT_NOT_FOUND', a.root)
        return 2
    pages = []
    for r in roots:
        for dp, _, fs in os.walk(r):
            for f in fs:
                if f.endswith('.md'):
                    pages.append(os.path.join(dp, f))
    if not pages:
        print('E1 NO_PAGES')
        return 1
    by = {}
    for p in pages:
        for code, msg in scan_file(p):
            by[code] = by.get(code, 0) + 1
            if code.startswith('E') or a.verbose:
                print(code, p, msg)
    print('pages=%d findings=%d %s' % (
        len(pages), sum(by.values()),
        ' '.join(f'{k}={v}' for k, v in sorted(by.items()))))
    return 1 if any(k.startswith('E') for k in by) else 0

if __name__ == '__main__':
    sys.exit(main())
