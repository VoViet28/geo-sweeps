import argparse,json
from pathlib import Path
p=argparse.ArgumentParser(description="Create a local 11-repo config without dispatching jobs")
p.add_argument("--dir",required=True)
p.add_argument("--tag",required=True)
p.add_argument("--worker",required=True)
p.add_argument("--jobs",required=True,help="JSON array or object with jobs list")
p.add_argument("--input-dir")
p.add_argument("--key-file")
p.add_argument("--repos",help="Optional JSON repo list instead of geo-sweeps team preset")
p.add_argument("--parallel",type=int,default=20)
p.add_argument("--budget",type=int,default=120)
p.add_argument("--cpus",type=int,default=3)
a=p.parse_args()
root=Path(a.dir).resolve()
if (root/"config.json").exists():p.error("config.json already exists, use another directory")
worker=Path(a.worker).resolve()
jobs=Path(a.jobs).resolve()
if not worker.is_file() or not jobs.is_file():p.error("worker/jobs must exist")
raw=json.loads(jobs.read_text(encoding="utf8"))
items=raw["jobs"] if isinstance(raw,dict) else raw
if not isinstance(items,list) or not items:p.error("jobs list is empty")
preset=Path(a.repos).resolve() if a.repos else Path(__file__).resolve().parent/"references/accounts.json"
repos=json.loads(preset.read_text(encoding="utf8"))
if not 1 <= a.parallel <= 20:p.error("parallel must be 1..20")
for repo in repos:repo["max_parallel"]=a.parallel
cfg=dict(run_tag=a.tag,state_dir=str(root/"state"),branch_prefix="codex/",
command="python -u worker.py ${{ matrix.batch }}",artifact_prefix="multi-",artifact_retention_days=7,
compute=dict(cpus=a.cpus,solver_budget_s=a.budget,runs_per_job=1,overhead_minutes=10,runs_on="ubuntu-24.04",python_version="3.12"),
encryption=dict(secret_name="MVP_ARTIFACT_KEY",key_env="MVP_ARTIFACT_KEY",key_file_env="MVP_ARTIFACT_KEY_FILE",auto_discover_git_key=False),
repos=repos,payload_files=[dict(source=str(worker),target="worker.py")],jobs=items)
if a.input_dir:cfg["input_dir"]=str(Path(a.input_dir).resolve())
if a.key_file:cfg["encryption"]["key_file"]=str(Path(a.key_file).resolve())
root.mkdir(parents=True,exist_ok=True)
(root/"config.json").write_text(json.dumps(cfg,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
print(root/"config.json")
