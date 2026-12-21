#!/bin/sh
cd "$(dirname "$0")" && sh ./install.sh
printf '\nAppuyez sur Entrée pour fermer.'; read -r _
