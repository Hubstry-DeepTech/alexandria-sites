-- Representação relacional do modelo canônico (pasta dados/). É derivada e descartável: a fonte de verdade é o GitHub.
CREATE SCHEMA alexandria;
SET search_path = alexandria;

CREATE DOMAIN identificador AS text CHECK (VALUE ~ '^[a-z0-9]+(-[a-z0-9]+)*$');
CREATE DOMAIN texto AS text CHECK (VALUE <> '');
CREATE TYPE natureza AS ENUM ('linguagem', 'software', 'servico_nuvem', 'protocolo_padrao', 'norma_metodo');
CREATE TYPE estado_afirmacao AS ENUM ('confirmada', 'a_confirmar', 'divergente', 'nao_se_aplica');
CREATE TYPE tipo_fonte AS ENUM ('primaria', 'secundaria', 'terciaria', 'nao_classificada');
CREATE TYPE estado_link AS ENUM ('acessivel', 'nao_verificada', 'quebrada', 'recusada');
CREATE TYPE regime_licenca AS ENUM ('software_aberto', 'especificacao_aberta', 'servico_proprietario', 'software_proprietario');
CREATE TYPE precisao AS ENUM ('ano', 'mes', 'dia');
CREATE TYPE idioma AS ENUM ('en', 'es');
CREATE TYPE site AS ENUM ('geral', 'dev');

CREATE TABLE colecao (
  unica boolean PRIMARY KEY DEFAULT true CHECK (unica),
  versao_esquema texto NOT NULL,
  atlas_versao texto NOT NULL,
  atlas_sha256 text NOT NULL CHECK (atlas_sha256 ~ '^[0-9a-f]{64}$')
);

-- Taxonomia do Atlas de Gestão de TI
CREATE TABLE atlas_posicao (posicao_id identificador PRIMARY KEY, ordem int NOT NULL UNIQUE, nome texto NOT NULL UNIQUE, tipo texto NOT NULL);
CREATE TABLE atlas_subarea (subarea_id identificador PRIMARY KEY, ordem int NOT NULL UNIQUE, nome texto NOT NULL, posicao_id identificador NOT NULL REFERENCES atlas_posicao);

CREATE TABLE fonte (
  fonte_id text PRIMARY KEY CHECK (fonte_id ~ '^f-[0-9a-f]{10}$'),
  endereco text NOT NULL UNIQUE CHECK (endereco ~ '^https?://'),
  titulo texto, organizacao texto,
  tipo_fonte tipo_fonte NOT NULL,
  classificacao text CHECK (classificacao IN ('inferida', 'revisada')),
  data_acesso date,
  link_estado estado_link NOT NULL, link_data date NOT NULL, link_codigo int,
  CHECK ((tipo_fonte = 'nao_classificada') = (classificacao IS NULL))
);

CREATE TABLE item (
  item_id identificador PRIMARY KEY,
  nome texto NOT NULL UNIQUE,
  natureza natureza NOT NULL,
  subtipo identificador,
  dominio identificador NOT NULL,
  classificacao text NOT NULL CHECK (classificacao IN ('proposta', 'aprovada')),
  autoria texto NOT NULL, organizacao texto NOT NULL, proposito texto NOT NULL,
  documentacao text NOT NULL REFERENCES fonte,
  UNIQUE (item_id, natureza),
  -- Só as linguagens não têm subtipo
  CHECK ((natureza = 'linguagem') = (subtipo IS NULL))
);
CREATE TABLE item_area (item_id identificador REFERENCES item, ordem int, subarea_id identificador NOT NULL REFERENCES atlas_subarea, PRIMARY KEY (item_id, ordem), UNIQUE (item_id, subarea_id));

