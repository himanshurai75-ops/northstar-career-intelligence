"""Rebuild the single browser bundle supported by existing Northstar servers."""
import base64,json,gzip,zipfile
from pathlib import Path
root=Path(__file__).parent
d=root/'api'
def pack():
    with zipfile.ZipFile(root/'win.pptx') as z:
        files={}
        for name in z.namelist():
            raw=z.read(name)
            files[name]=raw.decode() if name.endswith(('.xml','.rels')) else {'data':base64.b64encode(raw).decode()}
    return base64.b64encode(gzip.compress(json.dumps(files).encode(),mtime=0)).decode()
if __name__=='__main__':
    p=d/'account.js'
    marker='\n// Generated LinkedIn module. Rebuild with build_web.py\n'
    base=p.read_text('utf8').split(marker)[0]
    p.write_text(base+marker+";\nconst winTemplate='"+pack()+"'\n"+(d/'local_win.js').read_text('utf8')+'\n'+(d/'linkedin.js').read_text('utf8')+'\n;\n'+(d/'desk.js').read_text('utf8'),'utf8')
