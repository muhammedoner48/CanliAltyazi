using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Threading.Tasks;
using System.Windows.Forms;

internal static class Launcher
{
    static void Unpack(string folder)
    {
        string temp = Path.Combine(Path.GetDirectoryName(folder), Path.GetRandomFileName());
        try
        {
            ZipFile.ExtractToDirectory(Application.ExecutablePath, temp);
            try { Directory.Move(temp, folder); }
            catch (IOException) { if (!Directory.Exists(folder)) throw; }
        }
        finally
        {
            if (Directory.Exists(temp)) Directory.Delete(temp, true);
        }
    }

    [STAThread]
    static int Main(string[] args)
    {
        string folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "CanliAltyazi", "runtime", typeof(Launcher).Module.ModuleVersionId.ToString("N"));
        try
        {
            if (!Directory.Exists(folder))
            {
                using (var window = new Form {
                    Text = "Canlı Altyazı • İlk açılış hazırlanıyor…",
                    Width = 420, Height = 90, ControlBox = false,
                    FormBorderStyle = FormBorderStyle.FixedDialog,
                    StartPosition = FormStartPosition.CenterScreen
                })
                {
                    window.Controls.Add(new ProgressBar { Dock = DockStyle.Fill, Style = ProgressBarStyle.Marquee });
                    var task = Task.Run(() => Unpack(folder));
                    window.Show();
                    while (!task.IsCompleted) { Application.DoEvents(); System.Threading.Thread.Sleep(40); }
                    task.GetAwaiter().GetResult();
                }
            }
            string python = Path.Combine(folder, "python.exe");
            if (!File.Exists(python) || !File.Exists(Path.Combine(folder, "main.py")))
                throw new FileNotFoundException("Önbellek eksik. Bu klasörü kaldırıp yeniden açın:\n" + folder);
            if (args.Length == 1 && args[0] == "--prepare") return 0;

            var info = new ProcessStartInfo(python, "-B -X utf8 main.py") {
                WorkingDirectory = folder,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardError = true,
                StandardErrorEncoding = System.Text.Encoding.UTF8
            };
            using (var child = Process.Start(info))
            {
                string error = child.StandardError.ReadToEnd();
                child.WaitForExit();
                if (child.ExitCode == 0) return 0;
                if (error.Length > 1500) error = error.Substring(error.Length - 1500);
                throw new Exception("Uygulama kapandı (" + child.ExitCode + ").\n" + error);
            }
        }
        catch (Exception ex)
        {
            MessageBox.Show(ex.Message, "Canlı Altyazı", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
