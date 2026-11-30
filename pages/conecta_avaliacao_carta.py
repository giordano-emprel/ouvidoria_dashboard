import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dados import obter_dataframes_avaliacao_carta, carregar_dados_avaliacao_carta_big_query

# Carrega os dados (com cache)
df_avaliacao = carregar_dados_avaliacao_carta_big_query()

st.header("Avaliação da Carta de Serviços", divider="gray")

# ---------------------------------------------------------
# 1. FORMULÁRIO DE FILTROS
# ---------------------------------------------------------

lista_tipos_orgao = sorted([
    t for t in df_avaliacao['orgao_tipo'].dropna().unique()
    if isinstance(t, str) and t.strip() != ''
])
lista_orgaos = sorted([
    orgao for orgao in df_avaliacao['orgao_nome'].dropna().unique()
    if isinstance(orgao, str) and orgao.strip() != ''
])
lista_servicos = sorted([
    servico for servico in df_avaliacao['servico_nome'].dropna().unique()
    if isinstance(servico, str) and servico.strip() != ''
])
lista_anos = sorted([ano for ano in df_avaliacao['ano'].dropna().unique()])

with st.form("filtros_avaliacao_carta_form"):
    col1, col2, col3, col4, col5 = st.columns([2, 2, 4, 1.5, 1.5], vertical_alignment="bottom")

    with col1:
        st.markdown("Tipo do órgão")
        orgao_tipo = st.selectbox(
            "Tipo do órgão",
            ["Todos"] + lista_tipos_orgao,
            label_visibility="collapsed"
        )
    with col2:
        st.markdown("Nome do órgão")
        with st.popover("Selecionar", width='stretch'):
            orgaos_selecionados = [o for o in lista_orgaos if st.checkbox(o, key=f"carta_orgao_{o}")]
    with col3:
        st.markdown("Pesquisa por item")
        pesquisa = st.selectbox(
            label="Pesquisa por item",
            options=lista_servicos,
            index=None,
            placeholder="Pesquisar...",
            label_visibility="collapsed"
        )
    with col4:
        st.markdown("Ano")
        with st.popover("Selecionar", width='stretch'):
            anos_selecionados = [a for a in lista_anos if st.checkbox(str(a), key=f"carta_ano_{a}")]
    with col5:
        st.markdown("Mês")
        with st.popover("Selecionar", width='stretch'):
            meses_lista = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
            meses_selecionados = [m for m in meses_lista if st.checkbox(m, key=f"carta_mes_{m}")]

    col_submit, col_clear = st.columns([8, 1])
    with col_submit:
        submit_button = st.form_submit_button(label="Aplicar Filtros")

# ---------------------------------------------------------
# 2. LÓGICA DE FILTRAGEM LOCAL (MÁSCARAS PANDAS)
# ---------------------------------------------------------

mask_avaliacao = pd.Series(True, index=df_avaliacao.index)

if orgao_tipo != "Todos":
    mask_avaliacao &= (df_avaliacao['orgao_tipo'] == orgao_tipo)

if orgaos_selecionados:
    mask_avaliacao &= df_avaliacao['orgao_nome'].isin(orgaos_selecionados)

if pesquisa is not None:
    mask_avaliacao &= (df_avaliacao['servico_nome'] == pesquisa)

if anos_selecionados:
    mask_avaliacao &= df_avaliacao['ano'].isin(anos_selecionados)

if meses_selecionados:
    meses_map = {
        "Jan": 1, "Fev": 2, "Mar": 3, "Abr": 4, "Mai": 5, "Jun": 6,
        "Jul": 7, "Ago": 8, "Set": 9, "Out": 10, "Nov": 11, "Dez": 12
    }
    meses_int = [meses_map[m] for m in meses_selecionados]
    mask_avaliacao &= df_avaliacao['mes'].isin(meses_int)

df_avaliacao_filtrado = df_avaliacao[mask_avaliacao]

# ---------------------------------------------------------
# 3. CONSTRUÇÃO DOS DATAFRAMES PROCESSADOS
# ---------------------------------------------------------

df_pizza, df_mes, df_tabela, df_tags_neg, df_tags_pos, df_comentarios = obter_dataframes_avaliacao_carta(
    df_avaliacao_filtrado
)

