# Protocolo online - Marvel vs. Capcom 2 New Age of Heroes (PS2, Japao, SLPM_622.27)

Tudo abaixo foi obtido lendo o ELF (codigo MIPS) e os modulos IRX do disco, e confirmado nos logs de teste.
Enderecos sao virtuais do EE (ex.: 0x43d3a0). `gp-N` = variavel global em `gp - N`.

## 1. Camada de rede
- O jogo fala com o IOP por RPC: `AVE_WRAP` (id 0x01270030) e `USB_SRCH` (id 0x01270010). O projeto substitui os dois
  por modulos que usam Ethernet (veja o README).
- Host original `ca1202.mmcp6` (DNS do provedor KDDI). Porta TCP **9876** (o jogo passa 37926 = 0x9426 em ordem de rede;
  modo 0 usa 9700 = 0xe425; modo 2 usa IP/porta personalizados em gp-18448/gp-18452).
- Credenciais PPP embutidas (nao usadas aqui): usuario `mmducp5`, senha `cpcm5`, discagem `186,005363131205`.

## 2. Mensagens (porta 9876)
Cada mensagem = **cabecalho de 12 bytes + corpo**.
```
jogo -> servidor : 81 cc TT TT LL LL 00 00 00 FF FF FF  [corpo de LL LL bytes]
servidor -> jogo : 28 02 TT TT LL LL 00 00 SS FF FF FF  [corpo]
```
- `TT TT` = **tipo**, big-endian. `LL LL` = tamanho do corpo, big-endian (max 768).
- `cc` = classe (o jogo usa 01, 02 ou 10). `SS` = byte 8 do cabecalho do servidor = **status** (0 = ok); alguns passos
  desviam para erro se for diferente de 0 (funcao 0x43d320).
- O jogo le o cabecalho assim: `TcpStat` informa os bytes disponiveis; com >= 12 le o cabecalho, depois o corpo (0x425e20).
- Envio do jogo (0x43d860): `TcpSend(cabecalho 12)` + `TcpSend(corpo)`. Construtor: 0x43d670 (tipo), 0x43d6f0 (classe),
  0x43d700 (tamanho), 0x43d830 (copia bytes), 0x43d720 (u8).
- Leitura de corpo: 0x43d1b0 = u8, 0x43d1c0 = u16 BE, **0x43d210 = string `[u16 tamanho BE][bytes]`** (copia e termina com 0).

## 3. Mensagens de sistema (despachante 0x43d3a0, executa na hora)
| tipo | efeito no jogo |
|---|---|
| 0x6001 | ping. O jogo responde 0x6001 (classe 02). Se nao chegar nenhum em 7200 quadros (~2 min) -> erro 2. |
| 0x6003 | **aviso do servidor**: corpo = string (texto Shift-JIS). Copia para 0x541490 e dispara o **erro 3**: o jogo mostra uma caixa com esse texto e desconecta ao apertar O. Com texto vazio a caixa fica preta. |
| 0x6004 | servidor pronto: `gp-18516 = 1` (flag consultada em dezenas de pontos). |
| 0x6706, 0x6708 | estado/login avancado (tratador 0x43d4a8 / 0x43f680) |
| 0x6830..0x6836 | notificacoes de partida (tratador 0x43cea0) |
| outros | vao para a **fila**; as maquinas de estado os leem com 0x43d350 |
O jogo envia 0x6002 (classe 10, sem corpo) quando desiste.

## 4. Codigos de erro (0x43ca50)
1 = sem atividade por 15 min (gp-18596) | 2 = sem ping ou PPP falhou | 3 = aviso do servidor (0x6003/0x6103 com flag)

## 5. Login - passo A (maquina em 0x434210, estado em gp-18176)
O **servidor conduz**; o jogo le a proxima mensagem com 0x43d350.
| estado | recebe | acao do jogo |
|---|---|---|
| 1 | **0x6101** `[string token]` | guarda o token em 0x542658, responde 0x6101 (classe 02, sem corpo), UI fase 6 |
| 1 | **0x6102** | responde **0x6102** com 8 bytes copiados de 0x542658 (o token) |
| 1 | **0x6103** `[u8 flag][string titulo][string texto][u16 segundos]` | responde via 0x43dc90; se `texto` vazio -> estado 5 direto; senao estado 2 (mostra o aviso 312 quadros), estado 3 (espera botao, envia 0x6103 classe 02), estado 4 |
| 1/4 | **0x6110** | -> estado 5 |
| 5 | - | fim do passo A: `gp-18172++`, `gp-18176 = 0` |

## 6. Login - passo B (maquina em 0x4344b0, tabela 0x520000+16624, 10 estados)
| estado | acao |
|---|---|
| 0 | envia **0x6820** (classe 01) com 4 bytes (gp-19660) |
| 1 | espera: **0x6820** `[string a][string b]` (guarda em gp-18864 / gp-18872, cada um ate 8 bytes); **0x6821** `[string nome][string descricao]` (item de lista, indice em gp-18856: nomes em 0x53xxxx + idx*128, descricoes em +idx*768); **0x6822** = fim da lista: compara 4 bytes de `a` e `b`: **iguais -> estado 7** (pula a escolha), diferentes -> estado 2 |
| 2-3 | tela de escolha (0x430de0); ao escolher envia **0x6823** (classe 01) com os 4 bytes de `a` |
| 4 | espera **0x6823** `[string]` (guarda em 0x539000...) |
| 5-6 | animacao e espera; 7-9: o passo envia **0x6110** (0x43dd30, com 1 byte de gp-18208) |

