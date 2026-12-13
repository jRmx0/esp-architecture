#!/bin/sh
# Copy fixture $1 into the current folder. "features" is the repo's examples/features.
set -e
here=$(cd "$(dirname "$0")" && pwd)
case "$1" in
  features) src="$here/../../../examples/features" ;;
  *) src="$here/$1" ;;
esac
tar -C "$src" --exclude=.pio --exclude=build -cf - . | tar -xf -
