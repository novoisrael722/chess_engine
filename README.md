# Chess Engine para Discord

Bot de Discord para jogar xadrez contra o computador. Você joga de brancas, e o bot responde a cada lance com a imagem do tabuleiro.

## Instalação

Você precisa do Python 3.9 ou mais novo.

```
pip install discord.py chess pillow
```

## Configuração

1. Crie um aplicativo no [portal de desenvolvedores do Discord](https://discord.com/developers/applications) e copie o token do bot.
2. Convide o bot para o seu servidor com os escopos `bot` e `applications.commands`.
3. Defina o token na variável de ambiente `DISCORD_TOKEN`. Nunca coloque o token no código.

No PowerShell:

```powershell
$env:DISCORD_TOKEN = "seu-token"
```

No Linux ou macOS:

```bash
export DISCORD_TOKEN="seu-token"
```

## Como rodar

```
cd chess_engine_discord-main
python main.py
```

Quando aparecer `Bot online como ...`, os comandos estão prontos.

## Comandos

| Comando | O que faz |
|---|---|
| `/iniciar_xadrez nivel` | Começa uma partida no canal e substitui a que estiver em andamento |
| `/jogar lance` | Faz um lance no formato UCI |

No formato UCI, você escreve a casa de origem e a de destino:

- Lance comum: `e2e4`
- Roque: `e1g1` (o lance do rei)
- Promoção: `e7e8q` (`q` dama, `r` torre, `b` bispo, `n` cavalo)

Na imagem, as peças são as letras do inglês: `K` rei, `Q` dama, `R` torre, `B` bispo, `N` cavalo e `P` peão. Maiúsculas são as brancas, minúsculas são as pretas.

## Níveis

| Nível | Nome | Lances à frente | Erro proposital |
|---|---|---|---|
| 0 | Iniciante | 1 | 200 |
| 1 | Amador | 1 | 100 |
| 2 | Acostumado | 2 | 70 |
| 3 | Intermediário | 2 | 30 |
| 4 | Profissional | 3 | 15 |
| 5 | Mestre | 3 | 10 |
| 6 | Grande Mestre | 4 | 5 |
| 7 | Perfeita | Stockfish | nenhum |

"Lances à frente" conta os lances dos dois lados. O erro é um valor aleatório somado à nota de cada lance, em centésimos de peão: quanto maior, mais a engine erra. Os nomes são só uma referência e não equivalem a títulos reais.

### Nível Perfeita

Este nível usa o [Stockfish](https://stockfishchess.org/download/), uma das engines mais fortes do mundo, com 2 segundos por lance. Na prática ele vence qualquer pessoa, mas uma partida jogada sem erros ainda pode empatar.

Para ativar, na máquina onde o bot roda:

1. [Baixe o Stockfish](https://stockfishchess.org/download/).
2. Extraia o arquivo na mesma pasta do `main.py`. O bot encontra o programa sozinho, sem reiniciar.

Também funciona se o Stockfish já estiver instalado no sistema, ou com o caminho do executável na variável de ambiente `STOCKFISH_PATH`. Sem ele, o bot mostra um aviso com esses passos, e os níveis de 0 a 6 continuam funcionando.

## Como a engine funciona

Nos níveis de 0 a 6, a engine usa minimax com poda alfa-beta. No fim da busca, ela continua analisando só capturas e promoções, para não parar no meio de uma troca. A nota da posição considera o material, a centralização das peças e o avanço dos peões.

Cada lance leva no máximo cerca de 10 segundos. Para mudar isso, altere `TEMPO_MAXIMO` no `main.py`. Os níveis ficam em `NIVEIS`.

## Testes

```
cd chess_engine_discord-main
python test_main.py
```

Os testes não precisam de token. Se tudo passar, aparece `ok`.

## Limitações

- Há uma partida por canal, e qualquer pessoa do canal pode jogar nela.
- As partidas ficam na memória e se perdem quando o bot reinicia.
- Não há comando para desistir nem para jogar de pretas.
