#include "sysfx.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <mmdeviceapi.h>
#include <propsys.h>
#include <shlobj.h>

#include "sysfx_journal.h"

// PKEY_AudioEndpoint_Disable_SysFx (mmdeviceapi.h).
static const PROPERTYKEY kDisableSysFx = {{0x1da5d803, 0xd492, 0x4edd, {0x8c, 0x23, 0xe0, 0xc0, 0xff, 0xee, 0x7f, 0x0e}},
                                          5};

static int fail(char* err, size_t errlen, const char* what, HRESULT hr) {
    if (hr == E_ACCESSDENIED || hr == HRESULT_FROM_WIN32(ERROR_ACCESS_DENIED))
        std::snprintf(err, errlen, "%s: access denied (writing an endpoint's properties needs administrator rights)",
                      what);
    else
        std::snprintf(err, errlen, "%s failed, HRESULT 0x%08lx", what, static_cast<unsigned long>(hr));
    return -1;
}

static void to_utf8(const wchar_t* w, char* out, size_t len) {
    WideCharToMultiByte(CP_UTF8, 0, w, -1, out, static_cast<int>(len), nullptr, nullptr);
}

static void from_utf8(const char* s, wchar_t* out, size_t len) {
    MultiByteToWideChar(CP_UTF8, 0, s, -1, out, static_cast<int>(len));
}

bool sysfx_default_journal(char* path, size_t len, unsigned instance) {
    wchar_t* base = nullptr;
    if (FAILED(SHGetKnownFolderPath(FOLDERID_LocalAppData, 0, nullptr, &base))) return false;
    wchar_t dir[MAX_PATH];
    _snwprintf_s(dir, _TRUNCATE, L"%s\\soundcard-engine", base);
    CoTaskMemFree(base);
    CreateDirectoryW(dir, nullptr);  // fails harmlessly if it exists
    wchar_t file[MAX_PATH];
    if (instance <= 1) _snwprintf_s(file, _TRUNCATE, L"%s\\sysfx_journal.txt", dir);
    else _snwprintf_s(file, _TRUNCATE, L"%s\\sysfx_journal-%u.txt", dir, instance);  // one of its own (sysfx.h)
    to_utf8(file, path, len);
    return true;
}

// Open the endpoint's property store for reading or for reading and writing.
static HRESULT open_store(const wchar_t* id, DWORD mode, IPropertyStore** ps) {
    IMMDeviceEnumerator* en = nullptr;
    HRESULT hr = CoCreateInstance(__uuidof(MMDeviceEnumerator), nullptr, CLSCTX_ALL, __uuidof(IMMDeviceEnumerator),
                                  reinterpret_cast<void**>(&en));
    if (FAILED(hr)) return hr;
    IMMDevice* dev = nullptr;
    hr = en->GetDevice(id, &dev);
    en->Release();
    if (FAILED(hr)) return hr;
    hr = dev->OpenPropertyStore(mode, ps);
    dev->Release();
    return hr;
}

int sysfx_get(const wchar_t* id, int32_t* value, char* err, size_t errlen) {
    IPropertyStore* ps = nullptr;
    HRESULT hr = open_store(id, STGM_READ, &ps);
    if (FAILED(hr)) return fail(err, errlen, "opening the endpoint's properties", hr);
    PROPVARIANT v;
    PropVariantInit(&v);
    hr = ps->GetValue(kDisableSysFx, &v);
    *value = (SUCCEEDED(hr) && v.vt == VT_UI4) ? static_cast<int32_t>(v.ulVal != 0) : -1;
    PropVariantClear(&v);
    ps->Release();
    return 0;
}

static int put(const wchar_t* id, int32_t value, char* err, size_t errlen) {
    IPropertyStore* ps = nullptr;
    HRESULT hr = open_store(id, STGM_READWRITE, &ps);
    if (FAILED(hr)) return fail(err, errlen, "opening the endpoint's properties for writing", hr);
    PROPVARIANT v;
    PropVariantInit(&v);  // VT_EMPTY: for "not set", the value is removed again
    if (value >= 0) {
        v.vt = VT_UI4;
        v.ulVal = value == 1 ? 1u : 0u;
    }
    hr = ps->SetValue(kDisableSysFx, v);
    if (SUCCEEDED(hr)) hr = ps->Commit();
    ps->Release();
    if (FAILED(hr)) return fail(err, errlen, "writing the endpoint's enhancements setting", hr);
    return 0;
}

int sysfx_disable(const wchar_t* id, const char* journal, char* err, size_t errlen) {
    int32_t prev = -1;
    if (sysfx_get(id, &prev, err, errlen) != 0) return -1;
    char id8[kJournalIdLen];
    to_utf8(id, id8, sizeof(id8));
    int32_t earlier;
    const bool had_note = journal_find(journal, id8, &earlier);  // an earlier change still to be undone
    if (journal_add(journal, id8, prev) != 0) {  // noted before anything changes
        std::snprintf(err, errlen, "could not write the journal %s; nothing changed", journal);
        return -1;
    }
    if (put(id, 1, err, errlen) != 0) {
        if (!had_note) journal_remove(journal, id8);  // nothing changed, so the note this call made goes
        return -1;
    }
    return 0;
}

int sysfx_restore(const wchar_t* id, const char* journal, char* err, size_t errlen) {
    char id8[kJournalIdLen];
    to_utf8(id, id8, sizeof(id8));
    int32_t prev;
    if (!journal_find(journal, id8, &prev)) return 0;
    if (put(id, prev, err, errlen) != 0) return -1;  // the note stays for a later attempt
    return journal_remove(journal, id8) == 0 ? 0 : -1;
}

int sysfx_restore_all(const char* journal, char* err, size_t errlen) {
    JournalEntry e[kJournalMax];
    int n = journal_load(journal, e, kJournalMax);
    if (n < 0) {
        std::snprintf(err, errlen, "could not read the journal %s", journal);
        return -1;
    }
    for (int i = 0; i < n; ++i) {
        wchar_t idw[kJournalIdLen];
        from_utf8(e[i].id, idw, kJournalIdLen);
        if (put(idw, e[i].previous, err, errlen) != 0) return -1;
        journal_remove(journal, e[i].id);
    }
    return n;
}
