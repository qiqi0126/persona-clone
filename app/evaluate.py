# -*- coding: utf-8 -*-
"""evaluate.py - 留出集评测框架（通用化版本）

用法：
  EVAL_CUTOFF=2026-01-01 python app/evaluate.py
"""
import io
import json
import os
import statistics
import sys
import time

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'app'))
import reply_engine  # noqa: E402

EVALDIR = os.path.join(ROOT, 'eval')
os.makedirs(EVALDIR, exist_ok=True)
OUT = os.path.join(EVALDIR, 'eval_result.json')

msgs, style, friend, mem = reply_engine.load_all()
CUTOFF_STR = os.environ.get('EVAL_CUTOFF', '2026-01-01')
cut_idx = next((i for i, m in enumerate(msgs) if m['ts'] >= CUTOFF_STR), len(msgs))
if cut_idx >= len(msgs):
    raise SystemExit('cutoff 之后没有评测数据，请调整 EVAL_CUTOFF')
cut_epoch = msgs[cut_idx]['epoch']
hist = msgs[:cut_idx]
hold = msgs[cut_idx:]

turns = []
i = 0
while i < len(hold):
    if hold[i]['from'] == 'me':
        st = i
        arr = []
        while i < len(hold) and hold[i]['from'] == 'me':
            arr.append(hold[i]); i += 1
        turns.append({'gidx': cut_idx + st, 'actual': arr})
    else:
        i += 1

print('holdout msgs', len(hold), 'turns', len(turns))
k = min(24, len(turns))
sel = [turns[int(i * (len(turns) - 1) / max(1, k - 1))] for i in range(k)] if k > 1 else turns
sel = sorted(set(t['gidx'] for t in sel))

# 可在此补充你希望评测统计的口头禅 / 禁用表达
TOP_PHRASES = []
BANNED = ['作为一个', '首先', '其次', '最后', '总而言之', '希望对你有帮助', '我理解你的感受', '你可以尝试', '建议你', '如果你需要', '我很抱歉']

cases = []
start = time.time()
for n, gidx in enumerate(sel):
    t = next(x for x in turns if x['gidx'] == gidx)
    context = msgs[max(0, gidx - 40):gidx]
    try:
        res = reply_engine.generate_reply(context, msgs=msgs, style=style, friend=friend, mem=mem,
                                          cutoff=cut_epoch, do_retrieve=True)
    except Exception as e:
        print('CASE %d ERR %r' % (n, e))
        res = {'messages': [], 'handoff': False, 'confidence': 0, 'error': repr(e)[:200]}
    actual = [x['text'] for x in t['actual']]
    gen = res.get('messages', [])
    at = ''.join(actual); gt = ''.join(gen)

    def bg(s):
        s = reply_engine._clean(s)
        return {s[i:i+2] for i in range(len(s)-1)} if len(s) >= 2 else ({s} if s else set())

    ab, gb = bg(at), bg(gt)
    jac = len(ab & gb) / len(ab | gb) if (ab or gb) else 0
    hit = any(x in gt for x in TOP_PHRASES)
    banned = [b for b in BANNED if b in gt]
    cases.append({
        'n': n, 'gidx': gidx, 'time': msgs[gidx]['ts'],
        'context_last': context[-6:] if context else [],
        'actual': actual, 'gen': gen,
        'handoff': res.get('handoff'), 'confidence': res.get('confidence'),
        'err': res.get('error'),
        'metrics': {
            'actual_n': len(actual), 'gen_n': len(gen),
            'actual_chars': [len(x) for x in actual], 'gen_chars': [len(x) for x in gen],
            'bigram_jaccard': round(jac, 3), 'top_phrase_hit': hit, 'banned_hits': banned
        }
    })
    print('case %d @%s actual=%s gen=%s' % (n, msgs[gidx]['ts'][5:16], actual[:3], gen[:3]))
    time.sleep(0.3)

summ = {}
all_actual = [x for c in cases for x in c['actual']]
all_gen = [x for c in cases for x in c['gen']]
summ['n_cases'] = len(cases)
summ['actual_msgs_per_turn'] = round(statistics.mean([c['metrics']['actual_n'] for c in cases]), 2)
summ['gen_msgs_per_turn'] = round(statistics.mean([c['metrics']['gen_n'] for c in cases]), 2)
summ['actual_len_median'] = statistics.median([len(x) for x in all_actual]) if all_actual else 0
summ['gen_len_median'] = statistics.median([len(x) for x in all_gen]) if all_gen else 0
summ['actual_len_mean'] = round(statistics.mean([len(x) for x in all_actual]), 1) if all_actual else 0
summ['gen_len_mean'] = round(statistics.mean([len(x) for x in all_gen]), 1) if all_gen else 0
summ['avg_bigram_jaccard'] = round(statistics.mean([c['metrics']['bigram_jaccard'] for c in cases]), 3)
summ['top_phrase_hit_rate'] = round(sum(1 for c in cases if c['metrics']['top_phrase_hit']) / len(cases), 3) if cases else 0
summ['banned_hits'] = sum(len(c['metrics']['banned_hits']) for c in cases)
summ['handoff_rate'] = round(sum(1 for c in cases if c['handoff']) / len(cases), 3) if cases else 0
summ['elapsed_sec'] = round(time.time() - start, 1)

result = {'config': {'holdout_start': CUTOFF_STR, 'train_msgs': len(hist), 'holdout_msgs': len(hold),
                     'turn_count': len(turns), 'sampled_cases': len(cases)},
          'summary': summ, 'cases': cases}
io.open(OUT, 'w', encoding='utf-8').write(json.dumps(result, ensure_ascii=False, indent=1))
print(json.dumps(summ, ensure_ascii=False))
print('saved', OUT)