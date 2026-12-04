"""
Configura o OBS Studio para o FBT Clipa Isso (usado pelo instalador).

    python configurar_obs.py --instalar                     # OBS instalado normalmente
    python configurar_obs.py --instalar --obs-dir C:\\OBS   # OBS portátil (pasta principal dele)
    python configurar_obs.py --remover                      # tira o script do mesmo OBS configurado

--instalar registra o script, liga o WebSocket e habilita o Replay Buffer.
Códigos de saída: 0 = ok, 3 = configurações do OBS não encontradas, 1 = erro.
Antes de alterar qualquer arquivo do OBS, guarda uma cópia com a extensão .clipabak.
"""

import argparse
import glob
import json
import os
import secrets
import shutil
import sys
import time
import traceback

PASTA = os.path.dirname(os.path.abspath(__file__))
OBS_DIR = ""  # definido em main(): pasta de configurações do OBS
ARQ_OBS_DIR = os.path.join(PASTA, "obs_dir.txt")  # lembra qual OBS foi configurado
SCRIPT_LUA = os.path.join(PASTA, "clipa_isso.lua").replace("\\", "/")
ARQ_LOG = os.path.join(PASTA, "configurar_obs.log")


def log(msg: str) -> None:
    with open(ARQ_LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("[%Y-%m-%d %H:%M:%S] ") + msg + "\n")


def backup(caminho: str) -> None:
    copia = caminho + ".clipabak"
    if not os.path.exists(copia):
        shutil.copy2(caminho, copia)


def ler_json(caminho: str):
    with open(caminho, encoding="utf-8-sig") as f:
        return json.load(f)


def gravar_json(caminho: str, dados) -> None:
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    temp = caminho + ".tmp"
    with open(temp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=4)
    os.replace(temp, caminho)


# --------------------------------------------------------------------------
# Script do OBS (fica salvo em cada coleção de cenas)
# --------------------------------------------------------------------------
def registrar_script(instalar: bool) -> int:
    colecoes = glob.glob(os.path.join(OBS_DIR, "basic", "scenes", "*.json"))
    for arq in colecoes:
        try:
            dados = ler_json(arq)
        except (OSError, ValueError) as e:
            log(f"Ignorando {arq}: {e}")
            continue
        modulos = dados.setdefault("modules", {})
        atuais = modulos.get("scripts-tool") or []
        novos = [s for s in atuais
                 if os.path.basename(str(s.get("path", ""))).lower() != "clipa_isso.lua"]
        if instalar:
            novos.append({"path": SCRIPT_LUA, "settings": {}})
        if novos == atuais:
            continue
        modulos["scripts-tool"] = novos
        backup(arq)
        gravar_json(arq, dados)
        log(("Script registrado em " if instalar else "Script removido de ") + arq)
    return len(colecoes)


# --------------------------------------------------------------------------
# WebSocket do OBS
# --------------------------------------------------------------------------
def configurar_websocket() -> None:
    arq = os.path.join(OBS_DIR, "plugin_config", "obs-websocket", "config.json")
    dados = {}
    if os.path.exists(arq):
        try:
            dados = ler_json(arq)
        except (OSError, ValueError):
            dados = {}
    original = dict(dados)

    dados["server_enabled"] = True
    dados.setdefault("server_port", 4455)
    dados.setdefault("auth_required", True)
    if dados["auth_required"] and not dados.get("server_password"):
        dados["server_password"] = secrets.token_urlsafe(12)
    dados["first_load"] = False  # impede o OBS de trocar a senha na primeira abertura

    if dados != original:
        if os.path.exists(arq):
            backup(arq)
        gravar_json(arq, dados)
        log("WebSocket do OBS ligado/configurado.")

    # Passa porta e senha para o programa de voz
    arq_cfg = os.path.join(PASTA, "config.json")
    cfg = ler_json(arq_cfg)
    cfg["obs"] = {
        "host": "localhost",
        "port": dados["server_port"],
        "password": dados.get("server_password", "") if dados["auth_required"] else "",
    }
    gravar_json(arq_cfg, cfg)


