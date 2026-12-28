"""Conversor 2.0 — interface desktop, sem dependências gráficas externas."""
from __future__ import annotations
import json
import os
import queue
import re
import uuid
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from motores import BASE, SRC, ENGINES, ENGINE_DISTRIBUTIONS, EVENT, flags, install_command, new_job, process_command, publish, python_for, read_results, result_root, source_files

from visual_theme import BG, PANEL, FIELD, BORDER, FG, MUTED, ACCENT, GREEN, RED, NAV, ACTIVE, MetricStrip, apply_theme
from legacy_actions import ACTIONS, BY_KEY, command_args
from _utils import escrever_json_atomico


class App:
    def __init__(self, root):
        self.root=root; root.title('DocForge Desktop | 2.0'); root.geometry('1360x800'); root.minsize(1120,730); root.configure(bg=BG)
        try: root.iconbitmap(str(BASE/'assets'/'docforge.ico'))
        except tk.TclError: pass
        self.q=queue.Queue(); self.proc=None; self.busy=False; self.cancelled=False; self.proc_lock=threading.Lock(); self.files={}; self.scanned_folder=None; self.records={}; self.failed=0; self.completed=0; self.total=0
        self.folder=tk.StringVar(); self.recurse=tk.BooleanVar(value=True); self.ocr=tk.BooleanVar(value=True); self.language=tk.StringVar(value='por+eng')
        self.selected={k:tk.BooleanVar(value=k=='docling') for k in ENGINES}; self.state_labels={}; self.count=tk.StringVar(value='0 PDFs'); self.status=tk.StringVar(value='Selecione uma biblioteca para começar.'); self.progress=tk.DoubleVar()
        self.config_path=BASE/'.runtime'/'preferencias.json'
        self.simulation=tk.BooleanVar(value=True); self.all_titles=tk.BooleanVar(value=False); self.question=tk.StringVar(); self.remote_answer=tk.BooleanVar(value=False)
        self.current_kind=''; self.current_action=''; self.ocr_control=None; self.ocr_paused=False; self.page=tk.StringVar(value='Visão geral'); self.task_label=tk.StringVar(value='Nenhuma tarefa em execução'); self.metric_docs=tk.StringVar(value='0'); self.metric_results=tk.StringVar(value='0'); self.metric_engines=tk.StringVar(value='0/3'); self.action_buttons=[]
        self.load_config(); self.style(); self.build(); self.refresh_engines(); root.after(100,self.poll); root.protocol('WM_DELETE_WINDOW',self.close)
        if self.folder.get() and Path(self.folder.get()).is_dir(): self.scan()

    def style(self):
        self.ui_style=apply_theme(self.root)

    def show_page(self,key):
        self.pages[key].tkraise()
        for name, btn in self.nav_buttons.items():
            btn.configure(style='NavActive.TButton' if name==key else 'Nav.TButton')
        self.page.set(self.page_titles[key]);self.active_page=key

    def build(self):
        outer=ttk.Frame(self.root);outer.pack(fill='both',expand=True)
        nav=ttk.Frame(outer,style='Nav.TFrame',padding=(13,20),width=205);nav.pack(side='left',fill='y');nav.pack_propagate(False)
        ttk.Label(nav,text='DocForge',style='Brand.TLabel').pack(anchor='w',padx=10)
        ttk.Label(nav,text='DESKTOP  /  2.0',style='NavMuted.TLabel').pack(anchor='w',padx=10,pady=(2,22))
        self.page_titles={'home':'Visão geral','conversion':'Conversão','results':'Resultados','library':'Biblioteca','quality':'OCR e qualidade','knowledge':'IA e metadados','maintenance':'Manutenção','activity':'Atividade'}
        self.nav_buttons={};labels={'home':'⌂   Visão geral','conversion':'⇄   Conversão','results':'▤   Resultados','library':'▱   Biblioteca','quality':'◎   OCR e qualidade','knowledge':'◇   IA e metadados','maintenance':'⚙   Manutenção','activity':'≡   Atividade'}
        for key in self.page_titles:
            b=ttk.Button(nav,text=labels[key],style='Nav.TButton',command=lambda k=key:self.show_page(k));b.pack(fill='x',pady=3);self.nav_buttons[key]=b
        ttk.Label(nav,text='PROCESSAMENTO LOCAL',style='NavMuted.TLabel').pack(side='bottom',anchor='w',padx=10,pady=8)
        content=ttk.Frame(outer,padding=(23,17,23,14));content.pack(side='left',fill='both',expand=True)
        header=ttk.Frame(content);header.pack(fill='x',pady=(0,11));ttk.Label(header,textvariable=self.page,style='Title.TLabel').pack(side='left');ttk.Label(header,text='PDF  →  Markdown',style='Muted.TLabel').pack(side='right',anchor='s')
        folder=ttk.Frame(content,style='Surface.TFrame',padding=(15,12));folder.pack(fill='x',pady=(0,13));ttk.Label(folder,text='Biblioteca',style='Panel.TLabel',font=('Segoe UI Semibold',10)).pack(side='left',padx=(0,12));self.entry=ttk.Entry(folder,textvariable=self.folder);self.entry.pack(side='left',fill='x',expand=True,padx=(0,8));self.choose_btn=ttk.Button(folder,text='Escolher pasta',command=self.choose);self.choose_btn.pack(side='left');self.scan_btn=ttk.Button(folder,text='Atualizar',command=self.scan);self.scan_btn.pack(side='left',padx=(6,0));self.entry.bind('<Return>',lambda _:self.scan())
        # Rodapé único de execução, disponível em qualquer módulo.
        footer=ttk.Frame(content,style='Surface.TFrame',padding=(12,8));footer.pack(side='bottom',fill='x',pady=(10,0));line=ttk.Frame(footer,style='Panel.TFrame');line.pack(fill='x');ttk.Label(line,textvariable=self.status,style='PanelMuted.TLabel').pack(side='left',fill='x',expand=True);self.pause_btn=ttk.Button(line,text='Pausar OCR',command=self.toggle_ocr_pause,state='disabled');self.pause_btn.pack(side='right',padx=(5,0));self.stop_btn=ttk.Button(line,text='Interromper',command=self.stop,state='disabled');self.stop_btn.pack(side='right');self.bar=ttk.Progressbar(footer,variable=self.progress,maximum=100);self.bar.pack(fill='x',pady=(6,0))
        self.deck=ttk.Frame(content);self.deck.pack(fill='both',expand=True);self.deck.columnconfigure(0,weight=1);self.deck.rowconfigure(0,weight=1);self.pages={}
        for key in self.page_titles:
            frame=ttk.Frame(self.deck);frame.grid(row=0,column=0,sticky='nsew');self.pages[key]=frame
        self.build_home(self.pages['home']);self.build_conversion(self.pages['conversion']);self.build_results(self.pages['results']);self.build_action_page('library');self.build_action_page('quality');self.build_action_page('knowledge');self.build_action_page('maintenance');self.build_activity(self.pages['activity'])
        self.lock_widgets=[self.entry,self.choose_btn,self.scan_btn,self.all_btn,self.install_all,self.ocr_cb,self.rec_cb,self.lang_combo,self.start_btn,self.publish_btn,self.select_all,self.clear_btn,*self.checks,*self.installs,*self.action_buttons]
        self.show_page('home')

    def build_home(self,parent):
        ttk.Label(parent,text='Sua biblioteca, em um só lugar.',style='Muted.TLabel',font=('Segoe UI',13)).pack(anchor='w',pady=(0,13))
        metrics=MetricStrip(parent,[('Documentos',self.metric_docs,'PDFs na biblioteca'),('Resultados',self.metric_results,'Pacotes de conversão v2'),('Motores',self.metric_engines,'Pacotes instalados')]);metrics.pack(fill='x',pady=(0,14))
        hero=ttk.Frame(parent,style='Surface.TFrame',padding=20);hero.pack(fill='x',pady=(0,13));ttk.Label(hero,text='Converter documentos',style='Section.TLabel',font=('Segoe UI Semibold',19)).pack(anchor='w');ttk.Label(hero,text='Escolha os PDFs e use um ou mais motores. Os arquivos originais permanecem intactos.',style='PanelMuted.TLabel',wraplength=650).pack(anchor='w',pady=(5,12));b=ttk.Button(hero,text='Abrir conversão',style='Accent.TButton',command=lambda:self.show_page('conversion'));b.pack(anchor='w')
        quick=ttk.Frame(parent);quick.pack(fill='x');self.action_card(quick,0,0,BY_KEY['audit']);self.action_card(quick,0,1,BY_KEY['quality']);quick.columnconfigure(0,weight=1,uniform='quick');quick.columnconfigure(1,weight=1,uniform='quick')

    def build_conversion(self,parent):
        side=ttk.Frame(parent,style='Surface.TFrame',padding=12,width=260);side.pack(side='left',fill='y',padx=(0,11));side.pack_propagate(False)
        ttk.Label(side,text='Motores',style='Section.TLabel').pack(anchor='w');ttk.Label(side,text='Selecione um ou mais.',style='PanelMuted.TLabel').pack(anchor='w',pady=(2,8));self.checks=[];self.installs=[]
        for key,(name,desc,_) in ENGINES.items():
            card=ttk.Frame(side,style='Card.TFrame',padding=(9,6));card.pack(fill='x',pady=(0,7));cb=ttk.Checkbutton(card,text=name,variable=self.selected[key],style='Field.TCheckbutton');cb.pack(anchor='w');self.checks.append(cb);ttk.Label(card,text=desc,style='FieldMuted.TLabel').pack(anchor='w');low=ttk.Frame(card,style='Field.TFrame');low.pack(fill='x',pady=(4,0));label=ttk.Label(low,text='Verificando…',style='FieldMuted.TLabel');label.pack(side='left');self.state_labels[key]=label;b=ttk.Button(low,text='Instalar',command=lambda k=key:self.install([k]));b.pack(side='right');self.installs.append(b)
        buttons=ttk.Frame(side,style='Panel.TFrame');buttons.pack(fill='x',pady=(0,9));self.all_btn=ttk.Button(buttons,text='Todos',command=lambda:self.mark_engines(True));self.all_btn.pack(side='left',fill='x',expand=True,padx=(0,3));self.install_all=ttk.Button(buttons,text='Instalar os 3',command=lambda:self.install(list(ENGINES)));self.install_all.pack(side='left',fill='x',expand=True,padx=(3,0))
        self.ocr_cb=ttk.Checkbutton(side,text='OCR (PyMuPDF / Docling)',variable=self.ocr);self.ocr_cb.pack(anchor='w');self.rec_cb=ttk.Checkbutton(side,text='Incluir subpastas',variable=self.recurse,command=self.scan);self.rec_cb.pack(anchor='w');self.lang_combo=ttk.Combobox(side,textvariable=self.language,values=('por+eng','por','eng'),state='readonly');self.lang_combo.pack(fill='x',pady=(4,0));ttk.Label(side,text='MinerU usa OCR automático.',style='PanelMuted.TLabel').pack(anchor='w',pady=(4,0))
        main=ttk.Frame(parent,style='Surface.TFrame',padding=12);main.pack(side='left',fill='both',expand=True)
        top=ttk.Frame(main,style='Panel.TFrame');top.pack(fill='x',pady=(0,8));ttk.Label(top,textvariable=self.count,style='Section.TLabel').pack(side='left');self.select_all=ttk.Button(top,text='Selecionar todos',command=lambda:self.docs.selection_set(*self.docs.get_children()));self.select_all.pack(side='right');self.clear_btn=ttk.Button(top,text='Limpar seleção',command=lambda:self.docs.selection_remove(*self.docs.selection()));self.clear_btn.pack(side='right',padx=5)
        bottom=ttk.Frame(main,style='Panel.TFrame');bottom.pack(side='bottom',fill='x',pady=(9,0));self.start_btn=ttk.Button(bottom,text='Converter seleção',style='Accent.TButton',command=self.start);self.start_btn.pack(side='right');classic=ttk.Button(bottom,text='Conversor clássico',command=lambda:self.run_action('classic'));classic.pack(side='left');self.action_buttons.append(classic)
        self.docs=self.tree(main,('arquivo','size'),('Documento PDF','Tamanho'),(410,105));self.docs.bind('<<TreeviewSelect>>',lambda _:self.update_count());self.docs.bind('<Double-1>',lambda _:self.open_selected_pdf())

    def build_results(self,parent):
        frame=ttk.Frame(parent,style='Surface.TFrame',padding=13);frame.pack(fill='both',expand=True)
        toolbar=ttk.Frame(frame,style='Panel.TFrame');toolbar.pack(fill='x',pady=(0,10));self.publish_btn=ttk.Button(toolbar,text='Publicar seleção em MARKDOWN',style='Accent.TButton',command=self.publish_selected);self.publish_btn.pack(side='left');ttk.Button(toolbar,text='Abrir pacote',command=self.open_bundle).pack(side='left',padx=6);ttk.Button(toolbar,text='Resultados',command=self.open_results).pack(side='right');ttk.Button(toolbar,text='MARKDOWN',command=lambda:self.open_path(Path(self.folder.get())/'MARKDOWN') if self.folder.get() else None).pack(side='right',padx=6)
        self.result_tree=self.tree(frame,('source','engine','status','pages'),('Documento','Motor','Estado','Páginas'),(340,135,100,75),height=7);self.result_tree.bind('<<TreeviewSelect>>',self.preview);self.result_tree.tag_configure('OK',foreground=GREEN);self.result_tree.tag_configure('Revisar',foreground=ACCENT);ttk.Label(frame,text='Prévia do Markdown',style='Section.TLabel').pack(anchor='w',pady=(10,5));self.preview_text=self.text_widget(frame,8)

    def action_card(self,parent,r,c,action):
        card=ttk.Frame(parent,style='Card.TFrame',padding=(13,10));card.grid(row=r,column=c,sticky='nsew',padx=5,pady=5);title=ttk.Label(card,text=action.label,style='CardTitle.TLabel');title.pack(anchor='w');ttk.Label(card,text=action.description,style='FieldMuted.TLabel',wraplength=310,justify='left').pack(anchor='w',pady=(3,6));b=ttk.Button(card,text='Executar',command=lambda k=action.key:self.run_action(k));b.pack(anchor='w');self.action_buttons.append(b)

    def build_action_page(self,key):
        parent=self.pages[key]; headings={'library':'Inventário, organização e identificação dos documentos.','quality':'Auditoria textual, reconhecimento e reprocessamento.','knowledge':'Prepare o acervo para busca semântica e exportação.','maintenance':'Operações de manutenção, separação e consolidação.'};ttk.Label(parent,text=headings[key],style='Muted.TLabel').pack(anchor='w',pady=(0,9))
        opts=ttk.Frame(parent,style='Surface.TFrame',padding=(11,8));opts.pack(fill='x',pady=(0,9))
        if key in ('library','quality','maintenance'):
            cb=ttk.Checkbutton(opts,text='Modo simulação para operações de movimento',variable=self.simulation);cb.pack(side='left');self.action_buttons.append(cb)
        if key=='library':
            cb=ttk.Checkbutton(opts,text='Incluir nomes abreviados',variable=self.all_titles);cb.pack(side='left',padx=10);self.action_buttons.append(cb)
        if key=='knowledge':ttk.Label(opts,text='RAG usa o índice local compartilhado. A resposta externa é opcional.',style='PanelMuted.TLabel').pack(side='left')
        b=ttk.Button(opts,text='Instalar utilitários',command=lambda:self.install(['legado']));b.pack(side='right');self.action_buttons.append(b)
        canvas=tk.Canvas(parent,bg=BG,highlightthickness=0);scroll=ttk.Scrollbar(parent,orient='vertical',command=canvas.yview);canvas.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True);cards=ttk.Frame(canvas);wid=canvas.create_window((0,0),window=cards,anchor='nw');canvas.bind('<Configure>',lambda e:canvas.itemconfigure(wid,width=e.width));cards.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));cards.columnconfigure(0,weight=1,uniform='cards');cards.columnconfigure(1,weight=1,uniform='cards')
        canvas.bind('<MouseWheel>',lambda e:canvas.yview_scroll(int(-e.delta/120),'units'))
        entries=[a for a in ACTIONS if a.section==key and a.key!='ask']
        for i,a in enumerate(entries):self.action_card(cards,i//2,i%2,a)
        if key=='knowledge':
            query=ttk.Frame(cards,style='Card.TFrame',padding=14);query.grid(row=(len(entries)+1)//2,column=0,columnspan=2,sticky='ew',padx=5,pady=5);ttk.Label(query,text='Consultar biblioteca',style='CardTitle.TLabel').pack(anchor='w');line=ttk.Frame(query,style='Field.TFrame');line.pack(fill='x',pady=7);entry=ttk.Entry(line,textvariable=self.question);entry.pack(side='left',fill='x',expand=True);button=ttk.Button(line,text='Consultar',style='Accent.TButton',command=lambda:self.run_action('ask'));button.pack(side='right',padx=(6,0));cb=ttk.Checkbutton(query,text='Gerar resposta com API externa (Claude)',variable=self.remote_answer,style='Field.TCheckbutton');cb.pack(anchor='w');self.action_buttons.extend([entry,button,cb]);entry.bind('<Return>',lambda _:self.run_action('ask'))

    def build_activity(self,parent):
        frame=ttk.Frame(parent,style='Surface.TFrame',padding=14);frame.pack(fill='both',expand=True)
        title=ttk.Frame(frame,style='Panel.TFrame');title.pack(fill='x',pady=(0,8));ttk.Label(title,textvariable=self.task_label,style='Section.TLabel').pack(side='left');ttk.Button(title,text='Abrir relatórios',command=lambda:self.open_path(Path(self.folder.get())/'relatorios') if self.folder.get() else None).pack(side='right');ttk.Button(title,text='Salvar log',command=self.save_log).pack(side='right',padx=6);ttk.Button(title,text='Limpar log',command=lambda:self.set_text(self.log,'')).pack(side='right')
        self.activity_tree=self.tree(frame,('document','state','detail'),('Documento / etapa','Estado','Detalhe'),(330,105,310),height=5);self.activity_tree.tag_configure('error',foreground=RED);self.activity_tree.tag_configure('ok',foreground=GREEN);self.activity_tree.tag_configure('warning',foreground=ACCENT)
        ttk.Label(frame,text='Log de execução',style='Section.TLabel').pack(anchor='w',pady=(10,4));self.log=self.text_widget(frame,9)

    def save_log(self):
        filename=filedialog.asksaveasfilename(defaultextension='.txt',filetypes=[('Texto','*.txt')],initialfile='docforge-log.txt')
        if filename:
            try:Path(filename).write_text(self.log.get('1.0','end'),encoding='utf-8')
            except OSError as exc:messagebox.showerror('Salvar log',str(exc))

    def tree(self,parent,cols,heads,widths,height=15):
        frame=ttk.Frame(parent,style='Panel.TFrame'); frame.pack(fill='both',expand=True); tree=ttk.Treeview(frame,columns=cols,show='headings',selectmode='extended',height=height); scroll=ttk.Scrollbar(frame,orient='vertical',command=tree.yview); tree.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); tree.pack(fill='both',expand=True)
        for i,(c,h,w) in enumerate(zip(cols,heads,widths)): tree.heading(c,text=h); tree.column(c,width=w,stretch=i==0,minwidth=60)
        return tree

    def text_widget(self,parent,height):
        frame=ttk.Frame(parent,style='Panel.TFrame'); frame.pack(fill='both',expand=True); widget=tk.Text(frame,height=height,bg=BG,fg=FG,insertbackground=FG,font=('Consolas',10),wrap='word',relief='flat',padx=10,pady=8,state='disabled'); scroll=ttk.Scrollbar(frame,command=widget.yview); widget.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); widget.pack(fill='both',expand=True); return widget

    def set_text(self,widget,text,append=False):
        widget.configure(state='normal');
        if not append: widget.delete('1.0','end')
        widget.insert('end',text); widget.configure(state='disabled')
        if append: widget.see('end')

    def load_config(self):
        try: d=json.loads(self.config_path.read_text(encoding='utf-8')); self.folder.set(d.get('folder','')); self.recurse.set(d.get('recursive',True)); self.ocr.set(d.get('ocr',True)); self.language.set(d.get('language','por+eng')); [v.set(k in d.get('engines',['docling'])) for k,v in self.selected.items()]
        except (OSError,ValueError):
            try: self.folder.set((BASE/'.runtime'/'_ultima_pasta.txt').read_text(encoding='utf-8').strip())
            except OSError: pass

    def save_config(self):
        self.config_path.parent.mkdir(parents=True,exist_ok=True); self.config_path.write_text(json.dumps({'folder':self.folder.get(),'recursive':self.recurse.get(),'ocr':self.ocr.get(),'language':self.language.get(),'engines':[k for k,v in self.selected.items() if v.get()]},ensure_ascii=False),encoding='utf-8')

    def choose(self):
        if self.busy:return
        d=filedialog.askdirectory(initialdir=self.folder.get() or str(Path.home()));
        if d: self.folder.set(d); self.scan()

    def scan(self):
        if self.busy:return
        if not self.folder.get().strip() or not Path(self.folder.get()).is_dir(): self.status.set('Escolha uma pasta válida.');return
        self.folder.set(str(Path(self.folder.get()).resolve())); self.files.clear(); self.docs.delete(*self.docs.get_children()) if self.docs.get_children() else None; base=Path(self.folder.get()); self.scanned_folder=base
        for idx,p in enumerate(source_files(base,self.recurse.get())):
            try: size=f'{p.stat().st_size/1024/1024:.2f} MB'
            except OSError: continue
            iid=str(idx); self.files[iid]=p; self.docs.insert('', 'end',iid=iid,values=(str(p.relative_to(base)),size))
        self.docs.selection_set(*self.docs.get_children()); self.update_count(); self.load_results(); self.status.set('Biblioteca carregada. Selecione os PDFs e os motores.'); self.save_config()

    def update_count(self): self.count.set(f'{len(self.files)} PDFs  •  {len(self.docs.selection())} selecionados');self.metric_docs.set(str(len(self.files)))
    def mark_engines(self,value):
        for v in self.selected.values():v.set(value)
    def installed(self,key):
        py=python_for(key); site=py.parent.parent/'Lib'/'site-packages' if os.name=='nt' else py.parent.parent/'lib'; dist=ENGINE_DISTRIBUTIONS[key].replace('-','_')
        return py.is_file() and any(site.glob(f'{dist}-*.dist-info')) if os.name=='nt' else py.is_file() and any(site.rglob(f'{dist}-*.dist-info'))
    def refresh_engines(self):
        for key,lab in self.state_labels.items():
            ready=self.installed(key); lab.configure(text='Instalado' if ready else 'Não instalado',foreground=GREEN if ready else ACCENT)
        self.metric_engines.set(f'{sum(self.installed(k) for k in ENGINES)}/3')
    def set_busy(self,state):
        self.busy=state
        for w in self.lock_widgets:w.configure(state='disabled' if state else ('readonly' if w is self.lang_combo else 'normal'))
        self.stop_btn.configure(state='normal' if state else 'disabled');self.pause_btn.configure(state='normal' if state and self.ocr_control else 'disabled')
    def spawn(self,cmd,env_extra=None):
        with self.proc_lock:
            if self.cancelled:return -1
            env={**os.environ,'PYTHONUTF8':'1','PYTHONUNBUFFERED':'1'};env.pop('PYTHONPATH',None);env.update(env_extra or {})
            self.proc=subprocess.Popen(cmd,cwd=str(BASE),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',creationflags=flags(),env=env)
            proc=self.proc
        for line in proc.stdout:
            line=line.rstrip()
            if line.startswith(EVENT):
                try:self.q.put(('event',json.loads(line[len(EVENT):])));continue
                except ValueError:pass
            self.q.put(('log',line))
        code=proc.wait()
        with self.proc_lock: self.proc=None
        return code
    def launch(self,work):
        self.cancelled=False; self.set_busy(True); self.progress.set(0); self.completed=0; self.failed=0
        if self.activity_tree.get_children():self.activity_tree.delete(*self.activity_tree.get_children())
        self.set_text(self.log,'')
        def runner():
            try:work()
            except Exception as exc:self.q.put(('log',f'ERRO: {exc}'));self.q.put(('failed',1))
            finally:self.q.put(('done',None))
        threading.Thread(target=runner,daemon=True).start()
    def install(self,names):
        if self.busy:return
        if not messagebox.askyesno('Instalar motores','A instalação usa internet e pode baixar vários GB de dependências/modelos. Instalar agora?'):return
        self.current_kind='install';self.current_action='Instalação';self.task_label.set('Instalação de componentes');self.show_page('activity'); self.status.set('Instalando motores; aguarde.'); self.total=len(names)
        def work():
            for name in names:
                if self.cancelled:break
                self.q.put(('log',f'Instalando {name}…')); code=self.spawn(install_command(name)); self.q.put(('install_step',code))
        self.launch(work)
    def start(self):
        if self.busy:return
        if not self.folder.get().strip() or Path(self.folder.get()).resolve()!=self.scanned_folder:
            messagebox.showwarning('Biblioteca','Atualize a biblioteca antes de converter.');return
        files=[self.files[i] for i in self.docs.selection() if i in self.files]; engines=[k for k,v in self.selected.items() if v.get()]
        if not files or not engines:messagebox.showwarning('Conversão','Selecione ao menos um PDF e um motor.');return
        missing=[ENGINES[k][0] for k in engines if not self.installed(k)]
        if missing:messagebox.showwarning('Motores não instalados','Instale primeiro: '+', '.join(missing));return
        base=Path(self.folder.get()); opts={'ocr':self.ocr.get(),'language':self.language.get()}; self.save_config(); self.total=len(files)*len(engines);self.current_kind='conversion';self.current_action='Conversão';self.task_label.set('Conversão em lote');self.show_page('activity'); self.status.set('Iniciando conversão…')
        def work():
            for engine in engines:
                if self.cancelled:break
                self.q.put(('log',f'=== {ENGINES[engine][0]} · {len(files)} PDF(s) ===')); engine_opts=opts if engine!='mineru' else {'tier':'standard','ocr':'auto'}; job=new_job(base,files,engine,engine_opts,auto_publish=len(engines)==1)
                try:
                    code=self.spawn(process_command(engine,job)); self.q.put(('engine_done',code))
                finally:job.unlink(missing_ok=True)
        self.launch(work)
    def stop(self):
        if not self.busy:return
        self.cancelled=True
        if self.ocr_control:
            try:escrever_json_atomico(self.ocr_control,{'state':'stop'});self.status.set('Parando OCR após a página atual…');self.pause_btn.configure(state='disabled');return
            except OSError:pass
        with self.proc_lock:
            p=self.proc
            if p and p.poll() is None:
                if os.name=='nt':subprocess.Popen(['taskkill','/PID',str(p.pid),'/T','/F'],creationflags=flags(),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                else:p.terminate()
        self.status.set('Interrompendo…')
    def poll(self):
        try:
            while True:
                kind,data=self.q.get_nowait()
                if kind=='log':
                    line=str(data);self.set_text(self.log,line+'\n',True)
                    if self.current_kind=='legacy':
                        match=re.match(r'^\s*\[\s*(\d+)\s*/\s*(\d+)\]\s*(.*)',line)
                        if match:
                            i,n,detail=match.groups();self.progress.set(min(100,100*int(i)/max(1,int(n))));self.status.set(f'{self.current_action} · {i}/{n}');tag='error' if 'ERRO' in detail else 'warning' if 'OCR' in detail or 'AVISO' in detail else 'ok';self.failed+=int(tag=='error');self.activity_row(detail.split(' ... ')[0],'Erro' if tag=='error' else 'Atenção' if tag=='warning' else 'Processado',detail,tag)
                elif kind=='event':
                    event=data.get('kind');self.set_text(self.log,f"{data.get('engine','')} · {data.get('source','')} · {data.get('status',event)} {data.get('message','')} {'; '.join(data.get('warnings',[]))}\n",True)
                    if event=='start':self.status.set(f"{ENGINES[data['engine']][0]}: {data['source']} ({data['index']}/{data['total']})")
                    elif event in ('result','error'):
                        self.completed+=1;self.failed+=int(event=='error');self.progress.set(100*self.completed/max(self.total,1));tag='error' if event=='error' else 'warning' if data.get('status')=='Revisar' else 'ok';self.activity_row(data.get('source',''),data.get('status','Erro'),data.get('engine','')+' · '+data.get('message',''),tag)
                    elif event=='fatal':self.failed+=1
                    elif event=='ocr_total':self.total=max(1,data['total']);self.completed=data.get('done',0);self.progress.set(100*self.completed/self.total)
                    elif event=='ocr_start':self.status.set('OCR: '+data['source'])
                    elif event=='ocr_page':
                        if not self.ocr_paused and not self.cancelled:self.status.set(f"OCR: {data['source']} · página {data['page']}/{data['pages']}")
                        self.progress.set(min(100,100*(self.completed+data['page']/max(1,data['pages']))/max(1,self.total)))
                    elif event=='ocr_result':
                        self.completed+=1; self.failed+=int(data.get('status')=='Erro');self.progress.set(100*self.completed/max(1,self.total));self.activity_row(data['source'],data['status'],data.get('message',''),'ok' if data['status']=='OK' else 'warning' if data['status']=='Ignorado' else 'error')
                elif kind=='install_step':self.completed+=1;self.failed+=int(data!=0);self.progress.set(100*self.completed/max(self.total,1))
                elif kind=='engine_done' and data!=0 and self.failed==0:self.failed+=1
                elif kind=='legacy_done':
                    if not self.ocr_control:self.completed=1;self.failed=max(self.failed,int(data!=0));self.progress.set(100)
                    elif data!=0 and not self.cancelled and not self.failed:self.failed+=1
                elif kind=='failed':self.failed+=data
                elif kind=='done':
                    self.ocr_control=None;self.ocr_paused=False;self.pause_btn.configure(text='Pausar OCR');self.set_busy(False);self.refresh_engines()
                    if self.current_kind=='legacy':
                        if self.folder.get().strip() and Path(self.folder.get()).is_dir():self.scan()
                    else:self.load_results()
                    self.status.set('Interrompido. Resultados concluídos foram preservados.' if self.cancelled else f'Finalizado: {self.completed}/{self.total} etapas respondidas · {self.failed} falhas.')
                    if self.current_kind=='conversion' and not self.cancelled and self.records:self.show_page('results')
        except queue.Empty:pass
        self.root.after(100,self.poll)

    def load_results(self):
        self.records.clear();self.result_tree.delete(*self.result_tree.get_children()) if self.result_tree.get_children() else None;self.set_text(self.preview_text,'')
        if not self.folder.get().strip() or not Path(self.folder.get()).is_dir():self.metric_results.set('0');return
        for idx,r in enumerate(read_results(self.folder.get())):
            iid=str(idx);self.records[iid]=r;self.result_tree.insert('', 'end',iid=iid,values=(r['source'],ENGINES[r['engine']][0],r['status'],r.get('pages') or '—'),tags=(r['status'],))
        self.metric_results.set(str(len(self.records)))
    def preview(self,_=None):
        items=self.result_tree.selection();r=self.records.get(items[0]) if items else None
        if r:
            try:
                with open(r['path'],encoding='utf-8') as f: text=f.read(30000)
                self.set_text(self.preview_text,'\n'.join(r.get('warnings',[]))+'\n\n'+text if r.get('warnings') else text)
            except OSError as exc:self.set_text(self.preview_text,str(exc))
    def publish_selected(self):
        if self.busy:return
        records=[self.records[i] for i in self.result_tree.selection() if i in self.records]
        if not records:messagebox.showinfo('Publicar','Selecione um ou mais resultados na tabela.');return
        if len({r['source'] for r in records})!=len(records):messagebox.showwarning('Publicar','Selecione apenas uma versão por PDF.');return
        if not messagebox.askyesno('Publicar','Copiar versões selecionadas para MARKDOWN, sem sobrescrever arquivos existentes?'):return
        ok=0; errors=[]
        for r in records:
            try:publish(self.folder.get(),r);ok+=1
            except Exception as exc:errors.append(f"{r['source']}: {exc}")
        messagebox.showinfo('Publicação',f'{ok} publicado(s). {len(errors)} não publicado(s).\n'+'\n'.join(errors[:8]))
    def open_path(self,p):
        if Path(p).exists():os.startfile(str(p))
        else:messagebox.showinfo('Abrir','O caminho ainda não existe.')
    def open_selected_pdf(self):
        items=self.docs.selection()
        if items:self.open_path(self.files[items[0]])
    def open_bundle(self):
        items=self.result_tree.selection()
        if items:self.open_path(self.records[items[0]]['bundle'])
    def open_results(self):
        if self.folder.get():self.open_path(result_root(self.folder.get()))
    def legacy_python(self):
        py=python_for('legado');site=py.parent.parent/'Lib'/'site-packages';old_site=BASE/'.venv'/'Lib'/'site-packages'
        if py.is_file() and (site/'fitz').is_dir():return py,{}
        py=Path(sys.executable).with_name('python.exe') if os.name=='nt' else Path(sys.executable)
        return py,{'PYTHONPATH':str(old_site)} if (old_site/'fitz').is_dir() else {}

    def run_action(self,key):
        if self.busy:return
        action=BY_KEY[key];base=Path(self.folder.get()).resolve() if self.folder.get().strip() else None
        if action.mode!='query' and (base is None or not base.is_dir() or base==BASE.resolve()):
            messagebox.showwarning('Biblioteca','Escolha uma biblioteca válida diferente da pasta do programa.');return
        simulation=self.simulation.get();staging=None;remote=self.remote_answer.get() if action.mode=='query' else False
        if action.mode=='staging':
            staging=filedialog.askdirectory(title='Escolha a pasta de origem')
            if not staging:return
        if action.mode=='ocr' and not (base/'_ocr_fila.json').is_file():
            if messagebox.askyesno('OCR','A fila de OCR não existe. Auditar a biblioteca agora?'):self.run_action('audit')
            return
        if action.mode=='query' and remote:
            if not messagebox.askyesno('API externa','A pergunta e trechos recuperados serão enviados à API Anthropic. Continuar?'):return
        confirm=action.confirm and not (action.mode in ('simulate','undo') and simulation)
        if confirm and not messagebox.askyesno('Confirmar operação',action.confirm+'\n\nConfira o backup e o destino antes de prosseguir.'):return
        if action.mode=='ocr':
            folder=BASE/'.runtime'/'jobs';folder.mkdir(parents=True,exist_ok=True);self.ocr_control=folder/('ocr-'+uuid.uuid4().hex+'.json');escrever_json_atomico(self.ocr_control,{'state':'run'});self.ocr_paused=False
        try:args=command_args(action,base or BASE,simulation=simulation,all_titles=self.all_titles.get(),staging=staging,question=self.question.get(),remote=remote,control=self.ocr_control)
        except ValueError as exc:messagebox.showwarning(action.label,str(exc));return
        py,env=self.legacy_python();cmd=[str(py),'-u',str(SRC/action.script),*args]
        self.current_kind='legacy';self.current_action=action.label;self.task_label.set(action.label+(' · simulação' if simulation and action.mode in ('simulate','undo') else ''));self.status.set('Executando: '+action.label);self.show_page('activity');self.total=1;control=self.ocr_control
        def work():
            try:
                code=self.spawn(cmd,env);self.q.put(('legacy_done',code))
            finally:
                if control:control.unlink(missing_ok=True)
        self.launch(work)

    def toggle_ocr_pause(self):
        if not self.busy or not self.ocr_control or not self.ocr_control.exists() or self.cancelled:return
        self.ocr_paused=not self.ocr_paused
        escrever_json_atomico(self.ocr_control,{'state':'pause' if self.ocr_paused else 'run'})
        self.pause_btn.configure(text='Retomar OCR' if self.ocr_paused else 'Pausar OCR');self.status.set('Pausa solicitada; aguarde a página atual.' if self.ocr_paused else 'OCR retomado.')

    def activity_row(self,doc,state,detail,tag=''):
        self.activity_tree.insert('','end',values=(doc,state,detail),tags=(tag,));children=self.activity_tree.get_children();self.activity_tree.see(children[-1])

    def close(self):
        if self.busy:
            if not messagebox.askyesno('Sair','Interromper a tarefa atual e fechar?'):return
            self.stop();self.root.after(300,self.wait_close);return
        self.root.destroy()
    def wait_close(self):
        if self.busy:self.root.after(300,self.wait_close)
        else:self.root.destroy()

if __name__=='__main__':
    root=tk.Tk();App(root);root.mainloop()
