# Notas tecnicas - MvC2 New Age of Heroes (PS2, Japao) online sem modem

## Objetivo
Trocar modem/PPP por Ethernet e reconstruir o servidor da Capcom (extinto).

## Arquitetura do jogo (SLPM_622.27, ELF MIPS R5900, sem simbolos)
O jogo (EE) fala por RPC com modulos do IOP:
- USB_SRCH.IRX  : RPC id 0x01270010 (detecta modem USB). Cmds: 0 iniciar, 1 parar, 2 status (+0 =1 achado, 4 erro),
                  3 ids (+0 vendor,+4 product), 4 reset, 5 busca+espera. O jogo procura vendor:product numa tabela em
                  0x504c80 (vaddr) e escolhe driver: tipo 2 = CXTMDM.IRX, tipo 4 = OSTMDM_A.IRX.
- AVE_WRAP.IRX  : RPC id 0x01270030. Buffer RPC: +24 = resultado (s32), argumentos/retorno a partir de +28.
  Comandos usados: 3 SetOpt, 4 GetOpt, 5 TcpInitialize, 6 TcpDisp, 7 TcpOpen(+28 u32 ip,+32 u16 porta,+34 u16),
  11 TcpClose(+28 s16 h), 14 TcpStat, 15 TcpSend(+28 h,+30 len,+32 dados), 18 TcpRecv(+28 h,+30 max -> dados +32),
  31 PppInitialize, 32 PppDisp, 33 PppStart, 34 PppFinish, 35 PppStatus, 36 PppGetUsbDeviceId, 37 PppSetOption,
  57 DnsInit, 58 DnsDisp, 59 DnsGetTicket(+28 nome), 60 DnsReleaseTicket, 61 DnsLookup(+28 ticket -> +32 ip),
  64 McsInitialize(+0 handle TCP), 65 McsDispose, 67 McsReceive(+30 max -> dados +32).
- Regras descobertas (importantes):
  * PppGetUsbDeviceId (36) deve devolver resultado != 0 (usamos 1); com 0 o jogo marca "modem ausente" (status 8/erro 9).
  * PppStatus (35): status s16 em +36 (a rotina 0x42b1f0 le "lh 40(sp)" com estrutura em sp+32). 0..3 = discando, 4 = CONECTADO,
    5/8 = falha.
  * Mcs: 1o byte do registro = tamanho total; registro comecando com 0x28 = cabecalho de 12 bytes com tamanho big-endian em +4.
- Host original: ca1202.mmcp6 (resolvido por DNS do provedor japones; aqui o modulo devolve o IP do PC). Credenciais PPP
  embutidas (base64): usuario mmducp5, senha cpcm5, discagem "186,005363131205". Porta "1000" aparece no ELF (nao confirmada).
- Fluxo da fila de modulos: o jogo carrega CXTMDM/OSTMDM_A -> AVEPPP -> AVE_WRAP -> AVETCP -> USB_SRCH em etapas
  (espera de 30 quadros entre cada). Retorno do SifLoadModule e ignorado.

## Substituicao (projeto)
- CXTMDM.IRX/OSTMDM_A.IRX -> loader (carrega PS2DEV9, NETMAN, SMAP, PS2IP e AVEWRAP2 do cdrom0:\MODULES)
- AVEPPP/AVE_WRAP/AVETCP -> modulo vazio
- USB_SRCH.IRX -> substituto (sempre "modem encontrado", 0572:1272)
- AVEWRAP2.IRX -> substituto do AVE_WRAP sobre lwIP (ps2ip). Faz DHCP, descobre o servidor por broadcast UDP (porta 9999)
  e manda logs/heartbeat por UDP.
- Servidor de captura: server/capture_server.py (TCP 1000 + UDP 9999).

