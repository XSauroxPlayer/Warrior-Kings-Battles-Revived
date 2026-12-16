// Warrior Kings: Battles Revived launcher: choose language and mod, write [Revived] in WKBRevived.ini, start the game.
#define WIN32_LEAN_AND_MEAN
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <commctrl.h>
#include <shellapi.h>
#include <string>
#include <vector>

#pragma comment(linker, "\"/manifestdependency:type='win32' name='Microsoft.Windows.Common-Controls' version='6.0.0.0' processorArchitecture='*' publicKeyToken='6595b64144ccf1df' language='*'\"")

static const wchar_t kGameExe[] = L"Warrior Kings - Battles.exe";

enum { IDC_LANG = 100, IDC_MOD, IDC_INFO, IDC_PLAY, IDC_QUIT, IDC_LANG_LABEL, IDC_MOD_LABEL };

struct Text { const wchar_t *en, *it; };
static const Text kTitle = { L"Warrior Kings: Battles Revived", L"Warrior Kings: Battles Revived" };
static const Text kLanguage = { L"Language", L"Lingua" };
static const Text kMod = { L"Game", L"Gioco" };
static const Text kPlay = { L"Play", L"Gioca" };
static const Text kQuit = { L"Quit", L"Esci" };
static const Text kBase = { L"Warrior Kings: Battles (original)", L"Warrior Kings: Battles (originale)" };
static const Text kNoExe = { L"Warrior Kings - Battles.exe was not found next to the launcher.",
                             L"Warrior Kings - Battles.exe non si trova accanto al launcher." };
static const Text kRunning = { L"The game is already running.", L"Il gioco è già avviato." };

struct ModInfo { const wchar_t *folder; Text about; };
static const ModInfo kKnownMods[] = {
	{ L"", { L"The original game, with the unofficial patch, the map packs and the fixes of this edition.",
	         L"Il gioco originale, con la patch non ufficiale, i map pack e le correzioni di questa edizione." } },
	{ L"WKB Plus", { L"WKB Plus 9.5 by S8n9: rebalanced units, new buildings and abilities.",
	                 L"WKB Plus 9.5 di S8n9: unità ribilanciate, nuovi edifici e abilità." } },
	{ L"WKB Plus Addon", { L"WKB Plus Addon Pack 3.3 by S8n9: WKB Plus with the Saracen faction.",
	                       L"WKB Plus Addon Pack 3.3 di S8n9: WKB Plus con la fazione saracena." } },
	{ L"Grand Saljukis", { L"Grand Saljukis 3.1: the Saljuki faction with its own units, heroes and wonders.",
	                       L"Grand Saljukis 3.1: la fazione saljuki con unità, eroi e meraviglie proprie." } },
	{ L"B-MOD", { L"B-MOD (Warrior Kings Battles 2) by Bast: new civilizations, units and rules. Made for multiplayer: the computer players are weak.",
	              L"B-MOD (Warrior Kings Battles 2) di Bast: nuove civiltà, unità e regole. Pensata per il multigiocatore: il computer gioca male." } },
};

static std::wstring g_dir, g_ini;
static std::vector<std::wstring> g_mods;   // "" = base game
static bool g_it;
static HFONT g_font, g_bold;
static HWND g_wnd;

static const wchar_t *T(const Text &t) { return g_it ? t.it : t.en; }

static std::wstring IniGet(const wchar_t *key, const wchar_t *def)
{
	wchar_t buf[260];
	GetPrivateProfileStringW(L"Revived", key, def, buf, 260, g_ini.c_str());
	return buf;
}

static void FindMods()
{
	g_mods.assign(1, L"");
	WIN32_FIND_DATAW fd;
	HANDLE h = FindFirstFileW((g_dir + L"\\Mods\\*").c_str(), &fd);
	if(h == INVALID_HANDLE_VALUE) return;
	do {
		if((fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) && fd.cFileName[0] != L'.') g_mods.push_back(fd.cFileName);
	} while(FindNextFileW(h, &fd));
	FindClose(h);
}

static std::wstring ModLabel(const std::wstring &m) { return m.empty() ? T(kBase) : m; }

static const wchar_t *ModAbout(const std::wstring &m)
{
	for(const ModInfo &k : kKnownMods)
		if(!_wcsicmp(k.folder, m.c_str())) return T(k.about);
	return L"";
}

static int SelectedMod() { return (int)SendDlgItemMessageW(g_wnd, IDC_MOD, CB_GETCURSEL, 0, 0); }

