# Gerador local de imagens (SDXL + Lightning), sem API

Data: 17/12/2026. Pedido do dono: "usar gerador opensource para nunca precisar de api".

## Por que

O Pollinations gratuito limita a um pedido a cada 45 s, devolve imagens pequenas (768 px) e põe o logo
"pollinations.ai" no canto de cada página. O livro de teste de hoje (TESTE_HEROIS) saiu com linhas finas e
falhadas e com o logo, o que não serve para vender na Amazon. O computador da loja tem uma placa NVIDIA de 8 GB
ou mais, o que basta para gerar as imagens nele mesmo, sem chave, sem espera, sem limite e sem logo.

## Decisões do dono

- Gerador: **Stable Diffusion XL base 1.0 + SDXL-Lightning** (ByteDance), rodando dentro do próprio programa.
- **Só local** na interface: o Pollinations sai da interface. O código dos outros geradores continua no CLI.
- O modelo fica **dentro da pasta do projeto** (fora do git). Há espaço em disco.

## Objetivos

1. Gerar as páginas no computador, sem internet depois da instalação: `--backend local` no CLI, que passa a ser o
   padrão, e é o único gerador que a interface usa.
2. Um passo de instalação de dois cliques, `instalar-gerador-local.bat`: instala o PyTorch para placa NVIDIA e as
   bibliotecas (`diffusers`, `transformers`, `accelerate`, `safetensors`) no `venv` e baixa os modelos para
   `modelos/`.
3. Uma checagem, `--check-local`, que diz se a placa foi vista, quanta memória ela tem e se os modelos estão
   baixados. A aba Status da interface mostra o mesmo.
4. Mensagens claras na interface quando algo falta: sem placa NVIDIA, modelos não baixados ou memória insuficiente.

## Fora do escopo

- Gerar pelo processador (CPU): seria de 2 a 5 minutos por página.
- Treinar modelo próprio ou usar LoRA de estilo de terceiros.
- Mudar a conversão em arte de linha e o PDF, que continuam como estão.

## O que não pode acontecer

- Usar modelo ou acelerador com licença que proíba vender: o SDXL base 1.0 é CreativeML Open RAIL++-M e o
  SDXL-Lightning é openrail++, e os dois permitem uso comercial. O SDXL-Turbo, por exemplo, não serve.
- Um erro numa página derrubar o livro inteiro. Continua como hoje: a página falha, é registrada e o livro segue.
- Os modelos (cerca de 7 GB) irem para o git ou para o GitHub.

## Como funciona

- **Novo módulo `gerador_local.py`:** carrega o pipeline uma vez por execução, em fp16 na placa. Usa o UNet do
  SDXL-Lightning de 8 passos, com o agendador `EulerDiscreteScheduler(timestep_spacing="trailing")`, guidance 0 e
  imagem retrato de **896 × 1152** (a proporção mais próxima de 8,5 × 11 que o SDXL faz bem). Depois vem a
  ampliação e a conversão de hoje.
  - Se faltar memória, tenta de novo com `enable_model_cpu_offload()`.
  - A semente é aleatória e fica gravada no `metadata.json`.
- **`HF_HOME`** aponta para `modelos/` dentro do projeto, e `modelos/` entra no `.gitignore`.
- **Interface:** o pedido de geração passa `--backend local`. A aba Status mostra "Gerador: no seu computador
  (SDXL + Lightning)", a placa e se os modelos estão prontos.
- **Testes:** com pytest, sem placa nem download. O pipeline é falso e cobre:
  - a escolha do backend;
  - o tamanho 896 × 1152;
  - a nova tentativa com offload quando falta memória;
  - as mensagens de "sem placa" e "modelos não baixados";
  - o `--backend local` como padrão do CLI e da interface.
- **Verificação de verdade:** no computador da loja, depois de rodar o instalador, gerar pela interface um livro de
  2 páginas e olhar as imagens.

## O que fica para quem constrói

- A versão exata do PyTorch e do índice CUDA (cu124 ou cu126), conforme o que o `pip` aceitar no Python 3.12 do
  Windows.
- Os padrões de arquivo do download (só fp16 e só o necessário, para baixar menos).
