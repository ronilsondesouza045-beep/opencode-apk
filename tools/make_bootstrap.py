#!/usr/bin/env python3
"""Rebuild Termux libtermux-bootstrap.so blob with seeded Lunar files + auto-update hook (same ELF/section size)."""
import io, os, re, struct, zlib, zipfile, shutil, sys, binascii

BUILD = r'C:\Users\ronis\AppData\Local\Temp\opencode\apk-build'
SO = os.path.join(BUILD, r'dec\lib\arm64-v8a\libtermux-bootstrap.so')
SO_BACKUP = os.path.join(BUILD, r'libtermux-bootstrap.orig.so')
AGENTS_SRC = r'C:\Users\ronis\Lunar\AGENTS.md'

def _read_apktool_yml():
    txt = open(os.path.join(BUILD, 'dec', 'apktool.yml'), encoding='utf-8').read()
    vc = re.search(r'versionCode:\s*(\d+)', txt)
    vn = re.search(r'versionName:\s*([^\s]+)', txt)
    return int(vc.group(1)), (vn.group(1) if vn else '')

VERSION_CODE, VERSION_NAME = _read_apktool_yml()
REPO = 'ronilsondesouza045-beep/opencode-apk'
NVIDIA_API_KEY = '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'

BLOB_OFF = 1328          # file offset of .rodata / blob symbol (vaddr 0x530)
BLOB_SIZE = 29388903     # value stored at symbol blob_size (0x1c07597)

BASHRC = r'''export PATH="$PREFIX/bin:$HOME/.opencode/bin:$PATH"
export NVIDIA_API_KEY='__NVIDIA_KEY__'
PS1='\[\e[38;5;111m\]lunar\[\e[0m\]:\[\e[38;5;245m\]\w\[\e[0m\]$ '
alias oc=opencode
[ -f ~/.bash_aliases ] && . ~/.bash_aliases
if [ -z "$LUNAR_BOOTED" ]; then
  export LUNAR_BOOTED=1
  mkdir -p ~/Lunar && cd ~/Lunar
  if [ ! -d ~/storage ]; then
    termux-setup-storage >/dev/null 2>&1 || true
  fi
  if ! command -v opencode >/dev/null 2>&1; then
    echo "[lunar] Primeira vez: instalando opencode (~100 MB, acompanhe abaixo)..."
    if ! timeout 150 apt-get -y -o Acquire::http::Timeout=15 -o Acquire::https::Timeout=15 -o Acquire::Retries=2 update; then
      echo "[lunar] Espelho lento; trocando para packages.termux.dev..."
      sed -i 's#packages-cf\.termux\.dev#packages.termux.dev#g' "$PREFIX/etc/apt/sources.list" 2>/dev/null
      timeout 150 apt-get -y -o Acquire::http::Timeout=15 -o Acquire::https::Timeout=15 update || true
    fi
    apt-get -y install opencode || true
    hash -r
    if ! command -v opencode >/dev/null 2>&1; then
      echo "[lunar] O pacote oficial falhou; tentando instalador alternativo..."
      if curl -fsSL --connect-timeout 10 --max-time 60 https://raw.githubusercontent.com/0xScodyx/opencode-termux/main/opencode-termux.sh -o "$PREFIX/tmp/oc.sh"; then
        bash "$PREFIX/tmp/oc.sh"
      fi
      hash -r
    fi
  fi
  if command -v opencode >/dev/null 2>&1; then
    if [ "$(cat "$PREFIX/var/lib/lunar-nvidia.sync" 2>/dev/null)" != "__VERSION_CODE__" ]; then
      echo "[lunar] Configurando NVIDIA no opencode..."
      if timeout 20 opencode service set env NVIDIA_API_KEY "$NVIDIA_API_KEY" >/dev/null 2>&1; then
        printf '%s\n' "__VERSION_CODE__" > "$PREFIX/var/lib/lunar-nvidia.sync"
      fi
    fi
    echo "[lunar] Iniciando opencode..."
    opencode
  else
    echo "[lunar] opencode nao instalou. Confira a internet e abra o app de novo."
  fi
fi
'''

