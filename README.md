# geo-sweeps

Bộ điều phối tác vụ CPU trên GitHub Actions cho nhiều dự án. Chia tải qua các repo được cấp quyền, gửi mã và dữ liệu dưới dạng mã hóa, rồi tự thu kết quả về máy điều phối.

Repo này chứa hạ tầng. Mã dự án, input và kết quả thô nằm ở workspace riêng. Mỗi đợt có config, mã đóng băng, manifest và trạng thái độc lập, nên có thể tiếp tục thu sau khi khởi động lại máy.

## Luồng chạy

Workspace dự án → config và jobs → doctor → prepare → dispatch → Actions → artifact mã hóa → watch/collect → kiểm đủ kết quả.

| Thành phần | Vai trò |
|---|---|
| geo.py | CLI kiểm tra, gửi, theo dõi, thu và hủy đúng lượt |
| new_run.py | Tạo config riêng cho dự án |
| tools/gha_orchestrator | Engine điều phối và kiểm thử |
| examples/task_worker.py | Worker chạy danh sách lệnh, giới hạn CPU và thời gian |
| examples/jobs.json | Job mẫu để thay bằng công việc thật |
| references/accounts.json | Preset 11 repo của nhóm, có thể thay bằng danh sách khác |
| docs/RUNBOOK.md | Resume, thu nhanh, xác thực và chẩn đoán |
| docs/CLEANUP.md | Mốc lưu và cách lấy lại mã thí nghiệm cũ |

## Dùng cho dự án mới

Cần Python 3.10+, Git, GitHub CLI và OpenSSL. Phiên gh phải có quyền push/Actions trên các repo compute. Mỗi repo cần secret MVP_ARTIFACT_KEY khớp khóa local. Không đưa giá trị khóa vào repo, config công khai hoặc log.

Tạo jobs.json từ mẫu. Mỗi batch có ID duy nhất, thời gian ước tính và danh sách lệnh argv trong params.commands. Worker mẫu chạy lần lượt các lệnh của batch trên cùng runner. Lệnh kiểm tra kết quả của dự án cũng cần được đưa vào batch hoặc worker riêng.

~~~powershell
python new_run.py --dir D:/Bench/project-A/run-001 --tag project-A-001 --worker examples/task_worker.py --jobs D:/Bench/project-A/jobs.json --key-file D:/Secrets/artifact.key --budget 120 --cpus 3
$config = 'D:/Bench/project-A/run-001/config.json'
python geo.py doctor --config $config
python geo.py prepare --config $config
python geo.py dispatch --config $config --dry-run
python geo.py dispatch --config $config
python geo.py watch --config $config --interval 10 --detach
~~~

Trước prepare, sửa payload_files trong config để thêm mã, binary và file mà worker cần. Thêm compute.pip_packages với phiên bản dependency đã chốt. Có thể truyền --input-dir để đóng gói input theo từng job. File cấu hình dùng đường dẫn tuyệt đối từ generator và không phải commit vào repo này.

Với dự án khác hoặc nhóm khác, truyền --repos repos.json. File này là mảng object có owner, repo, max_parallel, weight và auth, cùng schema với references/accounts.json. --parallel điều chỉnh mức đồng thời, mặc định 20. Preset 11 repo không xác nhận trạng thái quyền hoặc tài nguyên hiện tại, doctor cần chạy lại mỗi đợt.

## CPU, thời gian và kết quả

11 owner × 20 job tạo trần cấu hình 220 job. Số chạy thực tế còn phụ thuộc slot dùng bởi các đợt khác cùng owner, quota và runner GitHub. Không suy ra peak concurrency từ số job đã gửi hoặc số job thành công.

Worker mẫu khóa affinity và đặt timeout cho từng command, khi quá giờ sẽ kill nhóm tiến trình. solver_budget_s là budget mỗi command trong mẫu này. runs_per_job phải ít nhất bằng số command tuần tự để workflow timeout đủ dài. Với benchmark có quy tắc khác, dùng worker riêng và giữ đúng seed, checker, deadline của dự án.

Watcher thu artifact sau khi batch upload xong. Poll mặc định nên từ 10–30 giây. Khi laptop sleep, công việc đã gửi vẫn chạy trên cloud, còn watcher local tiếp tục khi máy hoạt động. Không cam kết nhận kết quả dưới một giây.

Hash và all_verified xác nhận việc vận chuyển. Để công nhận kết quả dự án, cần kiểm đúng tập ca × seed × phương án và kết quả checker, đồng thời báo cả lỗi và timeout.

## Kiểm thử và lịch sử

~~~powershell
python -m unittest discover -s tools/gha_orchestrator/tests -v
python tests/test_reuse.py
~~~

Các thí nghiệm cũ được lưu tại tag [archive/before-reusable-20261229](https://github.com/lenamkhanhh/geo-sweeps/tree/archive/before-reusable-20261229). Các nhánh và run cũ được giữ nguyên, không force-push lịch sử. Xem [nhật ký dọn repo](docs/CLEANUP.md).

Giới hạn dịch vụ tham khảo [GitHub Actions limits](https://docs.github.com/en/actions/reference/limits). Chỉ sử dụng repo có quyền và tài nguyên hợp lệ.
