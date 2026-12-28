"""Tema visual com widgets nativos ttk (sem dependências extras)."""
import tkinter as tk
from tkinter import ttk

BG='#10141b'; PANEL='#181f29'; FIELD='#222c39'; BORDER='#303c49'; FG='#ecf1f7'; MUTED='#9caabd'; ACCENT='#f2b76f'; GREEN='#7dd7ae'; RED='#ef929a'; NAV='#141b24'; ACTIVE='#2a3544'


def apply_theme(root):
    style=ttk.Style(root); style.theme_use('clam')
    style.configure('.', background=BG, foreground=FG, font=('Segoe UI',10), borderwidth=0)
    style.configure('TFrame',background=BG); style.configure('Panel.TFrame',background=PANEL)
    style.configure('TLabel',background=BG,foreground=FG); style.configure('Panel.TLabel',background=PANEL,foreground=FG)
    style.configure('Muted.TLabel',background=BG,foreground=MUTED); style.configure('PanelMuted.TLabel',background=PANEL,foreground=MUTED)
    style.configure('Title.TLabel',font=('Segoe UI Semibold',22),background=BG,foreground=FG)
    style.configure('Section.TLabel',font=('Segoe UI Semibold',12),background=PANEL,foreground=FG)
    style.configure('TButton',background=FIELD,foreground=FG,padding=(10,5),borderwidth=1,bordercolor=BORDER)
    style.map('TButton',background=[('active',BORDER),('disabled',PANEL)],foreground=[('disabled','#78879a')]); style.configure('Accent.TButton',background=ACCENT,foreground='#17202a',font=('Segoe UI Semibold',11),padding=(12,10)); style.map('Accent.TButton',background=[('active','#ffd49a'),('disabled',FIELD)],foreground=[('disabled',MUTED)])
    style.configure('TCheckbutton',background=PANEL,foreground=FG,padding=3); style.map('TCheckbutton',background=[('active',PANEL)],foreground=[('disabled',MUTED)])
    style.configure('TEntry',fieldbackground=FIELD,foreground=FG,insertcolor=FG,padding=8,bordercolor=BORDER); style.configure('TCombobox',fieldbackground=FIELD,background=FIELD,foreground=FG,arrowcolor=FG,padding=5); style.map('TCombobox',fieldbackground=[('readonly',FIELD)],foreground=[('readonly',FG)])
    style.configure('Treeview',background=PANEL,fieldbackground=PANEL,foreground=FG,rowheight=29,bordercolor=BORDER); style.configure('Treeview.Heading',background=FIELD,foreground=FG,font=('Segoe UI Semibold',10),padding=7); style.map('Treeview',background=[('selected','#3a5269')],foreground=[('selected',FG)])
    style.configure('TNotebook',background=BG,borderwidth=0); style.configure('TNotebook.Tab',background=FIELD,foreground=MUTED,padding=(17,10)); style.map('TNotebook.Tab',background=[('selected',PANEL)],foreground=[('selected',ACCENT)])
    style.configure('Horizontal.TProgressbar',troughcolor=FIELD,background=ACCENT,bordercolor=FIELD,lightcolor=ACCENT,darkcolor=ACCENT)
    style.configure('Vertical.TScrollbar',background=FIELD,troughcolor=PANEL,arrowcolor=MUTED,bordercolor=PANEL)

    for name,color in [('Card.TFrame',FIELD),('Surface.TFrame',PANEL),('Field.TFrame',FIELD),('Nav.TFrame',NAV)]:style.configure(name,background=color)
    for name,bg,fg,font in [('Field.TLabel',FIELD,FG,('Segoe UI',10)),('Nav.TLabel',NAV,FG,('Segoe UI',10)),('FieldMuted.TLabel',FIELD,MUTED,('Segoe UI',9)),('NavMuted.TLabel',NAV,MUTED,('Segoe UI',9)),('CardTitle.TLabel',FIELD,FG,('Segoe UI Semibold',12)),('Metric.TLabel',FIELD,ACCENT,('Segoe UI Semibold',25)),('Brand.TLabel',NAV,ACCENT,('Segoe UI Semibold',18))]:style.configure(name,background=bg,foreground=fg,font=font)
    for name,bg,fg in [('Nav.TButton',NAV,MUTED),('NavActive.TButton',ACTIVE,ACCENT)]:
        style.configure(name,background=bg,foreground=fg,anchor='w',padding=(12,8),borderwidth=1,bordercolor=bg)
        style.map(name,background=[('active',ACTIVE)],foreground=[('disabled',MUTED)])
    style.configure('Field.TCheckbutton',background=FIELD,foreground=FG,padding=3);style.map('Field.TCheckbutton',background=[('active',FIELD)])
    return style


class MetricStrip(tk.Canvas):
    """Responsive summary cards with rounded shapes, isolated from ttk layouts."""
    def __init__(self, parent, metrics):
        super().__init__(parent, height=112, bg=BG, highlightthickness=0)
        self.metrics=metrics
        self.bind('<Configure>', self.redraw)
        for _, value, _ in metrics:
            value.trace_add('write', self.redraw)

    def redraw(self, *_):
        self.delete('all')
        width=max(3,self.winfo_width());gap=10;card_width=(width-2*gap)/3
        if card_width<30:return
        for i,(label,value,caption) in enumerate(self.metrics):
            x=i*(card_width+gap);x2=x+card_width;y=2;y2=110;r=13
            self.create_polygon(x+r,y,x2-r,y,x2,y,x2,y+r,x2,y2-r,x2,y2,x2-r,y2,x+r,y2,x,y2,x,y2-r,x,y+r,x,y,smooth=True,splinesteps=24,fill=FIELD,outline='')
            self.create_text(x+17,19,text=label,anchor='w',fill=FG,font=('Segoe UI Semibold',11))
            self.create_text(x+17,51,text=value.get(),anchor='w',fill=ACCENT,font=('Segoe UI Semibold',25))
            self.create_text(x+17,86,text=caption,anchor='w',fill=MUTED,font=('Segoe UI',9))