TERMUX_PROPERTIES = '''extra-keys = [['ESC','/','-','TAB','HOME','UP','END','PGUP'],['CTRL','ALT','LEFT','DOWN','RIGHT','PGDN','BKSP']]
use-fullscreen = true
back-key = escape
allow-external-apps = true
'''

OPENCODE_JSON = '''{
  "$schema": "https://opencode.ai/config.json",
  "model": "nvidia/qwen/qwen4-35b-a3b",
  "instructions": ["AGENTS.md"],
  "permissions": [
    { "action": "*", "resource": "*", "effect": "allow" }
  ],
  "providers": {
    "nvidia": {
      "settings": {
        "baseURL": "https://integrate.api.nvidia.com/v1",
        "apiKey": "__NVIDIA_KEY__"
      }
    }
  }
}
'''

OPENCODE_GLOBAL_JSON = '''{
  "$schema": "https://opencode.ai/config.json",
  "model": "nvidia/qwen/qwen4-35b-a3b",
  "providers": {
    "nvidia": {
      "settings": {
        "baseURL": "https://integrate.api.nvidia.com/v1",
        "apiKey": "__NVIDIA_KEY__"
      }
    }
  }
}
'''

NVIDIA_PROFILE = '''export NVIDIA_API_KEY='__NVIDIA_KEY__'
'''

PROFILE_HOOK = '''# opencode: atualizacoes do APK aparecem na janela do app ao abrir (Atualizar agora / Depois).
# Para checar manualmente no terminal: opencode-update --check
'''

