"""Semáforo Inteligente - painel de demonstração (TCC).

Abre a Câmera (main.py, visão com YOLO) ou a Simulação SUMO (python -m simulacao.demo)
a partir de uma janela só. Sobe um servidor local (só em 127.0.0.1) e abre a interface
numa janela de aplicativo do navegador (Edge, Brave ou Chrome). Usa apenas a
biblioteca padrão e funciona sem internet.

    python app.py
    python app.py --no-browser --port 8765
"""

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent

VIDEO_EXEMPLO = "samples/semaforo.mp4"
MODELO_PADRAO = "yolov8s.pt"

FONTES_CAMERA = ("video", "webcam")
CENARIOS_SUMO = ("desbalanceado", "pico", "medio", "madrugada")
CONTROLES_SUMO = ("atuado", "fixo")

CENARIO_PADRAO = "desbalanceado"
CONTROLE_PADRAO = "atuado"

TAMANHO_JANELA = (700, 440)
ESPERA_FECHAMENTO_S = 1.5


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


def resumo_sumo(cenario=CENARIO_PADRAO, controle=CONTROLE_PADRAO):
    """Texto curto com o cenário e o controle escolhidos."""
    return f"Cenário {cenario} · Controle {controle}"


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
        msg += " Veja os detalhes em Ver saída."
    return msg


NAVEGADORES = (
    ("msedge.exe", ("Microsoft", "Edge", "Application")),
    ("brave.exe", ("BraveSoftware", "Brave-Browser", "Application")),
    ("chrome.exe", ("Google", "Chrome", "Application")),
)


def candidatos_navegador(ambiente=None):
    """Caminhos padrão do Edge, Brave e Chrome no Windows, nessa ordem."""
    ambiente = os.environ if ambiente is None else ambiente
    bases = [
        ambiente.get("ProgramFiles", r"C:\Program Files"),
        ambiente.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        ambiente.get("LocalAppData", ""),
    ]
    caminhos = []
    for exe, partes in NAVEGADORES:
        for base in bases:
            if base:
                caminhos.append("\\".join([base.rstrip("\\")] + list(partes) + [exe]))
    return caminhos


def encontrar_navegador(ambiente=None, existe=os.path.exists, qual=shutil.which, sistema=None):
    """Acha msedge.exe, brave.exe ou chrome.exe (Windows). Devolve None se não achar."""
    sistema = sistema or os.name
    if sistema != "nt":
        for nome in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "brave-browser"):
            achado = qual(nome)
            if achado:
                return achado
        return None
    for exe, _ in NAVEGADORES:
        achado = qual(exe)
        if achado:
            return achado
    for caminho in candidatos_navegador(ambiente):
        if existe(caminho):
            return caminho
    return None


def comando_navegador(navegador, url, tamanho=TAMANHO_JANELA):
    """Comando para abrir a URL numa janela de aplicativo, sem barras do navegador."""
    largura, altura = tamanho
    return [navegador, f"--app={url}", f"--window-size={largura},{altura}"]


# ---------------------------------------------------------------------------
# Estado do painel (processo em execução + log)
# ---------------------------------------------------------------------------

