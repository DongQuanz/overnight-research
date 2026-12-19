#!/usr/bin/env bash
# Push một kernel Kaggle CHỈ chạy CPU. Từ chối nếu metadata bật GPU/TPU.
# GPU Kaggle cần người dùng cho phép rõ ràng trong phiên; script này cố ý không có cờ vượt rào.
# Dùng: kaggle_push_cpu.sh <thư-mục-có-kernel-metadata.json> [timeout_giây]
set -eu
dir=${1:?thư mục kernel}; timeout=${2:-}
meta="$dir/kernel-metadata.json"
[ -f "$meta" ] || { echo "Thiếu $meta"; exit 2; }
python3 -I - "$meta" <<'PY'
import json, sys
m = json.load(open(sys.argv[1]))
bad = []
if m.get('enable_gpu'): bad.append('enable_gpu=true')
if m.get('enable_tpu'): bad.append('enable_tpu=true')
shape = str(m.get('machine_shape') or '')
if shape and shape.lower() not in ('none', 'cpu'): bad.append(f'machine_shape={shape}')
if m.get('is_private') is False: bad.append('is_private=false (kernel sẽ công khai)')
if bad:
    print('TỪ CHỐI push:', ', '.join(bad)); sys.exit(1)
print('OK metadata CPU-only:', m.get('id'))
PY
args=(kernels push -p "$dir")
[ -n "$timeout" ] && args+=(-t "$timeout")
echo "+ kaggle ${args[*]}"
kaggle "${args[@]}"
