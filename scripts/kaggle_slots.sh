#!/usr/bin/env bash
# Đếm kernel Kaggle của chính mình đang RUNNING/QUEUED (trong N kernel chạy gần nhất).
# Dùng: kaggle_slots.sh [N=20] [MAX_CONCURRENT=5]
# In "FREE_SLOTS=<k>". Giới hạn đồng thời thật của Kaggle có thể khác MAX_CONCURRENT:
# nếu push báo lỗi giới hạn thì coi như hết slot và chờ, đừng thử lại liên tục.
set -u
n=${1:-20}; max=${2:-5}
command -v kaggle >/dev/null || { echo "kaggle CLI không có"; exit 2; }
refs=$(kaggle kernels list --mine --sort-by dateRun --page-size "$n" 2>/dev/null | awk 'NR>2{print $1}')
active=0
for r in $refs; do
  s=$(kaggle kernels status "$r" 2>/dev/null | sed -n 's/.*status "\(.*\)".*/\1/p')
  case "$s" in *RUNNING*|*QUEUED*) echo "ACTIVE $r $s"; active=$((active+1));; esac
done
echo "ACTIVE=$active"
echo "FREE_SLOTS=$(( max - active > 0 ? max - active : 0 ))"
