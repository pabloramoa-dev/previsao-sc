from src.previsao.editorial.boletim_util import fala_quadro, batidas_util


def test_comenta_todas_na_ordem_e_destaques_sem_mudar_dados():
    rows = [dict(nome='Florianópolis', max=28, chuva_mm=8),
            dict(nome='Chapecó', max=34, chuva_mm=1), dict(nome='Lages', max=24)]
    text = fala_quadro(rows)
    assert text.index('Florianópolis') < text.index('Chapecó') < text.index('Lages')
    for c in rows:
        assert f"máxima prevista é de {c['max']} graus" in text
    assert '10 graus acima de Lages' in text
    assert '8 milímetros de chuva' in text
    assert rows[0]['max'] == 28


def test_nao_inventa_chuva_com_dados_ausentes_ou_invalidos():
    text = fala_quadro([dict(nome='Lages', max=20, chuva_mm=float('nan')),
                        dict(nome='Chapecó', max=21, chuva_mm=None)])
    assert 'chuva' not in text
    assert 'acima' not in text
    assert 'calor' not in text
    assert 'nan' not in text


def test_chuva_zero_nao_vira_garantia_de_tempo_seco():
    assert 'chuva' not in fala_quadro([dict(nome='Lages', max=22, chuva_mm=0)])


def test_roteiro_compartilhado_mantem_quadro_com_fala_completa(snapshot):
    from src.previsao.editorial.boletim_util import gerar
    for formato in ('antes_de_sair', 'amanha_no_estado'):
        beats = gerar(snapshot, formato)
        quadro = next(b for b in beats if b['tipo'] == 'resumo')
        assert quadro['fala'] == fala_quadro(quadro['dados']['cidades'])
        assert quadro['legenda'] == quadro['fala']
        assert 'máxima prevista' in quadro['fala']
