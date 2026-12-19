#!/usr/bin/env bash
# In cấu hình máy + tải hiện tại và kết luận STRONG/WEAK cho phiên overnight.
# WEAK nếu: < 8 luồng logic, hoặc < 16 GB RAM, hoặc RAM trống < 8 GB,
#           hoặc tải 1 phút > 50% số luồng (máy đang bận việc khác).
# STRONG -> chạy mọi thí nghiệm CPU trên máy, KHÔNG dùng CPU Kaggle.
# WEAK   -> được đẩy job CPU lên Kaggle (scripts/kaggle_push_cpu.sh), sau khi kiểm slot.
set -u
threads=$(nproc)
model=$(lscpu 2>/dev/null | sed -n 's/^Model name: *//p' | head -1)
maxmhz=$(lscpu 2>/dev/null | sed -n 's/^CPU max MHz: *//p' | head -1)
mem_total=$(awk '/MemTotal/{printf "%d", $2/1048576}' /proc/meminfo)
mem_avail=$(awk '/MemAvailable/{printf "%d", $2/1048576}' /proc/meminfo)
load1=$(cut -d' ' -f1 /proc/loadavg)
disk_free=$(df -BG --output=avail . | tail -1 | tr -dc '0-9')
echo "CPU        : ${model:-unknown} (max ${maxmhz:-?} MHz)"
echo "Threads    : $threads"
echo "RAM        : ${mem_total} GB total, ${mem_avail} GB available"
echo "Load (1m)  : $load1"
echo "Disk free  : ${disk_free} GB (thư mục hiện tại)"
reasons=()
[ "$threads" -lt 8 ] && reasons+=("ít hơn 8 luồng")
[ "$mem_total" -lt 16 ] && reasons+=("RAM < 16 GB")
[ "$mem_avail" -lt 8 ] && reasons+=("RAM trống < 8 GB")
awk -v l="$load1" -v t="$threads" 'BEGIN{exit !(l > 0.5*t)}' && reasons+=("máy đang bận (load > 50% luồng)")
if [ ${#reasons[@]} -eq 0 ]; then
  echo "VERDICT    : STRONG -> chạy CPU trên máy, không dùng CPU Kaggle"
else
  echo "VERDICT    : WEAK ($(IFS=';'; echo "${reasons[*]}")) -> được dùng CPU Kaggle khi còn slot"
fi
# Gợi ý worker: chừa 2 luồng cho hệ thống/reasoning.
usable=$(( threads > 4 ? threads - 2 : threads ))
echo "Gợi ý      : --workers $(( usable / 4 > 0 ? usable / 4 : 1 )) --threads 4 (đo tốc độ 1 bước trước khi xếp cả đêm)"
