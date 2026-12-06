from pathlib import Path
import yaml

def test_monitoring_wiring():
    root=Path(__file__).resolve().parents[1]
    compose=yaml.safe_load((root/'compose.yaml').read_text())
    assert {'postgres','incident-service','prometheus','alertmanager','demo-target','ollama','qdrant','grafana','loki','alloy','shop-checkout','shop-order','shop-payment','shop-inventory'}==set(compose['services'])
    am=yaml.safe_load((root/'monitoring/alertmanager/alertmanager.yml').read_text())
    assert am['receivers'][0]['webhook_configs'][0]['url']=='http://incident-service:8000/alerts'
    assert am['receivers'][0]['webhook_configs'][0]['send_resolved'] is True
    prom=yaml.safe_load((root/'monitoring/prometheus/prometheus.yml').read_text())
    assert prom['scrape_configs'][0]['static_configs'][0]['targets']==['demo-target:8001']

def test_kubernetes_resources():
    root=Path(__file__).resolve().parents[1]
    docs=list(yaml.safe_load_all((root/'k8s/stack.yaml').read_text()))
    services={d['metadata']['name'] for d in docs if d['kind']=='Service'}
    assert services=={'postgres','incident-service','demo-target','prometheus','alertmanager','ollama','qdrant','grafana','loki','shop-checkout','shop-order','shop-payment','shop-inventory'}
    config_names={d['metadata']['name'] for d in docs if d['kind']=='ConfigMap'}
    pvcs={d['metadata']['name'] for d in docs if d['kind']=='PersistentVolumeClaim'}
    for d in docs:
        if d['kind']!='Deployment':continue
        for v in d['spec']['template']['spec'].get('volumes',[]):
            if 'configMap' in v:assert v['configMap']['name'] in config_names
            if 'persistentVolumeClaim' in v:assert v['persistentVolumeClaim']['claimName'] in pvcs
