from pathlib import Path

import pytest

import app


def test_comando_camera_video_igual_ao_atalho_antigo():
    assert app.comando_camera("video", python="python") == ["python", "main.py", "--mode", "demo", "--resize", "640"]
    assert app.comando_camera(python="python") == ["python", "main.py", "--mode", "demo", "--resize", "640"]


def test_comando_camera_webcam_igual_ao_atalho_antigo():
    assert app.comando_camera("webcam", python="python") == ["python", "main.py", "--mode", "camera"]


def test_comando_camera_fonte_invalida():
    with pytest.raises(ValueError):
        app.comando_camera("rtsp", python="python")


@pytest.mark.parametrize("cenario", app.CENARIOS_SUMO)
@pytest.mark.parametrize("controle", app.CONTROLES_SUMO)
def test_comando_sumo_todos_cenarios_e_controles(cenario, controle):
    assert app.comando_sumo(cenario, controle, python="python") == [
        "python", "-m", "simulacao.demo", "--cenario", cenario, "--controle", controle,
    ]


def test_comando_sumo_padrao_desbalanceado_atuado():
    assert app.comando_sumo(python="python") == [
        "python", "-m", "simulacao.demo", "--cenario", "desbalanceado", "--controle", "atuado",
    ]


def test_comando_sumo_invalido():
    with pytest.raises(ValueError):
        app.comando_sumo("noite", "fixo", python="python")
    with pytest.raises(ValueError):
        app.comando_sumo("pico", "manual", python="python")


def test_cenarios_do_sumo_existem_na_simulacao():
    from simulacao.cenarios import CENARIOS

    assert set(app.CENARIOS_SUMO) == set(CENARIOS.keys())


def test_python_para_filhos_troca_pythonw(tmp_path):
    (tmp_path / "python.exe").write_bytes(b"")
    pythonw = str(tmp_path / "pythonw.exe")
    assert app.python_para_filhos(pythonw) == str(tmp_path / "python.exe")


def test_python_para_filhos_mantem_python_normal():
    assert app.python_para_filhos("/usr/bin/python3") == "/usr/bin/python3"
    assert app.python_para_filhos(r"C:\Python312\python.exe") == r"C:\Python312\python.exe"


def test_python_para_filhos_pythonw_sem_irmao(tmp_path):
    pythonw = str(tmp_path / "pythonw.exe")
    assert app.python_para_filhos(pythonw) == pythonw


def test_comando_instalacao_com_espaco_no_caminho():
    py = r"D:\Projetos Dev\smart-traffic-light\.venv\Scripts\python.exe"
    assert app.comando_instalacao("ultralytics", python=py) == f'"{py}" -m pip install ultralytics'
    assert app.comando_instalacao("-r requirements.txt", python="python") == "python -m pip install -r requirements.txt"


def _projeto(tmp_path, com_modelo=True, com_video=True):
    (tmp_path / "main.py").write_text("")
    (tmp_path / "simulacao").mkdir()
    (tmp_path / "simulacao" / "demo.py").write_text("")
    (tmp_path / "samples").mkdir()
    if com_modelo:
        (tmp_path / "yolov8s.pt").write_bytes(b"")
    if com_video:
        (tmp_path / "samples" / "semaforo.mp4").write_bytes(b"")
    return tmp_path


def test_verificar_camera_tudo_ok(tmp_path):
    raiz = _projeto(tmp_path)
    assert app.verificar_camera(raiz, "video", modulos=lambda m: True) == []


def test_verificar_camera_sem_ultralytics(tmp_path):
    raiz = _projeto(tmp_path)
    problemas = app.verificar_camera(raiz, "video", modulos=lambda m: m != "ultralytics")
    assert len(problemas) == 1
    assert "ultralytics" in problemas[0]
    assert "-m pip install ultralytics" in problemas[0]


def test_verificar_camera_sem_opencv(tmp_path):
    raiz = _projeto(tmp_path)
    problemas = app.verificar_camera(raiz, "webcam", modulos=lambda m: m != "cv2")
    assert any("pip install -r requirements.txt" in p for p in problemas)


