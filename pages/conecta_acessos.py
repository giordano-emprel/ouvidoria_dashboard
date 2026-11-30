import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dados import obter_dataframes_acessos, carregar_dados_acessos_big_query

# Carrega os dados (com cache)
df_acessos = carregar_dados_acessos_big_query()

# Inicializa a variável na sessão
if "filtro_tipo" not in st.session_state:
    st.session_state.filtro_tipo = []

st.header("Acessos às páginas do Conecta Recife", divider="gray")

# ---------------------------------------------------------
# 1. FORMULÁRIO DE FILTROS
# ---------------------------------------------------------

lista_orgaos = sorted([orgao for orgao in df_acessos['orgao_nome'].unique() if isinstance(orgao, str) and orgao.strip() != ''])
lista_servicos = sorted([servico for servico in df_acessos['nome'].unique() if isinstance(servico, str) and servico.strip() != ''])
lista_anos = sorted([ano for ano in df_acessos['ano'].unique()])

with st.form("filtros_acessos_form"):
    col1, col2, col3, col4, col5 = st.columns([2, 2, 4, 1.5, 1.5], vertical_alignment="bottom")
    
    with col1:
        st.markdown("Tipo do órgão") 
        orgao_tipo = st.selectbox("Tipo do órgão", ["Todos", "Prefeitura", "Externo"], label_visibility="collapsed")
    with col2:
        st.markdown("Nome do órgão") 
        with st.popover("Selecionar", width='stretch'):
            orgaos_selecionados = [o for o in lista_orgaos if st.checkbox(o, key=f"orgao_{o}")]
    with col3:
        st.markdown("Pesquisa por item")
        pesquisa = st.selectbox(label="Pesquisa por item", options=lista_servicos, index=None, placeholder="Pesquisar...", label_visibility="collapsed")
    with col4:
        st.markdown("Ano") 
        with st.popover("Selecionar", width='stretch'):
            anos_selecionados = [a for a in lista_anos if st.checkbox(a, key=f"ano_{a}")]
    with col5:
        st.markdown("Mês") 
        with st.popover("Selecionar", width='stretch'):
            meses_lista = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
            meses_selecionados = [m for m in meses_lista if st.checkbox(m, key=f"mes_{m}")]
    
    col_submit, col_clear = st.columns([8, 1])
    with col_submit:
        submit_button = st.form_submit_button(label="Aplicar Filtros")

# Lógica de filtragem local

mask_acessos = pd.Series(True, index=df_acessos.index)

if orgao_tipo != "Todos":
    mask_acessos &= (df_acessos['orgao_tipo'] == orgao_tipo)
    
if orgaos_selecionados:
    mask_acessos &= df_acessos['orgao_nome'].isin(orgaos_selecionados)
    
if pesquisa != None:
    mask_acessos &= (df_acessos['nome'] == pesquisa)
    
if anos_selecionados:
    mask_acessos &= df_acessos['ano'].isin(anos_selecionados)

# Nova lógica para múltiplos Meses
if meses_selecionados:
    meses_map = {"Jan": 1, "Fev": 2, "Mar": 3, "Abr": 4, "Mai": 5, "Jun": 6, 
                    "Jul": 7, "Ago": 8, "Set": 9, "Out": 10, "Nov": 11, "Dez": 12}
    meses_int = [meses_map[m] for m in meses_selecionados]
    mask_acessos &= df_acessos['mes'].isin(meses_int)

# Filtro do st.segmented_control incorporado na mesma máscara
if st.session_state.filtro_tipo:
    mask_acessos &= df_acessos['tipo_acessado'].isin(st.session_state.filtro_tipo)
    
df_acessos = df_acessos[mask_acessos]

# ---------------------------------------------------------
# 3. CONSTRUÇÃO DOS GRÁFICOS
# ---------------------------------------------------------

df_pizza, df_mes, df_tabela, df_forma = obter_dataframes_acessos(df_acessos)

# --- LINHA SUPERIOR DE VISUALIZAÇÕES (Com Molduras) ---
col_graf1, col_graf2 = st.columns([1, 2.5])

