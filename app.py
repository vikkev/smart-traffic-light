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
import tempfile
import threading
import time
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

TAMANHO_JANELA = (700, 360)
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


def fechou_janela_sumo(saida):
    """True se a saída indica que o usuário fechou a janela do sumo-gui."""
    texto = (saida or "").lower()
    return "connection closed by sumo" in texto or "janela do sumo fechada" in texto


MARCADORES_PRONTO = {
    "camera": ("iniciando sistema", "linha de contagem:"),
    "sumo": ("abrindo sumo-gui",),
}
TEMPO_MAX_ABRINDO_S = {"camera": 10.0, "sumo": 2.0}


def indica_pronto(tipo, linha):
    """True se a linha de saída mostra que a janela da Câmera/SUMO já abriu."""
    texto = (linha or "").lower()
    return any(m in texto for m in MARCADORES_PRONTO.get(tipo, ()))


def mensagem_fim(nome, codigo, saida=""):
    """Mensagem amigável quando um processo termina."""
    if codigo == 0:
        return f"{nome} encerrada." if nome == "Câmera" else f"{nome} encerrado."
    texto = (saida or "").lower()
    if nome == "SUMO" and fechou_janela_sumo(texto):
        return "Janela do SUMO fechada."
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


def perfil_navegador():
    """Pasta de perfil própria do app, para abrir numa instância separada do navegador."""
    return str(Path(tempfile.gettempdir()) / "smart-traffic-light-app-profile")


def comando_navegador(navegador, url, tamanho=TAMANHO_JANELA, perfil=None):
    """Comando para abrir a URL numa janela de aplicativo, sem barras do navegador.

    Usa um perfil próprio: se o navegador já estiver aberto com o perfil normal,
    a janela nova herdaria o tamanho da janela existente e ignoraria --window-size.
    """
    largura, altura = tamanho
    perfil = perfil or perfil_navegador()
    return [
        navegador,
        f"--app={url}",
        f"--window-size={largura},{altura}",
        f"--user-data-dir={perfil}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--disable-features=Translate",
    ]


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
        self.pronto = False
        self.inicio = 0.0
        self.status_rodando = ""

    # -- log / status --

    def _fase(self):
        """idle, starting (abrindo) ou running. Chamar com o lock."""
        if self.processo is None or self.processo.poll() is not None:
            return "idle"
        if not self.pronto and time.monotonic() - self.inicio >= TEMPO_MAX_ABRINDO_S.get(self.tipo, 10.0):
            self.pronto = True
        return "running" if self.pronto else "starting"

    def _log(self, texto):
        for linha in str(texto).rstrip("\n").split("\n"):
            self.logs.append(linha)
        if len(self.logs) > 400:
            del self.logs[:-400]

    def estado(self):
        with self.lock:
            fase = self._fase()
            rodando = fase != "idle"
            if fase == "running":
                self.status = self.status_rodando
            elif fase == "starting":
                self.status = f"Abrindo {self.nome}..."
            return {
                "running": rodando,
                "phase": fase,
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
            self.status_rodando = status
            self.status = f"Abrindo {nome}..."
            self.pronto = False
            self.inicio = time.monotonic()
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
                    if processo is self.processo and not self.pronto and indica_pronto(self.tipo, linha):
                        self.pronto = True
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
        elif nome == "SUMO" and fechou_janela_sumo("".join(self.saida_atual)):
            self.status = "Pronto"
            self.erro = False
            self._log("Janela do SUMO fechada.")
        else:
            self.status = f"{nome} encerrou com erro"
            self.erro = True
            self._log(mensagem_fim(nome, codigo, "".join(self.saida_atual)))
        self.processo = None

    def limpar_erro(self):
        """Dispensa o aviso de erro do rodapé."""
        with self.lock:
            if self.erro:
                self.erro = False
                self.status = "Pronto"
        return {"ok": True}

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
        elif caminho == "/favicon.ico":
            self._servir_asset("favicon.png")
        elif caminho.startswith("/assets/"):
            self._servir_asset(caminho[len("/assets/"):])
        else:
            self._responder(404, {"ok": False, "error": "Não encontrado"})

    def _servir_asset(self, nome):
        arquivo = caminho_asset(nome)
        if arquivo is None:
            self._responder(404, {"ok": False, "error": "Não encontrado"})
            return
        tipo = TIPOS_ASSET.get(arquivo.suffix.lower(), "application/octet-stream")
        self._responder(200, arquivo.read_bytes(), tipo)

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
        elif caminho == "/api/clear-error":
            resultado = self.painel.limpar_erro()
        elif caminho == "/api/shutdown":
            self.painel.janela_fechou()
            resultado = {"ok": True}
        else:
            self._responder(404, {"ok": False, "error": "Não encontrado"})
            return
        self._responder(200 if resultado.get("ok") else 409, resultado)


TIPOS_ASSET = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".webp": "image/webp",
}
PASTA_ASSETS = RAIZ / "assets"


