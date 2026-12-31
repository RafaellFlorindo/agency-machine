#!/bin/bash
# Dois cliques no Finder abrem o painel no navegador. Fechar esta janela fecha o painel.
cd "$(dirname "$0")" && exec python3 painel/servidor.py "$@"
