# # Carregar a tabela
# tabela = pd.read_csv("arquivos.py/HD_MUNICIPIO_202508191027.csv")

# # Escolher a coluna para verificar repetições (exemplo: coluna "C")
# coluna = "CODIGO_IBGE"

# # Contar quantas vezes cada valor aparece
# contagem = tabela[coluna].value_counts()

# # Filtrar apenas os valores que aparecem mais de uma vez
# repetidos = contagem[contagem > 1]

# # Mostrar no terminal
# print("Valores repetidos encontrados na coluna", coluna, ":")
# print(repetidos)

# # # Se quiser salvar em CSV
# repetidos.to_csv("valores_repetidos.csv")

#  docker run --rm -v $(pwd):/app python-pandas   
# docker build -t python-pandas .



# tabela1 = pd.read_csv("arquivos.py/HD_MUNICIPIO_202508191027.csv")
# tabela2 = pd.read_csv("arquivos.py/RELATORIO_DTB_BRASIL_2024_DISTRITOS.csv")
 

# # Junta as duas colunas em uma só e remove os iguais
# diferentes = pd.concat([
#     tabela1[["CODIGO_IBGE"]].rename(columns={"Código de Distrito Completo": "CODIGO"}),
#     tabela2[["Código de Distrito Completo"]].rename(columns={"CODIGO_IBGE": "CODIGO"})
# ]).drop_duplicates(keep=False)

# # Mostra no terminal
# print("Valores diferentes encontrados:")
# print(diferentes)

# # Salva em CSV
# diferentes.to_csv("valores_diferentes.csv", index=False)


import pandas as pd
from pathlib import Path
from unidecode import unidecode
from rapidfuzz import process, fuzz

# -----------------------------
# normalização
# -----------------------------
def normalizar(texto):
    if pd.isna(texto):
        return ""
    return unidecode(str(texto)).lower().strip()


# -----------------------------
# caminhos
# -----------------------------
BASE_DIR = Path(__file__).resolve().parent.parent

hd_path = BASE_DIR / "data/raw/HD_MUNICIPIO_202508191027.csv"
dtb_path = BASE_DIR / "data/raw/RELATORIO_DTB_BRASIL_2024_MUNICIPIOS.csv"

# -----------------------------
# carregar dados
# -----------------------------
hd = pd.read_csv(hd_path, dtype=str)

# DEBUG
# print("Colunas brutas HD:")
# for col in hd.columns:
#     print(repr(col))
# print([repr(c) for c in hd.columns])


dtb = pd.read_csv(
    dtb_path,
    sep=",",          # ajuste se for ;
    encoding="utf-8-sig",
    skiprows=6,
    header=0,
    dtype=str
)

# DEBUG
# print("Colunas brutas DTB:")
# for col in dtb.columns:
#     print(repr(col))
# print([repr(c) for c in dtb.columns])


# -----------------------------
# limpeza DTB
# -----------------------------
dtb = dtb.loc[:, dtb.columns.notna()]

dtb.columns = (
    dtb.columns
    .str.strip()
    .str.replace('"', '', regex=False)
)

dtb = dtb.loc[:, ~dtb.columns.str.contains("^Unnamed")]

# DEBUG
# print("Colunas limpas DTB:")
# print(dtb.columns.tolist())

# -----------------------------
# limpar nomes de colunas
# -----------------------------
hd.columns = hd.columns.str.strip()
dtb.columns = dtb.columns.str.strip()

# -----------------------------
# normalização
# -----------------------------
hd["UF"] = hd["UF"].str.upper().str.strip()
hd["nome_norm"] = hd["NOME"].apply(normalizar)
hd["chave"] = hd["UF"] + "_" + hd["nome_norm"]

dtb["UF"] = dtb["UF"].str.upper().str.strip()
dtb["nome_norm"] = dtb["Nome_Município"].apply(normalizar)

# -----------------------------
# estrutura por UF (mais seguro)
# -----------------------------
municipios_por_uf = {}

for uf in dtb["UF"].dropna().unique():
    subset = dtb[dtb["UF"] == uf]
    municipios_por_uf[uf] = subset[["nome_norm", "Nome_Município", "Código Município Completo"]].to_dict("records")


# -----------------------------
# função de matching
# -----------------------------
def encontrar_match(row):

    nome = row["nome_norm"]
    uf = row["UF"]

    if uf not in municipios_por_uf:
        return None, None

    candidatos = municipios_por_uf[uf]

    nomes_lista = [c["nome_norm"] for c in candidatos]

    resultado = process.extractOne(
        nome,
        nomes_lista,
        scorer=fuzz.token_set_ratio
    )

    if resultado is None:
        return None, None

    melhor_nome, score, idx = resultado

    # fallback
    if score < 90:
        resultado = process.extractOne(
            nome,
            nomes_lista,
            scorer=fuzz.partial_ratio
        )

        if resultado is None:
            return None, None

        melhor_nome, score, idx = resultado

        if score < 85:
            return None, None

    # 🔥 AQUI ESTÁ A CORREÇÃO REAL
    registro = candidatos[idx]

    return (
        registro["Nome_Município"],
        registro["Código Município Completo"]
    )


# -----------------------------
# gerar mapeamento único
# -----------------------------
mapeamento = {}

for chave, grupo in hd.groupby("chave"):

    uf = grupo["UF"].iloc[0]
    nome = grupo["nome_norm"].iloc[0]

    row_fake = {
        "UF": uf,
        "nome_norm": nome
    }

    nome_corrigido, codigo = encontrar_match(row_fake)

    # DEBUG
    # if nome_corrigido is None:
    #     print(f"SEM MATCH: {uf} - {nome}")

    mapeamento[chave] = (nome_corrigido, codigo)


# -----------------------------
# aplicar mapeamento
# -----------------------------
def aplicar(row):

    chave = row["chave"]

    nome_corrigido, codigo = mapeamento.get(chave, (None, None))

    if nome_corrigido is not None and nome_corrigido != "":
        row["NOME"] = str(nome_corrigido).strip()

    if codigo is not None and codigo != "":
        row["CODIGO_IBGE"] = codigo

    return row


hd = hd.apply(aplicar, axis=1)

# -----------------------------
# remover auxiliar
# -----------------------------
hd = hd.drop(columns=["nome_norm", "chave"], errors="ignore")

# -----------------------------
# garantir estrutura final
# -----------------------------
colunas_finais = [
    "MUNICIPIO",
    "UF",
    "NOME",
    "VERBAIRRO",
    "VERLOG",
    "CEP",
    "DESVINC_BAIRRO_LOGR",
    "CODIGO_IBGE"
]

hd = hd[colunas_finais]

# -----------------------------
# salvar
# -----------------------------
output_path = BASE_DIR / "data/output/HD_MUNICIPIO_CORRIGIDO.csv"
output_path.parent.mkdir(parents=True, exist_ok=True)

hd.to_csv(
    output_path,
    index=False,
    encoding="utf-8",
    # quoting=csv.QUOTE_ALL
)

print(f"Arquivo gerado: {output_path}")
print("Códigos únicos:", hd["CODIGO_IBGE"].nunique())
print("Total linhas:", len(hd))






