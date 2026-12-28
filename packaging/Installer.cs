using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("DocForge Desktop Setup")]
[assembly: AssemblyDescription("Instalador por usuário do DocForge Desktop")]
[assembly: AssemblyVersion("2.0.0.0")]
[assembly: AssemblyFileVersion("2.0.0.0")]
[assembly: AssemblyInformationalVersion("2.0.0-beta.1")]

internal static class Setup {
    internal const string Version = "2.0.0-beta.1";
    internal const string Product = "DocForge Desktop";
    internal const string UninstallKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\DocForgeDesktop";
    internal const string Marker = ".docforge-installed";
    internal static readonly string Root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", Product);
    internal static string Self { get { return Assembly.GetExecutingAssembly().Location; } }
    internal static string Quote(string x) { return "\"" + x + "\""; }
    internal static string DesktopLink { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), Product + ".lnk"); } }
    internal static string MenuLink { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), Product + ".lnk"); } }

    [STAThread]
    private static int Main(string[] args) {
        Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
        try {
            if (args.Length == 2 && args[0] == "--extract-test") {
                string destination = Path.GetFullPath(args[1]);
                if (Directory.Exists(destination) || File.Exists(destination)) throw new IOException("A pasta de teste já existe.");
                Directory.CreateDirectory(destination); Extract(destination); return 0;
            }
            if (args.Length == 2 && args[0] == "--shortcut-test") {
                string destination=Path.GetFullPath(args[1]);
                if (!Directory.Exists(destination)) return 2;
                string python=FindPython(); if (python==null) return 3;
                string link=Path.Combine(destination,"DocForge-test.lnk");
                if (File.Exists(link)) return 4;
                Task.Run(()=>Shortcut(link,Path.Combine(Path.GetDirectoryName(python),"pythonw.exe"),Quote(Path.Combine(destination,"app.py")),Path.Combine(destination,"assets","docforge.ico"),destination)).Wait();
                return File.Exists(link)?0:5;
            }
            if (args.Length == 1 && args[0] == "--uninstall") {
                if (MessageBox.Show("Remover o DocForge Desktop? Os ambientes, modelos, preferências e documentos serão preservados.", Product, MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) != DialogResult.Yes) return 0;
                string copy = Path.Combine(Path.GetTempPath(), "DocForge-uninstall-" + Guid.NewGuid().ToString("N") + ".exe");
                File.Copy(Self, copy); Process.Start(new ProcessStartInfo(copy, "--uninstall-worker " + Process.GetCurrentProcess().Id) {UseShellExecute=false}); return 0;
            }
            if (args.Length == 2 && args[0] == "--uninstall-worker") {
                // Wait for the installed executable to exit before removing it.
                try { using (Process p=Process.GetProcessById(Int32.Parse(args[1]))) { if (!p.WaitForExit(10000)) throw new IOException("Feche o instalador e tente novamente."); } } catch (ArgumentException) { }
                RemoveInstalled(); MessageBox.Show("Aplicação removida. Ambientes, modelos e arquivos pessoais preservados.", Product, MessageBoxButtons.OK, MessageBoxIcon.Information); return 0;
            }
            if (args.Length != 0) return 2;
            Application.Run(new InstallerForm()); return 0;
        } catch (Exception ex) {
            // Extraction smoke-test must be noninteractive on failure.
            if (args.Length > 0 && (args[0] == "--extract-test" || args[0] == "--shortcut-test")) return 1;
            MessageBox.Show(ex.Message, Product, MessageBoxButtons.OK, MessageBoxIcon.Error); return 1;
        }
    }

    internal static void AssertSafe(string basePath, string target) {
        string root=Path.GetFullPath(basePath).TrimEnd(Path.DirectorySeparatorChar);
        string full=Path.GetFullPath(target);
        if (!full.StartsWith(root+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase) && !String.Equals(root,full,StringComparison.OrdinalIgnoreCase)) throw new IOException("Caminho fora do destino: " + full);
        for (string current=full; current!=null; current=Path.GetDirectoryName(current)) {
            if (File.Exists(current) || Directory.Exists(current)) {
                if ((File.GetAttributes(current)&FileAttributes.ReparsePoint)!=0) throw new IOException("Destino contém um link ou ponto de junção: " + current);
            }
            if (String.Equals(current,root,StringComparison.OrdinalIgnoreCase)) break;
        }
    }
    private static ZipArchive Payload() { return new ZipArchive(Assembly.GetExecutingAssembly().GetManifestResourceStream("DocForge.Payload"), ZipArchiveMode.Read); }
    internal static List<string> Entries() { using (ZipArchive zip=Payload()) return zip.Entries.Where(x=>!String.IsNullOrEmpty(x.Name)).Select(x=>x.FullName).ToList(); }
    internal static string ReadLicense() { using (ZipArchive zip=Payload()) using (StreamReader reader=new StreamReader(zip.GetEntry("LICENSE").Open())) return reader.ReadToEnd(); }
    internal static void Extract(string destination) {
        using (ZipArchive zip=Payload()) {
            foreach (ZipArchiveEntry entry in zip.Entries) {
                if (String.IsNullOrEmpty(entry.Name)) continue;
                string path=Path.GetFullPath(Path.Combine(destination,entry.FullName)); AssertSafe(destination,path);
                Directory.CreateDirectory(Path.GetDirectoryName(path)); entry.ExtractToFile(path,true);
            }
        }
    }

    internal static string FindPython() {
        List<string> candidates=new List<string>();
        foreach (RegistryKey hive in new[]{Registry.CurrentUser,Registry.LocalMachine}) {
            foreach (string version in new[]{"3.13","3.12"}) {
                using (RegistryKey key=hive.OpenSubKey(@"Software\Python\PythonCore\"+version+@"\InstallPath")) {
                    if (key==null) continue;
                    string exe=key.GetValue("ExecutablePath") as string;
                    string dir=key.GetValue(null) as string;
                    if (!String.IsNullOrEmpty(exe)) candidates.Add(exe);
                    if (!String.IsNullOrEmpty(dir)) candidates.Add(Path.Combine(dir,"python.exe"));
                }
            }
        }
        foreach (string dir in (Environment.GetEnvironmentVariable("PATH")??"").Split(';')) {
            if (String.IsNullOrWhiteSpace(dir) || dir.IndexOf("WindowsApps",StringComparison.OrdinalIgnoreCase)>=0) continue;
            try { if (Path.IsPathRooted(dir.Trim('"'))) candidates.Add(Path.Combine(dir.Trim('"'),"python.exe")); } catch (ArgumentException) { }
        }
        foreach (string ver in new[]{"313","312"}) candidates.Add(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","Python","Python"+ver,"python.exe"));
        foreach (string exe in candidates.Distinct(StringComparer.OrdinalIgnoreCase)) {
            if (!File.Exists(exe) || !File.Exists(Path.Combine(Path.GetDirectoryName(exe),"pythonw.exe"))) continue;
            try {
                ProcessStartInfo info=new ProcessStartInfo(exe,"-I -c \"import sys,struct,tkinter,venv,ensurepip; sys.exit(0 if sys.version_info[:2] in ((3,12),(3,13)) and struct.calcsize('P') == 8 else 1)\"") {UseShellExecute=false,CreateNoWindow=true};
                using (Process p=Process.Start(info)) { if (p.WaitForExit(8000) && p.ExitCode==0) return Path.GetFullPath(exe); }
            } catch (Exception) { }
        }
        return null;
    }
    internal static bool InstallPython() {
        try {
            using (Process p=Process.Start(new ProcessStartInfo("winget.exe", "install --id Python.Python.3.13 --exact --source winget --scope user --accept-package-agreements --accept-source-agreements") {UseShellExecute=true,WindowStyle=ProcessWindowStyle.Normal})) { p.WaitForExit(); return p.ExitCode==0; }
        } catch (Exception) { return false; }
    }

    private static void Shortcut(string path, string python, string arguments, string icon, string workingDirectory) {
        Type type=Type.GetTypeFromProgID("WScript.Shell");
        if (type==null) throw new InvalidOperationException("Windows Script Host não disponível.");
        dynamic shell=Activator.CreateInstance(type); dynamic link=shell.CreateShortcut(path);
        link.TargetPath=python; link.Arguments=arguments; link.WorkingDirectory=workingDirectory; link.IconLocation=icon; link.Description=Product; link.Save();
    }
    private static bool OwnShortcut(string path) {
        if (!File.Exists(path)) return false;
        Type type=Type.GetTypeFromProgID("WScript.Shell"); if(type==null) return false;
        dynamic shell=Activator.CreateInstance(type); dynamic link=shell.CreateShortcut(path);
        string arguments=link.Arguments; string working=link.WorkingDirectory;
        return String.Equals(arguments,Quote(Path.Combine(Root,"app.py")),StringComparison.OrdinalIgnoreCase) && String.Equals(working,Root,StringComparison.OrdinalIgnoreCase);
    }
    internal static void Install(string python, bool desktop) {
        if (Directory.Exists(Root) && Directory.EnumerateFileSystemEntries(Root).Any() && !File.Exists(Path.Combine(Root,Marker))) throw new IOException("O destino já contém arquivos não gerenciados pelo instalador. Escolha outra instalação ou mova-os manualmente.");
        if (File.Exists(MenuLink) && !OwnShortcut(MenuLink)) throw new IOException("Já existe um atalho com esse nome no Menu Iniciar.");
        if (desktop && File.Exists(DesktopLink) && !OwnShortcut(DesktopLink)) throw new IOException("Já existe um atalho com esse nome na Área de Trabalho.");
        AssertSafe(Root,Root); Directory.CreateDirectory(Root);
        string marker=Path.Combine(Root,Marker); AssertSafe(Root,marker); File.WriteAllText(marker,Product);
        Extract(Root);
        string setup=Path.Combine(Root,"DocForgeSetup.exe"); AssertSafe(Root,setup);
        if (!String.Equals(Self,setup,StringComparison.OrdinalIgnoreCase)) File.Copy(Self,setup,true);
        string pythonw=Path.Combine(Path.GetDirectoryName(python),"pythonw.exe");
        string icon=Path.Combine(Root,"assets","docforge.ico");
        Shortcut(MenuLink,pythonw,Quote(Path.Combine(Root,"app.py")),icon,Root);
        if (desktop) Shortcut(DesktopLink,pythonw,Quote(Path.Combine(Root,"app.py")),icon,Root);
        using (RegistryKey key=Registry.CurrentUser.CreateSubKey(UninstallKey)) {
            key.SetValue("DisplayName",Product); key.SetValue("DisplayVersion",Version);
            key.SetValue("Publisher","DocForge Desktop contributors"); key.SetValue("InstallLocation",Root);
            key.SetValue("DisplayIcon",icon); key.SetValue("UninstallString",Quote(setup)+" --uninstall");
            key.SetValue("NoModify",1,RegistryValueKind.DWord); key.SetValue("NoRepair",1,RegistryValueKind.DWord);
        }
    }
    internal static void RemoveInstalled() {
        if (!File.Exists(Path.Combine(Root,Marker))) throw new IOException("Instalação gerenciada não localizada.");
        AssertSafe(Root,Root);
        List<string> files=Entries(); files.Add("DocForgeSetup.exe");
        foreach (string name in files) { string path=Path.Combine(Root,name); AssertSafe(Root,path); if (File.Exists(path)) File.Delete(path); }
        foreach(string name in new[]{"docs","packaging","assets","src"}) { string dir=Path.Combine(Root,name); AssertSafe(Root,dir); if (Directory.Exists(dir)&&!Directory.EnumerateFileSystemEntries(dir).Any()) Directory.Delete(dir); }
        foreach(string link in new[]{MenuLink,DesktopLink}) { if (OwnShortcut(link)) File.Delete(link); }
        Registry.CurrentUser.DeleteSubKeyTree(UninstallKey,false);
        File.Delete(Path.Combine(Root,Marker));
        if (!Directory.EnumerateFileSystemEntries(Root).Any()) Directory.Delete(Root);
    }
}

internal sealed class InstallerForm : Form {
    private readonly Button install, cancel, license;
    private readonly CheckBox shortcut;
    private readonly Label status;
    private readonly ProgressBar progress;
    private bool working;
    public InstallerForm() {
        Text=Setup.Product+" — Instalação"; Size=new Size(620,410); MinimumSize=new Size(620,410); StartPosition=FormStartPosition.CenterScreen; FormBorderStyle=FormBorderStyle.FixedDialog; MaximizeBox=false; MinimizeBox=false;
        Icon=Icon.ExtractAssociatedIcon(Setup.Self); Font=new Font("Segoe UI",10); BackColor=Color.FromArgb(245,247,250);
        Panel header=new Panel{Dock=DockStyle.Top,Height=100,BackColor=Color.FromArgb(22,30,41)}; Controls.Add(header);
        PictureBox emblem=new PictureBox{Left=24,Top=22,Width=52,Height=52,Image=Icon.ToBitmap(),SizeMode=PictureBoxSizeMode.StretchImage}; header.Controls.Add(emblem);
        header.Controls.Add(new Label{Left=92,Top=19,Width=480,Height=35,Text=Setup.Product,ForeColor=Color.White,Font=new Font("Segoe UI Semibold",22)});
        header.Controls.Add(new Label{Left=94,Top=55,Width=480,Height=24,Text="Instalação para Windows • "+Setup.Version,ForeColor=Color.FromArgb(240,183,111)});
        Controls.Add(new Label{Left=26,Top=122,Width=550,Height=55,Text="Instale o aplicativo para o usuário atual. Os motores de conversão são baixados posteriormente, pela própria interface."});
        Controls.Add(new Label{Left=26,Top=182,Width=550,Height=38,Text="Destino: "+Setup.Root,ForeColor=Color.DimGray});
        shortcut=new CheckBox{Left=26,Top=224,Width=490,Height=30,Text="Criar atalho na Área de Trabalho",Checked=true}; Controls.Add(shortcut);
        status=new Label{Left=26,Top=266,Width=550,Height=24,Text="Pronto para instalar."}; Controls.Add(status);
        progress=new ProgressBar{Left=26,Top=291,Width=550,Height=8,Style=ProgressBarStyle.Blocks}; Controls.Add(progress);
        license=new Button{Left=26,Top=317,Width=115,Height=35,Text="Licença AGPL"}; license.Click+=(s,e)=>ShowLicense(); Controls.Add(license);
        cancel=new Button{Left=352,Top=317,Width=105,Height=35,Text="Cancelar"}; cancel.Click+=(s,e)=>Close(); Controls.Add(cancel);
        install=new Button{Left=465,Top=317,Width=111,Height=35,Text="Instalar",BackColor=Color.FromArgb(240,183,111),FlatStyle=FlatStyle.Flat}; install.Click+=InstallClicked; Controls.Add(install);
        AcceptButton=install; CancelButton=cancel;
        FormClosing+=(s,e)=>{if(working)e.Cancel=true;};
    }
    private void ShowLicense() { using(Form dialog=new Form{Text="GNU AGPL v3",Size=new Size(780,550),StartPosition=FormStartPosition.CenterParent}) { dialog.Controls.Add(new TextBox{Dock=DockStyle.Fill,Multiline=true,ReadOnly=true,ScrollBars=ScrollBars.Both,WordWrap=true,Text=Setup.ReadLicense(),Font=new Font("Consolas",10)}); dialog.ShowDialog(this); } }
    private async void InstallClicked(object sender, EventArgs args) {
        working=true; install.Enabled=false; cancel.Enabled=false; license.Enabled=false; shortcut.Enabled=false; progress.Style=ProgressBarStyle.Marquee;
        try {
            status.Text="Verificando o Python instalado..."; string python=await Task.Run(()=>Setup.FindPython());
            if (python==null) {
                if (MessageBox.Show(this,"É necessário Python 3.12 ou 3.13 de 64 bits. Autoriza instalar o Python 3.13 pelo WinGet?",Setup.Product,MessageBoxButtons.YesNo,MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)!=DialogResult.Yes) return;
                status.Text="Instalando o Python pelo WinGet...";
                bool ok=await Task.Run(()=>Setup.InstallPython());
                if (ok) python=await Task.Run(()=>Setup.FindPython());
                if (python==null) { MessageBox.Show(this,"Não foi possível instalar ou localizar o Python. Instale Python 3.13 (64 bits) no site oficial python.org/downloads/windows e execute novamente.",Setup.Product,MessageBoxButtons.OK,MessageBoxIcon.Warning); return; }
            }
            status.Text="Copiando a aplicação e criando atalhos..."; bool desktop=shortcut.Checked;
            await Task.Run(()=>Setup.Install(python,desktop));
            status.Text="Instalação concluída."; progress.Style=ProgressBarStyle.Blocks; progress.Value=100;
            if(MessageBox.Show(this,"Instalação concluída. Deseja abrir o DocForge Desktop agora?",Setup.Product,MessageBoxButtons.YesNo,MessageBoxIcon.Information)==DialogResult.Yes) Process.Start(new ProcessStartInfo(Setup.MenuLink){UseShellExecute=true});
            working=false; Close();
        } catch(Exception ex) { status.Text="Não foi possível concluir a instalação."; MessageBox.Show(this,ex.Message,Setup.Product,MessageBoxButtons.OK,MessageBoxIcon.Error); }
        finally { if(!IsDisposed) { working=false; install.Enabled=true; cancel.Enabled=true; license.Enabled=true; shortcut.Enabled=true; progress.Style=ProgressBarStyle.Blocks; } }
    }
}
