# 🔥 Assistente de Queimadas

[![Tests](https://github.com/RaianeBatista/assistente-queimadas/actions/workflows/tests.yml/badge.svg)](https://github.com/RaianeBatista/assistente-queimadas/actions/workflows/tests.yml)

Assistente de IA que combina **dados quase em tempo real de focos de calor** com **RAG** (busca em documentos oficiais) para responder perguntas sobre queimadas na Região Norte do Brasil, sempre citando a fonte.

> **Status: em desenvolvimento.** A consulta e filtragem de focos (NASA FIRMS + IBGE), a gravação no Supabase e o pipeline inicial de RAG já funcionam. API e painel ainda estão no roadmap; as respostas do RAG continuam em avaliação.

## O problema

Os dados de queimadas são públicos, mas ficam espalhados entre satélites, painéis e boletins em PDF. Responder "o que está acontecendo no meu município hoje?" exige juntar tudo isso manualmente. Este projeto reúne essas fontes e as explica em linguagem simples.

## O que já funciona

- Consulta os focos de calor dos últimos 2 dias na **NASA FIRMS** (satélite VIIRS NOAA-21) para a Região Norte.
- Filtra os focos pelos **limites municipais oficiais do IBGE**, por UF ou por município, e não apenas por caixa de coordenadas.
- Aceita nomes de município com ou sem acento e com qualquer combinação de maiúsculas.
- Converte os focos para o formato da tabela e grava em lotes no **Supabase**, usando upsert para evitar duplicatas.
- Falhas de rede e de API geram mensagens de erro que **não expõem a chave de acesso**.
- Extrai boletins em PDF, divide o texto em trechos por página, gera embeddings localmente com **Ollama** e os indexa no **Supabase pgvector**.
- Busca trechos por similaridade semântica e usa **Groq** para gerar respostas com referências a documento e página.
- Inclui avaliações iniciais de recuperação e de respostas. Elas já detectaram erros de associação entre bioma e contagem e de citação, então os resultados ainda precisam de revisão.

## Roadmap

- [x] Consulta de focos de calor (NASA FIRMS) com filtro por UF e município
- [ ] Cliente das APIs de queimadas (INPE e Painel do Fogo/Censipam)
- [x] Testes automatizados (pytest) para filtros e conversão de registros
- [x] Armazenamento no Supabase (Postgres + pgvector)
- [x] Ingestão de boletins e documentos oficiais (chunking e embeddings)
- [x] Assistente inicial com RAG e referências a fontes
- [x] Avaliação inicial da recuperação e das respostas
- [ ] Melhorar a confiabilidade factual do RAG e validar citações em cada afirmação
- [ ] API (FastAPI) e painel com mapa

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
  document_rag.py
  groq_client.py
  inpe_client.py
  nasa_firms.py
scripts/
  ask_documents.py
  evaluate_answers.py
  evaluate_retrieval.py
  ingest_documents.py
  inspect_firms.py
  ingest_pa_fires.py
  search_documents.py
sql/
  001_focos_calor.sql
  002_document_chunks.sql
evaluation/
  rag_cases.json
tests/
  test_answer_evaluation.py
  test_db.py
  test_document_rag.py
  test_groq_client.py
  test_nasa_firms.py
  test_retrieval_evaluation.py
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

## RAG dos documentos

O pipeline extrai texto com `pypdf`, divide o conteúdo em trechos com sobreposição
e gera embeddings localmente com o Ollama e o modelo multilíngue `embeddinggemma`.
Os vetores e os metadados de arquivo/página ficam no Supabase com pgvector.
Quando os trechos recuperados indicam divergência entre o título da seção e o
bioma citado no parágrafo, perguntas que pedem um total agregado recebem uma
resposta determinística que apresenta os valores separadamente e não calcula um
total não confiável. Nos demais casos, o Groq recebe somente a pergunta e os
trechos recuperados e devolve afirmações com citações literais de apoio em
formato estruturado. O programa verifica se cada citação existe no trecho
indicado e acrescenta os rótulos `[S#]`; tenta corrigir uma resposta com
evidências inválidas uma vez e bloqueia a saída se a validação continuar
falhando. Essa checagem confirma a origem do texto citado, mas não substitui a
avaliação semântica da afirmação.

1. Instale a nova dependência e baixe o modelo local:

   ```powershell
   python -m pip install -r requirements.txt
   ollama pull embeddinggemma
   ```

2. No SQL Editor do Supabase, execute uma vez `sql/002_document_chunks.sql`.
3. Acrescente `OLLAMA_BASE_URL`, `OLLAMA_EMBEDDING_MODEL`, `GROQ_API_KEY` e
   `GROQ_MODEL` ao `.env`. Use a chave do Groq apenas no `.env`; nunca a envie
   pelo chat ou a comite no Git.
4. Na raiz do projeto, indexe os PDFs que estão nessa pasta:

   ```powershell
   python -m scripts.ingest_documents
   ```

5. Inspecione os trechos encontrados pela busca semântica:

   ```powershell
   python -m scripts.search_documents "Quais regiões são mencionadas?"
   ```

6. Faça uma pergunta e receba uma resposta do Groq com referências aos trechos:

   ```powershell
   python -m scripts.ask_documents "O que o relatório informa sobre eventos de fogo?"
   ```

`search_documents` testa a recuperação sem chamar o Groq; `ask_documents` usa
essa recuperação e envia apenas os trechos selecionados e a pergunta ao Groq.
Quando a página contém um título `EVENTOS DE FOGO: <bioma>`, esse contexto é
preservado nos demais trechos da página para evitar que o chunking separe o
título do dado correspondente. Após alterar essa regra, execute novamente
`python -m scripts.ingest_documents` para atualizar os trechos e embeddings no
Supabase.
Páginas sem texto extraível são avisadas; PDFs digitalizados podem exigir OCR,
que ainda não faz parte desta primeira versão. A dimensão dos vetores é 768;
se trocar o modelo de embeddings, a tabela e o índice precisam ser recriados e
os documentos indexados novamente.

### Avaliar a recuperação

O conjunto `evaluation/rag_cases.json` contém perguntas e páginas de referência
conferidas nos PDFs. Para comparar os trechos recuperados com essas referências,
execute:

```powershell
python -m scripts.evaluate_retrieval
```

O relatório mostra **Hit@k** (se apareceu uma página esperada), **MRR@k**
(posição média das páginas relevantes) e **evidência textual@k** (se os termos
de referência aparecem juntos em um trecho da página esperada). Essa avaliação
mede a recuperação, não prova que a resposta gerada pelo LLM esteja correta;
revise as citações e os fatos antes de apresentar respostas.

Para avaliar também as respostas do Groq contra fatos e páginas esperados:

```powershell
python -m scripts.evaluate_answers
```

Esse comando faz uma chamada ao Groq por caso avaliado. Para limitar chamadas,
selecione os casos pelo identificador, por exemplo:

```powershell
python -m scripts.evaluate_answers --case-id amazon-active-events-2024 --case-id ambiguous-active-events-2024
```

As verificações automáticas cobrem termos esperados/proibidos e citações, mas
também conferem se os fatos-chave aparecem em frases citadas. Elas não
substituem a revisão humana do significado da resposta.

## Mapa rápido dos focos de calor

Instale as dependências e execute a API a partir da raiz:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn src.api:app --reload
```

A aplicação ficará disponível em `http://127.0.0.1:8000`. Na página principal,
selecione uma UF e, opcionalmente, um município para ver os focos no mapa.
Os dados vêm da NASA FIRMS para o satélite VIIRS NOAA-21 nos últimos dois dias.
A exibição usa os limites oficiais do IBGE para não misturar municípios ou estados.
Na mesma página, pergunte sobre os focos: o assistente consulta novamente a NASA
com os filtros selecionados e usa o Groq para responder com base nesses dados.
Configure `NASA_FIRMS_MAP_KEY`, `GROQ_API_KEY` e `GROQ_MODEL` no `.env`.
As respostas não substituem alertas oficiais, e as coordenadas são exibidas
somente para as detecções com maior FRP quando a pergunta pede localizações.

Verifique o estado da aplicação:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health"
```

Consulte os dados diretamente em JSON:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/fires?uf=PA&municipality=Itaituba"
```


.\.venv\Scripts\Activate.ps1
python src\nasa_firms.py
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
uma UF ou o nome do estado (por exemplo, `PA` ou `Pará`), em qualquer
combinação de maiúsculas/minúsculas, e, opcionalmente, o município; nomes de
município também aceitam variações de caixa e acentuação. Use `TODAS` para
consultar toda a região. Com `TODAS`, informe o município como `UF/Nome` ou
`Estado/Nome` (por exemplo, `PA/Itaituba` ou `Pará/Itaituba`). Pressione Enter
para não aplicar o filtro municipal.

Os limites são obtidos online pela API do IBGE. A API de área da NASA aceita
de 1 a 5 dias por consulta; o script está configurado para 2 dias.

## Gravar focos no Supabase

O exemplo `scripts/ingest_pa_fires.py` consulta os focos do Pará e os grava na
tabela `focos_calor` com upsert. Execute a partir da raiz:

```powershell
python -m scripts.ingest_pa_fires
```

Para consultar os 20 registros mais recentes, abra `sql/query_fires.sql`,
cole o conteúdo no SQL Editor do Supabase e clique em **Run**. Para trazer
outra quantidade, altere o valor do `limit`.

O salvamento é feito por `salvar_focos` em `src/db.py`; o script de ingestão
chama essa função depois de buscar os dados da NASA. Para gravar, configure
`NASA_FIRMS_MAP_KEY`, `SUPABASE_URL` e `SUPABASE_SECRET_KEY` no `.env` e execute
`python -m scripts.ingest_pa_fires`. A tabela `focos_calor` precisa ter sido
criada no Supabase com o SQL de `sql/001_focos_calor.sql`.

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
