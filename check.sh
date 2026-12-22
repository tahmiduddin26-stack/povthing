#!/bin/bash
# Formats and checks all game code. Run after every change: bash check.sh
cd "$(dirname "$0")"
stylua src --glob '**/*.luau' --glob '!**/Rigs.luau' && selene src --quiet 2>&1 | tail -40
