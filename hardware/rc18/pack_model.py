from pathlib import Path
import struct,zlib,zipfile,glob
z=zipfile.ZipFile(glob.glob('espressif*2.6.2.zip')[0])
models={'mn7_cn':['_MODEL_INFO_','mn7_index','mn7_data','vocab'],'fst':['commands_cn.txt','commands_en.txt']}
size=4+sum(36+40*len(v) for v in models.values())
head=struct.pack('<I',len(models));body=b''
for name,files in models.items():
 head+=struct.pack('<32sI',name.encode(),len(files))
 for k in files:
  data=z.read('model/multinet_model/'+name+'/'+k)
  head+=struct.pack('<32sII',k.encode(),size+len(body),len(data))
  body+=data+b'\0'*(-len(data)%4)
assert len(head)==size
src=head+body
b=zlib.compress(src,9)
assert zlib.decompress(b)==src
with open('model.h','w') as f:
 print('#define MODEL_SIZE',len(src),file=f)
 print('static const unsigned char packed[] __attribute__((aligned(16))) = {',file=f)
 for i in range(0,len(b),256):print(','.join(map(str,b[i:i+256]))+',',file=f)
 print('};',file=f)
Path('ESP-SR-LICENSE.txt').write_bytes(z.read('LICENSE'))
print(len(src),len(b))