with col_graf1:
    with st.container(border=True, height=320):
        c_tit, c_help = st.columns([0.88, 0.10])
        with c_tit:
            st.markdown(
                "<h6 style='text-align: center; font-size: 0.90em ; margin-left: 15%; color: #555; '>Proporção App x Web</h6>",
                unsafe_allow_html=True
            )
        with c_help:
            st.markdown(
                "\u00A0",
                help="Exibe a distribuição percentual dos acessos totais por canal (App, Web e Zap), incluindo registros sem órgão identificado."
            )

        # Gráfico de Pizza (Proporção App/Web/Zap)
        fig_pizza = px.pie(
            df_pizza, 
            values='quantidade', 
            names='web_ou_app', 
            hole=0, 
            color='web_ou_app',
            color_discrete_map={'app': '#E36B15', 'web': '#0A4B95', 'zap': "#767676"}
        )
        fig_pizza.update_traces(
            textinfo='label+percent',
            textposition='outside',
            textfont_size=11,
            domain=dict(x=[0.12, 0.88], y=[0.12, 0.88])  # Reduz o disco para dar folga aos rótulos
        )
        fig_pizza.update_layout(
            showlegend=False,
            uniformtext_minsize=10,
            uniformtext_mode='show',
            margin=dict(t=25, b=25, l=35, r=35),
            height=227
        )
        st.plotly_chart(fig_pizza, width='stretch', config={'displayModeBar': False})


# =====================================================================
# 2. CONSTRUÇÃO DO GRÁFICO
# =====================================================================
with col_graf2:
    with st.container(border=True):
        st.markdown("<h6 style='text-align: center; color: #555;'>Total acessos por mês</h6>", unsafe_allow_html=True)
        
        fig_mes = go.Figure(data=[
            # Barra APP (Laranja)
            go.Bar(
                name='App', 
                # Eixo X Multicategoria: passa o Ano primeiro, depois o Mês
                x=[df_mes['ano'], df_mes['mes_nome']], 
                y=df_mes['App'], 
                marker_color='#E36B15',
                text=df_mes['App_str'],     # Texto a ser exibido
                textposition='inside',         # Força o texto para dentro da barra
                insidetextanchor='middle',     # Centraliza o texto na barra
                textfont=dict(color='white')   # Cor da fonte (branco contrasta bem com laranja escuro)
            ),
            # Barra WEB (Azul)
            go.Bar(
                name='Web', 
                # Eixo X Multicategoria: passa o Ano primeiro, depois o Mês
                x=[df_mes['ano'], df_mes['mes_nome']], 
                y=df_mes['Web'], 
                marker_color='#0A4B95',
                text=df_mes['Web_str'],
                textposition='inside',
                insidetextanchor='middle',
                textfont=dict(color='white')
            )
        ])
        
        fig_mes.update_layout(
            barmode='stack', 
            margin=dict(t=10, b=20, l=10, r=10), 
            height=250, # Aumentei um pouco a altura para acomodar os eixos duplos
            showlegend=False,
            # Remove o título do eixo X pois o ano já estará agrupando na parte inferior
            xaxis=dict(
                title="", 
                tickfont=dict(size=12),
                type='multicategory', # Força o estilo hierárquico do Plotly
                showdividers=True,
                dividercolor='#dddddd'  # Altera a cor de preto para cinza claro
            ),
            # Opcional: Ocultar o eixo Y se quiser focar apenas nos números dentro das barras
            yaxis=dict(showticklabels=False, showgrid=False, zeroline=False)
        )
        
        st.plotly_chart(fig_mes, width='stretch', config={'displayModeBar': False})

# --- ÁREA INFERIOR (Tabela e Forma de Acesso) (Com Molduras) ---
col_tab, col_forma = st.columns([2.5, 1])

