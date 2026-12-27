/* ==========================================================================
   Zyon Optimizer 3 - Windows executable
   --------------------------------------------------------------------------
   ONE binary, two jobs:

     * setup mode   - run from your Downloads folder: shows the installer
                      (install location + administrator permission), unpacks the
                      app and creates the shortcuts.
     * app mode     - run from the install folder (ZyoonOptimizer.hta sits next
                      to it): lives in the notification area only, starts the
                      interface, never shows a taskbar button.

   Written for Zig's MinGW target:  zig cc -target x86_64-windows-gnu
   Free for everyone.  Created by Hammad.
   ========================================================================== */

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <shlobj.h>
#include <stdio.h>

#include "payload.h"

#define APP_TITLE    L"Zyon Optimizer"
#define APP_VERSION  L"3.2.0"
#define APP_CREATOR  L"Hammad"
#define APP_EXE      L"ZyoonOptimizer.exe"
#define APP_HTA      L"ZyoonOptimizer.hta"
#define APP_MARKER   L"zyoon.ini"
#define APP_LINK     L"Zyon Optimizer.lnk"
#define UNINST_KEY   L"Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\ZyonOptimizer"
#define RUN_KEY      L"Software\\Microsoft\\Windows\\CurrentVersion\\Run"

#define WM_TRAYMSG   (WM_APP + 1)
#define WM_OPENUI    (WM_APP + 2)
#define TRAY_ID      1

#define CMD_OPEN     101
#define CMD_FOLDER   102
#define CMD_ABOUT    103
#define CMD_EXIT     104
#define CMD_BOOST    105
#define CMD_STOPBOOST 106

static const wchar_t *APP_CLASS   = L"ZyonOptimizerTray";
static const wchar_t *SETUP_CLASS = L"ZyonOptimizerSetup";

/* --------------------------------------------------------------- setup ids */
#define ID_PATH     1001
#define ID_BROWSE   1002
#define ID_DESKTOP  1003
#define ID_AUTOSTART 1004
#define ID_LAUNCH   1005
#define ID_INSTALL  1006
#define ID_CANCEL   1007
#define ID_STATUS   1008

static HINSTANCE g_inst;
static HWND      g_traywnd;
static HANDLE    g_hta;
static NOTIFYICONDATAW g_nid;
static HFONT     g_font_ui, g_font_bold, g_font_big, g_font_small;
static HBRUSH    g_bg;
static wchar_t   g_self[MAX_PATH];

/* ------------------------------------------------------------------ utils */
static int path_join(wchar_t *out, size_t cap, const wchar_t *base, const wchar_t *tail)
{
    if (wcslen(base) + wcslen(tail) + 2 >= cap) {
        return 0;
    }
    wsprintfW(out, L"%s\\%s", base, tail);
    return 1;
}

static void dir_of(const wchar_t *path, wchar_t *out, size_t cap)
{
    size_t i = wcslen(path);
    while (i > 0 && path[i - 1] != L'\\') {
        i--;
    }
    if (i >= cap) {
        i = cap - 1;
    }
    wcsncpy(out, path, i);
    out[i] = 0;
}

static void make_wide(const char *in, wchar_t *out, size_t cap)
{
    size_t i = 0;
    while (in[i] && i + 1 < cap) {
        out[i] = (wchar_t)(unsigned char)in[i];
        i++;
    }
    out[i] = 0;
}

static BOOL file_exists(const wchar_t *path)
{
    return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES;
}

static BOOL ensure_dir(const wchar_t *path)
{
    wchar_t tmp[MAX_PATH * 2];
    wchar_t *p;

    if (wcslen(path) >= MAX_PATH * 2 - 1) {
        return FALSE;
    }
    lstrcpyW(tmp, path);

    for (p = tmp + 1; *p; p++) {
        if (*p == L'\\' && p > tmp + 2) {
            *p = 0;
            CreateDirectoryW(tmp, NULL);
            *p = L'\\';
        }
    }
    CreateDirectoryW(tmp, NULL);
    return file_exists(tmp);
}

static BOOL write_file(const wchar_t *path, const unsigned char *data, unsigned int len)
{
    HANDLE h;
    DWORD written = 0;
    BOOL ok;

    h = CreateFileW(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) {
        return FALSE;
    }
    ok = WriteFile(h, data, len, &written, NULL);
    CloseHandle(h);
    return ok && written == len;
}

static void fail_box(const wchar_t *what)
{
    wchar_t msg[1024];
    wsprintfW(msg, L"%s\n\nError code: %lu", what, (unsigned long)GetLastError());
    MessageBoxW(NULL, msg, APP_TITLE, MB_ICONERROR | MB_OK | MB_TOPMOST);
}

/* escape a path for a single quoted PowerShell string */
static void ps_quote(const wchar_t *in, wchar_t *out, size_t cap)
{
    size_t i = 0, j = 0;
    while (in[i] && j + 3 < cap) {
        if (in[i] == L'\'') {
            out[j++] = L'\'';
            out[j++] = L'\'';
        } else {
            out[j++] = in[i];
        }
        i++;
    }
    out[j] = 0;
}

/* run a hidden helper process and wait for it */
static void run_hidden(wchar_t *cmdline)
{
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;

    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESHOWWINDOW;
    si.wShowWindow = SW_HIDE;
    ZeroMemory(&pi, sizeof(pi));

    if (CreateProcessW(NULL, cmdline, NULL, NULL, FALSE, CREATE_NO_WINDOW,
                       NULL, NULL, &si, &pi)) {
        WaitForSingleObject(pi.hProcess, 20000);
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
    }
}

static void make_shortcut(const wchar_t *lnk, const wchar_t *target, const wchar_t *workdir)
{
    wchar_t lk[MAX_PATH * 2], tg[MAX_PATH * 2], wd[MAX_PATH * 2];
    wchar_t cmd[MAX_PATH * 8];

    ps_quote(lnk, lk, MAX_PATH * 2);
    ps_quote(target, tg, MAX_PATH * 2);
    ps_quote(workdir, wd, MAX_PATH * 2);

    wsprintfW(cmd,
              L"powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass "
              L"-Command \"$w=New-Object -ComObject WScript.Shell; "
              L"$s=$w.CreateShortcut('%s'); $s.TargetPath='%s'; "
              L"$s.WorkingDirectory='%s'; $s.IconLocation='%s,0'; "
              L"$s.Description='Zyon Optimizer - free for everyone'; $s.Save()\"",
              lk, tg, wd, tg);
    run_hidden(cmd);
}

static void delete_shortcut(const wchar_t *lnk)
{
    DeleteFileW(lnk);
}

static BOOL is_admin(void)
{
    BOOL ok = FALSE;
    PSID group = NULL;
    SID_IDENTIFIER_AUTHORITY nt = { SECURITY_NT_AUTHORITY };

    if (AllocateAndInitializeSid(&nt, 2, SECURITY_BUILTIN_DOMAIN_RID,
                                 DOMAIN_ALIAS_RID_ADMINS, 0, 0, 0, 0, 0, 0, &group)) {
        if (!CheckTokenMembership(NULL, group, &ok)) {
            ok = FALSE;
        }
        FreeSid(group);
    }
    return ok;
}

/* ==========================================================================
   SETUP MODE
   ========================================================================== */
static void reg_set_string(HKEY root, const wchar_t *key, const wchar_t *name,
                           const wchar_t *value)
{
    HKEY h;
    if (RegCreateKeyExW(root, key, 0, NULL, 0, KEY_WRITE, NULL, &h, NULL) == ERROR_SUCCESS) {
        RegSetValueExW(h, name, 0, REG_SZ, (const BYTE *)value,
                       (DWORD)((wcslen(value) + 1) * sizeof(wchar_t)));
        RegCloseKey(h);
    }
}

static void reg_set_dword(HKEY root, const wchar_t *key, const wchar_t *name, DWORD value)
{
    HKEY h;
    if (RegCreateKeyExW(root, key, 0, NULL, 0, KEY_WRITE, NULL, &h, NULL) == ERROR_SUCCESS) {
        RegSetValueExW(h, name, 0, REG_DWORD, (const BYTE *)&value, sizeof(value));
        RegCloseKey(h);
    }
}

static void reg_delete_tree(HKEY root, const wchar_t *key)
{
    RegDeleteTreeW(root, key);
}

static int do_install(HWND hwnd, const wchar_t *target, BOOL desktop, BOOL autostart, BOOL launch)
{
    wchar_t exe[MAX_PATH * 2];
    wchar_t hta[MAX_PATH * 2];
    wchar_t ini[MAX_PATH * 2];
    wchar_t link[MAX_PATH * 2];
    wchar_t desk[MAX_PATH * 2];
    wchar_t programs[MAX_PATH];
    wchar_t cmd[MAX_PATH * 6];
    wchar_t self_dir[MAX_PATH];
    wchar_t ini_text[MAX_PATH * 3];
    unsigned int i;
    BOOL ok = TRUE;

    SetWindowTextW(GetDlgItem(hwnd, ID_STATUS), L"Creating the install folder...");
    UpdateWindow(hwnd);

    if (!ensure_dir(target)) {
        SetWindowTextW(GetDlgItem(hwnd, ID_STATUS), L"Could not create that folder. Pick another one.");
        return 0;
    }

    if (!path_join(exe, MAX_PATH * 2, target, APP_EXE) ||
        !path_join(hta, MAX_PATH * 2, target, APP_HTA) ||
        !path_join(ini, MAX_PATH * 2, target, APP_MARKER)) {
        SetWindowTextW(GetDlgItem(hwnd, ID_STATUS), L"That path is too long.");
        return 0;
    }

    SetWindowTextW(GetDlgItem(hwnd, ID_STATUS), L"Unpacking the app...");
    UpdateWindow(hwnd);

    for (i = 0; i < PAYLOAD_COUNT; i++) {
        wchar_t rel[MAX_PATH];
        wchar_t full[MAX_PATH * 2];
        wchar_t *slash;

        make_wide(FILES[i].name, rel, MAX_PATH);
        for (slash = rel; *slash; slash++) {
            if (*slash == L'/') {
                *slash = L'\\';
            }
        }
        if (!path_join(full, MAX_PATH * 2, target, rel)) {
            ok = FALSE;
            break;
        }
        slash = wcsrchr(full, L'\\');
        if (slash) {
            *slash = 0;
            ensure_dir(full);
            *slash = L'\\';
        }
        if (!write_file(full, FILES[i].data, FILES[i].len)) {
            ok = FALSE;
            break;
        }
    }

    if (!ok) {
        SetWindowTextW(GetDlgItem(hwnd, ID_STATUS),
                       L"Some files could not be written. Try another folder.");
        return 0;
    }

    /* the setup binary becomes the app binary */
    SetWindowTextW(GetDlgItem(hwnd, ID_STATUS), L"Installing the program...");
    UpdateWindow(hwnd);
    if (!CopyFileW(g_self, exe, FALSE)) {
        SetWindowTextW(GetDlgItem(hwnd, ID_STATUS),
                       L"Could not copy the program files. Is Zyon already running?");
        return 0;
    }

    dir_of(g_self, self_dir, MAX_PATH);
    (void)self_dir;

    wsprintfW(ini_text,
              L"version=" APP_VERSION L"\r\ncreator=" APP_CREATOR L"\r\ninstalled=%s\r\n",
              target);
    write_file(ini, (const unsigned char *)ini_text,
               (unsigned int)(wcslen(ini_text) * sizeof(wchar_t)));

    /* shortcuts */
    SetWindowTextW(GetDlgItem(hwnd, ID_STATUS), L"Creating the shortcuts...");
    UpdateWindow(hwnd);

    if (SHGetFolderPathW(NULL, CSIDL_PROGRAMS, NULL, SHGFP_TYPE_CURRENT, programs) == S_OK) {
        if (path_join(link, MAX_PATH * 2, programs, APP_LINK)) {
            make_shortcut(link, exe, target);
        }
    }
    if (desktop) {
        if (SHGetFolderPathW(NULL, CSIDL_DESKTOPDIRECTORY, NULL, SHGFP_TYPE_CURRENT, desk) == S_OK) {
            if (path_join(link, MAX_PATH * 2, desk, APP_LINK)) {
                make_shortcut(link, exe, target);
            }
        }
    }

    /* uninstall entry */
    reg_set_string(HKEY_LOCAL_MACHINE, UNINST_KEY, L"DisplayName", L"Zyon Optimizer");
    reg_set_string(HKEY_LOCAL_MACHINE, UNINST_KEY, L"DisplayVersion", APP_VERSION);
    reg_set_string(HKEY_LOCAL_MACHINE, UNINST_KEY, L"Publisher", APP_CREATOR);
    reg_set_string(HKEY_LOCAL_MACHINE, UNINST_KEY, L"DisplayIcon", exe);
    reg_set_string(HKEY_LOCAL_MACHINE, UNINST_KEY, L"InstallLocation", target);
    wsprintfW(cmd, L"\"%s\" --uninstall", exe);
    reg_set_string(HKEY_LOCAL_MACHINE, UNINST_KEY, L"UninstallString", cmd);
    reg_set_string(HKEY_LOCAL_MACHINE, UNINST_KEY, L"QuietUninstallString", cmd);
    reg_set_dword(HKEY_LOCAL_MACHINE, UNINST_KEY, L"NoModify", 1);
    reg_set_dword(HKEY_LOCAL_MACHINE, UNINST_KEY, L"NoRepair", 1);

    if (autostart) {
        wsprintfW(cmd, L"\"%s\" --tray", exe);
        reg_set_string(HKEY_CURRENT_USER, RUN_KEY, L"ZyonOptimizer", cmd);
    } else {
        RegDeleteKeyValueW(HKEY_CURRENT_USER, RUN_KEY, L"ZyonOptimizer");
    }

    SetWindowTextW(GetDlgItem(hwnd, ID_STATUS), L"Done.");
    UpdateWindow(hwnd);

    if (launch) {
        ShellExecuteW(NULL, L"open", exe, NULL, target, SW_SHOWNORMAL);
    }
    return 1;
}

static void setup_controls(HWND hwnd)
{
    wchar_t def_path[MAX_PATH * 2] = L"";

    if (SHGetFolderPathW(NULL, CSIDL_LOCAL_APPDATA, NULL, SHGFP_TYPE_CURRENT, def_path) == S_OK) {
        wcscat(def_path, L"\\ZyonOptimizer");
    } else {
        lstrcpyW(def_path, L"C:\\ZyonOptimizer");
    }

    CreateWindowExW(0, L"STATIC", L"Zyon Optimizer", WS_CHILD | WS_VISIBLE,
                    34, 24, 540, 40, hwnd, NULL, g_inst, NULL);
    CreateWindowExW(0, L"STATIC",
                    L"Version " APP_VERSION L"   \u00b7   Free for everyone   \u00b7   created by " APP_CREATOR,
                    WS_CHILD | WS_VISIBLE, 36, 66, 540, 20, hwnd, NULL, g_inst, NULL);
    CreateWindowExW(0, L"STATIC", L"", WS_CHILD | WS_VISIBLE | SS_ETCHEDHORZ,
                    0, 108, 624, 2, hwnd, NULL, g_inst, NULL);

    CreateWindowExW(0, L"STATIC", L"Install location", WS_CHILD | WS_VISIBLE,
                    34, 128, 300, 20, hwnd, NULL, g_inst, NULL);
    CreateWindowExW(WS_EX_CLIENTEDGE, L"EDIT", def_path,
                    WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL | WS_TABSTOP,
                    34, 152, 462, 26, hwnd, (HMENU)(INT_PTR)ID_PATH, g_inst, NULL);
    CreateWindowExW(0, L"BUTTON", L"Browse...",
                    WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_PUSHBUTTON,
                    504, 151, 82, 28, hwnd, (HMENU)(INT_PTR)ID_BROWSE, g_inst, NULL);

    CreateWindowExW(0, L"STATIC",
                    L"Windows will ask for administrator permission next, so Zyon can clean system\r\n"
                    L"files and apply tweaks. Everything it changes can be undone from the app.",
                    WS_CHILD | WS_VISIBLE, 34, 190, 552, 40, hwnd, NULL, g_inst, NULL);

    CreateWindowExW(0, L"BUTTON", L"Create a Desktop shortcut",
                    WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_AUTOCHECKBOX,
                    34, 240, 400, 22, hwnd, (HMENU)(INT_PTR)ID_DESKTOP, g_inst, NULL);
    CreateWindowExW(0, L"BUTTON", L"Start Zyon Optimizer with Windows (tray only)",
                    WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_AUTOCHECKBOX,
                    34, 266, 400, 22, hwnd, (HMENU)(INT_PTR)ID_AUTOSTART, g_inst, NULL);
    CreateWindowExW(0, L"BUTTON", L"Launch Zyon Optimizer when setup finishes",
                    WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_AUTOCHECKBOX,
                    34, 292, 400, 22, hwnd, (HMENU)(INT_PTR)ID_LAUNCH, g_inst, NULL);

    CheckDlgButton(hwnd, ID_DESKTOP, BST_CHECKED);
    CheckDlgButton(hwnd, ID_LAUNCH, BST_CHECKED);

    CreateWindowExW(0, L"STATIC",
                    L"What gets installed :  the interface, the PowerShell engine (open source, free),\r\n"
                    L"the icon and this launcher. Nothing else. No ads, no accounts, no telemetry.",
                    WS_CHILD | WS_VISIBLE | SS_LEFT, 34, 328, 552, 40, hwnd, NULL, g_inst, NULL);

    CreateWindowExW(0, L"STATIC", L"Ready to install.",
                    WS_CHILD | WS_VISIBLE, 34, 384, 420, 20,
                    hwnd, (HMENU)(INT_PTR)ID_STATUS, g_inst, NULL);

    CreateWindowExW(0, L"BUTTON", L"Install",
                    WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_DEFPUSHBUTTON,
                    400, 406, 110, 34, hwnd, (HMENU)(INT_PTR)ID_INSTALL, g_inst, NULL);
    CreateWindowExW(0, L"BUTTON", L"Cancel",
                    WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_PUSHBUTTON,
                    518, 406, 76, 34, hwnd, (HMENU)(INT_PTR)ID_CANCEL, g_inst, NULL);
}

static void setup_apply_fonts(HWND hwnd)
{
    HWND child = GetWindow(hwnd, GW_CHILD);
    while (child) {
        wchar_t cls[32];
        wchar_t text[256];
        GetClassNameW(child, cls, 32);
        GetWindowTextW(child, text, 256);

        if (lstrcmpW(cls, L"Static") == 0 && lstrcmpW(text, L"Zyon Optimizer") == 0) {
            SendMessageW(child, WM_SETFONT, (WPARAM)g_font_big, TRUE);
        } else if (lstrcmpW(cls, L"Static") == 0 &&
                   (wcsstr(text, L"Install location") != NULL)) {
            SendMessageW(child, WM_SETFONT, (WPARAM)g_font_bold, TRUE);
        } else if (lstrcmpW(cls, L"Button") == 0 &&
                   (lstrcmpW(text, L"Install") == 0 || lstrcmpW(text, L"Cancel") == 0)) {
            SendMessageW(child, WM_SETFONT, (WPARAM)g_font_bold, TRUE);
        } else {
            SendMessageW(child, WM_SETFONT, (WPARAM)g_font_ui, TRUE);
        }
        child = GetWindow(child, GW_HWNDNEXT);
    }
}

static LRESULT CALLBACK setup_proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    switch (msg) {
    case WM_CREATE:
        setup_controls(hwnd);
        setup_apply_fonts(hwnd);
        return 0;

    case WM_CTLCOLORSTATIC: {
        HDC dc = (HDC)wp;
        SetBkColor(dc, RGB(255, 255, 255));
        SetTextColor(dc, RGB(24, 24, 28));
        return (LRESULT)g_bg;
    }

    case WM_ERASEBKGND: {
        RECT rc;
        GetClientRect(hwnd, &rc);
        FillRect((HDC)wp, &rc, g_bg);
        return 1;
    }

    case WM_COMMAND: {
        int id = LOWORD(wp);

        if (id == ID_BROWSE) {
            BROWSEINFOW bi;
            LPITEMIDLIST pidl;
            wchar_t picked[MAX_PATH * 2];

            ZeroMemory(&bi, sizeof(bi));
            bi.hwndOwner = hwnd;
            bi.lpszTitle = L"Where should Zyon Optimizer be installed?";
            bi.ulFlags = BIF_RETURNONLYFSDIRS | BIF_NEWDIALOGSTYLE;
            pidl = SHBrowseForFolderW(&bi);
            if (pidl) {
                if (SHGetPathFromIDListW(pidl, picked)) {
                    SetDlgItemTextW(hwnd, ID_PATH, picked);
                }
                CoTaskMemFree(pidl);
            }
            return 0;
        }

        if (id == ID_CANCEL) {
            DestroyWindow(hwnd);
            return 0;
        }

        if (id == ID_INSTALL) {
            wchar_t target[MAX_PATH * 2];
            BOOL desktop = IsDlgButtonChecked(hwnd, ID_DESKTOP) == BST_CHECKED;
            BOOL autostart = IsDlgButtonChecked(hwnd, ID_AUTOSTART) == BST_CHECKED;
            BOOL launch = IsDlgButtonChecked(hwnd, ID_LAUNCH) == BST_CHECKED;

            GetDlgItemTextW(hwnd, ID_PATH, target, MAX_PATH * 2);
            while (wcslen(target) > 3 && target[wcslen(target) - 1] == L'\\') {
                target[wcslen(target) - 1] = 0;
            }

            if (wcslen(target) < 3) {
                SetDlgItemTextW(hwnd, ID_STATUS, L"Please choose an install folder first.");
                return 0;
            }

            EnableWindow(GetDlgItem(hwnd, ID_INSTALL), FALSE);
            EnableWindow(GetDlgItem(hwnd, ID_BROWSE), FALSE);

            if (do_install(hwnd, target, desktop, autostart, launch)) {
                wchar_t done[512];
                wsprintfW(done,
                          L"Zyon Optimizer " APP_VERSION L" is installed.\n\n"
                          L"Installed to:\n%s\n\n"
                          L"It now runs in the notification area (next to the clock) - "
                          L"click the Zyon icon there to open it.\n\n"
                          L"Created by " APP_CREATOR L" - free for everyone.",
                          target);
                MessageBoxW(hwnd, done, L"Setup complete", MB_ICONINFORMATION | MB_OK);
                DestroyWindow(hwnd);
            } else {
                EnableWindow(GetDlgItem(hwnd, ID_INSTALL), TRUE);
                EnableWindow(GetDlgItem(hwnd, ID_BROWSE), TRUE);
            }
            return 0;
        }
        break;
    }

    case WM_CLOSE:
        DestroyWindow(hwnd);
        return 0;

    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(hwnd, msg, wp, lp);
}

