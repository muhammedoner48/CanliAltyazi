using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

internal static class Launcher
{
    [STAThread]
    static int Main()
    {
        string folder = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "_runtime");
        string python = Path.Combine(folder, "python.exe");
        try
        {
            if (!File.Exists(python) || !File.Exists(Path.Combine(folder, "main.py")))
                throw new FileNotFoundException("EXE ile _runtime klasörünü birlikte taşıyın.");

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
