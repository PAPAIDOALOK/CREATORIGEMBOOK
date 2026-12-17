# Design — CREATORIGEMBOOK (setup do repo coloring-books)

**Status:** aprovado pelo parceiro em 2026-12-17. Nada foi implementado além do clone.
**Data:** 2026-12-17

---

## 1. Intenção e por quê

Trazer o repositório `https://github.com/ElliottSax/coloring-books` para a pasta local `CREATORIGEMBOOK`, montar o ambiente e deixar a ferramenta rodando de ponta a ponta na máquina do parceiro. O repo gera livros de colorir para a Amazon KDP: imagens de IA grátis (Pollinations.ai) → arte de linha preto-no-branco (OpenCV) → PDF 300 DPI 8,5×11.

O parceiro quer o projeto **como ele é** — clone fiel, sem reconstrução — com interface por linha de comando igual ao original.

## 2. Decisões do parceiro (palavras dele)

- "Trazer o repo como ele é" (não reconstruir, não adaptar agora).
- Interface: "Linha de comando (igual o original)".
- Interagir sempre por **opções/escolhas** no decorrer do projeto — nenhuma pergunta aberta.

## 3. Approaches consideradas

| # | Abordagem | O que dá | O que custa |
|---|-----------|----------|-------------|
| 1 | **Clone fiel + setup (escolhida)** | Rápido, mantém código testado do upstream, MIT | Depende da compatibilidade do stack com a máquina |
| 2 | Reconstruir do zero com stack nova | Código 100% do jeito do parceiro | Muito trabalho sem ganho agora; ele descartou |
| 3 | Clone + melhorias por cima | Personalização | Escopo maior do que o pedido; fica para depois |

## 4. Como vai ser (plano curto)

1. Clone já realizado: `C:\Users\ORIGEM\Documents\Projeto Padrão\CREATORIGEMBOOK` apontando para o remote original.
2. Ambiente virtual com **Python 3.12** (`C:\Users\ORIGEM\AppData\Local\Programs\Python\Python312`) dentro da pasta — o Python padrão é o 3.15, que pode não ter wheels do `opencv-python`; 3.12 tem.
3. `pip install -r requirements.txt` (requests, Pillow, reportlab, opencv-python, numpy).
4. Teste de fumaça: `python coloring_book_generator.py --list-themes` e geração de 1 página (Pollinations.ai — grátis, requer internet).
5. Corrigir somente o que quebrar (caminhos Windows etc.), sem reescrever o projeto.
6. `README-CREATORIGEMBOOK.md` na raiz com os comandos que funcionam nesta máquina.

## 5. Constraints

- Windows (PowerShell), sem chave de API obrigatória.
- Geração depende do serviço externo gratuito Pollinations.ai; se bloquear/timar, só a geração fica afetada — instalação e `--list-themes` continuam válidos.
- Não alterar código do upstream exceto correção estritamente necessária de compatibilidade; qualquer alteração é registrada aqui.

## 6. Non-goals

- Interface web ou de desktop.
- Novos temas, melhorias de qualidade, fork publicado.
- Publicação real na KDP (geração de PDF sim; conta/upload não).

## 7. Anti-goals

- Reescrever o gerador em outra linguagem.
- Deixar o ambiente sem teste de ponta a ponta ("instalou e deve funcionar").

## 8. O que fica para o implementador decidir

- Correções mínimas de compatibilidade que o teste de fumaça revelar.
- Comando exato da geração de 1 página conforme o CLI atual do repo.

## 9. Teste de aceitação

- `python coloring_book_generator.py --list-themes` lista os 7 temas.

> **Errata (2026-12-17):** o código v2.2.1 deste repo lista **17** temas; os 7 originais estão todos presentes. Correção detalhada em `README-CREATORIGEMBOOK.md`.
- Geração de 1 página produz PNG em `output/` e, com `--pdf`, um PDF 300 DPI.
- `README-CREATORIGEMBOOK.md` permite repetir tudo do zero seguindo só o documento.