class Painel:
    def __init__(self, raiz=RAIZ):
        self.raiz = Path(raiz)
        self.lock = threading.Lock()
        self.processo = None
        self.tipo = None
        self.nome = None
        self.rotulo = ""
        self.status = "Pronto"
        self.erro = False
        self.logs = []
        self.saida_atual = []
        self.encerrado_pelo_usuario = False
        self.servidor = None
        self.fechar_ao_sair_da_janela = True
        self.timer_fechamento = None

    # -- log / status --

    def _log(self, texto):
        for linha in str(texto).rstrip("\n").split("\n"):
            self.logs.append(linha)
        if len(self.logs) > 400:
            del self.logs[:-400]

    def estado(self):
        with self.lock:
            rodando = self.processo is not None and self.processo.poll() is None
            return {
                "running": rodando,
                "kind": self.tipo if rodando else None,
                "label": self.rotulo if rodando else "",
                "status_text": self.status,
                "error": self.erro,
                "logs": list(self.logs),
            }

    def _falha(self, texto, problemas):
        with self.lock:
            self.status = texto
            self.erro = True
            for p in problemas:
                self._log(p)
        return {"ok": False, "error": texto, "problems": problemas}

    # -- ações --

    def abrir_camera(self, modo="demo"):
        try:
            fonte = _texto_fonte(modo)
        except ValueError:
            return self._falha("Opção de câmera inválida", [f"Modo desconhecido: {modo}"])
        ocupado = self._ocupado()
        if ocupado:
            return ocupado
        problemas = verificar_camera(self.raiz, fonte)
        if problemas:
            return self._falha("Não foi possível abrir a Câmera", problemas)
        nome = "Vídeo de exemplo" if fonte == "video" else "Webcam"
        return self._iniciar(comando_camera(fonte), "camera", "Câmera", f"Rodando Câmera ({nome})")

    def abrir_sumo(self, cenario=CENARIO_PADRAO, controle=CONTROLE_PADRAO):
        cenario = (cenario or CENARIO_PADRAO).strip().lower()
        controle = (controle or CONTROLE_PADRAO).strip().lower()
        if cenario not in CENARIOS_SUMO or controle not in CONTROLES_SUMO:
            return self._falha("Opção do SUMO inválida", [f"Cenário ou controle desconhecido: {cenario} / {controle}"])
        ocupado = self._ocupado()
        if ocupado:
            return ocupado
        problemas = verificar_sumo(self.raiz)
        if problemas:
            return self._falha("Não foi possível abrir o SUMO", problemas)
        return self._iniciar(comando_sumo(cenario, controle), "sumo", "SUMO", f"Rodando SUMO ({cenario}, {controle})")

    def _ocupado(self):
        with self.lock:
            if self.processo is not None and self.processo.poll() is None:
                return {"ok": False, "error": f"{self.nome} ainda está rodando. Encerre antes de abrir outro."}
        return None

    def _iniciar(self, comando, tipo, nome, status):
        ambiente = dict(os.environ)
        ambiente["PYTHONIOENCODING"] = "utf-8"
        ambiente["PYTHONUNBUFFERED"] = "1"
        extras = {}
        if os.name == "nt":
            extras["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            processo = subprocess.Popen(
                comando, cwd=str(self.raiz), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, env=ambiente, text=True, encoding="utf-8",
                errors="replace", **extras,
            )
        except OSError as erro:
            return self._falha("Erro ao iniciar", [f"Não consegui iniciar o {nome}: {erro}"])
        with self.lock:
            self.processo = processo
            self.tipo = tipo
            self.nome = nome
            self.rotulo = status
            self.status = status
            self.erro = False
            self.saida_atual = []
            self.encerrado_pelo_usuario = False
            mostrado = " ".join(Path(c).name if i == 0 else c for i, c in enumerate(comando))
            self._log(f"> {mostrado}")
        threading.Thread(target=self._ler_saida, args=(processo,), daemon=True).start()
        return {"ok": True}

    def _ler_saida(self, processo):
        try:
            for linha in processo.stdout:
                with self.lock:
                    self.saida_atual.append(linha)
                    self._log(linha)
        except Exception:
            pass
        codigo = processo.wait()
        with self.lock:
            if processo is self.processo:
                self._terminou(codigo)

    def _terminou(self, codigo):
        nome = self.nome or "Processo"
        if self.encerrado_pelo_usuario:
            self.status = "Pronto"
            self.erro = False
            self._log(f"{nome} encerrada pelo usuário." if nome == "Câmera" else f"{nome} encerrado pelo usuário.")
        elif codigo == 0:
            self.status = "Pronto"
            self.erro = False
            self._log(mensagem_fim(nome, 0))
        else:
            self.status = f"{nome} encerrou com erro"
            self.erro = True
            self._log(mensagem_fim(nome, codigo, "".join(self.saida_atual)))
        self.processo = None

    def encerrar(self):
        with self.lock:
            processo = self.processo
            if processo is None or processo.poll() is not None:
                return {"ok": True, "stopped": False}
            self.encerrado_pelo_usuario = True
        try:
            if os.name == "nt":
                # Fecha também a janela filha (sumo-gui ou vídeo), não só o Python.
                subprocess.run(
                    ["taskkill", "/PID", str(processo.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            else:
                processo.terminate()
        except OSError:
            pass
        return {"ok": True, "stopped": True}

    # -- fechamento da janela --

    def janela_fechou(self):
        """A página avisou que fechou. Espera um pouco: se for só um reload, a página volta."""
        if not self.fechar_ao_sair_da_janela:
            return
        with self.lock:
            if self.timer_fechamento is not None:
                self.timer_fechamento.cancel()
            self.timer_fechamento = threading.Timer(ESPERA_FECHAMENTO_S, self._fechar_se_ninguem_voltou)
            self.timer_fechamento.daemon = True
            self.timer_fechamento.start()

    def janela_ativa(self):
        with self.lock:
            if self.timer_fechamento is not None:
                self.timer_fechamento.cancel()
                self.timer_fechamento = None

    def _fechar_se_ninguem_voltou(self):
        self.encerrar()
        if self.servidor is not None:
            threading.Thread(target=self.servidor.shutdown, daemon=True).start()


# ---------------------------------------------------------------------------
# Servidor HTTP local
# ---------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    painel = None
    server_version = "SemaforoInteligente/1.0"

    def log_message(self, formato, *args):
        pass

    def _responder(self, codigo, corpo, tipo="application/json; charset=utf-8"):
        if isinstance(corpo, (dict, list)):
            dados = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        elif isinstance(corpo, str):
            dados = corpo.encode("utf-8")
        else:
            dados = corpo
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(dados)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(dados)

    def _corpo_json(self):
        try:
            tamanho = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            tamanho = 0
        if tamanho <= 0:
            return {}
        try:
            dados = json.loads(self.rfile.read(tamanho).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {}
        return dados if isinstance(dados, dict) else {}

    def do_GET(self):
        caminho = self.path.split("?", 1)[0]
        if caminho in ("/", "/index.html"):
            self.painel.janela_ativa()
            self._responder(200, PAGINA, "text/html; charset=utf-8")
        elif caminho == "/api/status":
            self.painel.janela_ativa()
            self._responder(200, self.painel.estado())
        else:
            self._responder(404, {"ok": False, "error": "Não encontrado"})

    def do_POST(self):
        caminho = self.path.split("?", 1)[0]
        dados = self._corpo_json()
        if caminho == "/api/camera":
            resultado = self.painel.abrir_camera(dados.get("modo", "demo"))
        elif caminho == "/api/sumo":
            resultado = self.painel.abrir_sumo(
                dados.get("cenario", CENARIO_PADRAO), dados.get("controle", CONTROLE_PADRAO)
            )
        elif caminho == "/api/stop":
            resultado = self.painel.encerrar()
        elif caminho == "/api/shutdown":
            self.painel.janela_fechou()
            resultado = {"ok": True}
        else:
            self._responder(404, {"ok": False, "error": "Não encontrado"})
            return
        self._responder(200 if resultado.get("ok") else 409, resultado)


def criar_servidor(porta=0, painel=None):
    painel = painel or Painel()
    handler = type("HandlerDoPainel", (Handler,), {"painel": painel})
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), handler)
    servidor.daemon_threads = True
    painel.servidor = servidor
    return servidor, painel


# ---------------------------------------------------------------------------
# Página (HTML + CSS + JS, tudo embutido, sem internet)
# ---------------------------------------------------------------------------

PAGINA = r"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Semáforo Inteligente</title>
<style>
  :root {
    --fundo: #f3f4f6;
    --card: #ffffff;
    --borda: rgba(15, 23, 42, 0.08);
    --borda-forte: rgba(15, 23, 42, 0.14);
    --texto: #111827;
    --suave: #6b7280;
    --suave2: #9ca3af;
    --botao: #111827;
    --botao-hover: #1f2937;
    --verde: #16a34a;
    --vermelho: #dc2626;
  }
  * { box-sizing: border-box; }
  html, body { height: 100%; }
  body {
    margin: 0;
    background: var(--fundo);
    color: var(--texto);
    font-family: "Segoe UI Variable", "Segoe UI", -apple-system, BlinkMacSystemFont, "Inter", "Noto Sans", sans-serif;
    font-size: 14px;
    -webkit-font-smoothing: antialiased;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  main {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    padding: 22px 24px 0;
    overflow-y: auto;
  }
  header { margin: 0 2px 16px; }
  h1 { margin: 0; font-size: 19px; font-weight: 600; letter-spacing: -0.01em; }
  header p { margin: 3px 0 0; color: var(--suave); font-size: 13px; }

  .cards {
    flex: 1 0 auto;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 14px;
  }
  .card {
    background: var(--card);
    border: 1px solid var(--borda);
    border-radius: 16px;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    padding: 18px;
    display: flex;
    flex-direction: column;
    min-height: 0;
    overflow: auto;
  }
  .card-topo { display: flex; align-items: center; gap: 10px; margin-bottom: 16px; }
  .icone {
    width: 34px; height: 34px; border-radius: 10px;
    background: #f3f4f6;
    display: grid; place-items: center; flex: none;
  }
  .icone svg { width: 18px; height: 18px; stroke: #374151; stroke-width: 1.75; fill: none; stroke-linecap: round; stroke-linejoin: round; }
  h2 { margin: 0; font-size: 15px; font-weight: 600; }
  .card-topo small { display: block; color: var(--suave); font-size: 12.5px; margin-top: 1px; }

  .segmento {
    display: grid; grid-template-columns: 1fr 1fr;
    background: #f3f4f6; border-radius: 999px; padding: 3px; gap: 2px;
  }
  .segmento button {
    border: 0; background: transparent; color: var(--suave);
    font: inherit; font-size: 13px; font-weight: 500;
    padding: 7px 8px; border-radius: 999px; cursor: pointer;
    transition: background .15s, color .15s, box-shadow .15s;
    white-space: nowrap;
  }
  .segmento button:hover { color: var(--texto); }
  .segmento button[aria-checked="true"] {
    background: #fff; color: var(--texto);
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.10), 0 0 0 1px rgba(15, 23, 42, 0.04);
  }

  .resumo { font-size: 13.5px; color: var(--texto); }
  .resumo span { color: var(--suave); padding: 0 2px; }
  .link {
    align-self: flex-start; margin-top: 8px;
    border: 0; background: none; padding: 0;
    font: inherit; font-size: 12.5px; color: var(--suave);
    cursor: pointer; transition: color .15s;
  }
  .link:hover { color: var(--texto); text-decoration: underline; text-underline-offset: 3px; }

  .personalizar {
    display: grid; grid-template-columns: 1fr 1fr; gap: 10px;
    overflow: hidden; max-height: 0; opacity: 0; margin-top: 0;
    transition: max-height .22s ease, opacity .2s ease, margin-top .22s ease;
  }
  .personalizar.aberto { max-height: 90px; opacity: 1; margin-top: 12px; }
  .campo label { display: block; font-size: 12px; color: var(--suave); margin-bottom: 4px; }
  select {
    width: 100%; appearance: none; -webkit-appearance: none;
    font: inherit; font-size: 13px; color: var(--texto);
    background: #fff url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='%236b7280' stroke-width='1.75' stroke-linecap='round' stroke-linejoin='round'><path d='m6 9 6 6 6-6'/></svg>") no-repeat right 9px center;
    border: 1px solid var(--borda-forte); border-radius: 9px;
    padding: 7px 28px 7px 10px; cursor: pointer; outline: none;
    transition: border-color .15s, box-shadow .15s;
  }
  select:hover { border-color: rgba(15, 23, 42, 0.24); }
  select:focus-visible { border-color: #6b7280; box-shadow: 0 0 0 3px rgba(17, 24, 39, 0.08); }

  .espaco { flex: 1; min-height: 14px; }
  .acao {
    border: 0; border-radius: 10px; background: var(--botao); color: #fff;
    font: inherit; font-size: 13.5px; font-weight: 500;
    padding: 10px 14px; cursor: pointer;
    transition: background .15s, transform .05s;
  }
  .acao:hover { background: var(--botao-hover); }
  .acao:active { transform: translateY(1px); }
  .acao:focus-visible, .segmento button:focus-visible, .link:focus-visible, .discreto:focus-visible {
    outline: 2px solid rgba(17, 24, 39, 0.35); outline-offset: 2px;
  }

  .saida {
    max-height: 0; opacity: 0; overflow: hidden;
    transition: max-height .22s ease, opacity .2s ease, margin-top .22s ease;
    margin-top: 0;
  }
  .saida.aberta { max-height: 150px; opacity: 1; margin-top: 14px; }
  .saida pre {
    margin: 0; height: 132px; overflow: auto;
    background: #fff; border: 1px solid var(--borda); border-radius: 12px;
    padding: 10px 12px;
    font-family: "Cascadia Mono", Consolas, "DejaVu Sans Mono", monospace;
    font-size: 12px; line-height: 1.5; color: #374151;
    white-space: pre-wrap; word-break: break-word;
  }

  footer {
    display: flex; align-items: center; justify-content: space-between;
    padding: 12px 26px 14px; gap: 12px;
  }
  .status { display: flex; align-items: center; gap: 8px; color: var(--suave); font-size: 13px; min-width: 0; }
  .status span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ponto { width: 8px; height: 8px; border-radius: 50%; background: #c4c9d1; flex: none; transition: background .2s; }
  .ponto.rodando { background: var(--verde); box-shadow: 0 0 0 3px rgba(22, 163, 74, 0.14); }
  .ponto.erro { background: var(--vermelho); box-shadow: 0 0 0 3px rgba(220, 38, 38, 0.12); }
  .status.erro { color: var(--vermelho); }
  .acoes-rodape { display: flex; align-items: center; gap: 6px; flex: none; }
  .discreto {
    border: 0; background: transparent; border-radius: 8px;
    font: inherit; font-size: 12.5px; color: var(--suave);
    padding: 5px 10px; cursor: pointer; transition: background .15s, color .15s;
  }
  .discreto:hover { background: rgba(15, 23, 42, 0.06); color: var(--texto); }
  .discreto.parar { color: #b91c1c; background: #fef2f2; }
  .discreto.parar:hover { background: #fee2e2; color: #991b1b; }
  [hidden] { display: none !important; }
</style>
</head>
<body>
<main>
  <header>
    <h1>Semáforo Inteligente</h1>
    <p>Escolha o que deseja abrir.</p>
  </header>

  <section class="cards">
    <div class="card">
      <div class="card-topo">
        <div class="icone">
          <svg viewBox="0 0 24 24"><path d="M14.5 4h-5L7.5 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3.5z"/><circle cx="12" cy="13" r="3.5"/></svg>
        </div>
        <div><h2>Câmera</h2><small>Detecção com YOLO</small></div>
      </div>
      <div class="segmento" role="radiogroup" aria-label="Fonte do vídeo">
        <button role="radio" aria-checked="true" data-modo="demo">Vídeo de exemplo</button>
        <button role="radio" aria-checked="false" data-modo="webcam">Webcam</button>
      </div>
      <div class="espaco"></div>
      <button class="acao" id="abrir-camera">Abrir câmera</button>
    </div>

    <div class="card">
      <div class="card-topo">
        <div class="icone">
          <svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="3"/><path d="M9.5 3v18M14.5 3v18M3 9.5h18M3 14.5h18"/></svg>
        </div>
        <div><h2>Simulação SUMO</h2><small>Cruzamento no sumo-gui</small></div>
      </div>
      <div class="resumo" id="resumo">Desbalanceado <span>·</span> Controle atuado</div>
      <button class="link" id="personalizar" aria-expanded="false">Personalizar cenário e controle</button>
      <div class="personalizar" id="painel-personalizar">
        <div class="campo">
          <label for="cenario">Cenário</label>
          <select id="cenario">
            <option value="desbalanceado">Desbalanceado</option>
            <option value="pico">Pico</option>
            <option value="medio">Médio</option>
            <option value="madrugada">Madrugada</option>
          </select>
        </div>
        <div class="campo">
          <label for="controle">Controle</label>
          <select id="controle">
            <option value="atuado">Atuado</option>
            <option value="fixo">Fixo</option>
          </select>
        </div>
      </div>
      <div class="espaco"></div>
      <button class="acao" id="abrir-sumo">Abrir SUMO</button>
    </div>
  </section>

  <div class="saida" id="saida"><pre id="log"></pre></div>
</main>

<footer>
  <div class="status" id="status"><i class="ponto" id="ponto"></i><span id="status-texto">Pronto</span></div>
  <div class="acoes-rodape">
    <button class="discreto parar" id="encerrar" hidden>Encerrar</button>
    <button class="discreto" id="ver-saida" aria-expanded="false">Ver saída</button>
  </div>
</footer>

<script>
(function () {
  var modo = "demo";
  var saidaAberta = false;
  var saidaManual = false;
  var ultimoErro = false;
  var totalLogs = -1;

  var $ = function (id) { return document.getElementById(id); };
  var radios = document.querySelectorAll(".segmento button");

  radios.forEach(function (b) {
    b.addEventListener("click", function () {
      modo = b.dataset.modo;
      radios.forEach(function (o) { o.setAttribute("aria-checked", o === b ? "true" : "false"); });
    });
  });

  function post(url, corpo) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(corpo || {})
    }).then(function (r) { return r.json(); }).catch(function () { return { ok: false }; });
  }

  function nomeCenario(v) {
    return { desbalanceado: "Desbalanceado", pico: "Pico", medio: "Médio", madrugada: "Madrugada" }[v] || v;
  }
  function nomeControle(v) { return v === "fixo" ? "Fixo" : "Atuado"; }

  function atualizarResumo() {
    $("resumo").innerHTML = "";
    $("resumo").appendChild(document.createTextNode(nomeCenario($("cenario").value) + " "));
    var s = document.createElement("span"); s.textContent = "·";
    $("resumo").appendChild(s);
    $("resumo").appendChild(document.createTextNode(" Controle " + $("controle").value));
  }
  $("cenario").addEventListener("change", atualizarResumo);
  $("controle").addEventListener("change", atualizarResumo);

  $("personalizar").addEventListener("click", function () {
    var aberto = $("painel-personalizar").classList.toggle("aberto");
    this.setAttribute("aria-expanded", aberto ? "true" : "false");
    this.textContent = aberto ? "Ocultar personalização" : "Personalizar cenário e controle";
  });

  function definirSaida(abrir) {
    saidaAberta = abrir;
    $("saida").classList.toggle("aberta", abrir);
    $("ver-saida").textContent = abrir ? "Ocultar saída" : "Ver saída";
    $("ver-saida").setAttribute("aria-expanded", abrir ? "true" : "false");
  }
  $("ver-saida").addEventListener("click", function () {
    saidaManual = true;
    definirSaida(!saidaAberta);
  });

  $("abrir-camera").addEventListener("click", function () {
    post("/api/camera", { modo: modo }).then(atualizar);
  });
  $("abrir-sumo").addEventListener("click", function () {
    post("/api/sumo", { cenario: $("cenario").value, controle: $("controle").value }).then(atualizar);
  });
  $("encerrar").addEventListener("click", function () {
    post("/api/stop").then(atualizar);
  });

  function aplicar(e) {
    $("status-texto").textContent = e.status_text;
    $("ponto").className = "ponto" + (e.error ? " erro" : (e.running ? " rodando" : ""));
    $("status").className = "status" + (e.error ? " erro" : "");
    $("encerrar").hidden = !e.running;

    if (e.logs.length !== totalLogs) {
      totalLogs = e.logs.length;
      var log = $("log");
      log.textContent = e.logs.length ? e.logs.join("\n") : "Nada foi executado ainda.";
      log.scrollTop = log.scrollHeight;
    }
    if (e.error && !ultimoErro && !saidaAberta) definirSaida(true);
    ultimoErro = e.error;
  }

  function atualizar() {
    return fetch("/api/status", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(aplicar)
      .catch(function () {
        $("status-texto").textContent = "Sem conexão com o painel";
      });
  }

  atualizar();
  setInterval(atualizar, 700);

  window.addEventListener("pagehide", function () {
    try { navigator.sendBeacon("/api/shutdown"); } catch (e) {}
  });
})();
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Inicialização
# ---------------------------------------------------------------------------

def abrir_janela(url):
    navegador = encontrar_navegador()
    if navegador:
        extras = {}
        if os.name == "nt":
            extras["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            subprocess.Popen(comando_navegador(navegador, url), **extras)
            return True
        except OSError:
            pass
    try:
        return webbrowser.open(url)
    except Exception:
        return False


def main(argv=None):
    parser = argparse.ArgumentParser(description="Painel do Semáforo Inteligente.")
    parser.add_argument("--no-browser", action="store_true", help="Só sobe o servidor, sem abrir a janela")
    parser.add_argument("--port", type=int, default=0, help="Porta local (padrão: uma porta livre)")
    args = parser.parse_args(argv)

    os.chdir(RAIZ)
    try:
        servidor, painel = criar_servidor(args.port)
    except OSError as erro:
        print(f"Não consegui iniciar o painel: {erro}")
        return 1
    painel.fechar_ao_sair_da_janela = not args.no_browser
    porta = servidor.server_address[1]
    url = f"http://127.0.0.1:{porta}/"
    print(f"Painel aberto em {url}", flush=True)

    if not args.no_browser:
        abrir_janela(url)

    try:
        servidor.serve_forever(poll_interval=0.3)
    except KeyboardInterrupt:
        pass
    finally:
        painel.encerrar()
        servidor.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
