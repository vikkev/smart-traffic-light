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
    "fundo": "#f5f6f8",
    "superficie": "#ffffff",
    "borda": "#e2e5ea",
    "borda_forte": "#c9ced6",
    "texto": "#111827",
    "suave": "#6b7280",
    "primario": "#18181b",
    "primario_hover": "#27272a",
    "secundario_hover": "#f3f4f6",
    "erro": "#b91c1c",
    "log_fundo": "#fafafa",
}

NOMES_CENARIO = {
    "desbalanceado": "Desbalanceado",
    "pico": "Pico",
    "medio": "Médio",
    "madrugada": "Madrugada",
}
NOMES_CONTROLE = {"atuado": "Atuado", "fixo": "Fixo"}

LARGURA = 680


def resumo_sumo(cenario=CENARIO_PADRAO, controle=CONTROLE_PADRAO):
    """Texto curto com o cenário e o controle escolhidos."""
    return f"Cenário {cenario} · Controle {controle}"


def escolher_fonte_ui(janela):
    """Segoe UI no Windows; no Linux usa a primeira fonte parecida disponível."""
    import tkinter.font as tkfont

    disponiveis = set(tkfont.families(janela))
    for nome in ("Segoe UI", "Selawik", "Inter", "Noto Sans", "DejaVu Sans"):
        if nome in disponiveis:
            return nome
    return "TkDefaultFont"


def fonte_log(janela):
    """Fonte monoespaçada do painel de log (Consolas no Windows)."""
    import tkinter.font as tkfont

    disponiveis = set(tkfont.families(janela))
    for nome in ("Consolas", "Cascadia Mono", "DejaVu Sans Mono", "Liberation Mono", "Courier New"):
        if nome in disponiveis:
            return nome
    return "TkFixedFont"


class Botao:
    """Botão simples desenhado com Label (primário escuro ou secundário com borda)."""

    def __init__(self, pai, texto, comando, fonte, primario=True):
        import tkinter as tk

        self.comando = comando
        self.ativo = True
        self.primario = primario
        if primario:
            self.frame = tk.Frame(pai, bg=COR["primario"], highlightthickness=0, cursor="hand2")
            self.label = tk.Label(self.frame, text=texto, bg=COR["primario"], fg="#ffffff",
                                  font=(fonte, 10), padx=14, pady=7, cursor="hand2")
        else:
            self.frame = tk.Frame(pai, bg=COR["superficie"], highlightthickness=1,
                                  highlightbackground=COR["borda_forte"], cursor="hand2")
            self.label = tk.Label(self.frame, text=texto, bg=COR["superficie"], fg=COR["texto"],
                                  font=(fonte, 9), padx=10, pady=3, cursor="hand2")
        self.label.pack(fill="both", expand=True)
        for w in (self.frame, self.label):
            w.bind("<Enter>", self._entrar)
            w.bind("<Leave>", self._sair)
            w.bind("<Button-1>", self._clicar)

    def _pintar(self, hover):
        if self.primario:
            cor = COR["primario_hover"] if hover else COR["primario"]
        else:
            cor = COR["secundario_hover"] if hover else COR["superficie"]
        self.frame.configure(bg=cor)
        self.label.configure(bg=cor)

    def _entrar(self, _):
        if self.ativo:
            self._pintar(True)

    def _sair(self, _):
        self._pintar(False)

    def _clicar(self, _):
        if self.ativo:
            self.comando()


class Link:
    """Texto clicável discreto, como um link."""

    def __init__(self, pai, texto, comando, fonte, fundo):
        import tkinter as tk

        self.label = tk.Label(pai, text=texto, bg=fundo, fg=COR["suave"], font=(fonte, 9),
                              cursor="hand2")
        self.label.bind("<Enter>", lambda e: self.label.configure(fg=COR["texto"]))
        self.label.bind("<Leave>", lambda e: self.label.configure(fg=COR["suave"]))
        self.label.bind("<Button-1>", lambda e: comando())

    def texto(self, texto):
        self.label.configure(text=texto)


