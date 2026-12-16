// Warrior Kings: Battles Revived additions to the WK Universal Unofficial Patch (1.23 exe only):
//  - settings in WKBRevived.ini next to the exe (game registry settings and UUP options);
//  - mounts map packs, the chosen mod and our language/fix archives;
//  - one saved games folder per mod;
//  - every Kingmaker general unlocked in the player's profile.
#include "global.h"
#include "revived.h"
#include <algorithm>
#include <mutex>
#include <string>
#include <vector>

static wchar_t g_gameDir[MAX_PATH];   // exe folder, no trailing backslash
static wchar_t g_ini[MAX_PATH];
static wchar_t g_mod[64];             // folder under Mods\, empty = base game
static wchar_t g_lang[8];             // "en" or "it"
static std::wstring g_savedDir;       // relative to the game folder, as the game expects ("saved\...")
static FILE *g_log;

void RevLog(const char *fmt, ...)
{
	if(!g_log) return;
	static std::mutex lock;   // the sound log writes from DirectSound threads too
	std::lock_guard<std::mutex> l(lock);
	va_list ap;
	va_start(ap, fmt);
	vfprintf(g_log, fmt, ap);
	va_end(ap);
	fputc('\n', g_log);
	fflush(g_log);
}

const wchar_t *RevIniPath() { return g_ini; }

int RevIniInt(const wchar_t *section, const wchar_t *key, int def)
{
	return (int)GetPrivateProfileIntW(section, key, def, g_ini);
}

static std::wstring IniString(const wchar_t *section, const wchar_t *key, const wchar_t *def)
{
	wchar_t buf[512];
	GetPrivateProfileStringW(section, key, def, buf, (DWORD)std::size(buf), g_ini);
	return buf;
}

void RevInit()
{
	GetModuleFileNameW(nullptr, g_gameDir, MAX_PATH);
	*wcsrchr(g_gameDir, L'\\') = 0;
	swprintf_s(g_ini, L"%s\\WKBRevived.ini", g_gameDir);
	CreateMutexW(nullptr, FALSE, L"WKBRevivedRunning");   // lets the launcher see the game is running

	if(GetPrivateProfileIntW(L"Revived", L"Log", 1, g_ini)) {
		wchar_t path[MAX_PATH];
		swprintf_s(path, L"%s\\WKBRevived.log", g_gameDir);
		g_log = _wfsopen(path, L"w", _SH_DENYWR);
	}
	wcsncpy_s(g_mod, IniString(L"Revived", L"Mod", L"").c_str(), _TRUNCATE);
	wcsncpy_s(g_lang, IniString(L"Revived", L"Language", L"en").c_str(), _TRUNCATE);
	_wcslwr_s(g_lang);
	RevLog("WKB Revived: mod '%S', language '%S'", *g_mod ? g_mod : L"(base)", g_lang);
}

// ---------------------------------------------------------------------------------------------
// Registry -> ini. The game keeps its settings under HKLM\Software\Black Cactus\Warrior Kings
// Battles (written to the VirtualStore without admin rights). Keys below "Software\Black Cactus"
// become ini sections: the WKB key itself is [Game], its subkeys keep their name ([Renderer]...).
// Values: DWORD as a signed number, REG_SZ as text ("sz:" prefix when it would look like
// something else), other types as "hex:<bytes>".

static const char kRoot[] = "software\\black cactus";
static const char kWkb[] = "software\\black cactus\\warrior kings battles";
static std::vector<std::wstring> g_keys;   // fake HKEY = kFakeBase + index
static const uintptr_t kFakeBase = 0x7EC00000;

static bool IsFake(HKEY k) { return (uintptr_t)k >= kFakeBase && (uintptr_t)k < kFakeBase + g_keys.size(); }
static const std::wstring &FakeSection(HKEY k) { return g_keys[(uintptr_t)k - kFakeBase]; }

static HKEY MakeFake(const std::string &lowerPath)
{
	std::wstring section;
	if(lowerPath.size() == sizeof(kWkb) - 1 && lowerPath == kWkb)
		section = L"Game";
	else {
		const char *rest = lowerPath.c_str() + (lowerPath.compare(0, sizeof(kWkb) - 1, kWkb) == 0 && lowerPath[sizeof(kWkb) - 1] == '\\'
			? sizeof(kWkb) : sizeof(kRoot));
		for(; *rest; rest++) section += (wchar_t)(uchar)*rest;
	}
	for(size_t i = 0; i < g_keys.size(); i++)
		if(g_keys[i] == section) return (HKEY)(kFakeBase + i);
	g_keys.push_back(section);
	return (HKEY)(kFakeBase + g_keys.size() - 1);
}

