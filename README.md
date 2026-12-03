# Análise Escolar do Ceará (Censo Escolar 2024 + IDEB)

> **Projeto aplicado de Ciência de Dados (MBA — Turma 13)** · Metodologia **CRISP-DM** com arquitetura **Zero Data Leakage**

Este projeto investiga a relação entre **condições estruturais das escolas** e **desempenho educacional** no Estado do Ceará, integrando os **Microdados do Censo Escolar da Educação Básica 2024 (INEP)** às notas oficiais do **IDEB** (Anos Iniciais, Anos Finais e Ensino Médio — edição 2025 com fallback 2023).

### Pergunta Norteadora

> **Quais perfis estruturais de escolas emergem dos dados do Censo Escolar e como a distribuição do IDEB varia dentro de escolas com condições semelhantes?**

### Diferencial Metodológico (Tipologia e Desempenho)

- **Zero Vazamento de Dados (*Zero Leakage*):** nenhuma variável de IDEB participa da etapa de clusterização. Os agrupamentos são formados **exclusivamente** por variáveis estruturais, institucionais, de infraestrutura, tecnologia, acessibilidade e porte escolar.
- **Avaliação Pós-Cluster + Outliers Positivos:** após identificar os perfis estruturais, avaliamos estatisticamente como o IDEB se distribui entre e dentro dos clusters para localizar **outliers positivos** — escolas que alcançam alto IDEB mesmo com infraestrutura restrita — servindo de **benchmarking para políticas públicas**.

---

## Graphical Abstract

![Graphical Abstract — Análise Escolar Ceará 2024 + IDEB](docs/imagens/graphical-abstract.png)

