# Chạy và tiếp tục benchmark

## Tạo đợt mới

Ví dụ PowerShell, thay đường dẫn và giữ config local.

~~~powershell
$repoRoot = (Get-Location).Path
$cli = "$repoRoot/geo.py"
python "$repoRoot/new_run.py" --dir D:/Bench/run-A --tag run-A-20261229 --worker D:/Bench/worker.py --jobs D:/Bench/jobs.json --input-dir D:/Bench/inputs --key-file <LOCAL_KEY_PATH> --budget 120 --cpus 3
$config = "D:/Bench/run-A/config.json"
python $cli doctor --config $config
python $cli prepare --config $config
python $cli dispatch --config $config --dry-run
python $cli dispatch --config $config
python $cli watch --config $config --interval 10 --detach
~~~

Đường dẫn tương đối trong config tính từ thư mục config. Generator dùng đường dẫn tuyệt đối.
Thêm payload_files của solver/checker/binary và compute.pip_packages có phiên bản cố định trước prepare.
Doctor và dispatch đã dùng thread pool. Không gửi từng repo tuần tự.
Khóa local qua MVP_ARTIFACT_KEY_FILE hoặc --key-file, không in giá trị.
Mọi repo cần Actions, quyền push và secret khớp. Không coi 11 repo đang hoạt động trước khi kiểm tra.
Timeout workflow phải bao phủ số lượt tuần tự × budget và overhead cài đặt/thu output.

## Job và worker

jobs.json là mảng như sau

~~~json
[
  {"batch_id":"b000","estimated_s":240,"runs_per_job":2,"solver_budget_s":120,
   "inputs":["case001.json"],"params":{"seed":42,"methods":["control","candidate"]}}
]
~~~

Worker nhận batch_id ở argv[1], đọc shard_plan.json và lấy shard_plan["jobs"][batch_id].
Ví dụ trên so cặp hai solver tuần tự trong cùng runner, worker phải tự thực hiện params.
Input ở in/ theo input_target_prefix. Ghi out/rows.jsonl, stdout/stderr, output và sysinfo.json.
Mỗi row có case_id, seed, method, hash code/input/checker, n/objective, valid, margin nếu áp dụng, wall, exit_code, lỗi và run URL.
Lưu CPU model, affinity, RAM, OS. Đặt affinity trước spawn, chặn nhóm tiến trình khi quá giờ.
Kiểm payload_hashes.json trước tính. Tạo out/output_hashes.json map tên tương đối trong out tới SHA-256, không hash chính manifest này.
Xem smoke_worker.py trong package để đọc plan và ghi hash.
Batch ngắn giúp thu sớm, batch dài giảm overhead cài đặt. Cân đối theo runtime thực tế.

## Theo dõi, thu và xem log

~~~powershell
python $cli status --config $config
python $cli collect --config $config
python $cli watch --config $config --once
gh run view <RUN_ID> --repo <OWNER>/geo-sweeps --log-failed
gh api "repos/<OWNER>/geo-sweeps/actions/runs/<RUN_ID>/jobs?per_page=100" --paginate
~~~

gh trực tiếp cần auth đúng repo. Log live có thể chưa tải được.
Watcher thu artifact đã xuất bản ngay cả khi workflow tổng chưa xong. Artifact chỉ có sau upload.
Poll 10–30 giây cho cả đợt, tránh gọi toàn bộ 11 repo mỗi giây.
Nếu muốn thu lúc laptop tắt, cần watcher trên máy luôn bật có credential hợp lệ.

## Resume và hoàn thành

State gồm plan.json, MANIFEST.json, shards/<owner>.json, batches/<batch>/done.json, SUMMARY.json và WATCH_STATE.json.
Chạy lại watch/collect cùng config/run_tag, không tạo lại đợt để tiếp tục.
SUMMARY all_verified xác nhận vận chuyển đủ batch/hash, không chứng minh solver qua checker hoặc đủ rows.
Đối chiếu tập (case_id, seed, method) với kế hoạch. Báo missing/duplicate/checker lỗi/timeout riêng.
Workflow từ chối run attempt > 1. Nếu cần bù, tạo config/run_tag mới chỉ cho batch thiếu và giữ liên kết với lượt gốc.
Không chọn bỏ retry xấu hoặc chỉ giữ số đẹp.

## Hủy và chẩn đoán

~~~powershell
python $cli cancel --config $config --dry-run
python $cli cancel --config $config
~~~

Cancel kiểm run ID/head SHA thuộc đúng đợt.
Queued lâu có thể do slot owner bị dùng, thiếu runner, quyền, quota hoặc Actions tắt.
Kiểm run/jobs API và annotation để xác định. Tính slot cả các repo khác cùng owner.
Chứng minh 20 đồng thời bằng start/end giao nhau. 20 success không có nghĩa peak=20.

## Kiểm thử offline

~~~powershell
python -m unittest discover -s "$repoRoot/tools/gha_orchestrator/tests" -v
python "$repoRoot/geo.py" --help
~~~

## Prompt bàn giao

Đọc C:/Users/HP/.codex/skills/geo-sweeps-cpu-11acc/SKILL.md, dùng scripts/geo.py và config đợt hiện tại. Tiếp tục cùng run_tag/state, giữ checker/seed/CPU/budget đã giao. Thu đủ và phân tích ca lỗi/giảm. Không gửi trùng hoặc cam kết tức thì.

Giới hạn tham khảo https://docs.github.com/en/actions/reference/limits và https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency
