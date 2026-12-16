// Warrior Kings: Battles Revived additions (see revived.cpp).
#pragma once

void RevInit();                    // reads WKBRevived.ini; call before anything else
void RevLog(const char *fmt, ...); // WKBRevived.log next to the exe
const wchar_t *RevIniPath();
int RevIniInt(const wchar_t *section, const wchar_t *key, int def);
void PatchStart_Revived();         // WKB 1.23 only; needs the IAT writable
void PatchStart_SoundLog();        // [Revived] SoundLog=1: logs sounds cut off before their end
