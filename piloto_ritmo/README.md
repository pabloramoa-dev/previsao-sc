# Piloto: relatório de ritmo e som do Reel

Gera o Reel com a previsão real de SC e mede o MP4 pronto. **Nunca publica** e
não barra nada: só escreve um relatório.

- `cinetic/tempo.py` acha os trechos em que quase nada muda na tela.
- `cinetic/review.py` mede quadros, sincronismo de duração e pico do som.
- `relatorio.py` junta tudo em português e mostra a fala de cada trecho.

Uso em um vídeo já pronto:

    python piloto_ritmo/relatorio.py output/REEL.mp4 --pacote hyperframes/build/pacote.json --out output/ritmo

`--out` precisa ser uma pasta nova. Precisa de FFmpeg e NumPy.

Pouco movimento não é defeito por si só: um quadro parado pode ser tempo de
leitura. O relatório diz onde olhar, não dá nota.

## Origem

Os arquivos em `cinetic/` são cópias sem alteração de
https://github.com/Leonxlnx/cinetic (versão 3.1, commit 07e41b2), licença MIT
em `cinetic/LICENSE.txt`.
