"""Piloto do relatório de ritmo: texto do relatório e garantia de não publicar."""
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('relatorio_ritmo', RAIZ / 'piloto_ritmo/relatorio.py')
rel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rel)

TRECHO = {'start': 2.0, 'end': 4.0, 'mean_area': 0.012}
RITMO = {'seconds': 20.0, 'quiet_runs': [TRECHO], 'inspect': [TRECHO], 'strongest': TRECHO}


def test_trecho_mostra_a_fala_certa():
    batidas = [{'tipo': 'gancho', 'legenda': 'Abertura', 'ini': 0, 'fim': 1.9},
               {'tipo': 'resumo', 'legenda': 'Quadro', 'ini': 2.1, 'fim': 5}]
    texto = rel.montar('x', RITMO, {'audio': {'true_peak_dbtp': -3.0}, 'errors': []}, batidas)
    assert 'resumo: Quadro' in texto and 'Abertura' not in texto
    assert 'somando 2,0 s (10,0% do vídeo)' in texto and 'nada a apontar' in texto


def test_pico_alto_gera_aviso():
    texto = rel.montar('x', RITMO, {'audio': {'true_peak_dbtp': 0.2}, 'errors': []}, [])
    assert 'ATENÇÃO' in texto


def test_workflow_do_piloto_nao_publica():
    wf = (RAIZ / '.github/workflows/piloto_ritmo.yml').read_text(encoding='utf-8')
    assert 'secrets.' not in wf and 'publish' not in wf and 'contents: write' not in wf