class App:
    def __init__(self, raiz_tk):
        import tkinter as tk
        from tkinter import ttk

        self.tk = tk
        self.ttk = ttk
        self.janela = raiz_tk
        self.fonte_ui = escolher_fonte_ui(raiz_tk)
        self.processo = None
        self.nome_processo = None
        self.fila = queue.Queue()
        self.saida_atual = []
        self.encerrado_pelo_usuario = False
        self.log_visivel = False
        self.personalizar_visivel = False

        j = raiz_tk
        j.title("Semáforo Inteligente")
        j.configure(bg=COR["fundo"])
        j.resizable(False, False)

        self._estilo_combobox()

        self.corpo = tk.Frame(j, bg=COR["fundo"])
        self.corpo.pack(fill="both", expand=True)

        cab = tk.Frame(self.corpo, bg=COR["fundo"])
        cab.pack(fill="x", padx=24, pady=(20, 14))
        tk.Label(cab, text="Semáforo Inteligente", bg=COR["fundo"], fg=COR["texto"],
                 font=(self.fonte_ui, 15), anchor="w").pack(fill="x")
        tk.Label(cab, text="Escolha o que deseja abrir.", bg=COR["fundo"], fg=COR["suave"],
                 font=(self.fonte_ui, 9), anchor="w").pack(fill="x", pady=(2, 0))

        self.cards = tk.Frame(self.corpo, bg=COR["fundo"])
        self.cards.pack(fill="x", padx=24)
        self.cards.columnconfigure(0, weight=1, uniform="c")
        self.cards.columnconfigure(1, weight=1, uniform="c")

        self._card_camera()
        self._card_sumo()

        self._log()
        self._rodape()

        j.protocol("WM_DELETE_WINDOW", self.fechar)
        self._ajustar_janela(centralizar=True)
        j.after(150, self._ler_fila)

    # -- construção ---------------------------------------------------------

    def _estilo_combobox(self):
        ttk = self.ttk
        estilo = ttk.Style(self.janela)
        try:
            estilo.theme_use("clam")
        except Exception:
            pass
        estilo.configure(
            "Limpo.TCombobox",
            fieldbackground=COR["superficie"], background=COR["superficie"],
            foreground=COR["texto"], bordercolor=COR["borda_forte"],
            lightcolor=COR["superficie"], darkcolor=COR["superficie"],
            arrowcolor=COR["suave"], padding=(8, 4), relief="flat",
        )
        estilo.map(
            "Limpo.TCombobox",
            fieldbackground=[("readonly", COR["superficie"])],
            foreground=[("readonly", COR["texto"])],
            bordercolor=[("focus", COR["primario"])],
            selectbackground=[("readonly", COR["superficie"])],
            selectforeground=[("readonly", COR["texto"])],
        )
        self.janela.option_add("*TCombobox*Listbox.background", COR["superficie"])
        self.janela.option_add("*TCombobox*Listbox.foreground", COR["texto"])
        self.janela.option_add("*TCombobox*Listbox.selectBackground", COR["secundario_hover"])
        self.janela.option_add("*TCombobox*Listbox.selectForeground", COR["texto"])
        self.janela.option_add("*TCombobox*Listbox.font", (self.fonte_ui, 9))

    def _card(self, coluna, titulo, descricao):
        tk = self.tk
        card = tk.Frame(self.cards, bg=COR["superficie"], highlightthickness=1,
                        highlightbackground=COR["borda"])
        card.grid(row=0, column=coluna, sticky="nsew",
                  padx=(0, 8) if coluna == 0 else (8, 0))
        topo = tk.Frame(card, bg=COR["superficie"])
        topo.pack(fill="x", padx=18, pady=(16, 12))
        tk.Label(topo, text=titulo, bg=COR["superficie"], fg=COR["texto"],
                 font=(self.fonte_ui, 12), anchor="w").pack(fill="x")
        tk.Label(topo, text=descricao, bg=COR["superficie"], fg=COR["suave"],
                 font=(self.fonte_ui, 9), anchor="w").pack(fill="x", pady=(1, 0))
        return card

    def _radio(self, pai, variavel, valor, texto):
        tk = self.tk
        return tk.Radiobutton(
            pai, text=texto, variable=variavel, value=valor,
            bg=COR["superficie"], fg=COR["texto"], activebackground=COR["superficie"],
            activeforeground=COR["texto"], selectcolor=COR["superficie"],
            font=(self.fonte_ui, 10), anchor="w", highlightthickness=0,
            borderwidth=0, padx=0, pady=3, cursor="hand2",
        )

    def _card_camera(self):
        tk = self.tk
        card = self._card(0, "Câmera", "Detecção com YOLO")
        self.fonte = tk.StringVar(value="video")
        area = tk.Frame(card, bg=COR["superficie"])
        area.pack(fill="x", padx=18)
        self._radio(area, self.fonte, "video", "Vídeo de exemplo").pack(fill="x")
        self._radio(area, self.fonte, "webcam", "Webcam").pack(fill="x")

        self.botao_camera = Botao(card, "Abrir Câmera", self.abrir_camera, self.fonte_ui)
        self.botao_camera.frame.pack(side="bottom", fill="x", padx=18, pady=(16, 18))

    def _card_sumo(self):
        tk = self.tk
        ttk = self.ttk
        card = self._card(1, "Simulação SUMO", "Cruzamento no sumo-gui")
        self.card_sumo = card

        self.cenario = tk.StringVar(value=CENARIO_PADRAO)
        self.controle = tk.StringVar(value=CONTROLE_PADRAO)

        self.resumo = tk.Label(card, text=resumo_sumo(), bg=COR["superficie"], fg=COR["texto"],
                               font=(self.fonte_ui, 10), anchor="w")
        self.resumo.pack(fill="x", padx=18)

        self.link_personalizar = Link(card, "Personalizar cenário e controle",
                                      self.alternar_personalizar, self.fonte_ui, COR["superficie"])
        self.link_personalizar.label.pack(anchor="w", padx=18, pady=(6, 0))

        self.painel_personalizar = tk.Frame(card, bg=COR["superficie"])
        linha = tk.Frame(self.painel_personalizar, bg=COR["superficie"])
        linha.pack(fill="x")
        linha.columnconfigure(0, weight=1, uniform="p")
        linha.columnconfigure(1, weight=1, uniform="p")

        col1 = tk.Frame(linha, bg=COR["superficie"])
        col1.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        tk.Label(col1, text="Cenário", bg=COR["superficie"], fg=COR["suave"],
                 font=(self.fonte_ui, 9), anchor="w").pack(fill="x", pady=(0, 3))
        self.combo_cenario = ttk.Combobox(
            col1, state="readonly", style="Limpo.TCombobox", font=(self.fonte_ui, 9),
            values=[NOMES_CENARIO[c] for c in CENARIOS_SUMO],
        )
        self.combo_cenario.current(CENARIOS_SUMO.index(CENARIO_PADRAO))
        self.combo_cenario.pack(fill="x")
        self.combo_cenario.bind("<<ComboboxSelected>>", self._mudou_personalizacao)

        col2 = tk.Frame(linha, bg=COR["superficie"])
        col2.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        tk.Label(col2, text="Controle", bg=COR["superficie"], fg=COR["suave"],
                 font=(self.fonte_ui, 9), anchor="w").pack(fill="x", pady=(0, 3))
        self.combo_controle = ttk.Combobox(
            col2, state="readonly", style="Limpo.TCombobox", font=(self.fonte_ui, 9),
            values=[NOMES_CONTROLE[c] for c in CONTROLES_SUMO],
        )
        self.combo_controle.current(CONTROLES_SUMO.index(CONTROLE_PADRAO))
        self.combo_controle.pack(fill="x")
        self.combo_controle.bind("<<ComboboxSelected>>", self._mudou_personalizacao)

        self.botao_sumo = Botao(card, "Abrir SUMO", self.abrir_sumo, self.fonte_ui)
        self.botao_sumo.frame.pack(side="bottom", fill="x", padx=18, pady=(16, 18))

    def _log(self):
        tk = self.tk
        self.area_log = tk.Frame(self.corpo, bg=COR["superficie"], highlightthickness=1,
                                 highlightbackground=COR["borda"])
        self.log = tk.Text(self.area_log, height=8, bg=COR["log_fundo"], fg="#374151",
                           relief="flat", font=(fonte_log(self.janela), 9), wrap="word",
                           padx=10, pady=8, borderwidth=0, highlightthickness=0)
        self.log.pack(fill="both", expand=True)
        self.log.configure(state="disabled")

    def _rodape(self):
        tk = self.tk
        self.rodape = tk.Frame(self.corpo, bg=COR["fundo"])
        self.rodape.pack(fill="x", padx=24, pady=(14, 14))
        self.status = tk.Label(self.rodape, text="Pronto", bg=COR["fundo"], fg=COR["suave"],
                               font=(self.fonte_ui, 9), anchor="w")
        self.status.pack(side="left")

        self.link_log = Link(self.rodape, "Mostrar log", self.alternar_log, self.fonte_ui, COR["fundo"])
        self.link_log.label.pack(side="right")

        self.botao_parar = Botao(self.rodape, "Encerrar", self.encerrar, self.fonte_ui, primario=False)

    # -- tamanho / expansões ------------------------------------------------

    def _ajustar_janela(self, centralizar=False):
        j = self.janela
        j.update_idletasks()
        altura = j.winfo_reqheight()
        if centralizar:
            x = max(0, (j.winfo_screenwidth() - LARGURA) // 2)
            y = max(0, (j.winfo_screenheight() - altura) // 2 - 30)
        else:
            x, y = j.winfo_x(), j.winfo_y()
        j.geometry(f"{LARGURA}x{altura}+{x}+{y}")

    def alternar_personalizar(self):
        self.personalizar_visivel = not self.personalizar_visivel
        if self.personalizar_visivel:
            self.painel_personalizar.pack(fill="x", padx=18, pady=(12, 0),
                                          before=self.botao_sumo.frame)
            self.link_personalizar.texto("Ocultar personalização")
        else:
            self.painel_personalizar.pack_forget()
            self.link_personalizar.texto("Personalizar cenário e controle")
        self._ajustar_janela()

    def _mudou_personalizacao(self, _=None):
        self.cenario.set(CENARIOS_SUMO[self.combo_cenario.current()])
        self.controle.set(CONTROLES_SUMO[self.combo_controle.current()])
        self.resumo.configure(text=resumo_sumo(self.cenario.get(), self.controle.get()))

    def alternar_log(self):
        self.mostrar_log(not self.log_visivel)

    def mostrar_log(self, visivel):
        if visivel == self.log_visivel:
            return
        self.log_visivel = visivel
        if visivel:
            self.area_log.pack(fill="both", expand=True, padx=24, pady=(16, 0), before=self.rodape)
            self.link_log.texto("Ocultar log")
        else:
            self.area_log.pack_forget()
            self.link_log.texto("Mostrar log")
        self._ajustar_janela()

    # -- status / log -------------------------------------------------------

    def definir_status(self, texto, erro=False):
        self.status.configure(text=texto, fg=COR["erro"] if erro else COR["suave"])

    def escrever_log(self, texto):
        self.log.configure(state="normal")
        self.log.insert("end", texto.rstrip("\n") + "\n")
        linhas = int(self.log.index("end-1c").split(".")[0])
        if linhas > 400:
            self.log.delete("1.0", f"{linhas - 400}.0")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _mostrar_parar(self, visivel):
        if visivel:
            self.botao_parar.frame.pack(side="right", padx=(0, 16), before=self.link_log.label)
        else:
            self.botao_parar.frame.pack_forget()

    # -- execução -----------------------------------------------------------

    def _ocupado(self):
        if self.processo is not None and self.processo.poll() is None:
            self.definir_status(f"{self.nome_processo} ainda está rodando. Encerre antes de abrir outro.", erro=True)
            return True
        return False

    def _erro(self, texto, problemas):
        self.definir_status(texto, erro=True)
        for p in problemas:
            self.escrever_log(p)
        self.mostrar_log(True)

    def abrir_camera(self):
        if self._ocupado():
            return
        fonte = self.fonte.get()
        problemas = verificar_camera(RAIZ, fonte)
        if problemas:
            self._erro("Não foi possível abrir a Câmera", problemas)
            return
        nome = "Vídeo de exemplo" if fonte == "video" else "Webcam"
        self._iniciar(comando_camera(fonte), "Câmera", f"Rodando Câmera ({nome})")

    def abrir_sumo(self):
        if self._ocupado():
            return
        problemas = verificar_sumo(RAIZ)
        if problemas:
            self._erro("Não foi possível abrir o SUMO", problemas)
            return
        cen, ctrl = self.cenario.get(), self.controle.get()
        self._iniciar(comando_sumo(cen, ctrl), "SUMO", f"Rodando SUMO ({cen}, {ctrl})")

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
            self._erro("Erro ao iniciar", [f"Não consegui iniciar o {nome}: {erro}"])
            return
        self.nome_processo = nome
        self.saida_atual = []
        self.encerrado_pelo_usuario = False
        mostrado = " ".join(Path(c).name if i == 0 else c for i, c in enumerate(comando))
        self.escrever_log(f"> {mostrado}")
        self.definir_status(status)
        self._mostrar_parar(True)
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
            self.definir_status("Pronto")
            self.escrever_log(f"{nome} encerrada pelo usuário." if nome == "Câmera" else f"{nome} encerrado pelo usuário.")
        elif codigo == 0:
            self.definir_status("Pronto")
            self.escrever_log(mensagem_fim(nome, 0))
        else:
            self.definir_status(f"{nome} encerrou com erro", erro=True)
            self.escrever_log(mensagem_fim(nome, codigo, "".join(self.saida_atual)))
            self.mostrar_log(True)
        self.processo = None
        self._mostrar_parar(False)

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
