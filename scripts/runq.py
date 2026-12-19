"""Hàng đợi job CPU cho phiên overnight: pool worker cố định, bỏ qua run đã xong, đọc lại queue liên tục.

Mỗi dòng queue:  <tên-run> <lệnh...>        (# là comment; {out} thay bằng thư mục out của run)
Run coi là xong khi out/runs/<tên>/DONE hoặc result.json tồn tại (DONE được tạo khi lệnh thoát mã 0).
Thêm dòng vào queue trong lúc đang chạy được; worker đọc lại file mỗi lần lấy job.

Dùng:  python runq.py QUEUE --root overnight/<ngày> [--workers 3] [--threads 4] [--cwd DIR]
Log từng run: <root>/logs/<tên>.log ; log của runq in ra stdout (chạy nền, chuyển hướng vào logs/runq.log).
"""
import argparse, os, shlex, subprocess, time
from pathlib import Path


def jobs(qfile):
    for line in Path(qfile).read_text().splitlines():
        line = line.strip()
        if line and not line.startswith('#'):
            name, _, cmd = line.partition(' ')
            yield name, cmd.strip()


def done(out):
    return (out / 'DONE').exists() or (out / 'result.json').exists()


def claim(out):
    out.mkdir(parents=True, exist_ok=True)
    try:
        os.close(os.open(out / '.claimed', os.O_CREAT | os.O_EXCL | os.O_WRONLY)); return True
    except FileExistsError:
        return False


def main():
    p = argparse.ArgumentParser()
    p.add_argument('queue'); p.add_argument('--root', required=True)
    p.add_argument('--workers', type=int, default=3); p.add_argument('--threads', type=int, default=4)
    p.add_argument('--cwd', default=None, help='thư mục chạy lệnh (mặc định: thư mục hiện tại)')
    a = p.parse_args()
    root = Path(a.root).resolve(); runs = root / 'out' / 'runs'; logs = root / 'logs'
    runs.mkdir(parents=True, exist_ok=True); logs.mkdir(parents=True, exist_ok=True)
    for d in runs.glob('*'):  # claim cũ của run chưa xong (crash/restart)
        if (d / '.claimed').exists() and not done(d):
            (d / '.claimed').unlink()
    env = dict(os.environ, **{k: str(a.threads) for k in
               ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS')})
    running = {}
    while True:
        for n, (proc, out, t0) in list(running.items()):
            if proc.poll() is not None:
                if proc.returncode == 0 and not done(out):
                    (out / 'DONE').touch()
                print(time.strftime('%H:%M:%S'), 'finished', n, 'rc', proc.returncode,
                      f'{(time.time() - t0) / 60:.1f} min', flush=True)
                del running[n]
        picked = False
        if len(running) < a.workers:
            for name, cmd in jobs(a.queue):
                out = runs / name
                if name in running or done(out) or not claim(out):
                    continue
                log = open(logs / f'{name}.log', 'a')
                cmd = cmd.replace('{out}', shlex.quote(str(out)))
                proc = subprocess.Popen(cmd, shell=True, stdout=log, stderr=subprocess.STDOUT,
                                        cwd=a.cwd, env=env)
                running[name] = (proc, out, time.time()); picked = True
                print(time.strftime('%H:%M:%S'), 'started', name, flush=True)
                break
        if not running and not picked:
            print(time.strftime('%H:%M:%S'), 'queue empty', flush=True); return
        time.sleep(2 if picked else 20)


if __name__ == '__main__':
    main()