## Menus do jogo (japones)
通信対戦 = batalha em rede | モデム設定 = config. modem (ダイヤル: トーン/パルス/おまかせ; 外線発信番号: ある/なし)
新規登録 = novo cadastro (telefone de cobranca, nome, idade, CEP, endereco; 2a pagina: profissao, e-mail, telefone, mala direta)
ネットワーク接続 = conectar | 通信ゲーム利用規約 = termos | 登録情報変更 = alterar cadastro
Aviso KDDI -> 先に進む; "マルチマッチングサーバーに接続しますか?" -> はい.
Falha: "サーバーに接続できませんでした" (nao conectou ao servidor).

## Historico dos testes
1. PS2 pega IP por DHCP e o PC e descoberto sozinho (broadcast). OK.
2. Jogo chega em "conectando ao servidor" e chama PppStart -> PppGetUsbDeviceId -> PppFinish (abortava por resultado 0). Corrigido (=1).
3. PROXIMO: ver PppStatus 1..4, DnsGetTicket/DnsLookup, TcpOpen (ip/porta) e a primeira conexao TCP no servidor.
   Depois: decodificar o protocolo de cadastro/login (mensagens Mcs) e escrever o servidor real.

## Descobertas adicionais (teste 3)
- Log mostrou PppStatus 1,2,3,4 OK e DnsGetTicket/DnsLookup OK; o jogo abortou porque DnsLookup devolvia 0.
  O poll de DNS do jogo (0x425d00) so aceita res = 1 (pronto, IP em +32), -3 (pendente); qualquer outro vira erro. Corrigido: res = 1.
- TcpStat (cmd 14): saida em +30 = estado (4 = ESTABLISHED), +32, +34, +36 = bytes disponiveis (u16). O _TcpStat do AVE_WRAP original
  copia a saida do AT_apiCall(0x4117) para +30,+32,+34,+36. O wrapper do jogo (0x42a790) le estado em +30 e mapeia com tabela
  (identidade para 0..8).
- Os wrappers de TCP do jogo (0x42a570 e vizinhos) repassam o resultado cru do RPC (handle > 0 = ok).
- PROXIMO: ver TcpOpen (ip/porta p1/p2), McsInitialize e os primeiros bytes recebidos pelo servidor em TCP.

## Descoberta (teste 4): porta do servidor = TCP 9876
- TcpOpen chegou com ip=192.168.1.12 (LE 0x0c01a8c0), p1=37926 (0x9426), p2=0. 0x9426 invertido = 0x2694 = 9876: a porta vem em ordem de rede.
  A constante 37926 esta no ELF em 0x433a2c (ori). O modulo agora converte; o servidor de captura escuta 9876 e 1000.
- Camada de protocolo do jogo no ELF: 9 chamadores de TcpSend (0x427b20, 0x42996c, 0x429a10, 0x429c44, 0x429d24, 0x429de8,
  0x429eb0, 0x429f5c, 0x42a010), McsInitialize em 0x429538, McsReceive em 0x42a0a8, SetOpt em 0x429548/0x429574.

## Protocolo cliente->servidor (analise estatica do ELF, ainda nao confirmada por captura)
Tudo em TCP porta 9876. Registros binarios; o 1o byte e o tamanho total do registro (exceto quadros com cabecalho de 12 bytes).
- HELLO (rotina 0x429890, enviado por TcpSend 0x42996c): pacote de 20 bytes montado em 0x6A8040:
    [0]=0x82 [1]=0x02 [2]=0x10 [3]=0x31 [4]=0x00 [5]=0x08 (be16 = tamanho do corpo = 8) [6..7]=be16 (valor vindo dos argumentos)
    [8]=0x00 [9..11]=0xFF 0xFF 0xFF  [12..19]=8 bytes copiados de uma estrutura do jogo (provavelmente ID do jogador)
  O cliente espera enviar exatamente 20 bytes; qualquer outro valor chama o tratador de erro 0x429860(4, resultado).
