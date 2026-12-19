#!/usr/bin/env python3
"""Đo hạn mức gói claude.ai và ra quyết định cho phiên overnight: CONTINUE / WRAP_UP / SLEEP / STOP.

Nguồn usage (chính thức, không đọc token/credential):
  1. ~/.claude/usage/latest.json nếu còn mới (< --max-age giây). File này do status line
     (~/.claude/usage/statusline_usage.py, chỉ chạy trong giao diện terminal) hoặc lần probe trước ghi.
  2. Nếu cũ/thiếu: probe = một lượt `claude -p` rất nhỏ trên Haiku với --output-format stream-json;
     Claude Code phát sự kiện `rate_limit_event` chứa utilization + resetsAt của cửa sổ 5h và 7 ngày.
     Chi phí ~0.001 USD-tương-đương, ~0.01% hạn mức → probe tối đa mỗi 10 phút là đủ.

Luật (SKILL.md mục 3):
  - Chạy liên tục tới --stop. Từ stop−wrap_minutes: WRAP_UP. Sau stop: STOP.
  - Cửa sổ 5h KHÔNG chứa giờ dừng: còn < --sleep-below % (mặc định 7) → SLEEP tới resets_at + 3 phút.
  - Cửa sổ 5h CHỨA giờ dừng: trần = --final-budget nếu người dùng đã cho, mặc định
    max(50, 100 × (stop − đầu_cửa_sổ) / 5h). Dùng tới trần − --wrap-margin → WRAP_UP; chạm trần → STOP.
  - Hạn mức tuần còn < --sleep-below: reset trước giờ dừng → SLEEP tới reset tuần, nếu không → STOP.

Dùng:
  python quota.py --stop 08:45 [--final-budget 60] [--max-age 600] [--json]
  python quota.py --probe-only            # chỉ đo, in usage
"""
import argparse, glob, json, os, shutil, subprocess, sys, tempfile, time
from datetime import datetime, timedelta

UDIR = os.path.expanduser(os.environ.get('QUOTA_USAGE_DIR', '~/.claude/usage'))
LATEST = os.path.join(UDIR, 'latest.json')
WINDOW = 5 * 3600


def find_claude():
    if os.environ.get('CLAUDE_BIN'):
        return os.environ['CLAUDE_BIN']
    c = shutil.which('claude')
    if c:
        return c
    cands = sorted(glob.glob(os.path.expanduser(
        '~/.vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude')), key=os.path.getmtime)
    return cands[-1] if cands else None


def save(rec):
    os.makedirs(UDIR, exist_ok=True)
    tmp = LATEST + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(rec, f)
    os.replace(tmp, LATEST)
    with open(os.path.join(UDIR, 'history.jsonl'), 'a') as f:
        f.write(json.dumps(rec) + '\n')


