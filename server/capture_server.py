#!/usr/bin/env python3
"""
Servidor do online de Marvel vs. Capcom 2 - New Age of Heroes (PS2, Japao).  Versao 6.

Executa a conversa de LOGIN que foi decifrada no ELF do jogo (veja PROTOCOLO_MVC2.md):

  Servidor ao conectar:  6001 (ping)  6004 (pronto)  6101 (token de 8 bytes)
  Passo A:   jogo 6101 -> servidor 6102 ;  jogo 6102(token) -> servidor 6103 (aviso vazio) ;  jogo avanca
  Passo B:   jogo 6820(4 bytes) -> servidor 6820 + 6822 ;  jogo 6110 (fim do passo B)
  Passo C:   servidor manda 6131..6139, uma de cada vez; o jogo responde cada uma com os dados do cadastro
  Passo D:   servidor manda 6111 (lista de perfis: 1 perfil "PLAYER")   -> o jogo mostra a escolha de perfil (aperte X)
  Passo E/F: jogo envia o perfil escolhido (tipo novo)  -> servidor 6112 [nome]
  Passo G:   jogo pede o perfil (tipo novo)  -> servidor 6114 6115 6116 6117 6120 6118  (cada uma o jogo responde)
  Depois disso o jogo entra no LOBBY (mensagens 68xx): o que ele mandar aparece como *** NOVO *** no log.
  Tudo que o jogo mandar e eu ainda nao conheco aparece como "NOVO" no log: e a proxima etapa a decifrar.

Mensagens: cabecalho de 12 bytes + corpo.
    jogo -> servidor : 81 cc TT TT LL LL 00 00 00 FF FF FF  [corpo]
    servidor -> jogo : 28 02 TT TT LL LL 00 00 00 FF FF FF  [corpo]     (byte 8 = status, 0 = ok)
  Strings no corpo: [u16 tamanho big-endian][bytes].

Tudo vai para capture.log (envie esse arquivo).
"""
import argparse, socket, struct, threading, time, sys

LOG = open("capture.log", "a", encoding="utf-8")
LOCK = threading.Lock()

TOKEN = b"MVC2TKN1"          # 8 bytes: o jogo devolve isto no 6102
CHAVE = b"MVC2"              # duas strings iguais no 6820 => o jogo pula a lista de escolha

NOMES = {
    0x6001: "ping/pong", 0x6002: "desistir", 0x6101: "login-1", 0x6102: "login-2 (token)", 0x6103: "aviso",
    0x6110: "login-fim", 0x6111: "lista-de-perfis", 0x6112: "perfil-confirmado", 0x613A: "cadastro-inicio",
    0x6131: "cadastro-1", 0x6132: "cadastro-2", 0x6133: "cadastro-3", 0x6134: "cadastro-4", 0x6135: "cadastro-5",
    0x6136: "cadastro-6", 0x6137: "cadastro-7", 0x6138: "cadastro-8", 0x6139: "cadastro-9",
    0x6114: "perfil-1", 0x6115: "perfil-2", 0x6116: "perfil-3", 0x6117: "perfil-4", 0x6118: "perfil-fim",
    0x6120: "perfil-5", 0x6122: "perfil-dados", 0x6820: "pedido-lista", 0x6821: "item-lista", 0x6822: "fim-lista", 0x6823: "escolha",
}


def out(msg):
    line = "%s %s" % (time.strftime("%H:%M:%S"), msg)
    with LOCK:
        print(line); sys.stdout.flush()
        LOG.write(line + "\n"); LOG.flush()


def hexdump(b):
    rows = []
    for i in range(0, len(b), 16):
        c = b[i:i + 16]
        rows.append("%04x  %-47s  %s" % (i, " ".join("%02x" % x for x in c),
                    "".join(chr(x) if 32 <= x < 127 else "." for x in c)))
    return "\n".join(rows)


def s16(b):
    """string com prefixo de tamanho (u16 big-endian)"""
    return struct.pack(">H", len(b)) + b


def frame(tipo, corpo=b"", classe=0x02, status=0):
    ln = len(corpo)
    return bytes([0x28, classe, (tipo >> 8) & 255, tipo & 255, (ln >> 8) & 255, ln & 255, 0, 0, status, 0xFF, 0xFF, 0xFF]) + corpo


def split_frames(buf):
    frames = []
    while len(buf) >= 12:
        total = 12 + ((buf[4] << 8) | buf[5])
        if len(buf) < total:
            break
        frames.append(bytes(buf[:total]))
        buf = buf[total:]
    return frames, buf


def resposta(tipo, corpo):
    """Passos A e B (sem estado)."""
    if tipo == 0x6001:                       # pong do jogo
        return []
    if tipo == 0x6101:                       # jogo aceitou o login-1  -> pede o token
        return [(0x6102, b"")]
    if tipo == 0x6102:                       # jogo devolveu o token   -> aviso vazio (o jogo pula a tela de aviso)
        return [(0x6103, b"\x00" + s16(b"") + s16(b"") + struct.pack(">H", 0))]
    if tipo == 0x6103:                       # jogo confirmou o aviso
        return [(0x6110, b"")]
    if tipo == 0x6820:                       # pedido de lista (versao do jogo) -> duas strings iguais + fim de lista
        return [(0x6820, s16(CHAVE) + s16(CHAVE)), (0x6822, b"")]
    if tipo == 0x6823:                       # escolha confirmada
        return [(0x6823, s16(b""))]
    return None


PERFIL_ID = b"P001"
PERFIL_NOME = b"PLAYER"


