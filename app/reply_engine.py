# -*- coding: utf-8 -*-
"""reply_engine.py - 文字分身：检索 + 提示词 + LLM 生成（通用化版本）

配置通过环境变量或项目根目录 `.env` 注入，不包含任何真实聊天记录或账号信息。
"""
import io
import json
import os
import re
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORPUS = os.path.join(ROOT, 'data', 'corpus', 'messages.jsonl')
STYLE = os.path.join(ROOT, 'profile', 'style_card.md')
FRIEND = os.path.join(ROOT, 'profile', 'friend_profile.md')
MEM = os.path.join(ROOT, 'profile', 'memories.jsonl')
LATEST_STATE = os.path.join(ROOT, 'profile', 'latest_state.md')
API = os.environ.get('LLM_API_URL', 'https://api.example.com/v1/chat/completions')
MODEL = os.environ.get('LLM_MODEL', 'example-model')
PERSONA_NAME = os.environ.get('PERSONA_NAME', '示例角色')
FRIEND_NAME = os.environ.get('FRIEND_NAME', '示例对象')


def _env_file_value(key):
    try:
        for ln in io.open(os.path.join(ROOT, '.env'), encoding='utf-8').read().splitlines():
            if ln.startswith(key + '='):
                return ln.split('=', 1)[1].strip()
    except OSError:
        pass
    return ''


def _key():
    return os.environ.get('LLM_API_KEY') or _env_file_value('LLM_API_KEY')


def load_all():
    msgs = [json.loads(l) for l in io.open(CORPUS, encoding='utf-8') if l.strip()]
    style = io.open(STYLE, encoding='utf-8').read()
    friend = io.open(FRIEND, encoding='utf-8').read()
    mem = [json.loads(l) for l in io.open(MEM, encoding='utf-8') if l.strip()]
    return msgs, style, friend, mem


def load_latest_state():
    try:
        return io.open(LATEST_STATE, encoding='utf-8').read().strip()
    except Exception:
        return ''


def _clean(t):
    return ''.join(ch for ch in t if ('\u4e00' <= ch <= '\u9fff') or ch.isalnum() or ch in '?？!！~`')


def bigrams(t):
    t = _clean(t)
    if len(t) < 2:
        return {t} if t else set()
    return {t[i:i + 2] for i in range(len(t) - 1)}


def score(qbg, t):
    tb = bigrams(t)
    if not qbg or not tb:
        return 0.0
    inter = len(qbg & tb)
    return inter / (len(qbg) ** 0.5 * len(tb) ** 0.5 + 1e-9)


def make_sessions(msgs, gap=1800):
    sess = []
    cur = []
    for m in msgs:
        if cur and m['epoch'] - cur[-1]['epoch'] > gap:
            sess.append(cur)
            cur = []
        cur.append(m)
    if cur:
        sess.append(cur)
    return sess


def fmt_line(m, terse=False):
    who = '我' if m['from'] == 'me' else '对方'
    if terse:
        return '%s: %s' % (who, m['text'])
    return '[%s] %s: %s' % (m['ts'][5:16], who, m['text'])


def build_history_text(history, n=40):
    h = history[-n:]
    return '\n'.join(fmt_line(m) for m in h)


def retrieve_context(history, msgs, k_sess=2, k_mem=14):
    """返回 (检索到的历史片段列表, 相关记忆列表)。"""
    q = ' '.join(m['text'] for m in history[-8:])
    qbg = bigrams(q)
    sess = make_sessions(msgs)
    ranked = []
    for s in sess:
        txt = ' '.join(m['text'] for m in s)
        sc = score(qbg, txt)
        if sc > 0:
            ranked.append((sc, s))
    ranked.sort(key=lambda x: -x[0])
    picked = [s for sc, s in ranked[:k_sess]]
    mem_rank = []
    for mem in _MEM_CACHE:
        mtxt = mem.get('text', '') + ' ' + mem.get('quote', '')
        mem_rank.append((score(qbg, mtxt), mem))
    mem_rank.sort(key=lambda x: -x[0])
    return picked, [m for sc, m in mem_rank[:k_mem]]


_MEM_CACHE = []
_MSGS_CACHE = []
_STYLE_CACHE = ''
_FRIEND_CACHE = ''


