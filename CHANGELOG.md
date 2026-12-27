# Changelog — opencode APK

## v1.0.4 — 2026-12-27

- Corrige as letras quebradas (acentuação) da janela de atualização
- Corrige a instalação da atualização pelo próprio app: allow-external-apps=true no termux.properties para o instalador do Android ler o APK baixado
- Overlay do bootstrap agora roda em toda abertura do app (onResume), não só quando não há sessão; garante .bashrc, configs e NVIDIA aplicados
- Config NVIDIA também no config do projeto ~/Lunar/opencode.json (além do global); modelos nvidia aparecem no /models sem precisar de /connect
- Versão instalada lida com getLongVersionCode e fallback interno no overlay; status de erro do overlay gravado em ~/.lunar/overlay.log
- Versão do app: 0.118.3-lunar.5 (versionCode 1007)

## v1.0.3 — 2026-12-27

- NVIDIA NIM integrado de graça: chave NVIDIA já vem embutida no app e configurada como provedor padrão
- Modelo padrão agora é nvidia/qwen/qwen4-35b-a3b (grátis); troque em /models para outros modelos NVIDIA disponíveis
- Abrindo /connect o NVIDIA já aparece conectado pela variável NVIDIA_API_KEY; não precisa colar chave
- Configuração global ~/.config/opencode/opencode.json criada com o provedor NVIDIA; .bashrc e profile exportam NVIDIA_API_KEY e configuram o ambiente do serviço opencode no primeiro login
- Versão do app: 0.118.3-lunar.4 (versionCode 1006)

## v1.0.2 — 2026-12-27

- Nova janela de atualização ao abrir o app: quando há versão nova, mostra na frente o que foi corrigido com os botões Atualizar agora e Depois
- Atualizar agora baixa o APK com barra de progresso no próprio app e abre o instalador do Android, atualizando por cima sem perder ~/Lunar e pacotes
- Depois de instalar um APK novo (mesmo manualmente), a próxima abertura mostra a janela opencode atualizado com o changelog daquela versão
- Removido o aviso automático escondido no login do terminal; opencode-update continua disponível para checagem manual
- Versão do app: 0.118.3-lunar.3 (versionCode 1005)

## v1.0.1 — 2026-12-27

- Corrige o app preso na mensagem de instalação do opencode: agora mostra o progresso do download/instalação (~100 MB), com timeouts e troca automática de espelho quando lento
- Se o pacote oficial falhar, tenta automaticamente o instalador alternativo do opencode
- Atualização do APK por cima agora reaplica o bootstrap essencial (.bashrc, hook de login e opencode-update) sem apagar dados nem pacotes
- opencode-update passa a detectar a versão instalada pelo próprio APK (pm path) e mostra o changelog antes de baixar a nova versão
- Leia o README: não desinstale o app antigo — instale por cima para manter ~/Lunar e os pacotes

## v1.0.0 — 2026-12-27

- Ícone do app trocado para o avatar `opencode-avatar-dark-1024` (ícone adaptativo + ícones legados em todas as densidades).
- Atualização automática: ao abrir o app, consulta o GitHub Releases, mostra o que mudou e instala a nova versão com um toque.
- Comando `opencode-update` (`--check`, `--auto`, `--install`) para atualizar manualmente.
- Versão do app: `0.118.3-lunar.1` (versionCode `1003`).
