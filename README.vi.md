<div align="center">

<a href="https://github.com/DongQuanz/overnight-research">
  <img src="assets/banner.svg" alt="overnight-research — Bộ khung nghiên cứu tự chủ qua đêm cho Claude Code" width="100%" />
</a>

<br /><br />

[![License: MIT](https://img.shields.io/badge/License-MIT-0F172A?style=flat-square&logo=opensourceinitiative&logoColor=white)](LICENSE)
[![Python 3.10+ stdlib](https://img.shields.io/badge/Python-3.10%2B%20stdlib-1E3A5F?style=flat-square&logo=python&logoColor=white)](scripts/quota.py)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Zero-14532D?style=flat-square)](#yêu-cầu-môi-trường)
[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-Claude%20Code-4338CA?style=flat-square)](SKILL.md)

<p>
  <a href="README.md">English</a> &nbsp;·&nbsp; <strong>Tiếng Việt</strong>
</p>

<p>
  <a href="#vì-sao-cần-overnight-research">Vì sao cần</a> &nbsp;·&nbsp;
  <a href="#cơ-chế-hoạt-động">Cơ chế</a> &nbsp;·&nbsp;
  <a href="#cài-đặt--đồng-bộ">Cài đặt</a> &nbsp;·&nbsp;
  <a href="#chạy-nhanh">Chạy nhanh</a> &nbsp;·&nbsp;
  <a href="#tham-số-cli--cấu-trúc">Tham số CLI</a>
</p>

</div>

---

**`overnight-research`** là Agent Skill kèm bộ script Python/Bash không phụ thuộc thư viện ngoài, giúp chạy các phiên nghiên cứu tự chủ kéo dài qua đêm một cách kỷ luật.

Thay vì đốt sạch quota buổi sáng, đứng im chờ câu trả lời trong lúc bạn đang ngủ, hay trả về những kết luận khó kiểm chứng, bộ khung này khóa chặt vòng lặp vận hành: **đo hạn mức 5 giờ / 7 ngày thật, tự ngủ và hẹn giờ thức dậy lúc reset, chạy thí nghiệm CPU song song với suy luận sâu, ghi trước mọi dự đoán trước khi mở kết quả, và chốt gọn bằng `MORNING_REPORT.md` đúng giờ dừng.**

---

## Vì sao cần `overnight-research`?

Các phiên chạy agent qua đêm không có người giám sát thường hỏng ở 4 điểm cố hữu. Skill này chặn cứng cả 4 điểm đó bằng cơ chế rõ ràng:

| Lỗi thường gặp | Chạy prompt qua đêm thông thường | `overnight-research` |
|---|---|---|
| **Đứng hình lúc nửa đêm** | Gọi hộp thoại hỏi chặn khi bạn đã ngủ, lãng phí cả đêm | Hỏi 3 câu mở đầu (giờ dừng, trần phiên cuối, quyền GPU Kaggle) bằng **văn bản không chặn** và làm tiếp ngay theo mặc định an toàn |
| **Đốt hết quota buổi sáng** | Dùng cạn cửa sổ 5 giờ ngay trước khi bạn dậy, sáng ra bị khóa hạn mức | **`quota.py`** đo % thật từ `rate_limit_event`, ngủ khi còn `< 7%`, tự thức dậy sau reset, và giữ trần phiên cuối ở `max(50%, tuyến tính)` |
| **Chạy nhầm GPU / đè baseline** | Đẩy nhầm kernel GPU hoặc ghi đè thư mục thí nghiệm gốc | **`kaggle_push_cpu.sh`** từ chối mọi metadata bật GPU/TPU/public; toàn bộ file của phiên cách ly hoàn toàn trong `overnight/<YYYY-MM-DD>/` |
| **Kết quả sáng khó tin cậy** | Chọn cấu hình trên tập test, thiếu khoảng tin cậy, mất ngữ cảnh khi nén/restart | Bắt buộc ghi **`PREDICTIONS.md`** kèm giờ trước khi chạy, hiệu chỉnh proxy CPU, ghi **`CHECKPOINT.md`** liên tục và xuất **`MORNING_REPORT.md`** |

---

## Cơ chế hoạt động

### Máy trạng thái điều phối quota (`scripts/quota.py`)

```mermaid
stateDiagram-v2
    [*] --> CONTINUE : Bắt đầu phiên & tạo heartbeat
    CONTINUE --> SLEEP : Cửa sổ 5h (không phải cuối) < 7%\n(hoặc 7d < 7% & reset trước giờ dừng)
    SLEEP --> CONTINUE : Cron tự thức dậy\n(resets_at + 3 phút)
    CONTINUE --> WRAP_UP : Còn < 25 phút tới giờ dừng\nhoặc cửa sổ cuối chạm trần - 4%
    WRAP_UP --> STOP : Hoàn tất MORNING_REPORT.md\n& xoá cron của phiên
    SLEEP --> STOP : Giờ thức dậy vượt giờ dừng
    STOP --> [*]
```

### Bốn trụ cột chính

1. **Đo hạn mức chính thức (`scripts/quota.py` + `scripts/statusline_usage.py`)**
   - Không đọc `~/.claude/.credentials.json`, không gọi endpoint OAuth chưa công bố, không đoán % từ số token.
   - Đọc trực tiếp sự kiện `rate_limit_event` (`five_hour`, `seven_day`, `resetsAt`) từ status line trong terminal (`~/.claude/usage/latest.json`) hoặc một lượt probe Haiku siêu nhỏ (`~0.01%` hạn mức, cache 10 phút).
2. **Điều phối tính toán theo cấu hình máy (`scripts/machine_check.sh` + `scripts/runq.py`)**
   - Kiểm tra số luồng CPU, RAM tổng/trống và tải 1 phút để kết luận `STRONG` hay `WEAK`.
   - Máy `STRONG`: chạy mọi thí nghiệm CPU ngay trên máy bằng `runq.py` — hàng đợi đọc lại liên tục (thêm job khi đang chạy được), khóa `.claimed` nguyên tử, tự bỏ qua run đã có `DONE`/`result.json`, tự khóa số luồng (`OMP`/`MKL`/`OPENBLAS`/`NUMEXPR_NUM_THREADS`).
   - Chỉ khi máy `WEAK`: mới được đẩy job CPU lên Kaggle qua `kaggle_slots.sh` và `kaggle_push_cpu.sh` (từ chối tuyệt đối `enable_gpu`, `enable_tpu`, `machine_shape` có accelerator hoặc `is_private: false`).
3. **Không bao giờ ngồi chờ rỗi**
   - Không kết thúc lượt chỉ để chờ job nền. Trong lúc `runq.py` chạy, agent tận dụng quota cho suy luận sâu: chứng minh cơ chế, phản biện giả thuyết trong `THEORY.md`, phân tích không cần huấn luyện, chia nhóm lỗi và thiết kế thí nghiệm kế tiếp.
4. **Kỷ luật khoa học & khôi phục sau sự cố**
   - Mọi file phiên nằm gọn trong `overnight/<YYYY-MM-DD>/` với 4 khung chuẩn (`CHECKPOINT.md`, `PREDICTIONS.md`, `THEORY.md`, `MORNING_REPORT.md`) kèm bối cảnh riêng của từng project tại `.claude/overnight-context.md`.

---

## Yêu cầu môi trường

- **Python** `3.10+` *(chỉ dùng thư viện chuẩn — không cần `pip install`)*
- **Linux / macOS** có `bash` (`nproc`, `lscpu`, `/proc/meminfo` cho `machine_check.sh`)
- **Claude Code CLI** (`claude` trên `PATH`, hoặc biến môi trường `CLAUDE_BIN`) cho `quota.py`
- **Tuỳ chọn:** `kaggle` CLI *(chỉ cần trên máy `WEAK` khi đẩy job CPU)*

---

## Cài đặt & đồng bộ

### Cài làm Skill cho Claude Code (khuyên dùng)

Clone trực tiếp vào `~/.claude/skills/overnight-research` để Claude Code tự động nhận diện trên mọi project:

```bash
mkdir -p ~/.claude/skills
git clone https://github.com/DongQuanz/overnight-research.git ~/.claude/skills/overnight-research
```

Khi cần lấy bản cập nhật mới trên máy khác:

```bash
git -C ~/.claude/skills/overnight-research pull
```

### Tuỳ chọn · Bật Status Line cập nhật quota tự động (giảm probe)

Chép `statusline_usage.py` vào `~/.claude/usage/` để Claude Code tự ghi `~/.claude/usage/latest.json` sau mỗi phản hồi:

```bash
mkdir -p ~/.claude/usage
cp ~/.claude/skills/overnight-research/scripts/statusline_usage.py ~/.claude/usage/statusline_usage.py
chmod +x ~/.claude/usage/statusline_usage.py
```

Thêm vào `~/.claude/settings.json`:

```json
{
  "statusLine": {
    "type": "command",
    "command": "python3 ~/.claude/usage/statusline_usage.py"
  }
}
```

---

## Chạy nhanh

### 1. Kích hoạt phiên trong Claude Code

Chỉ cần nhắn tự nhiên trong thư mục project:

> *"Cho bạn chạy nghiên cứu qua đêm tới 08:00. Phiên cuối dùng tối đa 60%. Không dùng GPU Kaggle. Tập trung tìm nguyên nhân mô hình giảm điểm trên nhóm mẫu chưa gặp."*

Agent sẽ tự đo quota, chạy `machine_check.sh`, dựng `overnight/<YYYY-MM-DD>/`, đặt cron heartbeat và chạy liên tục cho tới `WRAP_UP` / `STOP`.

### 2. Chạy thử trực tiếp các công cụ CLI

```bash
# Kiểm tra cấu hình máy (STRONG / WEAK) và gợi ý workers/threads
bash ~/.claude/skills/overnight-research/scripts/machine_check.sh

# Đo hạn mức 5h/7d hiện tại và tính verdict cho giờ dừng 08:00
python3 ~/.claude/skills/overnight-research/scripts/quota.py --stop 08:00

# Chạy hàng đợi thí nghiệm CPU (3 worker × 4 luồng)
python3 ~/.claude/skills/overnight-research/scripts/runq.py \
  overnight/2026-12-20/queue.txt \
  --root overnight/2026-12-20 \
  --workers 3 --threads 4
```

Ví dụ file `queue.txt` (`{out}` tự thay bằng `overnight/<ngày>/out/runs/<tên-run>`):

```text
# Dòng bắt đầu bằng # bị bỏ qua; có thể nối thêm dòng mới khi runq.py đang chạy
baseline_s1  python train.py --seed 1 --out {out}
ablation_s1  python train.py --seed 1 --no-norm --out {out}
```

---

## Tham số CLI & cấu trúc

<details>
<summary><strong><code>scripts/quota.py</code> — Bộ điều phối quota & hẹn giờ ngủ/thức</strong></summary>

<br />

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--stop` | `None` | Giờ dừng theo `HH:MM` (giờ máy) hoặc chuỗi ISO-8601 |
| `--final-budget` | `max(50%, tuyến tính)` | Trần `%` được dùng trong cửa sổ 5 giờ chứa `--stop` |
| `--sleep-below` | `7.0` | Chuyển `SLEEP` khi % còn lại nhỏ hơn mức này |
| `--wrap-margin` | `4.0` | Chuyển `WRAP_UP` khi còn cách trần phiên cuối mức % này |
| `--wrap-minutes` | `25` | Chuyển `WRAP_UP` trước giờ dừng bao nhiêu phút |
| `--wake-delay` | `3` | Số phút cộng thêm sau `resets_at` khi hẹn cron thức dậy |
| `--max-age` | `600` | Dùng lại `~/.claude/usage/latest.json` nếu mới hơn `N` giây |
| `--probe-only` | `False` | Chỉ đo và in usage hiện tại (`five_hour` / `seven_day`) |
| `--json` | `False` | Xuất kết quả dạng JSON |

</details>

<details>
<summary><strong><code>scripts/runq.py</code> — Hàng đợi thí nghiệm CPU tự nạp lại</strong></summary>

<br />

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `queue` | *(bắt buộc)* | File hàng đợi dạng `<tên-run> <lệnh...>` |
| `--root` | *(bắt buộc)* | Thư mục gốc của phiên (tự tạo `out/runs/` và `logs/`) |
| `--workers` | `3` | Số tiến trình chạy song song |
| `--threads` | `4` | Khóa `OMP`/`MKL`/`OPENBLAS`/`NUMEXPR_NUM_THREADS` cho mỗi worker |
| `--cwd` | `.` | Thư mục làm việc khi chạy lệnh |

</details>

<details>
<summary><strong><code>scripts/kaggle_slots.sh</code> &amp; <code>scripts/kaggle_push_cpu.sh</code> — Bộ chặn đẩy Kaggle chỉ-CPU</strong></summary>

<br />

- `bash scripts/kaggle_slots.sh [N=20] [MAX_CONCURRENT=5]` — Đếm kernel đang `RUNNING`/`QUEUED` và in `FREE_SLOTS=<k>`.
- `bash scripts/kaggle_push_cpu.sh <thư-mục-kernel> [timeout_s]` — Kiểm tra `kernel-metadata.json` bằng `python3 -I` và **từ chối tuyệt đối** nếu bật `enable_gpu`, `enable_tpu`, chọn `machine_shape` có accelerator, hoặc `is_private=false`. Cố ý không có cờ vượt rào.

</details>

<details>
<summary><strong>Cấu trúc thư mục &amp; các file mẫu</strong></summary>

<br />

```text
overnight-research/
├── assets/
│   ├── banner.svg                        # Hero banner cho GitHub README
│   ├── CHECKPOINT.template.md            # Trạng thái khôi phục, quyền hạn & nhật ký sự kiện
│   ├── PREDICTIONS.template.md           # Giả thuyết và tiêu chí ghi trước khi chạy
│   ├── MORNING_REPORT.template.md        # Khung báo cáo sáng dễ ra quyết định
│   ├── overnight-context.template.md     # Bối cảnh riêng từng project (.claude/overnight-context.md)
│   └── kernel-metadata.cpu.json          # Metadata Kaggle private, chỉ-CPU
├── scripts/
│   ├── quota.py                          # Bộ đo & điều phối hạn mức 5h/7d (CONTINUE/SLEEP/WRAP_UP/STOP)
│   ├── statusline_usage.py               # Status line ghi usage tự động cho Claude Code
│   ├── machine_check.sh                  # Đánh giá phần cứng máy (STRONG / WEAK)
│   ├── runq.py                           # Pool worker CPU nguyên tử, hỗ trợ tiếp tục & thêm job nóng
│   ├── kaggle_slots.sh                   # Đếm slot kernel Kaggle đang chạy
│   └── kaggle_push_cpu.sh                # Chặn cứng push Kaggle chỉ-CPU & private
├── SKILL.md                              # Bộ quy tắc vận hành phiên qua đêm
├── README.md                             # Tài liệu tiếng Anh (mặc định)
├── README.vi.md                          # Tài liệu tiếng Việt
└── LICENSE
```

</details>

---

<div align="center">
  <sub>Phát hành theo giấy phép <a href="LICENSE">MIT</a> · Tạo bởi <a href="https://github.com/DongQuanz">@DongQuanz</a></sub>
</div>
