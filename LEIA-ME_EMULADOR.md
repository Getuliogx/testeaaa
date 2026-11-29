# MvC2 no emulador (PCSX2) - correcao v3

## Causa mais provavel: corrida no registro dos RPCs
USB_SRCH.IRX (RPC 0x01270010) e AVEWRAP2.IRX (RPC 0x01270030) registravam o servidor RPC DENTRO de uma thread, depois do
`_start` retornar. O jogo faz o BindRpc logo apos o SifLoadModule voltar. No PS2 real a leitura lenta do CD esconde isso;
no emulador (CD instantaneo) o jogo faz o bind antes do registro, nao acha o servidor e mostra "modem nao encontrado".
Agora o registro e sincrono no `_start` (o servidor ja existe quando o modulo termina de carregar) e o loader nao tem mais
os atrasos fixos de 200/300 ms.

## Arquivos alterados (suba estes no GitHub)
- iop/usbsrch/usbsrch.c   - registro sincrono + log `[usbsrch] RPC cmd=N`
- iop/avewrap/avewrap.c   - registro sincrono
- iop/loader/loader.c     - sem atrasos fixos, log ok/FALHOU
- .github/workflows/build.yml - tambem gera DEV9.IRX (ps2dev9); so vale se a ISO tiver MODULES\DEV9.IRX

## PCSX2
Configuracoes > Rede e HDD: Ativar Ethernet, tipo Sockets, Interceptar DHCP. Reinicie o jogo do zero.
Broadcast nao chega no modo Sockets: coloque o IP do PC em iop/avewrap/config.h.

## Se continuar igual
Mande o console do IOP (linhas [usbsrch], [netloader], [avewrap]). Se nao aparecer NENHUMA linha [usbsrch], a ISO nao esta
usando o USB_SRCH.IRX novo.
