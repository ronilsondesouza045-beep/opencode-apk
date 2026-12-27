# opencode APK

![opencode](assets/opencode-avatar-dark-1024.png)

APK do **opencode** para Android: Termux remontado (`com.termux`) com bootstrap Lunar, ícone próprio e atualização automática pelo GitHub.

## Baixar

- **APK (última versão):** https://github.com/ronilsondesouza045-beep/opencode-apk/releases/latest/download/opencode.apk
- **Metadados de atualização:** https://github.com/ronilsondesouza045-beep/opencode-apk/releases/latest/download/update.json

## Instalar

1. Se já tem o opencode/Termux (`com.termux`) instalado, instale o `opencode.apk` **por cima** — a assinatura é a mesma, então dados, `~/Lunar` e pacotes são mantidos. Não precisa desinstalar.
2. Se é a primeira vez, instale o `opencode.apk` normalmente.
3. Abra o app: o bootstrap extrai e inicia o `opencode` em `~/Lunar`. Na primeira vez ele instala o pacote `opencode` (~100 MB) mostrando o progresso no terminal.
4. Rode `/connect` na primeira vez.

## Correções v1.0.4

- Acentuação da janela de atualização corrigida.
- Instalação pelo botão **Atualizar agora** corrigida: `allow-external-apps = true` no `termux.properties` libera o instalador do Android a ler o APK baixado.
- Overlay do bootstrap roda em toda abertura do app (não depende de sessão vazia).
- Config NVIDIA também no `~/Lunar/opencode.json`; `/models` lista os modelos `nvidia/...` mesmo sem `/connect`.

## NVIDIA grátis já configurado

- A chave `NVIDIA_API_KEY` vai embutida no app (`.bashrc`, `/etc/profile.d/00-opencode-nvidia.sh` e config global `~/.config/opencode/opencode.json`).
- O provedor `nvidia` e a chave ficam configurados automaticamente; o modelo padrão é `nvidia/qwen/qwen4-35b-a3b`.
- No `/connect`, o NVIDIA já aparece conectado pelo ambiente (`NVIDIA_API_KEY`), sem precisar colar chave.
- Para usar outro modelo NVIDIA: `/models` e escolha outro da lista (Kimi, Nemotron, MiniMax, GLM etc.).
- No primeiro login após a atualização, o `.bashrc` roda uma vez `opencode service set env NVIDIA_API_KEY ...` para o servidor em segundo plano do opencode já nascer com a chave.

## Atualização automática

Sempre que o app abre, a janela de atualização (`LunarUpdateUI`, exibida por cima do terminal/opencode) consulta `releases/latest/download/update.json`:

- Se houver versão nova, mostra na frente a versão instalada, a nova e o changelog (o que foi corrigido), com os botões **Atualizar agora** e **Depois**.
- **Atualizar agora** baixa o `opencode.apk` com barra de progresso dentro do app e abre o instalador do Android; a instalação é por cima, mantendo `~/Lunar` e os pacotes.
- **Depois** fecha o aviso nesta sessão; ao abrir o app de novo ele aparece outra vez.
- Depois de instalar um APK novo (mesmo manualmente pelo GitHub), na próxima abertura aparece a janela **opencode atualizado** com o que mudou naquela versão.
- Ao atualizar o APK por cima, o app reaplica automaticamente o bootstrap essencial no prefixo existente (`.bashrc`, hooks, configs NVIDIA, `termux.properties` com `allow-external-apps = true` e `opencode-update`) via `assets/lunar-overlay.zip`, sem apagar dados nem pacotes. O overlay roda a cada abertura do app e só reaplica quando o `versionCode` muda.

Para checar/instalar manualmente pelo terminal:

```sh
opencode-update --check
opencode-update --install
```

## Como uma nova versão é publicada

1. Editar `versionCode`/`versionName` em `dec/apktool.yml` (o `versionCode` precisa ser maior que o anterior).
2. Editar o changelog em `update.json`.
3. Rodar `tools/build_apk.ps1` (ícones + bootstrap + apktool + assinatura).
4. `tools/release.ps1` roda o build, cria a release no GitHub e sobe `opencode.apk` + `update.json`.

Enquanto a assinatura do APK for a mesma, quem já tem instalado recebe a atualização por cima, sem perder os dados do Termux (`~/Lunar`, pacotes, `opencode`).

## Estrutura

- `update.json` — versão atual, nome e changelog consumidos pelo updater.
- `CHANGELOG.md` — histórico de versões.
- `tools/` — scripts de build e release (Python + apktool + uber-apk-signer) e os helpers `LunarOverlay.java` (bootstrap em atualizações) e `LunarUpdateUI.java` (janela de atualização).
