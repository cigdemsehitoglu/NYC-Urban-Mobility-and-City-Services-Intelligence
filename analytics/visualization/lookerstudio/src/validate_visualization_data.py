#!/usr/bin/env python3
from __future__ import annotations
import argparse, hashlib, json, sqlite3, sys
from pathlib import Path

def sha256(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--export-dir', required=True)
    a=p.parse_args()
    root=Path(a.export_dir).resolve()
    manifest_path=root/'export_manifest.json'
    if not manifest_path.is_file(): raise FileNotFoundError(manifest_path)
    m=json.loads(manifest_path.read_text(encoding='utf-8'))
    failures=[]
    for item in m.get('outputs',[]):
        path=root/item['file']
        if not path.is_file(): failures.append(f"missing: {item['file']}"); continue
        if sha256(path)!=item['sha256']: failures.append(f"hash mismatch: {item['file']}")
        if item['bytes']!=path.stat().st_size: failures.append(f"size mismatch: {item['file']}")
    dbs=[root/x['file'] for x in m.get('outputs',[]) if x['file'].endswith('.db')]
    for db in dbs:
        con=sqlite3.connect(f'file:{db.as_posix()}?mode=ro', uri=True)
        try:
            result=con.execute('PRAGMA integrity_check').fetchone()[0]
            if result!='ok': failures.append(f"SQLite integrity failed: {result}")
            tables=[r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            if not tables: failures.append('SQLite database has no tables')
        finally: con.close()
    if m.get('input_quality',{}).get('status')!='PASS': failures.append('Gold input quality state is not PASS')
    if failures:
        print('EXPORT VALIDATION: FAIL')
        for x in failures: print('FAIL',x)
        return 1
    print('EXPORT VALIDATION: PASS')
    print('Platform:',m.get('platform_target'))
    print('Output files verified:',len(m.get('outputs',[])))
    if dbs: print('SQLite integrity: PASS')
    print('Gold source write:',m.get('cost_and_privacy',{}).get('source_gold_modified'))
    return 0
if __name__=='__main__':
    try: raise SystemExit(main())
    except Exception as e:
        print(f'ERROR: {type(e).__name__}: {e}',file=sys.stderr); raise SystemExit(1)