# ---------------------------------------------------------
# 4. LINHA SUPERIOR DE VISUALIZAÇÕES (Pizza + Barras Agrupadas)
# ---------------------------------------------------------

col_graf1, col_graf2 = st.columns([1, 2.5])

with col_graf1:
    with st.container(border=True, height=320):
        c_tit, c_help = st.columns([0.88, 0.10])
        with c_tit:
            st.markdown(
                "<h6 style='text-align: center; font-size: 0.90em; margin-left: 15%; color: #555;'>Proporção Like x Dislike</h6>",
                unsafe_allow_html=True
            )
        with c_help:
            st.markdown(
                "\u00A0",
                help="Exibe a distribuição percentual e absoluta entre avaliações positivas (Like) e negativas (Dislike)."
            )

        if not df_pizza.empty:
            fig_pizza = px.pie(
                df_pizza,
                values='Quantidade',
                names='Avaliação',
                hole=0,
                color='Avaliação',
                color_discrete_map={'Like': '#0A4B95', 'Dislike': '#D62728'}
            )
            fig_pizza.update_traces(
                textinfo='label+value+percent',
                textposition='outside',
                textfont_size=11,
                domain=dict(x=[0.12, 0.88], y=[0.12, 0.88])
            )
            fig_pizza.update_layout(
                showlegend=False,
                uniformtext_minsize=10,
                uniformtext_mode='show',
                margin=dict(t=25, b=25, l=35, r=35),
                height=227
            )
            st.plotly_chart(fig_pizza, width='stretch', config={'displayModeBar': False})
        else:
            st.info("Nenhum dado encontrado.")

with col_graf2:
    with st.container(border=True):
        st.markdown("<h6 style='text-align: center; color: #555;'>Total de avaliações por mês</h6>", unsafe_allow_html=True)

        if not df_mes.empty:
            max_valor_mes = max(int(df_mes['Dislike'].max()), int(df_mes['Like'].max()), 1)

            fig_mes = go.Figure(data=[
                # Barra DISLIKE (Vermelho)
                go.Bar(
                    name='Dislike',
                    x=[df_mes['ano'], df_mes['mes_nome']],
                    y=df_mes['Dislike'],
                    marker_color='#D62728',
                    text=df_mes['Dislike_str'],
                    textposition='outside',
                    textfont=dict(color='#D62728', size=11)
                ),
                # Barra LIKE (Azul)
                go.Bar(
                    name='Like',
                    x=[df_mes['ano'], df_mes['mes_nome']],
                    y=df_mes['Like'],
                    marker_color='#0A4B95',
                    text=df_mes['Like_str'],
                    textposition='outside',
                    textfont=dict(color='#0A4B95', size=11)
                )
            ])

            fig_mes.update_layout(
                barmode='group',
                margin=dict(t=15, b=20, l=10, r=10),
                height=250,
                showlegend=False,
                xaxis=dict(
                    title="",
                    tickfont=dict(size=12),
                    type='multicategory',
                    showdividers=True,
                    dividercolor='#dddddd'
                ),
                yaxis=dict(
                    showticklabels=False,
                    showgrid=False,
                    zeroline=False,
                    range=[0, max_valor_mes * 1.25]
                )
            )

            st.plotly_chart(fig_mes, width='stretch', config={'displayModeBar': False})
        else:
            st.info("Nenhum dado encontrado.")

# ---------------------------------------------------------
# 5. ÁREA INTERMEDIÁRIA — TABELA INTERATIVA (5 VISÕES)
# ---------------------------------------------------------

