import urllib.request,json,time
for i in range(60):
    try:
        status=json.load(urllib.request.urlopen('http://leader:8088/ws/v1/cluster/metrics',timeout=2))['clusterMetrics']
        if status['activeNodes']==2:
            print('READY',status['activeNodes'],status['totalMB'],status['totalVirtualCores'])
            break
    except Exception as e:
        if i%10==0:print(e,flush=True)
    time.sleep(1)
else:raise RuntimeError("Both NodeManagers must register")
