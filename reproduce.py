"""Verify the release and rebuild the study results without writing into the evidence tree."""
from pathlib import Path
import argparse, csv, hashlib, json, math, os, shutil, subprocess, sys, tempfile

ROOT = Path(__file__).resolve().parent
D = ROOT/'evidence'

def verify():
    lines = (ROOT/'SHA256SUMS').read_text(encoding='utf8').splitlines()
    if not lines:
        raise ValueError('Missing checksums')
    seen=set()
    for line in lines:
        digest, path = line.split('  ',1)
        target=(ROOT/path).resolve()
        if target in seen or not target.is_relative_to(ROOT) or not target.is_file():
            raise ValueError('Unexpected or missing file: '+path)
        seen.add(target)
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise ValueError('Checksum mismatch: '+path)
    print('Checksums OK:', len(lines), flush=True)

def compare(a,b,key):
    if isinstance(a,dict):
        assert a.keys()==b.keys(), key
        for k in a:
            compare(a[k],b[k],key+'/'+k)
    elif isinstance(a,list):
        assert len(a)==len(b), key
        for i,(x,y) in enumerate(zip(a,b)):
            compare(x,y,key+'/'+str(i))
    elif a!=b:
        try:
            if math.isclose(float(a),float(b),rel_tol=1e-11,abs_tol=1e-11):
                return
        except (TypeError,ValueError):
            pass
        raise ValueError(f'{key}: expected {a}, got {b}')

def read(p):
    text=p.read_text(encoding='utf-8-sig')
    if p.suffix=='.csv':
        return list(csv.reader(text.splitlines()))
    if p.suffix=='.json':
        return json.loads(text)
    return text

def check_inputs():
    import numpy as np
    index=read(D/'snapshots/index.csv')
    assert len(index)==51
    count=0
    assert len({row[0] for row in index[1:]})==50
    assert sum(row[-1]=='1' for row in index[1:])==40
    for name,n,s,h,ph,kind,matched in index[1:]:
        with np.load(D/'snapshots'/name,allow_pickle=False) as z:
            assert z['initial_population'].shape==(80,int(n))
            assert z['link_rate_factors'].shape==(int(n),11)
            payload='\n'.join(json.dumps(a.tolist(),separators=(',',':')) for a in z['initial_population'])
            assert hashlib.sha256(payload.encode()).hexdigest()==ph
            assert z['task_bits'].shape==z['task_cycles'].shape==z['deadline_s'].shape==(int(n),)
            assert z['channel_gains'].shape==(int(n),11)
            if 'unique300_placements' in z.files:
                unit=D/'raw/V2/runs/E01/units'/('seed_'+s)
                meta=read(unit/'split_keys_UNIQUE300.csv')[1:]
                keys=[hashlib.sha1(np.asarray(a,dtype='<i8').tobytes()).hexdigest()[:16] for a in z['unique300_placements']]
                assert keys==[row[2] for row in meta]
                with np.load(unit/'dataset_UNIQUE300.npz',allow_pickle=False) as data:
                    assert data['X'].shape==(300,30)
                    for tag in ('train','val','test'):
                        assert set(data[tag+'_idx'])=={int(i) for i,g,k in meta if g==tag}
                count+=1
    assert count==20
    print('Inputs OK: 50 populations, 20 UNIQUE300 datasets and 6,000 placement keys.',flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-only',action='store_true',help='check distribution files with standard Python')
    parser.add_argument('--tables-only',action='store_true',help='skip rendering the six PDF figures')
    args=parser.parse_args()
    verify()
    if args.verify_only:
        return
    check_inputs()
    (ROOT/'build').mkdir(exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='analysis_',dir=ROOT/'build'))
    print('Building in',out,flush=True)
    for folder in ['figure_sources','evidence/raw','evidence/v37/ws_plus_capped']:
        shutil.copytree(ROOT/folder,out/folder,ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copyfile(ROOT/'STATISTICS_PROTOCOL.md',out/'STATISTICS_PROTOCOL.md')
    (out/'figures').mkdir()
    scripts=['build_v4_evidence','plot_v4_results','build_v5_analysis','build_v36_tables','build_v37_tables']
    if not args.tables_only:
        scripts+=['plot_publication_results','plot_v37_figures','draw_architecture_v33']
    env=dict(os.environ,PYTHONUTF8='1',MPLBACKEND='Agg',CAP_TABLES_ONLY='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    for name in scripts:
        print('Running',name,flush=True)
        with (out/(name+'.log')).open('w',encoding='utf8') as log:
            subprocess.run([sys.executable,'-B','figure_sources/'+name+'.py'],cwd=out,check=True,env=env,stdout=log)
    expected=[p for p in D.rglob('*') if p.suffix in ('.csv','.json') and p.relative_to(D).parts[0] not in ('raw','snapshots') and 'ws_plus_capped' not in p.parts]
    expected+=[*sorted((ROOT/'tables').glob('*.tex')),ROOT/'v37_numbers.tex']
    assert len(expected)==35 and len(list((ROOT/'tables').glob('*.tex')))==14
    for p in sorted(expected):
        rel=p.relative_to(ROOT)
        original, rebuilt=read(p),read(out/rel)
        if rel.as_posix()=='evidence/v5/analysis.json':
            # Validate both byte-level digests against their own CSV. The CSV
            # itself is also compared cell by cell to allow for floating point.
            for base,record in [(ROOT,original),(out,rebuilt)]:
                csv_hash = hashlib.sha256((base/'evidence/paired_statistics.csv').read_bytes()).hexdigest()
                assert record.pop('original_statistics_sha256') == csv_hash
        compare(original,rebuilt,rel.as_posix())
    print(f'Matched {len(expected)} result files including all 14 table fragments and the manuscript macros.')
    if not args.tables_only:
        import pymupdf
        figures=sorted((out/'figures').glob('*.pdf'))
        assert {p.stem for p in figures} == {
            'fig_CAP_SAEA_architecture_revised', 'v4_quality_overview', 'v4_admission_quality',
            'v7_recovery_discovery', 'v4_budget_quality', 'v7_system_tradeoffs'}
        for p in figures:
            with pymupdf.open(p) as doc:
                assert len(doc)==1 and len(doc[0].get_text().strip())>15,p
        print('Rendered 6 one-page PDFs. Scientific values are checked separately from font and layout differences.')
    summary = {
        'status':'PASS', 'python':sys.version.split()[0], 'figure_count':0 if args.tables_only else len(figures),
        'matched_files':[p.relative_to(ROOT).as_posix() for p in sorted(expected)],
        'manifest_sha256':hashlib.sha256((ROOT/'SHA256SUMS').read_bytes()).hexdigest(),
        'scope':'Analysis from archived records only'
    }
    (out/'verification.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    print('PASS',out)

if __name__=='__main__':
    if not __debug__ or os.environ.get('PYTHONOPTIMIZE'):
        raise RuntimeError('Assertions are required. Disable Python optimization.')
    main()