with st.container(border=True, height=500):
    col_titulo_tab, column_vision_selector, col_help = st.columns([1.8, 3.2, 0.18])

    with col_titulo_tab:
        st.markdown(
            "<div style='font-size: 0.95em; font-weight: 600; color: #555; padding-top: 4px;'>Avaliações da Carta</div>",
            unsafe_allow_html=True
        )

    with col_help:
        st.markdown(
            "\u00A0",
            help="Alterne a visualização da tabela entre Objeto (serviços individuais) ou agrupada por Órgão, Categoria, Grupo e Público Alvo."
        )

    @st.fragment
    def renderizar_tabela_avaliacao(df_dados: pd.DataFrame, col_radio):
        with col_radio:
            selected_vision = st.radio(
                "Visão",
                options=["Objeto", "Órgão", "Categoria", "Grupo", "Público Alvo"],
                horizontal=True,
                label_visibility="collapsed",
                key="visao_tabela_avaliacao"
            )

        mapa_agrupamento = {
            "Órgão": ("orgao_nome", "ÓRGÃO"),
            "Categoria": ("tema_categoria", "CATEGORIA"),
            "Grupo": ("grupo", "GRUPO"),
            "Público Alvo": ("publico_alvo", "PÚBLICO ALVO"),
        }

        if selected_vision in mapa_agrupamento:
            coluna_grupo, rotulo_coluna = mapa_agrupamento[selected_vision]
            col_ratio = [5.2, 1, 1, 1.1, 1]

            # 1. Cabeçalho da visão agrupada
            col_h1, col_h2, col_h3, col_h4, col_h5 = st.columns(col_ratio)

            estilo_cabecalho = "font-size: 0.85em; font-weight: 600; padding-top: 10px; margin-bottom: 0px; line-height: 1.1;"
            estilo_valor = "font-size: 0.85em; font-weight: 600; padding-top: 9px; white-space: nowrap;"

            col_h1.markdown(f"<div style='{estilo_cabecalho} margin-left: 50px;'>{rotulo_coluna}</div>", unsafe_allow_html=True)
            col_h2.markdown(f"<div style='{estilo_cabecalho} color: #D62728;'>👎 Dislike</div>", unsafe_allow_html=True)
            col_h3.markdown(f"<div style='{estilo_cabecalho} color: #0A4B95;'>👍 Like</div>", unsafe_allow_html=True)
            col_h4.markdown(f"<div style='{estilo_cabecalho} color: #D97706;'>% Dislike</div>", unsafe_allow_html=True)
            col_h5.markdown(f"<div style='{estilo_cabecalho}'>Total</div>", unsafe_allow_html=True)

            st.markdown(
                "<hr style='margin: 2px 0 8px 0; border: none; border-top: 1px solid #ddd;' />",
                unsafe_allow_html=True,
            )

            # 2. Container com rolagem para os expanders
            with st.container(height=324):
                if not df_dados.empty:
                    df_agrupado = (
                        df_dados.groupby(coluna_grupo)[["Dislike", "Like", "Total"]]
                        .sum()
                        .reset_index()
                        .sort_values(by=["Dislike", "Total"], ascending=False)
                    )

                    for _, linha in df_agrupado.iterrows():
                        nome_grupo = linha[coluna_grupo]
                        qtd_dislike = int(linha["Dislike"])
                        qtd_like = int(linha["Like"])
                        qtd_total = int(linha["Total"])
                        pct_dislike = round((qtd_dislike / qtd_total) * 100) if qtd_total > 0 else 0

                        str_dislike = f"{qtd_dislike:,}".replace(",", ".") if qtd_dislike > 0 else ""
                        str_like = f"{qtd_like:,}".replace(",", ".") if qtd_like > 0 else ""
                        str_pct = f"{pct_dislike}%" if qtd_dislike > 0 else ""
                        str_total = f"{qtd_total:,}".replace(",", ".")

                        c_exp, c_dis, c_lik, c_pct, c_tot = st.columns(col_ratio)

                        with c_exp:
                            with st.expander(nome_grupo, expanded=False):
                                df_servicos = (
                                    df_dados[df_dados[coluna_grupo] == nome_grupo]
                                    .groupby("servico_nome", as_index=False)[["Dislike", "Like", "Total"]]
                                    .sum()
                                    .sort_values(by=["Dislike", "Total"], ascending=False)
                                )

                                html_servicos = (
                                    "<div style='display: flex; flex-direction: column; width: 100%;'>"
                                    "<div style='display: flex; font-size: 0.85em; font-weight: 600; color: #555; padding-bottom: 4px; margin-bottom: 4px; border-bottom: 1px solid #ccc;'>"
                                    "<div style='flex: 4.5; padding-right: 10px;'>Serviço</div>"
                                    "<div style='flex: 1; padding-right: 5px; color: #D62728;'>Dislike</div>"
                                    "<div style='flex: 1; padding-right: 5px; color: #0A4B95;'>Like</div>"
                                    "<div style='flex: 1.1; padding-right: 5px; color: #D97706;'>% Dislike</div>"
                                    "<div style='flex: 1;'>Total</div>"
                                    "</div>"
                                )

                                for servico in df_servicos.itertuples():
                                    s_nome = servico.servico_nome
                                    s_d = int(servico.Dislike)
                                    s_l = int(servico.Like)
                                    s_t = int(servico.Total)
                                    s_p = round((s_d / s_t) * 100) if s_t > 0 else 0

                                    s_d_str = f"{s_d:,}".replace(",", ".") if s_d > 0 else ""
                                    s_l_str = f"{s_l:,}".replace(",", ".") if s_l > 0 else ""
                                    s_p_str = f"{s_p}%" if s_d > 0 else ""
                                    s_t_str = f"{s_t:,}".replace(",", ".")

                                    html_servicos += (
                                        "<div style='display: flex; font-size: 0.90em; padding: 4px 0; border-bottom: 1px dashed #eee;'>"
                                        f"<div style='flex: 4.5; padding-right: 10px;'>{s_nome}</div>"
                                        f"<div style='flex: 1; padding-right: 5px; color: #D62728; font-weight: 600;'>{s_d_str}</div>"
                                        f"<div style='flex: 1; padding-right: 5px; color: #0A4B95; font-weight: 600;'>{s_l_str}</div>"
                                        f"<div style='flex: 1.1; padding-right: 5px; color: #D97706; font-weight: 600;'>{s_p_str}</div>"
                                        f"<div style='flex: 1; font-weight: 600;'>{s_t_str}</div>"
                                        "</div>"
                                    )

                                html_servicos += "</div>"
                                st.markdown(html_servicos, unsafe_allow_html=True)

                        with c_dis:
                            st.markdown(f"<div style='{estilo_valor} color: #D62728;'>{str_dislike}</div>", unsafe_allow_html=True)
                        with c_lik:
                            st.markdown(f"<div style='{estilo_valor} color: #0A4B95;'>{str_like}</div>", unsafe_allow_html=True)
                        with c_pct:
                            st.markdown(f"<div style='{estilo_valor} color: #D97706;'>{str_pct}</div>", unsafe_allow_html=True)
                        with c_tot:
                            st.markdown(f"<div style='{estilo_valor}'>{str_total}</div>", unsafe_allow_html=True)

                        st.markdown(
                            "<hr style='border: none; border-top: 1px solid #ccc; margin-top: 0px; margin-bottom: 15.5px;' />",
                            unsafe_allow_html=True,
                        )
                else:
                    st.info("Nenhum dado encontrado.")
        else:
            # Visão "Objeto" (tabela plana por serviço)
            if not df_dados.empty:
                df_objeto = (
                    df_dados.groupby(["servico_nome", "orgao_sigla"], as_index=False)[["Dislike", "Like", "Total"]]
                    .sum()
                    .sort_values(by=["Dislike", "Total"], ascending=False)
                )
                df_objeto["% Dislike"] = df_objeto.apply(
                    lambda r: f"{round((r['Dislike'] / r['Total']) * 100)}%" if r["Total"] > 0 else "0%",
                    axis=1
                )
            else:
                df_objeto = pd.DataFrame(columns=["servico_nome", "orgao_sigla", "Dislike", "Like", "% Dislike", "Total"])

            st.dataframe(
                df_objeto,
                height=365,
                column_config={
                    "servico_nome": st.column_config.TextColumn("SERVIÇO", width=420),
                    "orgao_sigla": st.column_config.TextColumn("Órgão", width=75),
                    "Dislike": st.column_config.NumberColumn("👎 Dislike", width=80, format="localized"),
                    "Like": st.column_config.NumberColumn("👍 Like", width=80, format="localized"),
                    "% Dislike": st.column_config.TextColumn("% Dislike", width=80),
                    "Total": st.column_config.NumberColumn("Total", width=80, format="localized"),
                },
                width='stretch',
                hide_index=True
            )

        # 3. Rodapé de totais (compartilhado entre todas as 5 visões)
        tot_dislike = int(df_dados['Dislike'].sum()) if not df_dados.empty else 0
        tot_like = int(df_dados['Like'].sum()) if not df_dados.empty else 0
        tot_geral = int(df_dados['Total'].sum()) if not df_dados.empty else 0
        pct_dislike_total = round((tot_dislike / tot_geral) * 100) if tot_geral > 0 else 0

        tot_dislike_str = f"{tot_dislike:,}".replace(",", ".")
        tot_like_str = f"{tot_like:,}".replace(",", ".")
        tot_geral_str = f"{tot_geral:,}".replace(",", ".")

        st.markdown(
            f"**TOTAL**  →  👎 Dislike: **{tot_dislike_str}** | 👍 Like: **{tot_like_str}** | "
            f"% Dislike: **{pct_dislike_total}%** | Total: **{tot_geral_str}**"
        )

    renderizar_tabela_avaliacao(df_tabela, column_vision_selector)