with col_tab:
    with st.container(border=True, height=500):
        col_item_type_selector, column_vision_selector, col_help = st.columns([4, 1, 0.18])

        # Mantido fora do fragmento para atualizar os gráficos superiores
        with col_item_type_selector:
            options = ["SERVIÇO", "PROGRAMA", "EVENTO"]
            st.segmented_control(
                "Item Type",
                options,
                selection_mode="multi",
                label_visibility="collapsed",
                key="filtro_tipo"
            )

        with col_help:
            st.markdown(
                "\u00A0",
                help="Filtre os registros por categoria (Serviço, Programa ou Evento) e alterne a visualização agrupada por Objeto ou Órgão. Os totais de acessos são exibidos no rodapé da tabela e consideram apenas registros com órgão identificado."
            )

        @st.fragment
        def renderizar_tabela_interativa(df_dados, col_radio):
            with col_radio:
                selected_vision = st.radio(
                    "Vision",
                    options=["Objeto", "Órgão"],
                    label_visibility="collapsed",
                    key="visao_tabela"
                )

            if selected_vision == "Órgão":
                col_ratio = [5.5, 1, 1, 1]

                # 1. Cabeçalho da visão agrupada
                col_h1, col_h2, col_h3, col_h4 = st.columns(col_ratio)

                # Ajuste 'font-size' para o tamanho da letra e 'padding-top' para descer mais o texto
                estilo_cabecalho = "font-size: 0.85em; font-weight: 600; padding-top: 10px; margin-bottom: 0px; line-height: 1.1;"
                estilo_valor = "font-size: 0.85em; font-weight: 600; padding-top: 9px; white-space: nowrap;"

                col_h1.markdown(f"<div style='{estilo_cabecalho} margin-left: 50px;'>Órgão</div>", unsafe_allow_html=True)
                col_h2.markdown(f"<div style='{estilo_cabecalho} margin-left: -15px;'>Total Acessos</div>", unsafe_allow_html=True)
                col_h3.markdown(f"<div style='{estilo_cabecalho}'>WEB</div>", unsafe_allow_html=True)
                col_h4.markdown(f"<div style='{estilo_cabecalho}'>APP</div>", unsafe_allow_html=True)

                st.markdown(
                    "<hr style='margin: 2px 0 8px 0; border: none; border-top: 1px solid #ddd;' />",
                    unsafe_allow_html=True,
                )

                # 2. Container com rolagem para os expanders
                with st.container(height=324):
                    if not df_dados.empty:
                        df_orgaos = (
                            df_dados.groupby("orgao_nome")[["total_acessos", "WEB", "APP"]]
                            .sum()
                            .reset_index()
                            .sort_values("total_acessos", ascending=False)
                        )

                        for _, linha_orgao in df_orgaos.iterrows():
                            orgao = linha_orgao["orgao_nome"]
                            tot_acessos = f"{int(linha_orgao['total_acessos']):,}".replace(",", ".")
                            tot_web = f"{int(linha_orgao['WEB']):,}".replace(",", ".")
                            tot_app = f"{int(linha_orgao['APP']):,}".replace(",", ".")

                            c_exp, c_tot, c_web, c_app = st.columns(col_ratio)

                            with c_exp:
                                with st.expander(orgao, expanded=False):
                                    df_servicos = df_dados[df_dados["orgao_nome"] == orgao].sort_values(
                                        "total_acessos", ascending=False
                                    )
                                    # Header inside expander
                                    html_servicos = (
                                        "<div style='display: flex; flex-direction: column; width: 100%;'>"
                                        "<div style='display: flex; font-size: 0.85em; font-weight: 600; color: #555; padding-bottom: 4px; margin-bottom: 4px; border-bottom: 1px solid #ccc;'>"
                                        "<div style='flex: 4; padding-right: 10px;'>Serviço</div>"
                                        "<div style='flex: 1; padding-right: 5px;'>Total</div>"
                                        "<div style='flex: 1; padding-right: 5px;'>WEB</div>"
                                        "<div style='flex: 1;'>APP</div>"
                                        "</div>"
                                    )

                                    for servico in df_servicos.itertuples():
                                        s_nome = servico.nome
                                        s_tot = f"{int(servico.total_acessos):,}".replace(",", ".")
                                        s_web = f"{int(servico.WEB):,}".replace(",", ".")
                                        s_app = f"{int(servico.APP):,}".replace(",", ".")

                                        # Records inside expander
                                        html_servicos += (
                                            "<div style='display: flex; font-size: 0.90em; padding: 4px 0; border-bottom: 1px dashed #eee;'>"
                                            f"<div style='flex: 4; padding-right: 10px;'>{s_nome}</div>"
                                            f"<div style='flex: 1; padding-right: 5px;'>{s_tot}</div>"
                                            f"<div style='flex: 1; padding-right: 5px;'>{s_web}</div>"
                                            f"<div style='flex: 1;'>{s_app}</div>"
                                            "</div>"
                                        )

                                    html_servicos += "</div>"

                                    st.markdown(html_servicos, unsafe_allow_html=True)

                            with c_tot:
                                st.markdown(f"<div style='{estilo_valor}'>{tot_acessos}</div>", unsafe_allow_html=True)
                            with c_web:
                                st.markdown(f"<div style='{estilo_valor}'>{tot_web}</div>", unsafe_allow_html=True)
                            with c_app:
                                st.markdown(f"<div style='{estilo_valor}'>{tot_app}</div>", unsafe_allow_html=True)

                            st.markdown(
                                "<hr style='border: none; border-top: 1px solid #ccc; margin-top: 0px; margin-bottom: 15.5px;' />",
                                unsafe_allow_html=True,
                            )
                    else:
                        st.info("Nenhum dado encontrado.")
            else:
                # Visão "Objeto" (tabela padrão)
                st.dataframe(
                    df_tabela, 
                    height=365,
                    column_config={
                        "nome": st.column_config.TextColumn("Item", width=390),
                        "orgao_sigla": st.column_config.TextColumn("Órgão", width=70),
                        "orgao_nome": None,
                        "total_acessos": st.column_config.NumberColumn("Total", width=70, format="localized"),
                        "WEB": st.column_config.NumberColumn("WEB", width=70, format="localized"),
                        "APP": st.column_config.NumberColumn("APP", width=70, format="localized")
                    },
                    width='stretch',
                    hide_index=True
                )

            # 3. Rodapé de totais (compartilhado entre as duas visões)
            tot_acessos = f"{df_dados['total_acessos'].sum():,}".replace(",", ".")
            tot_web = f"{df_dados['WEB'].sum():,}".replace(",", ".")
            tot_app = f"{df_dados['APP'].sum():,}".replace(",", ".")

            st.markdown(f"**TOTAL**  →  Total Acessos: **{tot_acessos}** | WEB: **{tot_web}** | APP: **{tot_app}**")

        renderizar_tabela_interativa(df_tabela, column_vision_selector)
        
            #"""  
    
            # # 4. Exibição no Streamlit
            # st.dataframe(
            #     df_tabela, 
            #     column_config={
            #         "nome": st.column_config.TextColumn("Serviço", width="large"),
            #         "orgao_sigla": st.column_config.TextColumn("Órgão", width="small"),
            #         "total_acessos": st.column_config.NumberColumn("Total Acessos", format="%d"),
            #         "WEB": st.column_config.NumberColumn("WEB", format="%d"),
            #         "APP": st.column_config.NumberColumn("APP", format="%d")
            #     },
            #     width='stretch',
            #     hide_index=True
            # )
            # # 3. Totais do rodapé
            # tot_acessos = f"{df_tabela['total_acessos'].sum():,}".replace(',', '.')
            # tot_web = f"{df_tabela['WEB'].sum():,}".replace(',', '.')
            # tot_app = f"{df_tabela['APP'].sum():,}".replace(',', '.')
                
            # st.markdown(f"**TOTAL**  →  Total Acessos: **{tot_acessos}** | WEB: **{tot_web}** | APP: **{tot_app}**")
            