- Registro curto (rotina 0x4299b0): 4 bytes: [0]=0x04 [1]=0x30|n [2]=0x00 [3]=0x00.
- Registro de entradas (rotina 0x429b70): [0]=tamanho total, [1]=0x20|slot, depois N entradas de 8 bytes (fila em 0x6A7B70, flag 0x8000 = tamanho especial), terminador 0x00.
- Registro 0x70|n (rotina 0x429cc0): [0]=0x04 [1]=0x70|n ...
- Recepcao: McsReceive(buf, 900) (0x42a0a8). Resultados -33, -34, -16 etc. vao para o tratador de erro 0x429860 (codigos 19/20/3).
  O 2o byte (tipo) do registro recebido e despachado em 0x42a170 (lbu 1(a2)).
- Numero da porta: ver 'Descoberta (teste 4)'.

## Como continuar
1. Rodar com o servidor em 9876 e capturar os bytes do HELLO (capture.log mostra o hexdump).
2. Decodificar o despachante de recepcao (0x42a170 em diante) para saber que respostas o cliente aceita; o servidor deve
   responder ao HELLO e entao simular o lobby/matchmaking.

## Teste 5: primeira conexao TCP real (porta 9876) e inicio do handshake
- O jogo conecta (TcpOpen=1, servidor viu a conexao de 192.168.1.3), mas FICA CALADO esperando o servidor falar primeiro (89%).
  Apos ~4 min (timeout) envia 12 bytes "81 10 60 02 00 00 00 00 00 ff ff ff" e fecha.
- Despachante de recepcao 0x42a170: tipo = byte[1] do registro; parte alta: 0x10,0x20,0x30,0x50,0x60,0x70,0x90,0xF0.
  Tipo 0x60 (quadro de 12 bytes; o Mcs converte o quadro que comeca com 0x28 em [len+14][0x60][cabecalho 12]):
    cabecalho[2..3] = 10 31  -> o jogo chama 0x429890 e ENVIA O HELLO (20 bytes, ecoa cabecalho[6..7] em hello[7],hello[6])
    cabecalho[2..3] = 10 32  -> incrementa contador (-31699) = confirmacao
- Servidor v2 (capture_server.py): ao conectar manda 28 02 10 31 00 00 00 00 00 ff ff ff; ao receber HELLO manda 28 02 10 32 ...
- PROXIMO: ver o que o jogo faz depois (progresso da tela 89%), e decodificar tipos 0x10/0x20/0x30/0x50/0x70/0x90.

## Teste 6: jogo parado em 89% por ~241 s (nada reagiu ao pedido de HELLO)
- O servidor enviou "28 02 10 31 ..." logo apos o connect; o jogo nao reagiu. Nao houve McsInitialize. Apos 241 s o jogo envia
  "81 10 60 02 00 00 00 00 00 ff ff ff", TcpClose, PppFinish e mostra "回線が不安定なため切断されました".
- Maquina de estados de conexao (ELF): 0x4338f0 connect(modo): ST(-18172 gp)=0 DNS (ticket) -> 1 poll DNS -> TcpOpen -> 2 espera;
  em ST=2 a cada 60 chamadas chama 0x425da0 IsEstablished(TcpStat==4); 21 tentativas = timeout. Modo 0 = porta 9700 (0xe425), modo 1 = 9876
  (0x9426), modo 2 = IP/porta customizados (gp-18452/-18448). Progresso 80.0 -> 89.9 enquanto conecta, 90.0 -> 99.9 depois.
- 0x425e20 (TcpRecvHdrLoop, chamado em 0x43d374) le quadros de 12 bytes direto do TCP usando TcpStat (+36 = bytes disponiveis >= 12)
  e o tamanho be16 em [4..5]. Esse e o protocolo do servidor de matching (nao o Mcs).
- Modulo: sock_peek agora usa FIONREAD (nao consome nem bloqueia); heartbeat envia "cnt:" com contagem de chamadas por comando.