# ---------------------------------------------------------
# 6. ÁREA INFERIOR — TAGS NEGATIVAS, TAGS POSITIVAS E COMENTÁRIOS
# ---------------------------------------------------------

def renderizar_grafico_tags(df_tags: pd.DataFrame, cor_barra: str):
    if df_tags.empty:
        st.info("Nenhuma tag registrada para o filtro selecionado.")
        return

    df_sorted = df_tags.iloc[::-1].copy()
    max_qtd = int(df_sorted['Quantidade'].max()) if not df_sorted.empty else 0

    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=df_sorted['Tag_label'],
        x=df_sorted['Quantidade'],
        orientation='h',
        marker_color=cor_barra,
        width=0.38,
        text=[f"{int(v):,}".replace(",", ".") for v in df_sorted['Quantidade']],
        textposition='inside',
        insidetextanchor='end',
        textfont=dict(color='white', size=11)
    ))

    for _, row in df_sorted.iterrows():
        fig.add_annotation(
            x=0,
            y=row['Tag_label'],
            text=f"<b>{row['Tag_label']}</b>",
            showarrow=False,
            xanchor='left',
            yanchor='bottom',
            yshift=9,
            font=dict(size=11, color='black')
        )

    fig.update_layout(
        xaxis=dict(visible=False, range=[0, max_qtd * 1.08] if max_qtd > 0 else None),
        yaxis_visible=False,
        margin=dict(t=18, b=5, l=5, r=10),
        height=295,
        showlegend=False,
        plot_bgcolor='rgba(0,0,0,0)'
    )
    st.plotly_chart(fig, width='stretch', config={'displayModeBar': False})


