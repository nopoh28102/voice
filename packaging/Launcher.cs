using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
using System.Text;

static class Launcher {
    [STAThread]
    public static int Main() {
        string root=AppDomain.CurrentDomain.BaseDirectory;
        string python=Path.Combine(root,"runtime","python.exe");
        string folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"VoiceBridge");
        Directory.CreateDirectory(folder);
        string log=Path.Combine(folder,"launcher.log");
        try {
            if (!File.Exists(python)) throw new Exception("Embedded Python runtime is missing. Reinstall Voice Bridge.");
            var info=new ProcessStartInfo(python,"-m voiceapp.app");
            info.WorkingDirectory=root;
            info.UseShellExecute=false;
            info.CreateNoWindow=true;
            info.RedirectStandardOutput=true;
            info.RedirectStandardError=true;
            info.StandardOutputEncoding=Encoding.UTF8;
            info.StandardErrorEncoding=Encoding.UTF8;
            info.EnvironmentVariables["PYTHONUTF8"]="1";
            info.EnvironmentVariables["PYTHONNOUSERSITE"]="1";
            // Discard inherited configuration which could override bundled Python.
            info.EnvironmentVariables.Remove("PYTHONHOME");
            info.EnvironmentVariables.Remove("PYTHONPATH");
            using (var p=new Process()) {
                p.StartInfo=info;
                using(var writer=new StreamWriter(log,false,Encoding.UTF8)) {
                    object gate=new object();
                    DataReceivedEventHandler handler=(sender,e)=>{if(e.Data!=null){lock(gate){writer.WriteLine(e.Data);writer.Flush();}}};
                    p.OutputDataReceived+=handler;
                    p.ErrorDataReceived+=handler;
                    p.Start();
                    p.BeginOutputReadLine();p.BeginErrorReadLine();p.WaitForExit();
                    if(p.ExitCode!=0)MessageBox.Show("Voice Bridge could not start. Details: "+log,"Voice Bridge",MessageBoxButtons.OK,MessageBoxIcon.Error);
                    return p.ExitCode;
                }
            }
        } catch(Exception ex) {
            File.WriteAllText(log,ex.ToString());
            MessageBox.Show(ex.Message+"\n"+log,"Voice Bridge",MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        }
    }
}
