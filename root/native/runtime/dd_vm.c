#include "dd_vm.h"

#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#ifdef _WIN32
#include <windows.h>
#else
#include <time.h>
#endif

#include "py/compile.h"
#include "py/gc.h"
#include "py/lexer.h"
#include "py/parse.h"
#include "py/runtime.h"
#include "py/stackctrl.h"
#include "shared/runtime/gchelper.h"

static void *dd_heap;
static int dd_pending;
static int dd_faulted;
static size_t dd_heap_bytes;
static size_t dd_stack_max;
static unsigned long long dd_gc_count;
static unsigned long long dd_max_gc_us;

static unsigned long long monotonic_us(void) {
#ifdef _WIN32
    LARGE_INTEGER counter, frequency;
    QueryPerformanceCounter(&counter);
    QueryPerformanceFrequency(&frequency);
    return (unsigned long long)((counter.QuadPart / frequency.QuadPart) * 1000000ULL +
        (counter.QuadPart % frequency.QuadPart) * 1000000ULL / frequency.QuadPart);
#else
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (unsigned long long)now.tv_sec * 1000000ULL + now.tv_nsec / 1000;
#endif
}

int dd_vm_open(const char *package_root, void *stack_top, size_t heap_bytes) {
    if (dd_heap || !package_root || !stack_top || heap_bytes < 65536) {
        return 0;
    }
    dd_heap = malloc(heap_bytes);
    if (!dd_heap) {
        return 0;
    }
    dd_heap_bytes = heap_bytes;
    dd_gc_count = 0;
    dd_max_gc_us = 0;
    dd_stack_max = 0;
    mp_stack_set_top(stack_top);
    mp_stack_set_limit(512 * 1024);
    gc_init(dd_heap, (unsigned char *)dd_heap + heap_bytes);
    volatile int initialized = 0;
    nlr_buf_t nlr;
    if (nlr_push(&nlr) == 0) {
        mp_init();
        initialized = 1;
        mp_sys_path = mp_obj_new_list(0, NULL);
        mp_obj_t path = mp_obj_new_str(package_root, strlen(package_root));
        mp_obj_t suffix = mp_obj_new_str("/compat", 7);
        mp_obj_list_append(mp_sys_path, mp_binary_op(MP_BINARY_OP_ADD, path, suffix));
        mp_obj_list_append(mp_sys_path, path);
        suffix = mp_obj_new_str("/diagnostics", 12);
        mp_obj_list_append(mp_sys_path, mp_binary_op(MP_BINARY_OP_ADD, path, suffix));
        nlr_pop();
        return 1;
    }
    if (initialized) {
        mp_obj_print_exception(&mp_plat_print, (mp_obj_t)nlr.ret_val);
        dd_vm_close();
    } else {
        fputs("DD_NATIVE|VM_INIT_FAILED\n", stderr);
        free(dd_heap);
        dd_heap = NULL;
    }
    return 0;
}

int dd_vm_exec(const char *source) {
    if (!dd_heap || dd_pending || dd_faulted || !source) {
        return 0;
    }
    nlr_buf_t nlr;
    if (nlr_push(&nlr) == 0) {
        mp_lexer_t *lex = mp_lexer_new_from_str_len(
            MP_QSTR__lt_stdin_gt_, source, strlen(source), 0);
        qstr name = lex->source_name;
        mp_parse_tree_t tree = mp_parse(lex, MP_PARSE_FILE_INPUT);
        mp_obj_t fn = mp_compile(&tree, name, true);
        mp_call_function_0(fn);
        nlr_pop();
        return 1;
    }
    mp_obj_print_exception(&mp_plat_print, (mp_obj_t)nlr.ret_val);
    return 0;
}

int dd_vm_collect(void) {
    if (!dd_heap) {
        return 0;
    }
    gc_collect();
    return 1;
}

int dd_vm_sample_memory(dd_vm_memory *sample) {
    if (!dd_heap || !sample) {
        return 0;
    }
    gc_info_t info;
    gc_info(&info);
    sample->heap_bytes = dd_heap_bytes;
    sample->used_bytes = info.used;
    sample->free_bytes = info.free;
    sample->largest_free_bytes = info.max_free * MICROPY_BYTES_PER_GC_BLOCK;
    size_t stack = mp_stack_usage();
    sample->stack_sample_bytes = stack > dd_stack_max ? stack : dd_stack_max;
    sample->gc_count = dd_gc_count;
    sample->max_gc_us = dd_max_gc_us;
    return 1;
}

static int request_module(const char *module_name, const char *request, size_t length) {
    if (!dd_heap || dd_faulted || !request || !length || length > 16 * 1024 * 1024) {
        return DD_VM_ERROR;
    }
    if (dd_pending) {
        return DD_VM_BUSY;
    }
    nlr_buf_t nlr;
    if (nlr_push(&nlr) == 0) {
        mp_obj_t module = mp_import_name(qstr_from_str(module_name),
            mp_const_none, MP_OBJ_NEW_SMALL_INT(0));
        mp_obj_t dispatch = mp_load_attr(module, qstr_from_str("dispatch"));
        mp_obj_t argument = mp_obj_new_str(request, length);
        mp_obj_t result = mp_call_function_1(dispatch, argument);
        /* Root the response in the VM until the caller has copied it. */
        mp_obj_dict_store(mp_globals_get(),
            MP_OBJ_NEW_QSTR(qstr_from_str("_dd_pending_result")), result);
        dd_pending = 1;
        nlr_pop();
        return DD_VM_OK;
    }
    dd_faulted = 1;
    mp_obj_print_exception(&mp_plat_print, (mp_obj_t)nlr.ret_val);
    return DD_VM_ERROR;
}

int dd_vm_request(const char *request, size_t length) {
    return request_module("dd_native_bridge", request, length);
}

int dd_vm_game_request(const char *request, size_t length) {
    return request_module("dd_native_game", request, length);
}

int dd_vm_read(char *output, size_t capacity, size_t *required) {
    if (!dd_heap || !required || !dd_pending) {
        return DD_VM_NO_RESULT;
    }
    mp_obj_t key = MP_OBJ_NEW_QSTR(qstr_from_str("_dd_pending_result"));
    mp_obj_t result = mp_obj_dict_get(mp_globals_get(), key);
    const char *data = (const char *)mp_obj_str_get_data(result, required);
    if (!output || capacity < *required + 1) {
        return DD_VM_NEED_SPACE;
    }
    memcpy(output, data, *required);
    output[*required] = '\0';
    mp_obj_dict_store(mp_globals_get(), key, mp_const_none);
    dd_pending = 0;
    return DD_VM_OK;
}

void dd_vm_close(void) {
    if (dd_heap) {
        mp_deinit();
        free(dd_heap);
        dd_heap = NULL;
        dd_pending = 0;
        dd_faulted = 0;
    }
}

void gc_collect(void) {
    size_t stack = mp_stack_usage();
    if (stack > dd_stack_max) {
        dd_stack_max = stack;
    }
    unsigned long long start = monotonic_us();
    gc_collect_start();
    gc_helper_collect_regs_and_stack();
    gc_collect_end();
    unsigned long long elapsed = monotonic_us() - start;
    ++dd_gc_count;
    if (elapsed > dd_max_gc_us) {
        dd_max_gc_us = elapsed;
    }
}

void nlr_jump_fail(void *value) {
    (void)value;
    fputs("DD_NATIVE|UNHANDLED_VM_EXCEPTION\n", stderr);
    exit(1);
}
