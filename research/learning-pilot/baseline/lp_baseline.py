import json, glob, os, subprocess, sys, hashlib
# Read-only extraction of non-sensitive fields: stage journal + executor receipts.
j = subprocess.run(["journalctl","-u","nyxa-admin-stage.service","--no-pager","-o","json"],capture_output=True,text=True).stdout.splitlines()
stage=[]; stage_raw=0; stage_err=[]
for line in j:
    e=json.loads(line); m=e.get("MESSAGE","")
    if not isinstance(m,str) or not m.startswith("[{"): continue
    stage_raw+=1
    ts=int(e["__REALTIME_TIMESTAMP"])//10**6
    for x in json.loads(m):
        if "bundle" in x and "request_id" in x: stage.append((ts,x["bundle"],x["request_id"],x.get("submission","")))
        else: stage_err.append((ts,sorted(x.keys())))
rec=[]
for f in sorted(glob.glob("/var/lib/nyxa-admin/receipts/*.json")):
    d=json.load(open(f)); r=d.get("result") or {}
    steps=r.get("steps") or []
    rec.append((d.get("at"),d.get("bundle_sha256"),d.get("grant_id"),r.get("ok"),[(s.get("mode"),s.get("rc")) for s in steps],d.get("status") or r.get("status") or "", os.path.basename(f)[:30]))
print("JOURNAL_FIRST", subprocess.run("journalctl -u nyxa-admin-stage.service --no-pager -o short-iso | head -1 | cut -c1-25",shell=True,capture_output=True,text=True).stdout.strip())
print("STAGE_MSG",stage_raw,"STAGE_ENTRIES",len(stage),"STAGE_ERR",len(stage_err))
for s in stage_err: print("SE",*s)
for s in stage: print("S",s[0],s[1][:12],s[2][:8],s[3][:45])
for r in rec: print("R",r[0],(r[1] or "-")[:12],(r[2] or "-")[:8],r[3],r[4],r[5],r[6])
