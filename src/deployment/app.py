"""Apresentação interativa do projeto Análise Escolar Ceará (Censo 2024 + IDEB).

Execute com `uv run invoke app` ou `streamlit run src/deployment/app.py`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import altair as alt
import joblib
import numpy as np
import pandas as pd
import streamlit as st
from scipy.stats import f_oneway, kruskal

ROOT_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
MODELS_DIR = ROOT_DIR / "models"
IMAGES_DIR = ROOT_DIR / "docs" / "imagens"

SEGMENTO_NOMES: dict[int, str] = {
    0: "0 · Infraestrutura Restrita",
    1: "1 · Rede Privada / Urbana",
    2: "2 · Intermediário Consolidado",
    3: "3 · Alta Infraestrutura / Grande Porte",
}

SEGMENTO_CORES: dict[str, str] = {
    "0 · Infraestrutura Restrita": "#d9480f",
    "1 · Rede Privada / Urbana": "#6c757d",
    "2 · Intermediário Consolidado": "#2b8a3e",
    "3 · Alta Infraestrutura / Grande Porte": "#1b3b6f",
}


@st.cache_data(show_spinner=False)
def carregar_dados() -> dict[str, pd.DataFrame]:
    """Carrega todas as bases tratadas e resultados gerados pelos notebooks."""
    df_tratado = pd.read_parquet(PROCESSED_DIR / "escolas_ceara_2024_tratado.parquet")
    segmentos = pd.read_csv(PROCESSED_DIR / "segmentos_escolas_2024.csv", sep=";")
    df_tratado["segmento"] = segmentos["segmento"].to_numpy()
    df_tratado["cluster_hdbscan"] = segmentos["cluster_hdbscan"].to_numpy()
    df_tratado["perfil_nome"] = df_tratado["segmento"].map(SEGMENTO_NOMES)

    umap_df = pd.read_csv(PROCESSED_DIR / "escolas_ceara_2024_umap.csv", sep=";")
    outliers_df = pd.read_csv(PROCESSED_DIR / "outliers_positivos_ideb_2024.csv", sep=";")
    outliers_df["perfil_nome"] = outliers_df["segmento"].map(SEGMENTO_NOMES)

    comparativo_df = pd.read_csv(PROCESSED_DIR / "comparativo_modelos_2024.csv", sep=";")
    stats_cluster_df = pd.read_csv(PROCESSED_DIR / "stats_ideb_por_cluster_2024.csv", sep=";")
    regras_df = pd.read_csv(PROCESSED_DIR / "regras_associacao_escolas_2024.csv", sep=";")

    return {
        "tratado": df_tratado,
        "umap": umap_df,
        "outliers": outliers_df,
        "comparativo": comparativo_df,
        "stats_cluster": stats_cluster_df,
        "regras": regras_df,
    }


@st.cache_resource(show_spinner=False)
def carregar_artefatos_modelo() -> dict[str, Any]:
    """Carrega pré-processador, modelo K-Prototypes e metadados."""
    preprocessor = joblib.load(MODELS_DIR / "preprocessor_escolas_2024.joblib")
    meta_feat = json.loads((PROCESSED_DIR / "metadados_features_2024.json").read_text("utf-8"))
    meta_sel = json.loads((MODELS_DIR / "modelo_selecionado.json").read_text("utf-8"))
    modelo = joblib.load(MODELS_DIR / meta_sel["arquivo_modelo"])
    return {
        "preprocessor": preprocessor,
        "meta_feat": meta_feat,
        "meta_sel": meta_sel,
        "modelo": modelo,
    }


def classificar_escola_registro(
    registro: pd.DataFrame,
    artefatos: dict[str, Any],
    stats_cluster: pd.DataFrame,
    ideb_observado: float | None = None,
) -> dict[str, Any]:
    """Executa inferência do K-Prototypes e benchmarking intra-cluster."""
    meta_feat = artefatos["meta_feat"]
    num_cols: list[str] = meta_feat["num_cols"]
    cat_cols: list[str] = meta_feat["cat_cols"]
    mapa_ordem = {int(k): int(v) for k, v in artefatos["meta_sel"]["mapa_ordem_infra"].items()}

    x_proc = artefatos["preprocessor"].transform(registro[num_cols + cat_cols])
    num_only = [c for c in x_proc.columns if c in num_cols]
    x_kp = x_proc[num_only].copy()
    for col in cat_cols:
        x_kp[col] = registro[col].astype(str).values

    cat_idx = [x_kp.columns.get_loc(c) for c in cat_cols]
    seg_raw = int(artefatos["modelo"].predict(x_kp.to_numpy(dtype=object), categorical=cat_idx)[0])
    seg = mapa_ordem[seg_raw]

    ref = stats_cluster.set_index("segmento").loc[seg]
    res: dict[str, Any] = {
        "segmento": seg,
        "perfil_nome": SEGMENTO_NOMES.get(seg, f"Segmento {seg}"),
        "ideb_medio_pares": round(float(ref["media"]), 2),
        "ideb_mediana_pares": round(float(ref["mediana"]), 2),
        "ideb_p90_pares": round(float(ref["p90"]), 2),
    }

    if ideb_observado is not None and pd.notna(ideb_observado):
        z_score = (float(ideb_observado) - float(ref["media"])) / max(float(ref["dp"]), 1e-6)
        res["ideb_observado"] = round(float(ideb_observado), 2)
        res["zscore_intracluster"] = round(z_score, 2)
        if z_score >= 1.5 or ideb_observado > float(ref["limite_iqr_sup"]):
            res["status"] = "Outlier Positivo (Referência)"
        elif z_score <= -1.5:
            res["status"] = "Atenção Prioritária"
        else:
            res["status"] = "Dentro do Esperado"
    return res


def render_aba_visao_geral(dados: dict[str, pd.DataFrame], artefatos: dict[str, Any]) -> None:
    """Renderiza a aba inicial com pergunta norteadora, KPIs e Graphical Abstract."""
    df = dados["tratado"]
    outliers = dados["outliers"]
    n_out_seg0 = int((outliers["segmento"] == 0).sum())

    st.markdown(
        """
        > **Pergunta Norteadora:** *Quais perfis estruturais de escolas emergem dos dados do Censo
        > Escolar e como a distribuição do IDEB varia dentro de escolas com condições semelhantes?*
        """
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Escolas Ativas (CE 2024)", f"{len(df):,}".replace(",", "."), "de 10.149 registradas")
    c2.metric(
        "Escolas com IDEB Válido",
        f"{int(df['TEM_IDEB'].sum()):,}".replace(",", "."),
        "AI · AF · EM (2025/2023)",
    )
    c3.metric(
        "Modelo Selecionado",
        artefatos["meta_sel"]["modelo_principal"],
        f"CV 5-fold: 93,83% · H={artefatos['meta_sel']['kruskal_H_ideb']}",
    )
    c4.metric(
        "Outliers Positivos",
        f"{len(outliers)}",
        f"{n_out_seg0} no Segmento 0 (baixa infra)",
    )

    st.info(
        "**Arquitetura Zero Data Leakage:** nenhuma nota do IDEB entra na clusterização. "
        "Os perfis emergem exclusivamente de variáveis estruturais (infraestrutura básica, "
        "dependências, tecnologia, acessibilidade e porte). O IDEB é avaliado apenas após a "
        "formação dos grupos."
    )

    ga_path = IMAGES_DIR / "graphical-abstract.png"
    if ga_path.exists():
        st.subheader("Graphical Abstract")
        st.image(str(ga_path), width="stretch")

    st.subheader("Objetivos e Resultados-Chave")
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown(
            """
            - **Ingestão & Curadoria (`00`–`03`):** microdados do Censo Escolar 2024 (INEP)
              cruzados com as 3 planilhas oficiais do IDEB por `CO_ENTIDADE`, gerando 5 índices
              compostos (0–100) e razões operacionais.
            - **Tipologia Estrutural (`04`):** comparativo entre **K-Prototypes** (nativo para
              dados mistos), **HDBSCAN**, K-Means, GMM e Ward, além de **PCA/UMAP** e
              **FP-Growth**.
            """
        )
    with col_b:
        st.markdown(
            """
            - **Variância Pós-Cluster (`05`):** ANOVA ($F = 177{,}86$) e Kruskal-Wallis
              ($H = 515{,}77$, $p < 10^{-100}$) confirmam diferença significativa entre perfis.
            - **Benchmarking de Políticas Públicas (`06`–`07`):** identificação de **46 escolas
              outliers positivos** no Segmento 0 (ex.: IDEB 10,0 mesmo com índice de infra ~31/100)
              e simulador em produção.
            """
        )

    st.caption(
        "Equipe Turma 13: **Talles Rocha Ramalho** (tratamento e desenvolvimento da hipótese) · "
        "**Emerson da Silva Maciel** (execução)"
    )


def render_aba_eda(dados: dict[str, pd.DataFrame]) -> None:
    """Renderiza gráficos interativos da Análise Exploratória (EDA)."""
    df = dados["tratado"]
    st.subheader("Análise Exploratória — Escolas Ativas do Ceará (2024)")

    col1, col2 = st.columns(2)
    with col1:
        dep_counts = df["TP_DEPENDENCIA"].value_counts().reset_index()
        dep_counts.columns = ["Dependência", "Escolas"]
        chart_dep = (
            alt.Chart(dep_counts)
            .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
            .encode(
                x=alt.X("Escolas:Q", title="Quantidade de Escolas"),
                y=alt.Y("Dependência:N", sort="-x", title=""),
                color=alt.value("#1b3b6f"),
                tooltip=["Dependência", "Escolas"],
            )
            .properties(title="Distribuição por Dependência Administrativa", height=250)
        )
        st.altair_chart(chart_dep, width="stretch")

    with col2:
        loc_counts = df["TP_LOCALIZACAO"].value_counts().reset_index()
        loc_counts.columns = ["Localização", "Escolas"]
        chart_loc = (
            alt.Chart(loc_counts)
            .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
            .encode(
                x=alt.X("Escolas:Q", title="Quantidade de Escolas"),
                y=alt.Y("Localização:N", sort="-x", title=""),
                color=alt.value("#2b8a3e"),
                tooltip=["Localização", "Escolas"],
            )
            .properties(title="Distribuição Urbana vs. Rural", height=250)
        )
        st.altair_chart(chart_loc, width="stretch")

    inds = [
        "INDICE_INFRA_BASICA",
        "INDICE_TECNOLOGIA",
        "INDICE_DEPENDENCIAS",
        "INDICE_ACESSIBILIDADE",
        "INDICE_INFRA_GERAL",
    ]
    medias_ind = df[inds].mean().round(1).reset_index()
    medias_ind.columns = ["Indicador", "Média (0-100)"]
    chart_ind = (
        alt.Chart(medias_ind)
        .mark_bar(color="#364fc7")
        .encode(
            x=alt.X("Média (0-100):Q", scale=alt.Scale(domain=[0, 100])),
            y=alt.Y("Indicador:N", sort="-x", title=""),
            tooltip=["Indicador", "Média (0-100)"],
        )
        .properties(
            title="Média Estadual dos Índices Compostos de Infraestrutura (0–100)", height=240
        )
    )
    st.altair_chart(chart_ind, width="stretch")

    with st.expander("Galeria completa da EDA (figuras salvas em docs/imagens/eda/)"):
        for img_path in sorted((IMAGES_DIR / "eda").glob("*.png")):
            st.image(str(img_path), caption=img_path.name, width="stretch")


def render_aba_tipologia(dados: dict[str, pd.DataFrame]) -> None:
    """Renderiza tipologia estrutural, comparativo de modelos e projeção UMAP."""
    df = dados["tratado"]
    umap_df = dados["umap"].merge(
        df[
            [
                "CO_ENTIDADE",
                "NO_ENTIDADE",
                "NO_MUNICIPIO",
                "perfil_nome",
                "INDICE_INFRA_GERAL",
                "IDEB_GERAL",
            ]
        ],
        on="CO_ENTIDADE",
        how="left",
    )

    st.subheader("Perfis Estruturais Encontrados (`K-Prototypes k=4`)")
    resumo = (
        df.groupby("perfil_nome")
        .agg(
            Escolas=("CO_ENTIDADE", "count"),
            Infra_Geral=("INDICE_INFRA_GERAL", "mean"),
            Infra_Basica=("INDICE_INFRA_BASICA", "mean"),
            Dependencias=("INDICE_DEPENDENCIAS", "mean"),
            Tecnologia=("INDICE_TECNOLOGIA", "mean"),
            Acessibilidade=("INDICE_ACESSIBILIDADE", "mean"),
            Matriculas_Med=("QT_MAT_BAS", "median"),
            Pct_Urbana=("TP_LOCALIZACAO", lambda s: (s == "Urbana").mean() * 100),
            Com_IDEB=("TEM_IDEB", "sum"),
            IDEB_Medio=("IDEB_GERAL", "mean"),
        )
        .round(2)
        .reset_index()
        .rename(columns={"perfil_nome": "Perfil Estrutural"})
    )
    st.dataframe(resumo, width="stretch", hide_index=True)

    st.subheader("Projeção UMAP 2D do Espaço Estrutural")
    cor_opcoes = {
        "Perfil Estrutural (Segmento)": ("perfil_nome", "N"),
        "Índice de Infraestrutura Geral": ("INDICE_INFRA_GERAL", "Q"),
        "IDEB Geral": ("IDEB_GERAL", "Q"),
    }
    escolha_cor = st.radio("Colorir UMAP por:", list(cor_opcoes.keys()), horizontal=True)
    col_cor, tipo_cor = cor_opcoes[escolha_cor]

    plot_df = umap_df.dropna(subset=[col_cor]) if col_cor == "IDEB_GERAL" else umap_df
    if len(plot_df) > 3500:
        plot_df = plot_df.sample(3500, random_state=42)

    color_enc = (
        alt.Color(
            f"{col_cor}:N",
            scale=alt.Scale(
                domain=list(SEGMENTO_CORES.keys()),
                range=list(SEGMENTO_CORES.values()),
            ),
            legend=alt.Legend(title="Perfil", orient="bottom"),
        )
        if tipo_cor == "N"
        else alt.Color(f"{col_cor}:Q", scale=alt.Scale(scheme="viridis"))
    )

    chart_umap = (
        alt.Chart(plot_df)
        .mark_circle(size=24, opacity=0.68)
        .encode(
            x=alt.X("UMAP1:Q", title="UMAP 1"),
            y=alt.Y("UMAP2:Q", title="UMAP 2"),
            color=color_enc,
            tooltip=[
                "NO_ENTIDADE",
                "NO_MUNICIPIO",
                "perfil_nome",
                "INDICE_INFRA_GERAL",
                "IDEB_GERAL",
            ],
        )
        .properties(height=420)
        .interactive()
    )
    st.altair_chart(chart_umap, width="stretch")

    col_m1, col_m2 = st.columns([1.2, 1])
    with col_m1:
        st.markdown("**Comparativo de Algoritmos (K-Prototypes, HDBSCAN, Baselines)**")
        st.dataframe(dados["comparativo"], width="stretch", hide_index=True)
    with col_m2:
        with st.expander("Gráficos de Cotovelo e Sensibilidade HDBSCAN", expanded=True):
            for img_path in sorted((IMAGES_DIR / "clusterizacao").glob("*.png")):
                st.image(str(img_path), caption=img_path.name, width="stretch")


def render_aba_variancia(dados: dict[str, pd.DataFrame]) -> None:
    """Renderiza análise de variância pós-cluster (ANOVA / Kruskal-Wallis) por etapa."""
    df = dados["tratado"]
    outliers = dados["outliers"]

    etapa = st.selectbox(
        "Selecione o indicador de IDEB para testar entre perfis:",
        ["IDEB_GERAL", "IDEB_AI", "IDEB_AF", "IDEB_EM"],
        index=0,
    )
    sub = df[df[etapa].notna()].copy()
    clusters = sorted(sub["segmento"].unique())
    grupos = [sub.loc[sub["segmento"] == c, etapa].to_numpy() for c in clusters]
    grupos_validos = [g for g in grupos if len(g) >= 5]

    if len(grupos_validos) >= 2:
        f_stat, p_f = f_oneway(*grupos_validos)
        h_stat, p_h = kruskal(*grupos_validos)
        all_vals = np.concatenate(grupos_validos)
        grand_mean = all_vals.mean()
        ss_between = sum(len(g) * (g.mean() - grand_mean) ** 2 for g in grupos_validos)
        ss_total = sum(((g - grand_mean) ** 2).sum() for g in grupos_validos)
        eta2 = ss_between / ss_total if ss_total > 0 else 0.0
        eps2 = (h_stat - len(grupos_validos) + 1) / (len(all_vals) - len(grupos_validos))

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Escolas Avaliadas", f"{len(all_vals):,}".replace(",", "."))
        m2.metric("ANOVA F", f"{f_stat:.2f}", f"p = {p_f:.2e} · η² = {eta2:.4f}")
        m3.metric("Kruskal-Wallis H", f"{h_stat:.2f}", f"p = {p_h:.2e} · ε² = {eps2:.4f}")
        m4.metric(
            "Diferença Estatística?",
            "Sim (p < 0,05)" if p_h < 0.05 else "Não (p ≥ 0,05)",
        )

    st.info(
        "**Nuance Analítica Importante:** no `IDEB_GERAL`, o Segmento 0 (`6,60`) aparece com "
        "média maior que o Segmento 3 (`5,50`) porque escolas municipais menores concentram "
        "**Anos Iniciais (`IDEB_AI`)**, cuja escala é mais alta, enquanto o Segmento 3 concentra "
        "escolas de **Ensino Médio (`IDEB_EM`)**. Por isso vale inspecionar cada etapa acima."
    )

    col_g1, col_g2 = st.columns(2)
    with col_g1:
        chart_box = (
            alt.Chart(sub)
            .mark_boxplot(extent="min-max", size=42)
            .encode(
                x=alt.X("perfil_nome:N", title="Perfil Estrutural", axis=alt.Axis(labelAngle=-12)),
                y=alt.Y(f"{etapa}:Q", title=etapa),
                color=alt.Color("perfil_nome:N", legend=None),
            )
            .properties(title=f"Distribuição de {etapa} por Perfil Estrutural", height=380)
        )
        st.altair_chart(chart_box, width="stretch")

    with col_g2:
        scatter_df = sub.copy()
        scatter_df["Outlier_Positivo"] = scatter_df["CO_ENTIDADE"].isin(
            set(outliers["CO_ENTIDADE"])
        )
        if len(scatter_df) > 2500:
            out_part = scatter_df[scatter_df["Outlier_Positivo"]]
            rest_part = scatter_df[~scatter_df["Outlier_Positivo"]].sample(
                min(2200, len(scatter_df) - len(out_part)), random_state=42
            )
            scatter_df = pd.concat([rest_part, out_part], ignore_index=True)

        chart_sc = (
            alt.Chart(scatter_df)
            .mark_circle(opacity=0.65)
            .encode(
                x=alt.X("INDICE_INFRA_GERAL:Q", title="Índice de Infraestrutura Geral (0–100)"),
                y=alt.Y(f"{etapa}:Q", title=etapa),
                color=alt.condition(
                    alt.datum.Outlier_Positivo,
                    alt.value("#d9480f"),
                    alt.value("#4c6ef5"),
                ),
                size=alt.condition(alt.datum.Outlier_Positivo, alt.value(55), alt.value(20)),
                tooltip=["NO_ENTIDADE", "NO_MUNICIPIO", "perfil_nome", "INDICE_INFRA_GERAL", etapa],
            )
            .properties(
                title=f"Infraestrutura × {etapa} (Outliers Positivos em Laranja)", height=380
            )
            .interactive()
        )
        st.altair_chart(chart_sc, width="stretch")


def render_aba_outliers(dados: dict[str, pd.DataFrame]) -> None:
    """Renderiza filtros de Outliers Positivos, municípios destaque e regras FP-Growth."""
    outliers = dados["outliers"].copy()

    st.subheader("Outliers Positivos — Benchmarking de Políticas Públicas")
    f1, f2, f3, f4 = st.columns(4)
    segs_sel = f1.multiselect(
        "Segmentos:",
        sorted(outliers["segmento"].unique()),
        default=[0, 1]
        if 0 in outliers["segmento"].values
        else sorted(outliers["segmento"].unique()),
    )
    deps_sel = f2.multiselect(
        "Dependência:",
        sorted(outliers["TP_DEPENDENCIA"].unique()),
        default=sorted(outliers["TP_DEPENDENCIA"].unique()),
    )
    locs_sel = f3.multiselect(
        "Localização:",
        sorted(outliers["TP_LOCALIZACAO"].unique()),
        default=sorted(outliers["TP_LOCALIZACAO"].unique()),
    )
    busca = f4.text_input("Buscar escola ou município:", "")

    mask = (
        outliers["segmento"].isin(segs_sel)
        & outliers["TP_DEPENDENCIA"].isin(deps_sel)
        & outliers["TP_LOCALIZACAO"].isin(locs_sel)
    )
    if busca.strip():
        termo = busca.strip().upper()
        mask = mask & (
            outliers["NO_ENTIDADE"].str.upper().str.contains(termo, na=False)
            | outliers["NO_MUNICIPIO"].str.upper().str.contains(termo, na=False)
        )

    filtrado = outliers[mask].sort_values(["segmento", "IDEB_ZSCORE"], ascending=[True, False])
    cols_show = [
        "CO_ENTIDADE",
        "NO_ENTIDADE",
        "NO_MUNICIPIO",
        "TP_DEPENDENCIA",
        "TP_LOCALIZACAO",
        "segmento",
        "INDICE_INFRA_GERAL",
        "IDEB_AI",
        "IDEB_AF",
        "IDEB_EM",
        "IDEB_GERAL",
        "IDEB_ZSCORE",
        "IDEB_PERCENTIL_CLUSTER",
    ]
    cols_show = [c for c in cols_show if c in filtrado.columns]

    st.write(f"**{len(filtrado)} escolas encontradas** com os filtros atuais.")
    st.dataframe(filtrado[cols_show], width="stretch", hide_index=True)

    st.download_button(
        "Baixar Outliers Filtrados (CSV)",
        data=filtrado[cols_show].to_csv(sep=";", index=False).encode("utf-8"),
        file_name="outliers_positivos_filtrados.csv",
        mime="text/csv",
    )

    col_o1, col_o2 = st.columns(2)
    with col_o1:
        low_infra_out = outliers[outliers["segmento"] <= 1]
        top_mun = (
            low_infra_out.groupby("NO_MUNICIPIO")
            .agg(Qtd=("CO_ENTIDADE", "count"), IDEB_Medio=("IDEB_GERAL", "mean"))
            .sort_values(["Qtd", "IDEB_Medio"], ascending=[False, False])
            .head(12)
            .reset_index()
        )
        chart_mun = (
            alt.Chart(top_mun)
            .mark_bar(color="#d9480f")
            .encode(
                x=alt.X("Qtd:Q", title="Nº de Outliers Positivos (Seg. 0–1)"),
                y=alt.Y("NO_MUNICIPIO:N", sort="-x", title=""),
                tooltip=["NO_MUNICIPIO", "Qtd", alt.Tooltip("IDEB_Medio:Q", format=".2f")],
            )
            .properties(title="Top Municípios com Outliers em Baixa Infraestrutura", height=320)
        )
        st.altair_chart(chart_mun, width="stretch")

    with col_o2:
        st.markdown("**Top Regras de Associação Associadas a `IDEB_ALTO` (FP-Growth)**")
        regras_alto = dados["regras"][dados["regras"]["consequente_str"] == "IDEB_ALTO"].head(10)
        st.dataframe(
            regras_alto[["antecedente_str", "support", "confidence", "lift"]].round(3),
            width="stretch",
            hide_index=True,
        )


def render_aba_simulador(dados: dict[str, pd.DataFrame], artefatos: dict[str, Any]) -> None:
    """Renderiza simulador ao vivo usando o modelo K-Prototypes treinado."""
    df = dados["tratado"]
    outliers = dados["outliers"]
    st.subheader("Simulador ao Vivo — Classificação Estrutural & Benchmarking")
    st.write(
        "Escolha uma escola real do Ceará como ponto de partida (por padrão, um *Outlier Positivo* "
        "do Segmento 0) e ajuste indicadores para simular em qual perfil ela se enquadra."
    )

    com_ideb = df[df["IDEB_GERAL"].notna()].copy()
    cod_padrao = (
        int(outliers[outliers["segmento"] == 0].iloc[0]["CO_ENTIDADE"])
        if not outliers[outliers["segmento"] == 0].empty
        else int(com_ideb.iloc[0]["CO_ENTIDADE"])
    )
    opcoes = com_ideb[["CO_ENTIDADE", "NO_ENTIDADE", "NO_MUNICIPIO"]].drop_duplicates()
    opcoes["label"] = (
        opcoes["CO_ENTIDADE"].astype(str)
        + " — "
        + opcoes["NO_ENTIDADE"]
        + " ("
        + opcoes["NO_MUNICIPIO"]
        + ")"
    )
    labels_list = opcoes["label"].tolist()
    default_idx = next((i for i, c in enumerate(opcoes["CO_ENTIDADE"]) if int(c) == cod_padrao), 0)

    sel_label = st.selectbox("Escola de referência:", labels_list, index=default_idx)
    cod_sel = int(sel_label.split(" — ")[0])
    base_row = com_ideb[com_ideb["CO_ENTIDADE"] == cod_sel].iloc[[0]].copy()

    c1, c2, c3 = st.columns(3)
    dep = c1.selectbox(
        "Dependência Administrativa",
        sorted(df["TP_DEPENDENCIA"].unique()),
        index=sorted(df["TP_DEPENDENCIA"].unique()).index(base_row["TP_DEPENDENCIA"].iloc[0]),
    )
    loc = c2.selectbox(
        "Localização",
        sorted(df["TP_LOCALIZACAO"].unique()),
        index=sorted(df["TP_LOCALIZACAO"].unique()).index(base_row["TP_LOCALIZACAO"].iloc[0]),
    )
    ideb_sim = c3.slider(
        "IDEB Observado (simulado)", 1.0, 10.0, float(base_row["IDEB_GERAL"].iloc[0]), 0.1
    )

    s1, s2, s3, s4 = st.columns(4)
    idx_bas = s1.slider(
        "Infraestrutura Básica (0–100)",
        0.0,
        100.0,
        float(base_row["INDICE_INFRA_BASICA"].iloc[0]),
        1.0,
    )
    idx_dep = s2.slider(
        "Dependências Físicas (0–100)",
        0.0,
        100.0,
        float(base_row["INDICE_DEPENDENCIAS"].iloc[0]),
        1.0,
    )
    idx_tec = s3.slider(
        "Tecnologia (0–100)", 0.0, 100.0, float(base_row["INDICE_TECNOLOGIA"].iloc[0]), 1.0
    )
    idx_ace = s4.slider(
        "Acessibilidade (0–100)", 0.0, 100.0, float(base_row["INDICE_ACESSIBILIDADE"].iloc[0]), 1.0
    )

    p1, p2, p3 = st.columns(3)
    qt_mat = p1.number_input(
        "Matrículas (QT_MAT_BAS)", 1, 5000, int(max(1, base_row["QT_MAT_BAS"].iloc[0]))
    )
    qt_doc = p2.number_input(
        "Docentes (QT_DOC_BAS)", 1, 500, int(max(1, base_row["QT_DOC_BAS"].iloc[0]))
    )
    qt_salas = p3.number_input(
        "Salas Utilizadas", 1, 200, int(max(1, base_row["QT_SALAS_UTILIZADAS"].iloc[0]))
    )

    sim_row = base_row.copy()
    sim_row["TP_DEPENDENCIA"] = dep
    sim_row["TP_LOCALIZACAO"] = loc
    sim_row["INDICE_INFRA_BASICA"] = idx_bas
    sim_row["INDICE_DEPENDENCIAS"] = idx_dep
    sim_row["INDICE_TECNOLOGIA"] = idx_tec
    sim_row["INDICE_ACESSIBILIDADE"] = idx_ace
    sim_row["INDICE_INFRA_GERAL"] = round((idx_bas + idx_dep + idx_tec + idx_ace) / 4.0, 2)
    sim_row["QT_MAT_BAS"] = qt_mat
    sim_row["QT_DOC_BAS"] = qt_doc
    sim_row["QT_SALAS_UTILIZADAS"] = qt_salas
    sim_row["ALUNOS_POR_SALA"] = round(min(100.0, qt_mat / max(1, qt_salas)), 2)
    sim_row["ALUNOS_POR_DOCENTE"] = round(min(100.0, qt_mat / max(1, qt_doc)), 2)

    resultado = classificar_escola_registro(sim_row, artefatos, dados["stats_cluster"], ideb_sim)

    st.divider()
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Perfil Estrutural Atribuído", resultado["perfil_nome"])
    r2.metric("IDEB Médio dos Pares", f"{resultado['ideb_medio_pares']:.2f}")
    r3.metric("Z-Score Intra-Cluster", f"{resultado['zscore_intracluster']:+.2f}")
    r4.metric("Status Benchmarking", resultado["status"])


def main() -> None:
    """Ponto de entrada da apresentação Streamlit."""
    st.set_page_config(
        page_title="Análise Escolar Ceará 2024 + IDEB · T13",
        page_icon="🎓",
        layout="wide",
    )
    st.title("🎓 Análise Escolar do Ceará (Censo Escolar 2024 + IDEB)")
    st.caption(
        "MBA Ciência de Dados — Turma 13 · Tipologia Estrutural & Benchmarking de Desempenho"
    )

    dados = carregar_dados()
    artefatos = carregar_artefatos_modelo()

    tabs = st.tabs(
        [
            "1. Visão Geral",
            "2. Análise Exploratória (EDA)",
            "3. Tipologia Estrutural",
            "4. Variância Pós-Cluster",
            "5. Outliers Positivos & Regras",
            "6. Simulador ao Vivo",
        ]
    )
    with tabs[0]:
        render_aba_visao_geral(dados, artefatos)
    with tabs[1]:
        render_aba_eda(dados)
    with tabs[2]:
        render_aba_tipologia(dados)
    with tabs[3]:
        render_aba_variancia(dados)
    with tabs[4]:
        render_aba_outliers(dados)
    with tabs[5]:
        render_aba_simulador(dados, artefatos)


if __name__ == "__main__":
    main()
