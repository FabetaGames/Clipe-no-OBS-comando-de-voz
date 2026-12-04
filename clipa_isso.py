"""
FBT Clipa Isso - comando de voz para o OBS Studio.

Ouve o microfone (offline, com Vosk) e, quando você diz a frase de comando,
manda o OBS salvar o Replay Buffer via OBS WebSocket.

Normalmente é iniciado pelo script "clipa_isso.lua" de dentro do OBS.
Também pode ser rodado à mão:
    python clipa_isso.py                 # roda com janela (para testar)
    python clipa_isso.py --microfones    # lista os microfones disponíveis
    python clipa_isso.py --teste         # mostra tudo o que for reconhecido
"""

import argparse
from array import array
import difflib
import json
import logging
import os
import queue
import socket
import sys
import threading
import time
import unicodedata
import urllib.request
import zipfile

PASTA = os.path.dirname(os.path.abspath(__file__))
ARQ_CONFIG = os.path.join(PASTA, "config.json")
ARQ_OPCOES = os.path.join(PASTA, "opcoes.json")        # escrito pelo script do OBS
ARQ_ATIVO = os.path.join(PASTA, ".ativo")              # existe enquanto o OBS quer o comando ligado
ARQ_MICS = os.path.join(PASTA, "microfones.txt")       # lido pelo script do OBS
ARQ_LOG = os.path.join(PASTA, "clipa_isso.log")
URL_MODELO = "https://alphacephei.com/vosk/models/vosk-model-small-pt-0.3.zip"
PORTA_TRAVA = 47653                                     # impede duas cópias rodando

LIMIAR_SOM = 300        # pico (de 32767) acima do qual consideramos que chegou som
SILENCIO_AVISO = 30     # segundos só de silêncio até avisar no log