static void UpdateTexts()
{
	SetWindowTextW(g_wnd, T(kTitle));
	SetDlgItemTextW(g_wnd, IDC_LANG_LABEL, T(kLanguage));
	SetDlgItemTextW(g_wnd, IDC_MOD_LABEL, T(kMod));
	SetDlgItemTextW(g_wnd, IDC_PLAY, T(kPlay));
	SetDlgItemTextW(g_wnd, IDC_QUIT, T(kQuit));
	int sel = SelectedMod();
	HWND combo = GetDlgItem(g_wnd, IDC_MOD);
	SendMessageW(combo, CB_RESETCONTENT, 0, 0);
	for(const std::wstring &m : g_mods) SendMessageW(combo, CB_ADDSTRING, 0, (LPARAM)ModLabel(m).c_str());
	SendMessageW(combo, CB_SETCURSEL, sel < 0 ? 0 : sel, 0);
	SetDlgItemTextW(g_wnd, IDC_INFO, ModAbout(g_mods[SelectedMod()]));
}

static bool GameRunning()
{
	HANDLE m = OpenMutexW(SYNCHRONIZE, FALSE, L"WKBRevivedRunning");
	if(m) CloseHandle(m);
	return m != nullptr;
}

static void Play()
{
	std::wstring exe = g_dir + L"\\" + kGameExe;
	if(GetFileAttributesW(exe.c_str()) == INVALID_FILE_ATTRIBUTES) {
		MessageBoxW(g_wnd, T(kNoExe), T(kTitle), MB_ICONERROR);
		return;
	}
	if(GameRunning()) {
		MessageBoxW(g_wnd, T(kRunning), T(kTitle), MB_ICONINFORMATION);
		return;
	}
	WritePrivateProfileStringW(L"Revived", L"Language", g_it ? L"it" : L"en", g_ini.c_str());
	WritePrivateProfileStringW(L"Revived", L"Mod", g_mods[SelectedMod()].c_str(), g_ini.c_str());
	STARTUPINFOW si{ sizeof(si) };
	PROCESS_INFORMATION pi{};
	std::wstring cmd = L"\"" + exe + L"\"";
	if(!CreateProcessW(exe.c_str(), &cmd[0], nullptr, nullptr, FALSE, 0, nullptr, g_dir.c_str(), &si, &pi)) {
		wchar_t msg[300];
		swprintf_s(msg, L"CreateProcess: error %lu", GetLastError());
		MessageBoxW(g_wnd, msg, T(kTitle), MB_ICONERROR);
		return;
	}
	CloseHandle(pi.hThread);
	CloseHandle(pi.hProcess);
	DestroyWindow(g_wnd);
}

static HWND Child(const wchar_t *cls, const wchar_t *text, DWORD style, int x, int y, int w, int h, int id, HFONT font)
{
	HWND c = CreateWindowExW(0, cls, text, WS_CHILD | WS_VISIBLE | style, x, y, w, h, g_wnd, (HMENU)(INT_PTR)id,
	                         GetModuleHandleW(nullptr), nullptr);
	SendMessageW(c, WM_SETFONT, (WPARAM)font, FALSE);
	return c;
}

