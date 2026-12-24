// Abre um endereço público e devolve só o código da resposta. Recusa rede interna, em cada redirecionamento e já no IP usado na conexão.
const http = require('http'), https = require('https'), dns = require('dns'), net = require('net');
const bloqueados = new net.BlockList();
for (const [ip, n] of [['0.0.0.0', 8], ['10.0.0.0', 8], ['100.64.0.0', 10], ['127.0.0.0', 8], ['169.254.0.0', 16], ['172.16.0.0', 12], ['192.0.0.0', 24], ['192.0.2.0', 24], ['192.88.99.0', 24], ['192.168.0.0', 16], ['198.18.0.0', 15], ['198.51.100.0', 24], ['203.0.113.0', 24], ['224.0.0.0', 4], ['240.0.0.0', 4]]) bloqueados.addSubnet(ip, n, 'ipv4');
const globalV6 = new net.BlockList(); globalV6.addSubnet('2000::', 3, 'ipv6');
// Faixas IPv6 reservadas ou que embutem um IPv4 (6to4, Teredo)
const especiaisV6 = new net.BlockList();
for (const [ip, n] of [['2001::', 23], ['2001:db8::', 32], ['2002::', 16], ['3fff::', 20]]) especiaisV6.addSubnet(ip, n, 'ipv6');
function ipPublico(ip) {
  const v = net.isIP(ip);
  if (v === 4) return !bloqueados.check(ip, 'ipv4');
  return v === 6 && globalV6.check(ip, 'ipv6') && !especiaisV6.check(ip, 'ipv6');
}
class Recusado extends Error { constructor(m) { super(m); this.code = 'RECUSADO'; } }
function conferirUrl(texto) {
  const u = new URL(texto), host = u.hostname.replace(/^\[|\]$/g, '');
  if (!['http:', 'https:'].includes(u.protocol) || u.username || u.password || u.port) throw new Recusado('endereço fora do padrão');
  if (net.isIP(host) ? !ipPublico(host) : !host.includes('.') || /\.(localhost|local|internal)\.?$/.test(host)) throw new Recusado('rede interna');
  return u;
}
// A conexão usa exatamente os IPs conferidos aqui; uma nova consulta de DNS não consegue trocá-los
function resolver(host, op, cb) {
  dns.lookup(host, { ...op, all: true }, (e, l) => {
    if (e) return cb(e);
    if (!l.length || l.some(x => !ipPublico(x.address))) return cb(new Recusado('rede interna'));
    op.all ? cb(null, l) : cb(null, l[0].address, l[0].family);
  });
}
function pedir(u, cabecalhos, limite) {
  return new Promise((ok, falha) => {
    const r = (u.protocol === 'https:' ? https : http).get(u, { headers: cabecalhos, lookup: resolver, autoSelectFamily: true, signal: AbortSignal.timeout(limite) }, x => { const s = { status: x.statusCode, para: x.headers.location }; x.on('error', () => {}); x.destroy(); ok(s); });
    r.on('error', falha);
  });
}
async function abrir(url, cabecalhos = {}, limite = 20000, um = pedir) {
  let u = conferirUrl(url);
  for (let i = 0; i < 8; i++) {
    const r = await um(u, cabecalhos, limite);
    if (![301, 302, 303, 307, 308].includes(r.status) || !r.para) return { status: r.status, url: u.href };
    u = conferirUrl(new URL(r.para, u).href);
  }
  throw new Recusado('redirecionamentos demais');
}
module.exports = { abrir, conferirUrl, ipPublico, resolver };
