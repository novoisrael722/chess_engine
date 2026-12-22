import asyncio
import io
import os
import random
import shutil
import time
from pathlib import Path
import discord
from discord import app_commands
from discord.ext import commands
import chess
import chess.engine
from PIL import Image, ImageDraw

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

# Armazena as partidas ativas por canal do Discord
partidas_ativas = {}
from PIL import Image, ImageDraw, ImageFont
from PIL import Image, ImageDraw, ImageFont
import io
import chess

def gerar_imagem_tabuleiro(board):
    """Desenha o tabuleiro com letras claras e legíveis para as peças."""
    tamanho_casa = 60
    tamanho_tabuleiro = tamanho_casa * 8
    
    img = Image.new("RGB", (tamanho_tabuleiro, tamanho_tabuleiro), "#f0d9b5")
    draw = ImageDraw.Draw(img)
    
    cor_clara = (240, 217, 181)
    cor_escura = (181, 136, 99)
    
    try:
        fonte = ImageFont.truetype("arial.ttf", 28)
    except IOError:
        fonte = ImageFont.load_default()
            
    for row in range(8):
        for col in range(8):
            x1 = col * tamanho_casa
            y1 = row * tamanho_casa
            x2 = x1 + tamanho_casa
            y2 = y1 + tamanho_casa
            
            cor = cor_clara if (row + col) % 2 == 0 else cor_escura
            draw.rectangle([x1, y1, x2, y2], fill=cor)
            
            square = chess.square(col, 7 - row)
            piece = board.piece_at(square)
            
            if piece:
                # Usando letras maiúsculas para Brancas e minúsculas para Pretas
                simbolo = piece.symbol() 
                
                # Cores contrastantes: Peças brancas com contorno/fundo visível ou cor forte
                if piece.color == chess.WHITE:
                    cor_texto = (255, 255, 255)  # Letra branca
                    cor_sombra = (0, 0, 0)      # Sombra preta para destacar
                else:
                    cor_texto = (10, 10, 10)    # Letra preta
                    cor_sombra = (255, 255, 255) # Sombra branca para destacar
                
                bbox = draw.textbbox((0, 0), simbolo, font=fonte)
                largura_texto = bbox[2] - bbox[0]
                altura_texto = bbox[3] - bbox[1]
                
                offset_x = x1 + (tamanho_casa - largura_texto) / 2 - bbox[0]
                offset_y = y1 + (tamanho_casa - altura_texto) / 2 - bbox[1]
                
                # Desenha uma leve sombra para dar efeito 3D e destacar bem na casa
                draw.text((offset_x + 1, offset_y + 1), simbolo, fill=cor_sombra, font=fonte)
                # Desenha a letra principal centralizada
                draw.text((offset_x, offset_y), simbolo, fill=cor_texto, font=fonte)

    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer

VALORES = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}
MATE = 100_000
TEMPO_MAXIMO = 10  # segundos por lance

# nível: (lances à frente, tamanho do erro proposital em centésimos de peão)
NIVEIS = {
    0: (1, 200),  # Iniciante
    1: (1, 100),  # Amador
    2: (2, 70),   # Acostumado
    3: (2, 30),   # Intermediário
    4: (3, 15),   # Profissional
    5: (3, 10),   # Mestre
    6: (4, 5),    # Grande Mestre
}
NIVEL_PERFEITO = 7  # joga com o Stockfish
PASTA_BOT = Path(__file__).parent
TEMPO_STOCKFISH = 2  # segundos por lance
AVISO_STOCKFISH = """**O nível Perfeita ainda não está disponível neste bot.**
Ele usa o Stockfish, um programa gratuito que precisa estar na máquina onde o bot roda.

**Se você hospeda o bot:**
1. Baixe o Stockfish em <https://stockfishchess.org/download/>
2. Extraia o arquivo na mesma pasta do `main.py`
3. Use `/iniciar_xadrez` de novo, sem precisar reiniciar o bot

**Se você só joga:** peça para quem hospeda o bot, ou escolha um nível de 0 a 6."""