def test_verificar_camera_sem_modelo_e_sem_video(tmp_path):
    raiz = _projeto(tmp_path, com_modelo=False, com_video=False)
    problemas = app.verificar_camera(raiz, "video", modulos=lambda m: True)
    assert any("yolov8s.pt" in p for p in problemas)
    assert any("semaforo.mp4" in p for p in problemas)
    # webcam não depende do vídeo de exemplo
    problemas = app.verificar_camera(raiz, "webcam", modulos=lambda m: True)
    assert not any("semaforo.mp4" in p for p in problemas)


def test_verificar_sumo_tudo_ok(tmp_path):
    raiz = _projeto(tmp_path)
    assert app.verificar_sumo(raiz, modulos=lambda m: True, sumo_gui=lambda: True) == []


def test_verificar_sumo_sem_sumo(tmp_path, monkeypatch):
    monkeypatch.delenv("SUMO_HOME", raising=False)
    raiz = _projeto(tmp_path)
    problemas = app.verificar_sumo(raiz, modulos=lambda m: m not in ("traci", "sumo"), sumo_gui=lambda: False)
    assert len(problemas) == 1
    assert "pip install eclipse-sumo" in problemas[0]


def test_verificar_sumo_sem_sumo_gui(tmp_path):
    raiz = _projeto(tmp_path)
    problemas = app.verificar_sumo(raiz, modulos=lambda m: True, sumo_gui=lambda: False)
    assert len(problemas) == 1
    assert "sumo-gui" in problemas[0]


def test_mensagem_fim():
    assert app.mensagem_fim("Câmera", 0) == "Câmera encerrada."
    assert app.mensagem_fim("SUMO", 0) == "SUMO encerrado."
    msg = app.mensagem_fim("Câmera", 1, "ModuleNotFoundError: No module named 'ultralytics'")
    assert "pip install ultralytics" in msg
    msg = app.mensagem_fim("SUMO", 1, "ModuleNotFoundError: No module named 'traci'")
    assert "eclipse-sumo" in msg


def test_atalho_unico_no_windows():
    raiz = Path(app.RAIZ)
    assert (raiz / "iniciar.bat").exists()
    assert not (raiz / "iniciar-camera.bat").exists()
    assert not (raiz / "iniciar-sumo.bat").exists()
    dados = (raiz / "iniciar.bat").read_bytes()
    assert b"app.py" in dados
    assert b"\r\n" in dados


def test_resumo_sumo_padrao():
    assert app.resumo_sumo() == "Cenário desbalanceado · Controle atuado"
    assert app.resumo_sumo("pico", "fixo") == "Cenário pico · Controle fixo"



import json
import threading
import urllib.error
import urllib.request


def _pedir(url, dados=None):
    if dados is None:
        req = urllib.request.Request(url)
    else:
        req = urllib.request.Request(
            url, data=json.dumps(dados).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST",
        )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as erro:
        return erro.code, erro.read().decode("utf-8")


class ServidorTeste:
    def __enter__(self):
        self.servidor, self.painel = app.criar_servidor(0)
        self.painel.fechar_ao_sair_da_janela = False
        self.thread = threading.Thread(target=self.servidor.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.servidor.server_address[1]}"
        return self

    def __exit__(self, *args):
        self.painel.encerrar()
        self.servidor.shutdown()
        self.servidor.server_close()


def test_rota_pagina_inicial():
    with ServidorTeste() as s:
        codigo, corpo = _pedir(s.base + "/")
        assert codigo == 200
        assert "Semáforo Inteligente" in corpo
        assert "preview-sumo.jpg" in corpo
        assert "http://" not in corpo.replace("http://www.w3.org", "")  # sem CDN externo


def test_rota_status_inicial():
    with ServidorTeste() as s:
        codigo, corpo = _pedir(s.base + "/api/status")
        estado = json.loads(corpo)
        assert codigo == 200
        assert estado["running"] is False
        assert estado["status_text"] == "Pronto"
        assert estado["error"] is False
        assert estado["logs"] == []