// Full lower-case path of hKey\sub if it lies under Software\Black Cactus, else empty.
static std::string BlackCactusPath(HKEY hKey, const char *sub)
{
	std::string p;
	if(IsFake(hKey)) {
		const std::wstring &s = FakeSection(hKey);
		p = s == L"Game" ? kWkb : std::string(kRoot);
		if(s != L"Game") { p += '\\'; for(wchar_t c : s) p += (char)c; }
	}
	else if(hKey != HKEY_LOCAL_MACHINE && hKey != HKEY_CURRENT_USER)
		return {};
	std::string s = sub ? sub : "";
	for(char &c : s) c = (char)tolower((uchar)c);
	while(!s.empty() && s.back() == '\\') s.pop_back();
	if(!s.empty()) p += p.empty() ? s : "\\" + s;
	if(p.compare(0, sizeof(kRoot) - 1, kRoot) != 0 || (p.size() > sizeof(kRoot) - 1 && p[sizeof(kRoot) - 1] != '\\'))
		return {};
	return p;
}

static LONG WINAPI myRegCreateKeyExA(HKEY hKey, LPCSTR sub, DWORD res, LPSTR cls, DWORD opt, REGSAM sam,
	LPSECURITY_ATTRIBUTES sa, PHKEY out, LPDWORD disp)
{
	std::string p = BlackCactusPath(hKey, sub);
	if(p.empty())
		return RegCreateKeyExA(hKey, sub, res, cls, opt, sam, sa, out, disp);
	*out = MakeFake(p);
	if(disp) *disp = REG_OPENED_EXISTING_KEY;
	return ERROR_SUCCESS;
}

static LONG WINAPI myRegOpenKeyExA(HKEY hKey, LPCSTR sub, DWORD opt, REGSAM sam, PHKEY out)
{
	std::string p = BlackCactusPath(hKey, sub);
	if(p.empty())
		return RegOpenKeyExA(hKey, sub, opt, sam, out);
	*out = MakeFake(p);
	return ERROR_SUCCESS;
}

static LONG WINAPI myRegCloseKey(HKEY hKey)
{
	return IsFake(hKey) ? ERROR_SUCCESS : RegCloseKey(hKey);
}

static bool LooksNumber(const char *s)
{
	if(*s == '-') s++;
	if(!*s) return false;
	for(; *s; s++) if(*s < '0' || *s > '9') return false;
	return true;
}

static LONG WINAPI myRegQueryValueExA(HKEY hKey, LPCSTR name, LPDWORD res, LPDWORD type, LPBYTE data, LPDWORD cb)
{
	if(!IsFake(hKey))
		return RegQueryValueExA(hKey, name, res, type, data, cb);
	char sec[128], val[4096];
	WideCharToMultiByte(CP_ACP, 0, FakeSection(hKey).c_str(), -1, sec, sizeof(sec), nullptr, nullptr);
	char iniA[MAX_PATH];
	WideCharToMultiByte(CP_ACP, 0, g_ini, -1, iniA, sizeof(iniA), nullptr, nullptr);
	GetPrivateProfileStringA(sec, name && *name ? name : "(default)", "\x01", val, sizeof(val), iniA);
	if(val[0] == 1)
		return ERROR_FILE_NOT_FOUND;

	BYTE buf[2048]; DWORD n, t;
	if(LooksNumber(val)) {
		t = REG_DWORD; n = 4;
		*(DWORD*)buf = (DWORD)strtoll(val, nullptr, 10);
	}
	else if(!strncmp(val, "hex:", 4)) {
		t = REG_BINARY; n = 0;
		for(const char *h = val + 4; h[0] && h[1] && n < sizeof(buf); h += 2) {
			unsigned v; sscanf_s(h, "%2x", &v); buf[n++] = (BYTE)v;
		}
	}
	else {
		const char *s = !strncmp(val, "sz:", 3) ? val + 3 : val;
		t = REG_SZ; n = (DWORD)strlen(s) + 1;
		memcpy(buf, s, n);
	}
	if(type) *type = t;
	if(!cb) return data ? ERROR_INVALID_PARAMETER : ERROR_SUCCESS;
	DWORD have = *cb;
	*cb = n;
	if(!data) return ERROR_SUCCESS;
	if(have < n) return ERROR_MORE_DATA;
	memcpy(data, buf, n);
	return ERROR_SUCCESS;
}

