#!/usr/bin/env bash
# Instala o pacote, abre a aplicação num ecrã virtual, analisa uma pasta e desinstala.
# Corre como root num Ubuntu limpo (no CI, dentro de contentores ubuntu:22.04, 24.04 e 26.04):
#   test_deb.sh papergrove_X.Y.Z_amd64.deb PASTA_COM_PDFS
set -euo pipefail
deb=$(realpath "$1") pdfs=$(realpath "$2")
export DEBIAN_FRONTEND=noninteractive HOME LANG=C.UTF-8
HOME=$(mktemp -d)

apt-get update -qq
apt-get install -y -qq --no-install-recommends "$deb" > /dev/null
echo "== instalado em $(. /etc/os-release; echo "$PRETTY_NAME")"

# Antes de instalar mais alguma coisa: as dependências do pacote têm de chegar.
# (O tema GTK do Qt é facultativo; readline e curses são módulos do Python que a app não usa.)
missing=$(find /opt/papergrove -name "*.so*" ! -name "libqgtk3.so" ! -name "readline*" ! -name "_curses*" -print0 \
  | LD_LIBRARY_PATH=/opt/papergrove/_internal xargs -0 -n1 ldd 2> /dev/null | sed -n "s/^\s*\(.*\) => not found/\1/p" | sort -u)
[[ -z $missing ]] || { echo "Faltam bibliotecas:"; echo "$missing"; exit 1; }

for method in classic $([[ -d /opt/papergrove/models ]] && echo semantic); do
  papergrove --cli "$pdfs" --offline -m "$method" --ris "$HOME/$method.ris" > "$HOME/$method.log" 2>&1 \
    || { cat "$HOME/$method.log"; exit 1; }
  grep -q "^TY  - " "$HOME/$method.ris"
  echo "== modo texto ($method): $(grep -c '^TY  - ' "$HOME/$method.ris") referências"
done

apt-get install -y -qq --no-install-recommends xvfb xauth xdotool > /dev/null
# O grupo de processos do xvfb-run termina com ele; a janela tem de aparecer e ficar aberta.
PDFS="$pdfs" xvfb-run -a -s "-screen 0 1366x768x24" bash -c '
  papergrove "$PDFS" > "$HOME/gui.log" 2>&1 & pid=$!
  for _ in $(seq 60); do
    xdotool search --onlyvisible --class papergrove > "$HOME/win" 2> /dev/null && break
    sleep 1
  done
  sleep 8
  kill -0 $pid || { echo "A aplicação fechou-se:"; cat "$HOME/gui.log"; exit 1; }
  [[ -s $HOME/win ]] || { echo "A janela não apareceu:"; cat "$HOME/gui.log"; exit 1; }
  echo "== janela: $(xdotool getwindowname "$(head -1 "$HOME/win")")"
  kill $pid'
[[ -d $HOME/.local/share/OrganizadorArtigos ]] || { echo "Os dados não ficaram em ~/.local/share"; exit 1; }

apt-get remove -y -qq papergrove > /dev/null
[[ ! -e /opt/papergrove && ! -e /usr/bin/papergrove ]] || { echo "Ficaram ficheiros depois de desinstalar"; exit 1; }
[[ -d $HOME/.local/share/OrganizadorArtigos ]]  # as notas do investigador ficam
echo "== desinstalado"