def test_rota_camera_modo_invalido():
    with ServidorTeste() as s:
        codigo, corpo = _pedir(s.base + "/api/camera", {"modo": "rtsp"})
        assert codigo == 409
        assert json.loads(corpo)["ok"] is False


def test_rota_sumo_opcao_invalida():
    with ServidorTeste() as s:
        codigo, corpo = _pedir(s.base + "/api/sumo", {"cenario": "noite", "controle": "fixo"})
        assert codigo == 409


def test_rota_camera_avisa_quando_falta_dependencia(monkeypatch):
    monkeypatch.setattr(app, "verificar_camera", lambda raiz, fonte: ["Falta a biblioteca ultralytics (o YOLO)."])
    with ServidorTeste() as s:
        codigo, corpo = _pedir(s.base + "/api/camera", {"modo": "demo"})
        assert codigo == 409
        estado = json.loads(_pedir(s.base + "/api/status")[1])
        assert estado["error"] is True
        assert estado["status_text"] == "Não foi possível abrir a Câmera"
        assert any("ultralytics" in linha for linha in estado["logs"])


def test_rotas_camera_e_stop_com_processo_falso(monkeypatch, tmp_path):
    import sys

    monkeypatch.setattr(app, "verificar_camera", lambda raiz, fonte: [])
    monkeypatch.setattr(
        app, "comando_camera",
        lambda fonte="video", python=None: [sys.executable, "-c", "import time; print('oi', flush=True); time.sleep(30)"],
    )
    with ServidorTeste() as s:
        codigo, corpo = _pedir(s.base + "/api/camera", {"modo": "webcam"})
        assert codigo == 200
        estado = json.loads(_pedir(s.base + "/api/status")[1])
        assert estado["running"] is True
        assert estado["kind"] == "camera"
        assert estado["phase"] == "starting"
        assert estado["status_text"] == "Abrindo Câmera..."
        # não abre outro enquanto roda
        codigo, _ = _pedir(s.base + "/api/sumo", {})
        assert codigo == 409
        codigo, corpo = _pedir(s.base + "/api/stop", {})
        assert codigo == 200
        assert json.loads(corpo)["stopped"] is True
        for _ in range(50):
            estado = json.loads(_pedir(s.base + "/api/status")[1])
            if not estado["running"]:
                break
            import time
            time.sleep(0.1)
        assert estado["running"] is False
        assert estado["status_text"] == "Pronto"


def test_rota_sumo_com_processo_falso(monkeypatch):
    import sys

    monkeypatch.setattr(app, "verificar_sumo", lambda raiz: [])
    chamadas = []

    def falso(cenario, controle, python=None):
        chamadas.append((cenario, controle))
        return [sys.executable, "-c", "import time; time.sleep(30)"]

    monkeypatch.setattr(app, "comando_sumo", falso)
    with ServidorTeste() as s:
        codigo, _ = _pedir(s.base + "/api/sumo", {"cenario": "pico", "controle": "fixo"})
        assert codigo == 200
        assert chamadas == [("pico", "fixo")]
        estado = json.loads(_pedir(s.base + "/api/status")[1])
        assert estado["kind"] == "sumo"
        assert estado["phase"] == "starting"
        assert estado["status_text"] == "Abrindo SUMO..."


def test_rota_inexistente():
    with ServidorTeste() as s:
        assert _pedir(s.base + "/nada")[0] == 404
        assert _pedir(s.base + "/api/nada", {})[0] == 404


def test_shutdown_ignorado_com_no_browser():
    with ServidorTeste() as s:
        assert _pedir(s.base + "/api/shutdown", {})[0] == 200
        assert s.painel.timer_fechamento is None