static LRESULT CALLBACK WndProc(HWND wnd, UINT msg, WPARAM wp, LPARAM lp)
{
	switch(msg) {
	case WM_COMMAND:
		switch(LOWORD(wp)) {
		case IDC_LANG:
			if(HIWORD(wp) == CBN_SELCHANGE) {
				g_it = SendDlgItemMessageW(wnd, IDC_LANG, CB_GETCURSEL, 0, 0) == 1;
				UpdateTexts();
			}
			return 0;
		case IDC_MOD:
			if(HIWORD(wp) == CBN_SELCHANGE) SetDlgItemTextW(wnd, IDC_INFO, ModAbout(g_mods[SelectedMod()]));
			return 0;
		case IDC_PLAY: case IDOK: Play(); return 0;
		case IDC_QUIT: case IDCANCEL: DestroyWindow(wnd); return 0;
		}
		break;
	case WM_CTLCOLORSTATIC:
		SetBkMode((HDC)wp, TRANSPARENT);
		return (LRESULT)GetSysColorBrush(COLOR_WINDOW);
	case WM_DESTROY:
		PostQuitMessage(0);
		return 0;
	}
	return DefWindowProcW(wnd, msg, wp, lp);
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE, LPWSTR, int show)
{
	SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
	wchar_t path[MAX_PATH];
	GetModuleFileNameW(nullptr, path, MAX_PATH);
	*wcsrchr(path, L'\\') = 0;
	g_dir = path;
	g_ini = g_dir + L"\\WKBRevived.ini";
	FindMods();
	std::wstring lang = IniGet(L"Language", L"");
	g_it = lang.empty() ? PRIMARYLANGID(GetUserDefaultUILanguage()) == LANG_ITALIAN : lang == L"it";
	std::wstring mod = IniGet(L"Mod", L"");

	INITCOMMONCONTROLSEX icc{ sizeof(icc), ICC_STANDARD_CLASSES };
	InitCommonControlsEx(&icc);
	NONCLIENTMETRICSW ncm{ sizeof(ncm) };
	SystemParametersInfoW(SPI_GETNONCLIENTMETRICS, sizeof(ncm), &ncm, 0);
	UINT dpi = GetDpiForSystem();
	auto S = [dpi](int v) { return MulDiv(v, dpi, 96); };
	g_font = CreateFontIndirectW(&ncm.lfMessageFont);
	LOGFONTW bold = ncm.lfMessageFont;
	bold.lfWeight = FW_BOLD;
	bold.lfHeight = bold.lfHeight * 3 / 2;
	g_bold = CreateFontIndirectW(&bold);

	WNDCLASSEXW wc{ sizeof(wc) };
	wc.lpfnWndProc = WndProc;
	wc.hInstance = inst;
	wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
	wc.hbrBackground = GetSysColorBrush(COLOR_WINDOW);
	wc.lpszClassName = L"WKBRevivedLauncher";
	wc.hIcon = (HICON)LoadImageW(nullptr, (g_dir + L"\\Black_Cactus.ico").c_str(), IMAGE_ICON, 0, 0,
	                             LR_LOADFROMFILE | LR_DEFAULTSIZE);
	RegisterClassExW(&wc);

	RECT r{ 0, 0, S(460), S(250) };
	DWORD style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX;
	AdjustWindowRectExForDpi(&r, style, FALSE, 0, dpi);
	g_wnd = CreateWindowExW(0, wc.lpszClassName, T(kTitle), style, CW_USEDEFAULT, CW_USEDEFAULT, r.right - r.left,
	                        r.bottom - r.top, nullptr, nullptr, inst, nullptr);

	Child(L"STATIC", L"Warrior Kings: Battles Revived", 0, S(16), S(12), S(428), S(28), 0, g_bold);
	Child(L"STATIC", L"", 0, S(16), S(52), S(90), S(20), IDC_LANG_LABEL, g_font);
	HWND langs = Child(L"COMBOBOX", L"", CBS_DROPDOWNLIST | WS_TABSTOP, S(110), S(48), S(334), S(200), IDC_LANG, g_font);
	SendMessageW(langs, CB_ADDSTRING, 0, (LPARAM)L"English");
	SendMessageW(langs, CB_ADDSTRING, 0, (LPARAM)L"Italiano");
	SendMessageW(langs, CB_SETCURSEL, g_it ? 1 : 0, 0);
	Child(L"STATIC", L"", 0, S(16), S(88), S(90), S(20), IDC_MOD_LABEL, g_font);
	HWND mods = Child(L"COMBOBOX", L"", CBS_DROPDOWNLIST | WS_TABSTOP, S(110), S(84), S(334), S(300), IDC_MOD, g_font);
	for(const std::wstring &m : g_mods) SendMessageW(mods, CB_ADDSTRING, 0, (LPARAM)ModLabel(m).c_str());
	int sel = 0;
	for(size_t i = 0; i < g_mods.size(); i++)
		if(!_wcsicmp(g_mods[i].c_str(), mod.c_str())) sel = (int)i;
	SendMessageW(mods, CB_SETCURSEL, sel, 0);
	Child(L"STATIC", L"", 0, S(110), S(118), S(334), S(70), IDC_INFO, g_font);
	Child(L"BUTTON", L"", BS_DEFPUSHBUTTON | WS_TABSTOP, S(252), S(202), S(92), S(30), IDC_PLAY, g_font);
	Child(L"BUTTON", L"", WS_TABSTOP, S(352), S(202), S(92), S(30), IDC_QUIT, g_font);
	UpdateTexts();

	ShowWindow(g_wnd, show);
	SetFocus(GetDlgItem(g_wnd, IDC_PLAY));
	MSG msg;
	while(GetMessageW(&msg, nullptr, 0, 0)) {
		if(IsDialogMessageW(g_wnd, &msg)) continue;
		TranslateMessage(&msg);
		DispatchMessageW(&msg);
	}
	return 0;
}