def caminho_asset(nome, pasta=None):
    """Caminho seguro de um arquivo dentro de assets/. Devolve None se inválido ou inexistente."""
    from urllib.parse import unquote

    pasta = Path(pasta or PASTA_ASSETS).resolve()
    nome = unquote(nome or "")
    if not nome or "\\" in nome or nome.startswith("/"):
        return None
    alvo = (pasta / nome).resolve()
    try:
        alvo.relative_to(pasta)
    except ValueError:
        return None
    if not alvo.is_file() or alvo.suffix.lower() not in TIPOS_ASSET:
        return None
    return alvo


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
<link rel="icon" type="image/png" href="/assets/favicon.png">
<style>
  :root {
    --fundo: #f3f4f6;
    --card: #ffffff;
    --borda: rgba(15, 23, 42, 0.08);
    --borda-forte: rgba(15, 23, 42, 0.14);
    --texto: #111827;
    --suave: #6b7280;
    --botao: #18181b;
    --botao-hover: #27272a;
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
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 18px 20px;
    overflow-y: auto;
  }

  .cards {
    flex: 0 0 auto;
    width: 100%;
    max-width: 660px;
    margin: auto;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 14px;
  }
  .card {
    background: var(--card);
    border: 1px solid var(--borda);
    border-radius: 16px;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    padding: 10px 10px 12px;
    display: flex;
    flex-direction: column;
    position: relative;
    min-height: 0;
  }
  .foto {
    width: 100%;
    aspect-ratio: 16 / 10;
    object-fit: cover;
    flex: 0 1 auto;
    min-height: 0;
    transition: height .2s ease;
    border-radius: 10px;
    display: block;
    background: #f3f4f6;
  }
  .linha {
    display: flex; align-items: center; justify-content: space-between;
    gap: 8px; padding: 12px 6px 12px;
    min-height: 52px;
  }
  h2 { margin: 0; font-size: 15px; font-weight: 600; }

  .segmento {
    display: inline-grid; grid-template-columns: 1fr 1fr;
    background: #f3f4f6; border-radius: 999px; padding: 3px; gap: 2px;
  }
  .segmento button {
    border: 0; background: transparent; color: var(--suave);
    font: inherit; font-size: 12.5px; font-weight: 500;
    padding: 4px 12px; border-radius: 999px; cursor: pointer;
    transition: background .15s, color .15s, box-shadow .15s;
  }
  .segmento button:hover { color: var(--texto); }
  .segmento button[aria-checked="true"] {
    background: #fff; color: var(--texto);
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.10), 0 0 0 1px rgba(15, 23, 42, 0.04);
  }

  .icone-botao {
    width: 30px; height: 30px; border: 0; border-radius: 8px;
    background: transparent; display: grid; place-items: center;
    cursor: pointer; transition: background .15s;
  }
  .icone-botao:hover, .icone-botao[aria-expanded="true"] { background: #f3f4f6; }
  .icone-botao svg { width: 17px; height: 17px; stroke: var(--suave); stroke-width: 1.75; fill: none; stroke-linecap: round; stroke-linejoin: round; }
  .icone-botao:hover svg, .icone-botao[aria-expanded="true"] svg { stroke: var(--texto); }

  .acao {
    margin: 0 2px;
    border: 0; border-radius: 10px; background: var(--botao); color: #fff;
    font: inherit; font-size: 13.5px; font-weight: 500;
    padding: 9px 14px; cursor: pointer;
    transition: background .15s, transform .05s;
  }
  .acao:hover:not(:disabled) { background: var(--botao-hover); }
  .acao:disabled { cursor: default; opacity: .55; }
  .acao.abrindo, .acao.em-execucao { opacity: 1; }
  .acao.em-execucao:disabled { background: #3f3f46; }
  .acao .girando, .status .girando {
    display: inline-block; border-radius: 50%; flex: none;
    border: 2px solid rgba(255, 255, 255, 0.35); border-top-color: #fff;
    animation: girar .7s linear infinite; vertical-align: -2px;
  }
  .acao .girando { width: 13px; height: 13px; margin-right: 7px; }
  .status .girando { width: 11px; height: 11px; border-color: rgba(55, 65, 81, 0.2); border-top-color: #374151; }
  @keyframes girar { to { transform: rotate(360deg); } }
  .acao:active { transform: translateY(1px); }
  .acao:focus-visible, .segmento button:focus-visible, .icone-botao:focus-visible, .discreto:focus-visible, .link:focus-visible {
    outline: 2px solid rgba(17, 24, 39, 0.35); outline-offset: 2px;
  }

  .popover {
    position: absolute; bottom: 58px; right: 10px;
    width: 230px;
    background: #fff; border: 1px solid var(--borda-forte); border-radius: 12px;
    box-shadow: 0 10px 30px rgba(15, 23, 42, 0.14), 0 2px 6px rgba(15, 23, 42, 0.06);
    padding: 12px;
    display: grid; gap: 10px;
    opacity: 0; transform: translateY(-4px) scale(.98); pointer-events: none;
    transition: opacity .15s ease, transform .15s ease;
    z-index: 5;
  }
  .popover.aberto { opacity: 1; transform: none; pointer-events: auto; }
  .campo label { display: block; font-size: 12px; color: var(--suave); margin-bottom: 4px; }
  select {
    width: 100%; appearance: none; -webkit-appearance: none;
    font: inherit; font-size: 13px; color: var(--texto);
    background: #fff url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='%236b7280' stroke-width='1.75' stroke-linecap='round' stroke-linejoin='round'><path d='m6 9 6 6 6-6'/></svg>") no-repeat right 9px center;
    border: 1px solid var(--borda-forte); border-radius: 9px;
    padding: 6px 28px 6px 10px; cursor: pointer; outline: none;
  }
  select:focus-visible { border-color: #6b7280; box-shadow: 0 0 0 3px rgba(17, 24, 39, 0.08); }

  .rodape {
    display: none;
    position: fixed; left: 20px; right: 20px; bottom: 14px; z-index: 4;
    align-items: center; justify-content: space-between; gap: 12px;
    padding: 9px 12px 9px 14px;
    background: #fff; border: 1px solid var(--borda); border-radius: 12px;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
  }
  .rodape.visivel { display: flex; }
  .status { display: flex; align-items: center; gap: 8px; color: #374151; font-size: 13px; min-width: 0; }
  .status span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ponto { width: 8px; height: 8px; border-radius: 50%; background: var(--verde); box-shadow: 0 0 0 3px rgba(22, 163, 74, 0.14); flex: none; }
  .rodape.erro { background: #fef2f2; border-color: #fecaca; }
  .rodape.erro .ponto { background: var(--vermelho); box-shadow: 0 0 0 3px rgba(220, 38, 38, 0.12); }
  .rodape.erro .status { color: #991b1b; }
  .acoes-rodape { display: flex; align-items: center; gap: 4px; flex: none; }
  .discreto {
    border: 0; background: transparent; border-radius: 8px;
    font: inherit; font-size: 12.5px; color: var(--suave);
    padding: 5px 10px; cursor: pointer; transition: background .15s, color .15s;
  }
  .discreto:hover { background: rgba(15, 23, 42, 0.06); color: var(--texto); }
  .discreto.parar { color: #b91c1c; background: #fef2f2; }
  .discreto.parar:hover { background: #fee2e2; color: #991b1b; }
  .rodape.erro .discreto.parar { background: #fee2e2; }
  .discreto.fechar-erro { color: #991b1b; font-size: 17px; line-height: 1; padding: 3px 9px 5px; }
  .discreto.fechar-erro:hover { background: #fee2e2; color: #7f1d1d; }

  body.com-status .foto { aspect-ratio: auto; height: 150px; }
  body.com-status.com-saida .foto { height: 64px; }

  .saida {
    display: none;
    position: fixed; left: 20px; right: 20px; bottom: 62px; z-index: 4;
  }
  .saida.aberta { display: block; }
  .saida pre {
    margin: 0; max-height: 120px; overflow: auto;
    background: #fff; border: 1px solid var(--borda); border-radius: 12px;
    padding: 10px 12px;
    font-family: "Cascadia Mono", Consolas, "DejaVu Sans Mono", monospace;
    font-size: 12px; line-height: 1.5; color: #374151;
    white-space: pre-wrap; word-break: break-word;
  }
  [hidden] { display: none !important; }
</style>
</head>
<body>
<main>
  <section class="cards">
    <div class="card">
      <img class="foto" src="/assets/preview-camera.jpg" alt="Câmera com detecção YOLO">
      <div class="linha">
        <h2>Câmera</h2>
        <div class="segmento" role="radiogroup" aria-label="Fonte do vídeo">
          <button role="radio" aria-checked="true" data-modo="demo">Vídeo</button>
          <button role="radio" aria-checked="false" data-modo="webcam">Webcam</button>
        </div>
      </div>
      <button class="acao" id="abrir-camera">Abrir</button>
    </div>

    <div class="card">
      <img class="foto" src="/assets/preview-sumo.jpg" alt="Cruzamento no SUMO">
      <div class="linha">
        <h2>SUMO</h2>
        <button class="icone-botao" id="engrenagem" aria-label="Cenário e controle" aria-expanded="false" title="Cenário e controle">
          <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h0a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v0a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
        </button>
      </div>
      <button class="acao" id="abrir-sumo">Abrir</button>

      <div class="popover" id="popover" role="dialog" aria-label="Cenário e controle">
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
    </div>
  </section>

  <div class="rodape" id="rodape">
    <div class="status"><i class="ponto"></i><span id="status-texto"></span></div>
    <div class="acoes-rodape">
      <button class="discreto" id="ver-saida" hidden>Ver saída</button>
      <button class="discreto parar" id="encerrar" hidden>Encerrar</button>
      <button class="discreto fechar-erro" id="fechar-erro" hidden aria-label="Fechar aviso" title="Fechar aviso">&times;</button>
    </div>
  </div>
  <div class="saida" id="saida"><pre id="log"></pre></div>
</main>

<script>
(function () {
  var modo = "demo";
  var saidaAberta = false;
  var totalLogs = -1;
  var abrindoLocal = null;
  var ultimoEstado = { running: false, error: false, logs: [] };
  var botoes = { camera: "abrir-camera", sumo: "abrir-sumo" };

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

  function abrirPopover(abrir) {
    $("popover").classList.toggle("aberto", abrir);
    $("engrenagem").setAttribute("aria-expanded", abrir ? "true" : "false");
  }
  $("engrenagem").addEventListener("click", function (e) {
    e.stopPropagation();
    abrirPopover(!$("popover").classList.contains("aberto"));
  });
  $("popover").addEventListener("click", function (e) { e.stopPropagation(); });
  document.addEventListener("click", function () { abrirPopover(false); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") abrirPopover(false); });

  function definirSaida(abrir) {
    saidaAberta = abrir;
    $("saida").classList.toggle("aberta", abrir);
    document.body.classList.toggle("com-saida", abrir);
    $("ver-saida").textContent = abrir ? "Ocultar saída" : "Ver saída";
  }
  $("ver-saida").addEventListener("click", function () { definirSaida(!saidaAberta); });

  function comecarAbrindo(tipo) {
    abrindoLocal = tipo;
    pintarBotoes();
  }

  $("abrir-camera").addEventListener("click", function () {
    if ($("abrir-camera").disabled) return;
    comecarAbrindo("camera");
    post("/api/camera", { modo: modo }).then(function (r) {
      if (!r.ok) abrindoLocal = null;
      return atualizar();
    });
  });
  $("abrir-sumo").addEventListener("click", function () {
    if ($("abrir-sumo").disabled) return;
    abrirPopover(false);
    comecarAbrindo("sumo");
    post("/api/sumo", { cenario: $("cenario").value, controle: $("controle").value }).then(function (r) {
      if (!r.ok) abrindoLocal = null;
      return atualizar();
    });
  });
  $("fechar-erro").addEventListener("click", function () {
    definirSaida(false);
    post("/api/clear-error").then(atualizar);
  });
  $("encerrar").addEventListener("click", function () {
    post("/api/stop").then(atualizar);
  });

  function pintarBotoes() {
    var e = ultimoEstado;
    var ativo = e.running ? e.kind : abrindoLocal;
    var abrindo = e.running ? e.phase === "starting" : !!abrindoLocal;
    Object.keys(botoes).forEach(function (tipo) {
      var b = $(botoes[tipo]);
      var meu = ativo === tipo;
      b.disabled = !!ativo;
      b.classList.toggle("abrindo", meu && abrindo);
      b.classList.toggle("em-execucao", meu && !abrindo);
      if (meu && abrindo) b.innerHTML = '<i class="girando" aria-hidden="true"></i>Abrindo...';
      else b.textContent = meu ? "Em execução" : "Abrir";
    });
  }

  function aplicar(e) {
    if (e.running || e.error) abrindoLocal = null;
    ultimoEstado = e;
    pintarBotoes();
    var iniciando = !e.running && !!abrindoLocal && !e.error;
    var mostrar = e.running || e.error || iniciando;
    document.body.classList.toggle("com-status", !!mostrar);
    $("rodape").classList.toggle("visivel", mostrar);
    $("rodape").classList.toggle("erro", !!e.error);
    var ponto = document.querySelector(".status i");
    var abrindoStatus = iniciando || (!e.error && e.running && e.phase === "starting");
    ponto.className = abrindoStatus ? "girando" : "ponto";
    if (iniciando) {
      $("status-texto").textContent = abrindoLocal === "camera" ? "Abrindo Câmera..." : "Abrindo SUMO...";
    } else if (!e.error && e.running) {
      if (e.phase === "starting") {
        $("status-texto").textContent = e.kind === "camera" ? "Abrindo Câmera..." : "Abrindo SUMO...";
      } else {
        $("status-texto").textContent = e.kind === "camera" ? "Rodando Câmera..." : "Rodando SUMO...";
      }
    } else {
      $("status-texto").textContent = e.status_text;
    }
    $("encerrar").hidden = !e.running;
    $("ver-saida").hidden = !e.error;
    $("fechar-erro").hidden = !e.error;
    if (!e.error && saidaAberta) definirSaida(false);

    if (e.logs.length !== totalLogs) {
      totalLogs = e.logs.length;
      var log = $("log");
      log.textContent = e.logs.join("\n");
      log.scrollTop = log.scrollHeight;
    }
  }

  function atualizar() {
    return fetch("/api/status", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(aplicar)
      .catch(function () {});
  }

  atualizar();
  setInterval(atualizar, 700);

  try {
    var alturaIdeal = 360;
    if (window.outerHeight > alturaIdeal + 160 && window.outerWidth > 0) {
      window.resizeTo(700, alturaIdeal);
    }
  } catch (e) {}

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
