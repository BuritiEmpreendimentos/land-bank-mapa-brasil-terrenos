export const fmtNum = (n) => (n != null && !isNaN(n)) ? n.toLocaleString('pt-BR') : '-';

export const fmtBRL = (n) => {
  if (n == null || isNaN(n)) return '-';
  if (Math.abs(n) >= 1000) {
    const bi = n / 1000;
    return 'R$ ' + bi.toLocaleString('pt-BR', {
      minimumFractionDigits: bi % 1 === 0 ? 0 : 2,
      maximumFractionDigits: 2
    }) + ' bi';
  }
  return 'R$ ' + n.toLocaleString('pt-BR', {
    minimumFractionDigits: n % 1 === 0 ? 0 : 1,
    maximumFractionDigits: 1
  }) + ' mi';
};

// A área vem da planilha em m² (coluna "Area Vendável Total m2") e é exibida em m², sem conversão.
export const fmtArea = (n) => n
  ? Number(n).toLocaleString('pt-BR', { minimumFractionDigits: 0, maximumFractionDigits: 0 }) + ' m²'
  : '-';

export function isLinked(item) {
  return !!(item.e && item.e.regional !== null && item.e.regional !== undefined);
}

// ===== ETAPAS DO TERRENO =====
// As quatro etapas que antecedem o lançamento, na ordem do processo: projeto de
// urbanismo, projetos de engenharia, aprovação e registro em cartório. É a ordem
// em que a área as descreveu na reunião de levantamento e a das colunas da
// planilha. A ficha, os filtros e os totais do painel usam esta lista: a ordem
// daqui é a ordem das três telas, e não se muda sem a área.
// A ficha e os filtros mostram o estado como vem do dado, sem decidir regra:
// "EM ANDAMENTO" é um estado próprio. As etapas não são estritamente sequenciais
// na planilha (há área com aprovação concluída e engenharia pendente), por isso
// cada uma tem o seu estado e nenhuma depende da anterior. `curto` é o nome que
// cabe na ficha e no filtro; `nome` é o nome inteiro, mostrado na dica.
export const ETAPAS = [
  { campo: 'etapa_urbanismo',  nome: 'Projeto de urbanismo',   curto: 'Urbanismo' },
  { campo: 'etapa_engenharia', nome: 'Projetos de engenharia', curto: 'Engenharia' },
  { campo: 'etapa_aprovacao',  nome: 'Aprovação',              curto: 'Aprovação' },
  { campo: 'etapa_registro',   nome: 'Registro em cartório',   curto: 'Registro' },
];

const ESTADOS_ETAPA = {
  'SIM':          { estado: 'sim',       rotulo: 'Concluído' },
  'EM ANDAMENTO': { estado: 'andamento', rotulo: 'Em andamento' },
  'NAO':          { estado: 'nao',       rotulo: 'Pendente' },
};

// Valor da planilha -> { estado, rotulo }. Ignora maiúsculas, acentos e espaços
// sobrando. Vazio vira "Sem informação"; valor fora do padrão aparece como veio,
// para a tela não esconder o que a planilha diz.
export function estadoDaEtapa(valor) {
  const texto = valor == null ? '' : String(valor).replace(/\s+/g, ' ').trim();
  if (!texto) return { estado: 'vazio', rotulo: 'Sem informação' };
  const chave = texto.normalize('NFD').replace(/\p{M}/gu, '').toUpperCase();
  return ESTADOS_ETAPA[chave] || { estado: 'outro', rotulo: texto };
}

// Quantos terrenos estão em cada estado, por etapa, para os totais do painel.
// Uma linha por etapa presente no dado: { campo, nome, curto, sim, andamento, nao, outros }.
// "outros" junta sem informação e valor fora do padrão. Devolve [] quando nenhum
// item traz as etapas (dado antigo, ou recorte vazio).
export function contarEtapas(itens) {
  const linhas = [];
  ETAPAS.forEach(etapa => {
    const linha = { ...etapa, sim: 0, andamento: 0, nao: 0, outros: 0 };
    let presentes = 0;
    itens.forEach(item => {
      if (!isLinked(item) || !(etapa.campo in item.e)) return;
      presentes++;
      const { estado } = estadoDaEtapa(item.e[etapa.campo]);
      if (estado === 'sim' || estado === 'andamento' || estado === 'nao') linha[estado]++;
      else linha.outros++;
    });
    if (presentes > 0) linhas.push(linha);
  });
  return linhas;
}

// Estados que existem no dado para uma etapa, para montar o filtro: os conhecidos
// primeiro, nesta ordem; valor fora do padrão vai para o fim, em ordem alfabética.
// Devolve [] quando o data.json não traz o campo (dado gerado antes das etapas).
const ORDEM_ESTADOS_ETAPA = ['Concluído', 'Em andamento', 'Pendente', 'Sem informação'];

export function opcoesDeEtapa(itens, campo) {
  const rotulos = new Set();
  itens.forEach(item => {
    if (isLinked(item) && campo in item.e) rotulos.add(estadoDaEtapa(item.e[campo]).rotulo);
  });
  const posicao = r => { const i = ORDEM_ESTADOS_ETAPA.indexOf(r); return i === -1 ? ORDEM_ESTADOS_ETAPA.length : i; };
  return [...rotulos].sort((a, b) => posicao(a) - posicao(b) || a.localeCompare(b, 'pt-BR'));
}

export function getCentroid(item) {
  if (item.c) return item.c;
  if (item.p && item.p.length > 0 && item.p[0].length > 0) {
    const coords = item.p[0];
    const lat = coords.reduce((s, c) => s + c[0], 0) / coords.length;
    const lng = coords.reduce((s, c) => s + c[1], 0) / coords.length;
    return [lat, lng];
  }
  return null;
}
