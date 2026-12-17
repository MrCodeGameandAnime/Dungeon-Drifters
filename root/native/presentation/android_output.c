#include <android/log.h>
#include <stddef.h>

void mp_hal_stdout_tx_strn_cooked(const char *text, size_t length) {
    if (length) __android_log_print(ANDROID_LOG_ERROR, "DDNative", "%.*s", (int)length, text);
}