static LONG SetFake(HKEY hKey, const char *name, DWORD type, const BYTE *data, DWORD cb)
{
	std::string v;
	if(type == REG_DWORD && cb >= 4)
		v = std::to_string((int)*(const DWORD*)data);
	else if(type == REG_SZ || type == REG_EXPAND_SZ) {
		v.assign((const char*)data, strnlen((const char*)data, cb));
		if(LooksNumber(v.c_str()) || !v.compare(0, 4, "hex:") || !v.compare(0, 3, "sz:") || (!v.empty() && (v[0] == '"' || v[0] == ' ' || v.back() == ' ')))
			v = "sz:" + v;
	}
	else {
		static const char hx[] = "0123456789abcdef";
		v = "hex:";
		for(DWORD i = 0; i < cb; i++) { v += hx[data[i] >> 4]; v += hx[data[i] & 15]; }
	}
	char sec[128], iniA[MAX_PATH];
	WideCharToMultiByte(CP_ACP, 0, FakeSection(hKey).c_str(), -1, sec, sizeof(sec), nullptr, nullptr);
	WideCharToMultiByte(CP_ACP, 0, g_ini, -1, iniA, sizeof(iniA), nullptr, nullptr);
	WritePrivateProfileStringA(sec, name && *name ? name : "(default)", v.c_str(), iniA);
	return ERROR_SUCCESS;
}

static LONG WINAPI myRegSetValueExA(HKEY hKey, LPCSTR name, DWORD res, DWORD type, const BYTE *data, DWORD cb)
{
	if(!IsFake(hKey))
		return RegSetValueExA(hKey, name, res, type, data, cb);
	return SetFake(hKey, name, type, data, cb);
}

static LONG WINAPI myRegSetValueExW(HKEY hKey, LPCWSTR name, DWORD res, DWORD type, const BYTE *data, DWORD cb)
{
	if(!IsFake(hKey))
		return RegSetValueExW(hKey, name, res, type, data, cb);
	char nameA[256] = "";
	if(name) WideCharToMultiByte(CP_ACP, 0, name, -1, nameA, sizeof(nameA), nullptr, nullptr);
	if(type == REG_SZ || type == REG_EXPAND_SZ) {   // store the ANSI form; game reads with the A function
		char s[2048];
		WideCharToMultiByte(CP_ACP, 0, (const wchar_t*)data, cb / 2, s, sizeof(s) - 1, nullptr, nullptr);
		s[sizeof(s) - 1] = 0;
		return SetFake(hKey, nameA, REG_SZ, (const BYTE*)s, (DWORD)strlen(s) + 1);
	}
	return SetFake(hKey, nameA, type, data, cb);
}

// ---------------------------------------------------------------------------------------------
// Archives. At 0x75098C, right after the game mounted data.bcp and every *.bcp of its folder,
// and before it mounts "saved", we mount our own list with the game's own function
// Mount(list, name without ".bcp", 1, 1) at 0x750660 (thiscall on the file system object).

typedef char(__thiscall *ftMountArchive)(void *fs, void *list, const wchar_t *name, int isArchive, int noFolder);
static const ftMountArchive MountArchive = (ftMountArchive)0x750660;
static std::vector<std::wstring> g_archives;   // full paths without ".bcp"
static const wchar_t *g_savedPtr = L"saved";

static void AddArchives(const std::wstring &pattern)   // folder\*.bcp, sorted by name
{
	std::wstring dir = pattern.substr(0, pattern.rfind(L'\\') + 1);
	std::vector<std::wstring> found;
	WIN32_FIND_DATAW fd;
	HANDLE h = FindFirstFileW(pattern.c_str(), &fd);
	if(h == INVALID_HANDLE_VALUE) return;
	do {
		if(!(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY))
			found.push_back(dir + fd.cFileName);
	} while(FindNextFileW(h, &fd));
	FindClose(h);
	std::sort(found.begin(), found.end());
	for(auto &f : found) {
		size_t dot = f.rfind(L'.');
		if(dot != std::wstring::npos && !_wcsicmp(f.c_str() + dot, L".bcp"))
			g_archives.push_back(f.substr(0, dot));
	}
}

