"""Semáforo Inteligente - painel de demonstração (TCC).

Abre a Câmera (main.py, visão com YOLO) ou a Simulação SUMO (python -m simulacao.demo)
a partir de uma janela só. Usa apenas a biblioteca padrão (tkinter).

    python app.py
"""

import importlib.util
import os
import queue
import shutil
import subprocess
import sys
import threading
from pathlib import Path

RAIZ = Path(__file__).resolve().parent

VIDEO_EXEMPLO = "samples/semaforo.mp4"
MODELO_PADRAO = "yolov8s.pt"

FONTES_CAMERA = ("video", "webcam")
CENARIOS_SUMO = ("desbalanceado", "pico", "medio", "madrugada")
CONTROLES_SUMO = ("atuado", "fixo")

CENARIO_PADRAO = "desbalanceado"
CONTROLE_PADRAO = "atuado"


# ---------------------------------------------------------------------------
# Funções puras / testáveis (não abrem janela)
# ---------------------------------------------------------------------------

def python_para_filhos(executavel=None):
    """Devolve o Python que deve rodar os programas filhos.

    Se o app foi aberto com pythonw.exe (sem console), troca pelo python.exe
    da mesma pasta para conseguir ler a saída do processo.
    """
    exe = executavel or sys.executable or "python"
    pasta, nome = os.path.split(exe)
    if nome.lower() == "pythonw.exe":
        irmao = os.path.join(pasta, "python.exe")
        if not pasta or os.path.exists(irmao):
            return irmao
    return exe


def _texto_fonte(fonte):
    fonte = (fonte or "video").strip().lower()
    if fonte in ("webcam", "camera", "cam"):
        return "webcam"
    if fonte in ("video", "demo", "exemplo"):
        return "video"
    raise ValueError(f"Fonte de câmera desconhecida: {fonte}")


def comando_camera(fonte="video", python=None):
    """Mesmos argumentos que o antigo iniciar-camera.bat usava."""
    py = python or python_para_filhos()
    if _texto_fonte(fonte) == "webcam":
        return [py, "main.py", "--mode", "camera"]
    return [py, "main.py", "--mode", "demo", "--resize", "640"]


def comando_sumo(cenario=CENARIO_PADRAO, controle=CONTROLE_PADRAO, python=None):
    """Mesmos argumentos que o antigo iniciar-sumo.bat usava."""
    cenario = (cenario or CENARIO_PADRAO).strip().lower()
    controle = (controle or CONTROLE_PADRAO).strip().lower()
    if cenario not in CENARIOS_SUMO:
        raise ValueError(f"Cenário desconhecido: {cenario}")
    if controle not in CONTROLES_SUMO:
        raise ValueError(f"Controle desconhecido: {controle}")
    py = python or python_para_filhos()
    return [py, "-m", "simulacao.demo", "--cenario", cenario, "--controle", controle]


def comando_instalacao(pacotes, python=None):
    py = python or python_para_filhos()
    if " " in py:
        py = f'"{py}"'
    if isinstance(pacotes, str):
        pacotes = [pacotes]
    return f"{py} -m pip install " + " ".join(pacotes)


def _modulo_disponivel(nome):
    try:
        return importlib.util.find_spec(nome) is not None
    except (ImportError, ValueError):
        return False


def _sumo_gui_disponivel(ambiente=None):
    ambiente = os.environ if ambiente is None else ambiente
    if shutil.which("sumo-gui"):
        return True
    sumo_home = ambiente.get("SUMO_HOME")
    if sumo_home:
        binario = Path(sumo_home) / "bin"
        for nome in ("sumo-gui", "sumo-gui.exe"):
            if (binario / nome).exists():
                return True
    try:
        import sumo  # pacote eclipse-sumo (traz o sumo-gui dentro do pacote)
    except Exception:
        return False
    pasta = Path(sumo.__file__).resolve().parent / "bin"
    return any((pasta / n).exists() for n in ("sumo-gui", "sumo-gui.exe"))


