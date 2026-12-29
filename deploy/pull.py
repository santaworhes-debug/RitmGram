import urllib.request as u, json, hashlib, tarfile, shutil, tempfile, os
name='iamxvbaba/gramsrv/server'
token=json.load(u.urlopen('https://ghcr.io/token?service=ghcr.io&scope=repository:'+name+':pull'))['token']
def get(path):
 return u.urlopen(u.Request('https://ghcr.io/v2/'+name+'/'+path,headers={'Accept':'application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json','Authorization':'Bearer '+token}),timeout=30)
def manifest(tag):
 data=get('manifests/'+tag).read()
 print('digest',hashlib.sha256(data).hexdigest())
 return json.loads(data)
m=manifest('main')
if 'manifests' in m:
 m=manifest(next(x['digest'] for x in m['manifests'] if x.get('platform',{}).get('architecture')=='amd64'))
print('revision',json.load(get('blobs/'+m['config']['digest']))['config'].get('Labels',{}).get('org.opencontainers.image.revision'))
print('sizes',[x['size'] for x in m['layers']])
for layer in reversed(m['layers']):
 if layer['size']<12000000:continue
 with tempfile.TemporaryFile() as f:
  with get('blobs/'+layer['digest']) as b:shutil.copyfileobj(b,f)
  f.seek(0)
  assert 'sha256:'+hashlib.file_digest(f,'sha256').hexdigest()==layer['digest']
  f.seek(0)
  with tarfile.open(fileobj=f) as t:
   for item in t:
    if item.name=='usr/local/bin/telesrv' and item.isfile():
     with open('telesrv.new','wb') as out:shutil.copyfileobj(t.extractfile(item),out)
     os.chmod('telesrv.new',0o755)
     os.replace('telesrv.new','telesrv')
     print('OK',item.size)
     quit()
raise Exception('no binary')