# --------------------------------------------------------------------------
# Replay Buffer (em cada perfil, modo simples e avançado)
# --------------------------------------------------------------------------
def definir_ini(linhas: list, secao: str, chave: str, valor: str, fim_linha: str) -> bool:
    inicio = None
    for i, linha in enumerate(linhas):
        texto = linha.strip()
        if texto == f"[{secao}]":
            inicio = i
            continue
        if inicio is None:
            continue
        if texto.startswith("["):  # começou outra seção: chave não existe
            linhas.insert(i, f"{chave}={valor}{fim_linha}")
            return True
        if texto.split("=", 1)[0].strip() == chave:
            if texto == f"{chave}={valor}":
                return False
            linhas[i] = f"{chave}={valor}{fim_linha}"
            return True
    if linhas and not linhas[-1].endswith(("\n", "\r")):
        linhas[-1] += fim_linha
    if inicio is None:
        linhas.append(f"{fim_linha}[{secao}]{fim_linha}")
    linhas.append(f"{chave}={valor}{fim_linha}")
    return True


def ativar_replay_buffer() -> None:
    for arq in glob.glob(os.path.join(OBS_DIR, "basic", "profiles", "*", "basic.ini")):
        with open(arq, "rb") as f:
            bruto = f.read()
        tem_bom = bruto.startswith(b"\xef\xbb\xbf")
        texto = bruto.decode("utf-8-sig")
        fim_linha = "\r\n" if "\r\n" in texto else "\n"
        linhas = texto.splitlines(keepends=True)
        mudou = definir_ini(linhas, "SimpleOutput", "RecRB", "true", fim_linha)
        mudou = definir_ini(linhas, "AdvOut", "RecRB", "true", fim_linha) or mudou
        if mudou:
            backup(arq)
            novo = "".join(linhas).encode("utf-8")
            with open(arq, "wb") as f:
                f.write((b"\xef\xbb\xbf" if tem_bom else b"") + novo)
            log(f"Replay Buffer habilitado em {arq}")


# --------------------------------------------------------------------------
def achar_pasta_obs(obs_dir_arg: str, instalar: bool) -> str:
    """Pasta de configurações do OBS (a que contém 'basic').

    Portátil: <pasta do OBS>\\config\\obs-studio. Instalado: %APPDATA%\\obs-studio.
    """
    base = obs_dir_arg
    if not base and not instalar and os.path.exists(ARQ_OBS_DIR):
        with open(ARQ_OBS_DIR, encoding="utf-8") as f:
            return f.read().strip()
    if not base:
        return os.path.join(os.environ.get("APPDATA", ""), "obs-studio")
    for candidata in (os.path.join(base, "config", "obs-studio"), base):
        if os.path.isdir(os.path.join(candidata, "basic")):
            return candidata
    return os.path.join(base, "config", "obs-studio")


def main() -> int:
    global OBS_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--instalar", action="store_true")
    ap.add_argument("--remover", action="store_true")
    ap.add_argument("--obs-dir", default="", help="pasta do OBS portátil")
    args = ap.parse_args()
    instalar = not args.remover
    try:
        OBS_DIR = achar_pasta_obs(args.obs_dir, instalar)
        log(f"Pasta de configurações do OBS: {OBS_DIR}")
        if not os.path.isdir(os.path.join(OBS_DIR, "basic")):
            log("Configurações do OBS não encontradas.")
            return 3
        if instalar:
            with open(ARQ_OBS_DIR, "w", encoding="utf-8") as f:
                f.write(OBS_DIR)
        colecoes = registrar_script(instalar)
        if instalar:
            configurar_websocket()
            ativar_replay_buffer()
            if colecoes == 0:
                log("Nenhuma coleção de cenas encontrada.")
                return 3
        return 0
    except Exception:
        log(traceback.format_exc())
        return 1


if __name__ == "__main__":
    sys.exit(main())
