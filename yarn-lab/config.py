from pathlib import Path
from xml.etree.ElementTree import Element,SubElement,ElementTree
def config(name,items):
    root=Element('configuration')
    for k,v in items.items():
        p=SubElement(root,'property')
        SubElement(p,'name').text=k
        SubElement(p,'value').text=str(v)
    ElementTree(root).write('conf/'+name+'.xml')
config('core-site',{'fs.defaultFS':'file:///','hadoop.tmp.dir':'/tmp/hdata'})
config('yarn-site',{'yarn.resourcemanager.hostname':'leader','yarn.resourcemanager.scheduler.class':'org.apache.hadoop.yarn.server.resourcemanager.scheduler.capacity.CapacityScheduler',
    'yarn.nodemanager.resource.memory-mb':4096,'yarn.nodemanager.resource.cpu-vcores':4,
    'yarn.scheduler.minimum-allocation-mb':128,'yarn.scheduler.maximum-allocation-mb':4096,'yarn.scheduler.maximum-allocation-vcores':4,
    'yarn.nodemanager.local-dirs':'/tmp/ydirs','yarn.nodemanager.log-dirs':'/tmp/ylogs',
    'yarn.nodemanager.vmem-check-enabled':'false','yarn.nodemanager.disk-health-checker.max-disk-utilization-per-disk-percentage':97,
    'yarn.nodemanager.env-whitelist':'JAVA_HOME,PATH,HADOOP_HOME,HADOOP_CONF_DIR,YARN_CONF_DIR,SPARK_HOME,LANG',
    'yarn.nodemanager.webapp.address':'0.0.0.0:8042','yarn.nodemanager.bind-host':'0.0.0.0'})
config('capacity-scheduler',{'yarn.scheduler.capacity.root.queues':'default','yarn.scheduler.capacity.root.default.capacity':100,
    'yarn.scheduler.capacity.maximum-am-resource-percent':0.5,
    'yarn.scheduler.capacity.resource-calculator':'org.apache.hadoop.yarn.util.resource.DominantResourceCalculator'})
Path('conf/log4j.properties').write_text('log4j.rootLogger=INFO,console\nlog4j.appender.console=org.apache.log4j.ConsoleAppender\nlog4j.appender.console.layout=org.apache.log4j.PatternLayout\nlog4j.appender.console.layout.ConversionPattern=%d %-5p %c{1} %m%n\n')