## 6b. Passos seguintes do login (tabela de passos em 0x5053a0, indice em gp-18172)
Passos: 0 init (0x433ff0) | 1 A (0x434210) | 2 B (0x4344b0) | 3 C (0x434850) | 4 D (0x434a90) | 5 E (0x434d00) |
6 F (0x434e90) | 7 G (0x434f30) | 8 H lobby (0x435250) | 9 I (0x4356c0) | 10 J (0x435970).
- **Passo C** (cadastro): o servidor manda **0x6131..0x6139**, uma por vez. Ao receber 0x613k o jogo responde com a mensagem
  0x613k carregando um campo do cadastro guardado no memory card (strings em 0x542c40, 0x542dc0...); a primeira resposta vem
  precedida de 0x613A (classe 10, vazia). Os corpos do servidor sao ignorados. Ao responder a 0x6139 -> passo D.
- **Passo D** (perfis): servidor manda **0x6111** = `[u8 N]` + N x `[string id (ate 8)][string nome (ate 18)]` (0x43dd80).
  N = 0 ou gp-18208 == 1 -> pula para o passo E; N >= 1 -> tela de escolha de perfil (0x44b440), depois passo E.
- **Passo E** (nome): tela de nome (0x44b9e0) quando necessario; envia o perfil/nome ao servidor (emissor 0x43de30, tipo novo).
- **Passo F**: espera **0x6112** `[string nome]` (0x43de20 guarda em gp-18344) -> passo G.
- **Passo G** (dados do perfil): o jogo envia um pedido (emissor 0x43deb0, tipo novo) e depois espera **0x6114, 0x6115, 0x6116,
  0x6117, 0x6120, 0x6121 (ignorada)**; cada uma faz o jogo responder com seus dados (emissores 0x43df20/0x43df70/0x43dfc0/
  0x43e020/0x43e080); **0x6118** encerra (-> passo H). Outra parte do G envia 0x6122 em laco (0x43e1e0) ate o total (gp-18736)
  e depois espera 0x6124 ou 0x6118.
- **Passo H** (0x435250..0x4356c0) = lobby/salas: espera 0x6142, 0x6144, 0x6145, 0x6149, 0x6801, 0x6802, 0x6810, 0x6841, 0x6851,
  0x6861..0x6865, 0x6871 e envia 0x6802, 0x6144, 0x6145, 0x6148, 0x6871 e outras. Ainda nao decifrado em detalhe.

## 7. Mensagens que o jogo sabe montar (cliente -> servidor)
Tipo (endereco da funcao emissora) <- chamado por:
0x6101 (43dbc0), 0x6102 (43dc10), 0x6103 (43dce0), 0x6110 (43dd30), 0x6116 (43dfc0), 0x6120 (43e080), 0x6122 (43e1e0),
0x6131 (43e350), 0x6132 (43e3f0), 0x6133 (43e490), 0x6134 (43e580), 0x6136 (43e670), 0x6138 (43e780), 0x6144 (43ea90),
0x6145 (43eaf0), 0x6148 (43eb50), 0x6205 (43ecd0), 0x6207 (43ed30), 0x6303 (43eea0), 0x6305 (43ef00), 0x6402 (43f1e0),
0x6403 (43f240), 0x6404 (43f2a0), 0x6406 (43f300), 0x6706 (43f800), 0x6707 (43f8a0), 0x6708 (43f950), 0x6802 (43fe50),
0x6811 (4407d0), 0x6812 (440830), 0x6813 (440900), 0x6814 (440960), 0x6820 (440a80), 0x6823 (440ae0), 0x6831 (440d50),
0x6832 (440db0), 0x6833 (440e10), 0x6835 (440e70), 0x6842 (440080), 0x6852 (440480), 0x6871 (440ed0),
0x6912 (43fb00), 0x6913 (43fb60) + cerca de 40 com tipo montado de outro jeito.
Familias: 0x61xx login/cadastro, 0x62xx, 0x63xx, 0x64xx lobby/salas, 0x67xx, 0x68xx partida, 0x69xx.
O passo seguinte do login (0x4350xx..0x4351xx) usa 0x6116/0x6120/0x6122; o cadastro usa 0x6131..0x6138.

## 8. Fluxo de telas (menus em japones)
通信対戦 -> aviso KDDI -> custo -> "マルチマッチングサーバーに接続中" (barra 80 -> 89,9% enquanto conecta, 90 -> 99,9% depois) ->
login (passos A, B...) -> lobby/salas. Progresso gravado em gp-18224 (4 = conectando, 5 = conectado, 6 = logando).

## 9. Estado dos testes
- OK: DNS, TCP, 0x6001/0x6004 (aceitos), e o jogo responde ao ping.
- Descoberto neste teste: 0x6003 = aviso com texto (nao usar sem texto).
- Teste real (servidor v5): o jogo percorreu A e B (6101, 6102 com token, 6103 vazio, 6820 com a versao "1000", 6822) e enviou 0x6110;
  conexao estavel por mais de 5 min (ping/pong a cada 45 s). A barra chegou ao fim e o jogo espera o passo C.
- Proximo: servidor v6 executa C, D, E/F e G e chega ao lobby (passo H); as linhas `NOVO` do log mostram o que o jogo pede la.
