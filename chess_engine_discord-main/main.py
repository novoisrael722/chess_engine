import io
import discord
from discord import app_commands
from discord.ext import commands
import chess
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
def escolher_lance_por_probabilidade(board, nivel):
    """Lógica de probabilidade frequentista baseada no nível (0 a 6)."""
    import random
    lances_legais = list(board.legal_moves)
    if not lances_legais:
        return None

    fator_aleatorio = {
        0: 2.5,  # Iniciante
        1: 1.8,  # Amador
        2: 1.2,  # Acostumado
        3: 0.7,  # Intermediário
        4: 0.3,  # Profissional
        5: 0.2,  # Mestre
        6: 0.1,  # Grande Mestre
    }.get(nivel, 1.0)

    lances_pontuados = []
    for lance in lances_legais:
        board.push(lance)
        valores = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 20000}
        score = sum(valores.get(p.piece_type, 0) if p.color == board.turn else -valores.get(p.piece_type, 0) for p in board.piece_map().values())
        board.pop()
        
        ruido = random.gauss(0, fator_aleatorio * 50)
        lances_pontuados.append((lance, score + ruido))

    lances_pontuados.sort(key=lambda x: x[1], reverse=True)
    
    if nivel <= 1 and len(lances_pontuados) > 3:
        indice = random.choices([0, 1, 2, min(3, len(lances_pontuados)-1)], weights=[50, 30, 15, 5])[0]
        return lances_pontuados[indice][0]
    
    return lances_pontuados[0][0]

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
])
async def iniciar_xadrez(interaction: discord.Interaction, nivel: int):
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

    try:
        user_move = chess.Move.from_uci(lance)
        if user_move in board.legal_moves:
            board.push(user_move)
        else:
            await interaction.response.send_message("Lance ilegal ou inválido para esta posição!", ephemeral=True)
            return
    except ValueError:
        await interaction.response.send_message("Formato de lance incorreto. Utilize o padrão UCI (ex: `e2e4`).", ephemeral=True)
        return

    if board.is_game_over():
        img_buffer = gerar_imagem_tabuleiro(board)
        file = discord.File(fp=img_buffer, filename="tabuleiro.png")
        await interaction.response.send_message(f"Fim de jogo! Resultado: {board.result()}", file=file)
        del partidas_ativas[channel_id]
        return

    lance_engine = escolher_lance_por_probabilidade(board, nivel)
    if lance_engine:
        board.push(lance_engine)

    img_buffer = gerar_imagem_tabuleiro(board)
    file = discord.File(fp=img_buffer, filename="tabuleiro.png")
    
    texto = f"Você jogou `{lance}`. A engine respondeu com `{lance_engine}`."
    if board.is_game_over():
        texto += f"\nFim de jogo! O resultado foi: {board.result()}"
        del partidas_ativas[channel_id]

    await interaction.response.send_message(texto, file=file)
bot.run("INSIRA O SEU TOKEN")
