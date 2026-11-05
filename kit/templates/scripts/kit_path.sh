# The kit's own Python, its python3 on Windows and its TinyTeX, first on PATH. Sourced, never run: by the start step
# for every command of a session (.claude/hooks/start.sh), and by hand in a terminal window (. scripts/kit_path.sh).
# The same on macOS, Linux and Windows, where Git Bash runs it. A folder that is not there yet is skipped, so it is
# safe before the install. scripts/install_tools.py says where each tool goes.
# No wildcard: Claude Code runs this line in zsh on a Mac, where a wildcard that matches nothing stops the whole line.
kit_home="$HOME/.local/share/job-search-kit"
kit_tex="$kit_home/TinyTeX/bin"
# On Windows a user folder whose path TeX cannot take puts TinyTeX in ProgramData instead.
kit_data="${ProgramData:-${PROGRAMDATA:-}}"
kit_alt=""
if [ -n "$kit_data" ] && command -v cygpath >/dev/null 2>&1; then
    kit_alt="$(cygpath -u "$kit_data")/job-search-kit/TinyTeX/bin/windows"
fi
for kit_dir in "$kit_alt" "$kit_tex/windows" "$kit_tex/x86_64-linuxmusl" "$kit_tex/aarch64-linux" "$kit_tex/x86_64-linux" \
               "$kit_tex/x86_64-darwin" "$kit_tex/universal-darwin" "$kit_home/bin" "$kit_home/venv/Scripts" "$kit_home/venv/bin"; do
    if [ -n "$kit_dir" ] && [ -d "$kit_dir" ]; then
        case ":$PATH:" in
            *":$kit_dir:"*) ;;
            *) PATH="$kit_dir:$PATH" ;;
        esac
    fi
done
unset kit_dir kit_home kit_tex kit_data kit_alt
export PATH