def verificar_camera(raiz=RAIZ, fonte="video", modulos=_modulo_disponivel):
    """Lista de problemas (texto amigável). Lista vazia = tudo certo."""
    raiz = Path(raiz)
    problemas = []
    if not (raiz / "main.py").exists():
        problemas.append("Não achei o main.py na pasta do projeto.")
    faltando = [m for m, pacote in (("cv2", "opencv-python"), ("numpy", "numpy")) if not modulos(m)]
    if faltando:
        problemas.append(
            "Faltam bibliotecas do projeto. Na pasta do projeto, rode:\n  "
            + comando_instalacao("-r requirements.txt")
        )
    if not modulos("ultralytics"):
        problemas.append(
            "Falta a biblioteca ultralytics (o YOLO). Na pasta do projeto, rode:\n  "
            + comando_instalacao("ultralytics")
        )
    if not (raiz / MODELO_PADRAO).exists():
        problemas.append(f"Não achei o arquivo {MODELO_PADRAO} na pasta do projeto.")
    if _texto_fonte(fonte) == "video" and not (raiz / VIDEO_EXEMPLO).exists():
        problemas.append(f"Não achei o vídeo de exemplo {VIDEO_EXEMPLO}.")
    return problemas


def verificar_sumo(raiz=RAIZ, modulos=_modulo_disponivel, sumo_gui=_sumo_gui_disponivel):
    raiz = Path(raiz)
    problemas = []
    if not (raiz / "simulacao" / "demo.py").exists():
        problemas.append("Não achei a pasta simulacao na pasta do projeto.")
    if not modulos("numpy") or not modulos("matplotlib"):
        problemas.append(
            "Faltam bibliotecas do projeto. Na pasta do projeto, rode:\n  "
            + comando_instalacao("-r requirements.txt")
        )
    if not modulos("traci") and not modulos("sumo") and not os.environ.get("SUMO_HOME"):
        problemas.append(
            "Não encontrei o SUMO (traci). Na pasta do projeto, rode:\n  "
            + comando_instalacao("eclipse-sumo")
            + "\nOu instale o SUMO oficial em https://eclipse.dev/sumo/ e defina a variável SUMO_HOME."
        )
    elif not sumo_gui():
        problemas.append(
            "Não encontrei o sumo-gui. Na pasta do projeto, rode:\n  "
            + comando_instalacao("eclipse-sumo")
            + "\nOu instale o SUMO oficial em https://eclipse.dev/sumo/ e defina a variável SUMO_HOME."
        )
    return problemas


def mensagem_fim(nome, codigo, saida=""):
    """Mensagem amigável quando um processo termina."""
    if codigo == 0:
        return f"{nome} encerrada." if nome == "Câmera" else f"{nome} encerrado."
    texto = (saida or "").lower()
    dicas = []
    if "ultralytics" in texto and ("modulenotfounderror" in texto or "no module" in texto):
        dicas.append("Falta a biblioteca ultralytics (o YOLO). Rode:\n  " + comando_instalacao("ultralytics"))
    if "no module named 'cv2'" in texto:
        dicas.append("Falta o OpenCV (cv2). Rode:\n  " + comando_instalacao("-r requirements.txt"))
    if "no module named 'traci'" in texto or "no module named 'sumo'" in texto:
        dicas.append("Não encontrei o SUMO (traci). Rode:\n  " + comando_instalacao("eclipse-sumo"))
    if "sumo-gui" in texto and ("not found" in texto or "não" in texto or "nao" in texto or "filenotfound" in texto):
        dicas.append("Não encontrei o sumo-gui. Rode:\n  " + comando_instalacao("eclipse-sumo"))
    msg = f"{nome} encerrou com erro (código {codigo})."
    if dicas:
        msg += "\n" + "\n".join(dicas)
    else:
        msg += " Veja os detalhes no painel abaixo."
    return msg


