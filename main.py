from pathlib import Path

import pdfplumber
from pdfminer.pdfparser import PDFSyntaxError


BASE_DIR = Path(__file__).resolve().parent
pasta_pdfs = BASE_DIR / "amostra" / "arquivos_pdf"
if not pasta_pdfs.exists():
    pasta_pdfs = BASE_DIR / "amostra"
pasta_txt = BASE_DIR / "textos_extraidos"


def extrair_texto_pdf(caminho_pdf: Path) -> str:
    """Extrai o texto das páginas usando o PDFplumber já adotado no projeto."""
    texto_completo = []
    with pdfplumber.open(caminho_pdf) as pdf:
        for pagina in pdf.pages:
            texto = pagina.extract_text()
            if texto:
                texto_completo.append(texto)
    return "\n".join(texto_completo)


def executar_extracao() -> None:
    pasta_txt.mkdir(parents=True, exist_ok=True)
    arquivos_pdf = list(pasta_pdfs.glob("*.pdf"))
    if not arquivos_pdf:
        print("Nenhum arquivo PDF encontrado na pasta amostra.")

    for arquivo_pdf in arquivos_pdf:
        arquivo_txt = pasta_txt / f"{arquivo_pdf.stem}.txt"
        try:
            arquivo_txt.write_text(extrair_texto_pdf(arquivo_pdf), encoding="utf-8")
            print(f"Extraído: {arquivo_pdf.name}")
        except (OSError, PDFSyntaxError) as erro:
            print(f"Erro ao processar {arquivo_pdf.name}: {erro}")

    print("\nExtração finalizada!")


if __name__ == "__main__":
    executar_extracao()
