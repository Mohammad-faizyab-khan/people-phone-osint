"""Fetch reviewed revisions, without running upstream installers or storing keys."""
import hashlib,io,json,platform,subprocess,tarfile,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sources=json.loads((ROOT/'tool-sources.json').read_text())
for name,source in sources.items():
    dest=ROOT/'.tools'/name
    if not dest.exists():
        dest.mkdir(parents=True)
        subprocess.run(['git','init',str(dest)],check=True,capture_output=True)
        subprocess.run(['git','-C',str(dest),'remote','add','origin',source['url']],check=True)
        subprocess.run(['git','-C',str(dest),'fetch','--depth','1','origin',source['commit']],check=True)
        subprocess.run(['git','-C',str(dest),'checkout','--detach','FETCH_HEAD'],check=True)
    head=subprocess.check_output(['git','-C',str(dest),'rev-parse','HEAD'],text=True).strip()
    if head!=source['commit']:raise SystemExit(f'{name}: unexpected revision; refusing to run this checkout.')
    print(name,head)

system=platform.system()
if platform.machine().lower() in ('x86_64','amd64') and system in ('Linux','Windows'):
    archive=f'phoneinfoga_{system}_x86_64.tar.gz'
    digest={'Linux':'6173dfc4ec009a6fe688068bac5a250646f5a8f56409098f5edcc7e404b12a52','Windows':'86cb62fb67221201feb414a21b2b2c3e18017884c581a826e8c4bf92ba3b8531'}[system]
    output=ROOT/'.tools/bin'/('phoneinfoga.exe' if system=='Windows' else 'phoneinfoga')
    if not output.exists():
        data=urllib.request.urlopen(f'https://github.com/sundowndev/phoneinfoga/releases/download/v2.11.0/{archive}',timeout=45).read(50_000_000)
        if hashlib.sha256(data).hexdigest()!=digest:raise SystemExit('PhoneInfoga archive checksum mismatch.')
        with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as tar:
            names=[m for m in tar.getmembers() if Path(m.name).name==output.name and m.isfile()]
            if len(names)!=1:raise SystemExit('Unexpected PhoneInfoga archive layout.')
            output.parent.mkdir(parents=True,exist_ok=True);output.write_bytes(tar.extractfile(names[0]).read());output.chmod(0o755)
    print('PhoneInfoga 2.11.0 ready')
