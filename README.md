# FBT Clipa Isso — clipe no OBS por comando de voz

Diga **"salva isso"** (ou "salve isso", "salva o replay", "salve o replay") e o OBS Studio salva o Replay Buffer. O reconhecimento de voz roda no seu PC, sem internet ([Vosk](https://alphacephei.com/vosk/), modelo pequeno em português), e a frase pode ser trocada pelo próprio OBS.

## Baixar e instalar (Windows 10/11, 64 bits)
1. Baixe o **FBTClipaIsso-Setup** na página de [Releases](../../releases).
2. Feche o OBS e rode o instalador.
3. Abra o OBS e diga "salva isso".

O instalador já traz tudo (Python próprio, bibliotecas e modelo de voz) e configura o OBS sozinho: adiciona o script, liga o WebSocket e habilita o Replay Buffer. Funciona com o **OBS instalado** ou **portátil**: o instalador pergunta qual você usa e tenta achar a pasta do portátil sozinho. O OBS precisa ter sido aberto pelo menos uma vez antes.

As opções ficam em **OBS → Ferramentas → Scripts → clipa_isso.lua**: ligar/desligar, frases, microfone e bip.

## Como funciona
| Arquivo | Papel |
|---|---|
| `clipa_isso.py` | Ouve o microfone e manda o OBS salvar o replay pelo WebSocket |
| `clipa_isso.lua` | Painel dentro do OBS; abre o programa junto com o OBS e fecha quando ele fecha |
| `configurar_obs.py` | Usado pelo instalador para configurar o OBS (guarda cópias `.clipabak`) |
| `instalador/FBTClipaIsso.iss` | Script do instalador (Inno Setup) |
| `.github/workflows/instalador.yml` | Gera o instalador no GitHub Actions |

## Gerar o instalador
Todo push gera o instalador automaticamente na aba **Actions** (artefato `FBTClipaIsso-Setup`).
Para publicar uma versão na página de Releases, crie uma tag começando com `v`:

```
git tag v1.0.0
git push origin v1.0.0
```

## Rodar sem instalador (desenvolvimento)
Com Python 3 instalado, rode `iniciar.bat`. Ele cria um ambiente `.venv`, instala as dependências e baixa o modelo.