def avaliar(board):
    """Material + centralização + avanço dos peões, do ponto de vista de quem joga."""
    # shortcut: ignora segurança do rei e estrutura de peões, melhorar se a engine precisar jogar mais forte
    score = 0
    for casa, peca in board.piece_map().items():
        coluna, linha = chess.square_file(casa), chess.square_rank(casa)
        valor = VALORES[peca.piece_type]
        if peca.piece_type != chess.KING:
            valor += 3 * (min(coluna, 7 - coluna) + min(linha, 7 - linha))
        if peca.piece_type == chess.PAWN:
            valor += 5 * (linha if peca.color == chess.WHITE else 7 - linha)
        score += valor if peca.color == board.turn else -valor
    return score

def valor_captura(board, lance):
    vitima = board.piece_type_at(lance.to_square)
    return VALORES.get(vitima, 0) * 10 - VALORES[board.piece_type_at(lance.from_square)] + VALORES.get(lance.promotion, 0) * 10

def buscar(board, profundidade, alfa, beta, prazo):
    """Minimax com poda alfa-beta; no fim da profundidade, segue só as capturas."""
    if time.monotonic() > prazo:
        raise TimeoutError
    lances = list(board.legal_moves)
    if not lances:
        # Mate mais rápido vale mais, com folga para o erro proposital não encobrir
        return -MATE - profundidade * 1000 if board.is_check() else 0
    if board.is_insufficient_material() or board.halfmove_clock >= 150 or board.is_repetition(2):
        return 0

    if profundidade <= 0:
        parado = avaliar(board)
        if parado >= beta:
            return parado
        alfa = max(alfa, parado)
        melhor = parado
        lances = [l for l in lances if board.is_capture(l) or l.promotion]
    else:
        melhor = -MATE * 2

    lances.sort(key=lambda l: valor_captura(board, l) if board.is_capture(l) or l.promotion else -MATE, reverse=True)
    for lance in lances:
        board.push(lance)
        score = -buscar(board, profundidade - 1, -beta, -alfa, prazo)
        board.pop()
        melhor = max(melhor, score)
        alfa = max(alfa, score)
        if alfa >= beta:
            break
    return melhor

def achar_stockfish():
    """Procura no STOCKFISH_PATH, no sistema e na pasta do bot (solto ou na pasta extraída)."""
    caminho = shutil.which(os.environ.get("STOCKFISH_PATH", "stockfish"))
    if caminho:
        return caminho
    for padrao in ("stockfish*", "stockfish*/**/stockfish*"):
        for arquivo in PASTA_BOT.glob(padrao):
            executavel = arquivo.suffix == ".exe" if os.name == "nt" else os.access(arquivo, os.X_OK)
            if arquivo.is_file() and executavel:
                return str(arquivo)
    return None

def lance_stockfish(board):
    with chess.engine.SimpleEngine.popen_uci(achar_stockfish() or "stockfish") as engine:
        return engine.play(board, chess.engine.Limit(time=TEMPO_STOCKFISH)).move

def escolher_lance(board, nivel):
    """Escolhe o lance pelo minimax; níveis baixos olham menos à frente e erram mais."""
    board = board.copy()
    lances = list(board.legal_moves)
    if not lances:
        return None
    if nivel == NIVEL_PERFEITO:
        try:
            return lance_stockfish(board)
        except (OSError, asyncio.TimeoutError, chess.engine.EngineError) as erro:
            print(f"Stockfish falhou, usando o nível 6 neste lance: {erro!r}")
            nivel = 6
    random.shuffle(lances)
    profundidade_maxima, erro = NIVEIS[nivel]
    ruido = {lance: random.gauss(0, erro) for lance in lances}
    prazo = time.monotonic() + TEMPO_MAXIMO

    escolhido = lances[0]
    for profundidade in range(1, profundidade_maxima + 1):
        melhor_lance, melhor = None, -MATE * 2
        try:
            for lance in lances:
                board.push(lance)
                score = -buscar(board, profundidade - 1, -MATE * 2, ruido[lance] - melhor, prazo) + ruido[lance]
                board.pop()
                if score > melhor:
                    melhor_lance, melhor = lance, score
        except TimeoutError:
            break  # fica com o melhor lance da profundidade anterior
        escolhido = melhor_lance
        # Começar pelo melhor lance deixa a próxima profundidade mais rápida
        lances.remove(escolhido)
        lances.insert(0, escolhido)
    return escolhido

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f'Bot online como {bot.user}')

