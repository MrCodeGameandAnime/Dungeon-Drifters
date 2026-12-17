#include <time.h>
#include <stdio.h>

#ifdef _WIN32
#include <windows.h>
#include <bcrypt.h>
#endif

#include "py/mperrno.h"
#include "py/runtime.h"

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
    { MP_ROM_QSTR(MP_QSTR_time), MP_ROM_PTR(&dd_time_obj) },
    { MP_ROM_QSTR(MP_QSTR_gmtime), MP_ROM_PTR(&dd_gmtime_obj) },
};
static MP_DEFINE_CONST_DICT(dd_platform_globals, dd_platform_globals_table);
const mp_obj_module_t dd_platform_module = {
    .base = { &mp_type_module },
    .globals = (mp_obj_dict_t *)&dd_platform_globals,
};
MP_REGISTER_MODULE(MP_QSTR__dd_platform, dd_platform_module);