def test_encontrar_navegador_windows_pastas_padrao():
    ambiente = {
        "ProgramFiles": r"C:\Program Files",
        "ProgramFiles(x86)": r"C:\Program Files (x86)",
        "LocalAppData": r"C:\Users\vini\AppData\Local",
    }
    edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    achado = app.encontrar_navegador(ambiente, existe=lambda c: c in (edge, chrome), qual=lambda n: None, sistema="nt")
    assert achado == edge
    brave = r"C:\Users\vini\AppData\Local\BraveSoftware\Brave-Browser\Application\brave.exe"
    achado = app.encontrar_navegador(ambiente, existe=lambda c: c in (brave, chrome), qual=lambda n: None, sistema="nt")
    assert achado == brave
    assert app.encontrar_navegador(ambiente, existe=lambda c: False, qual=lambda n: None, sistema="nt") is None


def test_encontrar_navegador_windows_pelo_path():
    achado = app.encontrar_navegador({}, existe=lambda c: False,
                                     qual=lambda n: r"C:\bin\chrome.exe" if n == "chrome.exe" else None, sistema="nt")
    assert achado == r"C:\bin\chrome.exe"


def test_comando_navegador_modo_app():
    cmd = app.comando_navegador(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "http://127.0.0.1:5000/")
    assert cmd[1] == "--app=http://127.0.0.1:5000/"
    assert cmd[2].startswith("--window-size=")
    assert cmd[2] == "--window-size=700,360"
    perfil = [c for c in cmd if c.startswith("--user-data-dir=")]
    assert len(perfil) == 1
    assert perfil[0].endswith("smart-traffic-light-app-profile")
    assert "--no-first-run" in cmd
    assert "--no-default-browser-check" in cmd
    assert "--disable-extensions" in cmd


def test_perfil_navegador_na_pasta_temporaria():
    import tempfile

    assert app.perfil_navegador() == str(Path(tempfile.gettempdir()) / "smart-traffic-light-app-profile")


def test_rota_assets_imagens():
    with ServidorTeste() as s:
        for nome, tipo in (("app-icon.png", "image/png"), ("favicon.png", "image/png"),
                           ("preview-camera.jpg", "image/jpeg"), ("preview-sumo.jpg", "image/jpeg")):
            req = urllib.request.Request(s.base + "/assets/" + nome)
            with urllib.request.urlopen(req, timeout=10) as resp:
                assert resp.status == 200
                assert resp.headers["Content-Type"] == tipo
                assert len(resp.read()) > 500
        with urllib.request.urlopen(s.base + "/favicon.ico", timeout=10) as resp:
            assert resp.status == 200
            assert resp.headers["Content-Type"] == "image/png"


def test_rota_assets_bloqueia_path_traversal():
    with ServidorTeste() as s:
        for caminho in ("/assets/../app.py", "/assets/..%2fapp.py", "/assets/%2e%2e/app.py",
                        "/assets/..%5capp.py", "/assets/nada.png", "/assets/"):
            codigo, corpo = _pedir(s.base + caminho)
            assert codigo == 404, caminho
            assert "Semáforo Inteligente - painel" not in corpo


def test_caminho_asset_seguro(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "a.png").write_bytes(b"x")
    (tmp_path / "segredo.txt").write_text("x")
    pasta = tmp_path / "assets"
    assert app.caminho_asset("a.png", pasta) == (pasta / "a.png").resolve()
    assert app.caminho_asset("../segredo.txt", pasta) is None
    assert app.caminho_asset("../segredo.png", pasta) is None
    assert app.caminho_asset("a.txt", pasta) is None


def test_pagina_enxuta_com_imagens():
    assert "<header" not in app.PAGINA
    assert "<h1" not in app.PAGINA
    assert "<title>Semáforo Inteligente</title>" in app.PAGINA
    assert "/assets/favicon.png" in app.PAGINA
    assert "/assets/preview-camera.jpg" in app.PAGINA
    assert "/assets/preview-sumo.jpg" in app.PAGINA
    assert 'rel="icon"' in app.PAGINA
    assert "Escolha o que deseja abrir" not in app.PAGINA
    assert "Personalizar cenário e controle" not in app.PAGINA


