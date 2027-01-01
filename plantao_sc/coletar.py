"""Plantão SC (10h): avisos oficiais vigentes — INMET (CAP) e Defesa Civil via IDAP (CAP),
que traz os avisos estaduais (Defesa Civil de Santa Catarina) — e, só como
monitoramento, sinais de dois modelos (ICON + GFS) nos 295 pontos.
Só aviso OFICIAL verificado (origem, área, validade e conteúdo) vira vídeo."""
import datetime as dt
import json
import math
import os
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo
import requests
import cap_sul
import yaml
from urllib.parse import urljoin, urlparse
from politica_alertas import filtrar_oficiais as _pol_oficiais, filtrar_modelos as _pol_modelos

TZ = ZoneInfo("America/Sao_Paulo")
def locais():
    doc=yaml.safe_load(Path("config/locais.yaml").read_text(encoding="utf-8"))
    rows=[x for x in doc["locations"] if x.get("type")=="city" and str(x.get("ibge","")).startswith("42")]
    if len({x["ibge"] for x in rows})!=295:
        raise ValueError("Cadastro SC não contém as 295 localidades distintas")
    return rows

MODELOS=("icon_seamless","gfs_seamless")
INMET="https://apiprevmet3.inmet.gov.br/avisos/ativos"
API="https://api.open-meteo.com/v1/forecast"
TIPOS={"TEMPESTADE":"temporal","CHUVAS INTENSAS":"chuva","BAIXA UMIDADE":"umidade",
       "GEADA":"geada","ONDA DE FRIO":"frio","DECLINIO DE TEMPERATURA":"frio","ONDA DE CALOR":"calor","RESSACA":"ressaca","DESLIZAMENTO":"deslizamento",
       "ACUMULADO DE CHUVA":"chuva","GRANIZO":"granizo",
       "VENDAVAL":"vento","CICLONE":"ciclone",
       "CICLONE EXTRATROPICAL":"ciclone",
       "CICLONE TROPICAL":"ciclone","CICLONE SUBTROPICAL":"ciclone",
       "INUNDACAO":"inundacao","ALAGAMENTO":"alagamento","ENXURRADA":"enxurrada",
       "TORNADO":"tornado","TRANSBORDAMENTO":"inundacao"}
PRIORIDADE={"geada":3,"frio":3,"deslizamento":8,"ressaca":4,"calor":3,"umidade":2,"tornado":9,"inundacao":8,"enxurrada":8,"alagamento":7,"ciclone":6,"granizo":5,"temporal":4,"chuva":3,"vento":2}
NS={"c":"urn:oasis:names:tc:emergency:cap:1.2"}

def normal(s):
    return "".join(ch for ch in unicodedata.normalize("NFD",str(s)) if not unicodedata.combining(ch)).upper().strip()

def obter(url,params=None):
    for tentativa in range(3):
        try:
            r=requests.get(url,params=params,timeout=(10,35),
                 headers={"User-Agent":"PrevisaoSC/1.0 github.com/pabloramoa-dev/previsao-sc"})
            if r.status_code in (429,500,502,503,504) and tentativa < 2:
                espera = r.headers.get("Retry-After","")
                if espera:
                    try:
                        segundos = float(espera)
                    except ValueError:
                        from email.utils import parsedate_to_datetime
                        try:
                            segundos=(parsedate_to_datetime(espera)-dt.datetime.now(dt.timezone.utc)).total_seconds()
                        except (TypeError, ValueError):
                            segundos=120
                    if segundos>60:
                        r.raise_for_status()
                else:
                    segundos=20*(tentativa+1)
                time.sleep(max(1,segundos))
                continue
            r.raise_for_status()
            if r.url.split("/")[2] != url.split("/")[2]:
                raise ValueError("Redirecionamento não autorizado")
            return r
        except (requests.Timeout,requests.ConnectionError):
            if tentativa == 2:
                raise
            time.sleep(10*(tentativa+1))

def converter_cap(a):
    tipo=TIPOS.get(normal(a["evento"])) or tipo_hidro(a["evento"])
    if not tipo:return None
    return dict(tipo=tipo,inicio=a["inicio"],fim=a["fim"],local=a["cidades"][0],cidades=a["cidades"],
                aviso_id=a["id"],severidade=a["severidade"],evento=a["evento"],url=a["url"],fonte=a["fonte"],
                descricao=a["descricao"],emitido_em=a["emitido_em"],assinatura=cap_sul.assinatura(a))

