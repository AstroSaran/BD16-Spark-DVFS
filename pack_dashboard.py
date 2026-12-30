"""Pack a previously exported offline HTML page. Only the public JSON data is compressed."""
from pathlib import Path
import base64,gzip,hashlib,json,sys

def pack(raw):
    start='<script>\nconst D='
    end=', $=id=>document.getElementById(id);'
    head,tail=raw.split(start,1)
    data,rest=tail.split(end,1)
    parsed=json.loads(data)
    assert 'connection' not in parsed and len(parsed['trials'])==4320
    assert len(parsed['yarn'])==2 and len(parsed['transition'])==72
    b64=base64.b64encode(gzip.compress(data.encode('utf8'),mtime=0)).decode()
    js="""<script type="module">
const data64='"""+b64+"""';
async function unpack(){
 if(!('DecompressionStream' in window)){
   document.getElementById('subtitle').textContent='Open this offline file in a current version of Chrome, Firefox or Edge.';
   throw new Error('A browser with gzip support is required');
 }
 const bytes=Uint8Array.from(atob(data64),c=>c.charCodeAt(0));
 const data=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
 return await new Response(data).json();
}
const D=await unpack()"""
    return head+js+end+rest

def read_payload(html):
    block=html.split("const data64='",1)[1].split("';",1)[0]
    return json.loads(gzip.decompress(base64.b64decode(block,validate=True)))

if __name__=='__main__':
    raw=Path('run/BD16_Offline.html').read_text(encoding='utf8')
    packed=pack(raw)
    output=Path('BD16_Live.html')
    if '--check' in sys.argv:
        checked=output.read_text(encoding='utf8')
        # Compression headers may differ across Python versions.
        def template(page):
            head,tail=page.split("const data64='",1)
            return head+tail.split("';",1)[1]
        assert template(checked)==template(packed),'HTML changed, rebuild the standalone page'
        old,new=read_payload(checked),read_payload(packed)
        for k in set(old)|set(new):
            assert old.get(k)==new.get(k),k
        print('Verified page template, archived trials, delays and YARN records')
    else:
        output.write_text(packed,encoding='utf8',newline='\n')
    print('Result',len(packed.encode('utf8')),hashlib.sha256(packed.encode('utf8')).hexdigest())
