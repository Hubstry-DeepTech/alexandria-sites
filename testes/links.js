// Confere os endereços de documentação e de fonte cadastrados em dados/fontes.json. Uso: node testes/links.js
// Um site que bloqueia robôs fica como "não verificado automaticamente": não é link validado nem link quebrado.
const { abrir } = require('./rede-segura');
const fontes = require('../dados/fontes.json');
const UA = { 'user-agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36', accept: 'text/html,*/*' };
async function ver(f) {
  for (let t = 0; t < 2; t++) {
    try { const r = await abrir(f.endereco, UA); return { f, s: r.status, mudou: new URL(r.url).host !== new URL(f.endereco).host ? r.url : '' }; }
    catch (e) { if (t || e.code === 'RECUSADO') return { f, s: e.code || e.name, mudou: '' }; }
  }
}
const estado = s => s === 200 ? 'acessivel' : s === 'RECUSADO' ? 'recusada' : [404, 410, 'ENOTFOUND'].includes(s) ? 'quebrada' : 'nao_verificada';
(async () => {
  const fila = [...fontes], out = [];
  await Promise.all(Array.from({ length: 12 }, async () => { while (fila.length) out.push(await ver(fila.shift())); }));
  const de = e => out.filter(o => estado(o.s) === e), linha = o => `  ${o.s} | ${o.f.endereco}${o.mudou ? ' -> ' + new URL(o.mudou).host : ''}`;
  console.log(`RESUMO acessíveis=${de('acessivel').length} quebrados=${de('quebrada').length} recusados por segurança=${de('recusada').length} não verificados automaticamente=${de('nao_verificada').length}`);
  console.log('QUEBRADOS\n' + de('quebrada').map(linha).join('\n'));
  console.log('RECUSADOS POR SEGURANÇA (a conferência não conectou; o link pode até existir)\n' + de('recusada').map(linha).join('\n'));
  console.log('NÃO VERIFICADOS AUTOMATICAMENTE (exigem conferência por outro meio)\n' + de('nao_verificada').map(linha).join('\n'));
  console.log('ESTADO DIFERENTE DO REGISTRADO\n' + out.filter(o => estado(o.s) !== o.f.verificacao_automatica.estado).map(o => `  ${o.f.verificacao_automatica.estado} -> ${estado(o.s)}${linha(o)}`).join('\n'));
  process.exit(de('quebrada').length || de('recusada').length ? 1 : 0);
})();