static void AddArchive(const std::wstring &pathNoExt)
{
	if(GetFileAttributesW((pathNoExt + L".bcp").c_str()) != INVALID_FILE_ATTRIBUTES)
		g_archives.push_back(pathNoExt);
	else
		RevLog("missing archive %S.bcp", pathNoExt.c_str());
}

static void CopyTree(const std::wstring &from, const std::wstring &to)
{
	CreateDirectoryW(to.c_str(), nullptr);
	WIN32_FIND_DATAW fd;
	HANDLE h = FindFirstFileW((from + L"\\*").c_str(), &fd);
	if(h == INVALID_HANDLE_VALUE) return;
	do {
		if(!wcscmp(fd.cFileName, L".") || !wcscmp(fd.cFileName, L"..")) continue;
		std::wstring a = from + L"\\" + fd.cFileName, b = to + L"\\" + fd.cFileName;
		if(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) CopyTree(a, b);
		else CopyFileW(a.c_str(), b.c_str(), TRUE);
	} while(FindNextFileW(h, &fd));
	FindClose(h);
}

// ---------------------------------------------------------------------------------------------
// Unlocked generals. Kingmaker generals become selectable once beaten in the campaign; the game keeps their
// names in <saved>\Users\Global.usr (UTF-16, "Unlocked_Generals" ... "Unlocked_Generals_End"). Before the
// game reads it, add every general of Revived\<mod>_generals.txt (made by tools\build.py from the game set).
// [Revived] UnlockGenerals=0 turns it off.

static std::vector<std::wstring> ReadLinesUtf8(const std::wstring &path)
{
	std::vector<std::wstring> out;
	FILE *f = _wfopen(path.c_str(), L"rb");
	if(!f) return out;
	std::string text;
	char buf[4096];
	for(size_t n; (n = fread(buf, 1, sizeof(buf), f)) > 0; ) text.append(buf, n);
	fclose(f);
	size_t pos = 0;
	while(pos < text.size()) {
		size_t end = text.find('\n', pos);
		if(end == std::string::npos) end = text.size();
		std::string line = text.substr(pos, end - pos);
		if(!line.empty() && line.back() == '\r') line.pop_back();
		if(!line.empty()) {
			std::wstring w(line.size(), 0);
			w.resize(MultiByteToWideChar(CP_UTF8, 0, line.data(), (int)line.size(), &w[0], (int)w.size()));
			out.push_back(w);
		}
		pos = end + 1;
	}
	return out;
}

static std::wstring Trim(const std::wstring &s)
{
	size_t a = s.find_first_not_of(L" \t"), b = s.find_last_not_of(L" \t");
	return a == std::wstring::npos ? L"" : s.substr(a, b - a + 1);
}

