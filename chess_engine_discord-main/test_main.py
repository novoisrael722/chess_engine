"""Rode com: python test_main.py"""
import asyncio
import os
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import chess
import main


def test_engine():
    casos = [
        ("captura a dama de graça", "4k3/8/2p5/3Q4/8/8/8/4K3 b - - 0 1", ["c6d5"]),
        ("promove com mate", "8/8/8/8/8/k7/7p/K7 b - - 0 1", ["h2h1q", "h2h1r"]),
        ("dá mate em 1", "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1", ["a1a8"]),
    ]
    for nome, fen, esperados in casos:
        for nivel in (5, 6):
            assert main.escolher_lance(chess.Board(fen), nivel).uci() in esperados, (nome, nivel)
    # Peão protegido: Dxd5 perderia a dama
    board = chess.Board("4k3/8/4p3/3p4/8/8/8/3QK3 w - - 0 1")
    assert main.escolher_lance(board, 5).uci() != "d1d5"
    # Entre 50 e 75 lances sem captura o jogo continua: não pode entregar a dama
    board = chess.Board("3rk3/8/8/8/8/8/8/Q3K3 w - - 120 90")
    for _ in range(20):
        depois = board.copy()
        depois.push(main.escolher_lance(board, 5))
        dama = depois.pieces(chess.QUEEN, chess.WHITE).pop()
        assert not any(l.to_square == dama for l in depois.legal_moves)


def test_nivel_perfeito():
    board = chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    # Se o Stockfish falhar no meio da partida, o nível 6 assume
    with patch("main.achar_stockfish", return_value="nao-existe"):
        assert main.escolher_lance(board, 7).uci() == "a1a8"
    if main.achar_stockfish():
        assert main.lance_stockfish(board).uci() == "a1a8"
    else:
        print("Stockfish não instalado: teste com ele pulado")


def test_achar_stockfish():
    nome = "stockfish-teste.exe" if os.name == "nt" else "stockfish-teste"
    with tempfile.TemporaryDirectory() as pasta, patch("main.PASTA_BOT", Path(pasta)), \
            patch.dict(os.environ, {"STOCKFISH_PATH": "nao-existe"}):
        extraida = Path(pasta, "stockfish-windows", "stockfish")
        extraida.mkdir(parents=True)
        (extraida / "stockfish.md").touch(mode=0o644)
        assert main.achar_stockfish() is None
        (extraida / nome).touch(mode=0o755)
        assert main.achar_stockfish() == str(extraida / nome)


def nova_interacao():
    return SimpleNamespace(
        channel_id=1,
        response=SimpleNamespace(send_message=AsyncMock(), defer=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )


async def test_comandos():
    # Sem o Stockfish, o nível Perfeita avisa e não cria partida
    i = nova_interacao()
    with patch("main.achar_stockfish", return_value=None):
        await main.iniciar_xadrez.callback(i, 7)
    i.response.send_message.assert_awaited_once_with(main.AVISO_STOCKFISH, ephemeral=True)
    assert len(main.AVISO_STOCKFISH) <= 2000  # limite do Discord
    assert not main.partidas_ativas

    await main.iniciar_xadrez.callback(nova_interacao(), 2)
    board = main.partidas_ativas[1]["board"]

    for invalido in ("e2e5", "abc"):
        i = nova_interacao()
        await main.jogar.callback(i, invalido)
        i.response.send_message.assert_awaited_once()
        assert not board.move_stack

    # Dois lances ao mesmo tempo: só o primeiro vale
    def engine_lenta(board, nivel, original=main.escolher_lance):
        time.sleep(0.2)
        return original(board, nivel)

    a, b = nova_interacao(), nova_interacao()
    with patch("main.escolher_lance", engine_lenta):
        await asyncio.gather(main.jogar.callback(a, "e2e4"), main.jogar.callback(b, "d2d4"))
    a.followup.send.assert_awaited_once()
    b.response.send_message.assert_awaited_once()
    assert len(board.move_stack) == 2

    # Mate do jogador encerra a partida
    main.partidas_ativas[1]["board"] = chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    i = nova_interacao()
    await main.jogar.callback(i, "a1a8")
    assert "1-0" in i.followup.send.await_args.args[0]
    assert 1 not in main.partidas_ativas


if __name__ == "__main__":
    test_engine()
    test_nivel_perfeito()
    test_achar_stockfish()
    asyncio.run(test_comandos())
    print("ok")
