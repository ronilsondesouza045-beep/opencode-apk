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

## Atualização automática

Ao abrir uma sessão, o hook `etc/profile.d/00-opencode-update.sh` roda `opencode-update --auto`:

- Consulta `releases/latest/download/update.json`.
- Se houver versão nova, mostra o que mudou (changelog) e pergunta se quer instalar.
- Baixa `opencode.apk` e abre o instalador do Android com um toque.
- Se a pessoa adiar, não insiste na mesma versão; quando sair outra, aparece de novo.
- Ao atualizar o APK por cima, o app reaplica automaticamente o bootstrap essencial no prefixo existente (`.bashrc`, hook e `opencode-update`) via `assets/lunar-overlay.zip`, sem apagar dados nem pacotes.

Para checar/instalar manualmente:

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
- `tools/` — scripts de build e release (Python + apktool + uber-apk-signer) e o helper `LunarOverlay.java` usado na atualização do bootstrap.
