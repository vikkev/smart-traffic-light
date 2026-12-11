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


def test_nomes_dos_seletores_cobrem_todas_as_opcoes():
    assert set(app.NOMES_CENARIO) == set(app.CENARIOS_SUMO)
    assert set(app.NOMES_CONTROLE) == set(app.CONTROLES_SUMO)
