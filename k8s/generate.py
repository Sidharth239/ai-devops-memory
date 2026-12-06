"""Generate the local Kubernetes deployment from shared monitoring configs."""
from pathlib import Path
import yaml

ROOT=Path(__file__).resolve().parents[1]
NS='devops-memory'
resources=[]
def obj(kind,name,**kw):
    return {'apiVersion':'apps/v1' if kind=='Deployment' else 'v1','kind':kind,'metadata':{'name':name,'namespace':NS},**kw}
def add(kind,name,**kw): resources.append(obj(kind,name,**kw))
def config(name,files):
    add('ConfigMap',name,data={Path(f).name:(ROOT/f).read_text() for f in files})
def pvc(name,size):
    add('PersistentVolumeClaim',name,spec={'accessModes':['ReadWriteOnce'],'resources':{'requests':{'storage':size}}})
def vol(name,kind,source=None):
    return {'name':name,kind:({'claimName':source} if kind=='persistentVolumeClaim' else {'name':source} if kind=='configMap' else {})}
def mount(name,path,ro=False): return {'name':name,'mountPath':path,**({'readOnly':True} if ro else {})}
def env(values):
    return [{'name':k,**({'valueFrom':{'secretKeyRef':{'name':'devops-secrets','key':v[1:]}}} if v.startswith('@') else {'value':v})} for k,v in values.items()]
def container(name,image,port=None,values=None,cmd=None,args=None,mounts=None,probe=None):
    c={'name':name,'image':image,'imagePullPolicy':'IfNotPresent'}
    if port:c['ports']=[{'containerPort':port}]
    if values:c['env']=env(values)
    if cmd:c['command']=cmd
    if args:c['args']=args
    if mounts:c['volumeMounts']=mounts
    if probe:c['readinessProbe']={'httpGet':{'path':probe,'port':port},'periodSeconds':5,'timeoutSeconds':3}
    return c
def deploy(name,containers,port=None,volumes=None,group=None):
    labels={'app':name}; pod={'containers':containers}
    if volumes:pod['volumes']=volumes
    if group:pod['securityContext']={'fsGroup':group}
    add('Deployment',name,spec={'replicas':1,'strategy':{'type':'Recreate'},'selector':{'matchLabels':labels},'template':{'metadata':{'labels':labels},'spec':pod}})
    if port:add('Service',name,spec={'selector':labels,'ports':[{'port':port,'targetPort':port}]})
