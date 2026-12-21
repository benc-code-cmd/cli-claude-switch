#!/bin/sh
# claude-switch installer: asks how many Claude accounts you have, their names and a colour for each,
# then installs the CLI, the zsh function and the floating button. Re-runnable.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
C="$HOME/.claude"; DEST="$C/switch"; LABEL="com.claude-switch.button"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
python3 -c "import venv" >/dev/null 2>&1 || { echo "python3 requis (xcode-select --install)"; exit 1; }
[ "$(uname)" = Darwin ] || { echo "macOS uniquement"; exit 1; }

# Dark, sober palette: name|hex
PALETTE="$(cat "$HERE/app/palette.txt")"

swatch() { # hex -> coloured block
  r=$((0x$(echo "$1" | cut -c1-2))); g=$((0x$(echo "$1" | cut -c3-4))); b=$((0x$(echo "$1" | cut -c5-6)))
  printf '\033[48;2;%d;%d;%dm      \033[0m' "$r" "$g" "$b"
}
ask() { printf '%s' "$1"; read -r ANS || { echo; echo "Entrée interrompue."; exit 1; }; }

# Login state of the Claude Code account in ~/.claude (display only: the e-mail is never stored or sent)
LOGGED=$(python3 -I - "$HOME/.claude.json" <<'PY'
import json, sys
try: a = json.load(open(sys.argv[1])).get("oauthAccount") or {}
except (OSError, ValueError, AttributeError): a = {}
print(a.get("emailAddress") or ("?" if a else ""))
PY
)
SHOW="$LOGGED"; [ "$LOGGED" = "?" ] && SHOW="compte connecté (e-mail inconnu)"
echo
echo "  claude-switch — installation"
echo "  ----------------------------"
if [ -n "$LOGGED" ]; then
  echo "Compte Claude Code connecté sur ce Mac : $SHOW"
else
  echo "Aucun compte connecté dans Claude Code sur ce Mac : vous ferez /login pour chaque profil."
fi
command -v claude >/dev/null 2>&1 || echo "Note : la commande 'claude' (Claude Code) est introuvable ; installez-la avant de l'utiliser."
while :; do
  ask "Combien de comptes Claude (abonnements) utilisez-vous ? [1-9] "
  case "$ANS" in [1-9]) N=$ANS; break ;; *) echo "  Entrez un chiffre entre 1 et 9." ;; esac
done

NAMES=""; COLORS=""; USED=""
i=1
while [ "$i" -le "$N" ]; do
  echo
  echo "Compte $i/$N :"
  while :; do
    ask "  Nom (ex. perso, boulot, client) : "
    nm=$(echo "$ANS" | tr '[:upper:]' '[:lower:]' | tr -c 'a-z0-9\n_-' '-' | sed 's/^-*//;s/-*$//')
    [ -n "$nm" ] || { echo "  Nom vide."; continue; }
    [ "$nm" != default ] || { echo "  'default' est réservé."; continue; }
    echo "$NAMES" | tr ' ' '\n' | grep -qx "$nm" && { echo "  Déjà utilisé."; continue; }
    break
  done
  echo "  Couleur pour « $nm » :"
  k=1
  echo "$PALETTE" | while IFS='|' read -r pn ph; do
    printf '   %d) ' "$k"; swatch "$ph"; printf '  %s\n' "$pn"; k=$((k+1))
  done
  sug=$i; [ "$sug" -gt 8 ] && sug=1
  while :; do
    ask "  Choix [1-8] (Entrée = $sug) : "
    c=${ANS:-$sug}
    case "$c" in [1-8]) ;; *) echo "  Entrez un chiffre entre 1 et 8."; continue ;; esac
    echo " $USED " | grep -q " $c " && { echo "  Déjà prise par un autre compte, choisissez-en une autre."; continue; }
    break
  done
  hex=$(echo "$PALETTE" | sed -n "${c}p" | cut -d'|' -f2)
  USED="$USED $c"; NAMES="$NAMES $nm"; COLORS="$COLORS $hex"
  i=$((i+1))
done

# The first entry becomes the "default" profile (~/.claude, left unchanged): put the connected account there.
if [ -n "$LOGGED" ] && [ "$N" -gt 1 ]; then
  echo
  echo "Compte connecté sur ce Mac : $SHOW"
  i=1; for nm in $NAMES; do echo "   $i) $nm"; i=$((i+1)); done
  while :; do
    ask "À quel nom correspond-il ? [1-$N] (Entrée = 1) : "
    CUR=${ANS:-1}
    case "$CUR" in [1-9]) [ "$CUR" -le "$N" ] && break ;; esac
    echo "  Entrez un chiffre entre 1 et $N."
  done
  set -- $NAMES; eval "FN=\${$CUR}"; set -- $COLORS; eval "FC=\${$CUR}"
  NN="$FN"; CC="$FC"
  j=1; for x in $NAMES; do [ "$j" -ne "$CUR" ] && NN="$NN $x"; j=$((j+1)); done
  j=1; for x in $COLORS; do [ "$j" -ne "$CUR" ] && CC="$CC $x"; j=$((j+1)); done
  NAMES="$NN"; COLORS="$CC"
