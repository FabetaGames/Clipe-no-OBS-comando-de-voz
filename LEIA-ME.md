# FBT Clipa Isso — comando de voz para o OBS

Diga **"salva isso"** (ou a frase que você escolher) e o OBS salva o Replay Buffer.
Frases padrão: `salva isso`, `salve isso`, `salva o replay`, `salve o replay`.
Funciona sem internet e é leve: usa um modelo de voz pequeno em português e só procura as frases de comando.

## Depois de instalar
O instalador já deixou tudo pronto no OBS que você escolheu (instalado ou portátil):
- o script **clipa_isso.lua** adicionado em Ferramentas → Scripts;
- o **servidor WebSocket** ligado (com senha);
- o **Replay Buffer** habilitado.

Abra o OBS e diga "salva isso". Você ouve um bip curto quando o clipe é salvo.

## Painel no OBS (Ferramentas → Scripts → clipa_isso.lua)
- **Ativar comando de voz**: liga ou desliga na hora.
- **Frases de comando**: separe por vírgula, ex.: `salva isso, salva essa jogada`. Vale na hora. Use palavras comuns: gírias que o modelo não conhece deixam ele mais pesado.
- **Microfone**: escolha qual microfone ele ouve. Se o seu não aparecer, clique em "Atualizar lista de microfones".
- **Bip ao salvar o clipe**: bip curto quando salva (grave se der erro).

## Se algo não funcionar
- Veja o arquivo **clipa_isso.log** na pasta do programa (menu Iniciar → FBT Clipa Isso → Pasta do FBT Clipa Isso).
- Use **Testar comando de voz** no menu Iniciar para ver o que ele entende da sua voz. Pode usar com o OBS aberto: o teste não salva clipes.
- Frases com gírias ou palavras raras deixam ele no "modo livre", que gasta um pouco mais de CPU. O log avisa quando isso acontece.
- A duração do clipe é a do Replay Buffer: OBS → Configurações → Saída → Buffer de Replay.

## Opções avançadas (`config.json`)
| Campo | O que faz |
|---|---|
| `obs.password` | Senha do WebSocket do OBS (o instalador preenche) |
| `similaridade_minima` | 0 a 1; mais alto = mais rigoroso |
| `intervalo_minimo_segundos` | Evita salvar dois clipes seguidos |
| `ligar_replay_buffer_automaticamente` | Liga o Replay Buffer se estiver desligado |