def test_demo_fecha_limpo_quando_usuario_fecha_sumo(monkeypatch, capsys):
    from simulacao import demo

    class FatalTraCIError(Exception):
        pass

    def cair(*a, **k):
        raise FatalTraCIError("Connection closed by SUMO.")

    monkeypatch.setattr(demo, "rodar", cair)
    assert demo.main(["--cenario", "desbalanceado", "--controle", "atuado"]) == 0
    assert "Janela do SUMO fechada." in capsys.readouterr().out


def test_demo_mantem_outros_erros(monkeypatch):
    from simulacao import demo

    def cair(*a, **k):
        raise RuntimeError("outra falha qualquer")

    monkeypatch.setattr(demo, "rodar", cair)
    with pytest.raises(RuntimeError):
        demo.main([])


def test_janela_fechada_pelo_usuario_detecta_mensagens():
    from simulacao import demo

    assert demo.janela_fechada_pelo_usuario(Exception("Connection closed by SUMO."))
    assert not demo.janela_fechada_pelo_usuario(Exception("algo diferente"))


def test_mensagem_fim_sumo_fechado_nao_e_erro():
    saida = "Traceback...\ntraci.exceptions.FatalTraCIError: Connection closed by SUMO.\n"
    assert app.fechou_janela_sumo(saida)
    assert app.mensagem_fim("SUMO", 1, saida) == "Janela do SUMO fechada."


def _esperar_fim(s):
    import time

    for _ in range(80):
        estado = json.loads(_pedir(s.base + "/api/status")[1])
        if not estado["running"]:
            return estado
        time.sleep(0.1)
    return estado


def test_painel_sumo_fechado_pelo_usuario_sem_erro(monkeypatch):
    import sys

    monkeypatch.setattr(app, "verificar_sumo", lambda raiz: [])
    codigo = (
        "import sys; print('Abrindo sumo-gui'); "
        "print('traci.exceptions.FatalTraCIError: Connection closed by SUMO.'); sys.exit(1)"
    )
    monkeypatch.setattr(app, "comando_sumo", lambda c, k, python=None: [sys.executable, "-c", codigo])
    with ServidorTeste() as s:
        assert _pedir(s.base + "/api/sumo", {})[0] == 200
        estado = _esperar_fim(s)
        assert estado["running"] is False
        assert estado["error"] is False
        assert estado["status_text"] == "Pronto"


def test_painel_sumo_erro_real_continua_erro(monkeypatch):
    import sys

    monkeypatch.setattr(app, "verificar_sumo", lambda raiz: [])
    monkeypatch.setattr(app, "comando_sumo", lambda c, k, python=None: [sys.executable, "-c", "import sys; print('boom'); sys.exit(1)"])
    with ServidorTeste() as s:
        assert _pedir(s.base + "/api/sumo", {})[0] == 200
        estado = _esperar_fim(s)
        assert estado["error"] is True


def test_rota_clear_error_dispensa_banner(monkeypatch):
    monkeypatch.setattr(app, "verificar_camera", lambda raiz, fonte: ["Falta a biblioteca ultralytics (o YOLO)."])
    with ServidorTeste() as s:
        assert _pedir(s.base + "/api/camera", {"modo": "demo"})[0] == 409
        estado = json.loads(_pedir(s.base + "/api/status")[1])
        assert estado["error"] is True
        codigo, corpo = _pedir(s.base + "/api/clear-error", {})
        assert codigo == 200
        for _ in range(3):
            estado = json.loads(_pedir(s.base + "/api/status")[1])
            assert estado["error"] is False
            assert estado["status_text"] == "Pronto"
        pagina = _pedir(s.base + "/")[1]
        assert 'id="fechar-erro"' in pagina
        assert "/api/clear-error" in pagina


def _esperar_fase(s, fase, tentativas=60):
    import time
    estado = {}
    for _ in range(tentativas):
        estado = json.loads(_pedir(s.base + "/api/status")[1])
        if estado["phase"] == fase:
            break
        time.sleep(0.1)
    return estado


