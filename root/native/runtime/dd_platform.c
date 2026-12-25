#include <time.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>

#ifdef _WIN32
#include <windows.h>
#include <bcrypt.h>
#include <fcntl.h>
#include <io.h>
#include <sys/stat.h>
#else
#include <fcntl.h>
#include <sys/file.h>
#include <unistd.h>
#endif

#include "py/mperrno.h"
#include "py/runtime.h"
#define WORD DD_SHA256_WORD
#include "lib/crypto-algorithms/sha256.h"
#undef WORD

static char dd_profile_path[4096];

int dd_storage_set_path(const char *path) {
    if (!path || !*path || strlen(path) >= sizeof(dd_profile_path)) return 0;
    strcpy(dd_profile_path, path);
    return 1;
}

#ifdef _WIN32
static wchar_t *wide_path(const char *path) {
    int size = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, path, -1, NULL, 0);
    if (!size) return NULL;
    wchar_t *result = malloc((size_t)size * sizeof(wchar_t));
    if (!result || !MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, path, -1, result, size)) {
        free(result);
        return NULL;
    }
    return result;
}
#endif

/* Keep a separate lock file open across atomic replacements of the save file. */
#ifdef _WIN32
static HANDLE dd_profile_lock = INVALID_HANDLE_VALUE;
#else
static int dd_profile_lock = -1;
#endif