static void UnlockGenerals(const std::wstring &usrPath, const std::wstring &listPath)
{
	std::vector<std::wstring> all = ReadLinesUtf8(listPath);
	if(all.empty()) { RevLog("unlock generals: %S missing or empty", listPath.c_str()); return; }

	// Current profile as lines (UTF-16LE with BOM), or a new one.
	std::vector<std::wstring> lines;
	if(FILE *f = _wfopen(usrPath.c_str(), L"rb")) {
		std::wstring text;
		wchar_t buf[2048];
		for(size_t n; (n = fread(buf, sizeof(wchar_t), std::size(buf), f)) > 0; ) text.append(buf, n);
		fclose(f);
		if(!text.empty() && text[0] == 0xFEFF) text.erase(0, 1);
		size_t pos = 0;
		while(pos <= text.size()) {
			size_t end = text.find(L'\n', pos);
			if(end == std::wstring::npos) end = text.size();
			std::wstring line = text.substr(pos, end - pos);
			if(!line.empty() && line.back() == L'\r') line.pop_back();
			lines.push_back(line);
			pos = end + 1;
		}
	}
	auto find = [&](const wchar_t *key) {
		for(size_t i = 0; i < lines.size(); i++) if(Trim(lines[i]) == key) return (int)i;
		return -1;
	};
	if(find(L"User") < 0 || find(L"End_User") < 0) {
		GUID g;
		CoCreateGuid(&g);
		wchar_t guid[128];
		swprintf_s(guid, L"\tGuid {%d %u %u %u %u %u %u %u %u %u %u}", (int)g.Data1, g.Data2, g.Data3,
			g.Data4[0], g.Data4[1], g.Data4[2], g.Data4[3], g.Data4[4], g.Data4[5], g.Data4[6], g.Data4[7]);
		lines = { L"User", L"", L"\tName \"Global\"", L"", guid, L"", L"End_User", L"" };
	}

	int begin = find(L"Unlocked_Generals"), end = find(L"Unlocked_Generals_End");
	std::vector<std::wstring> have;
	if(begin >= 0 && end > begin) {
		for(int i = begin + 1; i < end; i++) {
			std::wstring t = Trim(lines[i]);
			if(t.size() >= 2 && t.front() == L'"' && t.back() == L'"') have.push_back(t.substr(1, t.size() - 2));
		}
		lines.erase(lines.begin() + begin, lines.begin() + end + 1);
	} else {
		begin = find(L"End_User");
		lines.insert(lines.begin() + begin, L"");   // blank line between the new section and End_User
	}
	int added = 0;
	for(auto &n : all)
		if(std::find(have.begin(), have.end(), n) == have.end()) { have.push_back(n); added++; }
	if(!added) { RevLog("unlock generals: all %d already unlocked", (int)have.size()); return; }

	std::vector<std::wstring> section = { L"\tUnlocked_Generals", L"" };
	for(auto &n : have) section.push_back(L"\t\t\"" + n + L"\"");
	section.insert(section.end(), { L"", L"\tUnlocked_Generals_End" });
	lines.insert(lines.begin() + begin, section.begin(), section.end());

	std::wstring text = L"\xFEFF";
	for(size_t i = 0; i < lines.size(); i++) {
		text += lines[i];
		if(i + 1 < lines.size()) text += L"\r\n";
	}
	std::wstring tmp = usrPath + L".tmp";
	FILE *f = _wfopen(tmp.c_str(), L"wb");
	if(!f) { RevLog("unlock generals: cannot write %S", tmp.c_str()); return; }
	bool ok = fwrite(text.data(), sizeof(wchar_t), text.size(), f) == text.size();
	ok = !fclose(f) && ok;
	if(ok && MoveFileExW(tmp.c_str(), usrPath.c_str(), MOVEFILE_REPLACE_EXISTING))
		RevLog("unlock generals: %d added, %d in %S", added, (int)have.size(), usrPath.c_str());
	else {
		DeleteFileW(tmp.c_str());
		RevLog("unlock generals: cannot write %S", usrPath.c_str());
	}
}

static void PrepareArchives()
{
	std::wstring root = g_gameDir;
	AddArchives(root + L"\\Maps\\*.bcp");
	if(*g_mod)
		AddArchives(root + L"\\Mods\\" + g_mod + L"\\*.bcp");
	std::wstring tag = *g_mod ? g_mod : L"Base";
	AddArchive(root + L"\\Revived\\" + tag + L"_" + g_lang);
	if(wcscmp(g_lang, L"en")) {
		AddArchive(root + L"\\Revived\\Voices_" + g_lang);
		AddArchive(root + L"\\Revived\\VoicesTTS_" + g_lang);   // synthetic lines (lang/voices_tts_it.tsv)
	}

	// Saved games and profiles: saved\<mod> (base game: saved). A new mod folder starts with a copy
	// of the base game's profiles (Users), so unlocked generals carry over.
	if(*g_mod) {
		g_savedDir = std::wstring(L"saved\\") + g_mod;
		std::wstring full = root + L"\\" + g_savedDir;
		CreateDirectoryW((root + L"\\saved").c_str(), nullptr);
		if(GetFileAttributesW(full.c_str()) == INVALID_FILE_ATTRIBUTES) {
			CreateDirectoryW(full.c_str(), nullptr);
			CopyTree(root + L"\\saved\\Users", full + L"\\Users");
		}
		g_savedPtr = g_savedDir.c_str();
	}
	RevLog("saved games: %S", g_savedPtr);

	if(RevIniInt(L"Revived", L"UnlockGenerals", 1)) {
		std::wstring users = root + L"\\" + g_savedPtr + L"\\Users";
		CreateDirectoryW((root + L"\\saved").c_str(), nullptr);
		CreateDirectoryW((root + L"\\" + g_savedPtr).c_str(), nullptr);
		CreateDirectoryW(users.c_str(), nullptr);
		UnlockGenerals(users + L"\\Global.usr", root + L"\\Revived\\" + tag + L"_generals.txt");
	}
}

