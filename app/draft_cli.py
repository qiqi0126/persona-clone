# -*- coding: utf-8 -*-
"""draft_cli.py - 从 OneBot 兼容接口取最近对话 → 生成候选回复（草稿，不发送）

环境变量：
  ONEBOT_API_BASE        默认 http://127.0.0.1:6198
  ONEBOT_ACCESS_TOKEN    可选，Bearer Token
  CHAT_FRIEND_ID         对方用户 ID（占位示例 1002）
  CHAT_SELF_ID           自己的用户 ID（占位示例 1001）
"""
import argparse
import io
import json
import os
import time

import requests

import reply_engine

ROOT = reply_engine.ROOT
NC = os.environ.get('ONEBOT_API_BASE', 'http://127.0.0.1:6198').rstrip('/')
TOKEN = os.environ.get('ONEBOT_ACCESS_TOKEN', '').strip()
NC_H = {'Content-Type': 'application/json'}
if TOKEN:
    NC_H['Authorization'] = 'Bearer ' + TOKEN
FRIEND = os.environ.get('CHAT_FRIEND_ID', '1002')
ME = os.environ.get('CHAT_SELF_ID', '1001')
LOG = os.path.join(ROOT, 'data', 'drafts.jsonl')


def flatten(m):
    parts = []
    types = []
    for p in (m.get('message') or []):
        t = p.get('type')
        types.append(t)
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
    return ''.join(parts), types


def norm_onebot_message(m):
    uid = str((m.get('sender') or {}).get('user_id', ''))
    ep = int(m.get('time', 0))
    text, types = flatten(m)
    return {'ts': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(ep)), 'epoch': ep,
            'from': 'me' if uid == ME else 'friend', 'text': text, 'types': types}


def latest_history(n=30):
    r = requests.post(NC + '/get_friend_msg_history', json={'user_id': FRIEND, 'count': n},
                      headers=NC_H, timeout=30).json()
    ms = (r.get('data') or {}).get('messages') or []
    return [norm_onebot_message(m) for m in ms]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=30)
    ap.add_argument('--text', default='')
    args = ap.parse_args()
    hist = latest_history(args.n)
    if args.text:
        hist.append({'ts': time.strftime('%Y-%m-%d %H:%M:%S'), 'epoch': int(time.time()),
                     'from': 'friend', 'text': args.text, 'types': ['text']})
    if not hist:
        print('no history')
        return
    reply_engine.load_context()
    res = reply_engine.generate_reply(hist)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with io.open(LOG, 'a', encoding='utf-8') as f:
            f.write(json.dumps({'ts': time.strftime('%Y-%m-%d %H:%M:%S'), 'n_ctx': len(hist),
                                'last_from': hist[-1]['from'], 'last': hist[-1]['text'][:80],
                                'result': res}, ensure_ascii=False) + '\n')
    except Exception:
        pass


if __name__ == '__main__':
    main()