col_tags_neg, col_tags_pos, col_comentarios = st.columns([1, 1, 1.8])

with col_tags_neg:
    with st.container(border=True, height=360):
        st.markdown("<h6 style='text-align: center; color: #555;'>Tags negativas</h6>", unsafe_allow_html=True)
        renderizar_grafico_tags(df_tags_neg, "#D62728")

with col_tags_pos:
    with st.container(border=True, height=360):
        st.markdown("<h6 style='text-align: center; color: #555;'>Tags positivas</h6>", unsafe_allow_html=True)
        renderizar_grafico_tags(df_tags_pos, "#0A4B95")

with col_comentarios:
    with st.container(border=True, height=360):
        """
        st.markdown("<h6 style='text-align: center; color: #555;'>Comentários por serviço</h6>", unsafe_allow_html=True)

        if not df_comentarios.empty:
            # Ordena serviços com mais comentários primeiro
            contagem_servicos = (
                df_comentarios.groupby('servico_nome', as_index=False)
                .size()
                .sort_values(by=['size', 'servico_nome'], ascending=[False, True])
            )

            with st.container(height=290):
                for servico_nome in contagem_servicos['servico_nome']:
                    comentarios_servico = df_comentarios[df_comentarios['servico_nome'] == servico_nome]
                    with st.expander(servico_nome, expanded=False):
                        for row_c in comentarios_servico.itertuples():
                            cor_borda = "#0A4B95" if row_c.avaliacao_norm == "Like" else "#D62728"
                            st.markdown(
                                f"<div style='font-size: 0.90em; padding: 5px 8px; margin-bottom: 6px; "
                                f"border-left: 3px solid {cor_borda}; background-color: #f9f9f9;'>"
                                f"{row_c.comentario}</div>",
                                unsafe_allow_html=True
                            )
        else:
            st.info("Nenhum comentário encontrado para o filtro selecionado.")
    """