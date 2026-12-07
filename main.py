
from pathlib import Path

import pdfplumber
from pdfminer.pdfparser import PDFSyntaxError


# Diretório principal do projeto
BASE_DIR = Path(__file__).resolve().parent

# Pastas de entrada e saída
pasta_pdfs = BASE_DIR / "amostra"
pasta_txt = BASE_DIR / "textos_extraidos"

# Cria a pasta de saída caso não exista
pasta_txt.mkdir(parents=True, exist_ok=True)

# Lista os arquivos PDF da pasta de entrada
arquivos_pdf = list(pasta_pdfs.glob("*.pdf"))

if not arquivos_pdf:
    print("Nenhum arquivo PDF encontrado na pasta amostra.")

# Percorre todos os PDFs
for arquivo_pdf in arquivos_pdf:

    arquivo_txt = pasta_txt / f"{arquivo_pdf.stem}.txt"

    try:
        texto_completo = []

        with pdfplumber.open(arquivo_pdf) as pdf:

            for pagina in pdf.pages:
                texto = pagina.extract_text()

                if texto:
                    texto_completo.append(texto)

        # Salva o texto extraído
        arquivo_txt.write_text(
            "\n".join(texto_completo),
            encoding="utf-8"
        )

        print(f"Extraído: {arquivo_pdf.name}")

    except (OSError, PDFSyntaxError) as erro:
        print(f"Erro ao processar {arquivo_pdf.name}: {erro}")

print("\nExtração finalizada!")
