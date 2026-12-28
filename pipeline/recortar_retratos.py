"""Recorta as quatro folhas de retratos (arte/retratos) em um .webp por raça, usado pela tela.

Cada folha tem 3 colunas e 2 linhas. O recorte acha o topo da cabeça pelo contraste com o fundo da célula
e fecha um quadrado que corta o busto antes da borda pintada, para o retrato encher o azulejo.
"""
from pathlib import Path

import numpy as np
from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
FOLHAS = [
    ["labrador", "dachshund", "yorkshire", "beagle", "srd-siames", "persa"],
    ["shih-tzu", "spitz-alemao", "pug", "lhasa-apso", "bulldog-frances", "cocker-spaniel"],
    ["golden-retriever", "pastor-alemao", "husky-siberiano", "boxer", "border-collie", "srd-caramelo"],
    ["british-shorthair", "maine-coon", "ragdoll", "angora", "srd-rajado", None],
]
LADO = 306


def recortar() -> int:
    saida = RAIZ / "frontend" / "public" / "retratos"
    saida.mkdir(parents=True, exist_ok=True)
    feitos = 0
    for n, nomes in enumerate(FOLHAS, 1):
        folha = Image.open(RAIZ / "arte" / "retratos" / f"folha{n}.png").convert("RGB")
        larg, alt = folha.width / 3, folha.height / 2
        for i, nome in enumerate(nomes):
            if not nome:
                continue
            x0, y0 = round(i % 3 * larg) + 2, round(i // 3 * alt) + 2
            cel = np.asarray(folha.crop((x0, y0, round(x0 + larg) - 4, round(y0 + alt) - 4))).astype(int)
            fundo = np.median(cel[:20].reshape(-1, 3), axis=0)
            pet = np.abs(cel - fundo).sum(axis=2) > 90
            topo = int(np.argmax(pet.sum(axis=1) > 6))
            colunas = np.where(pet[topo : topo + 200].sum(axis=0) > 6)[0]
            meio = (colunas[0] + colunas[-1]) // 2
            esq = int(np.clip(meio - LADO // 2, 0, cel.shape[1] - LADO))
            cima = int(np.clip(topo - 16, 0, cel.shape[0] - LADO))
            Image.fromarray(cel[cima : cima + LADO, esq : esq + LADO].astype("uint8")).resize((420, 420), Image.LANCZOS).save(saida / f"{nome}.webp", quality=86)
            feitos += 1
    return feitos


if __name__ == "__main__":
    print(recortar(), "retratos em frontend/public/retratos")
