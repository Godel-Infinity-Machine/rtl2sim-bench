#!/bin/sh
set -eu
dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
cp "$dir/model.py" "${APP_DIR:-/app}/model.py"
