#include <stdio.h>
#include <stddef.h>
#include "dd_vm.h"

static FILE *trace_file;

int dd_android_trace_open(const char *path) {
    if (trace_file) {
        return 0;
    }
    trace_file = fopen(path, "wb");
    return trace_file != NULL;
}

void dd_android_trace_close(void) {
    if (trace_file) {
        fclose(trace_file);
        trace_file = NULL;
    }
}

void dd_android_trace_stage(const char *stage) {
    if (trace_file) {
        fprintf(trace_file, "DD_NATIVE|ANDROID_STAGE|%s\n", stage);
        fflush(trace_file);
    }
}

void dd_android_trace_response(const char *response) {
    if (trace_file) {
        fprintf(trace_file, "DD_NATIVE|RESTORE_RESPONSE|%s\n", response);
        fflush(trace_file);
    }
}

void dd_android_trace_memory(const dd_vm_memory *sample) {
    if (trace_file) {
        fprintf(trace_file, "DD_NATIVE|VM_MEMORY|heap=%zu|used=%zu|free=%zu|"
            "largest_free=%zu|stack_sample=%zu|gc_count=%llu|max_gc_us=%llu\n",
            sample->heap_bytes, sample->used_bytes, sample->free_bytes,
            sample->largest_free_bytes, sample->stack_sample_bytes,
            sample->gc_count, sample->max_gc_us);
    }
}

void mp_hal_stdout_tx_strn_cooked(const char *str, size_t len) {
    if (trace_file) {
        fwrite(str, 1, len, trace_file);
        fflush(trace_file);
    }
}
