#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p data
for split in train dev; do
  file="ga_idt-ud-$split.conllu"
  curl -fLsS "https://raw.githubusercontent.com/UniversalDependencies/UD_Irish-IDT/a0f9f5aca253e793be73af2daf566fe3ff4e4aa8/$file" -o "data/$file.tmp"
  mv "data/$file.tmp" "data/$file"
done
shasum -a 256 -c data.sha256