static int run_setup(void)
{
    WNDCLASSEXW wc;
    HWND hwnd;
    MSG msg;
    int x, y, w = 624, h = 466;

    ZeroMemory(&wc, sizeof(wc));
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = setup_proc;
    wc.hInstance = g_inst;
    wc.hIcon = LoadIconW(g_inst, MAKEINTRESOURCEW(1));
    wc.hCursor = LoadCursorW(NULL, MAKEINTRESOURCEW(32512));
    wc.hbrBackground = g_bg;
    wc.lpszClassName = SETUP_CLASS;
    RegisterClassExW(&wc);

    x = (GetSystemMetrics(SM_CXSCREEN) - w) / 2;
    y = (GetSystemMetrics(SM_CYSCREEN) - h) / 2;

    hwnd = CreateWindowExW(WS_EX_APPWINDOW, SETUP_CLASS,
                           L"Zyon Optimizer - Setup", WS_OVERLAPPED | WS_CAPTION |
                           WS_SYSMENU | WS_MINIMIZEBOX,
                           x, y, w, h, NULL, NULL, g_inst, NULL);
    if (!hwnd) {
        fail_box(L"Could not open the setup window.");
        return 1;
    }

    ShowWindow(hwnd, SW_SHOW);
    UpdateWindow(hwnd);

    while (GetMessageW(&msg, NULL, 0, 0) > 0) {
        if (!IsDialogMessageW(hwnd, &msg)) {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
    }
    return 0;
}

/* ==========================================================================
   APP MODE - notification area only
   ========================================================================== */
/* tray tooltip follows the booster state written by lib/booster.ps1 */
static void tray_refresh_tip(void)
{
    wchar_t dir[MAX_PATH];
    wchar_t path[MAX_PATH];
    wchar_t tip[128];
    wchar_t *buf;
    HANDLE file;
    DWORD got = 0;

    if (!GetTempPathW(MAX_PATH, dir)) { return; }
    lstrcpyW(path, dir);
    lstrcatW(path, L"zyon-booster.json");

    buf = (wchar_t *)GlobalAlloc(GPTR, 4096 * sizeof(wchar_t));
    if (!buf) { return; }

    file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                       NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) {
        lstrcpyW(tip, L"Zyon Optimizer - booster OFF - free for everyone");
    } else {
        ReadFile(file, buf, 4000 * sizeof(wchar_t), &got, NULL);
        CloseHandle(file);
        if (wcsstr(buf, L"\"on\":true")) {
            wchar_t *cycles = wcsstr(buf, L"\"cycles\":");
            long n = 0;
            if (cycles) { n = wcstol(cycles + 9, NULL, 10); }
            wsprintfW(tip, L"Zyon Optimizer - booster ON - %ld boosts - free", n);
        } else {
            lstrcpyW(tip, L"Zyon Optimizer - booster OFF - free for everyone");
        }
    }
    GlobalFree(buf);

    if (lstrcmpW(tip, g_nid.szTip) != 0) {
        lstrcpyW(g_nid.szTip, tip);
        Shell_NotifyIconW(NIM_MODIFY, &g_nid);
    }
}

static int hta_running(void)
{
    DWORD code = 0;
    if (!g_hta) {
        return 0;
    }
    if (GetExitCodeProcess(g_hta, &code) && code == STILL_ACTIVE) {
        return 1;
    }
    CloseHandle(g_hta);
    g_hta = NULL;
    return 0;
}

static void open_ui(void)
{
    wchar_t dir[MAX_PATH];
    wchar_t hta[MAX_PATH * 2];
    wchar_t mshta[MAX_PATH * 2];
    wchar_t sys[MAX_PATH];
    wchar_t cmd[MAX_PATH * 3];
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;

    if (hta_running()) {
        HWND w = FindWindowW(NULL, APP_TITLE);
        if (w) {
            ShowWindow(w, SW_RESTORE);
            SetForegroundWindow(w);
        }
        return;
    }

    dir_of(g_self, dir, MAX_PATH);
    if (!path_join(hta, MAX_PATH * 2, dir, APP_HTA)) {
        return;
    }
    if (!file_exists(hta)) {
        MessageBoxW(NULL,
                    L"The Zyon interface file is missing next to the program.\n"
                    L"Please run the setup again.",
                    APP_TITLE, MB_ICONERROR | MB_OK);
        return;
    }
    if (!GetSystemDirectoryW(sys, MAX_PATH)) {
        return;
    }
    path_join(mshta, MAX_PATH * 2, sys, L"mshta.exe");
    wsprintfW(cmd, L"\"%s\" \"%s\"", mshta, hta);

    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    ZeroMemory(&pi, sizeof(pi));

    if (CreateProcessW(mshta, cmd, NULL, NULL, FALSE, 0, NULL, dir, &si, &pi)) {
        g_hta = pi.hProcess;
        CloseHandle(pi.hThread);
    }
}

static void tray_add(void)
{
    ZeroMemory(&g_nid, sizeof(g_nid));
    g_nid.cbSize = sizeof(g_nid);
    g_nid.hWnd = g_traywnd;
    g_nid.uID = TRAY_ID;
    g_nid.uFlags = NIF_ICON | NIF_MESSAGE | NIF_TIP | NIF_INFO;
    g_nid.uCallbackMessage = WM_TRAYMSG;
    g_nid.hIcon = LoadIconW(g_inst, MAKEINTRESOURCEW(1));
    if (!g_nid.hIcon) {
        g_nid.hIcon = LoadIconW(NULL, MAKEINTRESOURCEW(32512));
    }
    lstrcpyW(g_nid.szTip, L"Zyon Optimizer - unlimited booster - free for everyone");
    lstrcpyW(g_nid.szInfoTitle, L"Zyon Optimizer is running");
    lstrcpyW(g_nid.szInfo,
             L"Right here in the notification area. Click the icon to open it.");
    g_nid.dwInfoFlags = NIIF_INFO | NIIF_NOSOUND;
    g_nid.uTimeout = 6000;
    Shell_NotifyIconW(NIM_ADD, &g_nid);
}

static void tray_remove(void)
{
    Shell_NotifyIconW(NIM_DELETE, &g_nid);
}