def avisos_inmet(agora, com_erros=False):
    aa,erros=cap_sul.consultar(agora,cap_sul.cadastro(),"SC","INMET")
    if erros: print("INMET revisão:",erros)
    avisos=[] if erros and os.getenv("SC_ALERTA_URGENTE")=="true" else [x for a in aa if (x:=converter_cap(a))]
    return (avisos,erros) if com_erros else avisos

def horas(resposta,agora):
    hourly=resposta["hourly"]; units=resposta["hourly_units"]
    if units["precipitation"]!="mm" or units["wind_gusts_10m"]!="km/h":
        raise ValueError("Unidades inesperadas")
    first=agora.replace(minute=0,second=0,microsecond=0)+dt.timedelta(hours=1)
    out={}
    for i,raw in enumerate(hourly["time"]):
        h=dt.datetime.fromisoformat(raw).replace(tzinfo=TZ)
        if first<=h<first+dt.timedelta(hours=24):
            x={k:hourly[k][i] for k in ("precipitation","wind_gusts_10m","weather_code")}
            if any(v is None or not math.isfinite(float(v)) or float(v)<0 for v in x.values()):
                raise ValueError("Previsão incompleta")
            out[h]=x
    if len(out)!=24:raise ValueError("Janela horária incompleta")
    return out

def sinais(h):
    resultado=[]
    for instante,r in sorted(h.items()):
        def adicionar(tipo,val,unidade,dur=1):
            resultado.append({"tipo":tipo,"inicio":instante.isoformat(),
                "fim":(instante+dt.timedelta(hours=dur)).isoformat(),
                "valor":round(float(val),1),"unidade":unidade})
        w=int(r["weather_code"])
        if w in (95,96,99):adicionar("temporal",w,"WMO")
        if w in (96,99):adicionar("granizo",w,"WMO")
        if r["wind_gusts_10m"]>=60:adicionar("vento",r["wind_gusts_10m"],"km/h")
        if r["precipitation"]>=20:adicionar("chuva",r["precipitation"],"mm em 1h")
        for n,lim in ((3,30),(24,50)):
            janela=[h.get(instante+dt.timedelta(hours=k)) for k in range(n)]
            if all(janela):
                mm=sum(z["precipitation"] for z in janela)
                if mm>=lim:adicionar("chuva",mm,f"mm em {n}h",n)
    return resultado


IDAP="https://idapfile.mdr.gov.br/idap/api/rss/cap"

def campo(n,k):
    return next((x.text or "" for x in n if x.tag.split("}")[-1]==k),"")

def tipo_hidro(texto):
    t=normal(texto)
    for padrao,tipo in [(r"DESLIZ|MOVIMENTO DE MASSA","deslizamento"),(r"RESSACA|AGITACAO MARITIMA|ONDAS","ressaca"),(r"BAIXA UMIDADE","umidade"),(r"GEADA","geada"),(r"FRIO|DECLINIO DE TEMPERATURA","frio"),(r"CALOR","calor"),(r"TORNADO","tornado"),(r"TRANSBORD|INUNDAC|ENCHENTE","inundacao"),(r"ENXURRADA","enxurrada"),(r"ALAGAMENTO","alagamento"),(r"GRANIZO","granizo"),(r"TEMPEST|TEMPORA","temporal"),(r"CHUVA","chuva"),(r"VENDAVAL|VENTO","vento"),(r"CICLONE","ciclone")]:
        if re.search(padrao,t):return tipo

def avisos_defesa(agora, cadastro):
    aa,erros=cap_sul.consultar(agora,cap_sul.cadastro(),"SC","Defesa Civil (IDAP)")
    if erros and os.getenv("SC_ALERTA_URGENTE")=="true":return [],erros
    return [x for a in aa if (x:=converter_cap(a))],erros