def pico(dados: bytes) -> int:
    amostras = array("h")
    amostras.frombytes(dados[: len(dados) // 2 * 2])
    return max((abs(x) for x in amostras), default=0)


# A biblioteca do OBS imprime o erro inteiro quando o OBS está fechado; nós já avisamos com uma linha.
logging.getLogger("obsws_python").setLevel(logging.CRITICAL)


# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------
def limpar(texto: str) -> str:
    """Minúsculas e sem pontuação (mantém acentos)."""
    texto = "".join(c if c.isalnum() or c.isspace() else " " for c in texto.lower())
    return " ".join(texto.split())


def normalizar(texto: str) -> str:
    """Como limpar(), mas também sem acentos (para comparar)."""
    texto = unicodedata.normalize("NFD", limpar(texto))
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def log(msg: str) -> None:
    print(time.strftime("[%H:%M:%S] ") + msg, flush=True)


def bip(ativo: bool, freq: int = 1200, dur: int = 120) -> None:
    if ativo and sys.platform == "win32":
        import winsound
        threading.Thread(target=winsound.Beep, args=(freq, dur), daemon=True).start()


def carregar_config() -> dict:
    with open(ARQ_CONFIG, encoding="utf-8") as f:
        cfg = json.load(f)
    # Opções escolhidas no painel do OBS têm prioridade.
    if os.path.exists(ARQ_OPCOES):
        try:
            with open(ARQ_OPCOES, encoding="utf-8") as f:
                opcoes = json.load(f)
            for chave in ("frases", "microfone", "bip"):
                if opcoes.get(chave) not in (None, []):
                    cfg[chave] = opcoes[chave]
        except (OSError, ValueError):
            pass  # arquivo sendo escrito neste instante; lê na próxima
    return cfg


def assinatura_config() -> tuple:
    return tuple(os.path.getmtime(p) if os.path.exists(p) else 0 for p in (ARQ_CONFIG, ARQ_OPCOES))


def garantir_modelo(pasta_modelo: str) -> None:
    """Baixa o modelo pequeno em português (~31 MB) se ainda não existir."""
    if os.path.isdir(pasta_modelo) and os.listdir(pasta_modelo):
        return
    log("Modelo de voz não encontrado. Baixando (~31 MB, só na primeira vez)...")
    zip_path = os.path.join(PASTA, "modelo.zip")
    urllib.request.urlretrieve(URL_MODELO, zip_path)
    with zipfile.ZipFile(zip_path) as z:
        raiz = z.namelist()[0].split("/")[0]
        z.extractall(PASTA)
    os.remove(zip_path)
    os.rename(os.path.join(PASTA, raiz), pasta_modelo)
    log("Modelo pronto.")


def travar_instancia():
    """Retorna um socket se esta for a única cópia rodando; senão None."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", PORTA_TRAVA))
        return s
    except OSError:
        s.close()
        return None


# --------------------------------------------------------------------------
# Microfones
# --------------------------------------------------------------------------
def microfones(sd) -> list:
    """Lista (índice, nome) dos microfones do sistema de áudio padrão, sem repetir."""
    try:
        api = sd.query_devices(kind="input")["hostapi"]
    except Exception:
        api = None
    lista, vistos = [], set()
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0 and (api is None or d["hostapi"] == api):
            if d["name"] not in vistos:
                vistos.add(d["name"])
                lista.append((i, d["name"]))
    return lista


def salvar_lista_microfones(sd) -> None:
    try:
        with open(ARQ_MICS, "w", encoding="utf-8") as f:
            f.write("\n".join(nome for _, nome in microfones(sd)))
    except OSError:
        pass


def achar_microfone(sd, escolha):
    if escolha is None or escolha == "":
        return None
    if isinstance(escolha, int):
        return escolha
    mics = microfones(sd)
    for i, nome in mics:
        if nome == escolha:
            return i
    for i, nome in mics:
        if str(escolha).lower() in nome.lower():
            return i
    log(f"Microfone '{escolha}' não encontrado; usando o padrão.")
    return None


# --------------------------------------------------------------------------
# OBS
# --------------------------------------------------------------------------
class OBS:
    def __init__(self, cfg: dict, ligar_buffer: bool):
        self.cfg = cfg
        self.ligar_buffer = ligar_buffer
        self.cliente = None
        self._ult_ping = 0.0
        self._ultimo_ok = time.time()

    def conectar(self, silencioso: bool = False) -> bool:
        import obsws_python as obs
        try:
            self.cliente = obs.ReqClient(
                host=self.cfg.get("host", "localhost"),
                port=self.cfg.get("port", 4455),
                password=self.cfg.get("password", ""),
                timeout=3,
            )
        except Exception as e:
            self.cliente = None
            if not silencioso:
                log(f"Não consegui conectar ao OBS ({e}). O WebSocket está ligado?")
            return False
        log("Conectado ao OBS.")
        self.verificar_buffer()
        return True

    def verificar_buffer(self) -> None:
        try:
            if self.cliente.get_replay_buffer_status().output_active:
                log("Replay Buffer está ativo.")
            elif self.ligar_buffer:
                self.cliente.start_replay_buffer()
                log("Replay Buffer estava desligado: liguei.")
            else:
                log("ATENÇÃO: o Replay Buffer está desligado no OBS.")
        except Exception as e:
            log(f"Não consegui verificar o Replay Buffer ({e}). Ele está habilitado em Configurações → Saída?")

    def salvar_replay(self) -> bool:
        for _ in range(2):
            if self.cliente is None and not self.conectar():
                return False
            try:
                self.cliente.save_replay_buffer()
                return True
            except Exception as e:
                log(f"Falha ao salvar ({e}).")
                self.cliente = None  # força reconectar na próxima tentativa
        return False

    def vivo(self) -> bool:
        """Checa a cada 10 s se o OBS ainda responde; False após 60 s sem resposta."""
        agora = time.time()
        if agora - self._ult_ping < 10:
            return True
        self._ult_ping = agora
        if self.cliente is None:
            ok = self.conectar(silencioso=True)
        else:
            try:
                self.cliente.get_version()
                ok = True
            except Exception:
                self.cliente = None
                ok = False
        if ok:
            self._ultimo_ok = agora
        return agora - self._ultimo_ok < 60


# --------------------------------------------------------------------------
# Reconhecimento de voz
# --------------------------------------------------------------------------
class Detector:
    def __init__(self, modelo, taxa: int, frases: list, similaridade: float, teste: bool):
        from vosk import KaldiRecognizer

        self.frases = [normalizar(f) for f in frases if normalizar(f)]
        self.similaridade = similaridade
        self.teste = teste

        # Modo leve: o reconhecedor só tenta ouvir as frases de comando
        # (menos CPU, menos falso positivo). Precisa que o modelo conheça as palavras.
        gramatica = [limpar(f) for f in frases if limpar(f)]
        procurar = getattr(modelo, "vosk_model_find_word", None) or getattr(modelo, "find_word", None)
        if procurar is None:  # versão do Vosk sem essa função: usa o modo livre, que sempre funciona
            desconhecidas = ["(não foi possível verificar)"]
        else:
            desconhecidas = sorted({p for f in gramatica for p in f.split() if procurar(p) == -1})
        if gramatica and not desconhecidas and not teste:
            self.rec = KaldiRecognizer(modelo, taxa, json.dumps(gramatica + ["[unk]"], ensure_ascii=False))
            log(f"Modo leve ativo. Frases: {', '.join(gramatica)}")
        else:
            self.rec = KaldiRecognizer(modelo, taxa)
            if desconhecidas and not teste:
                log(f"Modo livre (palavras fora do vocabulário: {', '.join(desconhecidas)}). Frases: {', '.join(gramatica)}")

    def semelhanca(self, texto: str) -> float:
        """0 a 1: o quanto o texto ouvido se parece com alguma frase de comando.

        Compara sem espaços e com trechos de tamanhos vizinhos, porque o modelo
        costuma separar palavras que não conhece ("clipa isso" -> "clip a isso").
        """
        t = normalizar(texto)
        if not t or t == "unk":
            return 0.0
        palavras = t.split()
        melhor = 0.0
        for frase in self.frases:
            if frase in t:
                return 1.0
            alvo = frase.replace(" ", "")
            n = len(frase.split())
            for tam in range(max(1, n - 1), n + 2):
                for i in range(max(1, len(palavras) - tam + 1)):
                    trecho = "".join(palavras[i:i + tam])
                    melhor = max(melhor, difflib.SequenceMatcher(None, trecho, alvo).ratio())
        return melhor

    def bateu(self, texto: str) -> bool:
        return self.semelhanca(texto) >= self.similaridade

    def processar(self, dados: bytes) -> bool:
        """Retorna True se o comando foi dito neste pedaço de áudio."""
        final = self.rec.AcceptWaveform(dados)
        if final:
            texto = json.loads(self.rec.Result()).get("text", "")
            if self.teste and texto:
                log(f"ouvi: {texto}")
        else:
            texto = json.loads(self.rec.PartialResult()).get("partial", "")
        nota = self.semelhanca(texto)
        if nota >= self.similaridade:
            self.rec.Reset()
            return True
        if final and nota >= 0.72 and not self.teste:
            # Ajuda a entender por que não disparou, sem gravar tudo o que é falado
            log(f"Quase: ouvi \"{texto}\" ({nota:.0%} parecido)")
        return False


# --------------------------------------------------------------------------
# Principal
# --------------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser(description="Comando de voz para salvar replay no OBS")
    ap.add_argument("--microfones", action="store_true", help="lista os microfones e sai")
    ap.add_argument("--teste", action="store_true", help="mostra tudo o que for reconhecido")
    ap.add_argument("--obs", action="store_true", help="modo iniciado pelo OBS (sem janela)")
    args = ap.parse_args()

    if args.obs:
        # Sem janela: tudo vai para clipa_isso.log
        if os.path.exists(ARQ_LOG) and os.path.getsize(ARQ_LOG) > 1_000_000:
            os.remove(ARQ_LOG)
        sys.stdout = sys.stderr = open(ARQ_LOG, "a", encoding="utf-8", buffering=1)

    import sounddevice as sd

    if args.microfones:
        for i, nome in microfones(sd):
            print(f"{i:3d}: {nome}")
        salvar_lista_microfones(sd)
        return

    if args.teste:
        # O teste pode rodar junto com a cópia do OBS: só mostra o que entende, não salva clipe.
        log("MODO TESTE: fale perto do microfone. Aqui só mostro o que entendi; nenhum clipe é salvo.")
        log("Para fechar, feche esta janela ou aperte Ctrl+C.")
    else:
        trava = travar_instancia()
        if trava is None:
            log("Já existe uma cópia rodando (provavelmente aberta pelo OBS). Saindo.")
            return

    salvar_lista_microfones(sd)
    cfg = carregar_config()
    pasta_modelo = os.path.join(PASTA, cfg.get("modelo_vosk", "modelo"))
    garantir_modelo(pasta_modelo)

    from vosk import Model, SetLogLevel
    SetLogLevel(-1)
    modelo = Model(pasta_modelo)

    obs = OBS(cfg.get("obs", {}), cfg.get("ligar_replay_buffer_automaticamente", True))
    if not args.teste:
        obs.conectar(silencioso=args.obs)
    ultimo_clipe = 0.0

    while True:  # cada volta = (re)carregar configuração
        cfg = carregar_config()
        assinatura = assinatura_config()
        intervalo = cfg.get("intervalo_minimo_segundos", 5)
        tocar_bip = cfg.get("bip", True)
        try:
            mic = achar_microfone(sd, cfg.get("microfone"))
            info = sd.query_devices(mic, "input")
            taxa = int(info["default_samplerate"])
            detector = Detector(modelo, taxa, cfg["frases"],
                                cfg.get("similaridade_minima", 0.8), args.teste)
            fila: queue.Queue = queue.Queue()

            def callback(dados, frames, tempo, status):
                fila.put(bytes(dados))

            with sd.RawInputStream(samplerate=taxa, blocksize=taxa // 4, device=mic,
                                   dtype="int16", channels=1, callback=callback):
                log(f"Ouvindo: {info['name']}")
                prox_checagem = time.time() + 1
                ultimo_dado = ultimo_som = time.time()
                pico_seg, avisou = 0, False
                while True:
                    try:
                        dados = fila.get(timeout=0.5)
                    except queue.Empty:
                        dados = None

                    # Medidor de volume: descobre microfone errado/mudo/bloqueado
                    if dados:
                        ultimo_dado = time.time()
                        p = pico(dados)
                        pico_seg = max(pico_seg, p)
                        if p > LIMIAR_SOM:
                            ultimo_som = ultimo_dado
                            if avisou:
                                log("Som chegando do microfone de novo.")
                                avisou = False

                    if dados and detector.processar(dados):
                        if args.teste:
                            log(">>> COMANDO RECONHECIDO! (no teste o clipe não é salvo)")
                            bip(tocar_bip)
                            continue
                        agora = time.time()
                        if agora - ultimo_clipe >= intervalo:
                            ultimo_clipe = agora
                            log("Comando reconhecido! Salvando replay...")
                            if obs.salvar_replay():
                                log("Clipe salvo ✔")
                                bip(tocar_bip)
                            else:
                                bip(tocar_bip, 400, 300)

                    if time.time() >= prox_checagem:
                        prox_checagem = time.time() + 1
                        agora = time.time()
                        if args.teste:
                            nivel = min(20, pico_seg * 20 // 8000)
                            print(f"   volume do microfone: [{'#' * nivel}{'.' * (20 - nivel)}]", flush=True)
                        pico_seg = 0
                        if not avisou and agora - ultimo_dado > 10:
                            log("AVISO: o microfone não está mandando áudio nenhum. Ele está conectado?")
                            avisou = True
                        elif not avisou and agora - ultimo_som > SILENCIO_AVISO:
                            log(f"AVISO: só chega silêncio do microfone há {SILENCIO_AVISO} s. "
                                "Confira se é o microfone certo e se o Windows deixa aplicativos "
                                "da área de trabalho usarem o microfone "
                                "(Configurações → Privacidade e segurança → Microfone).")
                            avisou = True
                        if args.obs and not os.path.exists(ARQ_ATIVO):
                            log("Desativado pelo OBS. Encerrando.")
                            return
                        if args.obs and not obs.vivo():
                            log("O OBS não responde há 60 s. Encerrando.")
                            return
                        if assinatura_config() != assinatura:
                            log("Configuração alterada, recarregando...")
                            break
        except Exception as e:
            log(f"Erro ({type(e).__name__}: {e}). Tentando de novo em 5 s...")
            time.sleep(5)
            if args.obs and not os.path.exists(ARQ_ATIVO):
                return


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("Encerrado.")
    except Exception:
        import traceback
        traceback.print_exc()
    # Atalho "Testar comando de voz": espera antes de fechar, para dar tempo de ler.
    if "--teste" in sys.argv and sys.stdin and sys.stdin.isatty():
        try:
            input("\nPressione Enter para fechar...")
        except (EOFError, KeyboardInterrupt):
            pass
