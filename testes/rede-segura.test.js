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
test('nome público que aponta para IP interno é recusado na conexão', t => {
  t.mock.method(dns, 'lookup', (h, o, cb) => cb(null, [{ address: '1.1.1.1', family: 4 }, { address: '10.0.0.1', family: 4 }]));
  resolver('exemplo.com', {}, e => assert.equal(e.code, 'RECUSADO'));
});
