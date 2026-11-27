# 🔥 Assistente de Queimadas

[![Tests](https://github.com/RaianeBatista/assistente-queimadas/actions/workflows/tests.yml/badge.svg)](https://github.com/RaianeBatista/assistente-queimadas/actions/workflows/tests.yml)

Assistente de IA que combina **dados quase em tempo real de focos de calor** com **RAG** (busca em documentos oficiais) para responder perguntas sobre queimadas na Região Norte do Brasil, sempre citando a fonte.

> **Status: em desenvolvimento.** A consulta e filtragem de focos (NASA FIRMS + IBGE) e a gravação no Supabase já funcionam. RAG e API serão desenvolvidos nas próximas etapas.

## O problema

Os dados de queimadas são públicos, mas ficam espalhados entre satélites, painéis e boletins em PDF. Responder "o que está acontecendo no meu município hoje?" exige juntar tudo isso manualmente. Este projeto reúne essas fontes e as explica em linguagem simples.

## O que já funciona

- Consulta os focos de calor dos últimos 2 dias na **NASA FIRMS** (satélite VIIRS NOAA-21) para a Região Norte.
- Filtra os focos pelos **limites municipais oficiais do IBGE**, por UF ou por município, e não apenas por caixa de coordenadas.
- Aceita nomes de município com ou sem acento e com qualquer combinação de maiúsculas.
- Converte os focos para o formato da tabela e grava em lotes no **Supabase**, usando upsert para evitar duplicatas.
- Falhas de rede e de API geram mensagens de erro que **não expõem a chave de acesso**.

## Roadmap

- [x] Consulta de focos de calor (NASA FIRMS) com filtro por UF e município
- [ ] Cliente das APIs de queimadas (INPE e Painel do Fogo/Censipam)
- [x] Testes automatizados (pytest) para filtros e conversão de registros
- [x] Armazenamento no Supabase (Postgres + pgvector)
- [ ] Ingestão de boletins e documentos oficiais (chunking e embeddings)
- [ ] Assistente com RAG e citação de fontes
- [ ] API (FastAPI) e painel com mapa
- [ ] Conjunto de avaliação do assistente (fidelidade às fontes, alucinação)

## Fontes de dados

| Fonte | Uso |
|---|---|
| [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/) | Focos de calor quase em tempo real (VIIRS) |
| [IBGE](https://servicodados.ibge.gov.br/api/docs) | Limites de estados e municípios |
| [Painel do Fogo (Censipam)](https://panorama.sipam.gov.br/painel-do-fogo/index.html) | Eventos de fogo e boletins (em integração) |
| [INPE Queimadas](https://www.inpe.br/queimadas) | Focos de calor e histórico (em integração) |

*Reconhecemos o uso de dados do Fire Information for Resource Management System (FIRMS) da NASA, parte do Earth Observing System Data and Information System (EOSDIS).*

## Estrutura

```text
.github/
  workflows/
    tests.yml
src/
  db.py
  inpe_client.py
  nasa_firms.py
scripts/
  inspect_firms.py
  ingest_pa_fires.py
tests/
sql/
  001_focos_calor.sql
.env.example
requirements.txt
```

## Configuração

Crie e ative o ambiente virtual na raiz do projeto.

No PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Se a execução de scripts estiver bloqueada no PowerShell, libere-a só para a
janela atual com `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`,
ou use diretamente `.\.venv\Scripts\python.exe` sem ativar o ambiente.

No Linux ou macOS:

```bash
python -m venv .venv
source .venv/bin/activate
```

Instale as dependências:

```bash
python -m pip install -r requirements.txt
```

Copie `.env.example` para `.env` e preencha as configurações locais. O arquivo
`.env` contém sua chave e **não deve ser commitado**.

Execute uma vez o script `sql/001_focos_calor.sql` no SQL Editor do Supabase
para criar a tabela e conceder permissões de leitura/gravação à role de servidor.
Mantenha `SUPABASE_SECRET_KEY` somente no `.env`; nunca a use em código cliente.

## Testes

No Windows (PowerShell), ative o ambiente virtual e execute o comando a partir
da raiz do repositório:

```powershell
python -m pytest
```

Para executar somente os testes de NASA FIRMS:

```powershell
python -m pytest tests\test_nasa_firms.py
```

Se estiver dentro da pasta `tests`, volte à raiz com `cd ..` antes de executar.

## Consulta NASA FIRMS

Solicite uma chave gratuita (`MAP_KEY`) no site do FIRMS, configure
`NASA_FIRMS_MAP_KEY` no arquivo `.env` e execute, a partir da raiz do projeto:

```powershell
.\.venv\Scripts\python.exe src\nasa_firms.py
```

O script consulta uma caixa que abrange a Região Norte e usa os limites
municipais oficiais do IBGE para filtrar os focos por UF ou município. Informe
uma UF (por exemplo, `PA`) e, opcionalmente, o município; use `TODAS` para
consultar toda a região. Com `TODAS`, um município pode ser informado como
`UF/Nome` (por exemplo, `PA/Itaituba`). Pressione Enter para não aplicar o
filtro municipal.

Os limites são obtidos online pela API do IBGE. A API de área da NASA aceita
de 1 a 5 dias por consulta; o script está configurado para 2 dias.

## Gravar focos no Supabase

O exemplo `scripts/ingest_pa_fires.py` consulta os focos do Pará e os grava na
tabela `focos_calor` com upsert. Execute a partir da raiz:

```powershell
python -m scripts.ingest_pa_fires
```

Para inspecionar a resposta bruta da NASA sem gravar no banco:

```powershell
python -m scripts.inspect_firms
```

## Limitações e uso responsável

- **Foco de calor não é incêndio confirmado.** É uma detecção de anomalia térmica por satélite, sujeita a falsos positivos, e nem todo fogo é detectado.
- **O nível de confiança importa.** Nos dados VIIRS, a coluna `confidence` traz `l` (baixa), `n` (nominal) ou `h` (alta).
- **Horários em UTC.** `acq_time` e `adquirido_em` são armazenados em UTC. Para exibição local, use o fuso do estado: AC UTC−5; AM, RO e RR UTC−4; AP, PA e TO UTC−3.
- **A amostra é parcial.** A consulta usa um único satélite e 2 dias, então a contagem não representa o total de queimadas.
- **Este projeto não substitui alertas oficiais.** Em caso de incêndio, acione o Corpo de Bombeiros ou a Defesa Civil.

## Autoria

Projeto de estudo desenvolvido por [@RaianeBatista](https://github.com/RaianeBatista).

## Licença

[MIT](LICENSE)