def probe():
    exe = find_claude()
    if not exe:
        sys.exit('Không tìm thấy claude CLI (đặt CLAUDE_BIN).')
    work = tempfile.mkdtemp(prefix='quota-probe-')
    cmd = [exe, '-p', 'Reply with just: ok', '--model', 'haiku', '--output-format', 'stream-json',
           '--verbose', '--max-turns', '1', '--tools', '', '--no-session-persistence', '--strict-mcp-config']
    p = subprocess.run(cmd, cwd=work, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
    shutil.rmtree(work, ignore_errors=True)
    rl = {}
    for line in p.stdout.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get('type') == 'rate_limit_event':
            for k, w in ((d.get('rate_limit_info') or {}).get('unifiedWindows') or {}).items():
                if k in ('five_hour', 'seven_day') and w:
                    rl[k] = {'used_percentage': round(100 * float(w.get('utilization', 0)), 2),
                             'resets_at': int(w.get('resetsAt', 0)), 'status': w.get('status')}
    if not rl:
        sys.exit(f'Probe không thấy rate_limit_event (rc={p.returncode}): {p.stderr[:300]}')
    rec = {'ts': int(time.time()), 'source': 'probe', 'rate_limits': rl}
    save(rec)
    return rec


def get_usage(max_age):
    try:
        rec = json.load(open(LATEST))
        fh = rec.get('rate_limits', {}).get('five_hour', {})
        if time.time() - rec.get('ts', 0) < max_age and fh.get('resets_at', 0) > time.time():
            return rec
    except Exception:
        pass
    return probe()


def parse_stop(s, now):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        h, m = map(int, s.split(':'))
        t = now.replace(hour=h, minute=m, second=0, microsecond=0)
        return t if t > now else t + timedelta(days=1)


def cron_at(t):
    if t.minute in (0, 30):
        t += timedelta(minutes=1)
    return t, f'{t.minute} {t.hour} {t.day} {t.month} *'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stop', help='giờ dừng HH:MM (giờ máy) hoặc ISO')
    ap.add_argument('--final-budget', type=float, help='trần %% cửa sổ 5h chứa giờ dừng (người dùng đặt)')
    ap.add_argument('--sleep-below', type=float, default=7.0, help='ngủ khi %% còn lại < giá trị này')
    ap.add_argument('--wrap-margin', type=float, default=4.0, help='%% dành để viết báo cáo trước trần')
    ap.add_argument('--wrap-minutes', type=int, default=25, help='phút trước giờ dừng bắt đầu WRAP_UP')
    ap.add_argument('--wake-delay', type=int, default=3, help='phút sau reset thì đánh thức')
    ap.add_argument('--max-age', type=int, default=600, help='giây; usage cũ hơn thì probe lại')
    ap.add_argument('--probe-only', action='store_true')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    rec = probe() if a.probe_only else get_usage(a.max_age)
    now = datetime.now()
    fh = rec['rate_limits'].get('five_hour') or {}
    sd = rec['rate_limits'].get('seven_day') or {}
    used5, reset5 = fh.get('used_percentage', 0.0), datetime.fromtimestamp(fh.get('resets_at', time.time()))
    start5 = reset5 - timedelta(seconds=WINDOW)
    out = {'measured_at': datetime.fromtimestamp(rec['ts']).isoformat(timespec='minutes'), 'source': rec.get('source', 'statusline'),
           'five_hour_used': used5, 'five_hour_left': round(100 - used5, 2),
           'five_hour_window': f'{start5:%H:%M}–{reset5:%H:%M}',
           'seven_day_used': sd.get('used_percentage'),
           'seven_day_reset': datetime.fromtimestamp(sd['resets_at']).isoformat(timespec='minutes') if sd else None}
    if a.probe_only:
        return emit(out, a.json)

    stop = parse_stop(a.stop, now)
    out['stop'] = stop.isoformat(timespec='minutes') if stop else None
    verdict, why, wake = 'CONTINUE', '', None

    def sleep_to(t, reason):
        t, cron = cron_at(t + timedelta(minutes=a.wake_delay))
        if stop and t >= stop - timedelta(minutes=a.wrap_minutes):
            return 'STOP', reason + '; thức dậy sẽ quá giờ dừng → kết thúc phiên', None
        return 'SLEEP', reason, {'wake_at': t.isoformat(timespec='minutes'), 'cron': cron}

    final = stop is not None and stop <= reset5
    if final:
        elapsed = (stop - start5).total_seconds() / WINDOW
        budget = a.final_budget if a.final_budget is not None else max(50.0, min(100.0, 100 * elapsed))
        out.update(final_window=True, final_budget=round(budget, 1),
                   final_budget_source='user' if a.final_budget is not None else 'default max(50, linear)')
    elif stop:
        # Dự kiến cửa sổ chứa giờ dừng nếu làm liên tục (cửa sổ mới bắt đầu ngay sau reset + wake_delay).
        s = reset5 + timedelta(minutes=a.wake_delay)
        while s + timedelta(seconds=WINDOW) < stop:
            s += timedelta(seconds=WINDOW)
        elapsed = (stop - s).total_seconds() / WINDOW
        out.update(final_window=False, projected_final_window=f'{s:%H:%M}–{s + timedelta(seconds=WINDOW):%H:%M}',
                   projected_final_budget=round(a.final_budget if a.final_budget is not None
                                                else max(50.0, min(100.0, 100 * elapsed)), 1))

    if stop and now >= stop:
        verdict, why = 'STOP', 'đã tới giờ dừng'
    elif final and used5 >= out['final_budget']:
        verdict, why = 'STOP', f'cửa sổ cuối đã dùng {used5}% ≥ trần {out["final_budget"]}%'
    elif sd and sd.get('used_percentage', 0) >= 100 - a.sleep_below:
        verdict, why, wake = sleep_to(datetime.fromtimestamp(sd['resets_at']), f'hạn mức tuần còn {100 - sd["used_percentage"]:.1f}%')
    elif not final and 100 - used5 < a.sleep_below:
        verdict, why, wake = sleep_to(reset5, f'cửa sổ 5h còn {100 - used5:.1f}% < {a.sleep_below}%')
    elif final and used5 >= out['final_budget'] - a.wrap_margin:
        verdict, why = 'WRAP_UP', f'cửa sổ cuối {used5}% gần trần {out["final_budget"]}%'
    elif stop and now >= stop - timedelta(minutes=a.wrap_minutes):
        verdict, why = 'WRAP_UP', f'còn < {a.wrap_minutes} phút tới giờ dừng'
    out.update(verdict=verdict, reason=why)
    if wake:
        out.update(wake)
    emit(out, a.json)


def emit(out, as_json):
    if as_json:
        print(json.dumps(out, ensure_ascii=False))
    else:
        for k, v in out.items():
            if v is not None:
                print(f'{k:24s}: {v}')


if __name__ == '__main__':
    main()
