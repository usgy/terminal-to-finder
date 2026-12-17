ObjC.import("AppKit");
function foreground(tty) {
    if (!/^\/dev\/tty[a-zA-Z0-9]+$/.test(tty)) return "";
    // comm excludes arguments. Some builds report a version number in ucomm.
    const task = $.NSTask.alloc.init, pipe = $.NSPipe.pipe;
    task.launchPath = "/bin/ps";
    task.arguments = ["-t", tty.slice(5), "-o", "pid=,tpgid=,comm="];
    task.standardOutput = pipe;
    task.launch;
    const data = pipe.fileHandleForReading.readDataToEndOfFile;
    task.waitUntilExit;
    if (task.terminationStatus !== 0) return "";
    const rows = ObjC.unwrap($.NSString.alloc.initWithDataEncoding(data, $.NSUTF8StringEncoding));
    for (const row of rows.split("\n")) {
        const m = row.trim().match(/^(\d+)\s+(\d+)\s+(.+)$/);
        if (!m || m[1] !== m[2]) continue;
        const name = m[3].split("/").pop().toLowerCase();
        // Match the foreground leader only, never a helper process.
        if (["agy", "antigravity", "antigravity-cli", "claude", "claude-code", "codex"].includes(name))
            return m[1] + ":" + name;
    }
    return "";
}
function run() {
    const front = () => $.NSWorkspace.sharedWorkspace.frontmostApplication.bundleIdentifier.js;
    const allowed = ["com.apple.Terminal", "com.apple.WorkflowServiceRunner", "com.apple.AutomatorRunner"];
    if (!allowed.includes(front())) return "context";
    const term = Application("com.apple.Terminal");
    if (!term.running() || !term.windows.length) return "context";
    const w = term.windows[0], id = w.id(), t = w.selectedTab, tty = t.tty();
    const sameTab = () => allowed.includes(front()) && id === term.windows[0].id() &&
                          tty === term.windows[0].selectedTab.tty();
    // Prefer a native selection even if macOS invokes the no-input service first.
    try {
        ObjC.import("ApplicationServices");
        if ($.AXIsProcessTrusted()) {
            const p = Application("com.apple.systemevents").processes.byName("Terminal");
            const area = p.windows[0].splitterGroups[0].scrollAreas[0].textAreas[0];
            const native = area.attributes.byName("AXSelectedText").value();
            if (typeof native === "string" && native.trim()) {
                return sameTab() ? "selected:" + tty + ":" + native : "changed";
            }
        }
    } catch (_) {}
    const cli = foreground(tty);
    if (!cli || !sameTab()) return "context";
    const board = $.NSPasteboard.generalPasteboard;
    const count = board.changeCount;
    const raw = ObjC.unwrap(board.stringForType($.NSPasteboardTypeString));
    if (typeof raw !== "string" || !raw.trim() || raw.length > 4096) return "empty";
    const compact = x => x.normalize("NFC").replace(/\s+/g, "");
    const value = compact(raw);
    if (!value || !compact(t.contents()).includes(value)) return "mismatch";
    if (!sameTab() || cli !== foreground(tty) || count !== board.changeCount || !sameTab()) return "changed";
    return "ok:" + tty + ":" + raw;
}