def test_camera_starting_running_idle(monkeypatch):
    import sys

    monkeypatch.setattr(app, "verificar_camera", lambda raiz, fonte: [])
    monkeypatch.setattr(
        app, "comando_camera",
        lambda fonte="video", python=None: [
            sys.executable, "-c",
            "import time; time.sleep(1.0); print('Iniciando sistema com mode=demo', flush=True); time.sleep(30)",
        ],
    )
    with ServidorTeste() as s:
        assert json.loads(_pedir(s.base + "/api/status")[1])["phase"] == "idle"
        _pedir(s.base + "/api/camera", {"modo": "demo"})
        estado = json.loads(_pedir(s.base + "/api/status")[1])
        assert estado["phase"] == "starting"
        assert estado["status_text"] == "Abrindo Câmera..."
        estado = _esperar_fase(s, "running")
        assert estado["phase"] == "running"
        assert estado["status_text"] == "Rodando Câmera (Vídeo de exemplo)"
        _pedir(s.base + "/api/stop", {})
        estado = _esperar_fase(s, "idle")
        assert estado["phase"] == "idle"
        assert estado["running"] is False


def test_sumo_starting_vira_running_pela_saida(monkeypatch):
    import sys

    monkeypatch.setattr(app, "verificar_sumo", lambda raiz: [])
    monkeypatch.setattr(
        app, "comando_sumo",
        lambda cenario, controle, python=None: [
            sys.executable, "-c",
            "import time; time.sleep(0.5); print('Abrindo sumo-gui: pico / fixo', flush=True); time.sleep(30)",
        ],
    )
    with ServidorTeste() as s:
        _pedir(s.base + "/api/sumo", {"cenario": "pico", "controle": "fixo"})
        assert json.loads(_pedir(s.base + "/api/status")[1])["phase"] == "starting"
        estado = _esperar_fase(s, "running")
        assert estado["status_text"] == "Rodando SUMO (pico, fixo)"
        _pedir(s.base + "/api/stop", {})


def test_fallback_de_tempo_vira_running(monkeypatch):
    import sys
    import time

    monkeypatch.setattr(app, "verificar_sumo", lambda raiz: [])
    monkeypatch.setattr(
        app, "comando_sumo",
        lambda cenario, controle, python=None: [sys.executable, "-c", "import time; time.sleep(30)"],
    )
    monkeypatch.setitem(app.TEMPO_MAX_ABRINDO_S, "sumo", 0.3)
    with ServidorTeste() as s:
        _pedir(s.base + "/api/sumo", {})
        assert json.loads(_pedir(s.base + "/api/status")[1])["phase"] == "starting"
        time.sleep(0.5)
        estado = json.loads(_pedir(s.base + "/api/status")[1])
        assert estado["phase"] == "running"
        _pedir(s.base + "/api/stop", {})


def test_indica_pronto():
    assert app.indica_pronto("camera", "Iniciando sistema com mode=demo")
    assert app.indica_pronto("camera", "Linha de contagem: origem=preset")
    assert not app.indica_pronto("camera", "Fonte aberta: samples/semaforo.mp4")
    assert app.indica_pronto("sumo", "Abrindo sumo-gui: pico / fixo")
    assert not app.indica_pronto("sumo", "oi")
    assert app.TEMPO_MAX_ABRINDO_S == {"camera": 10.0, "sumo": 2.0}


def test_pagina_tem_loading():
    pagina = app.PAGINA
    assert "Abrindo..." in pagina
    assert "Em execução" in pagina
    assert "@keyframes girar" in pagina
    assert 'class="girando"' in pagina
    assert "Abrindo Câmera..." in pagina
    assert "Abrindo SUMO..." in pagina
    assert 'comecarAbrindo("camera")' in pagina
    assert 'comecarAbrindo("sumo")' in pagina
    assert "b.disabled = !!ativo;" in pagina