fi

echo
echo "Récapitulatif :"
set -- $COLORS; i=1
for nm in $NAMES; do
  eval "hx=\${$i}"
  if [ "$i" -eq 1 ]; then
    [ -n "$LOGGED" ] && role="(~/.claude, connecté : $SHOW)" || role="(~/.claude, non connecté : /login à faire)"
  else role="(nouveau profil, /login à faire)"; fi
  printf '  '; swatch "$hx"; printf '  %s %s\n' "$nm" "$role"; i=$((i+1))
done
ask "Installer ? [O/n] "
case "$ANS" in n|N|non|Non) echo "Annulé."; exit 0 ;; esac

mkdir -p "$DEST" "$HOME/.local/bin" "$C/profiles" "$HOME/Library/LaunchAgents"
cp "$HERE"/app/*.py "$HERE/app/requirements.txt" "$HERE/app/palette.txt" "$DEST/"
cp "$HERE/claude-switch" "$HOME/.local/bin/claude-switch"; chmod +x "$HOME/.local/bin/claude-switch"

# colours + labels (merged into any existing file), then create profiles
python3 - "$C/profile-colors.json" "$NAMES" "$COLORS" <<'PY'
import json, os, sys
path, names, hexes = sys.argv[1], sys.argv[2].split(), sys.argv[3].split()
try: data = json.load(open(path))
except (OSError, ValueError): data = {}
for i, (n, h) in enumerate(zip(names, hexes)):
    rgb = [int(h[j:j+2], 16) / 255 for j in (0, 2, 4)]
    key = "default" if i == 0 else n
    data[key] = {"label": n.capitalize(), "button": [round(v, 3) for v in rgb],
                 "window": [round(v * 0.35, 3) for v in rgb]}  # darker tint for the Terminal tab
json.dump(data, open(path, "w"), indent=2)
PY
set -- $NAMES; shift
for nm in "$@"; do "$HOME/.local/bin/claude-switch" add "$nm" >/dev/null; done
[ -f "$C/profile-active" ] || echo default > "$C/profile-active"

# zsh function (replaced in place if already installed)
touch "$HOME/.zshrc"
[ -z "$(tail -c1 "$HOME/.zshrc")" ] || echo >> "$HOME/.zshrc"  # ensure trailing newline
sed -i '' '/# >>> claude-switch >>>/,/# <<< claude-switch <<</d' "$HOME/.zshrc"
{ head -1 "$HERE/zshrc-snippet.zsh"
  grep -q '.local/bin' "$HOME/.zshrc" || echo 'export PATH="$HOME/.local/bin:$PATH"'
  tail -n +2 "$HERE/zshrc-snippet.zsh"; } >> "$HOME/.zshrc"
echo "ok: CLI + fonction zsh"

# floating button (pyobjc in a private venv; needs internet for pip)
echo "Installation de pyobjc (internet requis, 1-2 min)..."
if [ -z "$CLAUDE_SWITCH_NO_VENV" ]; then
  { python3 -m venv "$DEST/.venv" \
    && "$DEST/.venv/bin/pip" install -q --disable-pip-version-check --upgrade pip \
    && "$DEST/.venv/bin/pip" install -q --disable-pip-version-check -r "$DEST/requirements.txt"; } \
    || { echo "Échec de l'installation de pyobjc : vérifiez la connexion internet puis relancez l'installeur."; exit 1; }
fi
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>$LABEL</string>
<key>ProgramArguments</key><array><string>$DEST/.venv/bin/python</string><string>$DEST/hud.py</string></array>
<key>WorkingDirectory</key><string>$DEST</string>
<key>RunAtLoad</key><true/>
<key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
<key>ProcessType</key><string>Interactive</string>
<key>StandardOutPath</key><string>$DEST/button.log</string>
<key>StandardErrorPath</key><string>$DEST/button.log</string>
</dict></plist>
PL
if [ -z "$CLAUDE_SWITCH_NO_LAUNCHCTL" ]; then
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
  sleep 1
  launchctl bootstrap "gui/$(id -u)" "$PLIST" || { echo "Échec du lancement du bouton (launchctl). Relancez l'installeur."; exit 1; }
fi
echo "ok: bouton lancé (en bas à gauche de l'écran)"
echo
echo "Terminé. Ouvrez un NOUVEAU terminal, choisissez un compte avec le bouton, lancez 'claude'."
echo "macOS va demander l'accès à l'Accessibilité pour « Python » : acceptez (Réglages Système > Confidentialité et sécurité > Accessibilité)."
echo "Il sert uniquement à mesurer la position du Dock pour que le bouton ne passe jamais derrière ; sans lui, le bouton reste utilisable mais moins précis."
if [ -n "$LOGGED" ]; then
  set -- $NAMES; shift
  [ $# -gt 0 ] && echo "Pour chaque nouveau profil ($*) : sélectionnez-le, lancez 'claude' puis /login avec le bon compte (une seule fois)."
else
  echo "Aucun compte n'était connecté : pour chaque profil ($(echo $NAMES)), sélectionnez-le, lancez 'claude' puis /login avec le bon compte (une seule fois)."
fi
exit 0
