// Diagnostics for "voices cut off" ([Revived] SoundLog=1 in WKBRevived.ini): logs every DirectSound buffer
// that is stopped, released or rewound while it is still playing, with the exe addresses on the stack.
#include "global.h"
#include "revived.h"
#include <dsound.h>
#include <intrin.h>
#include <mutex>
#include <unordered_map>

namespace {

enum { kRelease = 2, kGetStatus = 9, kPlay = 12, kSetCurrentPosition = 13, kStop = 18 };

typedef HRESULT(WINAPI *ftDirectSoundCreate)(LPCGUID, LPDIRECTSOUND *, LPUNKNOWN);
typedef HRESULT(STDMETHODCALLTYPE *ftCreateSoundBuffer)(IDirectSound *, LPCDSBUFFERDESC, LPDIRECTSOUNDBUFFER *, LPUNKNOWN);
typedef HRESULT(STDMETHODCALLTYPE *ftDuplicateSoundBuffer)(IDirectSound *, LPDIRECTSOUNDBUFFER, LPDIRECTSOUNDBUFFER *);
typedef ULONG(STDMETHODCALLTYPE *ftRelease)(IDirectSoundBuffer *);
typedef HRESULT(STDMETHODCALLTYPE *ftPlay)(IDirectSoundBuffer *, DWORD, DWORD, DWORD);
typedef HRESULT(STDMETHODCALLTYPE *ftSetCurrentPosition)(IDirectSoundBuffer *, DWORD);
typedef HRESULT(STDMETHODCALLTYPE *ftStop)(IDirectSoundBuffer *);

struct Originals { ftRelease release; ftPlay play; ftSetCurrentPosition setPos; ftStop stop; };
struct Playing { DWORD start; DWORD bytes; DWORD bytesPerSec; };

ftDirectSoundCreate realDirectSoundCreate;
ftCreateSoundBuffer realCreateSoundBuffer;
ftDuplicateSoundBuffer realDuplicateSoundBuffer;
std::mutex g_lock;
std::unordered_map<void **, Originals> g_vtables;   // buffer vtable -> original methods
std::unordered_map<void *, Playing> g_playing;      // buffer -> last Play()
unsigned g_cuts;

const Originals &Orig(IDirectSoundBuffer *b)
{
	std::lock_guard<std::mutex> l(g_lock);
	return g_vtables.at(*(void ***)b);
}

void Patch(void **slot, void *fn)
{
	DWORD old;
	VirtualProtect(slot, sizeof(void *), PAGE_EXECUTE_READWRITE, &old);
	*slot = fn;
	VirtualProtect(slot, sizeof(void *), old, &old);
}

// Return addresses into the exe's code found on the stack (no frame pointers in the exe, so a scan).
void Callers(void **sp, char *out, size_t n)
{
	int found = 0;
	size_t len = 0;
	out[0] = 0;
	for(int i = 0; i < 64 && found < 8; i++) {
		uintptr_t v = (uintptr_t)sp[i];
		if(v < 0x401006 || v >= 0x838000) continue;
		const uchar *p = (const uchar *)v;
		if(p[-5] != 0xE8 && p[-2] != 0xFF && p[-3] != 0xFF && p[-6] != 0xFF) continue;
		len += snprintf(out + len, n - len, " %06X", (unsigned)v);
		found++;
	}
}

// Called before a buffer is stopped, released or rewound.
void Check(IDirectSoundBuffer *b, const char *what, void **sp, bool lastRelease)
{
	DWORD status = 0, play = 0, write = 0;
	if(FAILED(b->GetStatus(&status)) || !(status & DSBSTATUS_PLAYING) || (status & DSBSTATUS_LOOPING)) return;
	b->GetCurrentPosition(&play, &write);
	Playing info{};
	{
		std::lock_guard<std::mutex> l(g_lock);
		auto it = g_playing.find(b);
		if(it == g_playing.end()) return;
		info = it->second;
		if(lastRelease) g_playing.erase(it);
	}
	if(!info.bytesPerSec || play + info.bytesPerSec / 20 >= info.bytes) return;   // ends within 50 ms
	char callers[128];
	Callers(sp, callers, sizeof(callers));
	unsigned n = ++g_cuts;
	RevLog("sound cut #%u (%s): %p at %u of %u ms, %u ms after Play; callers%s", n, what, b,
	       (unsigned)(play * 1000ull / info.bytesPerSec), (unsigned)(info.bytes * 1000ull / info.bytesPerSec),
	       (unsigned)(GetTickCount() - info.start), callers);
}

HRESULT STDMETHODCALLTYPE myPlay(IDirectSoundBuffer *b, DWORD r, DWORD prio, DWORD flags)
{
	Playing info{ GetTickCount(), 0, 0 };
	DSBCAPS caps{ sizeof(caps) };
	WAVEFORMATEX fmt{};
	if(SUCCEEDED(b->GetCaps(&caps)) && SUCCEEDED(b->GetFormat(&fmt, sizeof(fmt), nullptr))) {
		info.bytes = caps.dwBufferBytes;
		info.bytesPerSec = fmt.nAvgBytesPerSec;
	}
	{
		std::lock_guard<std::mutex> l(g_lock);
		g_playing[b] = info;
	}
	return Orig(b).play(b, r, prio, flags);
}

HRESULT STDMETHODCALLTYPE myStop(IDirectSoundBuffer *b)
{
	Check(b, "Stop", (void **)_AddressOfReturnAddress(), false);
	return Orig(b).stop(b);
}

HRESULT STDMETHODCALLTYPE mySetCurrentPosition(IDirectSoundBuffer *b, DWORD pos)
{
	if(pos == 0) Check(b, "rewind", (void **)_AddressOfReturnAddress(), false);
	return Orig(b).setPos(b, pos);
}

ULONG STDMETHODCALLTYPE myRelease(IDirectSoundBuffer *b)
{
	ftRelease release = Orig(b).release;
	b->AddRef();
	ULONG refs = release(b);   // the count before our Release
	if(refs == 1) Check(b, "Release", (void **)_AddressOfReturnAddress(), true);
	ULONG r = release(b);
	if(r == 0) {
		std::lock_guard<std::mutex> l(g_lock);
		g_playing.erase(b);
	}
	return r;
}

void HookBuffer(IDirectSoundBuffer *b)
{
	void **vt = *(void ***)b;
	{
		std::lock_guard<std::mutex> l(g_lock);
		if(g_vtables.count(vt)) return;
		g_vtables[vt] = { (ftRelease)vt[kRelease], (ftPlay)vt[kPlay], (ftSetCurrentPosition)vt[kSetCurrentPosition],
		                  (ftStop)vt[kStop] };
	}
	Patch(&vt[kRelease], (void *)myRelease);
	Patch(&vt[kPlay], (void *)myPlay);
	Patch(&vt[kSetCurrentPosition], (void *)mySetCurrentPosition);
	Patch(&vt[kStop], (void *)myStop);
	RevLog("sound log: hooked buffer vtable %p", vt);
}

HRESULT STDMETHODCALLTYPE myCreateSoundBuffer(IDirectSound *ds, LPCDSBUFFERDESC desc, LPDIRECTSOUNDBUFFER *out, LPUNKNOWN u)
{
	HRESULT hr = realCreateSoundBuffer(ds, desc, out, u);
	if(SUCCEEDED(hr) && !(desc->dwFlags & DSBCAPS_PRIMARYBUFFER)) HookBuffer(*out);
	return hr;
}

HRESULT STDMETHODCALLTYPE myDuplicateSoundBuffer(IDirectSound *ds, LPDIRECTSOUNDBUFFER src, LPDIRECTSOUNDBUFFER *out)
{
	HRESULT hr = realDuplicateSoundBuffer(ds, src, out);
	if(SUCCEEDED(hr)) HookBuffer(*out);
	return hr;
}

HRESULT WINAPI myDirectSoundCreate(LPCGUID guid, LPDIRECTSOUND *out, LPUNKNOWN u)
{
	HRESULT hr = realDirectSoundCreate(guid, out, u);
	if(SUCCEEDED(hr) && !realCreateSoundBuffer) {
		void **vt = *(void ***)*out;
		realCreateSoundBuffer = (ftCreateSoundBuffer)vt[3];
		realDuplicateSoundBuffer = (ftDuplicateSoundBuffer)vt[5];
		Patch(&vt[3], (void *)myCreateSoundBuffer);
		Patch(&vt[5], (void *)myDuplicateSoundBuffer);
		RevLog("sound log: on");
	}
	return hr;
}

}

void PatchStart_SoundLog()
{
	void **slot = (void **)0x838028;   // DSOUND ordinal 1, DirectSoundCreate
	realDirectSoundCreate = (ftDirectSoundCreate)*slot;
	*slot = (void *)myDirectSoundCreate;
}
