# ZONA MORTA

RPG de sobrevivência zumbi com loot, jogado no navegador. Câmera de cima, inclinada, no estilo League of Legends. Feito com Three.js, sem etapa de build.

## Como rodar

```powershell
npm ci
npm start
```

Abra http://localhost:5173. O servidor entrega o Three.js instalado pelo npm. Para jogar sem acesso à internet depois da instalação, defina `$env:DEADZONE_LOCAL_FONTS="1"` no PowerShell antes de iniciar. Nesse caso, a interface usa fontes do sistema.
Na hospedagem estática, o navegador ainda precisa de acesso à CDN do Three.js.

## Modos de expedição

Em **Mapas**, escolha Arcade ou Simulador antes de explorar. Em grupo, o anfitrião define o modo. Os dois compartilham o personagem, os níveis e as zonas liberadas.

- **Arcade** combina ataques rápidos, finalizador giratório, esquiva e saltos. O Samurai usa Investida e Tempestade. São 6 × 6 quadras por zona e 7 × 7 na Base Militar.
- **Simulador** usa habilidades com preparação, alcance e recuperação. O Samurai usa Estocada e Abrir espaço. Use **Z** para se mover furtivamente e **Shift** para dar um passo curto sem invulnerabilidade. O mapa tem 8 × 8 quadras e 9 × 9 na Base Militar. Procure cinco locais e sobreviva até as 06h. Um dia completo dura dez minutos de simulação. A extração continua disponível antes do amanhecer.
- **3** consome uma ração e **4** bebe água. Você também pode usar os botões no painel. Caixas e caçambas dão comida, carros e armários dão água, e os demais recipientes dão ambos. Cada reserva comporta seis unidades e vale só para a expedição.
- Fome ou sede em 100 causam perda de vida. A mochila cheia acelera o cansaço. Com fadiga a partir de 90, pare para recuperar a esquiva. O descanso é mais rápido na base.
- Nos dois modos, o conteúdo depende do recipiente. Cada cinco saques rendem 18 XP extras. A velocidade de busca aumenta 10% por grau até o quarto grau, reiniciando na próxima expedição.

Nas casas exploráveis do Subúrbio, o telhado se oculta ao entrar. Móveis limitam a passagem e paredes impedem saques à distância. No Simulador, teste também as casas do Centro e use as paredes como proteção.

Em visão superior, prédios entre a câmera e o personagem ficam com 6% de opacidade. A visão em primeira pessoa mantém as estruturas opacas.

## Controle Xbox

Conecte via USB ou Bluetooth e pressione um botão com o jogo em foco. Use localhost ou HTTPS e um navegador com Gamepad API e mapeamento padrão. Para preencher nome ou identificação, use o teclado.

| Comando | Ação |
|---|---|
| Analógico esquerdo / direito | Mover / mirar ou olhar em primeira pessoa |
| RT / LT | Ataque normal / pesado |
| A / B | Pular / esquivar |
| X (segurar) | Saquear ou extrair |
| Y / RB | Trocar equipamento / recarregar |
| LB + A, B, X ou Y | Habilidades 1 a 4 |
| Direcional ↑ / ↓ | Bandagem / kit médico |
| Direcional ← / → | Comer / beber no Simulador |
| RS | Alternar câmera |
| LS | Furtividade no Simulador ou ajuda no Arcade |
| LB + LS | Mostrar ou esconder ajuda |
| View / Menu | Mochila / pausa |
| Menus | Direcional para navegar, A para confirmar, B para voltar |

No Simulador, infectados comuns investigam passos e barulhos de combate. Ande furtivamente para silenciar os passos. Depois de virar uma esquina, afaste-se em silêncio enquanto eles procuram no último ponto onde viram você. Gemidos e passos dão pistas da direção dos infectados. Quando uma horda se aproxima, ouça o gemido distante.

