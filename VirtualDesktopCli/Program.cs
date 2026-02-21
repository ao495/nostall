using System;
using System.Reflection;
using VirtualDesktop;

class Program
{
    [STAThread]
    static void Main(string[] args)
    {
        if (args.Length == 0)
        {
            Console.WriteLine("Usage: VirtualDesktopCli.exe [create|next|prev|remove]");
            return;
        }

        switch (args[0].ToLowerInvariant())
        {
            case "create":
                HandleCreate();
                break;
            case "next":
                HandleNext();
                break;
            case "prev":
                HandlePrev();
                break;
            case "remove":
                HandleRemove();
                break;
            default:
                Console.WriteLine("Unknown command: {0}", args[0]);
                break;
        }
    }

    [STAThread]
    static void HandleCreate()
    {
        var desktop = Desktop.Create();
        var newDesktop = Desktop.FromIndex(Desktop.Count - 1);
        SwitchDesktop(newDesktop);
        Console.WriteLine("Created and switched to a new desktop.");
    }

    [STAThread]
    static void HandleNext()
    {
        int count = Desktop.Count;
        if (count <= 1)
        {
            Console.WriteLine("There is only one desktop; no switch performed.");
            return;
        }

        var current = Desktop.Current;
        int idx = Desktop.FromDesktop(current);
        int nextIdx = (idx + 1) % count;
        var nextDesktop = Desktop.FromIndex(nextIdx);
        SwitchDesktop(nextDesktop);
        Console.WriteLine("Switched to next desktop.");
    }

    [STAThread]
    static void HandlePrev()
    {
        int count = Desktop.Count;
        if (count <= 1)
        {
            Console.WriteLine("There is only one desktop; no switch performed.");
            return;
        }

        var current = Desktop.Current;
        int idx = Desktop.FromDesktop(current);
        int prevIdx = (idx - 1 + count) % count;
        var prevDesktop = Desktop.FromIndex(prevIdx);
        SwitchDesktop(prevDesktop);
        Console.WriteLine("Switched to previous desktop.");
    }

    [STAThread]
    static void HandleRemove()
    {
        int count = Desktop.Count;
        if (count <= 1)
        {
            Console.WriteLine("Cannot remove the only desktop.");
            return;
        }

        var current = Desktop.Current;
        int fallbackIdx = (Desktop.FromDesktop(current) == 0) ? 1 : 0;
        var fallback = Desktop.FromIndex(fallbackIdx);
        SwitchDesktop(fallback);
        current.Remove();
        Console.WriteLine("Removed current desktop.");
    }

    static void SwitchDesktop(Desktop desktop)
    {
        if (desktop is null) throw new ArgumentNullException(nameof(desktop));

        var ivd = desktop.GetType()
            .GetField("desktop", BindingFlags.NonPublic | BindingFlags.Instance)?
            .GetValue(desktop);

        if (ivd is not IVirtualDesktop virtualDesktop)
        {
            throw new InvalidOperationException("Could not retrieve IVirtualDesktop from Desktop.");
        }

        DesktopManager.VirtualDesktopManagerInternal.SwitchDesktop(virtualDesktop);
    }
}
