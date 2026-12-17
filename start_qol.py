"""Start CellMatchR with the Sriram QOL fixes plugin. Run by the two "Start CellMatchR with QOL fixes" files.

    python start_qol.py <CellMatchR folder>

1. Asks CellMatchR's own Plugin Manager for the installed, ENABLED plugin "sriram-qol-fixes" and loads it the
   way CellMatchR loads its Step 2 plugins.
2. Attaches it to the launcher (in memory; no CellMatchR file is changed).
3. Opens CellMatchR. If the plugin is missing or disabled, CellMatchR opens as normal and says so.

Written by Claude (AI) for P36 at Sriram's request, 17 Dec 2026."""
import os
import sys
import traceback

PLUGIN = "sriram-qol-fixes"


def main():
    root = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else ""
    if not os.path.isfile(os.path.join(root, "cellmatchr", "launcher.py")):
        sys.exit(f"ERROR: this is not the CellMatchR folder: {root or '(none given)'}")
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != here]
    sys.path.insert(0, root)
    sys.argv[:] = [os.path.join(root, "scripts", "run_cellmatchr.py")]
    from cellmatchr import launcher
    session = None                      # kept until CellMatchR closes: it owns the loaded plugin's folder
    try:
        from cellmatchr.plugin_manager import PluginSession, PluginStore
        session = PluginSession(PluginStore())
        if PLUGIN in session.records:
            session.factory(PLUGIN)
            from sriram_qol_fixes import launcher_hooks
            launcher_hooks.install(launcher)
        else:
            print("[QOL] The plugin is not installed or not enabled: CellMatchR > Plugin Manager > Install the wheel, "
                  "then Enable. After that, close CellMatchR and start it with this file again.")
    except ImportError:
        print("[QOL] This CellMatchR has no Plugin Manager. Update CellMatchR first. Opening it as normal.")
    except Exception:  # noqa: BLE001
        print("[QOL] The fixes could not be loaded; CellMatchR opens as normal.\n" + traceback.format_exc())
    launcher.main()
    del session


if __name__ == "__main__":
    main()