# ---------------------------------------------------------------------------
# Interface
# ---------------------------------------------------------------------------

COR = {
    "fundo": "#0f172a",
    "card": "#1e293b",
    "card_hover": "#263449",
    "borda": "#334155",
    "texto": "#f8fafc",
    "suave": "#94a3b8",
    "verde": "#22c55e",
    "verde_hover": "#16a34a",
    "ambar": "#f59e0b",
    "vermelho": "#ef4444",
    "azul": "#38bdf8",
    "log": "#0b1220",
    "selecionado": "#172a3f",
}

FONTE = "Segoe UI"


def fonte_log(janela):
    """Fonte monoespaçada do painel de log (Consolas no Windows)."""
    import tkinter.font as tkfont

    disponiveis = set(tkfont.families(janela))
    for nome in ("Consolas", "Cascadia Mono", "DejaVu Sans Mono", "Liberation Mono", "Courier New"):
        if nome in disponiveis:
            return nome
    return "TkFixedFont"


class Opcao:
    """Linha clicável que funciona como botão de opção (radio)."""

    def __init__(self, pai, grupo, valor, titulo, descricao="", cor=None):
        import tkinter as tk

        self.grupo = grupo
        self.valor = valor
        self.cor = cor or COR["verde"]
        self.frame = tk.Frame(pai, bg=COR["card"], highlightthickness=1,
                              highlightbackground=COR["borda"], cursor="hand2")
        self.marca = tk.Canvas(self.frame, width=18, height=18, bg=COR["card"],
                               highlightthickness=0, cursor="hand2")
        self.marca.pack(side="left", padx=(12, 10), pady=8)
        textos = tk.Frame(self.frame, bg=COR["card"], cursor="hand2")
        textos.pack(side="left", fill="x", expand=True, pady=6)
        self.titulo = tk.Label(textos, text=titulo, bg=COR["card"], fg=COR["texto"],
                               font=(FONTE, 10), anchor="w", cursor="hand2")
        self.titulo.pack(fill="x")
        self.descricao = None
        if descricao:
            self.descricao = tk.Label(textos, text=descricao, bg=COR["card"], fg=COR["suave"],
                                      font=(FONTE, 9), anchor="w", cursor="hand2")
            self.descricao.pack(fill="x")
        self.widgets = [self.frame, self.marca, textos, self.titulo]
        if self.descricao:
            self.widgets.append(self.descricao)
        for w in self.widgets:
            w.bind("<Button-1>", lambda e: self.grupo.escolher(self.valor))
        grupo.opcoes.append(self)

    def desenhar(self, selecionado):
        fundo = COR["selecionado"] if selecionado else COR["card"]
        borda = self.cor if selecionado else COR["borda"]
        self.frame.configure(bg=fundo, highlightbackground=borda)
        for w in self.widgets[1:]:
            if w is not self.marca:
                w.configure(bg=fundo)
        self.marca.configure(bg=fundo)
        self.marca.delete("all")
        self.marca.create_oval(2, 2, 16, 16, outline=self.cor if selecionado else COR["suave"], width=2)
        if selecionado:
            self.marca.create_oval(6, 6, 12, 12, fill=self.cor, outline=self.cor)


class Grupo:
    def __init__(self, valor):
        self.valor = valor
        self.opcoes = []

    def escolher(self, valor):
        self.valor = valor
        for o in self.opcoes:
            o.desenhar(o.valor == valor)

    def atualizar(self):
        self.escolher(self.valor)