-- Atributos próprios de cada natureza. A chave composta impede ligar, por exemplo, uma norma a operadores de linguagem
CREATE TABLE item_tecnico (
  item_id identificador PRIMARY KEY, natureza natureza NOT NULL CHECK (natureza IN ('linguagem', 'software', 'servico_nuvem')),
  exemplo texto, condicional texto, repeticao texto, licenca texto, regime regime_licenca, nota_licenca texto,
  FOREIGN KEY (item_id, natureza) REFERENCES item (item_id, natureza)
);
CREATE TABLE item_referencia (
  item_id identificador PRIMARY KEY, natureza natureza NOT NULL CHECK (natureza IN ('norma_metodo', 'protocolo_padrao')),
  versao_vigente texto, ambito texto, licenca texto, regime regime_licenca, nota_licenca texto,
  FOREIGN KEY (item_id, natureza) REFERENCES item (item_id, natureza),
  CHECK (natureza <> 'norma_metodo' OR (ambito IS NOT NULL AND licenca IS NULL AND regime IS NULL AND nota_licenca IS NULL))
);
CREATE TABLE item_paradigma (item_id identificador REFERENCES item_tecnico, ordem int, valor texto NOT NULL, PRIMARY KEY (item_id, ordem));
CREATE TABLE item_recurso (item_id identificador REFERENCES item_tecnico, ordem int, valor texto NOT NULL, PRIMARY KEY (item_id, ordem));
CREATE TABLE item_operador_matematico (item_id identificador REFERENCES item_tecnico, ordem int, valor texto NOT NULL, PRIMARY KEY (item_id, ordem));
CREATE TABLE item_operador_logico (item_id identificador REFERENCES item_tecnico, ordem int, valor texto NOT NULL, PRIMARY KEY (item_id, ordem));
CREATE TABLE item_ferramenta (item_id identificador REFERENCES item_tecnico, ordem int, valor texto NOT NULL, PRIMARY KEY (item_id, ordem));
CREATE TABLE item_biblioteca (item_id identificador REFERENCES item_tecnico, ordem int, valor texto NOT NULL, PRIMARY KEY (item_id, ordem));
CREATE TABLE item_sistema (item_id identificador REFERENCES item_tecnico, ordem int, valor texto NOT NULL, PRIMARY KEY (item_id, ordem));

CREATE TABLE evento (
  item_id identificador REFERENCES item, evento_id identificador, ordem int NOT NULL,
  tipo_evento text NOT NULL CHECK (tipo_evento ~ '^[a-z0-9_]+$'),
  data date NOT NULL, precisao precisao NOT NULL, descricao texto,
  PRIMARY KEY (item_id, evento_id), UNIQUE (item_id, ordem),
  -- Com precisão de ano ou mês, a parte desconhecida fica no primeiro dia
  CHECK (precisao = 'dia' OR data = date_trunc(CASE precisao WHEN 'ano' THEN 'year' ELSE 'month' END, data::timestamp)::date)
);

-- Só textos: datas, fontes e classificação têm um registro único, em português
CREATE TABLE item_traducao (
  item_id identificador REFERENCES item, idioma idioma, proposito texto NOT NULL, autoria texto NOT NULL, organizacao texto NOT NULL, licenca texto, nota_licenca texto,
  PRIMARY KEY (item_id, idioma)
);
CREATE TABLE evento_traducao (
  item_id identificador, evento_id identificador, idioma idioma, descricao texto NOT NULL,
  PRIMARY KEY (item_id, evento_id, idioma),
  FOREIGN KEY (item_id, evento_id) REFERENCES evento (item_id, evento_id), FOREIGN KEY (item_id, idioma) REFERENCES item_traducao
);