def load_context():
    global _MEM_CACHE, _MSGS_CACHE, _STYLE_CACHE, _FRIEND_CACHE
    msgs, style, friend, mem = load_all()
    _MSGS_CACHE, _STYLE_CACHE, _FRIEND_CACHE, _MEM_CACHE = msgs, style, friend, mem
    return {'msgs': msgs, 'style': style, 'friend': friend, 'mem': mem}


def build_system(style, friend, mem_list, latest_state=''):
    mem_txt = '\n'.join(('- %s %s' % (m.get('date', ''), m.get('text', ''))) for m in mem_list)
    state_block = ('【最新状态 / 纠正（最高优先级）】\n' + latest_state + '\n\n') if latest_state else ''
    return f'''你现在是「{PERSONA_NAME}」，正在回复对话对象「{FRIEND_NAME}」。
只输出 JSON，不要输出其他内容。

【输出格式】
{{"messages":["..."],"handoff":false,"confidence":0.8}}

【聊天规则】
- messages 为 1~4 条短消息；通常 1~2 条即可，不要把每句话都拆成碎片。
- 按【说话风格卡】表达；不要客服腔、不要长篇解释、不要总结。
- 不要重复对方刚说的话；不要编造记忆中没有的事实。
- 涉及转账/金钱、健康、感情纠纷、承诺、见面约定、道歉等敏感场景，或对方询问身份时：handoff 置为 true，messages 留空。
- 先读最近聊天记录，再回复最后一条消息。

{state_block}【说话风格卡】
{style}

【你和 {FRIEND_NAME} 的关系】
{friend}

【你记得的事（只可用这些）】
{mem_txt}

只输出一个 JSON 对象。'''


def build_user(history, style_retrieved=None, mem_list=None):
    hist = build_history_text(history, 40)
    extra = ''
    if style_retrieved:
        extra = '\n\n【过去类似对话片段（只作风格参考）】\n' + '\n---\n'.join(
            '\n'.join(fmt_line(m) for m in s[:30]) for s in style_retrieved[:2])
    lt = time.localtime()
    wd = ['一', '二', '三', '四', '五', '六', '日'][lt.tm_wday]
    now_s = time.strftime('%Y-%m-%d %H:%M', lt)
    return f'【现在】{now_s}（周{wd}）。\n【最近聊天记录】\n{hist}\n{extra}\n\n请回复对方最后一条消息。只输出 JSON。'


def call_llm(system, user, api_key, temperature=0.85, max_tokens=400):
    body = {
        'model': MODEL,
        'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}],
        'max_tokens': max_tokens,
        'temperature': temperature,
        'response_format': {'type': 'json_object'},
    }
    r = requests.post(API, json=body,
                      headers={'Authorization': 'Bearer ' + api_key, 'Content-Type': 'application/json'},
                      timeout=180)
    j = r.json()
    if r.status_code != 200:
        raise RuntimeError('llm %s %s' % (r.status_code, str(j)[:200]))
    return j['choices'][0]['message']['content']


def parse_reply(txt):
    try:
        j = json.loads(txt)
    except Exception:
        m = re.search(r'\{.*\}', txt, re.S)
        j = json.loads(m.group(0)) if m else {}
    ms = j.get('messages', [])
    if isinstance(ms, str):
        ms = [ms]
    ms = [str(x).strip() for x in ms if str(x).strip()]
    return {'messages': ms, 'handoff': bool(j.get('handoff')), 'confidence': j.get('confidence', 0)}


def is_sensitive(text):
    return bool(re.search(r'对不起|抱歉|原谅我|赔钱|吵架|绝交|分手|不想活|自杀|抑郁', text or ''))


def generate_reply(history, msgs=None, style=None, friend=None, mem=None, cutoff=None, *, do_retrieve=True):
    """history: 归一化消息 dict 列表（越靠后越新）。生成一轮回复。"""
    if history and history[-1].get('from') == 'friend' and is_sensitive(history[-1].get('text', '')):
        return {'messages': [], 'handoff': True, 'confidence': 1.0}
    if msgs is None:
        load_context()
        msgs = _MSGS_CACHE
        style = _STYLE_CACHE
        friend = _FRIEND_CACHE
        mem = _MEM_CACHE
    if cutoff is not None:
        train = [m for m in msgs if m['epoch'] < cutoff]
        mem = [m for m in mem if (m.get('date') or '') < time.strftime('%Y-%m-%d', time.localtime(cutoff))]
    else:
        train = msgs
    if do_retrieve:
        sess, mem_sel = retrieve_context(history, train, 2, 14)
    else:
        sess, mem_sel = [], mem[:14]
    state_txt = load_latest_state()
    sysp = build_system(style, friend, mem_sel, state_txt)
    userp = build_user(history, sess, mem_sel)
    txt = call_llm(sysp, userp, _key(), temperature=0.85, max_tokens=400)
    return parse_reply(txt)


