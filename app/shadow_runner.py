# -*- coding: utf-8 -*-
"""shadow_runner.py - 回复守护进程（通用化版本）
- 通过 OneBot 兼容接口轮询最近私聊消息
- 新消息 -> 生成回复 -> (auto 模式) 发送 / (draft 模式) 仅存草稿
- 人工接管检测（检测到本人发出消息 -> 暂停 30 分钟）
- STOP 文件 / 安静时段 / 频率限制 / 主动开场
用法: python shadow_runner.py [--mode auto|draft] [--self-test] [--dry] [--once]
"""
import argparse
import hashlib
import io
import json
import os
import random
import re
import sys
import time

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

import requests

import draft_cli
import reply_engine

NC = draft_cli.NC
H = draft_cli.NC_H
FRIEND = draft_cli.FRIEND
ME = draft_cli.ME
ROOT = draft_cli.ROOT
STATE = os.path.join(ROOT, 'data', 'shadow_state.json')
LOG = os.path.join(ROOT, 'logs', 'shadow.log')
STOP = os.path.join(ROOT, 'STOP')
DRAFT = os.path.join(ROOT, 'data', 'drafts.jsonl')
HANDOFF = os.path.join(ROOT, 'data', 'handoff.jsonl')
TAKEOVER_COOLDOWN = 1800        # 检测到人工回复后暂停 30 分钟
QUIET_START = int(os.environ.get('QUIET_START_HOUR', '0'))  # 安静时段起点（小时）
QUIET_END = int(os.environ.get('QUIET_END_HOUR', '7'))      # 安静时段终点（小时）
POLL = 0.3
DEBOUNCE = 0.5
STYLE_FILE = os.path.join(ROOT, 'profile', 'style_card.md')
FRIEND_FILE = os.path.join(ROOT, 'profile', 'friend_profile.md')
APPLIED = os.path.join(ROOT, 'profile', 'applied.json')
PROACTIVE_ENABLED = True
PROACTIVE_ACTIVITY_GAP = 20 * 60   # 最近 20 分钟有过聊天就不主动插话


