# MvC2 no emulador (PCSX2)

## Causa (diferenca entre MvC2 e CvS2)
O CvS2 funciona no emulador porque o build dele troca o **DEV9.IRX do disco** pelo `ps2dev9` do ps2sdk
(o jogo carrega o DEV9 Sony de 2001 na inicializacao e ele nao reconhece a placa de rede do Slim/PCSX2).
O build do MvC2 nao fazia essa troca: so carregava um PS2DEV9 a mais pelo loader, por cima do DEV9 original.
Agora o build.yml do MvC2 tambem gera `DEV9.IRX` (ps2dev9).

## Na ISO (UltraISO)
Alem dos arquivos de antes, **substitua tambem `MODULES\DEV9.IRX`** pelo `DEV9.IRX` do artifact novo.
Se a ISO do MvC2 NAO tiver DEV9.IRX, nao ha o que substituir: o PS2DEV9.IRX carregado pelo loader continua cobrindo isso.

## PCSX2
Configuracoes > Rede e HDD: Ativar Ethernet, tipo Sockets, Interceptar DHCP. Reinicie o jogo do zero.
No modo Sockets o broadcast nao chega: coloque o IP do PC (ipconfig) em iop/avewrap/config.h.

## Se continuar igual: me mande o console do IOP
O USB_SRCH agora imprime `[usbsrch] RPC cmd=N` (primeiras 40 chamadas). Com as linhas `[usbsrch]`, `[netloader]` e `[avewrap]`
da para ver se o jogo nem chegou a chamar o USB_SRCH (ISO/modulo errado) ou chamou e recusou (tipo de modem escolhido no menu).