def modelos(agora,cadastro):
    # Consulta todos os municípios, em lotes limitados.
    eventos=[]; erros=[]; consultadas=0
    for i in range(0,len(cadastro),25):
        lote=cadastro[i:i+25]
        try:
            respostas=[]
            for modelo in MODELOS:
                params={"latitude":",".join(str(x["latitude"]) for x in lote),
                        "longitude":",".join(str(x["longitude"]) for x in lote),
                        "hourly":"precipitation,wind_gusts_10m,weather_code","models":modelo,
                        "timezone":"America/Sao_Paulo","forecast_days":3,"wind_speed_unit":"kmh","precipitation_unit":"mm"}
                j=obter(API,params).json()
                if not isinstance(j,list) or len(j)!=len(lote):raise ValueError("Lote incompleto")
                respostas.append(j)
            for k,x in enumerate(lote):
                aa,bb=[sinais(horas(respostas[n][k],agora)) for n in range(2)]
                consultadas+=1
                for e in aa:
                    pares=[b for b in bb if b["tipo"]==e["tipo"] and b["unidade"]==e["unidade"]
                           and max(e["inicio"],b["inicio"])<min(e["fim"],b["fim"])]
                    if pares:
                        b=max(pares,key=lambda x:x["valor"])
                        eventos.append(dict(e,local=x["name"],cidades=[x["name"]],fonte="ICON + GFS",
                            valor=min(e["valor"],b["valor"]),url="https://open-meteo.com/"))
        except Exception as exc:
            erros.append({"lote":i,"erro":str(exc)})
            # Evita multiplicar 429 quando o provedor esgota a cota.
            if isinstance(exc,requests.HTTPError) and exc.response is not None and exc.response.status_code==429:
                break
    eventos.sort(key=lambda e:(-PRIORIDADE[e["tipo"]],-e["valor"],e["inicio"]))
    return eventos,consultadas,erros

def verificar():
    agora=dt.datetime.now(TZ); cadastro=locais()
    fontes={}; oficiais=[]
    for nome,func in (("INMET",lambda:avisos_inmet(agora,True)),("Defesa Civil (IDAP)",lambda:avisos_defesa(agora,cadastro))):
        try:
            aa,erros=func(); oficiais.extend(aa)
            fontes[nome]={"status":"parcial" if erros else "ok","avisos":len(aa),"erros":erros}
        except Exception as exc:fontes[nome]={"status":"falha","erro":str(exc)}
    # Portal estadual em tempo real é independente do CAP e serve de reserva.
    # Só texto com nível explícito, validade e município identificado vira aviso;
    # níveis não equivalentes ao CAP ficam no relatório para revisão.
    try:
        from plantao_sc.portal_sc import consultar as consultar_portal
        aa,pend=consultar_portal(agora,cap_sul.cadastro())
        oficiais.extend([x for a in aa if (x:=converter_cap(a))])
        fontes["Defesa Civil SC (portal)"]={"status":"parcial" if pend else "ok","avisos":len(aa),"revisao":pend}
    except Exception as exc:
        fontes["Defesa Civil SC (portal)"]={"status":"falha","erro":str(exc)}
    # Modelos não impedem um aviso oficial válido de gerar o vídeo.
    rapido=os.getenv("SC_ALERTA_URGENTE")=="true"
    previstos,n,erros=([],0,[]) if rapido else modelos(agora,cadastro)
    if not rapido: fontes["ICON + GFS"]={"status":"ok" if n==295 else "parcial" if n else "falha","cidades":n,"erros":erros}
    niveis={"Extreme":3,"Severe":2,"Moderate":1,"Minor":0,"Unknown":0}
    oficiais.sort(key=lambda a:(-niveis.get(a["severidade"],0),-PRIORIDADE[a["tipo"]]))
    if rapido:
        oficiais=[a for a in oficiais if cap_sul.urgente(a,agora)]
    else:
        oficiais,_motivo_politica=_pol_oficiais(oficiais,agora)
        from alerta_amanha import completar
        oficiais=completar(oficiais,agora,cadastro)   # opcional: sem ele o alerta sai igual
    # Regra do titular (06/12/2026): só aviso oficial verificado vira vídeo.
    # Sinal de modelo fica no relatório, para quem monitora, e nunca é publicado.
    eventos=oficiais
    rel={"emitido_em":agora.isoformat(),"data":agora.date().isoformat(),"canal":"@previsaosc",
         "eventos":eventos,"sinais_modelos":previstos[:50],"publicar":bool(eventos),"publicacao_real":False,"avisos_oficiais":oficiais,
         "fontes":fontes,"municipios_cadastrados":len(cadastro),"municipios_modelos":n,
         "decisao":"alerta elegível" if eventos else "sem risco elegível" if all(x["status"]=="ok" for x in fontes.values()) else "inconclusivo: fonte indisponível ou parcial"}
    p=Path("output/plantao_sc/consulta.json");p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(rel,ensure_ascii=False,indent=2),encoding="utf-8")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"],"a") as f:f.write("publicar="+str(rel["publicar"]).lower()+"\n")
    print(json.dumps({k:v for k,v in rel.items() if k not in ("eventos","avisos_oficiais")},ensure_ascii=False))
    return rel

if __name__=="__main__":
    verificar()