class App:
    def __init__(self, raiz_tk):
        import tkinter as tk

        self.tk = tk
        self.janela = raiz_tk
        self.processo = None
        self.nome_processo = None
        self.fila = queue.Queue()
        self.saida_atual = []
        self.encerrado_pelo_usuario = False

        j = raiz_tk
        j.title("Semáforo Inteligente")
        j.configure(bg=COR["fundo"])
        j.minsize(900, 740)
        largura, altura = 980, 780
        x = max(0, (j.winfo_screenwidth() - largura) // 2)
        y = max(0, (j.winfo_screenheight() - altura) // 2 - 20)
        j.geometry(f"{largura}x{altura}+{x}+{y}")

        # Faixa colorida no topo (semáforo)
        faixa = tk.Frame(j, bg=COR["fundo"], height=4)
        faixa.pack(fill="x")
        for cor in (COR["vermelho"], COR["ambar"], COR["verde"]):
            tk.Frame(faixa, bg=cor, height=4).pack(side="left", fill="x", expand=True)

        corpo = tk.Frame(j, bg=COR["fundo"])
        corpo.pack(fill="both", expand=True, padx=28, pady=(20, 20))

        # Cabeçalho
        cab = tk.Frame(corpo, bg=COR["fundo"])
        cab.pack(fill="x", pady=(0, 18))
        icone = tk.Canvas(cab, width=34, height=58, bg=COR["fundo"], highlightthickness=0)
        icone.pack(side="left", padx=(0, 14))
        icone.create_rectangle(3, 1, 31, 57, fill="#020617", outline=COR["borda"], width=1)
        for i, cor in enumerate((COR["vermelho"], COR["ambar"], COR["verde"])):
            y = 6 + i * 17
            icone.create_oval(9, y, 25, y + 14, fill=cor, outline=cor)
        titulos = tk.Frame(cab, bg=COR["fundo"])
        titulos.pack(side="left", anchor="w")
        tk.Label(titulos, text="Semáforo Inteligente", bg=COR["fundo"], fg=COR["texto"],
                 font=(FONTE, 22, "bold"), anchor="w").pack(fill="x")
        tk.Label(titulos, text="Painel de demonstração — Visão Computacional & SUMO",
                 bg=COR["fundo"], fg=COR["suave"], font=(FONTE, 11), anchor="w").pack(fill="x")

        # Cards
        cards = tk.Frame(corpo, bg=COR["fundo"])
        cards.pack(fill="both", expand=True)
        cards.columnconfigure(0, weight=1, uniform="c")
        cards.columnconfigure(1, weight=1, uniform="c")
        cards.rowconfigure(0, weight=1)

        self._card_camera(cards)
        self._card_sumo(cards)

        # Status + log
        rodape = tk.Frame(corpo, bg=COR["card"], highlightthickness=1, highlightbackground=COR["borda"])
        rodape.pack(fill="both", expand=False, pady=(18, 0))

        linha = tk.Frame(rodape, bg=COR["card"])
        linha.pack(fill="x", padx=16, pady=(12, 6))
        self.luz_status = tk.Canvas(linha, width=14, height=14, bg=COR["card"], highlightthickness=0)
        self.luz_status.pack(side="left", padx=(0, 8))
        self.status = tk.Label(linha, text="Pronto", bg=COR["card"], fg=COR["texto"],
                               font=(FONTE, 11, "bold"), anchor="w")
        self.status.pack(side="left")
        self.botao_parar = self._botao(linha, "Encerrar", self.encerrar, COR["borda"], COR["card_hover"],
                                       fg=COR["texto"], pequeno=True)
        self.botao_parar.pack(side="right")
        self._habilitar_parar(False)

        self.log = tk.Text(rodape, height=7, bg=COR["log"], fg="#cbd5e1",
                                             insertbackground=COR["texto"], relief="flat",
                                             font=(fonte_log(raiz_tk), 9), wrap="word", padx=10, pady=8,
                                             borderwidth=0, highlightthickness=0)
        self.log.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        self.log.configure(state="disabled")
        self._pintar_status(COR["verde"])
        self.escrever_log("Escolha a Câmera ou o SUMO e clique em Abrir.")

        j.protocol("WM_DELETE_WINDOW", self.fechar)
        j.after(150, self._ler_fila)

    # -- construção ---------------------------------------------------------

    def _card(self, pai, coluna, titulo, subtitulo, cor):
        tk = self.tk
        card = tk.Frame(pai, bg=COR["card"], highlightthickness=1, highlightbackground=COR["borda"])
        card.grid(row=0, column=coluna, sticky="nsew", padx=(0, 10) if coluna == 0 else (10, 0))
        tk.Frame(card, bg=cor, height=3).pack(fill="x")
        topo = tk.Frame(card, bg=COR["card"])
        topo.pack(fill="x", padx=20, pady=(16, 6))
        tk.Label(topo, text=titulo, bg=COR["card"], fg=COR["texto"], font=(FONTE, 15, "bold"),
                 anchor="w").pack(fill="x")
        tk.Label(topo, text=subtitulo, bg=COR["card"], fg=COR["suave"], font=(FONTE, 9),
                 anchor="w").pack(fill="x")
        return card

    def _rotulo_secao(self, pai, texto):
        self.tk.Label(pai, text=texto.upper(), bg=COR["card"], fg=COR["suave"],
                      font=(FONTE, 8, "bold"), anchor="w").pack(fill="x", padx=20, pady=(10, 6))

    def _botao(self, pai, texto, comando, cor, cor_hover, fg="#06240f", pequeno=False):
        tk = self.tk
        b = tk.Label(pai, text=texto, bg=cor, fg=fg, cursor="hand2",
                     font=(FONTE, 10 if pequeno else 12, "bold"),
                     padx=16 if pequeno else 20, pady=5 if pequeno else 11)
        b.configure(highlightthickness=0)
        b._cor = cor
        b._hover = cor_hover
        b._ativo = True
        b._comando = comando

        def entrar(_):
            if b._ativo:
                b.configure(bg=b._hover)

        def sair(_):
            if b._ativo:
                b.configure(bg=b._cor)

        def clicar(_):
            if b._ativo:
                b._comando()

        b.bind("<Enter>", entrar)
        b.bind("<Leave>", sair)
        b.bind("<Button-1>", clicar)
        return b

    def _card_camera(self, pai):
        tk = self.tk
        card = self._card(pai, 0, "Câmera", "Visão computacional com YOLO", COR["verde"])
        self._rotulo_secao(card, "Fonte do vídeo")
        self.fonte = Grupo("video")
        area = tk.Frame(card, bg=COR["card"])
        area.pack(fill="x", padx=20)
        Opcao(area, self.fonte, "video", "Vídeo de exemplo", VIDEO_EXEMPLO, COR["verde"]).frame.pack(fill="x", pady=(0, 8))
        Opcao(area, self.fonte, "webcam", "Webcam", "Câmera ao vivo", COR["verde"]).frame.pack(fill="x")
        self.fonte.atualizar()

        self._rotulo_secao(card, "O que aparece")
        info = tk.Frame(card, bg=COR["card"])
        info.pack(fill="x", padx=20)
        for texto in (
            "Detecta carros, motos, ônibus, caminhões e pessoas com o YOLOv8.",
            "Conta os veículos que cruzam a linha virtual.",
            "Mostra o semáforo desenhado sobre o vídeo.",
        ):
            linha_info = tk.Frame(info, bg=COR["card"])
            linha_info.pack(fill="x", pady=2)
            ponto = tk.Canvas(linha_info, width=10, height=10, bg=COR["card"], highlightthickness=0)
            ponto.pack(side="left", padx=(2, 10), pady=(5, 0), anchor="n")
            ponto.create_oval(1, 1, 9, 9, fill=COR["verde"], outline=COR["verde"])
            tk.Label(linha_info, text=texto, bg=COR["card"], fg="#cbd5e1", font=(FONTE, 9),
                     anchor="w", justify="left", wraplength=360).pack(side="left", fill="x", expand=True)
        tk.Label(info, text="Para sair do vídeo, aperte Q ou Esc na janela.", bg=COR["card"],
                 fg=COR["suave"], font=(FONTE, 9), anchor="w").pack(fill="x", pady=(10, 0))

        self.botao_camera = self._botao(card, "▶   Abrir Câmera", self.abrir_camera, COR["verde"], COR["verde_hover"])
        self.botao_camera.pack(side="bottom", fill="x", padx=20, pady=(16, 16))

    def _card_sumo(self, pai):
        tk = self.tk
        card = self._card(pai, 1, "Simulação SUMO", "Cruzamento com semáforo fixo ou atuado", COR["ambar"])
        self._rotulo_secao(card, "Cenário")
        self.cenario = Grupo(CENARIO_PADRAO)
        area = tk.Frame(card, bg=COR["card"])
        area.pack(fill="x", padx=20)
        cenarios = [
            ("desbalanceado", "Desbalanceado", "Destaca melhor o ganho do atuado"),
            ("pico", "Pico", "Muito movimento"),
            ("medio", "Médio", "Movimento moderado"),
            ("madrugada", "Madrugada", "Pouco movimento"),
        ]
        for valor, titulo, desc in cenarios:
            Opcao(area, self.cenario, valor, titulo, desc, COR["ambar"]).frame.pack(fill="x", pady=(0, 6))
        self.cenario.atualizar()

        self._rotulo_secao(card, "Controle")
        self.controle = Grupo(CONTROLE_PADRAO)
        linha = tk.Frame(card, bg=COR["card"])
        linha.pack(fill="x", padx=20)
        linha.columnconfigure(0, weight=1, uniform="k")
        linha.columnconfigure(1, weight=1, uniform="k")
        o1 = Opcao(linha, self.controle, "atuado", "Atuado", "Ajusta o verde pela fila", COR["ambar"])
        o2 = Opcao(linha, self.controle, "fixo", "Fixo", "Verde sempre igual", COR["ambar"])
        o1.frame.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        o2.frame.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        self.controle.atualizar()

        self.botao_sumo = self._botao(card, "▶   Abrir SUMO", self.abrir_sumo, COR["ambar"], "#d97706", fg="#2a1a00")
        self.botao_sumo.pack(side="bottom", fill="x", padx=20, pady=(16, 16))

    # -- status / log -------------------------------------------------------

    def _pintar_status(self, cor):
        self.luz_status.delete("all")
        self.luz_status.create_oval(2, 2, 12, 12, fill=cor, outline=cor)

    def definir_status(self, texto, cor=None):
        self.status.configure(text=texto)
        self._pintar_status(cor or COR["verde"])

    def escrever_log(self, texto):
        self.log.configure(state="normal")
        self.log.insert("end", texto.rstrip("\n") + "\n")
        linhas = int(self.log.index("end-1c").split(".")[0])
        if linhas > 400:
            self.log.delete("1.0", f"{linhas - 400}.0")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _habilitar_parar(self, ativo):
        b = self.botao_parar
        b._ativo = ativo
        if ativo:
            b.configure(bg=COR["vermelho"], fg="#ffffff", cursor="hand2")
            b._cor, b._hover = COR["vermelho"], "#dc2626"
        else:
            b.configure(bg=COR["borda"], fg=COR["suave"], cursor="arrow")
            b._cor, b._hover = COR["borda"], COR["borda"]

    # -- execução -----------------------------------------------------------

    def _ocupado(self):
        if self.processo is not None and self.processo.poll() is None:
            self.escrever_log(f"Já existe um processo rodando ({self.nome_processo}). Encerre antes de abrir outro.")
            return True
        return False

    def abrir_camera(self):
        if self._ocupado():
            return
        fonte = self.fonte.valor
        problemas = verificar_camera(RAIZ, fonte)
        if problemas:
            self.definir_status("Não foi possível abrir a Câmera", COR["vermelho"])
            for p in problemas:
                self.escrever_log(p)
            return
        nome = "Vídeo de exemplo" if fonte == "video" else "Webcam"
        self._iniciar(comando_camera(fonte), "Câmera", f"Rodando Câmera... ({nome})")

    def abrir_sumo(self):
        if self._ocupado():
            return
        problemas = verificar_sumo(RAIZ)
        if problemas:
            self.definir_status("Não foi possível abrir o SUMO", COR["vermelho"])
            for p in problemas:
                self.escrever_log(p)
            return
        cen, ctrl = self.cenario.valor, self.controle.valor
        self._iniciar(comando_sumo(cen, ctrl), "SUMO", f"Rodando SUMO... ({cen}, {ctrl})")

    def _iniciar(self, comando, nome, status):
        ambiente = dict(os.environ)
        ambiente["PYTHONIOENCODING"] = "utf-8"
        ambiente["PYTHONUNBUFFERED"] = "1"
        extras = {}
        if os.name == "nt":
            extras["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            self.processo = subprocess.Popen(
                comando, cwd=str(RAIZ), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, env=ambiente, text=True, encoding="utf-8",
                errors="replace", **extras,
            )
        except OSError as erro:
            self.definir_status("Erro ao iniciar", COR["vermelho"])
            self.escrever_log(f"Não consegui iniciar o {nome}: {erro}")
            return
        self.nome_processo = nome
        self.saida_atual = []
        self.encerrado_pelo_usuario = False
        mostrado = " ".join(Path(c).name if i == 0 else c for i, c in enumerate(comando))
        self.escrever_log(f"> {mostrado}")
        self.definir_status(status, COR["ambar"])
        self._habilitar_parar(True)
        threading.Thread(target=self._ler_saida, args=(self.processo,), daemon=True).start()

    def _ler_saida(self, processo):
        try:
            for linha in processo.stdout:
                self.fila.put(("linha", linha))
        except Exception:
            pass
        codigo = processo.wait()
        self.fila.put(("fim", (processo, codigo)))

    def _ler_fila(self):
        try:
            while True:
                tipo, dado = self.fila.get_nowait()
                if tipo == "linha":
                    self.saida_atual.append(dado)
                    self.escrever_log(dado)
                elif tipo == "fim":
                    processo, codigo = dado
                    if processo is self.processo:
                        self._terminou(codigo)
        except queue.Empty:
            pass
        self.janela.after(150, self._ler_fila)

    def _terminou(self, codigo):
        nome = self.nome_processo or "Processo"
        if self.encerrado_pelo_usuario:
            self.definir_status("Pronto", COR["verde"])
            self.escrever_log(f"{nome} encerrada pelo usuário." if nome == "Câmera" else f"{nome} encerrado pelo usuário.")
        elif codigo == 0:
            self.definir_status("Pronto", COR["verde"])
            self.escrever_log(mensagem_fim(nome, 0))
        else:
            self.definir_status(f"{nome} encerrou com erro", COR["vermelho"])
            self.escrever_log(mensagem_fim(nome, codigo, "".join(self.saida_atual)))
        self.processo = None
        self._habilitar_parar(False)

    def encerrar(self):
        if self.processo is None or self.processo.poll() is not None:
            return
        self.encerrado_pelo_usuario = True
        try:
            if os.name == "nt":
                # Fecha também a janela filha (sumo-gui ou vídeo), não só o Python.
                subprocess.run(
                    ["taskkill", "/PID", str(self.processo.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            else:
                self.processo.terminate()
        except OSError:
            pass

    def fechar(self):
        if self.processo is not None and self.processo.poll() is None:
            self.encerrar()
        self.janela.destroy()


def main():
    try:
        import tkinter as tk
    except ImportError:
        print("Este Python não tem o tkinter. Reinstale o Python marcando a opção 'tcl/tk and IDLE'.")
        return 1
    os.chdir(RAIZ)
    janela = tk.Tk()
    App(janela)
    janela.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