def reagir(ss, tipo, corpo):
    """Conversa completa do login, por fases. ss = estado da sessao."""
    fase = ss["fase"]
    if tipo == 0x6001 or tipo == 0x613A:
        return []
    if tipo == 0x6110:                                   # fim do passo B -> passo C
        ss["fase"] = "C"
        return [(0x6131, b"")]
    if 0x6131 <= tipo <= 0x6138:                         # jogo respondeu um pedido de cadastro -> proximo
        return [(tipo + 1, b"")]
    if tipo == 0x6139:                                   # ultimo do passo C -> passo D: lista de perfis
        ss["fase"] = "D"
        return [(0x6111, bytes([1]) + s16(PERFIL_ID) + s16(PERFIL_NOME))]
    r = resposta(tipo, corpo)
    if r is not None:
        return r
    if fase == "D":                                      # mensagem nova depois da lista = perfil escolhido (passo E)
        ss["fase"] = "G"
        return [(0x6112, s16(PERFIL_NOME))]
    if fase == "G":                                      # mensagem nova depois do 6112 = pedido do perfil (passo G)
        ss["fase"] = "H"
        return [(0x6114, b""), (0x6115, b""), (0x6116, b""), (0x6117, b""), (0x6120, b""), (0x6118, b"")]
    return None


def enviar(conn, port, tipo, corpo, rotulo=""):
    m = frame(tipo, corpo)
    conn.sendall(m)
    out("[TCP %d] >>> servidor envia %04x %s  (%d bytes de corpo)%s" % (
        port, tipo, NOMES.get(tipo, ""), len(corpo), ("  [" + rotulo + "]") if rotulo else ""))
    out("[TCP %d]     %s" % (port, m.hex(" ")))


def handle(conn, addr, port, idle):
    out("[TCP %d] conexao de %s:%d" % (port, addr[0], addr[1]))
    buf = b""
    conn.settimeout(1.0)
    vistos = []
    ss = {"fase": "A"}
    try:
        enviar(conn, port, 0x6001, b"", "inicio"); time.sleep(0.2)
        enviar(conn, port, 0x6004, b"", "inicio"); time.sleep(0.2)
        enviar(conn, port, 0x6101, s16(TOKEN), "inicio do login"); 
        t_rx = time.time(); t_ping = time.time()
        while True:
            try:
                data = conn.recv(4096)
                if data == b"":
                    break
            except socket.timeout:
                data = None
            agora = time.time()
            if data:
                t_rx = agora
                buf += data
                frames, buf = split_frames(buf)
                for f in frames:
                    tipo = (f[2] << 8) | f[3]
                    corpo = f[12:]
                    vistos.append(tipo)
                    conhecido = tipo in NOMES
                    out("[TCP %d] <<< jogo envia %04x %s  classe=%02x corpo=%d bytes%s" % (
                        port, tipo, NOMES.get(tipo, "*** NOVO ***"), f[1], len(corpo), "" if conhecido else "   <== PROXIMA ETAPA A DECIFRAR"))
                    out("[TCP %d]     %s" % (port, f.hex(" ")))
                    if tipo == 0x6002:
                        out("[TCP %d]     (o jogo desistiu da conexao)" % port)
                    r = reagir(ss, tipo, corpo)
                    for t, c in (r or []):
                        enviar(conn, port, t, c, "resposta")
                        time.sleep(0.15)
                continue
            if agora - t_ping >= 45:
                enviar(conn, port, 0x6001, b"", "ping"); t_ping = agora
            if agora - t_rx > idle:
                out("[TCP %d] sem atividade ha %ds: encerrando" % (port, idle))
                break
        out("[TCP %d] resumo - mensagens do jogo nesta conexao: %s" % (port, ", ".join("%04x" % t for t in vistos) or "nenhuma"))
    except Exception as e:
        out("[TCP %d] erro: %s" % (port, e))
    finally:
        out("[TCP %d] conexao encerrada" % port)
        conn.close()


def tcp_listener(port, idle):
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", port))
    s.listen(5)
    out("escutando TCP %d" % port)
    while True:
        c, a = s.accept()
        threading.Thread(target=handle, args=(c, a, port, idle), daemon=True).start()


def local_ips():
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80)); ips.add(s.getsockname()[0]); s.close()
    except Exception:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            ips.add(ip)
    except Exception:
        pass
    return sorted(ips)


def udp_logger(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", port))
    out("escutando logs UDP %d (mensagens do PS2)" % port)
    last = {}
    while True:
        d, a = s.recvfrom(2048)
        if d.startswith(b"MVC2-DISCOVER"):
            s.sendto(b"MVC2-SERVER", a)
            continue
        t = d.decode("latin-1").rstrip()
        if "PppGetUsbDeviceId" in t:
            continue
        key = "hb" if "hb:" in t else ("cnt" if "cnt:" in t else None)
        if key:
            if last.get(key) == t:
                continue
            last[key] = t
        if "TcpStat" in t:
            continue
        out("[PS2 %s] %s" % (a[0], t))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ports", default="9876,1000")
    ap.add_argument("--logport", type=int, default=9999)
    ap.add_argument("--idle", type=int, default=120, help="segundos de silencio antes de encerrar")
    a = ap.parse_args()
    for p in a.ports.split(","):
        threading.Thread(target=tcp_listener, args=(int(p), a.idle), daemon=True).start()
    threading.Thread(target=udp_logger, args=(a.logport,), daemon=True).start()
    out("IPs deste PC: " + ", ".join(local_ips()))
    out("pronto. Aguardando o PS2... (Ctrl+C para sair)")
    while True:
        time.sleep(1)