No Simulador, a visibilidade cai ao anoitecer e junto às fachadas. Uma lanterna automática acompanha a mira. Zumbis fora do campo de visão somem da tela e do minimapa. Agachar atrás de uma cobertura pode bloquear sua visão. O minimapa guarda o terreno, os ninhos e os locais de saque descobertos durante a expedição. A seta verde aponta para a base quando ela fica fora do minimapa.

O Simulador usa câmera diagonal com projeção paralela. Pressione **Z** ou clique no analógico esquerdo para andar furtivamente. Isso reduz a velocidade e o alcance de percepção dos zumbis comuns que ainda não entraram em perseguição. O Arcade conserva a câmera original.

## Ciclo de jogo

1. **Criar o personagem.** O visual é editável: pele, cabelo, barba, olhos, roupas, acessórios, porte físico e altura. A classe é **Atirador** ou **Samurai**.
2. **Acampamento (hub).** Aqui você escolhe o mapa, distribui pontos de atributo, cuida do arsenal (equipar e vender) e usa o mercado.
3. **Mundo livre.** Saqueie caixas, carros, armários, caçambas, caixas militares e cofres segurando **E**. Mate zumbis e destrua os **ninhos**.
4. Enquanto houver ninhos vivos, a **Colmeia Mãe** fica protegida por um escudo. O **Boss** do mapa a guarda.
5. Se a Colmeia Mãe for destruída e o Boss morrer, o mapa vira **ZONA LIMPA**: os spawns param e aparece o Tesouro da Colmeia.
6. **Extração.** Volte ao caminhão no acampamento e segure E. Se morrer, você **perde a mochila**, mas mantém XP, nível e a arma equipada.

## Controles

| Tecla | Ação |
|---|---|
| WASD | Mover |
| Shift | Dash (invulnerável por um instante) |
| Espaço | Pular |
| Botão do meio / Shift + botão direito | Mover até o ponto (pathfinding) |
| Mouse + botão esquerdo | Mirar / atacar |
| Q / F | Habilidades da classe |
| R | Recarregar |
| E (segurar) | Saquear / extrair |
| 1 / 2 | Bandagem / Kit médico |
| Tab ou I | Mochila + atributos |
| Y / C / scroll | Travar câmera / centralizar / zoom |
| M / H / Esc | Som / ajuda / pausa |

## Conteúdo

- **Classes**
  - Atirador: Granada e Rajada Tática. Armas: pistola, SMG, escopeta, fuzil e rifle de precisão (este perfura alvos).
  - Samurai: Investida e Tempestade de Lâminas, com roubo de vida e armadura. Armas: katana, wakizashi dupla, facão, nodachi e naginata.
- **Raridades:** Comum, Incomum, Raro, Épico e Lendário. As lâminas brilham conforme a raridade.
- **Zumbis:** Andarilho, Corredor, Brutamontes, Cuspidor (ataque à distância), Inchado (explode) e Soldado Blindado (tem armadura).
- **Ranks:** Normal, Elite, Mini-Boss (um guardião por ninho) e Boss. As habilidades dos chefes mostram um aviso no chão antes: pancada em área, investida, invocar horda e rajada de ácido.
- **4 mapas procedurais**, cada um diferente a cada partida:
  - Centro Devastado
  - Subúrbio em Chamas
  - Porto Abandonado
  - Base Militar Caída
- **Atributos RPG:** Força, Agilidade, Vitalidade, Precisão e Sorte, com 3 pontos por nível.
- **Personagem portátil:** Personagem → Exportar gera um código `ZM1:...`, e Menu → Importar carrega esse código em outro navegador.

## Estrutura

