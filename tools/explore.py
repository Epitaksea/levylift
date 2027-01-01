import re, urllib.request, csv, io
ua={"User-Agent":"Mozilla/5.0"}
page=urllib.request.urlopen(urllib.request.Request("https://developers.google.com/google-ads/api/data/geotargets",headers=ua),timeout=60).read().decode()
links=sorted(set(re.findall(r'(/static/google-ads/api/data/geo/geotargets-[\d-]+\.csv(?:\.zip)?)',page)))
print("links",links[-3:])
url="https://developers.google.com"+links[-1]
raw=urllib.request.urlopen(urllib.request.Request(url,headers=ua),timeout=120).read()
if url.endswith(".zip"):
    import zipfile; z=zipfile.ZipFile(io.BytesIO(raw)); raw=z.read(z.namelist()[0])
rows=list(csv.reader(io.StringIO(raw.decode("utf-8","replace"))))
print(rows[0])
cities={"Schaumburg","Palatine","Orland Park","Hoffman Estates","Inverness","Orland Hills","Calumet City","Dolton","Harvey","South Holland","Lansing","Riverdale","Thornton","Phoenix","Dixmoor","Burnham","Homewood","Glenwood","Chicago"}
zips={"60630","60634","60641","60646","60656","60639"}
for r in rows[1:]:
    cid,name,canon,parent,cc,typ,status=r[:7]
    if cc!="US": continue
    if ",Illinois," in canon and ((typ=="City" and name in cities) or (typ=="Postal Code" and name in zips) or (typ=="County" and name=="Cook County")):
        print(cid,name,typ,canon,status)