int dd_storage_acquire_profile_lock(const char *directory) {
    char path[sizeof(dd_profile_path)];
    if (!directory || !*directory) return 0;
    int length = snprintf(path, sizeof(path), "%s/.native-profile.lock", directory);
    if (length < 0 || (size_t)length >= sizeof(path)) return 0;
#ifdef _WIN32
    if (dd_profile_lock != INVALID_HANDLE_VALUE) return 0;
    wchar_t *wide = wide_path(path);
    if (!wide) return 0;
    dd_profile_lock = CreateFileW(wide, GENERIC_READ | GENERIC_WRITE, 0, NULL,
                                  OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    free(wide);
    return dd_profile_lock != INVALID_HANDLE_VALUE;
#else
    if (dd_profile_lock >= 0) return 0;
    int fd = open(path, O_CREAT | O_RDWR | O_CLOEXEC, 0600);
    if (fd < 0) return 0;
    if (flock(fd, LOCK_EX | LOCK_NB) != 0) { close(fd); return 0; }
    dd_profile_lock = fd;
    return 1;
#endif
}

void dd_storage_release_profile_lock(void) {
#ifdef _WIN32
    if (dd_profile_lock != INVALID_HANDLE_VALUE) {
        CloseHandle(dd_profile_lock);
        dd_profile_lock = INVALID_HANDLE_VALUE;
    }
#else
    if (dd_profile_lock >= 0) {
        close(dd_profile_lock);
        dd_profile_lock = -1;
    }
#endif
}

static mp_obj_t dd_read_profile(void) {
    if (!*dd_profile_path) mp_raise_OSError(MP_EIO);
#ifdef _WIN32
    wchar_t *path = wide_path(dd_profile_path);
    if (!path) mp_raise_OSError(MP_EIO);
    FILE *file = _wfopen(path, L"rb");
    free(path);
#else
    FILE *file = fopen(dd_profile_path, "rb");
#endif
    if (!file) {
        if (errno == ENOENT) return mp_const_none;
        mp_raise_OSError(MP_EIO);
    }
    if (fseek(file, 0, SEEK_END) != 0) { fclose(file); mp_raise_OSError(MP_EIO); }
    long length = ftell(file);
    if (length < 0 || length > 16 * 1024 * 1024 || fseek(file, 0, SEEK_SET) != 0) {
        fclose(file); mp_raise_OSError(MP_EIO);
    }
    vstr_t data;
    vstr_init_len(&data, (size_t)length);
    size_t received = fread(data.buf, 1, (size_t)length, file);
    fclose(file);
    if (received != (size_t)length) { vstr_clear(&data); mp_raise_OSError(MP_EIO); }
    mp_obj_t result = mp_obj_new_str(data.buf, data.len);
    vstr_clear(&data);
    return result;
}
static MP_DEFINE_CONST_FUN_OBJ_0(dd_read_profile_obj, dd_read_profile);

static mp_obj_t dd_write_profile(mp_obj_t text) {
    size_t length;
    const char *data = (const char *)mp_obj_str_get_data(text, &length);
    if (!*dd_profile_path || length > 16 * 1024 * 1024) mp_raise_OSError(MP_EIO);
    char temporary[sizeof(dd_profile_path) + 48];
    FILE *file = NULL;
#ifdef _WIN32
    static unsigned long serial;
    wchar_t *temp_path = NULL;
    for (int i = 0; i < 16 && !file; ++i) {
        snprintf(temporary, sizeof(temporary), "%s.%lu.%lu.tmp", dd_profile_path,
                 (unsigned long)GetCurrentProcessId(), ++serial);
        free(temp_path);
        temp_path = wide_path(temporary);
        if (!temp_path) break;
        int fd = _wopen(temp_path, _O_WRONLY | _O_CREAT | _O_EXCL | _O_BINARY, _S_IREAD | _S_IWRITE);
        if (fd >= 0) {
            file = _fdopen(fd, "wb");
            if (!file) { _close(fd); _wremove(temp_path); }
        }
    }
    if (!file) { free(temp_path); mp_raise_OSError(MP_EIO); }
#else
    snprintf(temporary, sizeof(temporary), "%s.XXXXXX", dd_profile_path);
    int fd = mkstemp(temporary);
    if (fd >= 0) {
        file = fdopen(fd, "wb");
        if (!file) { close(fd); unlink(temporary); }
    }
    if (!file) mp_raise_OSError(MP_EIO);
#endif
    int ok = fwrite(data, 1, length, file) == length && fflush(file) == 0;
#ifdef _WIN32
    if (ok) ok = _commit(_fileno(file)) == 0;
#else
    if (ok) ok = fsync(fileno(file)) == 0;
#endif
    if (fclose(file) != 0) ok = 0;
#ifdef _WIN32
    wchar_t *destination = wide_path(dd_profile_path);
    if (ok) ok = destination && MoveFileExW(temp_path, destination,
        MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH);
    if (!ok) _wremove(temp_path);
    free(destination);
    free(temp_path);
#else
    if (ok) ok = rename(temporary, dd_profile_path) == 0;
    if (!ok) unlink(temporary);
#endif
    if (!ok) mp_raise_OSError(MP_EIO);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(dd_write_profile_obj, dd_write_profile);

static mp_obj_t dd_urandom(mp_obj_t count_in) {
    mp_int_t count = mp_obj_get_int(count_in);
    if (count < 0 || count > 1024 * 1024) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid random byte count"));
    }
    if (count == 0) {
        return mp_obj_new_bytes(NULL, 0);
    }
    vstr_t bytes;
    vstr_init_len(&bytes, (size_t)count);
#ifdef _WIN32
    if (BCryptGenRandom(NULL, (PUCHAR)bytes.buf, (ULONG)count,
            BCRYPT_USE_SYSTEM_PREFERRED_RNG) < 0) {
        vstr_clear(&bytes);
        mp_raise_OSError(MP_EIO);
    }
#else
    FILE *file = fopen("/dev/urandom", "rb");
    if (!file) {
        vstr_clear(&bytes);
        mp_raise_OSError(MP_EIO);
    }
    size_t received = fread(bytes.buf, 1, (size_t)count, file);
    fclose(file);
    if (received != (size_t)count) {
        vstr_clear(&bytes);
        mp_raise_OSError(MP_EIO);
    }
#endif
    mp_obj_t result = mp_obj_new_bytes((const byte *)bytes.buf, bytes.len);
    vstr_clear(&bytes);
    return result;
}
static MP_DEFINE_CONST_FUN_OBJ_1(dd_urandom_obj, dd_urandom);

static mp_obj_t dd_sha256(mp_obj_t input) {
    mp_buffer_info_t buffer;
    mp_get_buffer_raise(input, &buffer, MP_BUFFER_READ);
    CRYAL_SHA256_CTX context;
    BYTE digest[SHA256_BLOCK_SIZE];
    sha256_init(&context);
    sha256_update(&context, buffer.buf, buffer.len);
    sha256_final(&context, digest);
    return mp_obj_new_bytes(digest, sizeof(digest));
}
static MP_DEFINE_CONST_FUN_OBJ_1(dd_sha256_obj, dd_sha256);

static mp_obj_t dd_time(void) {
    return mp_obj_new_int_from_ll((long long)time(NULL));
}
static MP_DEFINE_CONST_FUN_OBJ_0(dd_time_obj, dd_time);

static mp_obj_t dd_gmtime(mp_obj_t seconds_in) {
    time_t seconds = (time_t)mp_obj_get_int(seconds_in);
    struct tm parts;
#ifdef _WIN32
    if (gmtime_s(&parts, &seconds) != 0) {
#else
    if (!gmtime_r(&seconds, &parts)) {
#endif
        mp_raise_ValueError(MP_ERROR_TEXT("invalid UTC time"));
    }
    mp_obj_t values[] = {
        MP_OBJ_NEW_SMALL_INT(parts.tm_year + 1900),
        MP_OBJ_NEW_SMALL_INT(parts.tm_mon + 1),
        MP_OBJ_NEW_SMALL_INT(parts.tm_mday),
        MP_OBJ_NEW_SMALL_INT(parts.tm_hour),
        MP_OBJ_NEW_SMALL_INT(parts.tm_min),
        MP_OBJ_NEW_SMALL_INT(parts.tm_sec),
        MP_OBJ_NEW_SMALL_INT((parts.tm_wday + 6) % 7),
        MP_OBJ_NEW_SMALL_INT(parts.tm_yday + 1),
        MP_OBJ_NEW_SMALL_INT(parts.tm_isdst),
    };
    return mp_obj_new_tuple(MP_ARRAY_SIZE(values), values);
}
static MP_DEFINE_CONST_FUN_OBJ_1(dd_gmtime_obj, dd_gmtime);

static const mp_rom_map_elem_t dd_platform_globals_table[] = {
    { MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR__dd_platform) },
    { MP_ROM_QSTR(MP_QSTR_urandom), MP_ROM_PTR(&dd_urandom_obj) },
    { MP_ROM_QSTR(MP_QSTR_hash), MP_ROM_PTR(&dd_sha256_obj) },
    { MP_ROM_QSTR(MP_QSTR_time), MP_ROM_PTR(&dd_time_obj) },
    { MP_ROM_QSTR(MP_QSTR_gmtime), MP_ROM_PTR(&dd_gmtime_obj) },
    { MP_ROM_QSTR(MP_QSTR_read), MP_ROM_PTR(&dd_read_profile_obj) },
    { MP_ROM_QSTR(MP_QSTR_write), MP_ROM_PTR(&dd_write_profile_obj) },
};
static MP_DEFINE_CONST_DICT(dd_platform_globals, dd_platform_globals_table);
const mp_obj_module_t dd_platform_module = {
    .base = { &mp_type_module },
    .globals = (mp_obj_dict_t *)&dd_platform_globals,
};
MP_REGISTER_MODULE(MP_QSTR__dd_platform, dd_platform_module);
