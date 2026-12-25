import sys, copy, time, json
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shadow_runner as sr, reply_engine
hist = sr.fetch(5)
st = copy.deepcopy(sr.load_state())
fake = dict(hist[-1]); fake.update({'message_id': 999999, 'message_seq': 999999, 'from': 'friend', 'text': '在吗 测试一下', 'epoch': int(time.time()), 'ts': time.strftime('%Y-%m-%d %H:%M:%S')})
reply_engine.load_context()
out = sr.handle_new(st, hist + [fake], 'draft', True)
print('done fake id handled:', 999999 in out['handled_ids'])