def log(s, verbose=True):
    line = time.strftime('%Y-%m-%d %H:%M:%S ') + s
    if verbose:
        try:
            print(line)
        except Exception:
            pass
    try:
        with io.open(LOG, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass


def load_state():
    try:
        st = json.load(io.open(STATE, encoding='utf-8'))
    except Exception:
        st = {}
    st.setdefault('handled_ids', [])
    st.setdefault('sent_ids', [])
    st.setdefault('takeover_until', 0)
    st.setdefault('initialized', False)
    st.setdefault('reply_times', [])
    st.setdefault('proactive_next', 0)
    st.setdefault('proactive_times', [])
    st.setdefault('recent_sent', [])
    return st


def save_state(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    tmp = STATE + '.tmp'
    with io.open(tmp, 'w', encoding='utf-8') as f:
        json.dump(st, f, ensure_ascii=False)
    os.replace(tmp, STATE)


def flatten(m):
    parts = []
    for p in (m.get('message') or []):
        t = p.get('type')
        d = p.get('data') or {}
        if t == 'text':
            parts.append(d.get('text', ''))
        elif t == 'image':
            parts.append('[图片]')
        elif t == 'face':
            parts.append('[表情]')
        elif t == 'record':
            parts.append('[语音]')
        elif t == 'video':
            parts.append('[视频]')
        elif t == 'file':
            parts.append('[文件]')
        elif t == 'reply':
            parts.append('[回复]')
        elif t == 'json':
            parts.append('[卡片]')
        elif t == 'forward':
            parts.append('[合并转发]')
        elif t == 'mface':
            parts.append('[表情包]')
        elif t == 'at':
            parts.append('[@]')
        else:
            parts.append('[%s]' % t)
    return ''.join(parts)


def fetch(n=20):
    r = requests.post(NC + '/get_friend_msg_history', json={'user_id': FRIEND, 'count': n},
                      headers=H, timeout=30).json()
    raw = (r.get('data') or {}).get('messages') or []
    out = []
    for m in raw:
        uid = str((m.get('sender') or {}).get('user_id', ''))
        ep = int(m.get('time', 0))
        out.append({'ts': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(ep)), 'epoch': ep,
                    'from': 'me' if uid == ME else 'friend', 'text': flatten(m),
                    'types': [p.get('type') for p in (m.get('message') or [])],
                    'message_id': m.get('message_id'), 'message_seq': m.get('message_seq')})
    return out


def send_messages(msgs):
    sent = []
    for i, txt in enumerate(msgs):
        try:
            r = requests.post(NC + '/send_private_msg', json={'user_id': FRIEND, 'message': txt},
                              headers=H, timeout=30).json()
            mid = ((r.get('data') or {}).get('message_id'))
            sent.append({'text': txt, 'message_id': mid, 'status': r.get('status'), 'retcode': r.get('retcode')})
            log('SENT to %s: %r -> %s%s' % (FRIEND, txt, r.get('status'), (' id=' + str(mid)) if mid else ''))
        except Exception as e:
            log('SEND ERR %r' % (e,))
        if i < len(msgs) - 1:
            time.sleep(random.uniform(0.15, 0.35))
    return sent


def _norm_txt(s):
    return re.sub(r'[\s，。,.?？!！~、…:：;；]+', '', s or '')


def _is_recent_repeat(msgs, hist, st, now):
    """最近说过的话 / 已问过的问题，不要换个标点再问一遍。"""
    cand = _norm_txt(''.join(msgs))
    if not cand:
        return False
    sent_set = set(st.get('sent_ids', []))
    prev_msgs = [m['text'] for m in hist if m['from'] == 'me' and m['message_id'] in sent_set]
    if prev_msgs:
        pj = _norm_txt(''.join(prev_msgs[-10:]))
        if len(pj) >= 4 and (cand == pj or (len(cand) >= 4 and (cand in pj or pj in cand))):
            return True
        for t in prev_msgs[-10:]:
            q = _norm_txt(t)
            if len(q) >= 4 and q in cand:
                return True
    for rec in st.get('recent_sent', []) or []:
        if now - int(rec.get('ts', 0)) > 1800:
            continue
        txts = rec.get('texts') or []
        pj = _norm_txt(''.join(txts))
        if len(pj) >= 4 and (cand == pj or (len(cand) >= 4 and (cand in pj or pj in cand))):
            return True
        for t in txts:
            q = _norm_txt(t)
            if len(q) >= 4 and q in cand:
                return True
    return False


def handle_new(st, hist, mode, dry, depth=0):
    handled = set(st['handled_ids'])
    new = [m for m in hist if m['message_id'] not in handled]
    if not new:
        return st
    human = [m for m in new if m['from'] == 'me' and m['message_id'] not in set(st['sent_ids'])]
    if human:
        st['takeover_until'] = int(time.time()) + TAKEOVER_COOLDOWN
        log('HUMAN takeover detected (%d msg) -> pause 30min' % len(human))
    pending = [m for m in new if m['from'] == 'friend']
    for m in new:
        if m['from'] == 'me':
            st['handled_ids'].append(m['message_id'])
    if not pending:
        return st
    last = hist[-1]
    if last['from'] != 'friend':
        for m in pending:
            st['handled_ids'].append(m['message_id'])
        return st
    now = int(time.time())
    if os.path.exists(STOP):
        log('STOP file present -> skip reply (mark handled)')
        st['handled_ids'] += [m['message_id'] for m in pending]
        return st
    if now < int(st.get('takeover_until', 0)):
        log('in takeover cooldown -> skip reply (mark handled)')
        st['handled_ids'] += [m['message_id'] for m in pending]
        return st
    lt = time.localtime(now)
    in_quiet = (lt.tm_hour >= QUIET_START and lt.tm_hour < QUIET_END)
    if in_quiet:
        log('quiet hours -> skip reply (mark handled)')
        st['handled_ids'] += [m['message_id'] for m in pending]
        return st
    recent_replies = [t for t in st.get('reply_times', []) if now - t < 3600]
    if len(recent_replies) >= 20:
        log('rate limit 20/h -> skip reply (mark handled)')
        st['handled_ids'] += [m['message_id'] for m in pending]
        return st

    # --- 去抖: 等对方这一串连发说完; 期间有新消息就带着最新消息重来 ---
    if mode == 'auto' and not dry:
        time.sleep(DEBOUNCE)
        try:
            h2 = fetch(20)
        except Exception as e:
            log('DEBOUNCE fetch err %r' % (e,))
            return st
        if not h2:
            log('DEBOUNCE empty -> defer')
            return st
        if h2[-1]['message_id'] != hist[-1]['message_id']:
            if depth < 4:
                log('DEBOUNCE -> newer msg; re-evaluate (depth %d)' % (depth + 1))
                return handle_new(st, h2, mode, dry, depth + 1)
            log('DEBOUNCE still changing -> defer')
            return st
        hist = h2

    t0 = time.time()
    try:
        reply_engine.load_context()
        res = reply_engine.generate_reply(hist)
    except Exception as e:
        log('GEN ERR %r' % (e,))
        return st
    log('GEN %.2fs -> %r handoff=%s conf=%s' % (time.time() - t0, res.get('messages'), res.get('handoff'), res.get('confidence')))
    rec = {'ts': time.strftime('%Y-%m-%d %H:%M:%S'), 'incoming': [m['text'] for m in pending][-3:],
           'result': res, 'mode': mode}
    with io.open(DRAFT, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    if res.get('handoff'):
        with io.open(HANDOFF, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        log('HANDOFF -> not sent')
        st['handled_ids'] += [m['message_id'] for m in pending]
        return st
    msgs = [x for x in (res.get('messages') or []) if x and str(x).strip()]
    if not msgs:
        st['handled_ids'] += [m['message_id'] for m in pending]
        return st
    if _is_recent_repeat(msgs, hist, st, now):
        log('DUPLICATE/SAME-QUESTION -> skip send (mark handled)')
        st['handled_ids'] += [m['message_id'] for m in pending]
        return st

    if mode == 'auto' and not dry:
        # 发送前先看有没有更新消息 -> 旧稿丢弃, 重新来
        try:
            latest = fetch(20)
        except Exception as e:
            log('STALE fetch err %r' % (e,))
            return st
        if latest and latest[-1]['message_id'] != hist[-1]['message_id']:
            if depth < 4:
                log('STALE(pre-review) -> newer msg; re-evaluate (depth %d)' % (depth + 1))
                return handle_new(st, latest, mode, dry, depth + 1)
            log('STALE(pre-review) -> defer')
            return st
        rv = reply_engine.review_outgoing(msgs, hist)
        if not rv.get('ok'):
            log('REVIEW BLOCKED (reply) -> not sent: %s' % rv.get('reason'))
            st['handled_ids'] += [m['message_id'] for m in pending]
            return st
        try:
            latest = fetch(20)
        except Exception as e:
            log('STALE2 fetch err %r' % (e,))
            return st
        if latest and latest[-1]['message_id'] != hist[-1]['message_id']:
            if depth < 4:
                log('STALE(post-review) -> newer msg; re-evaluate (depth %d)' % (depth + 1))
                return handle_new(st, latest, mode, dry, depth + 1)
            log('STALE(post-review) -> defer')
            return st
        t1 = time.time()
        sent = send_messages(msgs)
        log('SEND %.2fs for %d msg' % (time.time() - t1, len(msgs)))
        for x in sent:
            if x.get('message_id'):
                st['sent_ids'].append(x['message_id'])
        st['last_sent_at'] = now
        st.setdefault('reply_times', []).append(now)
        st['reply_times'] = [t for t in st['reply_times'] if now - t < 3600]
        st.setdefault('recent_sent', []).append({'ts': now, 'texts': msgs})
        st['recent_sent'] = st['recent_sent'][-40:]
        st['handled_ids'] += [m['message_id'] for m in pending]
    else:
        log('DRAFT only (mode=%s dry=%s)' % (mode, dry))
        st['handled_ids'] += [m['message_id'] for m in pending]
    st['handled_ids'] = st['handled_ids'][-500:]
    st['sent_ids'] = st['sent_ids'][-500:]
    return st


def _sha(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def reload_profile_if_changed(last_m):
    """监测 style_card.md / friend_profile.md 是否被桌面编辑器改过；变了就热加载并写 applied.json"""
    try:
        m = (os.path.getmtime(STYLE_FILE), os.path.getmtime(FRIEND_FILE))
    except OSError:
        return last_m
    if m != last_m:
        reply_engine.load_context()
        ap = {'at': time.strftime('%Y-%m-%d %H:%M:%S'),
              'style_sha256': _sha(STYLE_FILE),
              'friend_sha256': _sha(FRIEND_FILE)}
        tmp = APPLIED + '.tmp'
        with io.open(tmp, 'w', encoding='utf-8') as f:
            json.dump(ap, f, ensure_ascii=False)
        os.replace(tmp, APPLIED)
        log('PROFILE reloaded -> style_sha=%s.. friend_sha=%s..' % (ap['style_sha256'][:10], ap['friend_sha256'][:10]))
        return m
    return last_m


def _is_sleep(ts):
    lt = time.localtime(ts)
    return lt.tm_hour >= QUIET_START and lt.tm_hour < QUIET_END


def in_proactive_window(ts):
    """默认所有非安静时段均可主动开场，可在代码中按需自定义。"""
    return not _is_sleep(ts)


def next_proactive_time(ts):
    t = int(ts)
    t += (300 - t % 300) % 300
    for _ in range(2016):        # 7 天 * 288 个五分钟
        if in_proactive_window(t):
            return t
        t += 300
    return t


def schedule_proactive(st, now):
    lo, hi = 60 * 60, 180 * 60
    t = now + random.randint(lo, hi)
    t = next_proactive_time(t)
    st['proactive_next'] = t
    log('PROACTIVE next -> %s' % time.strftime('%Y-%m-%d %H:%M', time.localtime(t)))
    return t


def maybe_proactive(st, hist, mode, dry):
    """到点且窗口内才主动发；生成失败/有人刚聊过就推迟，不强行发。"""
    if not PROACTIVE_ENABLED or mode != 'auto' or dry or not hist:
        return st
    now = int(time.time())
    if os.path.exists(STOP) or now < int(st.get('takeover_until', 0)):
        return st
    nxt = int(st.get('proactive_next') or 0)
    if not nxt:
        schedule_proactive(st, now)
        return st
    if now < nxt:
        return st
    if not in_proactive_window(now):
        st['proactive_next'] = next_proactive_time(now)
        log('PROACTIVE window closed -> next %s' % time.strftime('%Y-%m-%d %H:%M', time.localtime(st['proactive_next'])))
        return st
    last_epoch = max([m.get('epoch', 0) for m in hist] + [st.get('last_sent_at', 0), st.get('last_proactive_at', 0)])
    if now - last_epoch < PROACTIVE_ACTIVITY_GAP:
        st['proactive_next'] = now + 600
        log('PROACTIVE postponed 10min (recent activity)')
        return st
    try:
        reply_engine.load_context()
        res = reply_engine.generate_proactive(hist)
    except Exception as e:
        log('PROACTIVE GEN ERR %r' % (e,))
        st['proactive_next'] = now + 1800
        return st
    msgs = [x for x in (res.get('messages') or []) if x and str(x).strip()]
    log('PROACTIVE GEN -> %r handoff=%s conf=%s' % (msgs, res.get('handoff'), res.get('confidence')))
    if res.get('handoff') or not msgs:
        if res.get('handoff'):
            log('PROACTIVE handoff -> skip send')
        schedule_proactive(st, now)
        return st
    try:
        words = [x.strip() for x in io.open(os.path.join(ROOT, 'profile', 'stale_topics.txt'), encoding='utf-8') if x.strip()]
    except Exception:
        words = []
    if any(w in ''.join(msgs) for w in words):
        log('PROACTIVE BLOCKED stale keyword -> skip send')
        schedule_proactive(st, now)
        return st
    rv = reply_engine.review_outgoing(msgs, hist)
    if not rv.get('ok'):
        log('PROACTIVE REVIEW BLOCKED -> %s' % rv.get('reason'))
        schedule_proactive(st, now)
        return st
    sent = send_messages(msgs)
    for x in sent:
        if x.get('message_id'):
            st['sent_ids'].append(x['message_id'])
    # refetch: 把刚落库的这几条也算成 sent_ids，防止被误判为“人工接管”
    try:
        time.sleep(0.8)
        h2 = fetch(10)
        want = set(msgs)
        for x in h2:
            if x['from'] == 'me' and x.get('epoch', 0) >= now - 5 and x.get('text') in want:
                if x['message_id'] not in st['sent_ids']:
                    st['sent_ids'].append(x['message_id'])
    except Exception as e:
        log('PROACTIVE refetch ERR %r' % (e,))
    st['last_proactive_at'] = now
    st.setdefault('proactive_times', []).append(now)
    st['proactive_times'] = st['proactive_times'][-200:]
    st['handled_ids'] = st['handled_ids'][-500:]
    st['sent_ids'] = st['sent_ids'][-500:]
    log('PROACTIVE SENT %d msg at %s' % (len(sent), time.strftime('%Y-%m-%d %H:%M')))
    schedule_proactive(st, now)
    return st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', choices=['auto', 'draft'], default='draft')
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--once', action='store_true')
    args = ap.parse_args()
    if not args.self_test and not args.once:
        import socket
        _lock = socket.socket()
        try:
            _lock.bind(('127.0.0.1', 47891))
            _lock.listen(1)
        except OSError:
            log('another shadow_runner already running -> exit')
            return
    if args.self_test:
        log('SELF TEST mode (no send)')
        hist = fetch(5)
        log('selftest context last=%s' % (hist[-1]['text'] if hist else None))
        reply_engine.load_context()
        r = reply_engine.generate_reply(hist)
        log('selftest gen=%r' % (r,))
        return
    st = load_state()
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    log('shadow_runner start mode=%s state_file=%s' % (args.mode, STATE))
    if not st['initialized']:
        hist = fetch(20)
        st['handled_ids'] = [m['message_id'] for m in hist]
        st['initialized'] = True
        save_state(st)
        log('initialized: mark existing %d msgs handled' % len(hist))
    if not st.get('proactive_next'):
        schedule_proactive(st, int(time.time()))
        save_state(st)
    loop = 0
    last_prof_m = None
    while True:
        loop += 1
        try:
            last_prof_m = reload_profile_if_changed(last_prof_m)
            hist = fetch(20)
            if hist:
                st = handle_new(st, hist, args.mode, args.dry)
                st = maybe_proactive(st, hist, args.mode, args.dry)
                save_state(st)
        except Exception as e:
            log('loop ERR %r' % (e,))
        if args.once:
            break
        time.sleep(POLL)


if __name__ == '__main__':
    main()