*Síntese visual no formato [Graphical Abstract (Elsevier)](https://www.elsevier.com/researcher/author/tools-and-resources/graphical-abstract): integração Censo Escolar 2024 + IDEB sem vazamento de dados, clusterização estrutural e identificação de outliers positivos.*

---

## Fluxo da Solução (Pipeline CRISP-DM)

```mermaid
flowchart LR
    A["Censo Escolar 2024<br/>(10.149 escolas CE × 426 cols)"] --> B["Cruzamento IDEB<br/>(AI + AF + EM por CO_ENTIDADE)"]
    B --> C["Curadoria e Índices<br/>(7.719 escolas ativas × 83 cols)"]
    C --> D["Pré-processamento<br/>(Zero Leakage: sem IDEB)"]
    D --> E["Clusterização Mista<br/>(K-Prototypes k=4 + HDBSCAN)"]
    E --> F["Variância Pós-Cluster<br/>(ANOVA / Kruskal-Wallis)"]
    F --> G["Outliers Positivos<br/>(366 escolas | 46 no Seg. 0)"]
```

---

## Objetivos e Resultados-Chave (OKRs)

- **Objetivo 1 — Estruturar e integrar a base educacional do Ceará (2024 + IDEB)**
  - Ingerir os microdados nacionais do Censo Escolar 2024 (`215.545` escolas × `426` colunas) e recortar o Ceará (`10.149` escolas).
  - Integrar as 3 planilhas oficiais do IDEB por `CO_ENTIDADE`, alcançando **3.750 escolas ativas com `IDEB_GERAL` válido** (`2.473` em Anos Iniciais, `2.025` em Anos Finais e `702` no Ensino Médio).
  - Tratar sentinelas do INEP (`88888`, `99999`, `9`) e construir **5 índices compostos (0–100)** (`INDICE_INFRA_BASICA`, `INDICE_DEPENDENCIAS`, `INDICE_TECNOLOGIA`, `INDICE_ACESSIBILIDADE` e `INDICE_INFRA_GERAL`) além de razões operacionais (`ALUNOS_POR_SALA`, `ALUNOS_POR_DOCENTE`, `EQUIP_POR_100_ALUNOS`).

- **Objetivo 2 — Descobrir os perfis estruturais das escolas cearenses**
  - Comparar **K-Prototypes** ($k=3..6$, dados mistos), **HDBSCAN** (baseado em densidade) e baselines (**K-Means**, **GMM**, **Ward**).
  - Validar a estabilidade dos 4 perfis estruturais obtidos pelo **K-Prototypes ($k=4$)** com acurácia de **93,83% ± 0,52%** em validação cruzada estratificada (5-fold CV) e projetar os clusters via **PCA** e **UMAP** ($R^2 \approx 0,96$).

- **Objetivo 3 — Avaliar a variância do IDEB e identificar outliers positivos para benchmarking**
  - Comprovar diferença estatisticamente significativa do IDEB entre perfis via **ANOVA** ($F = 177{,}86$, $p = 8{,}23 \times 10^{-108}$, $\eta^2 = 0{,}1247$) e **Kruskal-Wallis** ($H = 515{,}77$, $p = 1{,}82 \times 10^{-111}$, $\varepsilon^2 = 0{,}1369$).
  - Identificar **366 outliers positivos** intra-cluster ($Z \ge 1{,}5$ ou acima de $Q_3 + 1{,}5 \cdot \text{IQR}$), sendo **46 no Segmento 0** (menor infraestrutura).
  - Disponibilizar função de classificação e benchmarking (`classificar_escola`) para novas escolas.

---

## Principais Resultados para Apresentação

### 1. Tipologia Estrutural Encontrada (`K-Prototypes k=4`)

Os clusters foram ordenados de `0` a `3` pelo **`INDICE_INFRA_GERAL`** médio (do menor para o maior nível de infraestrutura):

| Segmento | Escolas Ativas | Infraestrutura Geral (0–100) | % Urbana | Rede Predominante | Matrículas (Mediana) | Escolas c/ IDEB | IDEB Médio (Mediana) | Outliers Positivos |
|:---:|---:|---:|---:|:---|---:|---:|---:|---:|
| **0 — Infraestrutura Restrita** | 1.973 | **41,89** | 35,1% | Municipal | 82 | 473 | **6,60** (6,30) | **46** |
| **1 — Rede Privada / Urbana** | 989 | **56,03** | 99,0% | Privada | 123 | 6 | **5,10** (4,55) | **1** |
| **2 — Intermediário Consolidado** | 2.914 | **60,87** | 63,0% | Municipal | 223 | 1.933 | **6,55** (6,20) | **220** |
| **3 — Alta Infraestrutura / Grande Porte** | 1.843 | **76,24** | 91,4% | Municipal | 462 | 1.338 | **5,50** (5,40) | **99** |

> **Leitura analítica essencial (nuance de etapa):**
> O `IDEB_GERAL` médio é maior nos segmentos `0` (`6,60`) e `2` (`6,55`) do que no segmento `3` (`5,50`) em grande parte pela **composição de etapas**: escolas municipais menores concentram **Anos Iniciais** (cuja escala de IDEB no Ceará é mais alta), enquanto o segmento `3` concentra escolas maiores de Anos Finais e Ensino Médio (rede estadual). Ao estratificar dentro de cada etapa, a separação entre perfis permanece significativa em **Anos Iniciais** ($p = 6{,}19 \times 10^{-4}$) e **Ensino Médio** ($p = 7{,}45 \times 10^{-4}$).

### 2. Outliers Positivos (Escolas Resilientes em Baixa Infraestrutura)

No **Segmento 0** (infraestrutura média `41,89 / 100`), **46 escolas** superaram seus pares com folga ($Z \ge 1{,}5$), alcançando notas de excelência mesmo com limitações físicas:

| Código | Escola | Município | Localização | Infraestrutura Geral | IDEB Geral | Z-Score Intra-Cluster |
|:---:|:---|:---|:---|---:|---:|---:|
| `23024461` | FRANCISCO ALEXANDRE DE CARVALHO EEIF | Senador Sá | Rural | 30,90 / 100 | **10,0** | +2,42 |
| `23086238` | ADRIANA GOMES DA SILVA FERNANDES ESC CID | Crateús | Rural | 38,89 / 100 | **10,0** | +2,42 |
| `23003782` | PEDRO RODRIGUES ALEXANDRINO EEF | Camocim | Rural | 40,98 / 100 | **10,0** | +2,42 |
| `23029340` | EMTI RAIMUNDO FERREIRA PASSOS | Pires Ferreira | Rural | 38,89 / 100 | **9,9** | +2,35 |
| `23115939` | ANTO FRANCISCO DE SOUSA EEF | Mombaça | Rural | 29,52 / 100 | **9,2** | +1,85 |

Municípios com maior concentração de outliers positivos nos segmentos de menor infraestrutura (`segmento <= 1`): **Pedra Branca** (4 escolas, IDEB médio `9,48`), **Massapê** (3, `9,47`), **Camocim** (3, `9,40`), **Guaraciaba do Norte** (3, `9,07`), **São Benedito** (3, `9,07`) e **Alcântaras** (2, `10,00`).

### 3. Galeria de Evidências Visuais

| Análise Exploratória (EDA) | Clusterização e HDBSCAN |
|:---:|:---:|
| ![Perfil Institucional](docs/imagens/eda/eda-2024-perfil-institucional.png) | ![Cotovelo K-Prototypes](docs/imagens/clusterizacao/cotovelo-kprototypes-2024.png) |
| ![Distribuição do IDEB](docs/imagens/eda/eda-2024-distribuicao-ideb.png) | ![Sensibilidade HDBSCAN](docs/imagens/clusterizacao/sensibilidade-hdbscan-2024.png) |

| Redução de Dimensionalidade (UMAP) | Regras de Associação (FP-Growth) |
|:---:|:---:|
| ![UMAP Clusters x Infra x IDEB](docs/imagens/reducao-dimensionalidade/umap-clusters-infra-ideb-2024.png) | ![Regras Associadas ao IDEB Alto](docs/imagens/associacao/regras-associacao-ideb-2024.png) |

| Variância Pós-Cluster e Outliers Positivos | Benchmarking em Baixa Infraestrutura |
|:---:|:---:|
| ![Avaliação IDEB por Cluster](docs/imagens/avaliacao-variancia/avaliacao-ideb-por-cluster-outliers-2024.png) | ![Outliers vs Baixo Desempenho](docs/imagens/benchmarking-politicas-publicas/bonus-outliers-vs-baixo-desempenho-2024.png) |

---

## Conteúdo (Notebooks)

Todos os notebooks estão em `notebooks/` executados de ponta a ponta com saídas salvas:

| Notebook | Fase CRISP-DM | Descrição e Principais Saídas |
|:---|:---|:---|
| [`00-dicionario-dados.ipynb`](notebooks/00-dicionario-dados.ipynb) | Entendimento dos Dados | Ingestão do Censo 2024 (CE), cruzamento com IDEB (AI/AF/EM), remoção de constantes e geração de `data/raw/escolas_ceara_2024.parquet` + `data/processed/dicionario.csv`. |
| [`01-analise-exploratoria.ipynb`](notebooks/01-analise-exploratoria.ipynb) | Entendimento dos Dados | Diagnóstico de nulos/sentinelas, perfil institucional, cobertura de infraestrutura, porte escolar e distribuição/correlações com o IDEB (`docs/imagens/eda/`). |
| [`02-ajustes-dados.ipynb`](notebooks/02-ajustes-dados.ipynb) | Preparação dos Dados | Filtro de escolas ativas (`7.719`), tratamento de códigos `88888`/`99999`/`9`, imputação transparente e engenharia dos 5 índices de infraestrutura + razões operacionais. |
| [`03-preparacao.ipynb`](notebooks/03-preparacao.ipynb) | Preparação dos Dados | Separação **Zero Leakage** (exclui IDEB), `log1p` + `StandardScaler` + `OneHotEncoder`, gerando matrizes para algoritmos numéricos e mistos + `models/preprocessor_escolas_2024.joblib`. |
| [`04-0-modelagem-cluster.ipynb`](notebooks/04-0-modelagem-cluster.ipynb) | Modelagem | Comparativo entre **K-Prototypes** (`k=3..6`), **HDBSCAN**, **K-Means**, **GMM** e **Ward**; seleção do `K-Prototypes (k=4)` e geração de `segmentos_escolas_2024.csv`. |
| [`04-1-modelagem-cotovelo.ipynb`](notebooks/04-1-modelagem-cotovelo.ipynb) | Modelagem | Curvas de cotovelo e Silhouette por algoritmo e análise de sensibilidade de `min_cluster_size` no HDBSCAN (`docs/imagens/clusterizacao/`). |
| [`04-2-modelagem-reducao.ipynb`](notebooks/04-2-modelagem-reducao.ipynb) | Modelagem | Projeções **PCA** e **UMAP** coloridas por segmento, infraestrutura e IDEB + explicabilidade dos eixos via `RandomForestRegressor` (`docs/imagens/reducao-dimensionalidade/`). |
| [`04-3-modelagem-associacao.ipynb`](notebooks/04-3-modelagem-associacao.ipynb) | Modelagem | Regras de associação (**FP-Growth**) conectando atributos estruturais e dependência administrativa a `IDEB_ALTO` e `IDEB_BAIXO` (`docs/imagens/associacao/`). |
| [`05-avaliacao.ipynb`](notebooks/05-avaliacao.ipynb) | Avaliação | Testes **ANOVA**, **Kruskal-Wallis**, tamanhos de efeito, **Mann-Whitney U (Bonferroni)**, detecção de **366 outliers positivos** e validação CV 5-fold (`docs/imagens/avaliacao-variancia/`). |
| [`06-implantacao.ipynb`](notebooks/06-implantacao.ipynb) | Implantação | Pipeline de inferência `classificar_escola(...)` para atribuir perfil estrutural e status de benchmarking a novas escolas. |
| [`07_modelagem_bonus.ipynb`](notebooks/07_modelagem_bonus.ipynb) | Aprofundamento | Comparação intra-estrato nos clusters de baixa infraestrutura (**47 Outliers Positivos vs. 132 Baixo Desempenho Q1**) e ranking municipal (`docs/imagens/benchmarking-politicas-publicas/`). |

---

## Utilização e Reprodução

### 1. Ambiente Python (`uv` / `venv`)

O projeto utiliza **Python 3.12** (fixado em [`.python-version`](.python-version)) com dependências travadas em [`uv.lock`](uv.lock) e [`pyproject.toml`](pyproject.toml).

```bash
# Clonar o repositório na branch de desenvolvimento
git clone https://github.com/tallesrr/T13-AnaliseEscolar.git
cd T13-AnaliseEscolar

# Instalar todas as dependências com uv
uv sync

# (Opcional no PowerShell com venv na pasta ./venv)
.\venv\Scripts\Activate.ps1
```

### 2. Dados Externos (não versionados no Git por excederem 100 MB)

Caso deseje reexecutar o [`00-dicionario-dados.ipynb`](notebooks/00-dicionario-dados.ipynb) a partir da origem, os arquivos oficiais do **INEP** devem ficar em `data/external/` (pasta ignorada no `.gitignore`):

1. **Microdados do Censo Escolar 2024** (`microdados_ed_basica_2024.csv` + Anexo I Dicionário):
   `https://download.inep.gov.br/dados_abertos/microdados_censo_escolar_2024.zip`
2. **Resultados do IDEB por Escola (Edição 2025 — séries 2023 e 2025):**
   - Anos Iniciais: `https://download.inep.gov.br/ideb/resultados/divulgacao_anos_iniciais_escolas_2025.zip`
   - Anos Finais: `https://download.inep.gov.br/ideb/resultados/divulgacao_anos_finais_escolas_2025.zip`
   - Ensino Médio: `https://download.inep.gov.br/ideb/resultados/divulgacao_ensino_medio_escolas_2025.zip`

*(Para rodar apenas a partir dos dados já ingeridos ou tratados, os arquivos `.parquet` em `data/raw/` e `data/processed/` já estão incluídos no repositório.)*

### 3. Comandos úteis

```bash
uv run invoke app     # Abre a apresentação interativa no Streamlit (src/deployment/app.py)
uv run invoke lab     # Abre o JupyterLab para executar/explorar os notebooks (00 a 07)
uv run invoke docs    # Sobe a documentação local em MkDocs
uv run invoke lint    # Verifica qualidade de código com ruff
uv run invoke test    # Executa os testes automatizados com pytest
```

---

## Organização de Diretórios

```text
.
├── data/
│   ├── external/            # Bases brutas baixadas do INEP (ignoradas no Git)
│   ├── raw/                 # escolas_ceara_2024.parquet (CE 2024 + IDEB)
│   └── processed/           # Bases tratadas, dicionário, clusters, regras e outliers
├── docs/
│   └── imagens/
│       ├── eda/                             # Gráficos da análise exploratória
│       ├── clusterizacao/                   # Cotovelo, Silhouette e sensibilidade HDBSCAN
│       ├── reducao-dimensionalidade/        # Projeção UMAP (clusters × infra × IDEB)
│       ├── associacao/                      # Regras FP-Growth associadas ao IDEB
│       ├── avaliacao-variancia/             # Boxplots/dispersão ANOVA + outliers positivos
│       └── benchmarking-politicas-publicas/ # Outliers vs. baixo desempenho em baixa infra
├── models/                  # Pré-processador, K-Prototypes, HDBSCAN e metadados JSON
├── notebooks/               # Notebooks 00 a 07 executados em sequência
├── src/                     # Código-fonte auxiliar do projeto
├── tests/                   # Testes automatizados (pytest)
├── pyproject.toml           # Dependências e configuração do projeto
└── uv.lock                  # Lockfile reprodutível (uv)
```

---

## Equipe — Turma 13

- **Talles Rocha Ramalho** — Responsável pelo tratamento e desenvolvimento da hipótese ([GitHub @tallesrr](https://github.com/tallesrr))
- **Emerson da Silva Maciel** — Responsável pela execução ([GitHub @Oemersonmaciel](https://github.com/Oemersonmaciel))
