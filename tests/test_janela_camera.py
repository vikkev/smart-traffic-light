import cv2
import main


class CvFalso:
    WND_PROP_VISIBLE = 4
    error = cv2.error

    def __init__(self, valor=None, erro=False):
        self.valor = valor
        self.erro = erro

    def getWindowProperty(self, nome, prop):
        if self.erro:
            import cv2
            raise cv2.error("janela destruida")
        return self.valor


def test_janela_fechada_quando_visibilidade_zero():
    assert main.janela_foi_fechada("j", CvFalso(0.0)) is True


def test_janela_fechada_quando_destruida():
    assert main.janela_foi_fechada("j", CvFalso(-1.0)) is True


def test_janela_aberta():
    assert main.janela_foi_fechada("j", CvFalso(1.0)) is False


def test_janela_erro_conta_como_fechada():
    assert main.janela_foi_fechada("j", CvFalso(erro=True)) is True