## Teste 7 (contadores): causa do 89% = TcpStat sempre dizendo "0 bytes disponiveis"
- cnt: stat sobe ~60/s (laco por quadro), recv=0, mcsRecv=0, open=1. O jogo (0x425e20 "TcpRecvHdrLoop", chamado de 0x43d374 pelo
  bombeador de mensagens 0x43d340) so le quando TcpStat informa >= 12 bytes: le o cabecalho de 12 bytes (TcpRecv), depois o corpo
  de tamanho be16 [4..5]. FIONREAD nao funciona neste lwIP (sempre 0), e a versao anterior (recv como "espiar") consumia o HELLO.
  Correcao: buffer de recebimento proprio por handle (rx_fill/rx_take), TcpStat devolve o tamanho do buffer.
- PROTOCOLO DO SERVIDOR DE PARTIDAS (despachante 0x43d3a0): tipo = (hdr[2]<<8)|hdr[3] (big-endian). Tipos aceitos do servidor:
  0x6001 (ping: o jogo responde 0x6001 com hdr[1]=2; flag -18592(gp)), 0x6003 (aviso; copia corpo), 0x6004 (pronto; -18516(gp)=1),
  0x6706, 0x6708 (login/estado, handler 0x43d4a8), 0x6830..0x6836 (handler 0x43cea0). Desconhecido -> 0x43d530.
- Mensagens do jogo ao servidor (construtor 0x43d670): hdr = 81 | classe | tipo(2) | len(2) | 00 00 | 00 | FF FF FF; corpo ate 768 bytes;
  envio 0x43d860 = TcpSend(12 bytes de cabecalho) + TcpSend(corpo). Tipos vistos: 0x6001 (classe 02), 0x6002 (classe 10 = desistir),
  0x6101/0x6102 (classe 02), 0x6149 (classe 01).
- Manutencao (0x43c840, por quadro): se nenhum 0x6001 chega em 7200 quadros (~2 min) -> erro 2 ("linha instavel").
- Servidor v3 envia 28 02 60 01 00 00 00 00 00 ff ff ff ao conectar (--seq muda a sequencia).

## Teste 8: protocolo funciona nos dois sentidos; jogo fica esperando a proxima mensagem
- Log: TcpStat disponiveis=12 -> TcpRecv 12 bytes (28 02 60 01 ...) -> TcpSend (resposta 81 02 60 01 ...). Depois 4 min de silencio ate o
  jogo mandar 81 10 60 02 (desistir). O jogo ja esta na fase de sessao (0x441fc0 = inicio de sessao; bombeador 0x43d340 por quadro).
- Estados da rede (tabela 0x505350, variavel -18168(gp)): 0 -> 0x433b80 (inicia: progresso 80.0->89.9), 1 -> 0x433bd0 (ocioso),
  2 -> 0x433be0 (connect(1); sucesso => 0x441fc0 e progresso 90.0->99.9), 8 -> 0x439c60, 9 -> 0x439cb0, 10 -> 0x439d90, 11 -> 0x439ee0.
  Tabela de funcoes por fase em 0x504d00: 0x433c70 (conectar), 0x43c800 (sessao: keepalive + bombeador).
- 0x6004 do servidor liga -18516(gp)=1, flag que dezenas de pontos (0x4340c0..0x43c194) consultam antes de avancar (servidor pronto).
- Mensagens que o jogo sabe MONTAR (cliente->servidor): 0x6116,6120,6122,6131..6134,6136,6138,6144,6145,6148,6205,6207,6303,6305,
  6402,6403,6404,6406,6706,6707,6708,6802,6811..6814,6831,6832,6833,6835,6842,6852,6871,6912,6913 (+ ~50 com tipo carregado de outra forma).
  0x6101 = classe 02 sem corpo; 0x6102 = classe 02 + 8 bytes copiados de 0x542658.
- Servidor v4: envia 6001+6004 e depois explora 6003, 6706, 6708, 6830..6836 (um a cada 6 s), registrando as reacoes do jogo.
