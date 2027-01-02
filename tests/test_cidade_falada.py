"""Quadro: a cidade acende na hora em que é falada; volume final em -14 LUFS."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip('numpy')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'hyperframes'))

from compor import cena_quadro, horarios_das_cidades  # noqa: E402
import gerar_hf as HF  # noqa: E402

FALA = 'Máximas: São José, 28 graus; Ponte Alta do Norte, 24; Ponte Alta, 29.'


def _palavras():
    return [dict(w, b=1) for w in HF.tempos_das_palavras(FALA, 10.0, 18.0)]


def test_nome_completo_na_ordem_da_fala():
    cidades = [dict(nome=n) for n in ('Ponte Alta', 'São Joaquim', 'São José', 'Ponte Alta do Norte')]
    alta, joaquim, jose, norte = horarios_das_cidades(cidades, _palavras(), {1}, 18.0)
    assert joaquim is None                       # não falada: não acende
    assert 10 <= jose[0] < norte[0] < alta[0]
    assert jose[1] == norte[0] and norte[1] == alta[0] and alta[1] == 18.0


def _html(primeira):
    cidades = [dict(nome='São José', min=18, max=28), dict(nome='Lages', min=9, max=20)]
    quadro = dict(id='q', tipo='quadro', ini=10, batidas=[1])
    cenas = [quadro] if primeira else [dict(id='a', tipo='abertura', ini=0, batidas=[0]), quadro]
    bat = [dict(dados={}, ini=0, fim=9), dict(dados=dict(cidades=cidades), ini=10, fim=18)]
    return cena_quadro(dict(ceu='sol', dur=20, cenas=cenas, palavras=_palavras()), quadro, bat)


def test_so_a_cidade_falada_espera_a_fala():
    html = _html(False)
    assert html.count('data-ini=') == 1 and html.count('data-espera=') == 1


def test_quadro_na_capa_mostra_os_numeros_desde_o_inicio():
    assert 'data-espera' not in _html(True)


@pytest.mark.skipif(not shutil.which('ffmpeg'), reason='sem ffmpeg')
def test_volume_chega_ao_alvo(tmp_path):
    wav = tmp_path / 'a.wav'
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=f=400:d=6,volume=2dB', wav], check=True)
    filtro = HF.filtro_volume(wav)
    assert abs(HF.medir_som(wav, filtro) - HF.ALVO_LUFS) < 0.5


def test_erro_na_medicao_nao_derruba_o_video(tmp_path):
    assert HF.filtro_volume(tmp_path / 'nao_existe.wav') == ''
