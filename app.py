"""Ponto de entrada estável. Implementação em src/."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
from src.app import App, BASE

if __name__ == '__main__':
    import tkinter as tk
    root = tk.Tk()
    App(root)
    root.mainloop()