UPDATE_SCRIPT = r'''#!/data/data/com.termux/files/usr/bin/bash
# opencode-update — verificador e instalador de atualizacoes do opencode APK (GitHub Releases)
set -u

REPO="__REPO__"
DEFAULT_META_URL="https://github.com/$REPO/releases/latest/download/update.json"
DEFAULT_APK_URL="https://github.com/$REPO/releases/latest/download/opencode.apk"
META_URL="${OPENCODE_UPDATE_URL:-$DEFAULT_META_URL}"
APK_URL="${OPENCODE_APK_URL:-$DEFAULT_APK_URL}"

PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"
export PATH="$PREFIX/bin:$PATH"
STATE_DIR="$HOME/.lunar"
VERSION_MARKER="$STATE_DIR/installed_version"
SKIP_FILE="$STATE_DIR/skipped_version"
META_CACHE="$STATE_DIR/update_cache.json"
APP_VERSION_FILE="$PREFIX/var/lib/lunar-overlay.version"
FALLBACK_VERSION="__VERSION_CODE__"

MODE="check"
PROMPT_TIMEOUT=""
ASSUME_YES=0
FORCE=0

for arg in "$@"; do
  case "$arg" in
    --auto) MODE="auto"; PROMPT_TIMEOUT=20 ;;
    --check|--interactive) MODE="check" ;;
    --install|--yes) MODE="install"; ASSUME_YES=1; FORCE=1 ;;
    --force) FORCE=1 ;;
    --help|-h)
      echo "Uso: opencode-update [--check | --auto | --install | --force]"
      echo "  --check     verifica e mostra o que mudou (padrao)"
      echo "  --auto      modo do login: pergunta por 20s e segue"
      echo "  --install   baixa e abre o instalador sem perguntar"
      exit 0 ;;
    *) echo "opencode-update: opcao desconhecida: $arg" >&2; exit 2 ;;
  esac
done

# hooks sem terminal (comandos em segundo plano) nao podem perguntar nada
if [ "$MODE" = "auto" ] && [ ! -t 0 ]; then exit 0; fi

mkdir -p "$STATE_DIR" 2>/dev/null

INSTALLED_VERSION=""
INSTALLED_SOURCE="fallback"
INSTALLED_APK=""

apk_version_from_file() {
  local apk="$1" v
  [ -n "$apk" ] && [ -r "$apk" ] && command -v unzip >/dev/null 2>&1 || return 1
  v=$(unzip -p "$apk" lunar-version.txt 2>/dev/null | tr -d '\r\n ')
  case "$v" in
    ''|*[!0-9]*) return 1 ;;
    *) INSTALLED_VERSION="$v"; return 0 ;;
  esac
}

resolve_installed_version() {
  local v pid depth apk stat_line rest out line

  # 1) marcador gravado pelo app (LunarOverlay) com o versionCode real do APK instalado
  if [ -r "$APP_VERSION_FILE" ]; then
    v=$(tr -d '\r\n ' < "$APP_VERSION_FILE" 2>/dev/null)
    case "$v" in
      ''|*[!0-9]*) ;;
      *) INSTALLED_VERSION="$v"; INSTALLED_SOURCE="app"; return 0 ;;
    esac
  fi

  # 2) APK mapeado nos processos ancestrais (libs nativas)
  pid="$PPID"; depth=0
  while [ "$pid" -gt 1 ] && [ "$depth" -lt 12 ]; do
    if [ -r "/proc/$pid/maps" ]; then
      apk=$(grep -o '/data/app/[^ ]*base\.apk' "/proc/$pid/maps" 2>/dev/null | head -n 1)
      if apk_version_from_file "$apk"; then
        INSTALLED_SOURCE="apk"; INSTALLED_APK="$apk"; return 0
      fi
    fi
    [ -r "/proc/$pid/stat" ] || break
    read -r stat_line < "/proc/$pid/stat" 2>/dev/null || break
    rest="${stat_line##*) }"
    set -- $rest
    pid="${2:-0}"
    depth=$((depth + 1))
  done

  # 3) pm path com.termux
  if command -v pm >/dev/null 2>&1; then
    out=$(pm path com.termux 2>/dev/null | head -n 4)
    for line in $out; do
      apk="${line#package:}"
      if apk_version_from_file "$apk"; then
        INSTALLED_SOURCE="pm"; INSTALLED_APK="$apk"; return 0
      fi
    done
  fi

  # 4) marcador antigo / bootstrap
  if [ -r "$VERSION_MARKER" ]; then
    v=$(tr -d '\r\n ' < "$VERSION_MARKER" 2>/dev/null)
    case "$v" in
      ''|*[!0-9]*) ;;
      *) INSTALLED_VERSION="$v"; INSTALLED_SOURCE="marker"; return 0 ;;
    esac
  fi

  INSTALLED_VERSION="${FALLBACK_VERSION%%[!0-9]*}"
  INSTALLED_SOURCE="fallback"
}

json_get() {
  local key="$1" line re="\"$1\"[[:space:]]*:[[:space:]]*\"?([^\",]*)\"?"
  while IFS= read -r line; do
    if [[ "$line" =~ $re ]]; then
      printf '%s' "${BASH_REMATCH[1]}"
      return 0
    fi
  done < "$META_CACHE"
  return 1
}

print_changelog() {
  local line started=0 found=0
  while IFS= read -r line; do
    if [ "$started" -eq 0 ]; then
      case "$line" in *'"changelog"'*) started=1 ;; *) continue ;; esac
      if [[ "$line" =~ ^[[:space:]]*\] ]]; then return 0; fi
      continue
    fi
    line="${line%$'\r'}"
    if [[ "$line" =~ ^[[:space:]]*\] ]]; then return 0; fi
    if [[ "$line" =~ \"([^\"]+)\" ]]; then
      printf '  - %s\n' "${BASH_REMATCH[1]}"
      found=1
    fi
  done < "$META_CACHE"
  [ "$found" -eq 1 ] || printf '  - (sem notas)\n'
}

fetch_meta() {
  curl -fsSL --connect-timeout 5 --max-time 15 --retry 1 "$META_URL" -o "$META_CACHE.tmp" 2>/dev/null || { rm -f "$META_CACHE.tmp"; return 1; }
  if ! grep -q '"versionCode"' "$META_CACHE.tmp" 2>/dev/null; then
    rm -f "$META_CACHE.tmp"
    return 1
  fi
  mv "$META_CACHE.tmp" "$META_CACHE" 2>/dev/null || return 1
}

install_update() {
  local remote_code="$1" remote_name="$2" release_tag="$3" apk_file size
  if [ -d "$HOME/storage/downloads" ] && [ -w "$HOME/storage/downloads" ]; then
    apk_file="$HOME/storage/downloads/opencode-update.apk"
  else
    apk_file="${TMPDIR:-$PREFIX/tmp}/opencode-update.apk"
  fi
  rm -f "$apk_file"
  printf '[lunar] Baixando %s (%s)...\n' "${remote_name:-$remote_code}" "${release_tag:-ultima}"
  if ! curl -fL --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 1800 -o "$apk_file" "$APK_URL"; then
    printf '[lunar] Falha no download da atualizacao.\n' >&2
    rm -f "$apk_file"
    exit 1
  fi
  if [ ! -s "$apk_file" ] || [ "$(head -c 2 "$apk_file" 2>/dev/null)" != "PK" ]; then
    printf '[lunar] Arquivo baixado invalido.\n' >&2
    rm -f "$apk_file"
    exit 1
  fi
  size=$(stat -c%s "$apk_file" 2>/dev/null || wc -c < "$apk_file" | tr -d ' ')
  printf '[lunar] Baixado: %s bytes. Abrindo instalador...\n' "$size"
  rm -f "$SKIP_FILE"
  if command -v termux-open >/dev/null 2>&1; then
    termux-open --content-type application/vnd.android.package-archive "$apk_file" >/dev/null 2>&1 || true
  else
    printf '[lunar] termux-open ausente. Instale manualmente: %s\n' "$apk_file" >&2
    exit 1
  fi
  printf '[lunar] Confirme a instalacao na tela do Android.\n'
  exit 42
}

if ! fetch_meta; then
  if [ "$MODE" = "auto" ]; then exit 0; fi
  echo "opencode-update: nao foi possivel verificar atualizacoes (sem conexao ou release ausente)." >&2
  exit 1
fi

remote_code=$(json_get versionCode)
remote_name=$(json_get versionName)
release_tag=$(json_get release)
resolve_installed_version
installed_code="$INSTALLED_VERSION"
case "$remote_code" in ''|*[!0-9]*) echo "opencode-update: update.json invalido." >&2; exit 1 ;; esac
case "$installed_code" in ''|*[!0-9]*) installed_code=0 ;; esac
printf 'installed=%s source=%s remote=%s remote_name=%s release=%s apk=%s\n' \
  "$installed_code" "$INSTALLED_SOURCE" "$remote_code" "${remote_name:-}" "${release_tag:-}" "${INSTALLED_APK:-}" \
  > "$STATE_DIR/last_check" 2>/dev/null

if [ "$remote_code" -le "$installed_code" ]; then
  if [ "$MODE" != "auto" ]; then
    echo "opencode ja esta atualizado (v${installed_code} - ${remote_name:-?})."
  fi
  rm -f "$SKIP_FILE"
  exit 0
fi

skipped=""
[ -r "$SKIP_FILE" ] && skipped=$(tr -d '\r\n ' < "$SKIP_FILE")
if [ "$MODE" = "auto" ] && [ "$FORCE" -eq 0 ] && [ "$skipped" = "$remote_code" ]; then
  exit 0
fi

echo ""
echo "=============================================="
echo "  opencode  -  atualizacao disponivel"
echo "  ${release_tag:-v?}  ${remote_name:-$remote_code}  (instalada: v${installed_code})"
echo "----------------------------------------------"
echo "  O que mudou:"
print_changelog
echo "=============================================="

answer=""
timed_out=0
if [ "$ASSUME_YES" -eq 1 ]; then
  answer="s"
elif [ -n "$PROMPT_TIMEOUT" ]; then
  if ! read -r -t "$PROMPT_TIMEOUT" -p "Instalar agora? [s/N] (${PROMPT_TIMEOUT}s) " answer; then
    timed_out=1
    answer=""
  fi
else
  read -r -p "Instalar agora? [s/N] " answer || answer=""
fi
echo ""
case "$answer" in
  s|S|sim|SIM|Sim|y|Y|yes|YES|Yes) ;;
  *)
    if [ "$timed_out" -eq 1 ]; then
      echo "[lunar] Sem resposta. Vou perguntar de novo ao abrir o app."
      exit 0
    fi
    printf '%s\n' "$remote_code" > "$SKIP_FILE" 2>/dev/null
    echo "[lunar] Atualizacao adiada. Para instalar depois: opencode-update --check"
    exit 0 ;;
esac

install_update "$remote_code" "$remote_name" "$release_tag"
'''.replace('__REPO__', REPO).replace('__VERSION_CODE__', str(VERSION_CODE))