CREATE TABLE afirmacao (
  item_id identificador REFERENCES item, ordem int,
  alvo text NOT NULL,
  -- Preenchido quando a afirmação trata da data de um evento; garante que o evento existe
  evento_id identificador GENERATED ALWAYS AS (CASE WHEN alvo LIKE 'eventos/%' THEN split_part(alvo, '/', 2) END) STORED,
  valor jsonb NOT NULL, estado estado_afirmacao NOT NULL,
  referencia_editorial boolean NOT NULL, motivo texto, data_conferencia date,
  PRIMARY KEY (item_id, ordem),
  FOREIGN KEY (item_id, evento_id) REFERENCES evento (item_id, evento_id),
  CHECK (alvo ~ '^(nome|autoria|organizacao|proposito|eventos/[a-z0-9-]+/(data|tipo_evento|descricao)|atributos/[a-z_]+|publicacao/(geral|dev)/(memoria|memoria_grupo|alvo_compilacao|ambiente_execucao|plataformas))$'),
  CHECK (estado NOT IN ('confirmada', 'divergente') OR data_conferencia IS NOT NULL)
);
CREATE UNIQUE INDEX uma_referencia_por_alvo ON afirmacao (item_id, alvo) WHERE referencia_editorial;
CREATE TABLE evidencia (
  item_id identificador, afirmacao int, ordem int, fonte_id text NOT NULL REFERENCES fonte, localizacao texto,
  PRIMARY KEY (item_id, afirmacao, ordem), FOREIGN KEY (item_id, afirmacao) REFERENCES afirmacao (item_id, ordem)
);
CREATE TABLE relacao (item_id identificador REFERENCES item, ordem int, tipo text NOT NULL CHECK (tipo IN ('relacionado_a_linguagem')), destino identificador NOT NULL REFERENCES item, PRIMARY KEY (item_id, ordem), UNIQUE (item_id, tipo, destino));

CREATE TABLE publicacao (
  item_id identificador REFERENCES item, site site, posicao int NOT NULL CHECK (posicao > 0),
  categoria texto, subgrupo texto,
  memoria texto, memoria_grupo texto, alvo_compilacao texto, ambiente_execucao texto,
  PRIMARY KEY (item_id, site), UNIQUE (site, posicao),
  CHECK ((site = 'geral') = (categoria IS NOT NULL AND subgrupo IS NOT NULL))
);
CREATE TABLE publicacao_plataforma (item_id identificador, site site, ordem int, valor texto NOT NULL, PRIMARY KEY (item_id, site, ordem), FOREIGN KEY (item_id, site) REFERENCES publicacao);

-- Regras que cruzam tabelas, conferidas no fim da transação
CREATE FUNCTION conferir_afirmacao() RETURNS trigger LANGUAGE plpgsql SET search_path = alexandria AS $$
DECLARE atual jsonb;
BEGIN
  IF NEW.estado IN ('confirmada', 'divergente') AND NOT EXISTS (SELECT 1 FROM evidencia e WHERE e.item_id = NEW.item_id AND e.afirmacao = NEW.ordem) THEN
    RAISE EXCEPTION '%: % sem evidência', NEW.item_id, NEW.alvo USING ERRCODE = 'check_violation';
  END IF;
  IF NEW.referencia_editorial AND (NEW.evento_id IS NOT NULL OR NEW.alvo IN ('nome', 'autoria', 'organizacao', 'proposito')) THEN
    IF NEW.evento_id IS NOT NULL AND NEW.alvo NOT LIKE '%/data' THEN
      SELECT to_jsonb(v) -> split_part(NEW.alvo, '/', 3) INTO atual FROM evento v WHERE item_id = NEW.item_id AND evento_id = NEW.evento_id;
    ELSIF NEW.evento_id IS NOT NULL THEN
      SELECT to_jsonb(left(data::text, CASE precisao WHEN 'ano' THEN 4 WHEN 'mes' THEN 7 ELSE 10 END)) INTO atual FROM evento WHERE item_id = NEW.item_id AND evento_id = NEW.evento_id;
    ELSE
      SELECT to_jsonb(i) -> NEW.alvo INTO atual FROM item i WHERE i.item_id = NEW.item_id;
    END IF;
    IF atual IS DISTINCT FROM NEW.valor THEN
      RAISE EXCEPTION '%: % publicado difere da afirmação de referência', NEW.item_id, NEW.alvo USING ERRCODE = 'check_violation';
    END IF;
  END IF;
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER afirmacao_coerente AFTER INSERT OR UPDATE ON afirmacao DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION conferir_afirmacao();