static void boost_command(const wchar_t *args)
{
    wchar_t dir[MAX_PATH];
    wchar_t params[MAX_PATH * 4];

    dir_of(g_self, dir, MAX_PATH);
    wsprintfW(params,
              L"-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden "
              L"-File \"%s\\lib\\booster.ps1\" %s", dir, args);
    ShellExecuteW(NULL, L"open", L"powershell.exe", params, dir, SW_HIDE);
}

static void tray_menu(void)
{
    HMENU menu;
    POINT pt;
    int cmd;

    menu = CreatePopupMenu();
    AppendMenuW(menu, MF_STRING, CMD_OPEN, L"Open Zyon Optimizer");
    AppendMenuW(menu, MF_STRING, CMD_FOLDER, L"Open install folder");
    AppendMenuW(menu, MF_SEPARATOR, 0, NULL);
    AppendMenuW(menu, MF_STRING, CMD_BOOST, L"Boost now (unlimited booster)");
    AppendMenuW(menu, MF_STRING, CMD_STOPBOOST, L"Stop background booster");
    AppendMenuW(menu, MF_SEPARATOR, 0, NULL);
    AppendMenuW(menu, MF_STRING, CMD_ABOUT, L"About");
    AppendMenuW(menu, MF_SEPARATOR, 0, NULL);
    AppendMenuW(menu, MF_STRING, CMD_EXIT, L"Exit Zyon Optimizer");

    GetCursorPos(&pt);
    SetForegroundWindow(g_traywnd);
    cmd = TrackPopupMenu(menu, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0,
                         g_traywnd, NULL);
    DestroyMenu(menu);

    if (cmd == CMD_OPEN) {
        open_ui();
    } else if (cmd == CMD_FOLDER) {
        wchar_t dir[MAX_PATH];
        dir_of(g_self, dir, MAX_PATH);
        ShellExecuteW(NULL, L"open", dir, NULL, NULL, SW_SHOWNORMAL);
    } else if (cmd == CMD_BOOST) {
        boost_command(L"-Once");
    } else if (cmd == CMD_STOPBOOST) {
        boost_command(L"-Stop");
    } else if (cmd == CMD_ABOUT) {
        wchar_t msg[512];
        wsprintfW(msg,
                  L"Zyon Optimizer " APP_VERSION L"\nCreated by " APP_CREATOR
                  L"\nFree for everyone.\n\n"
                  L"Runs in the notification area. Right click this icon to exit.");
        MessageBoxW(NULL, msg, APP_TITLE, MB_ICONINFORMATION | MB_OK);
    } else if (cmd == CMD_EXIT) {
        PostMessageW(g_traywnd, WM_CLOSE, 0, 0);
    }
}

static LRESULT CALLBACK tray_proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    switch (msg) {
    case WM_TRAYMSG:
        if (LOWORD(lp) == WM_LBUTTONUP || LOWORD(lp) == WM_LBUTTONDBLCLK) {
            open_ui();
        } else if (LOWORD(lp) == WM_RBUTTONUP || LOWORD(lp) == WM_CONTEXTMENU) {
            tray_menu();
        }
        return 0;

    case WM_OPENUI:
        open_ui();
        return 0;

    case WM_TIMER:
        hta_running();
        {
            static int ticks = 0;
            if ((++ticks % 3) == 0) { tray_refresh_tip(); }
        }
        return 0;

    case WM_CLOSE:
        DestroyWindow(hwnd);
        return 0;

    case WM_DESTROY:
        tray_remove();
        if (hta_running()) {
            HWND w = FindWindowW(NULL, APP_TITLE);
            if (w) {
                PostMessageW(w, WM_CLOSE, 0, 0);
            }
        }
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(hwnd, msg, wp, lp);
}

