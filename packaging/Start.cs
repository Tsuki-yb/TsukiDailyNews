using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
using System.Reflection;
[assembly: AssemblyTitle("月见 · TsukiDailyNews")]
[assembly: AssemblyProduct("TsukiDailyNews")]
[assembly: AssemblyVersion("4.4.0.0")]
class Start {
 [STAThread] static int Main(string[] args) {
  try {
   string root=AppDomain.CurrentDomain.BaseDirectory;
   string option="";
   if(args.Length>0 && (args[0]=="--daily" || args[0]=="--smoke" || args[0]=="--wizard-test")) option=" "+args[0];
   var psi=new ProcessStartInfo(Path.Combine(root,@"runtime\pythonw.exe"),"-X utf8 -B \""+Path.Combine(root,@"app\portable_main.py")+"\""+option);
   psi.WorkingDirectory=root;psi.UseShellExecute=false;psi.CreateNoWindow=true;
   psi.EnvironmentVariables["DAILYNEWS_HOME"]=root;
   var p=Process.Start(psi);
   if(option.Length>0){p.WaitForExit();return p.ExitCode;}
   return 0;
  } catch(Exception e){if(args.Length==0)MessageBox.Show(e.Message,"月见 · TsukiDailyNews 启动失败");return 1;}
 }
}
