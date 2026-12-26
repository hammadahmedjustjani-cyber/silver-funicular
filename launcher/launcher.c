#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shlobj.h>
#include <stdio.h>

#include "payload.h"

#define APP_TITLE   L"ZYOON Free Optimizer"
#define APP_SUBDIR  L"ZyoonOptimizer"

/* ------------------------------------------------------------------ utils */
static int path_join(wchar_t *out, size_t cap, const wchar_t *base, const wchar_t *tail)
{
    if (wcslen(base) + wcslen(tail) + 2 >= cap) {
        return 0;
    }
    wsprintfW(out, L"%s\\%s", base, tail);
    return 1;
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
    return GetFileAttributesW(tmp) != INVALID_FILE_ATTRIBUTES;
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

static void fail(const wchar_t *what)
{
    wchar_t msg[1024];
    wsprintfW(msg, L"%s\n\nError code: %lu", what, (unsigned long)GetLastError());
    MessageBoxW(NULL, msg, APP_TITLE, MB_ICONERROR | MB_OK);
}

/* ------------------------------------------------------------------ main */
int WINAPI WinMain(HINSTANCE instance, HINSTANCE prev, LPSTR cmdline, int show)
{
    wchar_t app_data[MAX_PATH];
    wchar_t app_dir[MAX_PATH];
    wchar_t hta_path[MAX_PATH];
    wchar_t mshta[MAX_PATH];
    wchar_t sys_dir[MAX_PATH];
    wchar_t command[MAX_PATH * 3];
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    HWND existing;
    unsigned int i;

    (void)instance;
    (void)prev;
    (void)cmdline;
    (void)show;

    /* one instance: focus the window that is already open */
    existing = FindWindowW(NULL, APP_TITLE);
    if (existing) {
        ShowWindow(existing, SW_RESTORE);
        SetForegroundWindow(existing);
        return 0;
    }

    if (FAILED(SHGetFolderPathW(NULL, CSIDL_LOCAL_APPDATA, NULL,
                                SHGFP_TYPE_CURRENT, app_data))) {
        fail(L"Could not locate your AppData folder.");
        return 1;
    }

    if (!path_join(app_dir, MAX_PATH, app_data, APP_SUBDIR)) {
        fail(L"Install path is too long.");
        return 1;
    }
    if (!ensure_dir(app_dir)) {
        fail(L"Could not create the application folder.");
        return 1;
    }

    /* unpack the app (HTA + UI + PowerShell engine) */
    for (i = 0; i < PAYLOAD_COUNT; i++) {
        wchar_t rel[MAX_PATH];
        wchar_t full[MAX_PATH];
        wchar_t *slash;

        make_wide(FILES[i].name, rel, MAX_PATH);
        for (slash = rel; *slash; slash++) {
            if (*slash == L'/') {
                *slash = L'\\';
            }
        }
        if (!path_join(full, MAX_PATH, app_dir, rel)) {
            fail(L"Payload path is too long.");
            return 1;
        }
        slash = wcsrchr(full, L'\\');
        if (slash) {
            *slash = 0;
            ensure_dir(full);
            *slash = L'\\';
        }
        if (!write_file(full, FILES[i].data, FILES[i].len)) {
            fail(L"Could not write the application files.");
            return 1;
        }
    }

    if (!path_join(hta_path, MAX_PATH, app_dir, L"ZyoonOptimizer.hta")) {
        fail(L"Payload path is too long.");
        return 1;
    }

    if (!GetSystemDirectoryW(sys_dir, MAX_PATH)) {
        fail(L"Could not find the Windows system folder.");
        return 1;
    }
    path_join(mshta, MAX_PATH, sys_dir, L"mshta.exe");

    wsprintfW(command, L"\"%s\" \"%s\"", mshta, hta_path);

    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    ZeroMemory(&pi, sizeof(pi));

    if (!CreateProcessW(mshta, command, NULL, NULL, FALSE, 0, NULL, app_dir,
                        &si, &pi)) {
        fail(L"Could not start the ZYOON interface (mshta.exe).");
        return 1;
    }

    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
    return 0;
}