static int run_app(int start_minimised)
{
    WNDCLASSEXW wc;
    MSG msg;
    HANDLE mutex;

    mutex = CreateMutexW(NULL, TRUE, L"Global\\ZyonOptimizerTray");
    if (mutex && GetLastError() == ERROR_ALREADY_EXISTS) {
        HWND other = FindWindowW(APP_CLASS, APP_TITLE);
        if (other) {
            PostMessageW(other, WM_OPENUI, 0, 0);
        }
        return 0;
    }

    ZeroMemory(&wc, sizeof(wc));
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = tray_proc;
    wc.hInstance = g_inst;
    wc.hIcon = LoadIconW(g_inst, MAKEINTRESOURCEW(1));
    wc.lpszClassName = APP_CLASS;
    RegisterClassExW(&wc);

    g_traywnd = CreateWindowExW(0, APP_CLASS, APP_TITLE, WS_POPUP,
                                0, 0, 0, 0, NULL, NULL, g_inst, NULL);
    if (!g_traywnd) {
        fail_box(L"Could not start the tray icon.");
        return 1;
    }

    tray_add();
    SetTimer(g_traywnd, 1, 1500, NULL);

    if (!start_minimised) {
        open_ui();
    }

    while (GetMessageW(&msg, NULL, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }

    if (g_hta) {
        CloseHandle(g_hta);
    }
    return 0;
}

/* ==========================================================================
   UNINSTALL
   ========================================================================== */
static int do_uninstall(void)
{
    wchar_t dir[MAX_PATH];
    wchar_t exe[MAX_PATH * 2];
    wchar_t link[MAX_PATH * 2];
    wchar_t folder[MAX_PATH];
    wchar_t cmd[MAX_PATH * 6];
    int answer;

    dir_of(g_self, dir, MAX_PATH);
    path_join(exe, MAX_PATH * 2, dir, APP_EXE);

    answer = MessageBoxW(NULL,
                         L"Remove Zyon Optimizer from this PC?\n\n"
                         L"The app folder, its shortcuts and its startup entry are deleted.\n"
                         L"Windows settings that Zyon changed can still be reverted from the app "
                         L"before you remove it.",
                         L"Uninstall Zyon Optimizer",
                         MB_ICONQUESTION | MB_YESNO | MB_DEFBUTTON2);
    if (answer != IDYES) {
        return 0;
    }

    /* stop a running copy */
    {
        HWND w = FindWindowW(APP_CLASS, APP_TITLE);
        if (w) {
            PostMessageW(w, WM_CLOSE, 0, 0);
            Sleep(600);
        }
        w = FindWindowW(NULL, APP_TITLE);
        if (w) {
            PostMessageW(w, WM_CLOSE, 0, 0);
            Sleep(400);
        }
    }

    if (SHGetFolderPathW(NULL, CSIDL_PROGRAMS, NULL, SHGFP_TYPE_CURRENT, folder) == S_OK) {
        if (path_join(link, MAX_PATH * 2, folder, APP_LINK)) {
            delete_shortcut(link);
        }
    }
    if (SHGetFolderPathW(NULL, CSIDL_DESKTOPDIRECTORY, NULL, SHGFP_TYPE_CURRENT, folder) == S_OK) {
        if (path_join(link, MAX_PATH * 2, folder, APP_LINK)) {
            delete_shortcut(link);
        }
    }

    reg_delete_tree(HKEY_LOCAL_MACHINE, UNINST_KEY);
    RegDeleteKeyValueW(HKEY_CURRENT_USER, RUN_KEY, L"ZyonOptimizer");

    /* delete the folder after this process is gone */
    wsprintfW(cmd,
              L"cmd.exe /c ping -n 3 127.0.0.1 >nul & del /f /q \"%s\" & "
              L"rmdir /s /q \"%s\"", exe, dir);
    run_hidden(cmd);

    MessageBoxW(NULL, L"Zyon Optimizer has been removed. Thank you for trying it!",
                L"Uninstall complete", MB_ICONINFORMATION | MB_OK);
    return 0;
}

/* ==========================================================================
   ENTRY POINT
   ========================================================================== */
int WINAPI WinMain(HINSTANCE instance, HINSTANCE prev, LPSTR cmdline, int show)
{
    wchar_t self_dir[MAX_PATH];
    wchar_t hta[MAX_PATH * 2];
    LPWSTR cl;
    int force_setup = 0;
    int tray_only = 0;
    int uninstall = 0;

    (void)prev;
    (void)cmdline;
    (void)show;

    g_inst = instance;
    GetModuleFileNameW(NULL, g_self, MAX_PATH);
    dir_of(g_self, self_dir, MAX_PATH);

    g_bg = CreateSolidBrush(RGB(255, 255, 255));
    g_font_ui = CreateFontW(-15, 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET,
                            OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY,
                            DEFAULT_PITCH | FF_DONTCARE, L"Segoe UI");
    g_font_bold = CreateFontW(-15, 0, 0, 0, FW_SEMIBOLD, 0, 0, 0, DEFAULT_CHARSET,
                              OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY,
                              DEFAULT_PITCH | FF_DONTCARE, L"Segoe UI");
    g_font_big = CreateFontW(-32, 0, 0, 0, FW_SEMIBOLD, 0, 0, 0, DEFAULT_CHARSET,
                             OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY,
                             DEFAULT_PITCH | FF_DONTCARE, L"Segoe UI");
    g_font_small = CreateFontW(-13, 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET,
                               OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY,
                               DEFAULT_PITCH | FF_DONTCARE, L"Segoe UI");

    CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    SetProcessDPIAware();

    cl = GetCommandLineW();
    if (wcsstr(cl, L"--setup")) {
        force_setup = 1;
    }
    if (wcsstr(cl, L"--tray") || wcsstr(cl, L"--silent")) {
        tray_only = 1;
    }
    if (wcsstr(cl, L"--uninstall")) {
        uninstall = 1;
    }

    if (uninstall) {
        return do_uninstall();
    }

    path_join(hta, MAX_PATH * 2, self_dir, APP_HTA);

    if (!force_setup && file_exists(hta)) {
        return run_app(tray_only);
    }

    return run_setup();
}
