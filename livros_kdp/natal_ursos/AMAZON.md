# Cozy Christmas Bears — dados para cadastrar na KDP

Arquivos: `kdp/Cozy Christmas Bears - interior.pdf` (miolo) e `kdp/Cozy Christmas Bears - cover.pdf` (capa).

## Configuração do paperback

| Campo na KDP | Valor |
|---|---|
| Ink and paper type | Black & white interior with **white** paper |
| Trim size | **8.5 x 11 in** |
| Bleed settings | **No bleed** (o miolo) |
| Paperback cover finish | Glossy (fica mais vivo em livro infantil) |
| Page count (o PDF já tem) | 66 páginas |
| Capa | 17.3986 x 11.25 in, lombada 0.1486 in (sem texto na lombada: a KDP só imprime acima de 79 páginas) |

## Detalhes do livro (em inglês, para a Amazon.com)

**Title:** Cozy Christmas Bears

**Subtitle:** A Coloring Storybook for Kids Ages 4-8: Pip and the Lost Christmas Sack – 30 Cute Christmas Pictures to Read and Color

**Author:** Origem Kids

**Description:**

> Help Pip save Christmas!
>
> On a stormy Christmas Eve, a little bear named Pip sees Santa's sleigh tossed by the wind, and a big red sack of presents falls into the snowy forest. With Papa Bear and his friends Benny Bunny, Fifi Fox and Olive the Owl, Pip sets off to deliver every gift before morning.
>
> This cozy coloring storybook combines a heartwarming Christmas tale with 30 adorable pictures to color:
>
> - 30 story scenes: read a page, then color the picture next to it
> - A gentle story about kindness, friendship and the joy of giving
> - Large 8.5 x 11 in pages with clear, detailed line art
> - A "This book belongs to" page and a bonus page to draw your favorite part of the story
> - A perfect Christmas gift and stocking stuffer for kids ages 4-8
>
> Grab your crayons and join Pip in the Whispering Pines for a Christmas adventure!

**Keywords (7 campos):**
1. christmas coloring book for kids ages 4-8
2. bear coloring book for kids
3. christmas story book for toddlers and preschool
4. santa reindeer coloring pages kids
5. cute animals christmas activity book
6. christmas gift stocking stuffer for kids
7. winter holiday coloring storybook

**Categories (escolha até 3):**
- Juvenile Nonfiction > Activity Books > Coloring
- Juvenile Fiction > Holidays & Celebrations > Christmas & Advent
- Juvenile Fiction > Animals > Bears

**Reading age:** 4 a 8 anos · **Adult content:** No · **Primary marketplace:** Amazon.com

## Conteúdo gerado por IA (a KDP pergunta)

Responda **Yes** e marque:
- **Images:** AI-generated (as ilustrações foram desenhadas por IA e conferidas uma a uma).
- **Text:** AI-generated (a história foi escrita com IA).

## Como foi feito (para refazer)

- História e pedidos de desenho: `historia.json` (temas `christmas_bears` e `christmas_bears_capa_cor` no `themes/themes.json`).
- Páginas: `paginas/page_001.png` ... `page_030.png` (gerados na nuvem do GitHub).
- Arte da capa: `arte_capa.png` (gerada colorida e ampliada 4x com Real-ESRGAN).
- Montagem: `python montar_kdp.py --historia livros_kdp/natal_ursos/historia.json --paginas livros_kdp/natal_ursos/paginas --capa-arte livros_kdp/natal_ursos/arte_capa.png --miniaturas 1 16 29 --saida livros_kdp/natal_ursos/kdp`
