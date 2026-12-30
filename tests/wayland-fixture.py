"""Private in-process mock Wayland peer for GTK OffscreenWindow tests only."""
import os, subprocess as sp, socket, struct,sys,threading
def u(*v):return struct.pack('='+str(len(v))+'I',*v)
def string(s):
 b=s.encode()+b'\0'
 return u(len(b))+b+b'\0'*(-len(b)%4)
def run(argv):
 a,b=socket.socketpair()
 def send(i,op,p=b''):a.sendall(u(i,((8+len(p))<<16)|op)+p)
 def peer():
  msg=b''
  caps={'wl_compositor':4,'wl_shm':1,'wl_output':2,'wl_seat':5,'wl_data_device_manager':3,'xdg_wm_base':1,'wl_subcompositor':1}
  registry=set()
  try:
   while True:
    data=a.recv(65536)
    if not data:break
    msg+=data
    while len(msg)>=8:
     i,n=struct.unpack_from('=II',msg)
     op=n&65535; n>>=16
     if len(msg)<n:break
     p=msg[8:n];msg=msg[n:]
     if i==1:
      handle=struct.unpack_from('=I',p)[0]
      if op==0:
       send(handle,0,u(1));send(1,1,u(handle))
      if op==1:
       registry.add(handle)
       for k,(key,ver) in enumerate(caps.items(),1):send(handle,0,u(k)+string(key)+u(ver))
     elif i in registry and op==0:
      name,size=struct.unpack_from('=II',p); key=p[8:8+size-1].decode();ver,handle=struct.unpack('=II',p[-8:])
      if key=='wl_shm':
       for fmt in [0,1]:send(handle,0,u(fmt))
      if key=='wl_output':
       send(handle,0,u(0,0,510,290,0)+string("Test")+string("Dummy")+u(0))
       send(handle,1,u(3,1920,1080,60000))
       if ver>=2:send(handle,3,u(int(os.environ.get("TEST_SCALE",1))));send(handle,2)
      if key=='wl_seat':
       send(handle,0,u(3))
       if ver>=2:send(handle,1,string('test'))
  except OSError:pass
 threading.Thread(target=peer,daemon=True).start()
 child=sp.Popen(argv,pass_fds=(b.fileno(),),env=dict(os.environ,WAYLAND_SOCKET=str(b.fileno()),GDK_BACKEND='wayland',WAYLAND_DISPLAY='mock',NO_AT_BRIDGE='1',GSETTINGS_BACKEND='memory'))
 b.close()
 try:return child.wait(60)
 finally:child.kill();a.close()
if __name__=='__main__':sys.exit(run(sys.argv[1:]))