```
index.html          entrada + importmap do Three.js
css/style.css       interface
js/data.js          BALANCEAMENTO: classes, armas, zumbis, mapas, loot, mercado
js/rpg.js           perfis (localStorage), XP, atributos, itens, loot
js/character.js     esqueleto, armas e modelos simples (jogador, zumbis)
js/humans.js        corpos modelados no Blender sobre esse esqueleto
js/scenery.js       objetos, fachadas e texturas do cenário feitos no Blender
js/world.js         gerador de mapas, colisão, grade de navegação (flow field)
js/zombies.js       IA dos zumbis e habilidades de chefes
js/player.js        movimento, combate e skills
js/game.js          loop da partida, câmera, projéteis, ninhos, spawns, extração
js/ui.js            HUD, minimapa, mochila, atributos
js/hub.js           acampamento   ·   js/menu.js  menu   ·   js/creator.js  editor
js/effects.js       partículas e avisos   ·   js/audio.js  sons sintetizados
```

## Modelos feitos no Blender

Sobreviventes, infectados e cenário são esculpidos por scripts em [tools/blender](tools/blender) e exportados para `models/` e `textures/`.
O jogo só lê os arquivos prontos; o Blender (5.x) é necessário apenas para mudar os modelos:

```
blender -b -P tools/blender/survivor.py -- body_m          (também: body_f, heads, hair, gear)
blender -b -P tools/blender/zombies.py  -- corredor        (também: andarilho_m, andarilho_f, brutamontes, cuspidor, explosivo, blindado)
blender -b -P tools/blender/props.py    -- all             objetos do cenário (~4 min)
blender -b -P tools/blender/ninho.py    -- all             ninho e pilares da colmeia
blender -b -P tools/blender/surfaces.py -- tijolo          (também: concreto, galpao, tramas)
```

Um segundo argumento com uma pasta gera prévias em JPG. O nome do material no Blender é a camada que o jogo tinge
(pele, roupa, pintura do carro…). Se um arquivo faltar, o jogo volta às formas simples geradas por código.
Personagens com skin PNG personalizada continuam no corpo em blocos, porque a skin segue o layout do Minecraft.

## Modelos 3D do Meshy (opcional)

Os zumbis e bosses também podem usar modelos `.glb` rigados e animados do Meshy:

1. Gere o modelo no Meshy (texto→3D), aplique rig e animações (idle, walk, run, attack, death) e exporte em **GLB**.
2. Coloque o arquivo em `models/` e registre em [models/manifest.json](models/manifest.json), por exemplo:
   ```json
   "zombie_andarilho": { "file": "andarilho.glb", "height": 1.8,
     "anims": { "idle": "Idle", "walk": "Walking", "run": "Running", "attack": "Attack", "death": "Dying" } }
   ```
   As chaves seguem o formato `zombie_<tipo>` ou `boss_<tipo>`.
3. Recarregue a página. Os tipos sem modelo continuam com o modelo procedural.

## Próximas etapas sugeridas

1. **Multiplayer / mundos de outros jogadores.** Servidor Node.js com WebSocket (por exemplo, Colyseus) e contas. O servidor passa a ser a autoridade sobre o personagem. Hoje o save fica no navegador e pode ser editado.
2. Modelos 3D reais (glTF) e animações no lugar dos blocos low-poly.
3. Áreas internas de prédios e clima.
4. Mais itens: armaduras, mods de arma, munição limitada, crafting no acampamento.
5. Árvore de talentos por classe e mais habilidades.

## Licença

Copyright (c) 2026 jeslxdev. Todos os direitos reservados. Veja [LICENSE](LICENSE): o código pode ser visualizado para estudo pessoal, mas cópia, modificação, distribuição, hospedagem ou uso comercial exigem autorização prévia e por escrito do autor. Componentes de terceiros (three.js, fontes, pacotes npm) seguem suas próprias licenças.

## Peças de cenário no Blender

A oficina e a cena animada Ponto de controle estão em `Deadzone.blend`. Para reconstruir as malhas em `js/salvageData.js`, rode `blender -b --factory-startup --python-exit-code 1 -P art/deadzone.py` na raiz do projeto com Blender 4.3. O servidor usa as malhas já exportadas. Os veículos queimados, as barreiras e as bombas usam as mesmas dimensões de colisão da geração original. Os veículos de saque mantêm o modelo interativo.
