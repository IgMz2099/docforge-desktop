"""Instala cada motor em seu próprio ambiente; não altera o Python global."""
import argparse
import os
import subprocess
import sys
from motores import BASE, ENGINES, RUNTIME, python_for, emit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('engines', nargs='+', choices=[*ENGINES, 'legado', 'todos'])
    args = parser.parse_args()
    names = list(ENGINES) if 'todos' in args.engines else args.engines
    fails = 0
    for name in dict.fromkeys(names):
        try:
            py = python_for(name)
            if not py.is_file():
                subprocess.run([sys.executable, '-m', 'venv', str(RUNTIME/name)], check=True)
            packages = [ENGINES[name][2]] if name in ENGINES else ['-r', str(BASE/'requirements.txt'), '-r', str(BASE/'requirements-dev.txt'), '-r', str(BASE/'requirements-rag.txt')]
            subprocess.run([str(py), '-m', 'pip', 'install', '--disable-pip-version-check', '--timeout', '15', '--retries', '1', *packages], check=True)
            emit('installed', engine=name)
        except (OSError, subprocess.CalledProcessError) as exc:
            fails += 1
            emit('install_error', engine=name, message=str(exc))
    return bool(fails)

if __name__ == '__main__':
    raise SystemExit(main())