with col_forma:
    with st.container(border=True, height=500):
        st.markdown("<h6 style='text-align: center; color: #555;'>Forma de acesso</h6>", unsafe_allow_html=True)

        if not df_forma.empty:
            # Inverte a ordem para exibir a forma com mais acessos no topo
            df_forma_sorted = df_forma.iloc[::-1].copy()

            fig_forma = go.Figure()

            # Barra Laranja (App)
            fig_forma.add_trace(go.Bar(
                name='App',
                y=df_forma_sorted['Forma'],
                x=df_forma_sorted['Acessos_App'],
                orientation='h',
                marker_color='#E36B15',
                width=0.35
            ))

            # Barra Azul (Web)
            fig_forma.add_trace(go.Bar(
                name='Web',
                y=df_forma_sorted['Forma'],
                x=df_forma_sorted['Acessos_Web'],
                orientation='h',
                marker_color='#0A4B95',
                width=0.35
            ))

            # Adiciona o nome da categoria ACIMA da barra e o total acumulado À DIREITA
            totais = df_forma_sorted['Acessos_App'] + df_forma_sorted['Acessos_Web']
            max_total = int(totais.max()) if not totais.empty else 0

            for _, row in df_forma_sorted.iterrows():
                total_acessos = int(row['Acessos_App'] + row['Acessos_Web'])
                total_formatado = f"{total_acessos:,}".replace(',', '.')

                # Texto da categoria (em cima da barra)
                fig_forma.add_annotation(
                    x=0,
                    y=row['Forma'],
                    text=f"<b>{row['Forma']}</b>",
                    showarrow=False,
                    xanchor='left',
                    yanchor='bottom',
                    yshift=10,
                    font=dict(size=12, color='black')
                )

                # Valor total (à direita da barra empilhada)
                fig_forma.add_annotation(
                    x=total_acessos,
                    y=row['Forma'],
                    text=f" {total_formatado}",
                    showarrow=False,
                    xanchor='left',
                    yanchor='middle',
                    font=dict(size=11, color='black')
                )

            # Altura proporcional à quantidade de categorias exibidas
            altura_grafico = max(300, len(df_forma_sorted) * 55)

            fig_forma.update_layout(
                barmode='stack',
                xaxis=dict(
                    visible=False,
                    range=[0, max_total * 1.28] if max_total > 0 else None
                ),
                yaxis_visible=False,
                margin=dict(t=20, b=10, l=10, r=20),
                height=altura_grafico,
                showlegend=False,
                plot_bgcolor='rgba(0,0,0,0)'
            )

            st.plotly_chart(fig_forma, width='stretch', config={'displayModeBar': False})
        else:
            st.info("Nenhum dado encontrado.")