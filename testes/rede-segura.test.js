// Prova que a conferência de links não alcança rede interna.
const test = require('node:test'), assert = require('node:assert'), dns = require('dns');
const { abrir, conferirUrl, ipPublico, resolver } = require('./rede-segura');
test('IPs internos, de documentação e de metadados são recusados', () => {
  for (const ip of ['127.0.0.1', '10.1.2.3', '172.20.0.1', '192.168.1.1', '169.254.169.254', '100.100.100.200', '0.0.0.0', '::1', '::', 'fe80::1', 'fd00:ec2::254', '::ffff:127.0.0.1', '::ffff:a9fe:a9fe', '64:ff9b::a00:1', '2002:7f00:1::', '2001:db8::1']) assert.equal(ipPublico(ip), false, ip);
  for (const ip of ['1.1.1.1', '2606:4700:4700::1111']) assert.equal(ipPublico(ip), true, ip);
});
test('endereços disfarçados são recusados', () => {
  for (const u of ['http://2130706433/', 'http://0x7f.1/', 'http://127.1/', 'http://[::1]/', 'http://localhost/', 'http://a.localhost/', 'http://metadata.google.internal/', 'https://u:s@exemplo.com/', 'https://exemplo.com:8080/', 'file:///etc/passwd']) assert.throws(() => conferirUrl(u), { code: 'RECUSADO' }, u);
});
test('redirecionamento para rede interna é recusado', async () => {
  const salto = para => async () => ({ status: 302, para });
  for (const para of ['http://169.254.169.254/latest/meta-data/', 'http://[::1]/', '//localhost/']) await assert.rejects(abrir('https://exemplo.com/', {}, 1000, salto(para)), { code: 'RECUSADO' });
  await assert.rejects(abrir('https://exemplo.com/', {}, 1000, salto('/de-novo')), { code: 'RECUSADO' });
});
const responder = (t, lista) => t.mock.method(dns, 'lookup', (h, o, cb) => cb(lista instanceof Error ? lista : null, lista));
const consultar = op => new Promise(ok => resolver('exemplo.com', op, (e, ...r) => ok(e ? e.code : r)));
const v4 = address => ({ address, family: 4 }), v6 = address => ({ address, family: 6 });
test('DNS simulado: basta um IP interno na resposta para recusar', async t => {
  for (const lista of [[v4('10.0.0.1')], [v4('1.1.1.1'), v4('10.0.0.1')], [v4('10.0.0.1'), v4('1.1.1.1')], [v6('2606:4700:4700::1111'), v4('169.254.169.254')], [v4('1.1.1.1'), v6('::1')], [v4('1.1.1.1'), v6('fd00:ec2::254')], [v6('::ffff:127.0.0.1')], []]) {
    responder(t, lista);
    for (const op of [{}, { all: true }]) assert.equal(await consultar(op), 'RECUSADO', JSON.stringify(lista));
    t.mock.restoreAll();
  }
});
test('DNS simulado: IP público passa, e nome inexistente não vira recusa', async t => {
  const lista = [v6('2606:4700:4700::1111'), v4('1.1.1.1')]; responder(t, lista);
  assert.deepEqual(await consultar({ all: true }), [lista]); assert.deepEqual(await consultar({}), ['2606:4700:4700::1111', 6]);
  t.mock.restoreAll(); responder(t, Object.assign(new Error('x'), { code: 'ENOTFOUND' })); assert.equal(await consultar({}), 'ENOTFOUND');
});
test('a conexão real usa o IP conferido: nada chega a um servidor local', async t => {
  let visitas = 0; const s = require('http').createServer((q, r) => { visitas++; r.end(); }); await new Promise(ok => s.listen(0, '127.0.0.1', ok));
  responder(t, [v4('127.0.0.1')]);
  await assert.rejects(abrir('http://exemplo.com/', {}, 2000), { code: 'RECUSADO' }); assert.equal(visitas, 0); s.close();
});
test('redirecionamento público é seguido, inclusive relativo', async () => {
  const passos = [{ status: 301, para: '/b' }, { status: 302, para: 'https://outro.com/c' }, { status: 200 }], vistos = [];
  const r = await abrir('https://exemplo.com/a', {}, 1000, async u => { vistos.push(u.href); return passos.shift(); });
  assert.deepEqual(vistos, ['https://exemplo.com/a', 'https://exemplo.com/b', 'https://outro.com/c']); assert.equal(r.status, 200);
});
