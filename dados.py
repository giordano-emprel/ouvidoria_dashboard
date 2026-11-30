import pandas as pd
import streamlit as st
from google.cloud import bigquery
from google.oauth2 import service_account

# ---------------------------------------------------------
# 1. Autenticação e Inicialização do Cliente BigQuery
# ---------------------------------------------------------

@st.cache_resource
def get_bigquery_client():
    # Carrega as credenciais a partir do secrets.toml
    credentials = service_account.Credentials.from_service_account_info(
        st.secrets["gcp_service_account"]
    )
    client = bigquery.Client(
        credentials=credentials,
        project=credentials.project_id,
    )
    return client

client = get_bigquery_client()

# ---------------------------------------------------------
# 2. Função de Consulta com Cache
# ---------------------------------------------------------

@st.cache_data(ttl=3600)  # Mantém o resultado em cache por 1 hora
def run_query(query: str, params: dict = None) -> pd.DataFrame:
    job_config = bigquery.QueryJobConfig()
    
    if params:
        query_params = []
        for key, value in params.items():
            query_params.append(bigquery.ScalarQueryParameter(key, "STRING", value))
        job_config.query_parameters = query_params

    query_job = client.query(query, job_config=job_config)
    return query_job.to_dataframe()

# ---------------------------------------------------------
# 3. Funções de Carga de Dados
# ---------------------------------------------------------

@st.cache_data
def carregar_dados_acessos_big_query():
    sql_query = """
        SELECT *
        FROM `cadastro-unico-pessoa.dashboard_ouvidoria.tb_acessos_agrupados`
    """
    with st.spinner("Carregando dados do BigQuery..."):
        df_acessos = run_query(sql_query)

    return df_acessos

@st.cache_data
def obter_dataframes_acessos(df: pd.DataFrame):

    ##### Dados para o gráfico de pizza (Proporção App/Web)
    df_pizza = (
        df.groupby('web_ou_app', as_index=False)['quantidade'].sum()
    )

    ##### Dados para o gráfico de barras empilhadas (Acessos por mês)
    df_mes = (
        df.groupby(['ano', 'mes', 'web_ou_app'])['quantidade']
        .sum()
        .unstack(fill_value=0)
        .reset_index()
    )
    df_mes.columns.name = None
    df_mes = df_mes.rename(
        columns=lambda x: str(x).capitalize() if str(x).lower() in ['web', 'app'] else x
    )

    # Defesa caso algum filtro zere App ou Web
    for col in ['App', 'Web']:
        if col not in df_mes.columns:
            df_mes[col] = 0

    df_mes = df_mes.sort_values(['ano', 'mes'])

    meses_pt = {
        1: 'Jan', 2: 'Fev', 3: 'Mar', 4: 'Abr', 5: 'Mai', 6: 'Jun',
        7: 'Jul', 8: 'Ago', 9: 'Set', 10: 'Out', 11: 'Nov', 12: 'Dez'
    }
    df_mes['mes_nome'] = df_mes['mes'].map(meses_pt)
    df_mes['App_str'] = df_mes['App'].apply(lambda x: f"{int(x):,}".replace(",", "."))
    df_mes['Web_str'] = df_mes['Web'].apply(lambda x: f"{int(x):,}".replace(",", "."))

    ##### Dados para a tabela de Serviços mais acessados
    
    df_tabela = (
        df.groupby(['nome', 'orgao_sigla', 'orgao_nome', 'web_ou_app'])['quantidade']
        .sum()
        .unstack(fill_value=0)
        .reset_index()
    )
    # Padroniza nomes das colunas geradas (WEB / APP)
    df_tabela.columns.name = None
    df_tabela = df_tabela.rename(columns=lambda x: str(x).upper() if str(x).lower() in ['web', 'app'] else x)

    # Defesa caso algum filtro zerar WEB ou APP
    for col in ['WEB', 'APP']:
        if col not in df_tabela.columns:
            df_tabela[col] = 0

    # 2. Totalizador e Ordenação
    df_tabela['total_acessos'] = df_tabela['WEB'] + df_tabela['APP']
    df_tabela = df_tabela[['nome', 'orgao_sigla', 'orgao_nome', 'total_acessos', 'WEB', 'APP']].sort_values(by='total_acessos', ascending=False)


    ##### Dados para o gráfico de Forma de acesso

    canal_normalizado = df['web_ou_app'].fillna('').astype(str).str.strip().str.lower()
    df_forma_base = df[canal_normalizado.isin(['app', 'web'])].copy()
    df_forma_base['web_ou_app'] = canal_normalizado[canal_normalizado.isin(['app', 'web'])]

    # Preserva registros nulos/vazios como '(Blank)' para não serem descartados no groupby
    df_forma_base['forma_acesso'] = (
        df_forma_base['forma_acesso']
        .fillna('')
        .astype(str)
        .str.strip()
        .replace('', 'Não Informado')
    )

    df_forma = (
        df_forma_base.groupby(['forma_acesso', 'web_ou_app'])['quantidade']
        .sum()
        .unstack(fill_value=0)
        .reset_index()
    )
    df_forma.columns.name = None
    df_forma = df_forma.rename(columns={
        'forma_acesso': 'Forma',
        'app': 'Acessos_App',
        'web': 'Acessos_Web'
    })

    # Defesa caso algum filtro zere App ou Web
    for col in ['Acessos_App', 'Acessos_Web']:
        if col not in df_forma.columns:
            df_forma[col] = 0
        df_forma[col] = df_forma[col].astype(int)

    # Ordena do maior para o menor total de acessos (mantendo o maior no topo do gráfico)
    df_forma['total'] = df_forma['Acessos_App'] + df_forma['Acessos_Web']
    df_forma = (
        df_forma.sort_values(by='total', ascending=False)
        [['Forma', 'Acessos_App', 'Acessos_Web']]
        .reset_index(drop=True)
    )

    return df_pizza, df_mes, df_tabela, df_forma