@bot.tree.command(name="iniciar_xadrez", description="Inicia uma nova partida de xadrez contra a engine.")
@app_commands.choices(nivel=[
    app_commands.Choice(name="0 - Iniciante", value=0),
    app_commands.Choice(name="1 - Amador", value=1),
    app_commands.Choice(name="2 - Acostumado", value=2),
    app_commands.Choice(name="3 - Intermediário", value=3),
    app_commands.Choice(name="4 - Profissional", value=4),
    app_commands.Choice(name="5 - Mestre", value=5),
    app_commands.Choice(name="6 - Grande Mestre", value=6),
    app_commands.Choice(name="7 - Perfeita", value=NIVEL_PERFEITO),
])
async def iniciar_xadrez(interaction: discord.Interaction, nivel: int):
    if nivel == NIVEL_PERFEITO and not achar_stockfish():
        await interaction.response.send_message(AVISO_STOCKFISH, ephemeral=True)
        return

    board = chess.Board()
    partidas_ativas[interaction.channel_id] = {"board": board, "nivel": nivel}
    
    img_buffer = gerar_imagem_tabuleiro(board)
    file = discord.File(fp=img_buffer, filename="tabuleiro.png")
    
    await interaction.response.send_message(
        f"Partida iniciada no nível **{nivel}**! Sua vez de jogar com as Brancas.",
        file=file
    )

@bot.tree.command(name="jogar", description="Realiza um lance no formato UCI (ex: e2e4, g1f3).")
async def jogar(interaction: discord.Interaction, lance: str):
    channel_id = interaction.channel_id
    if channel_id not in partidas_ativas:
        await interaction.response.send_message("Não há partida ativa neste canal. Use `/iniciar_xadrez` primeiro!", ephemeral=True)
        return

    partida = partidas_ativas[channel_id]
    board = partida["board"]
    nivel = partida["nivel"]

    if partida.get("pensando"):
        await interaction.response.send_message("Calma, a engine ainda está pensando!", ephemeral=True)
        return

    try:
        user_move = chess.Move.from_uci(lance)
        if user_move not in board.legal_moves:
            await interaction.response.send_message("Lance ilegal ou inválido para esta posição!", ephemeral=True)
            return
    except ValueError:
        await interaction.response.send_message("Formato de lance incorreto. Utilize o padrão UCI (ex: `e2e4`).", ephemeral=True)
        return

    partida["pensando"] = True
    try:
        # O Discord só espera 3 segundos; o defer avisa que a resposta vem depois
        await interaction.response.defer()
        board.push(user_move)
        texto = f"Você jogou `{lance}`."
        if not board.is_game_over():
            lance_engine = await asyncio.to_thread(escolher_lance, board, nivel)
            board.push(lance_engine)
            texto += f" A engine respondeu com `{lance_engine}`."
    finally:
        partida["pensando"] = False

    if board.is_game_over():
        texto += f"\nFim de jogo! O resultado foi: {board.result()}"
        # Outra partida pode ter começado no canal enquanto a engine pensava
        if partidas_ativas.get(channel_id) is partida:
            del partidas_ativas[channel_id]

    file = discord.File(fp=gerar_imagem_tabuleiro(board), filename="tabuleiro.png")
    await interaction.followup.send(texto, file=file)

if __name__ == "__main__":
    bot.run(os.environ["DISCORD_TOKEN"])