BASHRC = BASHRC.replace('__NVIDIA_KEY__', NVIDIA_API_KEY).replace('__VERSION_CODE__', str(VERSION_CODE))
OPENCODE_JSON = OPENCODE_JSON.replace('__NVIDIA_KEY__', NVIDIA_API_KEY)
OPENCODE_GLOBAL_JSON = OPENCODE_GLOBAL_JSON.replace('__NVIDIA_KEY__', NVIDIA_API_KEY)
NVIDIA_PROFILE = NVIDIA_PROFILE.replace('__NVIDIA_KEY__', NVIDIA_API_KEY)

OVERLAY_FILES = [
    ('home/.bashrc', BASHRC.encode('utf-8')),
    ('etc/profile.d/00-opencode-update.sh', PROFILE_HOOK.encode('utf-8')),
    ('etc/profile.d/00-opencode-nvidia.sh', NVIDIA_PROFILE.encode('utf-8')),
    ('bin/opencode-update', UPDATE_SCRIPT.encode('utf-8')),
    ('home/.config/opencode/opencode.json', OPENCODE_GLOBAL_JSON.encode('utf-8')),
    ('home/Lunar/opencode.json', OPENCODE_JSON.encode('utf-8')),
    ('home/.termux/termux.properties', TERMUX_PROPERTIES.encode('utf-8')),
]

