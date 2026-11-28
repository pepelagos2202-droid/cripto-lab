"""Create a shareable, paused copy. Never edits the running experiment."""
from pathlib import Path
import sqlite3,tempfile,json,zipfile,re,hashlib
from datetime import datetime,timezone,timedelta

ROOT=Path(__file__).resolve().parent

def build(destination):
    with tempfile.TemporaryDirectory() as tmp:
        snapshot=Path(tmp)/'lab.sqlite'
        source=sqlite3.connect((ROOT/'data/lab.sqlite').as_uri()+'?mode=ro',uri=True)
        copy=sqlite3.connect(snapshot);source.backup(copy);source.close()
        state=json.loads(copy.execute("SELECT v FROM kv WHERE k='state'").fetchone()[0])
        state.update(collecting=False,entries=False,managing=False,manual_override=True)
        state['config']['auto_start']=False
        copy.execute("UPDATE kv SET v=? WHERE k='state'",(json.dumps(state),));copy.commit()
        assert copy.execute('PRAGMA quick_check').fetchone()[0]=='ok'
        counts={name:copy.execute('SELECT count(*) FROM '+name).fetchone()[0] for name in ('events','candles','models','jobs')}
        copy.close()
        with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED) as z:
            for p in ROOT.iterdir():
                if not p.is_file() or p.suffix not in ('.py','.js','.json','.bat','.txt','.md'):continue
                if p.name in ('verification-tests.txt','SOPORTE_FUTUROS.md','AUDITORIA_2026-11-25.txt','ACTUALIZACION_DASHBOARD.txt','CONTINUAR.md','VERIFICACION.md'):continue
                content=p.read_bytes()
                if p.name=='app.py':
                    content=re.sub(rb"password='[^']*'",b'password=None',content)
                z.writestr(p.name,content)
            for name in ('static','data/models','data/research'):
                for p in (ROOT/name).rglob('*'):
                    if p.is_file():z.write(p,p.relative_to(ROOT).as_posix())
            for name in ('entrega-resultados.json','operaciones.csv','mexc-public-check.json'):
                p=ROOT/'evidence'/name
                if p.exists():z.write(p,'evidence/'+name)
            z.write(snapshot,'data/lab.sqlite')
            z.writestr('LEEME.txt','Empieza con GUIA_ENTREGA.txt. Esta copia conserva el historial y arranca pausada. La clave temporal aparece en la consola. No contiene credenciales privadas de MEXC.\n')
            z.writestr('MANIFIESTO.json',json.dumps(dict(date=datetime.now(timezone(timedelta(hours=-6))).date().isoformat(),paused_copy=True,counts=counts,active_models=state['active']),indent=2))
        with zipfile.ZipFile(destination) as z:
            assert z.testzip() is None
            restored=Path(tmp)/'restored.sqlite';restored.write_bytes(z.read('data/lab.sqlite'))
            c=sqlite3.connect(restored);assert c.execute('PRAGMA quick_check').fetchone()[0]=='ok'
            restored_state=json.loads(c.execute("SELECT v FROM kv WHERE k='state'").fetchone()[0]);c.close()
            assert restored_state['active']==state['active'] and not restored_state['collecting']
        return dict(path=str(destination),bytes=destination.stat().st_size,sha256=hashlib.sha256(destination.read_bytes()).hexdigest(),counts=counts)

if __name__=='__main__':
    print(json.dumps(build(ROOT.parent/'Cripto-Lab-Entrega-2026-11-26.zip'),indent=2))
