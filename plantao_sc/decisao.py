"""Deduplicação antes de renderizar; recibos confirmados ou incertos bloqueiam retry."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo
from cap_sul import assinatura, urgente, SEVERIDADES

TZ=ZoneInfo("America/Sao_Paulo")
P=Path("output/plantao_sc/consulta.json")
H=Path("data/alertas_publicados.json")

def escolher(avisos,hist,agora,rapido=False):
    hoje=agora.date().isoformat()
    feitos={}; legado=[]; diaria=False
    for k,r in hist.items():
        if not isinstance(r,dict) or not (r.get("media_id") or r.get("status") in ("published","incerto")):continue
        if k==hoje or (k.startswith(hoje) and not r.get("extraordinario")):diaria=True
        for x in r.get("avisos",[]):
            for chave in (x.get("id"),x.get("assinatura")):
                if chave:feitos[chave]=max(feitos.get(chave,0),x["nivel"])
        if not r.get("avisos"):
            try:legado.append(dt.datetime.fromisoformat(r["em"]))
            except (KeyError,ValueError):pass
    if diaria and not rapido:return [],hoje
    novos=[]
    for a in avisos:
        if rapido and not urgente(a,agora):continue
        try:
            if dt.datetime.fromisoformat(a["fim"])<=agora:continue
        except (KeyError,ValueError):continue
        a.setdefault("assinatura",assinatura(a))
        nivel=SEVERIDADES.get(a.get("severidade"),0)
        if nivel<=max(feitos.get(a.get("aviso_id"),0),feitos.get(a["assinatura"],0)):continue
        if rapido and legado:
            try:
                if dt.datetime.fromisoformat(a["emitido_em"])<=max(legado):continue
            except (KeyError,ValueError):continue
        if any(a["assinatura"]==x["assinatura"] and SEVERIDADES.get(x["severidade"],0)>=nivel for x in novos):continue
        novos.append(a)
    key=hoje
    if rapido:key=hoje+"-extra-"+hashlib.sha256("|".join(sorted(f"{a['aviso_id']}:{a['severidade']}" for a in novos)).encode()).hexdigest()[:16]
    return novos,key

def principal():
    d=json.loads(P.read_text())
    sim=os.getenv("PREVISAO_SIMULACAO")=="1"
    rapido=os.getenv("SC_ALERTA_URGENTE")=="true"
    h=json.loads(H.read_text()) if H.exists() else {}
    if sim:novos,key=d["avisos_oficiais"],"simulacao"
    else:novos,key=escolher(d.get("avisos_oficiais",[]),h,dt.datetime.now(TZ),rapido)
    d.update(avisos_oficiais=novos,eventos=novos,publicar=bool(novos),extraordinario=rapido)
    P.write_text(json.dumps(d,ensure_ascii=False,indent=2))
    print("Avisos inéditos:",len(novos),"chave:",key)
    with open(os.environ["GITHUB_OUTPUT"],"a") as f:f.write(f"seguir={'sim' if novos else 'nao'}\nchave={key}\n")

if __name__=="__main__":principal()