static void __cdecl MountOurArchives(void *fs, void *list)
{
	// The game's file system resolves names against the game folder, as for the *.bcp it finds there
	// ("MapPack"): an absolute path fails, so pass the path relative to the game folder.
	size_t rootLen = wcslen(g_gameDir) + 1;
	for(auto &a : g_archives) {
		const wchar_t *rel = a.size() > rootLen && !_wcsnicmp(a.c_str(), g_gameDir, rootLen - 1) ? a.c_str() + rootLen : a.c_str();
		char ok = MountArchive(fs, list, rel, 1, 1);
		RevLog("mount %S.bcp: %s", rel, ok ? "ok" : "FAILED");
	}
}

naked void loc_75098C_MountArchives()
{
	__asm {
		pushad
		push ebx            // archive list
		push esi            // file system object
		call MountOurArchives
		add esp, 8
		popad
		push 0
		push 0
		push g_savedPtr     // was: push offset L"saved"
		mov eax, 0x750995
		jmp eax
	}
}

// ---------------------------------------------------------------------------------------------
// Profile save crash (ExceptionReport: access violation at 0x70109E). FUN_007001a0 writes the user profile;
// for every name in the profile's unlocked generals it looks the general up by name (0x5774E0 on the map at
// 0x920748) and reads byte +0x78 of the result without checking it. A profile that lists a general the current
// game set does not define (made with another mod) returns NULL there. Skip such names, as the loop does for
// generals with that flag set (0x701189 = next name).

static void LogUnknownGeneral()
{
	static bool logged;
	if(!logged)
		RevLog("profile lists a general this game set does not define: skipped (0x70109E)");
	logged = true;
}

naked void loc_70109E_UnknownGeneral()
{
	__asm {
		test eax, eax
		jz unknown
		cmp byte ptr [eax + 0x78], 0    // was: mov cl,[eax+78h] / test cl,cl / jnz 701189h
		jnz next
		mov edx, 0x7010A9               // edx and ecx are reloaded there
		jmp edx
	unknown:
		call LogUnknownGeneral
	next:
		mov edx, 0x701189
		jmp edx
	}
}

// ---------------------------------------------------------------------------------------------

void PatchStart_Revived()
{
	// IAT (made writable by the caller).
	*(void**)0x838000 = (void*)myRegSetValueExW;
	*(void**)0x838004 = (void*)myRegOpenKeyExA;
	*(void**)0x838008 = (void*)myRegSetValueExA;
	*(void**)0x83800C = (void*)myRegQueryValueExA;
	*(void**)0x838010 = (void*)myRegCloseKey;
	*(void**)0x838014 = (void*)myRegCreateKeyExA;

	if(RevIniInt(L"Revived", L"SoundLog", 0))
		PatchStart_SoundLog();

	PrepareArchives();
	static const uchar expect[] = { 0x6A, 0x00, 0x6A, 0x00, 0x68, 0xEC, 0x48, 0x90, 0x00 };
	if(!memcmp((void*)0x75098C, expect, sizeof(expect)))
		SetImmediateJump((void*)0x75098C, (uint)loc_75098C_MountArchives, 9);
	else
		RevLog("unexpected code at 0x75098C: archives not mounted");

	static const uchar expectGeneral[] = { 0x8A, 0x48, 0x78, 0x84, 0xC9, 0x0F, 0x85, 0xE0, 0x00, 0x00, 0x00 };
	if(!memcmp((void*)0x70109E, expectGeneral, sizeof(expectGeneral)))
		SetImmediateJump((void*)0x70109E, (uint)loc_70109E_UnknownGeneral, sizeof(expectGeneral));
	else
		RevLog("unexpected code at 0x70109E: profile save fix not applied");
}
