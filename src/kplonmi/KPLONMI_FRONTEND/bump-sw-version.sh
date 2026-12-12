#!/data/data/com.termux/files/usr/bin/bash
set -e

SW="public/sw.js"

if [ ! -f "$SW" ]; then
  echo "❌ Fichier introuvable : $SW"
  echo "   Es-tu bien dans KPLONMI_FRONTEND/ ?"
  exit 1
fi

# Extraire la version actuelle
CURRENT=$(grep -oE 'const VERSION = "kplonmi-v[0-9]+"' "$SW" | grep -oE 'v[0-9]+' | head -1)

if [ -z "$CURRENT" ]; then
  echo "❌ Impossible de trouver la version dans $SW"
  exit 1
fi

# Incrémenter
NUM=${CURRENT#v}
NEXT="v$((NUM + 1))"

sed -i "s|const VERSION = \"kplonmi-$CURRENT\"|const VERSION = \"kplonmi-$NEXT\"|" "$SW"

echo "✅ Service Worker : $CURRENT → $NEXT"
grep -n "const VERSION" "$SW"
