import streamlit as st

st.set_page_config(page_title="Dashboard Conecta Recife", layout="wide")

st.markdown("""
    <style>
    /* Reduz a distância entre a barra lateral e as visualizações */
    [data-testid="stMainBlockContainer"], .block-container {
        padding-left: 2rem !important;
        padding-right: 2rem !important;
        max-width: 100% !important;
    }

    /* Remove as bordas e contornos do botão do popover */
    button[data-testid="stPopoverButton"] {
        border: none !important;       /* Remove a bordas padrões */
    }

    /* Changes all popover trigger buttons to white */
    button[data-testid="stPopoverButton"] {
        background-color: #f0f2f6 !important;
        color: #4b4d58 !important;
    }
    </style>
""", unsafe_allow_html=True)

# Mapeamento das páginas para seus respectivos arquivos
paginas = {
    "Acessos": "pages/conecta_acessos.py",
    "Avaliação da Carta": "pages/conecta_avaliacao_carta.py",
    "Avaliação do Serviço": "pages/conecta_avaliacao_servico.py",
}

# Configuração da barra lateral para navegação
st.sidebar.title("Navegação")
selecao = st.sidebar.radio("CONECTA:", list(paginas.keys()))

# Executa o arquivo da página selecionada
with open(paginas[selecao], encoding="utf-8") as f:
    code = compile(f.read(), paginas[selecao], 'exec')
    exec(code, globals())