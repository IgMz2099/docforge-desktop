"""Build a compact Windows installer from the reviewed source allowlist."""
from pathlib import Path
import hashlib
import os
import struct
import subprocess
import sys
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'dist'
VERSION = '2.0.0-beta.1'

# Explicit list: never package library contents, credentials, caches or environments.
APP_FILES = '''app.py instalar_motores.py validar_motores.py requirements.txt requirements-dev.txt requirements-rag.txt LICENSE README.md README.en.md CHANGELOG.md SECURITY.md CONTRIBUTING.md CODE_OF_CONDUCT.md assets/docforge.ico instalar_v2.bat validar_v2.bat painel.bat'''.split()
APP_FILES += ['src/__init__.py']
APP_FILES += ['src/' + name for name in '''app.py visual_theme.py legacy_actions.py motores.py motor_worker.py instalar_motores.py validar_motores.py _utils.py auditoria.py certificar_corpus.py consolidar.py converter.py desfazer_renomeacoes.py limpar_duplicatas.py limpar_pdfs_duplicados.py manifesto.py metadados.py ocr_cli.py ocr_core.py organizar.py qualidade.py rag_indexar.py rag_perguntar.py refazer_ocr.py renomear_titulo.py separar_md.py verificar.py'''.split()]
DOC_FILES = ['docs/' + name for name in ('GUIA_USUARIO.md','ARQUITETURA.md','FERRAMENTAS_LEGADAS.md','PRIVACIDADE.md','LICENCAS_DEPENDENCIAS.md','ROADMAP.md','PUBLICACAO_GITHUB.md','INSTALADOR_WINDOWS.md')]
SOURCE_FILES = ['packaging/build_installer.py','packaging/Installer.cs','packaging/installer.manifest']


def png(size):
    # Original icon: stylised document and Markdown arrow, antialiased at 4x.
    def inside_polygon(x,y,pts):
        inside=False
        for (x1,y1),(x2,y2) in zip(pts,pts[1:]+pts[:1]):
            if (y1>y)!=(y2>y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1: inside=not inside
        return inside
    def pixel(x,y):
        # Coordinates in a 64 x 64 design space.
        cx=max(10,min(x,54)); cy=max(10,min(y,54))
        if (x-cx)**2+(y-cy)**2>100:return (0,0,0,0)
        if inside_polygon(x,y,[(17,9),(39,9),(50,20),(50,53),(17,53)]):
            if inside_polygon(x,y,[(39,9),(39,21),(50,21)]):return (178,127,68,255)
            if 23<x<44 and 27<y<30:return (32,44,57,255)
            if 23<x<38 and 34<y<37:return (32,44,57,255)
            return (240,183,111,255)
        return (22,30,41,255)
    rows=[]
    for j in range(size):
        row=bytearray([0])
        for i in range(size):
            samples=[pixel((i+(a+.5)/3)*64/size,(j+(b+.5)/3)*64/size) for a in range(3) for b in range(3)]
            alpha=sum(p[3] for p in samples); n=max(1,alpha)
            row.extend([round(sum(p[c]*p[3] for p in samples)/n) for c in range(3)]+[round(alpha/9)])
        rows.append(row)
    def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(rows),9))+chunk(b'IEND',b'')


def create_icon(path):
    sizes=[16,24,32,48,64,128,256]; images=[png(n) for n in sizes]; offset=6+16*len(images)
    entries=[]
    for n,img in zip(sizes,images):
        entries.append(struct.pack('<BBBBHHII',n%256,n%256,0,0,1,32,len(img),offset));offset+=len(img)
    path.write_bytes(struct.pack('<HHH',0,1,len(images))+b''.join(entries)+b''.join(images))


def main():
    OUT.mkdir(exist_ok=True); create_icon(ROOT/'assets'/'docforge.ico')
    files=APP_FILES+DOC_FILES+SOURCE_FILES
    build=ROOT/'.runtime'/'build'
    build.mkdir(parents=True,exist_ok=True)
    payload=build/'payload.zip'
    with zipfile.ZipFile(payload,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name in sorted(files):
            source=ROOT/name
            if not source.is_file() or source.is_symlink():raise RuntimeError(f'Arquivo ausente/inválido: {name}')
            archive.write(source,name)
    compiler=Path(os.environ.get('WINDIR',r'C:\Windows'))/'Microsoft.NET'/'Framework64'/'v4.0.30319'/'csc.exe'
    if not compiler.is_file():raise RuntimeError('Compilador .NET Framework (csc.exe) não localizado.')
    target=OUT/f'DocForge-Desktop-{VERSION}-Setup.exe'
    cmd=[str(compiler),'/nologo','/target:winexe','/optimize+','/platform:anycpu',f'/out:{target}',f'/win32icon:{ROOT/"assets"/"docforge.ico"}',f'/win32manifest:{ROOT/"packaging/installer.manifest"}',f'/resource:{payload},DocForge.Payload','/reference:System.Windows.Forms.dll','/reference:System.Drawing.dll','/reference:System.IO.Compression.dll','/reference:System.IO.Compression.FileSystem.dll','/reference:Microsoft.CSharp.dll',str(ROOT/'packaging/Installer.cs')]
    subprocess.run(cmd,check=True)
    checksum=hashlib.file_digest(target.open('rb'),'sha256').hexdigest()
    (OUT/(target.name+'.sha256')).write_text(f'{checksum}  {target.name}\n',encoding='ascii')
    print(f'{target}\n{target.stat().st_size:,} bytes\nSHA256: {checksum}')


if __name__=='__main__':main()