def generate_proactive(history, msgs=None, style=None, friend=None, mem=None):
    """主动开场：用当前时间 + 最近聊天 + 记忆，生成 1~2 条随手消息。"""
    if msgs is None:
        load_context()
        msgs = _MSGS_CACHE
        style = _STYLE_CACHE
        friend = _FRIEND_CACHE
        mem = _MEM_CACHE
    lt = time.localtime()
    wd = ['一', '二', '三', '四', '五', '六', '日'][lt.tm_wday]
    now_s = time.strftime('%Y-%m-%d %H:%M', lt)
    last = history[-1]['epoch'] if history else 0
    gap_min = int(max(0, time.time() - last) // 60) if last else 0
    recent_cut = time.strftime('%Y-%m-%d', time.localtime(time.time() - 3 * 86400))
    mem_sorted = sorted([m for m in mem if (m.get('date') or '') >= recent_cut], key=lambda m: (m.get('date') or ''))[-12:]
    mem_txt = '\n'.join('- %s %s' % (m.get('date', ''), m.get('text', '')) for m in mem_sorted)
    latest = load_latest_state()
    state_block = ('【最新状态 / 纠正（最高优先级）】\n' + latest + '\n\n') if latest else ''
    system = f'''你现在是「{PERSONA_NAME}」，想主动给对话对象「{FRIEND_NAME}」发 1~3 条短消息。只输出 JSON，不要输出其他内容。

【输出格式】
{{"messages":["..."],"handoff":false,"confidence":0.8}}

【规则】
- 风格按【说话风格卡】；不要客服腔、不要解释自己、不要提 AI/模型/提示词/定时。
- 只聊最近聊天中出现过的话题，不要编造事实。
- 输出 JSON。

{state_block}【说话风格卡】
{style}

【你和 {FRIEND_NAME} 的关系】
{friend}

【你记得的事】
{mem_txt}

只输出 JSON。'''
    hist_txt = build_history_text(history, 30)
    user = f'''现在是 {now_s}（周{wd}）。距离上次消息约 {gap_min} 分钟。

【最近聊天】
{hist_txt}

请写一条自然的主动开场消息。只输出 JSON。'''
    txt = call_llm(system, user, _key(), temperature=0.95, max_tokens=220)
    return parse_reply(txt)


def review_outgoing(messages, history):
    """发送前事实审查。返回 {'ok': bool, 'reason': str}。审查失败也当不通过。"""
    state = load_latest_state()
    hist_txt = build_history_text(history, 20)
    now_s = time.strftime('%Y-%m-%d %H:%M', time.localtime())
    system = '你是严格的消息发送前审查员。你只做判断，不聊天。只输出 JSON。'
    user = f'''现在 {now_s}。

【最新状态 / 纠正（优先级最高）】
{state}

【最近聊天记录（越后越新）】
{hist_txt}

【{PERSONA_NAME} 准备发给 {FRIEND_NAME} 的消息】
{json.dumps(messages, ensure_ascii=False)}

请逐条检查：
1. 是否与最新状态或最近聊天矛盾；
2. 是否编造没有依据的具体事实；
3. 是否暴露 AI / 助手 / 模板腔；
4. 是否接住对方最新消息，避免答非所问；
5. 是否重复最近已经发过的内容。
完全没问题输出 {{"ok": true, "reason": ""}}；否则输出 {{"ok": false, "reason": "具体原因"}}。只输出 JSON。'''
    try:
        txt = call_llm(system, user, _key(), temperature=0.0, max_tokens=200)
        j = json.loads(txt)
        ok = j.get('ok')
        if isinstance(ok, str):
            ok = ok.strip().lower() in ('true', '1', 'yes', 'ok')
        return {'ok': bool(ok), 'reason': str(j.get('reason', ''))[:200]}
    except Exception as e:
        return {'ok': False, 'reason': 'review error: ' + repr(e)[:120]}