for name, size in [('postgres-data','2Gi'),('qdrant-data','2Gi'),('ollama-data','10Gi'),('prometheus-data','2Gi'),('alertmanager-data','1Gi'),('loki-data','2Gi'),('grafana-data','1Gi')]:pvc(name,size)
for name, files in {'prometheus-config':['monitoring/prometheus/prometheus.yml','monitoring/prometheus/alerts.yml'],'alertmanager-config':['monitoring/alertmanager/alertmanager.yml'],'loki-config':['monitoring/loki/config.yml'],'alloy-config':['monitoring/alloy/config.alloy'],'grafana-datasources':['monitoring/grafana/provisioning/datasources/local.yml'],'grafana-providers':['monitoring/grafana/provisioning/dashboards/local.yml'],'grafana-dashboards':['monitoring/grafana/dashboards/devops.json']}.items():config(name,files)
# Names and DNS addresses match Compose so monitoring configurations are shared.
deploy('postgres',[container('postgres','postgres:16-alpine',5432,{'POSTGRES_DB':'devops_memory','POSTGRES_USER':'devops','POSTGRES_PASSWORD':'@postgres-password','PGDATA':'/var/lib/postgresql/data/pgdata'},mounts=[mount('data','/var/lib/postgresql/data')])],5432,[vol('data','persistentVolumeClaim','postgres-data')])
deploy('qdrant',[container('qdrant','qdrant/qdrant:v1.13.6',6333,mounts=[mount('data','/qdrant/storage')])],6333,[vol('data','persistentVolumeClaim','qdrant-data')])
deploy('ollama',[container('ollama','ollama/ollama:0.6.8',11434,mounts=[mount('data','/root/.ollama')])],11434,[vol('data','persistentVolumeClaim','ollama-data')])
deploy('incident-service',[container('incident-service','devops-memory:phase2',8000,{'PGHOST':'postgres','PGDATABASE':'devops_memory','PGUSER':'devops','PGPASSWORD':'@postgres-password','OLLAMA_URL':'http://ollama:11434','QDRANT_URL':'http://qdrant:6333','OLLAMA_CHAT_MODEL':'qwen2.5:3b','EMBED_MODEL':'nomic-embed-text'},probe='/health')],8000)
deploy('demo-target',[container('demo-target','devops-memory:phase2',8001,{'DEMO_LOG_FILE':'/app/logs/demo.log'},cmd=['uvicorn','demo_target.main:app','--host','0.0.0.0','--port','8001'],mounts=[mount('logs','/app/logs')],probe='/'),container('alloy','grafana/alloy:v1.8.3',args=['run','--storage.path=/var/lib/alloy','/etc/alloy/config.alloy'],mounts=[mount('config','/etc/alloy',True),mount('logs','/app/logs',True),mount('positions','/var/lib/alloy')])],8001,[vol('logs','emptyDir'),vol('positions','emptyDir'),vol('config','configMap','alloy-config')],1000)
deploy('alertmanager',[container('alertmanager','prom/alertmanager:v0.28.1',9093,args=['--config.file=/etc/alertmanager/alertmanager.yml','--storage.path=/alertmanager'],mounts=[mount('config','/etc/alertmanager',True),mount('data','/alertmanager')])],9093,[vol('config','configMap','alertmanager-config'),vol('data','persistentVolumeClaim','alertmanager-data')],65534)
deploy('prometheus',[container('prometheus','prom/prometheus:v3.3.0',9090,args=['--config.file=/etc/prometheus/prometheus.yml','--storage.tsdb.path=/prometheus'],mounts=[mount('config','/etc/prometheus',True),mount('data','/prometheus')])],9090,[vol('config','configMap','prometheus-config'),vol('data','persistentVolumeClaim','prometheus-data')],65534)
deploy('loki',[container('loki','grafana/loki:3.4.2',3100,args=['-config.file=/etc/loki/config.yml'],mounts=[mount('config','/etc/loki',True),mount('data','/loki')])],3100,[vol('config','configMap','loki-config'),vol('data','persistentVolumeClaim','loki-data')],10001)
deploy('grafana',[container('grafana','grafana/grafana:11.6.0',3000,{'GF_SECURITY_ADMIN_PASSWORD':'@grafana-password'},mounts=[mount('data','/var/lib/grafana'),mount('datasources','/etc/grafana/provisioning/datasources',True),mount('providers','/etc/grafana/provisioning/dashboards',True),mount('dashboards','/var/lib/grafana/dashboards',True)])],3000,[vol('data','persistentVolumeClaim','grafana-data'),vol('datasources','configMap','grafana-datasources'),vol('providers','configMap','grafana-providers'),vol('dashboards','configMap','grafana-dashboards')],472)
for role in ('checkout','order','inventory','payment'):
    name='shop-'+role
    deploy(name,[container(name,'devops-memory:phase2',8100,{'SHOP_ROLE':role},cmd=['uvicorn','demo_target.shop:app','--host','0.0.0.0','--port','8100'],probe='/health')],8100)
add('ServiceAccount','incident-reader')
resources.extend([
    {'apiVersion':'rbac.authorization.k8s.io/v1','kind':'Role','metadata':{'name':'incident-reader','namespace':NS},'rules':[{'apiGroups':[''],'resources':['pods'],'verbs':['get','list']},{'apiGroups':['apps'],'resources':['deployments'],'verbs':['get','list']}]},
    {'apiVersion':'rbac.authorization.k8s.io/v1','kind':'RoleBinding','metadata':{'name':'incident-reader','namespace':NS},'roleRef':{'apiGroup':'rbac.authorization.k8s.io','kind':'Role','name':'incident-reader'},'subjects':[{'kind':'ServiceAccount','name':'incident-reader','namespace':NS}]}
])
for resource in resources:
    if resource['kind']=='Deployment':
        spec=resource['spec']['template']['spec']
        if resource['metadata']['name']=='incident-service':spec['serviceAccountName']='incident-reader'
        else:spec['automountServiceAccountToken']=False
(ROOT/'k8s/stack.yaml').write_text('# Generated by k8s/generate.py. Local demonstration only.\n'+yaml.safe_dump_all(resources,sort_keys=False))
