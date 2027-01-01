"""SC em Tempo Real: nowcasting estadual independente do feed CAP.
Mapeia apenas nível laranja/vermelho explícito ou risco explicitamente alto/muito alto.
Observação, atenção, nível sem equivalência e áreas não resolvidas são revisão, não vídeo.
"""
import datetime as dt
import re
import hashlib
from html.parser import HTMLParser
from urllib.parse import urljoin,urlparse
from concurrent.futures import ThreadPoolExecutor
import requests
from cap_sul import norm
LISTA="https://defesacivil.sc.gov.br/categoria/alerta/"
HOSTS={"defesacivil.sc.gov.br","www.defesacivil.sc.gov.br"}

class Pagina(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.text=[];self.links=[];self.skip=0
    def handle_starttag(self,t,a):
        if t in ("script","style"):self.skip+=1
        if t=="a":self.links.append(dict(a).get("href",""))
    def handle_endtag(self,t):
        if t in ("script","style") and self.skip:self.skip-=1
    def handle_data(self,d):
        if not self.skip and d.strip():self.text.append(d.strip())

def permitido(u):
    q=urlparse(u);return q.scheme=="https" and q.hostname in HOSTS and not q.query and not q.fragment

def baixar(u):
    if not permitido(u):raise ValueError("Portal não oficial")
    r=requests.get(u,timeout=(8,15),headers={"User-Agent":"PrevisaoSC/2.0"})
    r.raise_for_status()
    if not permitido(r.url) or len(r.content)>3_000_000:raise ValueError("Resposta inválida")
    return r.content

def pagina(raw):
    p=Pagina();p.feed(raw.decode("utf-8","replace"));return p

def analisar(raw,url,agora,cadastro):
    if not permitido(url):return None,"Origem não autorizada"
    texto=norm(" ".join(pagina(raw).text))
    # Texto do próprio boletim, não os cards de notícias.
    m=re.search(r"\b(observacao|atencao|alerta(?:\s+(?:laranja|vermelho))?|emergencia)\s*[-–—]\s*(\d{1,2})/(\d{1,2})\s+(\d{1,2}):(\d{2})\s*[-–—]\s*(.{1,1100}?)(?:ocorrencias ligue|em caso de emergencia|a secretaria)",texto)
    if not m:return None,"Boletim sem horário ou texto estruturado"
    classe,dd,mm,hh,mi,corpo=m.groups()
    sent=None
    for y in (agora.year,agora.year-1):
        try:
            x=dt.datetime(y,int(mm),int(dd),int(hh),int(mi),tzinfo=agora.tzinfo)
            if agora-dt.timedelta(hours=8)<=x<=agora+dt.timedelta(minutes=5):sent=x;break
        except ValueError:pass
    if sent is None:return None,"Fora da janela"
    dur=re.search(r"\b(?:na|nas)\s+proxima[s]?\s*(\d+)?\s*hora[s]?\b",corpo)
    if not dur:return None,"Duração não verificável"
    fim=sent+dt.timedelta(hours=int(dur[1] or 1))
    if fim<=agora:return None,"Fora da janela"
    if not 0<(fim-sent).total_seconds()<=6*3600:return None,"Duração ambígua"
    sev="Extreme" if classe=="alerta vermelho" or re.search(r"\brisco muito alto\b",corpo) else "Severe" if classe=="alerta laranja" or re.search(r"\brisco alto\b",corpo) else None
    if not sev:return None,"Nível sem equivalência CAP: "+classe
    loc=re.search(r"(?:municipios? de|municipios? d[oa]s?)\s+(.+?)\s+(?:na|nas)\s+proxima",corpo)
    if not loc:return None,"Área regional não resolvida"
    nomes={norm(x[0]):k for k,x in cadastro.items()}
    codigos=[]
    # Somente enumeração explícita, sem inferir municípios por nome parcial.
    for nome in re.split(r",\s*|\s+e\s+",loc[1]):
        if nome.strip() in nomes:codigos.append(nomes[nome.strip()])
        else:return None,"Município não identificado: "+nome[:80]
    if not codigos:return None,"Área não resolvida"
    evento=corpo[:loc.start()].strip(" ,.-")
    if not evento:return None,"Evento não identificado"
    ident="dcsc:"+hashlib.sha256((url+"|"+sent.isoformat()).encode()).hexdigest()[:24]
    return dict(id=ident,evento=evento,severidade=sev,inicio=sent.isoformat(),fim=fim.isoformat(),emitido_em=sent.isoformat(),
                codigos=codigos,cidades=[cadastro[c][0] for c in codigos],fonte="Defesa Civil SC",descricao="",instrucoes="",url=url),"ok"

def consultar(agora,cadastro,fetch=baixar):
    p=pagina(fetch(LISTA))
    urls=[]
    for href in p.links:
        u=urljoin(LISTA,href)
        if permitido(u) and re.search(r"temporal|temporais|granizo|vento|alagamento|enxurrada|tornado|chuva|inundacao",urlparse(u).path):urls.append(u)
    urls=list(dict.fromkeys(urls))[:10]
    if not urls:raise ValueError("Portal sem links de alerta reconhecíveis")
    def um(u):
        try:return analisar(fetch(u),u,agora,cadastro)
        except Exception as e:return None,str(e)[:100]
    avisos=[];pend=[]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for u,(a,m) in zip(urls,pool.map(um,urls)):
            if a:avisos.append(a)
            elif m!="Fora da janela":pend.append({"url":u,"motivo":m})
    return avisos,pend