@st.cache_data
def carregar_dados_avaliacao_carta_big_query():
    sql_query = """
        SELECT *
        FROM `cadastro-unico-pessoa.dashboard_ouvidoria.tb_pspr_like_dislike`
    """
    with st.spinner("Carregando dados do BigQuery..."):
        df_avaliacao_carta = run_query(sql_query)

    return df_avaliacao_carta

@st.cache_data
def obter_dataframes_avaliacao_carta(df: pd.DataFrame):
    """Processa o DataFrame da tb_pspr_like_dislike e retorna os DataFrames de cada visual."""

    colunas_tabela = [
        'servico_nome', 'orgao_sigla', 'orgao_nome',
        'tema_categoria', 'grupo', 'publico_alvo',
        'Dislike', 'Like', 'Total'
    ]

    if df.empty:
        return (
            pd.DataFrame(columns=['Avaliação', 'Quantidade']),
            pd.DataFrame(columns=['ano', 'mes', 'mes_nome', 'Dislike', 'Like', 'Dislike_str', 'Like_str']),
            pd.DataFrame(columns=colunas_tabela),
            pd.DataFrame(columns=['Tag_label', 'Quantidade']),
            pd.DataFrame(columns=['Tag_label', 'Quantidade']),
            pd.DataFrame(columns=['servico_nome', 'avaliacao_norm', 'comentario'])
        )

    df_base = df.copy()

    # Normaliza a coluna de avaliação ('Like' / 'Dislike')
    avaliacao_norm = df_base['avaliacao_like_dislike'].fillna('').astype(str).str.strip().str.lower()
    df_base['avaliacao_norm'] = avaliacao_norm.map({'p': 'Like', 'n': 'Dislike'})
    df_validos = df_base[df_base['avaliacao_norm'].isin(['Like', 'Dislike'])].copy()

    # Padroniza colunas categóricas para não descartar registros nulos nos agrupamentos
    colunas_texto = ['servico_nome', 'orgao_sigla', 'orgao_nome', 'tema_categoria', 'grupo', 'publico_alvo']
    for col in colunas_texto:
        df_validos[col] = (
            df_validos[col]
            .fillna('')
            .astype(str)
            .str.strip()
            .replace('', 'Não Informado')
        )

    # ---------------------------------------------------------
    # 1. Dados para o gráfico de pizza (Proporção Like x Dislike)
    # ---------------------------------------------------------
    df_pizza = (
        df_validos.groupby('avaliacao_norm', as_index=False)
        .size()
        .rename(columns={'avaliacao_norm': 'Avaliação', 'size': 'Quantidade'})
    )

    # ---------------------------------------------------------
    # 2. Dados para o gráfico de barras agrupadas (Avaliações por mês)
    # ---------------------------------------------------------
    df_mes = (
        df_validos.groupby(['ano', 'mes', 'avaliacao_norm'])
        .size()
        .unstack(fill_value=0)
        .reset_index()
    )
    df_mes.columns.name = None

    for col in ['Dislike', 'Like']:
        if col not in df_mes.columns:
            df_mes[col] = 0

    df_mes = df_mes.sort_values(['ano', 'mes'])

    meses_pt = {
        1: 'Jan', 2: 'Fev', 3: 'Mar', 4: 'Abr', 5: 'Mai', 6: 'Jun',
        7: 'Jul', 8: 'Ago', 9: 'Set', 10: 'Out', 11: 'Nov', 12: 'Dez'
    }
    df_mes['mes_nome'] = df_mes['mes'].map(meses_pt)
    df_mes['Dislike_str'] = df_mes['Dislike'].apply(lambda x: f"{int(x):,}".replace(",", "."))
    df_mes['Like_str'] = df_mes['Like'].apply(lambda x: f"{int(x):,}".replace(",", "."))

    # ---------------------------------------------------------
    # 3. Dados granulares para a tabela interativa (5 visões)
    # ---------------------------------------------------------
    df_tabela = (
        df_validos.groupby(
            ['servico_nome', 'orgao_sigla', 'orgao_nome', 'tema_categoria', 'grupo', 'publico_alvo', 'avaliacao_norm']
        )
        .size()
        .unstack(fill_value=0)
        .reset_index()
    )
    df_tabela.columns.name = None

    for col in ['Dislike', 'Like']:
        if col not in df_tabela.columns:
            df_tabela[col] = 0

    df_tabela['Total'] = df_tabela['Dislike'] + df_tabela['Like']
    df_tabela = df_tabela[colunas_tabela].sort_values(by=['Dislike', 'Total'], ascending=False)

    # ---------------------------------------------------------
    # 4. Dados para Tags Negativas e Tags Positivas
    # ---------------------------------------------------------
    def processar_tags(df_sub: pd.DataFrame, top_n: int = 5) -> pd.DataFrame:
        series_tags = (
            df_sub['tags_like_dislike']
            .dropna()
            .astype(str)
            .str.split(r'[,;]')
            .explode()
            .str.strip()
        )
        series_tags = series_tags[(series_tags != '') & (series_tags.str.lower() != 'none')]

        if series_tags.empty:
            return pd.DataFrame(columns=['Tag_label', 'Quantidade'])

        df_tags = (
            series_tags.value_counts()
            .reset_index()
        )
        df_tags.columns = ['Tag', 'Quantidade']
        df_tags = df_tags.sort_values(by=['Quantidade', 'Tag'], ascending=[False, True]).head(top_n).reset_index(drop=True)

        # Ranking competitivo (ex.: 1 - ..., 2 - ..., 2 - ..., 4 - ...) fiel ao Power BI
        df_tags['Rank'] = df_tags['Quantidade'].rank(method='min', ascending=False).astype(int)
        df_tags['Tag_label'] = df_tags['Rank'].astype(str) + ' - ' + df_tags['Tag']
        return df_tags[['Tag_label', 'Quantidade']]

    df_tags_neg = processar_tags(df_validos[df_validos['avaliacao_norm'] == 'Dislike'])
    df_tags_pos = processar_tags(df_validos[df_validos['avaliacao_norm'] == 'Like'])

    # ---------------------------------------------------------
    # 5. Dados para Comentários por serviço
    # ---------------------------------------------------------
    df_comentarios = df_validos[['servico_nome', 'avaliacao_norm', 'comentario']].copy()
    df_comentarios['comentario'] = df_comentarios['comentario'].fillna('').astype(str).str.strip()
    df_comentarios = df_comentarios[
        (df_comentarios['comentario'] != '') &
        (df_comentarios['comentario'].str.lower() != 'none')
    ].reset_index(drop=True)

    return df_pizza, df_mes, df_tabela, df_tags_neg, df_tags_pos, df_comentarios