import time, urllib.request
ua={"User-Agent":"Mozilla/5.0 (Linux; Android 14) Mobile"}
for u in ["https://levylift.com/cook-county-illinois","https://levylift.com/start","https://levylift.com/maryland","https://levylift.com/"]:
    ts=[]
    for i in range(4):
        t=time.time(); r=urllib.request.urlopen(urllib.request.Request(u,headers=ua),timeout=60); b=r.read(); ts.append(round(time.time()-t,2))
    print(u, "status",r.status,"bytes",len(b),"times",ts)
