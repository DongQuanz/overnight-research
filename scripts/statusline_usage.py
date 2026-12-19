#!/usr/bin/env python3
"""Status line: ghi rate_limits (hạn mức gói claude.ai) ra file để Claude đọc, rồi in một dòng ngắn.

Claude Code đưa JSON phiên vào stdin; trường rate_limits.five_hour/seven_day = {used_percentage, resets_at}.
Ghi: ~/.claude/usage/latest.json (bản mới nhất) và history.jsonl (mỗi lần % thay đổi). Không đọc token/credential.
"""
import json, os, sys, time
D = os.path.expanduser('~/.claude/usage')
try:
    data = json.load(sys.stdin)
except Exception:
    data = {}
rl = data.get('rate_limits') or {}
rec = {'ts': int(time.time()), 'session_id': data.get('session_id'), 'rate_limits': rl}
try:
    os.makedirs(D, exist_ok=True)
    prev = {}
    try:
        prev = json.load(open(os.path.join(D, 'latest.json'))).get('rate_limits', {})
    except Exception:
        pass
    if rl:
        tmp = os.path.join(D, 'latest.json.tmp')
        json.dump(rec, open(tmp, 'w')); os.replace(tmp, os.path.join(D, 'latest.json'))
        if rl != prev:
            with open(os.path.join(D, 'history.jsonl'), 'a') as f:
                f.write(json.dumps(rec) + '\n')
except Exception:
    pass
fh, sd = rl.get('five_hour') or {}, rl.get('seven_day') or {}
def fmt(w, name):
    if not w: return f'{name} ?'
    left = max(0, int(w.get('resets_at', 0) - time.time()) // 60)
    return f"{name} {w.get('used_percentage', 0):.0f}% (reset {left // 60}h{left % 60:02d})"
model = (data.get('model') or {}).get('display_name', '')
print(' | '.join(x for x in [model, fmt(fh, '5h'), fmt(sd, '7d')] if x))