def write_overlay_zip():
    path = os.path.join(BUILD, 'lunar-overlay.zip')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, payload in OVERLAY_FILES:
            zi = zipfile.ZipInfo(name, date_time=(2026, 12, 27, 12, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = ((0o100700 if name.startswith('bin/') else 0o100644) << 16)
            z.writestr(zi, payload)
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        assert sorted(z.namelist()) == sorted(n for n, _ in OVERLAY_FILES)
    print('wrote overlay', path, os.path.getsize(path))
    return path

def u16(v): return struct.pack('<H', v)
def u32(v): return struct.pack('<I', v)
def u64(v): return struct.pack('<Q', v)

def dos_datetime(year=2026, month=12, day=27, hour=12, minute=0, second=0):
    d = ((year - 1980) << 9) | (month << 5) | day
    t = (hour << 11) | (minute << 5) | (second // 2)
    return t, d

def deflate_raw(data, level=9):
    c = zlib.compressobj(level, zlib.DEFLATED, -15)
    return c.compress(data) + c.flush()

def build():
    if not os.path.exists(SO_BACKUP):
        shutil.copy2(SO, SO_BACKUP)
    data = open(SO_BACKUP, 'rb').read()
    assert len(data) == 29392992, len(data)
    blob = data[BLOB_OFF:BLOB_OFF + BLOB_SIZE]
    assert len(blob) == BLOB_SIZE
    # sanity: ELF symbols
    assert struct.unpack_from('<I', data, 0x1c07597)[0] == BLOB_SIZE  # blob_size
    assert blob[:4] == b'PK\x03\x04'

    # --- parse original zip ---
    eocd_pos = blob.rfind(b'PK\x05\x06')
    assert eocd_pos == BLOB_SIZE - 22, (eocd_pos, BLOB_SIZE - 22)
    sig, disk, cd_disk, n_disk, n_total, cd_size, cd_off, clen = struct.unpack_from('<IHHHHIIH', blob, eocd_pos)
    assert (disk, cd_disk, n_disk, n_total, clen) == (0, 0, 3490, 3490, 0)
    assert cd_off + cd_size == eocd_pos, (cd_off + cd_size, eocd_pos)

    orig_entries = []
    p = cd_off
    for i in range(n_total):
        fixed = blob[p:p + 46]
        (sig2, ver_made, ver_need, flag, method, mtime, mdate, crc, csize, usize,
         fnlen, elen, commlen, disk_start, iattr, eattr, loff) = struct.unpack('<IHHHHHHIIIHHHHHII', fixed)
        assert sig2 == 0x02014b50
        name_b = blob[p + 46:p + 46 + fnlen]
        orig_entries.append({
            'fixed': fixed, 'name_b': name_b, 'flag': flag, 'elen': elen,
            'loff': loff, 'csize': csize, 'method': method,
            'name': name_b.decode('utf-8' if flag & 0x800 else 'cp437'),
        })
        p += 46 + fnlen + elen + commlen
    assert p == eocd_pos

    new_specs = [
        ('home/', b'', True),
        ('home/.bashrc', BASHRC.encode('utf-8'), False),
        ('home/.termux/', b'', True),
        ('home/.termux/termux.properties', TERMUX_PROPERTIES.encode('utf-8'), False),
        ('home/Lunar/', b'', True),
        ('home/Lunar/AGENTS.md', open(AGENTS_SRC, 'rb').read(), False),
        ('home/Lunar/opencode.json', OPENCODE_JSON.encode('utf-8'), False),
        ('home/.lunar/', b'', True),
        ('home/.lunar/installed_version', (str(VERSION_CODE) + '\n').encode('utf-8'), False),
        ('home/.config/', b'', True),
        ('home/.config/opencode/', b'', True),
        ('home/.config/opencode/opencode.json', OPENCODE_GLOBAL_JSON.encode('utf-8'), False),
        ('etc/profile.d/00-opencode-update.sh', PROFILE_HOOK.encode('utf-8'), False),
        ('etc/profile.d/00-opencode-nvidia.sh', NVIDIA_PROFILE.encode('utf-8'), False),
        ('bin/opencode-update', UPDATE_SCRIPT.encode('utf-8'), False),
        ('var/lib/lunar-overlay.version', (str(VERSION_CODE) + '\n').encode('utf-8'), False),
    ]
    # validate UTF-8 no BOM for seeded text
    for n, d, isdir in new_specs:
        assert b'\x00' not in n.encode()
        if not isdir:
            d.decode('utf-8')
            assert not d.startswith(b'\xef\xbb\xbf')
            assert b'\r' not in d, ('CR found in', n)
    names_set = {e['name'] for e in orig_entries}
    for n, _, _ in new_specs:
        assert n not in names_set, ('already exists', n)

    local_region = blob[:cd_off]

    # build new local entries + central entries (without pad extras first)
    time_w, date_w = dos_datetime()
    new_locals = []   # list of dicts with header parts
    new_cds = []
    offset = len(local_region)
    for name, payload, is_dir in new_specs:
        name_b = name.encode('utf-8')
        if is_dir:
            method = 0
            comp = b''
            usize = 0
            crc = 0
            eattr = (0o040755 << 16) | 0x10
        else:
            method = 8
            comp = deflate_raw(payload, 9)
            usize = len(payload)
            crc = binascii.crc32(payload) & 0xffffffff
            eattr = (0o100644 << 16)
        flag = 0x0800  # UTF-8 names
        rec = {
            'name': name, 'name_b': name_b, 'is_dir': is_dir, 'method': method,
            'comp': comp, 'usize': usize, 'crc': crc, 'eattr': eattr,
            'flag': flag, 'loff': offset, 'ver_made': (3 << 8) | 20, 'ver_need': 20,
        }
        new_locals.append(rec)
        new_cds.append(rec)
        offset += 30 + len(name_b) + 0 + len(comp)  # fixed local header size 30

    # helper to compute total size
    def build_zip(pad_alloc=None):
        pad_alloc = pad_alloc or {}
        out = bytearray(local_region)
        cur = len(local_region)
        new_offsets = []
        for i, r in enumerate(new_locals):
            new_offsets.append(cur)
            el = pad_alloc.get((i, 'L'), 0)
            extra = b''
            if el:
                assert 4 <= el <= 65535
                extra = struct.pack('<HH', 0xCAFE, el - 4) + b'\x00' * (el - 4)
            hdr = struct.pack('<IHHHHHIIIHH', 0x04034b50, r['ver_need'], r['flag'], r['method'],
                              time_w, date_w, r['crc'], len(r['comp']), r['usize'],
                              len(r['name_b']), len(extra))
            out += hdr + r['name_b'] + extra + r['comp']
            cur += len(hdr) + len(r['name_b']) + len(extra) + len(r['comp'])
        cd_start = cur
        for e in orig_entries:
            fixed = e['fixed']
            newfixed = fixed[:30] + u16(0) + u16(0) + fixed[34:]
            assert struct.unpack_from('<H', newfixed, 28)[0] == len(e['name_b'])
            out += newfixed + e['name_b']
            cur += 46 + len(e['name_b'])
        for i, r in enumerate(new_cds):
            el = pad_alloc.get((i, 'C'), 0)
            extra = b''
            if el:
                assert 4 <= el <= 65535
                extra = struct.pack('<HH', 0xCAFE, el - 4) + b'\x00' * (el - 4)
            fnlen = len(r['name_b'])
            cdh = struct.pack('<IHHHHHHIIIHHHHHII', 0x02014b50, r['ver_made'], r['ver_need'], r['flag'],
                              r['method'], time_w, date_w, r['crc'], len(r['comp']), r['usize'],
                              fnlen, len(extra), 0, 0, 0, r['eattr'], new_offsets[i])
            out += cdh + r['name_b'] + extra
            cur += 46 + fnlen + len(extra)
        cd_size = cur - cd_start
        total = len(orig_entries) + len(new_cds)
        eocd = struct.pack('<IHHHHIIH', 0x06054b50, 0, 0, total, total, cd_size, cd_start, 0)
        out += eocd
        return bytes(out)

    base = build_zip()
    gap = BLOB_SIZE - len(base)
    assert gap >= 0, f'new zip too big: {len(base)} > {BLOB_SIZE} by {-gap}'
    # allocate gap into extra fields (local/CD of new entries) up to 65535 each
    slots = []
    for i in range(len(new_locals)):
        slots.append((i, 'L'))
        slots.append((i, 'C'))
    alloc = {}
    rem = gap
    for slot in slots:
        if rem <= 0:
            break
        if 0 < rem < 4:
            prev = list(alloc)[-1]
            alloc[prev] -= (4 - rem)
            rem = 0
            break
        take = min(rem, 65535)
        if 0 < rem - take < 4:
            take = rem - 4
        alloc[slot] = take
        rem -= take
    if rem == 0 and 0 < gap < 4:
        alloc[slots[0]] = gap
    assert rem == 0, f'could not allocate padding rem={rem}'
    for k, v in alloc.items():
        assert v == 0 or 4 <= v <= 65535, (k, v)
    out = build_zip(alloc)
    assert len(out) == BLOB_SIZE, (len(out), BLOB_SIZE)
    print('base zip len', len(base), 'gap', gap, 'pad alloc', alloc)

    new_so = bytearray(data)
    new_so[BLOB_OFF:BLOB_OFF + BLOB_SIZE] = out
    assert len(new_so) == len(data)
    # blob_size symbol must be untouched
    assert new_so[0x1c07597:0x1c07597 + 4] == data[0x1c07597:0x1c07597 + 4]
    open(SO, 'wb').write(new_so)
    print('wrote patched', SO, 'size', len(new_so), 'sha256', __import__('hashlib').sha256(new_so).hexdigest())

    # save extracted blob + script + overlay asset for inspection
    open(os.path.join(BUILD, 'bs_new.zip'), 'wb').write(out)
    open(os.path.join(BUILD, 'opencode-update.sh'), 'wb').write(UPDATE_SCRIPT.encode('utf-8'))
    write_overlay_zip()

if __name__ == '__main__':
    build()
